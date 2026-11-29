"""Run pi --help and pi --version via subprocess (pi is not on the safe list)."""
import subprocess

PI = r"C:\Users\<user>\AppData\Roaming\npm\pi.cmd"

for args in (["--help"], ["--version"]):
    print("=" * 70)
    print("pi", " ".join(args))
    print("=" * 70)
    try:
        r = subprocess.run([PI] + args, capture_output=True, text=True,
                           timeout=60, shell=True)
        print("--- stdout ---")
        print(r.stdout)
        print("--- stderr ---")
        print(r.stderr)
        print("exit:", r.returncode)
    except Exception as e:
        print("FAILED:", e)
    print()
