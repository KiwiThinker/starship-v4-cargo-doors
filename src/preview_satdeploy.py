"""Low-sample Cycles preview stills of the hollow bay / satellite deploy scenes.

    blender -b <file>.blend -P src/preview_satdeploy.py -- <outdir> [samples] [cpu|gpu] [jobs]
jobs = comma list of indices into JOBS (default all).
"""
import bpy, os, sys, math
from mathutils import Vector
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0]); os.makedirs(OUT, exist_ok=True)
SAMPLES = int(argv[1]) if len(argv) > 1 else 32
DEV = (argv[2] if len(argv) > 2 else "cpu").upper()
only = argv[3].split(",") if len(argv) > 3 else None
# (scene, frame, tag, w, h, hide satellite, bay close-up camera)
JOBS = [("SSV4_SatDeploy_16x9", 150, "hollow_bay_doors_open", 1280, 720, True, True),
        ("SSV4_SatDeploy_16x9", 180, "sat_in_bay_doors_open", 1280, 720, False, False),
        ("SSV4_SatDeploy_16x9", 300, "sat_partway_out", 1280, 720, False, False),
        ("SSV4_SatDeploy_16x9", 490, "sat_clear_doors_closing", 1280, 720, False, False),
        ("SSV4_SatDeploy_9x16_Portrait", 330, "sat_partway_out", 720, 1280, False, False),
        ("SSV4_SatDeploy_16x9", 165, "sat_in_bay_closeup", 1280, 720, False, True)]
for i, (sn, f, tag, w, h, hide_sat, closeup) in enumerate(JOBS):
    if only and str(i) not in only:
        continue
    s = bpy.data.scenes[sn]
    if bpy.context.window:
        bpy.context.window.scene = s
    s.cycles.device = 'GPU' if DEV == "GPU" else 'CPU'
    s.cycles.samples = SAMPLES
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGB'
    s.frame_set(f)
    sat = bpy.data.objects["Large_Satellite_Root"]
    for ob in sat.children_recursive:
        ob.hide_render = hide_sat
    old_cam = s.camera
    tmp = None
    if closeup:   # 3/4 view into the bay from the opening side
        cd = bpy.data.cameras.new("tmpcam"); cd.sensor_fit = 'VERTICAL'; cd.sensor_height = 24.0; cd.lens = 50.0
        cd.clip_start = 0.5; cd.clip_end = 5e6
        tmp = bpy.data.objects.new("tmpcam", cd); s.collection.objects.link(tmp)
        tgt = Vector((0.0, 0.0, 59.0))
        az = math.radians(20)
        tmp.location = tgt + Vector((75 * math.sin(az), 75 * math.cos(az), 9))
        tmp.rotation_euler = (tgt - tmp.location).to_track_quat('-Z', 'Y').to_euler()
        s.camera = tmp
    s.render.filepath = os.path.join(OUT, f"SSV4_SatDeploy_{'9x16' if h > w else '16x9'}_f{f:03d}_{tag}.png")
    bpy.ops.render.render(write_still=True, scene=sn)
    print("WROTE", s.render.filepath)
    s.camera = old_cam
    if tmp:
        s.collection.objects.unlink(tmp); bpy.data.objects.remove(tmp)
    for ob in sat.children_recursive:
        ob.hide_render = False
