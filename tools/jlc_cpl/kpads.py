# Step 1 of the JLC CPL fix (run with KiCad's python.exe). Export each placed footprint: board position/orientation,
# its pads and its body centre at orientation 0, relative to the footprint origin (mm, y down).
import pcbnew, json, sys, os
HERE = os.path.dirname(os.path.abspath(__file__))
b = pcbnew.LoadBoard(os.path.join(HERE, "..", "..", "PiEBV_Pico.kicad_pcb"))
out = {}
for fp in b.GetFootprints():
    c = pcbnew.FOOTPRINT(fp)
    c.SetOrientationDegrees(0); c.SetPosition(pcbnew.VECTOR2I(0, 0))
    def wh(p):  # pad size in the footprint frame (the pad can be turned in the footprint)
        w, h = pcbnew.ToMM(p.GetSize().x), pcbnew.ToMM(p.GetSize().y)
        return (h, w) if round(p.GetOrientationDegrees()) % 180 == 90 else (w, h)
    pads = [{"n": p.GetNumber(), "x": pcbnew.ToMM(p.GetPosition().x), "y": pcbnew.ToMM(p.GetPosition().y),
             "w": wh(p)[0], "h": wh(p)[1], "skew": round(p.GetOrientationDegrees(), 3) % 90 != 0, "tht": p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH}
            for p in c.Pads()]
    body = None  # body centre: courtyard, else fab, else silkscreen extents
    for lay in (pcbnew.F_CrtYd, pcbnew.F_Fab, pcbnew.F_SilkS):
        xs, ys = [], []
        for g in c.GraphicalItems():
            if g.GetLayer() == lay and g.GetClass() == "PCB_SHAPE":
                r = g.GetBoundingBox(); xs += [r.GetX(), r.GetRight()]; ys += [r.GetY(), r.GetBottom()]
        if xs:
            body = {"x": pcbnew.ToMM((min(xs) + max(xs)) / 2), "y": pcbnew.ToMM((min(ys) + max(ys)) / 2)}; break
    out[fp.GetReference()] = {"fp": str(fp.GetFPID().GetLibItemName()), "x": pcbnew.ToMM(fp.GetPosition().x),
                              "y": pcbnew.ToMM(fp.GetPosition().y), "rot": fp.GetOrientationDegrees() % 360,
                              "side": fp.GetLayerName(), "pads": pads, "body": body}
json.dump(out, open(os.path.join(HERE, "kpads.json"), "w"), indent=0)
print(len(out), "footprints")
