"""One full-ship orthographic side view (doors open, Starlab still inside) showing where the payload bay sits.

    blender -b <file>.blend -P src/preview_bay_location.py -- <out.png> [samples]
Temporary camera only (nothing is saved to the .blend). Level lines/labels are drawn afterwards with PIL (see annotate_bay_view.py).
"""
import bpy, math, sys
from mathutils import Vector
argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]; SAMPLES = int(argv[1]) if len(argv) > 1 else 32
W, H, SCALE, ZC, AZ = 1100, 1900, 100.0, 43.4, 38.0
sc = bpy.data.scenes["SSV4_StarlabDeploy_16x9"]; bpy.context.window.scene = sc
sc.frame_set(225)
cd = bpy.data.cameras.new("tmp_side"); cd.type = 'ORTHO'; cd.ortho_scale = SCALE; cd.sensor_fit = 'VERTICAL'
cam = bpy.data.objects.new("tmp_side", cd); sc.collection.objects.link(cam)
a = math.radians(AZ); cam.location = (500 * math.sin(a), 500 * math.cos(a), ZC)
cam.rotation_euler = (Vector((0, 0, ZC)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
cd.clip_start, cd.clip_end = 1.0, 5000.0
sc.camera = cam
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SAMPLES
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = W, H, 100
sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGB'
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True, scene=sc.name)
print("WROTE", OUT)
