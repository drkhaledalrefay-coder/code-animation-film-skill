"""Shared portable paths and project configuration."""
import json, os, shutil, sys
from pathlib import Path

def repo_root():
    return Path(__file__).resolve().parent.parent

def find_blender():
    value = os.environ.get("BLENDER")
    if value and Path(value).is_file(): return str(Path(value))
    roots = Path(r"C:\Program Files\Blender Foundation")
    candidates = sorted(roots.glob("Blender 5.*\\blender.exe"), key=lambda p: p.parent.name, reverse=True) if roots.exists() else []
    candidates += [Path("/Applications/Blender.app/Contents/MacOS/Blender")]
    for p in candidates:
        if p.is_file(): return str(p)
    found = shutil.which("blender")
    if found: return found
    raise SystemExit("Blender 5.x was not found. Set BLENDER to its executable or install Blender.")

def audio_dir():
    return Path(os.environ.get("AUDIO_SAMPLES_DIR", repo_root() / "audio" / "vsco"))

def load_film_config():
    return json.loads((repo_root() / "film.json").read_text(encoding="utf-8"))
