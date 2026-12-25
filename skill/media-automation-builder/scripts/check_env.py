"""Report what this computer can do. Changes nothing. Run it with the Python the project will use."""
import importlib.metadata as md
import os
import shutil
import subprocess
import sys

missing = []
print(f"python       {sys.version.split()[0]}  {sys.executable}")
for name in ("playwright", "jinja2", "pillow", "pyyaml", "pytest"):
    try:
        print(f"{name:12} {md.version(name)}")
    except md.PackageNotFoundError:
        print(f"{name:12} MISSING (pip install -r requirements.txt)")
        missing.append(name)
for module, needed in (("numpy", "numpy"), ("cv2", "opencv-python-headless")):
    try:
        print(f"{module:12} {__import__(module).__version__}")
    except ImportError:
        print(f"{module:12} MISSING (pip install {needed}; for cinematic posters and edits)")
        missing.append(module)
for name in ("ffmpeg", "ffprobe"):
    if shutil.which(name):
        first = subprocess.run([name, "-version"], capture_output=True, text=True).stdout.split("\n")[0]
        print(f"{name:12} {' '.join(first.split()[2:3])}")
    else:
        print(f"{name:12} MISSING (needed for videos)")
        missing.append(name)
if "playwright" not in missing:
    from playwright.sync_api import Error, sync_playwright
    with sync_playwright() as p:
        wanted = os.environ.get("MEDIAKIT_BROWSER")
        for options in [{"executable_path": wanted}] if wanted else [{"channel": "msedge"}, {"channel": "chrome"}, {}]:
            try:
                b = p.chromium.launch(**options)
            except Error:
                continue
            print(f"browser      {next(iter(options.values()), 'playwright chromium')} {b.version}")
            b.close()
            break
        else:
            print("browser      MISSING (install Edge or Chrome, or set MEDIAKIT_BROWSER)")
            missing.append("browser")
try:
    print(f"piper        {md.version('piper-tts')} (optional computer voice; also needs a voice file)")
except md.PackageNotFoundError:
    print("piper        not installed (optional computer voice)")
print(f"free disk    {shutil.disk_usage('.').free / 1e9:.0f} GB")
raise SystemExit(1 if missing else 0)
