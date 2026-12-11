"""Clearance checks for the Starship V4 Starlab carrier and the Starlab deploy animation.

    blender -b <file>.blend -P src/check_starlab_clearance.py -- [frame_step]
1. Door sweep (animation off): SS_V4_Starlab_Rig doors_open 0..1 (61 steps) at 105, 110, 115 deg (doors with their flaps): door vs door, doors vs the
   rest of the ship (BVH triangle overlap), and doors vs the stowed station in the bay.
2. Bay fit at frame 1: smallest distance between the stowed station and the ship, both directions (station vertices -> ship
   surface and ship vertices -> station surface), launch latches reported separately (they are the designed contact).
3. The whole deploy animation every frame_step frames: station vs ship, station vs doors, latches (overlap + distance), arm vs
   the rest of the station. While any part of the station is still inside the skin radius the station-to-ship distance must
   stay >= 0.15 m.
4. Untouched: the existing collections / scenes are still there.
"""
import bpy, bmesh, sys, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STEP = int(argv[0]) if argv else 3
GAP = 0.15
sc = bpy.data.scenes["SSV4_StarlabDeploy_16x9"]
bpy.context.window.scene = sc
rig = bpy.data.objects["SS_V4_Starlab_Rig"]
carrier = bpy.data.objects["Starlab_Launch_Carrier"]
SHIPC = bpy.data.collections["Starship_V4_Starlab"]
doors = [bpy.data.objects["SSV4SL_CargoDoor_L"], bpy.data.objects["SSV4SL_CargoDoor_R"]]
flaps = [bpy.data.objects["SSV4SL_Flap_Fwd_L"], bpy.data.objects["SSV4SL_Flap_Fwd_R"]]     # the forward flaps ride on the doors
door_grp = [[doors[0], flaps[0]], [doors[1], flaps[1]]]
latch = [bpy.data.objects["SSV4SL_Bay_LaunchLatches"]]
ship = [o for o in SHIPC.all_objects if o.type == 'MESH' and o not in doors + flaps and o not in latch and not o.hide_render]
SLC = bpy.data.collections["Starlab_Launch"]
station = [o for o in SLC.all_objects if o.type == 'MESH' and "_Deck" not in o.name and "SL_Deck" not in o.name]
arm = [o for o in station if o.name.startswith("SL_Arm_")]
station_rest = [o for o in station if o not in arm and not o.name.startswith("SL_Launch_Fittings")]
log = []
def out(s):
    print(s); log.append(s)

def geo(obs, dg):
    bm = bmesh.new()
    for ob in obs:
        e = ob.evaluated_get(dg); me = e.to_mesh(); me.transform(e.matrix_world); bm.from_mesh(me); e.to_mesh_clear()
    bmesh.ops.triangulate(bm, faces=bm.faces)
    pts = [v.co.copy() for v in bm.verts]
    t = BVHTree.FromBMesh(bm); bm.free()
    return t, pts

def min_dist(pts, tree, step=1):
    best, where = 1e9, None
    for p in pts[::step]:
        r = tree.find_nearest(p)
        if r[0] is not None and r[3] < best:
            best, where = r[3], p
    return best, where

# ---- 1. door sweep
saved = rig.animation_data.action
rig.animation_data.action = None
sc.frame_set(1)
dg = bpy.context.evaluated_depsgraph_get()
t_station, p_station = geo(station, dg)
bad = 0
for ang in (105.0, 110.0, 115.0):
    rig["open_angle_deg"] = ang
    for i in range(61):
        rig["doors_open"] = i / 60
        rig.update_tag(); bpy.context.view_layer.update()      # without this the driver is not re-evaluated and the doors stay shut
        sc.frame_set(1)
        dg = bpy.context.evaluated_depsgraph_get()
        tl, _ = geo(door_grp[0], dg); tr, _ = geo(door_grp[1], dg); ts, _ = geo(ship + latch, dg)
        hits = sum(1 for a, b in ((tl, tr), (tl, ts), (tr, ts), (tl, t_station), (tr, t_station)) if a.overlap(b))
        bad += hits
        if hits:
            out(f"DOOR HIT angle {ang} open {i / 60:.3f}")
