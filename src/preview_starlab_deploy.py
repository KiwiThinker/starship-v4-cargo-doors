"""Low-sample Cycles preview stills of the Starlab deploy scenes (never the animation).

    blender -b <file>.blend -P src/preview_starlab_deploy.py -- <outdir> [samples] [cpu|gpu] [jobs]
"""
import bpy, os, sys
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = os.path.abspath(argv[0]); os.makedirs(OUT, exist_ok=True)
SAMPLES = int(argv[1]) if len(argv) > 1 else 16
DEV = (argv[2] if len(argv) > 2 else "cpu").upper()
only = argv[3].split(",") if len(argv) > 3 else None
JOBS = [("SSV4_StarlabDeploy_16x9", 30, "doors_shut", 960, 540),
        ("SSV4_StarlabDeploy_16x9", 225, "doors_open_starlab_inside", 960, 540),
        ("SSV4_StarlabDeploy_16x9", 380, "mid_exit", 960, 540),
        ("SSV4_StarlabDeploy_16x9", 690, "arrays_deploying", 960, 540),
        ("SSV4_StarlabDeploy_16x9", 900, "final", 960, 540),
        ("SSV4_StarlabDeploy_9x16_Portrait", 900, "final", 540, 960)]
for i, (sn, f, tag, w, h) in enumerate(JOBS):
    if only and str(i) not in only:
        continue
    s = bpy.data.scenes[sn]
    bpy.context.window.scene = s
    s.cycles.device = 'GPU' if DEV == "GPU" else 'CPU'
    s.cycles.samples = SAMPLES
    s.render.resolution_x, s.render.resolution_y = w, h
    s.render.image_settings.file_format = 'PNG'; s.render.image_settings.color_mode = 'RGB'
    s.frame_set(f)
    s.render.filepath = os.path.join(OUT, f"SSV4_StarlabDeploy_{'9x16' if h > w else '16x9'}_f{f:03d}_{tag}.png")
    bpy.ops.render.render(write_still=True, scene=sn)
    print("WROTE", s.render.filepath)
