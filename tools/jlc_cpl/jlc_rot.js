// JLC CPL rotation/centroid correction from JLC's own (LCSC/EasyEDA) footprints.
// For each placed part: fetch the LCSC part's EasyEDA Pro footprint, find the rotation R (0/90/180/270) and
// translation t that map its pads onto the KiCad footprint pads (KiCad footprint at orientation 0), then
// CPL rotation = board orientation + R and CPL position = board position + rotate(t, board orientation).
// Rotation convention: counter-clockwise as seen from the top, in a y-down frame (KiCad internal).
// Inputs: kpads.json (from kpads.py), fab/jlc BOM and CPL. Outputs: cpl_new.csv, rot_report.txt (here).
// Footprint downloads are cached in ./eda (git-ignored). Review rot_report.txt, then copy cpl_new.csv over the JLC CPL.
const fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const S = __dirname;
const DIR = path.join(S, '..', '..') + '/'; // repo root (KiCad project)
const kp = JSON.parse(fs.readFileSync(path.join(S, 'kpads.json'), 'utf8'));

// ref -> LCSC from the JLC BOM
const bom = fs.readFileSync(DIR + 'fab/jlc/PiEBV_Pico_JLC_BOM.csv', 'utf8').trim().split(/\r?\n/).slice(1)
  .map(l => l.match(/"([^"]*)"/g).map(x => x.slice(1, -1)));
const lcsc = {};
for (const [, des, , code] of bom) for (const r of des.split(',')) lcsc[r.trim()] = code;

const cpl = fs.readFileSync(DIR + 'fab/jlc/PiEBV_Pico_JLC_CPL.csv', 'utf8').trim().split(/\r?\n/);
const header = cpl[0];
const rows = cpl.slice(1).map(l => l.match(/"([^"]*)"/g).map(x => x.slice(1, -1)));

// curl, not Node fetch: the CDN blocks Node's client
function curlJson(url) {
  const raw = execFileSync('curl', ['-s', '-m', '30', url, '-H',
    'User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36'],
    { maxBuffer: 64 << 20 }).toString();
  return JSON.parse(raw);
}

// EasyEDA Pro: product search -> footprint uuid -> footprint document (cached in ./eda)
function eda(code) {
  const f = path.join(S, 'eda', code + '.json');
  if (fs.existsSync(f)) {
    const j = JSON.parse(fs.readFileSync(f, 'utf8'));
    if (j.fp) return j;
    fs.unlinkSync(f);  // old null entries are not valid cache entries
  }
  fs.mkdirSync(path.join(S, 'eda'), { recursive: true });
  const sr = curlJson('https://pro.easyeda.com/api/eda/product/search?keyword=' + code);
  if (!sr.result || !Array.isArray(sr.result.productList)) throw new Error('EasyEDA product search failed for ' + code);
  const prod = sr.result.productList.find(p => p.number === code);
  if (!prod) throw new Error('EasyEDA product not found for ' + code);
  const fpu = prod.device_info && prod.device_info.attributes.Footprint;
  if (!fpu) return { code, fp: null };  // do not cache a missing footprint
  const j = { code, fp: curlJson('https://pro.easyeda.com/api/v2/components/' + fpu).result };
  if (!j.fp) throw new Error('EasyEDA footprint fetch failed for ' + code);
  fs.writeFileSync(f, JSON.stringify(j));
  return j;
}

// Newer LCSC footprints keep dataStr in an AES-256-GCM blob (key/iv in the record, 16-byte tag at the end, gzip inside).
function dataStr(fp) {
  if (fp.dataStr) return fp.dataStr;
  if (!fp.dataStrId || !fp.key || !fp.iv) return null;
  const f = path.join(S, 'eda', fp.uuid + '.blob');
  if (!fs.existsSync(f)) execFileSync('curl', ['-s', '-m', '30', '-o', f, fp.dataStrId, '-H', 'User-Agent: Mozilla/5.0']);
  const b = fs.readFileSync(f), c = require('crypto');
  const d = c.createDecipheriv('aes-256-gcm', Buffer.from(fp.key, 'hex'), Buffer.from(fp.iv, 'hex'));
  d.setAuthTag(b.subarray(b.length - 16));
  return require('zlib').gunzipSync(Buffer.concat([d.update(b.subarray(0, b.length - 16)), d.final()])).toString();
}

