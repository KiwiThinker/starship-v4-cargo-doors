"""Build starship-v4-cargo-doors.blend: the Starship_V4_Doors asset + two space test scenes.

    blender -b --factory-startup -P src/build_ssv4_doors.py -- /workspace/blender-files/starship-v4-cargo-doors.blend
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ssv4_doors_lib as L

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
def star_world():
    w = bpy.data.worlds.new("SSV4_Space_Stars"); w.use_nodes = True
    nt = w.node_tree; N = nt.nodes; Lk = nt.links.new
    bg = N["Background"]
    tc = N.new("ShaderNodeTexCoord")
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = 300.0; vo.inputs["Randomness"].default_value = 1.0
    Lk(tc.outputs["Generated"], vo.inputs["Vector"])
    sep = N.new("ShaderNodeSeparateColor"); Lk(vo.outputs["Color"], sep.inputs[0])
    keep = N.new("ShaderNodeMath"); keep.operation = 'GREATER_THAN'; keep.inputs[1].default_value = 0.982
    Lk(sep.outputs[0], keep.inputs[0])
    size = N.new("ShaderNodeMapRange"); size.interpolation_type = 'SMOOTHSTEP'
    size.inputs["From Min"].default_value = 0.0; size.inputs["From Max"].default_value = 0.09
    size.inputs["To Min"].default_value = 1.0; size.inputs["To Max"].default_value = 0.0
    Lk(vo.outputs["Distance"], size.inputs["Value"])
    br = N.new("ShaderNodeMath"); br.operation = 'POWER'; br.inputs[1].default_value = 4.0; Lk(sep.outputs[1], br.inputs[0])
    br2 = N.new("ShaderNodeMath"); br2.operation = 'MULTIPLY_ADD'; Lk(br.outputs[0], br2.inputs[0])
    br2.inputs[1].default_value = 40.0; br2.inputs[2].default_value = 4.0
    m1 = N.new("ShaderNodeMath"); m1.operation = 'MULTIPLY'; Lk(keep.outputs[0], m1.inputs[0]); Lk(size.outputs[0], m1.inputs[1])
    m2 = N.new("ShaderNodeMath"); m2.operation = 'MULTIPLY'; Lk(m1.outputs[0], m2.inputs[0]); Lk(br2.outputs[0], m2.inputs[1])
    lp = N.new("ShaderNodeLightPath")
    bg.inputs["Color"].default_value = (0.92, 0.95, 1.0, 1)
    Lk(m2.outputs[0], bg.inputs["Strength"])
    # what the steel reflects (never seen directly): dim space above, blue Earth glow below
    sepz = N.new("ShaderNodeSeparateXYZ"); Lk(tc.outputs["Generated"], sepz.inputs[0])
    gz = N.new("ShaderNodeMapRange"); gz.inputs["From Min"].default_value = -0.35; gz.inputs["From Max"].default_value = 0.25
    Lk(sepz.outputs["Z"], gz.inputs["Value"])
    gm = N.new("ShaderNodeMix"); gm.data_type = 'RGBA'
    gm.inputs[6].default_value = (0.11, 0.17, 0.28, 1); gm.inputs[7].default_value = (0.012, 0.013, 0.017, 1)
    Lk(gz.outputs["Result"], gm.inputs[0])
    env = N.new("ShaderNodeBackground"); Lk(gm.outputs[2], env.inputs["Color"]); env.inputs["Strength"].default_value = 1.0
    mx = N.new("ShaderNodeMixShader"); Lk(lp.outputs["Is Camera Ray"], mx.inputs[0])
    Lk(env.outputs[0], mx.inputs[1]); Lk(bg.outputs[0], mx.inputs[2])
    Lk(mx.outputs[0], N["World Output"].inputs["Surface"])
    return w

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

def earth_materials():
    if bpy.data.materials.get("SSV4_Earth"):
        return bpy.data.materials["SSV4_Earth"], bpy.data.materials["SSV4_Earth_Atmos"]
    m = bpy.data.materials.new("SSV4_Earth"); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new; b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    land = N.new("ShaderNodeTexNoise"); land.inputs["Scale"].default_value = 14.0; land.inputs["Detail"].default_value = 8
    Lk(tc.outputs["Generated"], land.inputs["Vector"])
    lr = N.new("ShaderNodeMapRange"); lr.inputs["From Min"].default_value = 0.55; lr.inputs["From Max"].default_value = 0.58
    Lk(land.outputs["Fac"], lr.inputs["Value"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = (0.010, 0.035, 0.10, 1); mix.inputs[7].default_value = (0.10, 0.09, 0.05, 1)
    Lk(lr.outputs["Result"], mix.inputs[0])
    cl = N.new("ShaderNodeTexNoise"); cl.inputs["Scale"].default_value = 60.0; cl.inputs["Detail"].default_value = 10
    cl.inputs["Roughness"].default_value = 0.6
    Lk(tc.outputs["Generated"], cl.inputs["Vector"])
    cr = N.new("ShaderNodeMapRange"); cr.inputs["From Min"].default_value = 0.56; cr.inputs["From Max"].default_value = 0.72
    Lk(cl.outputs["Fac"], cr.inputs["Value"])
    mix2 = N.new("ShaderNodeMix"); mix2.data_type = 'RGBA'; mix2.inputs[7].default_value = (0.85, 0.87, 0.9, 1)
    Lk(mix.outputs[2], mix2.inputs[6]); Lk(cr.outputs["Result"], mix2.inputs[0])
    Lk(mix2.outputs[2], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.7
    a = bpy.data.materials.new("SSV4_Earth_Atmos"); a.use_nodes = True
    nt = a.node_tree; N = nt.nodes; Lk = nt.links.new; N.clear()
    lw = N.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.5
    pw = N.new("ShaderNodeMath"); pw.operation = 'POWER'; pw.inputs[1].default_value = 8.0; Lk(lw.outputs["Facing"], pw.inputs[0])
    em = N.new("ShaderNodeEmission"); em.inputs[0].default_value = (0.30, 0.55, 1.0, 1); em.inputs[1].default_value = 1.5
    tr = N.new("ShaderNodeBsdfTransparent")
    mx = N.new("ShaderNodeMixShader"); Lk(pw.outputs[0], mx.inputs[0]); Lk(tr.outputs[0], mx.inputs[1]); Lk(em.outputs[0], mx.inputs[2])
    out = N.new("ShaderNodeOutputMaterial"); Lk(mx.outputs[0], out.inputs[0])
    return m, a

def sphere_obj(name, radius, mm, coll, subdiv=7):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=radius)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mm)
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    return ob

# ------------------------------------------------------------------ cameras (house: vertical sensor fit, 24 mm)
def cam_quat(loc, tgt, roll_deg):
    f = (tgt - loc).normalized()
    q = f.to_track_quat('-Z', 'Y')
    return Quaternion(f, math.radians(roll_deg)) @ q

def smooth01(t):
    t = min(1.0, max(0.0, t)); return t * t * (3 - 2 * t)

def build_camera(scene, tag, lens, tgt_z, dist, az0, az1, el0, el1, roll0, roll1):
    coll = bpy.data.collections.new(f"SSV4_Test_{tag}"); scene.collection.children.link(coll)
    cd = bpy.data.cameras.new(f"SSV4_Cam_{tag}")
    cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 24.0; cd.lens = lens
    cd.clip_start = 0.5; cd.clip_end = 5.0e6
    cam = bpy.data.objects.new(cd.name, cd); coll.objects.link(cam)
    cam.rotation_mode = 'QUATERNION'
    tgt = Vector((0, 0, tgt_z))
    def pose(f):
        t = smooth01((f - 1) / (F_END - 1)) * 0.6 + 0.4 * (f - 1) / (F_END - 1)
        az = math.radians(az0 + (az1 - az0) * t); el = el0 + (el1 - el0) * t
        d = dist[0] + (dist[1] - dist[0]) * t
        loc = tgt + Vector((d * math.sin(az), d * math.cos(az), el))
        return loc, cam_quat(loc, tgt, roll0 + (roll1 - roll0) * t)
    for f in list(range(1, F_END + 1, 6)) + [F_END]:
        loc, q = pose(f)
        cam.location = loc; cam.rotation_quaternion = q
        cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_quaternion", frame=f)
    for fc in cam.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = 'LINEAR'
    # Earth limb, placed relative to the first camera pose (40 km away, so the camera drift barely moves it)
    loc, q = pose(1)
    em, am = earth_materials()
    fwd = q @ Vector((0, 0, -1)); up = q @ Vector((0, 1, 0))
    half_v = math.atan(12.0 / lens)
    beta = 0.62 * half_v
    D, Rs = 600000.0, 1000000.0
    sight = (fwd * math.cos(beta) - up * math.sin(beta)).normalized()
    Lp = loc + sight * D
    n = (up - sight * up.dot(sight)).normalized()
    C = Lp - n * Rs
    e = sphere_obj(f"SSV4_Earth_{tag}", Rs, em, coll); e.location = C
    a = sphere_obj(f"SSV4_Earth_Atmos_{tag}", Rs * 1.006, am, coll, 6); a.location = C
    a.visible_shadow = False; e.visible_shadow = False
    return cam

def setup_render(s, cam, w, h, out, samples=160):
    s.camera = cam; s.world = WORLD
    s.frame_start, s.frame_end = 1, F_END
    s.render.fps = FPS
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.resolution_percentage = 100
    s.render.engine = 'CYCLES'
    s.cycles.device = 'GPU'            # Preferences > System > Cycles Render Devices: OptiX
    s.cycles.samples = samples
    s.cycles.use_adaptive_sampling = True
    s.cycles.adaptive_threshold = 0.02
    s.cycles.use_denoising = True
    s.cycles.denoiser = 'OPENIMAGEDENOISE'
    if hasattr(s.cycles, "denoising_use_gpu"):
        s.cycles.denoising_use_gpu = True
    s.cycles.preview_samples = 32
    s.cycles.max_bounces = 6
    s.cycles.use_light_tree = True
    s.render.use_persistent_data = True
    s.view_settings.view_transform = 'AgX'
    s.view_settings.look = 'AgX - Medium High Contrast'
    s.unit_settings.system = 'METRIC'
    s.render.filepath = out
    s.render.image_settings.file_format = 'FFMPEG'
    s.render.ffmpeg.format = 'MPEG4'
    s.render.ffmpeg.codec = 'H264'
    s.render.ffmpeg.constant_rate_factor = 'HIGH'
    s.render.ffmpeg.ffmpeg_preset = 'GOOD'

cam1 = build_camera(S1, "16x9", 35.0, 55.0, (60.0, 54.0), 14.0, 30.0, 10.0, 14.0, -22.0, -16.0)
cam2 = build_camera(S2, "9x16", 30.0, 37.0, (104.0, 96.0), 16.0, 30.0, 14.0, 18.0, 0.0, 0.0)
setup_render(S1, cam1, 1920, 1080, "//renders/ssv4_doors_space_16x9_")
setup_render(S2, cam2, 1080, 1920, "//renders/ssv4_doors_space_9x16_")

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
