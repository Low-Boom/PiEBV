"""drc_gate.py: schematic parity issues fail only with --parity.  python -m unittest test_drc_gate"""
import json, os, subprocess, sys, tempfile, unittest

GATE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'drc_gate.py')


def gate(parity, *args):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'drc.json')
        with open(p, 'w') as f:
            json.dump({'violations': [{'severity': 'warning', 'description': 'w'}], 'unconnected_items': [],
                       'schematic_parity': parity}, f)
        return subprocess.run([sys.executable, GATE, p, *args]).returncode


class T(unittest.TestCase):
    def test_parity_is_accepted_by_default(self):          # Rev 1/2 builds have accepted parity notes
        self.assertEqual(gate([{'description': 'x'}]), 0)

    def test_parity_fails_with_flag(self):
        self.assertEqual(gate([{'description': 'x'}], '--parity'), 1)

    def test_clean_passes_with_flag(self):
        self.assertEqual(gate([], '--parity'), 0)


if __name__ == '__main__':
    unittest.main()