rig["open_angle_deg"] = 105.0; rig["doors_open"] = 0.0
rig.update_tag(); bpy.context.view_layer.update()
rig.animation_data.action = saved
out("1. DOOR SWEEP 105/110/115 deg: " + ("PASS" if bad == 0 else f"FAIL ({bad})"))

# ---- 2. bay fit at frame 1 (exact, all vertices, both directions)
sc.frame_set(1)
dg = bpy.context.evaluated_depsgraph_get()
t_st, p_st = geo(station, dg)
t_sh, p_sh = geo(ship + doors + flaps, dg)
t_la, p_la = geo(latch, dg)
d1, w1 = min_dist(p_st, t_sh); d2, w2 = min_dist(p_sh, t_st)
fit = min(d1, d2); w = w1 if d1 <= d2 else w2
dl = min(min_dist(p_st, t_la)[0], min_dist(p_la, t_st)[0])
r_max = max(p.xy.length for p in p_st)
z_lo = min(p.z for p in p_st); z_hi = max(p.z for p in p_st)
out(f"2. BAY FIT: station r_max {r_max:.3f} m, z {z_lo:.3f}..{z_hi:.3f}; smallest gap station<->ship+doors {fit:.3f} m "
    f"at ({w.x:.2f}, {w.y:.2f}, {w.z:.2f}); overlap {t_st.overlap(t_sh) != []}; latch faces {dl:.3f} m (designed contact) -> "
    + ("PASS" if fit >= GAP and not t_st.overlap(t_sh) and not t_st.overlap(t_la) else "FAIL"))
fit_line = (fit, w)

# ---- 3. the animation
F_END = sc.frame_end
frames = sorted(set(list(range(1, F_END + 1, STEP)) + [F_END]))
worst_in, worst_door, worst_after, worst_arm = (9e9, 0), (9e9, 0), (9e9, 0), (9e9, 0)
hits_ship, hits_door, hits_latch, hits_arm = [], [], [], []
R_SKIN = 4.5
for f in frames:
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    t_st, p_st = geo(station, dg)
    t_sh, p_sh = geo(ship, dg)
    t_dr, p_dr = geo(doors + flaps, dg)
    t_la, _ = geo(latch, dg)
    if t_st.overlap(t_sh): hits_ship.append(f)
    if t_st.overlap(t_dr): hits_door.append(f)
    if t_st.overlap(t_la): hits_latch.append(f)
    inside = min(p.y for p in p_st) < R_SKIN + 0.5          # some part of the station still in/at the bay
    step = 1 if inside else 8
    d = min(min_dist(p_st, t_sh, step)[0], min_dist(p_sh, t_st, step * 4)[0])
    dd = min(min_dist(p_st, t_dr, step)[0], min_dist(p_dr, t_st, step)[0])
    if inside and f > 1 and d < worst_in[0]: worst_in = (d, f)
    if not inside and d < worst_after[0]: worst_after = (d, f)
    if dd < worst_door[0]: worst_door = (dd, f)
    ta, pa = geo(arm, dg); tr, _ = geo(station_rest, dg)
    if ta.overlap(tr): hits_arm.append(f)
out(f"3. ANIMATION frames 1-{F_END} step {STEP}: station vs ship overlaps {hits_ship}; vs doors {hits_door}; vs latches {hits_latch}; "
    f"arm vs station {hits_arm}")
out(f"   smallest station<->ship gap while in/at the bay {worst_in[0]:.3f} m (frame {worst_in[1]}); after it is clear "
    f"{worst_after[0]:.2f} m (frame {worst_after[1]}); station<->doors {worst_door[0]:.2f} m (frame {worst_door[1]})")
ok3 = not (hits_ship or hits_door or hits_latch or hits_arm) and min(worst_in[0], fit_line[0]) >= GAP
out("   DEPLOY CLEARANCE " + ("PASS" if ok3 else "FAIL"))

# ---- 4. existing assets untouched (presence + object counts)
for c, n in (("Starship_V4_Doors", None), ("Starship_V4_Doors_Hollow", None), ("Large_Satellite", None)):
    out(f"4. {c}: {len(bpy.data.collections[c].all_objects)} objects")
