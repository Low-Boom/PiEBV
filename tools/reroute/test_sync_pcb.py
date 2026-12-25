"""sync_pcb.py: a failed run keeps the input board; a second run moves nothing.

    KICAD_PY=<python with pcbnew> KICAD_CLI=<kicad-cli> KICAD_FOOTPRINT_DIR=<footprints> python -m unittest test_sync_pcb
Works on a copy of the start board (commit 32b87e4) in a temporary directory.
"""
import os, re, shutil, subprocess, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
PY, CLI = os.environ.get('KICAD_PY'), os.environ.get('KICAD_CLI')
MOVED = {'U24': '262 123.5 180', 'R9': '208.4 90.7', 'R17': '191 52', 'R18': '191 66.1'}   # as on the released board


def places(path):
    out = {}
    with open(path, encoding='utf-8') as f:
        text = f.read()
    for m in re.finditer(r'\n\t\(footprint .*?\n\t\)', text, re.S):
        ref = re.search(r'\(property "Reference" "([^"]+)"', m.group(0)).group(1)
        if ref in MOVED:
            out[ref] = re.search(r'\n\t\t\(at ([^)]*)\)', m.group(0)).group(1)
    return out


@unittest.skipUnless(PY and CLI, 'KICAD_PY and KICAD_CLI needed')
class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        for n in ('PiEBV_Pico.kicad_sch', 'PiEBV_Pico.kicad_pro', 'fp-lib-table', 'sym-lib-table'):
            shutil.copy(os.path.join(ROOT, n), self.d)
        shutil.copytree(os.path.join(ROOT, 'libs'), os.path.join(self.d, 'libs'))
        self.pcb, self.net = os.path.join(self.d, 'PiEBV_Pico.kicad_pcb'), os.path.join(self.d, 'x.net')
        with open(self.pcb, 'wb') as f:
            f.write(subprocess.run(['git', '-C', ROOT, 'show', '32b87e4:PiEBV_Pico.kicad_pcb'],
                                   check=True, capture_output=True).stdout)
        subprocess.run([CLI, 'sch', 'export', 'netlist', '--format', 'kicadsexpr', '-o', self.net,
                        os.path.join(self.d, 'PiEBV_Pico.kicad_sch')], check=True, capture_output=True)

    def sync(self, **env):
        return subprocess.run([PY, os.path.join(HERE, 'sync_pcb.py'), self.pcb, self.net], env=dict(os.environ, **env),
                              capture_output=True, text=True)

    def test_failed_run_keeps_the_input(self):
        with open(self.pcb, 'rb') as f:
            before = f.read()
        r = self.sync(KICAD_FOOTPRINT_DIR=os.path.join(self.d, 'no_such_dir'))
        self.assertNotEqual(r.returncode, 0)
        with open(self.pcb, 'rb') as f:
            self.assertEqual(f.read(), before)
        self.assertEqual([n for n in os.listdir(self.d) if 'sync_tmp' in n], [])     # no work files left

    def test_second_run_moves_nothing(self):
        r = self.sync()
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertEqual(places(self.pcb), MOVED)
        r = self.sync()
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertEqual(places(self.pcb), MOVED)


if __name__ == '__main__':
    unittest.main()
