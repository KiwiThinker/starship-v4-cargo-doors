"""Stage 3: add the Starship V4 Starlab carrier, a launch-configured linked copy of Starlab and the two
Starlab-deploy scenes to the doors .blend.

    blender -b <stage-2 file>.blend -P src/add_starlab_variant.py -- <out.blend> [<starlab-asset.blend>]

Keeps Starship_V4_Doors, Starship_V4_Doors_Hollow, Large_Satellite and the four existing scenes exactly as they were.
"""
import bpy, math, os, sys
from mathutils import Vector, Matrix, Euler
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import starship_asset as sa
import ssv4_starlab_lib as SL
import sl_launch as SLL
from ssv4_space import build_camera, setup_render

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else "/workspace/blender-files/starship-v4-cargo-doors.blend"
STARLAB_BLEND = argv[1] if len(argv) > 1 else "/workspace/projects/starlab-asset/blend/starlab-asset.blend"
PREV = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "previews")
assert "Starship_V4_Starlab" not in bpy.data.collections, "run this on a stage-2 file (no Starlab variant yet)"
assert "Starship_V4_Doors_Hollow" in bpy.data.collections, "run add_hollow_sat.py first"
before = {c.name for c in bpy.data.collections} | {s.name for s in bpy.data.scenes}

# ====================================================================== timeline (30 fps, 900 frames = 30 s)
FPS, F_END = 30, 900
DOOR_KEYS = [(1, 0.0), (45, 0.0), (195, 1.0), (600, 1.0), (750, 0.0), (F_END, 0.0)]
T_SEP = 255                     # latches release, Starlab lifts 6 cm and is pushed out along +Y
V_OUT, TAU_SEP = 0.075, 45.0    # 2.25 m/s drift after an eased start (illustrative; a real release would be far slower)
LIFT = 0.06
F_ROT0 = 430                    # gentle tumble begins once clear
RADS = (540, 660)               # petal radiators deploy
ARRAYS = (600, 780)             # solar arrays unfold
ARM = (780, 870)                # robotic arm unfolds from its cone stowage
CG_LOCAL = 8.0                  # pivot of the drift/rotation (about the station's mid-height)

def smooth01(t):
    t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)

def s_out(f):
    t = max(0.0, f - T_SEP)
    return V_OUT * (t - TAU_SEP * (1 - math.exp(-t / TAU_SEP)))

def carrier_pose(f):
    loc = Vector((0.0, s_out(f), SL.SL_Z0 + CG_LOCAL + LIFT * smooth01((f - T_SEP) / 20.0)))
    k = smooth01((f - F_ROT0) / (F_END - F_ROT0))
    rot = (math.radians(-10.0) * k, math.radians(4.0) * k, math.radians(8.0) * k)
    return loc, rot

F_CLEAR = next(f for f in range(T_SEP, F_END) if s_out(f) > SL.R + 3.97 + SL.GAP_MIN)   # whole station past the skin line

# ====================================================================== 1. the ship variant
SHIP = bpy.data.collections.new("Starship_V4_Starlab")
rig, sroot, doors, hinges, M = SL.build_starlab_carrier(SHIP)
print("SHIP objects", len(SHIP.all_objects))

# ====================================================================== 2. Starlab: appended asset + launch copy
SLL.append_starlab(STARLAB_BLEND)
root, LAUNCH, obmap = SLL.make_launch_copy()
obs = SLL.launch_config(root, LAUNCH)
carrier = bpy.data.objects.new("Starlab_Launch_Carrier", None); LAUNCH.objects.link(carrier)
carrier.empty_display_type = 'SPHERE'; carrier.empty_display_size = 1.0
carrier["note"] = "Drift / rotation pivot for the launch copy (station mid-height). Starlab_Root_Launch is its child."
root.parent = carrier
root.location = (0.0, 0.0, -CG_LOCAL)
root.rotation_euler = (0.0, 0.0, math.pi)          # nadir side (windows, port cover) faces the doors (+Y)
carrier.location = (0.0, 0.0, SL.SL_Z0 + CG_LOCAL)

