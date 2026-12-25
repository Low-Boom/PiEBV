"""fab.sh stops at the DRC gate on a schematic parity issue.  python -m unittest test_fab  (needs bash)

fab.sh runs in a temporary tree with a fake kicad-cli. "py" gives Git Bash paths to a Windows Python as C:/ paths.
"""
import os, shutil, subprocess, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = """#!/usr/bin/env bash
while [ $# -gt 1 ]; do [ "$1" = -o ] && out="$2"; shift; done
echo '{"violations": [], "unconnected_items": [], "schematic_parity": [{"description": "x"}]}' > "$out"
"""
PY = """#!/usr/bin/env bash
a=(); for x in "$@"; do case "$x" in /*) x="$(cygpath -m "$x" 2>/dev/null || echo "$x")";; esac; a+=("$x"); done
exec "$REAL_PY" "${a[@]}"
"""


class T(unittest.TestCase):
    def test_parity_issue_stops_fab(self):
        with tempfile.TemporaryDirectory() as d:
            for sub, name in (('reroute', 'fab.sh'), ('reroute', 'plane_check.py'), ('eurocard', 'drc_gate.py')):
                os.makedirs(os.path.join(d, 'tools', sub), exist_ok=True)
                with open(os.path.join(HERE, '..', sub, name), 'rb') as f, open(os.path.join(d, 'tools', sub, name), 'wb') as g:
                    g.write(f.read().replace(b'\r\n', b'\n'))
            os.makedirs(os.path.join(d, 'fab', 'gerbers'))
            for name, text in (('cli', CLI), ('py', PY)):
                with open(os.path.join(d, name), 'w', newline='\n') as f:
                    f.write(text)
                os.chmod(os.path.join(d, name), 0o755)
            env = dict(os.environ, KICAD_CLI=os.path.join(d, 'cli').replace('\\', '/'),
                       KICAD_PY=os.path.join(d, 'py').replace('\\', '/'), REAL_PY=sys.executable)
            r = subprocess.run(['bash', 'tools/reroute/fab.sh'], cwd=d, env=env, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, r.stderr)
            self.assertIn('1 schematic parity', r.stdout, r.stderr)
            self.assertNotIn('plane_check', r.stdout + r.stderr)     # stopped at the gate, before step 2


if __name__ == '__main__':
    unittest.main()
