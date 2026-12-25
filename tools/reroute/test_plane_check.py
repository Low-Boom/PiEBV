"""plane_check.py gate on a stored result (no pcbnew needed).  python -m unittest test_plane_check"""
import json, os, subprocess, sys, tempfile, unittest

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'plane_check.py')


def net(open_mm=0.0, island=()):
    return {'F.Cu': 10.0, 'B.Cu': 10.0, 'open_mm': open_mm, 'over': {}, 'changes': [], 'island': list(island)}


def gate(result):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'plane.json')
        with open(p, 'w') as f:
            json.dump(result, f)
        return subprocess.run([sys.executable, TOOL, p], capture_output=True, text=True)


class T(unittest.TestCase):
    def test_known_good_shape_passes(self):                # small openings; island changes on static nets only
        r = gate({'/PWM_1MHz': net(0.45), '/Sync1_C': net(0.21), '/CAL_ADC': net(1.6, [['B.Cu', '+5V', 'GND', 1, 2]])})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_timing_net_island_change_fails(self):
        r = gate({'/Trigger3': net(0.0, [['B.Cu', '+5V', 'GND', 1, 2]])})
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn('/Trigger3', r.stderr)

    def test_timing_net_open_length_fails(self):
        r = gate({'/PWM_1MHz': net(0.5)})
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn('/PWM_1MHz', r.stderr)

    def test_no_timing_nets_fails(self):
        r = gate({'/CAL_ADC': net(1.6)})
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('no timing nets', r.stderr)


if __name__ == '__main__':
    unittest.main()
