"""Stage 2: add the hollow-bay variant, the Large_Satellite asset and the two SatDeploy scenes to the doors .blend.

    blender -b <stage-1 file>.blend -P src/add_hollow_sat.py -- <out.blend>

Keeps Starship_V4_Doors and the two SSV4_Doors_Space scenes exactly as they were.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ssv4_doors_lib as L
import large_satellite as S
from ssv4_space import build_camera, setup_render

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/workspace/blender-files/starship-v4-cargo-doors.blend"
PREV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "previews")
F_END, FPS = 570, 30          # 19 s
assert "Starship_V4_Doors_Hollow" not in bpy.data.collections, "run this on a stage-1 file (no hollow variant yet)"

# ------------------------------------------------------------------ 1. hollow-bay variant (second asset collection)
HOLLOW = bpy.data.collections.new("Starship_V4_Doors_Hollow")
rigH, rootH, doorsH, hingesH = L.build_ship_with_doors(HOLLOW, hollow=True, prefix="SSV4H", rig_name="SS_V4_Rig_Hollow")
shared = 0
for ob in list(HOLLOW.objects):
    if ob.type != 'MESH':
        continue
    orig = bpy.data.objects.get(ob.name.replace("SSV4H_", "SSV4_", 1))
    if orig is None or orig.type != 'MESH' or orig.data is ob.data:
        continue
    a, b = orig.data, ob.data
    if len(a.vertices) != len(b.vertices) or len(a.polygons) != len(b.polygons):
        continue
    if max((va.co - vb.co).length for va, vb in zip(a.vertices, b.vertices)) > 1e-5:
        continue
    ob.data = a; shared += 1
    if b.users == 0:
        bpy.data.meshes.remove(b)
print("HOLLOW objects", len(HOLLOW.all_objects), "meshes shared with the full variant:", shared)
# the old bay interior of the first variant is not in the hollow one:
assert not any(k in ob.name for ob in HOLLOW.all_objects for k in ("_Cargo_", "CargoBar", "Rack", "Bay_Frame", "BayLight")), "interior leaked"

# ------------------------------------------------------------------ 2. Large_Satellite asset
SAT = bpy.data.collections.new("Large_Satellite")
kc = S.solve_kc(0.90)
satroot, satobs, vol = S.build_satellite(SAT, kc)
V_USE, V_CAV = S.v_use(), S.v_cavity()
bpy.context.view_layer.update()
worst, bad = S.envelope_report(satobs)
print(f"SAT kc={kc:.4f} volume={vol:.1f} m3 V_use={V_USE:.1f} fill={vol / V_USE:.3f} of usable, {vol / V_CAV:.3f} of cavity; "
      f"min slack {worst:.3f} m; envelope violations {len(bad)}")
satroot["height_m"] = S.HS
satroot["usable_volume_fill"] = round(vol / V_USE, 4)
satroot["note"] = "Slides out of the Starship V4 bay along +Y. Base plane at the root, +Z up the axis."

# ------------------------------------------------------------------ 3. scenes
WORLD = bpy.data.worlds["SSV4_Space_Stars"]
LIGHTS = bpy.data.collections["SSV4_Space_Lights"]
S3 = bpy.data.scenes.new("SSV4_SatDeploy_16x9")
S4 = bpy.data.scenes.new("SSV4_SatDeploy_9x16_Portrait")
for sc in (S3, S4):
    for c in (HOLLOW, SAT, LIGHTS):
        sc.collection.children.link(c)

satroot.location = (0, 0, L.SAT_Z0)
sat_hold = L.SAT_Z0

def smooth01(t):
    t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)

# timeline (30 fps, 19 s): f1-45 shut | 45-150 doors open (3.5 s) | 150-195 hold, satellite visible |
# 195-570 satellite floats out | 450-540 doors close once it is clear | 540-570 hold shut
T_SEP, V_SAT, TAU_SEP = 195, 0.05, 45.0                 # m per frame (1.5 m/s), ease-in time constant (frames)
DOOR_KEYS = [(1, 0.0), (45, 0.0), (150, 1.0), (450, 1.0), (540, 0.0), (570, 0.0)]

def sat_pose(f):
    t = max(0.0, f - T_SEP)
    y = V_SAT * (t - TAU_SEP * (1 - math.exp(-t / TAU_SEP)))
    x = 0.8 * smooth01((f - 400) / 170.0)
    rz = math.radians(0.07) * t
    rx = math.radians(4.0) * smooth01((f - 430) / 140.0)
    return Vector((x, y, sat_hold)), (rx, math.radians(1.5) * smooth01((f - 430) / 140.0), rz)

for f in [1, T_SEP] + list(range(T_SEP + 15, F_END + 1, 15)) + [F_END]:
    loc, rot = sat_pose(f)
    satroot.location = loc; satroot.rotation_euler = rot
    satroot.keyframe_insert("location", frame=f); satroot.keyframe_insert("rotation_euler", frame=f)
satroot.animation_data.action.name = "SSV4_SatDeploy_SatRoot"
for f, v in DOOR_KEYS:
    rigH["doors_open"] = v
    rigH.keyframe_insert('["doors_open"]', frame=f)
rigH.animation_data.action.name = "SSV4_SatDeploy_DoorsOpen"
for fc in rigH.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
rigH["doors_open"] = 0.0
loc, rot = sat_pose(1); satroot.location = loc; satroot.rotation_euler = rot

cam3 = build_camera(S3, "SatDeploy_16x9", 40.0, 58.0, (66.0, 64.0), 24.0, 44.0, 20.0, 24.0, -8.0, -4.0, F_END,
                    tgt_xy=((0.0, 2.0), (0.0, 8.0)))
cam4 = build_camera(S4, "SatDeploy_9x16", 30.0, 58.0, (90.0, 92.0), 22.0, 38.0, 16.0, 20.0, 0.0, 0.0, F_END,
                    tgt_xy=((0.0, 2.0), (0.0, 8.0)))
setup_render(S3, cam3, 1920, 1080, "//renders/ssv4_satdeploy_16x9_", WORLD, F_END)
setup_render(S4, cam4, 1080, 1920, "//renders/ssv4_satdeploy_9x16_", WORLD, F_END)
for sc in (S3, S4):
    sc.frame_set(1)

# ------------------------------------------------------------------ 4. asset metadata + thumbnails
def thumb(coll, path, ortho, zc, open_doors=False, az=24):
    s = bpy.data.scenes.new("TMP_Thumb")
    inst = bpy.data.objects.new("inst", None); inst.instance_type = 'COLLECTION'; inst.instance_collection = coll
    s.collection.objects.link(inst)
    cd = bpy.data.cameras.new("thumbcam"); cd.type = 'ORTHO'; cd.ortho_scale = ortho
    cam = bpy.data.objects.new("thumbcam", cd); s.collection.objects.link(cam); s.camera = cam
    a = math.radians(az)
    cam.location = (300 * math.sin(a), 300 * math.cos(a), zc)
    cam.rotation_euler = (Vector((0, 0, zc)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    s.render.engine = 'BLENDER_WORKBENCH'
    s.display.shading.light = 'STUDIO'; s.display.shading.color_type = 'MATERIAL'; s.display.shading.show_cavity = True
    s.render.film_transparent = True
    s.render.resolution_x = s.render.resolution_y = 256
    s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGBA'
    s.render.filepath = path
    if open_doors:
        s.frame_current = 150
    bpy.ops.render.render(write_still=True, scene=s.name)
    bpy.data.objects.remove(inst); bpy.data.objects.remove(cam); bpy.data.scenes.remove(s)
    with bpy.context.temp_override(id=coll):
        bpy.ops.ed.lib_id_load_custom_preview(filepath=path)

HOLLOW.asset_mark()
HOLLOW.asset_data.description = ("Starship V4 ship (~70 m) with clamshell cargo doors and a clean hollow payload bay: no decks, racks, "
                                 "cargo or cargo bar. Animate SS_V4_Rig_Hollow['doors_open'] 0-1. Shares meshes with Starship_V4_Doors.")
for t in ("Starship", "SpaceX", "V4", "Ship", "Cargo doors", "Rig", "Hollow bay"):
    HOLLOW.asset_data.tags.new(t)
SAT.asset_mark()
SAT.asset_data.description = (f"Large foil-wrapped comsat, {S.HS:.1f} m tall: bus, folded solar-array stacks, radiators, stowed dishes, "
                              f"payload adapter. Sized to fill ~{100 * vol / V_USE:.0f}% of the usable Starship V4 hollow-bay volume. Root = base plane, +Z up.")
for t in ("Satellite", "Spacecraft", "Payload", "Starship V4"):
    SAT.asset_data.tags.new(t)
os.makedirs(PREV, exist_ok=True)
thumb(HOLLOW, os.path.join(PREV, "asset_thumb_Starship_V4_Doors_Hollow.png"), 78, 36, True, 24)
thumb(SAT, os.path.join(PREV, "asset_thumb_Large_Satellite.png"), 22, S.HS / 2, False, 30)
for sc in (S3, S4):
    sc.frame_set(1)

# ------------------------------------------------------------------ 5. save
bpy.context.window.scene = bpy.data.scenes["SSV4_Doors_Space_16x9"]
try:
    bpy.ops.file.pack_all()
except RuntimeError:
    pass
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("SAVED", OUT, os.path.getsize(OUT))
