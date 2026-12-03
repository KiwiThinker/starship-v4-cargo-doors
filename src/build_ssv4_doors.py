"""Build starship-v4-cargo-doors.blend: the Starship_V4_Doors asset + two space test scenes.

    blender -b --factory-startup -P src/build_ssv4_doors.py -- /workspace/blender-files/starship-v4-cargo-doors.blend
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ssv4_doors_lib as L
from ssv4_space import star_world, build_camera, setup_render

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/workspace/blender-files/starship-v4-cargo-doors.blend"
FPS, F_END = 30, 360
# doors_open keys: hold shut 0-2 s, open 2-5 s, hold open 5-8 s, close 8-11 s, hold 11-12 s
DOOR_KEYS = [(1, 0.0), (60, 0.0), (150, 1.0), (240, 1.0), (330, 0.0), (360, 0.0)]

# ------------------------------------------------------------------ clean start
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
for c in list(bpy.data.collections):
    bpy.data.collections.remove(c)
S1 = bpy.context.scene; S1.name = "SSV4_Doors_Space_16x9"
S2 = bpy.data.scenes.new("SSV4_Doors_Space_9x16_Portrait")

# ------------------------------------------------------------------ the asset
ASSET = bpy.data.collections.new("Starship_V4_Doors")
for s in (S1, S2):
    s.collection.children.link(ASSET)
rig, root, doors, hinges = L.build_ship_with_doors(ASSET)

# test animation: keyframe ONLY doors_open (linear keys; the driver's smoothstep gives the ease)
for f, v in DOOR_KEYS:
    rig["doors_open"] = v
    rig.keyframe_insert('["doors_open"]', frame=f)
act = rig.animation_data.action; act.name = "SSV4_Test_DoorsOpen"
for fc in act.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
rig["doors_open"] = 0.0

# ------------------------------------------------------------------ space: stars world, Sun, earthshine
WORLD = star_world()
LIGHTS = bpy.data.collections.new("SSV4_Space_Lights")
for s in (S1, S2):
    s.collection.children.link(LIGHTS)
sun = bpy.data.objects.new("SSV4_Sun", bpy.data.lights.new("SSV4_Sun", 'SUN')); LIGHTS.objects.link(sun)
sun.data.energy = 5.0; sun.data.angle = math.radians(0.53); sun.data.color = (1.0, 0.985, 0.96)
to_sun = Vector((math.sin(math.radians(-35)), math.cos(math.radians(-35)), 0.55)).normalized()
sun.rotation_mode = 'QUATERNION'; sun.rotation_quaternion = (-to_sun).to_track_quat('-Z', 'Y')
fill = bpy.data.objects.new("SSV4_Earthshine", bpy.data.lights.new("SSV4_Earthshine", 'SUN')); LIGHTS.objects.link(fill)
fill.data.energy = 0.25; fill.data.use_shadow = False; fill.data.color = (0.55, 0.72, 1.0)
fill.rotation_mode = 'QUATERNION'; fill.rotation_quaternion = Vector((0.2, -0.3, 1.0)).normalized().to_track_quat('-Z', 'Y')

cam1 = build_camera(S1, "16x9", 35.0, 55.0, (60.0, 54.0), 14.0, 30.0, 10.0, 14.0, -22.0, -16.0, F_END)
cam2 = build_camera(S2, "9x16", 30.0, 37.0, (104.0, 96.0), 16.0, 30.0, 14.0, 18.0, 0.0, 0.0, F_END)
setup_render(S1, cam1, 1920, 1080, "//renders/ssv4_doors_space_16x9_", WORLD, F_END)
setup_render(S2, cam2, 1080, 1920, "//renders/ssv4_doors_space_9x16_", WORLD, F_END)

# ------------------------------------------------------------------ asset metadata + preview
ASSET.asset_mark()
ad = ASSET.asset_data
ad.description = ("SpaceX Starship V4 ship (~70 m, 9 m, 3 Raptor SL + 6 RVac) with clamshell cargo-bay doors. "
                  "Animate SS_V4_Rig['doors_open'] 0-1. Base at Z=0, tiles face -Y, doors on the leeward +Y side.")
for t in ("Starship", "SpaceX", "V4", "Ship", "Cargo doors", "Rig"):
    ad.tags.new(t)

def asset_preview(path):
    s = bpy.data.scenes.new("TMP_Thumb")
    inst = bpy.data.objects.new("inst", None); inst.instance_type = 'COLLECTION'; inst.instance_collection = ASSET
    s.collection.objects.link(inst)
    cd = bpy.data.cameras.new("thumbcam"); cd.type = 'ORTHO'; cd.ortho_scale = 78
    cam = bpy.data.objects.new("thumbcam", cd); s.collection.objects.link(cam); s.camera = cam
    a = math.radians(24)
    cam.location = (300 * math.sin(a), 300 * math.cos(a), 36)
    cam.rotation_euler = (Vector((0, 0, 36)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    s.render.engine = 'BLENDER_WORKBENCH'
    s.display.shading.light = 'STUDIO'; s.display.shading.color_type = 'MATERIAL'; s.display.shading.show_cavity = True
    s.render.film_transparent = True
    s.render.resolution_x = s.render.resolution_y = 256
    s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGBA'
    s.render.filepath = path
    rig["doors_open"] = 1.0; rig.update_tag(); S1.frame_set(150)
    bpy.ops.render.render(write_still=True, scene=s.name)
    rig["doors_open"] = 0.0; S1.frame_set(1)
    bpy.data.objects.remove(inst); bpy.data.objects.remove(cam); bpy.data.scenes.remove(s)
    try:
        with bpy.context.temp_override(id=ASSET):
            bpy.ops.ed.lib_id_load_custom_preview(filepath=path)
        print("ASSET PREVIEW SET")
    except Exception as e:
        print("ASSET PREVIEW FAIL", e)

thumb = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "previews", "asset_thumb_Starship_V4_Doors.png")
try:
    asset_preview(thumb)
except Exception as e:
    print("THUMB FAIL", e)

bpy.context.window.scene = S1 if bpy.context.window else None
S1.frame_set(1)
try:
    bpy.ops.file.pack_all()
except RuntimeError:
    pass
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("SAVED", OUT)