# ====================================================================== 3. launch latches sized to the stowed station
tmp = bpy.data.scenes.new("TMP_Fit"); tmp.collection.children.link(LAUNCH)
bpy.context.window.scene = tmp
tmp.frame_set(1); bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
sl_mesh = [o for o in LAUNCH.all_objects if o.type == 'MESH']
pts = []
for o in sl_mesh:
    e = o.evaluated_get(dg); me = e.to_mesh()
    pts += [e.matrix_world @ v.co for v in me.vertices]
    e.to_mesh_clear()
spots = []
for phi in (math.radians(40), math.radians(-40)):
    d, t = sa.d_phi(phi), sa.t_phi(phi)
    for zl in (0.35, 7.25):
        z = SL.SL_Z0 + zl
        near = [p for p in pts if abs(p.z - z) < 0.25 and abs(p.dot(t)) < 0.33 and p.dot(d) > 0]
        rmax = max(p.dot(d) for p in near)
        spots.append((phi, z, rmax + 0.02))
print("LATCH faces (phi deg, z, r_face):", [(round(math.degrees(a)), round(z, 2), round(r, 3)) for a, z, r in spots])
SL.build_latches("SSV4SL", SHIP, sroot, M, spots)
bpy.data.scenes.remove(tmp)

# ====================================================================== 4. animation
for f, v in DOOR_KEYS:
    rig["doors_open"] = v; rig.keyframe_insert('["doors_open"]', frame=f)
rig.animation_data.action.name = "SSV4_StarlabDeploy_DoorsOpen"
for fc in rig.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = 'LINEAR'
rig["doors_open"] = 0.0
frames = sorted(set([1, T_SEP] + list(range(T_SEP + 5, T_SEP + 60, 5)) + list(range(T_SEP + 60, F_END + 1, 10)) + [F_END]))
for f in frames:
    loc, rot = carrier_pose(f)
    carrier.location = loc; carrier.rotation_euler = rot
    carrier.keyframe_insert("location", frame=f); carrier.keyframe_insert("rotation_euler", frame=f)
carrier.animation_data.action.name = "SSV4_StarlabDeploy_Carrier"

def key(prop, frame, value):
    root[prop] = float(value); root.keyframe_insert(f'["{prop}"]', frame=frame)
for prop, (a, b) in (("radiators_deploy", RADS), ("arrays_deploy", ARRAYS), ("arm_deploy", ARM)):
    key(prop, 1, 0.0); key(prop, a, 0.0); key(prop, b, 1.0)
root.animation_data.action.name = "SSV4_StarlabDeploy_StationProps"
for fc in root.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = 'BEZIER'; kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
for p in ("radiators_deploy", "arrays_deploy", "arm_deploy"):
    root[p] = 0.0
loc, rot = carrier_pose(1); carrier.location = loc; carrier.rotation_euler = rot

# ====================================================================== 5. scenes, cameras, markers
WORLD = bpy.data.worlds["SSV4_Space_Stars"]
LIGHTS = bpy.data.collections["SSV4_Space_Lights"]
S5 = bpy.data.scenes.new("SSV4_StarlabDeploy_16x9")
S6 = bpy.data.scenes.new("SSV4_StarlabDeploy_9x16_Portrait")
for sc in (S5, S6):
    for c in (SHIP, LAUNCH, LIGHTS):
        sc.collection.children.link(c)
CAM16 = dict(lens=30.0, tgt_z=59.0, dist=(54.0, 120.0), az=(32.0, 52.0), el=(10.0, 24.0), roll=(-6.0, -3.0), tgt=((0.0, 3.0), (0.0, 24.0)))
CAM9 = dict(lens=24.0, tgt_z=58.0, dist=(62.0, 150.0), az=(32.0, 18.0), el=(26.0, 50.0), roll=(0.0, 0.0), tgt=((0.0, 4.0), (0.0, 22.0)))
cams = []
for sc, tag, c in ((S5, "StarlabDeploy_16x9", CAM16), (S6, "StarlabDeploy_9x16", CAM9)):
    cams.append(build_camera(sc, tag, c["lens"], c["tgt_z"], c["dist"], c["az"][0], c["az"][1], c["el"][0], c["el"][1],
                             c["roll"][0], c["roll"][1], F_END, tgt_xy=c["tgt"]))
