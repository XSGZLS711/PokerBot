"""Build the tournament submission: dist/submission.zip with main.py at its root.

    .venv/bin/python tools/package.py [--src bot] [--out dist/submission.zip]

Only .py files are included (no caches), and the zip is then checked for the
tournament limits (<= 300 files, <= 20 MB unpacked) and for stray imports
outside the standard library / numpy / macpoker.
"""
import argparse
import ast
import os
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ALLOWED = set(sys.stdlib_module_names) | {"numpy", "macpoker", "brain"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=os.path.join(ROOT, "bot"))
    ap.add_argument("--out", default=os.path.join(ROOT, "dist", "submission.zip"))
    ap.add_argument("--check", action="store_true", help="unzip into a clean dir and play a game over the real protocol")
    a = ap.parse_args()
    src = os.path.abspath(a.src)
    files = []
    for base, dirs, names in os.walk(src):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        files += [os.path.join(base, n) for n in names
                  if (n.endswith(".py") and n != "_devtune.py") or n == "README.md"]
    files.sort()
    assert os.path.exists(os.path.join(src, "main.py")), "main.py missing"

    bad = []
    for f in (f for f in files if f.endswith(".py")):
        tree = ast.parse(open(f).read(), f)
        for node in ast.walk(tree):
            mods = []
            if isinstance(node, ast.Import):
                mods = [n.name.split(".")[0] for n in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                mods = [node.module.split(".")[0]]
            bad += [(os.path.relpath(f, src), m) for m in mods if m not in ALLOWED]
    if bad:
        sys.exit(f"disallowed imports: {bad}")

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with zipfile.ZipFile(a.out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            z.write(f, os.path.relpath(f, src))
    size = sum(os.path.getsize(f) for f in files)
    assert len(files) <= 300 and size <= 20 * 2**20
    print(f"wrote {a.out}: {len(files)} files, {size / 1024:.0f} KB unpacked")
    for f in files:
        print("  ", os.path.relpath(f, src))
    if a.check:
        smoke_test(a.out)


def smoke_test(zip_path):
    """Run the zipped bot from an empty directory against house bots, as a subprocess."""
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(tmp)
        assert os.path.exists(os.path.join(tmp, "main.py")), "main.py is not at the zip root"
        cmd = [os.path.join(ROOT, ".venv", "bin", "macpoker"), "play", os.path.join(tmp, "main.py"),
               "house:call", "house:random", "house:allin", "house:checkfold",
               "--deals", "100", "--subprocess", "--seed", "smoke"]
        env = dict(os.environ, PYTHONPATH="", POKERBOT_TUNE="")
        out = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=tmp)
        print(out.stdout.strip())
        bad = [l for l in (out.stdout + out.stderr).splitlines() if any(k in l for k in ("Traceback", "error", "TLE", "RTE", "PV"))]
        if out.returncode != 0 or bad:
            sys.exit(f"SMOKE TEST FAILED:\n{out.stderr[-1500:]}\n{bad}")
        print("smoke test passed: all verdicts OK, no errors")


if __name__ == "__main__":
    main()
