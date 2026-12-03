"""Workbench debug views of the nose: blender -b file -P src/debug_views.py -- outdir open az1,az2,..  [tz] [ortho]"""
import bpy, math, os, sys
from mathutils import Vector
a = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(a[0]); os.makedirs(OUT, exist_ok=True)
o = float(a[1]); azs = [float(x) for x in a[2].split(",")]
tz = float(a[3]) if len(a) > 3 else 58.0
osc = float(a[4]) if len(a) > 4 else 24.0
el = float(a[5]) if len(a) > 5 else 8.0
rig = bpy.data.objects["SS_V4_Rig"]; rig.animation_data.action = None
s = bpy.data.scenes["SSV4_Doors_Space_16x9"]
for c in s.collection.children:
    if c.name.startswith("SSV4_Test"):
        c.hide_render = True
rig["doors_open"] = o; rig.update_tag(); s.frame_set(1)
cd = bpy.data.cameras.new("dbg"); cd.type = 'ORTHO'; cd.ortho_scale = osc
cam = bpy.data.objects.new("dbg", cd); s.collection.objects.link(cam); s.camera = cam
s.render.engine = 'BLENDER_WORKBENCH'
s.display.shading.light = 'STUDIO'; s.display.shading.color_type = 'MATERIAL'; s.display.shading.show_cavity = True
s.render.resolution_x, s.render.resolution_y = 900, 900
s.render.image_settings.file_format = 'PNG'
for az in azs:
    r = math.radians(az)
    cam.location = (200 * math.sin(r), 200 * math.cos(r), tz + el)
    cam.rotation_euler = (Vector((0, 0, tz)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    s.render.filepath = os.path.join(OUT, f"dbg_o{o:.2f}_az{int(az)}_z{int(tz)}.png")
    bpy.ops.render.render(write_still=True, scene=s.name)
