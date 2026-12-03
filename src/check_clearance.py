"""Sweep doors_open 0 -> 1 and report any triangle intersections between each door and every other mesh.

    blender -b starship-v4-cargo-doors.blend -P src/check_clearance.py -- [steps] [angle_deg]
"""
import bpy, bmesh, sys, math
from mathutils.bvhtree import BVHTree
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STEPS = int(argv[0]) if argv else 40
rig = bpy.data.objects["SS_V4_Rig"]
if len(argv) > 1:
    rig["open_angle_deg"] = float(argv[1])
if rig.animation_data:
    rig.animation_data.action = None          # check the rig itself, not the test keys
coll = bpy.data.collections["Starship_V4_Doors"]
scene = bpy.data.scenes["SSV4_Doors_Space_16x9"]
vl = scene.view_layers[0]
for hg in ("SSV4_Hinge_L", "SSV4_Hinge_R"):
    d = bpy.data.objects[hg].animation_data.drivers[0].driver
    print(hg, "expr:", d.expression, "simple:", d.is_simple_expression, "valid:", d.is_valid)

def bvh(ob, dg):
    bm = bmesh.new(); bm.from_object(ob, dg); bm.transform(ob.evaluated_get(dg).matrix_world.copy())
    bmesh.ops.triangulate(bm, faces=bm.faces)
    t = BVHTree.FromBMesh(bm); bm.free(); return t

doors = [bpy.data.objects["SSV4_CargoDoor_L"], bpy.data.objects["SSV4_CargoDoor_R"]]
others = [o for o in coll.all_objects if o.type == 'MESH' and o not in doors and not o.hide_render]
bad = 0
for i in range(STEPS + 1):
    o = i / STEPS
    rig["doors_open"] = o
    rig.update_tag(); scene.frame_set(scene.frame_current)
    dg = vl.depsgraph
    tL, tR = bvh(doors[0], dg), bvh(doors[1], dg)
    hits = []
    if tL.overlap(tR):
        hits.append("DoorL x DoorR")
    for ob in others:
        t = bvh(ob, dg)
        for nm, td in (("L", tL), ("R", tR)):
            if td.overlap(t):
                hits.append(f"Door{nm} x {ob.name}")
    ang = rig["open_angle_deg"] * (o * o * (3 - 2 * o))
    print(f"doors_open={o:.3f} angle={ang:6.1f}  ->", "CLEAR" if not hits else hits)
    bad += len(hits)
print("CLEARANCE", "PASS" if bad == 0 else f"FAIL ({bad} hits)")
