"""Live bridge: Blender GUI polls inbox/ for .py files, runs them on the main thread,
moves them to done/, and appends results to log.txt. Start with:
  blender.exe --factory-startup --python bridge.py
"""
import bpy, os, glob, shutil, traceback, datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
INBOX = os.path.join(ROOT, "inbox")
DONE = os.path.join(ROOT, "done")
LOG = os.path.join(ROOT, "log.txt")
for d in (INBOX, DONE):
    os.makedirs(d, exist_ok=True)

NS = {"bpy": bpy, "BRIDGE_ROOT": ROOT}


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.datetime.now():%H:%M:%S}] {msg}\n")


def poll():
    for path in sorted(glob.glob(os.path.join(INBOX, "*.py"))):
        name = os.path.basename(path)
        try:
            with open(path, encoding="utf-8") as f:
                code = f.read()
            exec(compile(code, path, "exec"), NS)
            log(f"OK {name}")
        except Exception:
            log(f"FAIL {name}\n{traceback.format_exc()}")
        shutil.move(path, os.path.join(DONE, name))
    return 0.4


bpy.app.timers.register(poll, first_interval=1.0, persistent=True)
log("bridge started")