// EasyEDA Pro pads (mil, y up, origin = part centre) -> mm, y down
function edaPads(j) {
  const ds = j && j.fp && dataStr(j.fp);
  if (!ds) return null;
  const L = ds.split(/\r?\n/).filter(Boolean).map(l => JSON.parse(l));
  const pads = L.filter(l => l[0] === 'PAD').map(l => {
    const s = l[10] || [], num = v => typeof v === 'number';
    let w = num(s[1]) ? s[1] * 0.0254 : 0, h = num(s[2]) ? s[2] * 0.0254 : (num(s[1]) ? s[1] * 0.0254 : 0);
    if (Math.round(l[8] || 0) % 180 === 90) [w, h] = [h, w];
    return { n: String(l[5]), x: l[6] * 0.0254, y: -l[7] * 0.0254, w, h, skew: Math.abs((l[8] || 0) % 90) > 1e-6 };
  });
  // footprint name: the 'Footprint' attribute, else the 'Name' attribute, else the title of the record
  const attr = k => (L.find(l => l[0] === 'ATTR' && l[7] === k) || [])[8];
  const name = attr('Footprint') || attr('Name') || j.fp.display_title || j.fp.title || '?';
  // body centre from the component-shape (48) and pin (51) layers
  const pts = [];
  for (const l of L) if (l[0] === 'POLY' && [48, 51].includes(l[4])) pathPts(l[6], pts);
    else if (l[0] === 'FILL' && [48, 51].includes(l[4])) pathPts(l[7], pts);
  const xs = pts.map(q => q[0]), ys = pts.map(q => q[1]);
  const body = pts.length ? { x: (Math.min(...xs) + Math.max(...xs)) / 2 * 0.0254, y: -(Math.min(...ys) + Math.max(...ys)) / 2 * 0.0254 } : null;
  return { title: name, pads, body };
}

// Points of an EasyEDA Pro path: [x, y, "L", x, y, ..., "ARC", angle, x, y, ...] (nested arrays allowed)
function pathPts(arr, out) {
  const n = v => typeof v === 'number'; let i = 0;
  if (n(arr[0]) && n(arr[1])) { out.push([arr[0], arr[1]]); i = 2; }
  while (i < arr.length) {
    if (arr[i] === 'L') { i++; while (n(arr[i]) && n(arr[i + 1])) { out.push([arr[i], arr[i + 1]]); i += 2; } }
    else if (arr[i] === 'ARC') { out.push([arr[i + 2], arr[i + 3]]); i += 4; }
    else if (Array.isArray(arr[i])) { pathPts(arr[i], out); i++; }
    else i++;
  }
}

const rot = (p, deg) => { // counter-clockwise on screen, y-down frame
  const a = deg * Math.PI / 180, c = Math.round(Math.cos(a) * 1e9) / 1e9, s = Math.round(Math.sin(a) * 1e9) / 1e9;
  const q = Math.round(deg / 90) % 2 !== 0;
  return { ...p, x: p.x * c + p.y * s, y: -p.x * s + p.y * c, w: q ? p.h : p.w, h: q ? p.w : p.h };
};

// Smallest pad overlap: for each numbered KiCad pad, the area it shares with its JLC pad (same number, else the
// nearest), divided by the area of the smaller of the two. 1 = one pad is fully on the other.
// The calculation is for rectangles with sides parallel to the axes. If a pad is not at a multiple of 90 degrees
// in its footprint, the result is null and the report shows "overlap n/a".
function overlap(kpads, epads, r) {
  if (kpads.some(p => p.skew) || epads.some(p => p.skew)) return null;
  const e = epads.map(p => { const q = rot(p, r.R); return { ...q, x: q.x + r.tx, y: q.y + r.ty }; });
  let worst = 1;
  for (const k of kpads) {
    const same = r.geometric ? [] : e.filter(p => p.n === k.n), pool = same.length ? same : e;
    const p = pool.reduce((a, b) => Math.hypot(k.x - a.x, k.y - a.y) <= Math.hypot(k.x - b.x, k.y - b.y) ? a : b);
    if (!(k.w > 0 && k.h > 0 && p.w > 0 && p.h > 0)) continue;
    const ix = Math.min(k.x + k.w / 2, p.x + p.w / 2) - Math.max(k.x - k.w / 2, p.x - p.w / 2);
    const iy = Math.min(k.y + k.h / 2, p.y + p.h / 2) - Math.max(k.y - k.h / 2, p.y - p.h / 2);
    worst = Math.min(worst, Math.max(ix, 0) * Math.max(iy, 0) / Math.min(k.w * k.h, p.w * p.h));
  }
  return worst;
}

