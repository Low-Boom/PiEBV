"""jogfit.py: a failed DRC or a fit that does not converge gives a non-zero exit.  python -m unittest test_jogfit

jogfit.py runs in a temporary tree with a fake jogs.py and a fake kicad-cli (the file "pcb", run by Python).
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))

def write(path, text):
    with open(path, 'w') as f:
        f.write(text)

JOGS = "import json, sys\nwith open(sys.argv[4], 'w') as f: json.dump([{'key': 'k', 'box': [0, 0, 1, 1]}], f)\n"
DRC = """import json, os, sys
mode = os.environ['FAKE_DRC']
if mode == 'fail':
    sys.exit(3)
v = [{'type': 'clearance', 'items': [{'pos': {'x': 0.5, 'y': 0.5}}]}] if mode == 'bad' else []
with open(sys.argv[sys.argv.index('-o') + 1], 'w') as f: json.dump({'violations': v}, f)
"""


def run(mode, stale=False):
    with tempfile.TemporaryDirectory() as d:
        t, w = os.path.join(d, 'tools', 'rev2'), os.path.join(d, 'w')
        os.makedirs(t); os.makedirs(os.path.join(w, 'jf'))
        shutil.copy(os.path.join(HERE, 'jogfit.py'), t)
        write(os.path.join(t, 'jogs.py'), JOGS)
        write(os.path.join(t, 'jog_choices.json'), '{}')
        write(os.path.join(d, 'PiEBV_Pico.kicad_pro'), '{}')
        write(os.path.join(d, 'pcb'), DRC)
        if stale:                                          # clean result of an earlier run
            with open(os.path.join(w, 'jf', 'drc.json'), 'w') as f:
                json.dump({'violations': []}, f)
        env = dict(os.environ, KICAD_CLI=sys.executable, KICAD_PY=sys.executable, FAKE_DRC=mode)
        return subprocess.run([sys.executable, os.path.join(t, 'jogfit.py'), w], cwd=d, env=env,
                              capture_output=True, text=True).returncode


class T(unittest.TestCase):
    def test_converged_fit_exits_zero(self):
        self.assertEqual(run('ok'), 0)

    def test_failed_drc_with_stale_result_fails(self):
        self.assertNotEqual(run('fail', stale=True), 0)

    def test_no_convergence_fails(self):
        self.assertNotEqual(run('bad'), 0)


if __name__ == '__main__':
    unittest.main()