setup_render(S5, cams[0], 1920, 1080, "//renders/ssv4_starlab_deploy_16x9_", WORLD, F_END)
setup_render(S6, cams[1], 1080, 1920, "//renders/ssv4_starlab_deploy_9x16_", WORLD, F_END)
MARKERS = [(1, "doors_shut"), (45, "doors_opening"), (195, "doors_open"), (T_SEP, "separation"), (F_CLEAR, "clear_of_bay"),
           (F_ROT0, "gentle_rotation"), (RADS[0], "radiators_deploy"), (ARRAYS[0], "arrays_deploy+doors_closing"),
           (750, "doors_shut_again"), (ARM[0], "arm_deploy"), (ARM[1], "fully_deployed"), (F_END, "end")]
for sc in (S5, S6):
    for f, nm in MARKERS:
        sc.timeline_markers.new(nm, frame=f)
    sc.frame_set(1)
txt = bpy.data.texts.new("SSV4_StarlabDeploy_Shots")
txt.write("Starlab deploy from the Starship V4 Starlab carrier (30 fps, %d frames = %.0f s)\n" % (F_END, F_END / FPS))
for f, nm in MARKERS:
    txt.write(f"  f{f:4d}  {f / FPS:5.1f} s  {nm}\n")
txt.write("Rig: SS_V4_Starlab_Rig['doors_open'] 0-1 (open_angle_deg 165). Station: Starlab_Root_Launch props "
          "radiators_deploy / arrays_deploy / arm_deploy; drift on Starlab_Launch_Carrier.\n")

# ====================================================================== 6. asset metadata, thumbnail, save
SHIP.asset_mark()
SHIP.asset_data.description = (f"Starship V4 'Starlab carrier' (our design guess, {SL.H:.2f} m): copy of the SatDeploy nose-bay design "
                               f"(V4 tanks, 18.5 m ogive nose) with a {SL.STRETCH:.1f} m longer payload section, a bay from Z {SL.Z0:.2f} "
                               f"(0.15 m above the forward dome) into the nose cone, and two wide clamshell doors cut into the nose on straight "
                               f"hinges tangent to the ogive. Animate SS_V4_Starlab_Rig['doors_open'] 0-1. Starlab rides with its aft face at "
                               f"Z {SL.SL_Z0:.2f} and slides out along +Y.")
for t in ("Starship", "SpaceX", "V4", "Ship", "Cargo doors", "Rig", "Starlab", "Space station"):
    SHIP.asset_data.tags.new(t)

def thumb(coll, path, ortho, zc, frame=None, az=24):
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
    bpy.context.window.scene = s
    if frame:
        s.frame_set(frame)
    bpy.ops.render.render(write_still=True, scene=s.name)
    bpy.data.objects.remove(inst); bpy.data.objects.remove(cam); bpy.data.scenes.remove(s)
    with bpy.context.temp_override(id=coll):
        bpy.ops.ed.lib_id_load_custom_preview(filepath=path)

os.makedirs(PREV, exist_ok=True)
rig["doors_open"] = 1.0
rig_action = rig.animation_data.action; rig.animation_data.action = None
thumb(SHIP, os.path.join(PREV, "asset_thumb_Starship_V4_Starlab.png"), SL.H * 1.08, SL.H / 2, None, 30)
rig.animation_data.action = rig_action; rig["doors_open"] = 0.0
for sc in (S5, S6):
    bpy.context.window.scene = sc; sc.frame_set(1)

after = {c.name for c in bpy.data.collections} | {s.name for s in bpy.data.scenes}
print("NEW datablocks:", sorted(after - before))
bpy.context.window.scene = bpy.data.scenes["SSV4_Doors_Space_16x9"]
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print("F_CLEAR", F_CLEAR, "s(F_END) %.1f m" % s_out(F_END))
print("SAVED", OUT, os.path.getsize(OUT))