for s in ("SSV4_Doors_Space_16x9", "SSV4_Doors_Space_9x16_Portrait", "SSV4_SatDeploy_16x9", "SSV4_SatDeploy_9x16_Portrait"):
    S = bpy.data.scenes[s]
    out(f"   scene {s}: frames {S.frame_start}-{S.frame_end}, collections {[c.name for c in S.collection.children]}")
for s in ("SSV4_StarlabDeploy_16x9", "SSV4_StarlabDeploy_9x16_Portrait"):
    S = bpy.data.scenes[s]; r = S.render
    out(f"   scene {s}: {r.resolution_x}x{r.resolution_y} {r.fps} fps frames {S.frame_start}-{S.frame_end} "
        f"{S.cycles.samples} spp {r.image_settings.file_format}/{r.ffmpeg.codec} -> {r.filepath}; markers "
        f"{sorted((m.frame, m.name) for m in S.timeline_markers)}")

# ---- 5. geometry vs spec and vs the SatDeploy template
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ssv4_starlab_lib as SL
V4 = SL.V4; DL = SL.DL
hull = bpy.data.objects["SSV4SL_Hull"]; zs_h = [v.co.z for v in hull.data.vertices]
hL = bpy.data.objects["SSV4SL_Hinge_L"]
out(f"5. SATDEPLOY TEMPLATE (Starship_V4_Doors / hollow): ship {V4['height']:.2f} m, nose base {V4['barrel_top']:.2f}, bay floor {DL.Z0:.2f}, "
    f"doors {DL.Z0 + DL.G_Z0:.2f}..{DL.Z1 - DL.G_Z1:.2f} m ({DL.Z1 - DL.G_Z1 - V4['barrel_top']:.2f} m up into the 18.5 m ogive), "
    f"door half-angle {math.degrees(DL.HALF):.2f} deg, open {DL.OPEN_DEG:.0f} deg, liner inset {DL.BAY_IN} m, straight hinges tangent to the ogive")
out(f"   STARLAB CARRIER: ship {max(zs_h):.2f} m (V4 70.00 + payload-section stretch {SL.STRETCH:.2f}); diameter {2 * SL.R:.1f} m; "
    f"nose cone base Z {SL.ZB:.2f}, nose length {max(zs_h) - SL.ZB:.2f} m (V4 18.50, same ogive)")
out(f"   TANKS unchanged: domes {V4['aft_dome']}/{V4['common_dome']}/{V4['fwd_dome']} m, forward-dome cap top {SL.DOME_APEX:.2f} m")
out(f"   BAY: floor Z {SL.Z0:.2f} ({SL.Z0 - SL.DOME_APEX:.2f} m above the dome cap), ceiling Z {SL.Z1:.2f}; doors {SL.Z0 + SL.NB.G_Z0:.2f}..{SL.Z1 - SL.NB.G_Z1:.2f} m "
    f"({SL.Z1 - SL.NB.G_Z1 - SL.ZB:.2f} m up into the ogive); half-angle {math.degrees(SL.HALF):.2f} deg, open {SL.OPEN_DEG:.0f} deg; "
    f"hinge: {hL.get('hinge_info', '')}")
sc.frame_set(1); dg = bpy.context.evaluated_depsgraph_get()
xs, ys, zz = [], [], []
for o in station:
    e = o.evaluated_get(dg); me = e.to_mesh()
    for v in me.vertices:
        w = e.matrix_world @ v.co; xs.append(w.x); ys.append(w.y); zz.append(w.z)
    e.to_mesh_clear()
rl = bpy.data.objects["Starlab_Root_Launch"]
out(f"   STARLAB (launch config, no scaling: root scale {tuple(round(c, 3) for c in rl.scale)}): {max(zz) - min(zz):.3f} m tall, "
    f"{max(xs) - min(xs):.3f} x {max(ys) - min(ys):.3f} m wide incl. fittings (published: 17 m tall, 7.7 m wide)")
REPORT = "/tmp/check_starlab_report.txt"      # copy into the repo as check_starlab_report.txt
open(REPORT, "w").write("\n".join(log) + "\n")
