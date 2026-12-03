"""Clearance checks for the hollow-bay variant and the satellite deploy animation.

    blender -b <file>.blend -P src/check_sat_clearance.py -- [frame_step]
1. Sweeps SS_V4_Rig_Hollow['doors_open'] 0..1 (61 steps) at 105, 110 and 115 deg: doors vs every other mesh of the hollow ship.
2. Steps through SSV4_SatDeploy_16x9 and tests the satellite (all parts) and the doors against the ship, every frame_step frames,
   with BVH triangle overlap, and reports the smallest satellite-to-ship and door-to-satellite distances.
"""
import bpy, bmesh, sys, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STEP = int(argv[0]) if argv else 3
sc = bpy.data.scenes["SSV4_SatDeploy_16x9"]
bpy.context.window.scene = sc
vl = sc.view_layers[0]
rig = bpy.data.objects["SS_V4_Rig_Hollow"]
sat_root = bpy.data.objects["Large_Satellite_Root"]
HOL = bpy.data.collections["Starship_V4_Doors_Hollow"]
doors = [bpy.data.objects["SSV4H_CargoDoor_L"], bpy.data.objects["SSV4H_CargoDoor_R"]]
ship = [o for o in HOL.all_objects if o.type == 'MESH' and o not in doors]
sat = [o for o in bpy.data.collections["Large_Satellite"].all_objects if o.type == 'MESH']

def bvh_of(obs, dg, sample=0):
    bm = bmesh.new()
    for ob in obs:
        e = ob.evaluated_get(dg)
        me = e.to_mesh()
        me.transform(e.matrix_world)
        bm.from_mesh(me); e.to_mesh_clear()
    bmesh.ops.triangulate(bm, faces=bm.faces)
    pts = [v.co.copy() for v in bm.verts][::sample] if sample else None
    t = BVHTree.FromBMesh(bm); bm.free()
    return t, pts

def min_dist(pts, tree):
    best = 1e9
    for p in pts:
        r = tree.find_nearest(p)
        if r[0] is not None and r[3] < best:
            best = r[3]
    return best

# ---- 1. door sweep on the hollow rig alone (animation off)
saved = (rig.animation_data.action, sat_root.animation_data.action)
rig.animation_data.action = None
bad = 0
for ang in (105.0, 110.0, 115.0):
    rig["open_angle_deg"] = ang
    for i in range(61):
        rig["doors_open"] = i / 60
        sc.frame_set(1)
        dg = bpy.context.evaluated_depsgraph_get()
        tl, _ = bvh_of([doors[0]], dg); tr, _ = bvh_of([doors[1]], dg); ts, _ = bvh_of(ship, dg)
        hits = (1 if tl.overlap(tr) else 0) + (1 if tl.overlap(ts) else 0) + (1 if tr.overlap(ts) else 0)
        bad += hits
        if hits:
            print(f"DOOR HIT angle {ang} open {i / 60:.3f}")
rig["open_angle_deg"] = 105.0; rig["doors_open"] = 0.0
rig.animation_data.action = saved[0]
print("HOLLOW DOOR SWEEP", "PASS" if bad == 0 else f"FAIL ({bad})")

# ---- 2. deploy animation
sat_hits, door_hits = [], []
d_sat_ship, d_door_sat = (9e9, 0), (9e9, 0)
F_END = sc.frame_end
frames = list(range(1, F_END + 1, STEP)) + [F_END]
static_tree, static_pts = bvh_of([o for o in ship if o.name not in ("SSV4H_Bay_Floor",)] + [], bpy.context.evaluated_depsgraph_get())
for f in frames:
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    ts, pts = bvh_of(sat, dg, sample=3)
    td, dpts = bvh_of(doors, dg, sample=6)
    tship, _ = bvh_of(ship, dg)
    if ts.overlap(tship):
        sat_hits.append(f)
    if ts.overlap(td):
        door_hits.append(f)
    ds = min_dist(pts, tship)
    dd = min_dist(pts, td) if f >= 40 else 9e9
    if ds < d_sat_ship[0]:
        d_sat_ship = (ds, f)
    if dd < d_door_sat[0]:
        d_door_sat = (dd, f)
print(f"SAT vs SHIP overlaps at frames: {sat_hits}")
print(f"SAT vs DOORS overlaps at frames: {door_hits}")
print(f"min distance satellite-ship {d_sat_ship[0]:.3f} m (frame {d_sat_ship[1]}); satellite-doors {d_door_sat[0]:.3f} m (frame {d_door_sat[1]})")
print("DEPLOY CLEARANCE", "PASS" if not sat_hits and not door_hits else "FAIL")
