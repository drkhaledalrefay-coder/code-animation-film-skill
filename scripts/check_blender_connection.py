"""Report basic Blender and MCP add-on installation details."""

import os

import bpy


print("Blender version:", bpy.app.version_string)

try:
    scripts_dir = bpy.utils.user_resource("SCRIPTS")
    addons_dir = os.path.join(scripts_dir, "addons") if scripts_dir else ""
    print("Add-on folder:", addons_dir or "not found")
    matching_files = []
    if addons_dir and os.path.isdir(addons_dir):
        for filename in os.listdir(addons_dir):
            if filename.lower().endswith(".py"):
                path = os.path.join(addons_dir, filename)
                try:
                    with open(path, "r", encoding="utf-8", errors="ignore") as addon_file:
                        if "mcp" in addon_file.read().lower():
                            matching_files.append(filename)
                except OSError:
                    pass
    print("Add-on files containing 'mcp':", ", ".join(sorted(matching_files)) or "none found")
except Exception as exc:
    print("Add-on folder check unavailable:", type(exc).__name__)

try:
    cycles = bpy.context.preferences.addons.get("cycles")
    if cycles:
        preferences = cycles.preferences
        try:
            backends = [item.identifier for item in preferences.bl_rna.properties["compute_device_type"].enum_items]
        except Exception:
            backend = getattr(preferences, "compute_device_type", None)
            backends = [backend] if backend else []
        print("Cycles GPU backends:", ", ".join(backends) or "none available")
    else:
        print("Cycles GPU backends: unavailable")
except Exception as exc:
    print("Cycles GPU backends: unavailable ({} )".format(type(exc).__name__))

print("CONNECTION_CHECK_DONE")