function fit(kpads, epads) {
  const out = [];
  for (const R of [0, 90, 180, 270]) {
    const e = epads.map(p => rot(p, R));
    const uniq = n => kpads.filter(p => p.n === n).length === 1 && e.filter(p => p.n === n).length === 1;
    const common = [...new Set(kpads.map(p => p.n))].filter(n => n && uniq(n));
    let tx, ty;
    if (common.length) {
      tx = common.reduce((a, n) => a + kpads.find(p => p.n === n).x - e.find(p => p.n === n).x, 0) / common.length;
      ty = common.reduce((a, n) => a + kpads.find(p => p.n === n).y - e.find(p => p.n === n).y, 0) / common.length;
    } else {
      const m = a => a.reduce((s, v) => s + v, 0) / a.length;
      tx = m(kpads.map(p => p.x)) - m(e.map(p => p.x)); ty = m(kpads.map(p => p.y)) - m(e.map(p => p.y));
    }
    let worst = 0;
    for (const k of kpads) {
      const same = e.filter(p => p.n === k.n), pool = same.length ? same : e;
      worst = Math.max(worst, Math.min(...pool.map(p => Math.hypot(k.x - (p.x + tx), k.y - (p.y + ty)))));
    }
    out.push({ R, tx, ty, worst, common: common.length });
  }
  out.sort((a, b) => a.worst - b.worst || a.R - b.R);
  if (out[0].worst <= 0.3) return out;
  const k1 = kpads.find(p => p.n === '1'), e1 = epads.find(p => p.n === '1');
  if (!k1 || !e1) return out;
  const geo = [0, 90, 180, 270].map(R => {
    const e = epads.map(p => rot(p, R)), r1 = rot(e1, R), tx = k1.x - r1.x, ty = k1.y - r1.y;
    const worst = Math.max(...kpads.map(k => Math.min(...e.map(p => Math.hypot(k.x - (p.x + tx), k.y - (p.y + ty))))));
    return { R, tx, ty, worst, geometric: true };
  }).sort((a, b) => a.worst - b.worst || a.R - b.R);
  return geo[0].worst < out[0].worst ? geo : out;
}

