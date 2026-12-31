#!/usr/bin/env python3
"""Private probe: vanilla against vanilla on the same list."""
import json, subprocess, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(R))
from tools import test_command_exec_parity as d
w = Path(sys.argv[sys.argv.index('--work-dir') + 1]); bad = n = 0
for seed in (1, 2):
    rows = []
    for k in 'ab':
        o = w / f'{seed}{k}'
        code = f"import sys;sys.argv=['x','--reference-only','--work-dir',{str(o)!r}];sys.path[:0]=[{str(R)!r},{str(R/'tools')!r}];import test_command_exec_parity as c;c.SEED={seed};import test_player_sleeper_wakes_parity as t;c.corpus_module.groups=t.groups;raise SystemExit(c.main())"
        r = subprocess.run([sys.executable, '-c', code], cwd=R, capture_output=True, text=True)
        if not (o / 'vanilla.jsonl').exists(): sys.exit(r.stdout[-3000:] + r.stderr[-3000:])
        rows.append([json.loads(l) for l in (o / 'vanilla.jsonl').read_text(encoding='utf-8').splitlines()])
    assert len(rows[0]) == len(rows[1]) > 50
    diff = [(x['cmd'], y) for x, y in zip(*rows) if d.compare(x, y)]
    n += len(rows[0]); bad += len(diff); print(seed, len(rows[0]), diff[:5])
print(f'total: {n - bad}/{n} java against java'); sys.exit(bool(bad))
