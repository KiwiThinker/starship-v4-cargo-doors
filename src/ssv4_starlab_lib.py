"""Starship V4 'Starlab carrier' variant (Blender 4.2): a stretched V4 ship whose payload section is one long
cylindrical bay closed by two full-length clamshell doors (Shuttle-style, hinged on straight lines along the body
next to the tile edges), sized so the Starlab station (7.7 m x ~17 m, arrays and radiators stowed) rides inside
with >= 0.15 m clearance and slides out sideways along +Y.

Design notes (sourced vs guessed: see README "Starship V4 Starlab carrier"):
  * Starship User's Guide (2020): 9 m outer diameter, 8 m payload dynamic envelope, an extended payload volume up to
    22 m tall, a clamshell door that opens, payload released, door closes; sidewall/nose trunnion supports possible.
  * Starlab: ~7.7 m wide, ~17 m tall, launched in one piece on one Starship; Voyager's CEO called the SpaceX design an
    "alligator mouth" variant; the fairing design was still "in work" in mid 2026. No public drawing exists.
  * Everything below (stretch length, door split, hinge line, liner inset, latches) is our design guess.

Frame: metres, +Z up, ship base at Z = 0, windward tiles = -Y, leeward/doors = +Y (azimuth phi = pi).
Reuses the parametric ship (starship_asset.py) and the door/bay helpers of ssv4_doors_lib.py; does not touch them.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import starship_asset as sa
import ssv4_doors_lib as DL

TAU = sa.TAU
SHIP = dict(sa.PRESETS["V4"]["ship"])
R = SHIP["radius"]                     # 4.5 m (9 m diameter)
# Bay placement follows the existing SatDeploy template (Starship_V4_Doors / hollow bay, ssv4_doors_lib): the bay floor sits
# DL.Z0 = 50.8 m, i.e. 2.0 m above the apex of the (hidden) forward tank dome (46.4 + 2.45 = 48.85) and the tank section below
# it is the unchanged V4 tank section (domes at 4.5 / 27.2 / 46.4, same skin, tiles, seams, raceways and chines).
# Starlab is stowed 17.0 m tall and 7.2-7.9 m wide over its whole height (petal radiators and fittings reach r 3.6 even at the
# top), so it cannot sit in the tapering nose: the whole 17.55 m bay must be cylinder. The ONLY change to the V4 ship is
# therefore a longer payload section between the tank top and the nose-cone base: the nose cone (18.5 m ogive, same shape)
# slides up to the bay ceiling.
BAY_LEN = 17.55                        # floor 0.25 m below Starlab's aft face + 17.0 m station + 0.30 m to the ceiling
Z0_BAY = DL.Z0                         # 50.8, template bay floor (tank top unchanged)
Z1_BAY = Z0_BAY + BAY_LEN              # 68.35 = bay ceiling = base of the nose cone
STRETCH = Z1_BAY - SHIP["barrel_top"]  # 16.85 m of extra payload section over the 70 m V4 (V4 payload section: 46.4 -> 51.5)
ZB = SHIP["barrel_top"] + STRETCH      # 68.35: barrel top (nose ogive starts here, same 18.5 m ogive as V4)
H = SHIP["height"] + STRETCH           # 86.85 m ship
# the forward flaps sit on the nose base; lift them 1.4 m so the doors (which now reach the nose base) can swing open under them
FWD_FLAP = dict(SHIP["fwd_flap"]); FWD_FLAP.update(dz0=0.4, dz1=9.0)     # same 8.6 m flap, root 0.4 m above the nose base
SHIP.update(barrel_top=ZB, height=H, fwd_flap=FWD_FLAP)
NOSE_PTS, NOSE_R = sa.ogive(R, ZB, H)

def r_of(z):
    return R if z <= ZB else NOSE_R(z)

# ------------------------------------------------------------------ bay + doors (all on the cylinder)
Z0, Z1 = Z0_BAY, Z1_BAY               # bay floor 50.8 (template) -> bay ceiling 68.35 = nose-cone base (was 47.0 / 64.55: floor inside the tank dome)
STEP = TAU / sa.N_SEG
HALF = 30 * STEP                       # each door spans 84.375 deg; hinge lines 5.6 deg leeward of the +-X tile edge
PHI_C = math.pi
G_HINGE, G_CENTRE, G_Z0, G_Z1 = 0.025, 0.015, 0.03, 0.05
T_DOOR = 0.07
BAY_IN = 0.35                          # liner inset: liner radius 4.15 m (inside the 9 m skin; the 8 m dynamic envelope is r 4.0)
R_LINER = R - BAY_IN
HINGE_CLEAR = 0.03
OPEN_DEG = 165.0                       # doors fold right back along the hull sides
SL_Z0 = Z0 + 0.25                      # Starlab aft face (ship Z); 0.25 m above the floor (48.70)
GAP_MIN = 0.15
Z_FULL = H - 2.2

def tile_half(z):
    zig = math.radians(3.0) * ((int(z / 0.92) % 2) * 2 - 1)
    return math.radians(90) + zig

def hull_mat_fn(z, ph):
    return 1 if (z > Z_FULL or abs(ph) <= tile_half(z)) else 0

def profile():
    zs = sorted(set([round(i * 0.5, 4) for i in range(int(ZB / 0.5) + 1)] + [ZB, Z0, Z1]))
    out = []
    for v in zs:
        if out and v - out[-1] < 0.06:
            if v in (Z0, Z1):
                out[-1] = v
            continue
        out.append(v)
    return [(z, R) for z in out] + list(NOSE_PTS)

def build_hull(pre, coll, root, m):
    prof = profile()
    ml = [m["steel"], m["tiles"]]
    lower = [p for p in prof if p[0] <= Z0 + 1e-6]
    mid = [p for p in prof if Z0 - 1e-6 <= p[0] <= Z1 + 1e-6]
    upper = [p for p in prof if p[0] >= Z1 - 1e-6]
    meshes = [sa.revolve(pre + "_tmpA", lower, ml, hull_mat_fn),
              sa.revolve(pre + "_tmpB", mid, ml, hull_mat_fn, nseg=sa.N_SEG - 60,
                         phi_range=(PHI_C + HALF, PHI_C + TAU - HALF)),
              sa.revolve(pre + "_tmpC", upper, ml, hull_mat_fn)]
    bm = bmesh.new()
    for me in meshes:
        bm.from_mesh(me); bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    ob = DL.bm_to_obj(pre + "_Hull", bm, ml, coll, root)
    sol = ob.modifiers.new("Solidify", 'SOLIDIFY'); sol.thickness = 0.06; sol.offset = -1
    return ob

def door_phis(side):
    sgn = 1 if side == "L" else -1
    ph_h = PHI_C + sgn * HALF
    hinge = lambda z: ph_h - sgn * G_HINGE / R
    centre = lambda z: PHI_C + sgn * G_CENTRE / R
    return ph_h, hinge, centre, sgn

def door_rows():
    z, zs = Z0 + G_Z0, []
    while z < Z1 - G_Z1 - 1e-6:
        zs.append(z); z += 0.5
    return zs + [Z1 - G_Z1]

def build_door(pre, side, coll, m):
    ph_h, hinge, centre, sgn = door_phis(side)
    zs = door_rows()
    rf = lambda z: R
    bm = bmesh.new()
    DL.add_shell(bm, DL.arc_grid(zs, hinge, centre, rf, 48), DL.arc_grid(zs, hinge, centre, lambda z: R - T_DOOR, 48), 0, 1, 1)
    r_a = lambda z: R - T_DOOR + 0.01
    r_b = lambda z: R - T_DOOR - 0.12
    n_rib = 12
    for k in range(n_rib):
        zc = Z0 + 0.45 + (Z1 - Z0 - 1.0) * k / (n_rib - 1)
        rz = [zc - 0.05, zc + 0.05]
        ha = lambda z: hinge(z) - sgn * 0.10 / R
        ca = lambda z: centre(z) + sgn * 0.10 / R
        DL.add_shell(bm, DL.arc_grid(rz, ha, ca, r_a, 32), DL.arc_grid(rz, ha, ca, r_b, 32), 1, 1, 1, False)
    zs_s = [Z0 + 0.15, Z1 - 0.2]
    for a_fn, b_fn in ((lambda z: hinge(z) - sgn * 0.04 / R, lambda z: hinge(z) - sgn * 0.16 / R),
                       (lambda z: centre(z) + sgn * 0.16 / R, lambda z: centre(z) + sgn * 0.04 / R)):
        DL.add_shell(bm, DL.arc_grid(zs_s, a_fn, b_fn, r_a, 2), DL.arc_grid(zs_s, a_fn, b_fn, r_b, 2), 1, 1, 1, False)
    return DL.bm_to_obj(f"{pre}_CargoDoor_{side}", bm, [m["steel"], m["door_inner"]], coll)

BODY_ARC = (PHI_C + HALF, PHI_C + TAU - HALF)

def build_bay(pre, coll, root, m):
    obs = []
    zs = [Z0] + [z for z, _ in profile() if Z0 < z < Z1] + [Z1]
    obs.append(DL.revolve_obj(pre + "_Bay_Liner", [(Z0 - 0.02, R_LINER)] + [(z, R_LINER) for z in zs[1:-1]] + [(Z1, R_LINER)],
                              m["liner"], coll, root, sa.N_SEG - 60, phi_range=BODY_ARC))
    obs.append(DL.revolve_obj(pre + "_Bay_Floor", [(Z0 - 0.14, R - 0.061), (Z0 - 0.002, R - 0.061), (Z0 - 0.002, 0.0)],
                              m["floor"], coll, root, 128, smooth=False))
    obs.append(DL.revolve_obj(pre + "_Bay_Ceiling", [(Z1 + 0.005, R - 0.09), (Z1 + 0.005, 0.0)], m["liner"], coll, root, 96, False))
    # liner frames: shallow rings (5 cm proud) every 1.75 m
    z = Z0 + 0.9
    k = 0
    while z < Z1 - 0.6:
        k += 1
        obs.append(DL.revolve_obj(f"{pre}_Bay_Frame_{k:02d}",
                                  [(z - 0.06, R_LINER + 0.005), (z - 0.06, R_LINER - 0.05), (z + 0.06, R_LINER - 0.05),
                                   (z + 0.06, R_LINER + 0.005)], m["liner_rib"], coll, root, sa.N_SEG - 60, smooth=False,
                                  phi_range=BODY_ARC))
        z += 1.75
    bm = bmesh.new()
    for sgn in (1, -1):
        ph = PHI_C + sgn * HALF
        a = lambda z, ph=ph, sgn=sgn: ph + sgn * 0.002 / R
        b = lambda z, ph=ph, sgn=sgn: ph + sgn * 0.04 / R
        DL.add_shell(bm, DL.arc_grid(zs, a, b, lambda z: R - 0.005, 2), DL.arc_grid(zs, a, b, lambda z: R_LINER - 0.01, 2), 0, 0, 0, False)
    obs.append(DL.bm_to_obj(pre + "_Bay_Jambs", bm, [m["jamb"]], coll, root))
    # a few bay lights (dark while the doors are shut)
    for nm, loc, energy in (("Top", (0.0, -1.2, Z1 - 0.4), 400.0), ("Mid", (0.0, -3.0, 0.5 * (Z0 + Z1)), 250.0),
                            ("Low", (0.0, -1.2, Z0 + 0.6), 250.0)):
        ld = bpy.data.lights.new(f"{pre}_BayLight_{nm}", 'POINT'); ld.shadow_soft_size = 0.2
        ld.energy = energy; ld.color = (1.0, 0.97, 0.92)
        lo = bpy.data.objects.new(ld.name, ld); coll.objects.link(lo); lo.parent = root; lo.location = loc
    return obs

def build_latches(pre, coll, root, m, spots):
    """Trunnion-style launch latches on the back wall. spots = [(phi, z, r_face)]: a block from the liner in to r_face."""
    bm = bmesh.new()
    for ph, z, r_face in spots:
        d, t = sa.d_phi(ph), sa.t_phi(ph)
        rot = Matrix((t, d, Vector((0, 0, 1)))).transposed()
        depth = R_LINER - r_face
        DL.add_box(bm, d * (r_face + depth / 2) + Vector((0, 0, z)), (0.55, depth, 0.40), rot)
        DL.add_box(bm, d * (R_LINER - 0.06) + Vector((0, 0, z)), (0.9, 0.12, 0.7), rot)       # mounting plate
    return DL.bm_to_obj(pre + "_Bay_LaunchLatches", bm, [m["jamb"]], coll, root)

def build_rig_and_doors(pre, coll, root, m, rig_name):
    rig = bpy.data.objects.new(rig_name, None); coll.objects.link(rig)
    rig.empty_display_type = 'CIRCLE'; rig.empty_display_size = 7.0
    root.parent = rig
    DL.add_float_prop(rig, "doors_open", 0.0, 0.0, 1.0,
                      "Cargo bay doors: 0 = sealed flush, 1 = fully open (open_angle_deg). Eased in and out by the driver")
    DL.add_float_prop(rig, "open_angle_deg", OPEN_DEG, 0.0, 175.0,
                      "Door angle in degrees when doors_open = 1 (clearance-checked up to 172)", soft=(90.0, 170.0))
    doors, hinges, rest = {}, {}, {}
    for side in ("L", "R"):
        ph_h, hinge, centre, sgn = door_phis(side)
        A = (R + HINGE_CLEAR) * sa.d_phi(ph_h) + Vector((0, 0, Z0))
        u = Vector((0, 0, 1))
        door = build_door(pre, side, coll, m)
        zc = 0.5 * (Z0 + Z1)
        pc = R * sa.d_phi(0.5 * (hinge(zc) + centre(zc))) + Vector((0, 0, zc))
        q = DL.rot_about(pc, A, u, math.radians(10))
        sign = 1.0 if q.xy.length > pc.xy.length else -1.0
        x = sa.d_phi(ph_h); y = u.cross(x)
        M = Matrix((x, y, u)).transposed().to_4x4()
        mount = bpy.data.objects.new(f"{pre}_Hinge_{side}_Mount", None); coll.objects.link(mount)
        mount.empty_display_type = 'PLAIN_AXES'; mount.empty_display_size = 0.6
        mount.parent = root; mount.matrix_basis = Matrix.Translation(A) @ M
        rest[side] = Matrix.Translation(A) @ M
        hg = bpy.data.objects.new(f"{pre}_Hinge_{side}", None); coll.objects.link(hg)
        hg.empty_display_type = 'SINGLE_ARROW'; hg.empty_display_size = 3.0
        hg.parent = mount
        hg["hinge_info"] = "Local Z = hinge axis (straight, parallel to the body axis, 3 cm outside the skin). Driven by the rig."
        fc = hg.driver_add("rotation_euler", 2)
        dr = fc.driver; dr.type = 'SCRIPTED'
        for vn, path in (("o", '["doors_open"]'), ("a", '["open_angle_deg"]')):
            v = dr.variables.new(); v.name = vn; v.type = 'SINGLE_PROP'
            v.targets[0].id_type = 'OBJECT'; v.targets[0].id = rig; v.targets[0].data_path = path
        dr.expression = f"{sign:+.0f}*radians(a)*smoothstep(0.0, 1.0, o)"
        hinges[side] = (hg, A, u, sign)
        doors[side] = door
    for side in ("L", "R"):
        door = doors[side]
        door.parent = hinges[side][0]
        door.matrix_parent_inverse = rest[side].inverted()
    return rig, doors, hinges

def build_starlab_carrier(coll, prefix="SSV4SL", rig_name="SS_V4_Starlab_Rig"):
    m = DL.mats()
    root = sa.build_ship("V4", SHIP, coll, "starlab")
    pre_old = "V4_Ship_starlab"
    bpy.data.objects.remove(bpy.data.objects[pre_old + "_Hull"], do_unlink=True)
    # the leeward raceways and the side chines would cross the doors: stop them below the bay
    for nm in ("_Raceway_1", "_Raceway_2", "_Chine_L", "_Chine_R", "_PayloadDoor", "_PayloadDoor_Frame"):
        ob = bpy.data.objects.get(pre_old + nm)
        if ob:
            me = ob.data; bpy.data.objects.remove(ob, do_unlink=True)
            if me.users == 0:
                bpy.data.meshes.remove(me)
    af = SHIP["aft_flap"]
    for k, dph in enumerate((-0.16, 0.16)):
        sa.raceway(f"{pre_old}_Raceway_{k + 1}", math.pi + dph, 4.0, Z0 - 0.6, R, 0.34, 0.26, coll, root, m["steel"])
    for side, ph in (("L", -math.pi / 2), ("R", math.pi / 2)):
        sa.chine(f"{pre_old}_Chine_{side}", ph, af["z1"] - 1.0, Z0 - 0.3, R, coll, root)
    for ob in list(coll.objects):
        if ob.name.startswith(pre_old):
            ob.name = ob.name.replace(pre_old, prefix)
    build_hull(prefix, coll, root, m)
    # visible weld/joint ring at the base of the nose cone, just above the door tops
    sa.seam_band(f"{prefix}_NoseJoint_Band", Z1, R, coll, root)
    build_bay(prefix, coll, root, m)
    rig, doors, hinges = build_rig_and_doors(prefix, coll, root, m, rig_name)
    return rig, root, doors, hinges, m
