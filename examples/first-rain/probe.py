import bpy
p=bpy.context.preferences.addons['cycles'].preferences
for t in ('OPTIX','CUDA'):
    try:
        p.compute_device_type=t; p.get_devices()
        print(t,[ (d.name,d.type) for d in p.devices])
    except Exception as e: print(t,'ERR',e)
print(bpy.app.version_string)