const lines = [header], rep = [], cache = {};
for (const [ref, mx, my, layer, r0] of rows) {
  const k = kp[ref], code = lcsc[ref];
  const keep = why => { lines.push(`"${ref}","${mx}","${my}","${layer}","${r0}"`); rep.push(`${ref.padEnd(4)} ${String(code).padEnd(10)} UNCHANGED: ${why}`); };
  if (!k || !code) { keep('no LCSC number or footprint'); continue; }
  if (!(code in cache)) cache[code] = edaPads(eda(code));
  const e = cache[code];
  if ((!e || !e.pads.length) && /^(R|C)_[0-9]{4}_/.test(k.fp) && k.pads.length === 2) {
    lines.push(`"${ref}","${k.x.toFixed(4)}","${(-k.y).toFixed(4)}","${layer}","${+k.rot.toFixed(2)}"`);
    rep.push(`${ref.padEnd(4)} ${code.padEnd(10)} ${k.fp.slice(0, 36).padEnd(36)} no JLC footprint; chip passive, corr 0 | rot ${r0} -> ${+k.rot.toFixed(2)}`);
    continue;
  }
  if (!e || !e.pads.length) { keep('no JLC footprint found << CHECK'); continue; }
  const res = fit(k.pads.filter(p => p.n !== ''), e.pads);
  let best = res[0], bodyNote = '';
  // LCSC C126888 numbers its pads opposite to the physical pin-1 marking. J20 is SPST,
  // so use geometry rather than pad numbers to put the physical ON end at the ON silk.
  const forceSPST = ref === 'J20' && code === 'C126888';
  if (forceSPST) {
    const R = 270, ep = e.pads.map(q => rot(q, R));
    const m = a => a.reduce((s, v) => s + v, 0) / a.length;
    const tx = m(k.pads.map(q => q.x)) - m(ep.map(q => q.x));
    const ty = m(k.pads.map(q => q.y)) - m(ep.map(q => q.y));
    const worst = Math.max(...k.pads.map(q => Math.min(...ep.map(r => Math.hypot(q.x - r.x - tx, q.y - r.y - ty)))));
    best = { R, tx, ty, worst, geometric: true };
    bodyNote = ' | SPST geometry; pad numbers ignored';
  }
  if (k.body && e.body) {
    const bodyErr = r => { const b = rot(e.body, r.R); return Math.hypot(b.x + r.tx - k.body.x, b.y + r.ty - k.body.y); };
    if (bodyErr(best) > 2) {
      // all-pins-identical parts: pick the rotation whose pads fit (numbers ignored) and whose body lands on KiCad's
      const geo = [0, 90, 180, 270].map(R => {
        const ep = e.pads.map(q => rot(q, R)), m = a => a.reduce((s, v) => s + v, 0) / a.length;
        const tx = m(k.pads.map(q => q.x)) - m(ep.map(q => q.x)), ty = m(k.pads.map(q => q.y)) - m(ep.map(q => q.y));
        const worst = Math.max(...k.pads.map(q => Math.min(...ep.map(r => Math.hypot(q.x - r.x - tx, q.y - r.y - ty)))));
        return { R, tx, ty, worst, geometric: true };
      }).filter(r => r.worst < 0.3).sort((a, b) => bodyErr(a) - bodyErr(b));
      if (/^(PinHeader|PinSocket)/.test(k.fp) && geo.length && bodyErr(geo[0]) < 2) {
        bodyNote = ` | body-matched (JLC pin numbering mirrored vs body; header pins are identical)`; best = geo[0];
      } else bodyNote = `  << CHECK: JLC body ${bodyErr(best).toFixed(1)} mm from KiCad body`;
    }
  }
  const ov = overlap(k.pads.filter(p => p.n !== ''), e.pads, best);
  const alt = forceSPST ? [] : res.filter(r => r.R !== best.R && r.worst - best.worst < 0.05).map(r => r.R);
  const off = rot({ x: best.tx, y: best.ty }, k.rot);
  const X = k.x + off.x, Y = k.y + off.y, ROT = (k.rot + best.R) % 360;
  lines.push(`"${ref}","${X.toFixed(4)}","${(-Y).toFixed(4)}","${layer}","${+ROT.toFixed(2)}"`);
  rep.push(`${ref.padEnd(4)} ${code.padEnd(10)} ${k.fp.slice(0, 36).padEnd(36)} JLC "${e.title.slice(0, 34)}" | corr ${String(best.R).padStart(3)} | rot ${r0} -> ${+ROT.toFixed(2)} | shift ${Math.hypot(off.x, off.y).toFixed(3)} mm | fit ${best.worst.toFixed(3)} mm | overlap ${ov === null ? 'n/a' : (ov * 100).toFixed(0) + ' %'}` +
    (alt.length ? ` | symmetric, also fits ${alt.join('/')}` : '') + (best.geometric ? ' | matched by geometry (pad numbers differ)' : '') + (best.worst > 0.2 && (ov === null || ov < 0.75) ? '  << CHECK' : '') + bodyNote);
}
fs.writeFileSync(path.join(S, 'cpl_new.csv'), lines.join('\r\n') + '\r\n');
fs.writeFileSync(path.join(S, 'rot_report.txt'), rep.join('\n') + '\n');
console.log(rep.join('\n'));
