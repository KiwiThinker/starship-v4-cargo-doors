"""Low-sample Cycles preview stills from the test cameras (CPU-safe).

    blender -b starship-v4-cargo-doors.blend -P src/preview_stills.py -- <outdir> [samples] [cpu|gpu]
Frames: 1 (doors 0), 105 (doors 0.5), 150 (doors 1) in 16:9 at 1280 wide; 195 (doors 1) in 9:16.
"""
import bpy, os, sys
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0]); os.makedirs(OUT, exist_ok=True)
SAMPLES = int(argv[1]) if len(argv) > 1 else 32
DEV = (argv[2] if len(argv) > 2 else "cpu").upper()
JOBS = [("SSV4_Doors_Space_16x9", 1, "doors0.0", 1280, 720),
        ("SSV4_Doors_Space_16x9", 105, "doors0.5", 1280, 720),
        ("SSV4_Doors_Space_16x9", 150, "doors1.0", 1280, 720),
        ("SSV4_Doors_Space_9x16_Portrait", 195, "doors1.0", 720, 1280)]
only = argv[3].split(",") if len(argv) > 3 else None
for i, (sn, f, tag, w, h) in enumerate(JOBS):
    if only and str(i) not in only:
        continue
    s = bpy.data.scenes[sn]
    s.cycles.device = 'GPU' if DEV == "GPU" else 'CPU'
    s.cycles.samples = SAMPLES
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGB'
    if bpy.context.window:
        bpy.context.window.scene = s
    s.frame_set(f)
    s.render.filepath = os.path.join(OUT, f"{sn}_f{f:03d}_{tag}.png")
    bpy.ops.render.render(write_still=True, scene=sn)
    print("WROTE", s.render.filepath)
