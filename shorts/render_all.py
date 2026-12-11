#!/usr/bin/env python3
"""Renders many stories in one go (skips ones already in out\\).
   python render_all.py 7 9        -> story7, story8, story9   (one day = 3 stories)
   python render_all.py 7 36       -> everything from story7 to story36
   python render_all.py story7     -> one story (name prefix)
   add --demo or other shorts.py options at the end, e.g.  python render_all.py 7 9 --demo"""
import subprocess, sys
from pathlib import Path
a = sys.argv[1:]
if len(a) >= 2 and a[0].isdigit() and a[1].isdigit():
    names = [f"story{n}" for n in range(int(a[0]), int(a[1]) + 1)]; extra = a[2:]
else:
    pre = a[0] if a else "story"; names = sorted(p.stem for p in Path("stories").glob(pre + "*.json")); extra = a[1:]
force = "--force" in extra
extra = [e for e in extra if e != "--force"]
for n in names:
    p = Path("stories") / f"{n}.json"
    if not p.exists(): print("missing:", p); continue
    outp = Path("out") / f"{n}.mp4"
    if outp.exists() and not force: print("skip (already rendered):", n); continue
    if outp.exists() and force: outp.unlink()
    print("==== rendering", n, flush=True)
    if subprocess.run([sys.executable, "shorts.py", str(p), *extra]).returncode: print("FAILED:", n)
