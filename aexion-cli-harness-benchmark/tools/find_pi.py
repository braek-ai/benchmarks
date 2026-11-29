"""Locate the pi executable on this machine."""
import os
import shutil
import subprocess

HOME = os.path.expanduser("~")

candidates = [
    os.path.join(HOME, "AppData", "Roaming", "npm", "pi.cmd"),
    os.path.join(HOME, "AppData", "Roaming", "npm", "pi.ps1"),
    os.path.join(HOME, "AppData", "Roaming", "npm", "pi"),
    os.path.join(HOME, "AppData", "Roaming", "npm", "pi.exe"),
    os.path.join(HOME, ".local", "bin", "pi"),
    os.path.join(HOME, ".local", "bin", "pi.exe"),
    os.path.join(HOME, "scoop", "shims", "pi.exe"),
    os.path.join(HOME, "AppData", "Local", "Programs", "pi", "pi.exe"),
]

print("=== 1. Candidate paths ===")
for c in candidates:
    print(("FOUND  " if os.path.exists(c) else "missing") + "  " + c)

print()
print("=== 2. shutil.which ===")
for name in ("pi", "pi.exe", "pi.cmd"):
    print(name, "->", shutil.which(name))

print()
print("=== 3. npm global root (if npm exists) ===")
npm = shutil.which("npm")
print("npm ->", npm)
if npm:
    try:
        out = subprocess.run([npm, "root", "-g"], capture_output=True, text=True, timeout=30)
        print("npm root -g:", out.stdout.strip())
        root = out.stdout.strip()
        if root and os.path.isdir(root):
            for entry in os.listdir(root):
                if "pi" in entry.lower():
                    print("  pkg:", entry)
    except Exception as e:
        print("npm failed:", e)

print()
print("=== 4. Search AppData\\Roaming\\npm for pi* ===")
npm_dir = os.path.join(HOME, "AppData", "Roaming", "npm")
if os.path.isdir(npm_dir):
    for entry in sorted(os.listdir(npm_dir)):
        if entry.lower().startswith("pi"):
            print("  ", entry)
else:
    print("  (no npm dir)")

print()
print("=== 5. Search .pi\\agent\\bin ===")
bin_dir = os.path.join(HOME, ".pi", "agent", "bin")
if os.path.isdir(bin_dir):
    for entry in sorted(os.listdir(bin_dir)):
        print("  ", entry)
else:
    print("  (no dir)")
