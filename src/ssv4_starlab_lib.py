"""Starship V4 'Starlab carrier' (Blender 4.2), built as a copy of the SatDeploy nose-bay design (ssv4_doors_lib, the
Starship_V4_Doors / _Hollow asset): payload bay in the nose-cone payload region above the forward dome, clamshell doors
cut into the ogive nose and hinged on straight lines tangent to it, the bay emptied out and a launch-latched Starlab inside.

What is the same as the SatDeploy model (measured from ssv4_doors_lib / the .blend):
  * V4 ship from starship_asset.py: 9 m diameter, tanks (domes 4.5 / 27.2 / 46.4 m, forward-dome cap peaks at 48.85 m),
    the same 18.5 m tangent-ogive nose cone, forward flaps 1 m below the nose base, aft flaps, engines, tiles, seams.
  * Door style: two doors meeting on the leeward centre line, outer skin following the hull and the ogive, straight hinge
    axes tangent to the ogive (best fit) 3 cm outside the skin, driven by rig['doors_open'] 0-1 x rig['open_angle_deg'].
  * Hollow bay: liner (back wall), floor and ceiling bulkheads, hinge-edge jambs, flush seam strips.
What had to change for Starlab (17.0 m tall, 7.7 m hull) and why (numbers in the README / check report):
  * Doors wider: half-angle 84.4 deg (SatDeploy 56.25 deg). Starlab slides out along +Y, so the opening has to pass its
    full 7.7 m hull plus 0.15 m each side; the SatDeploy opening only passes a 6.7 m body.
  * Liner inset 0.12 m (SatDeploy 0.45 m) and shallower door ribs (0.06 m) so the 7.7 m hull keeps >= 0.15 m.
  * Bay floor 49.00 m (SatDeploy 50.80 m), i.e. 0.15 m above the forward-dome cap: the lowest floor that stays out of the tanks.
  * The forward flaps sit on the leeward quarter where the wider doors now are, so each flap rides on its door.
  * Payload section stretched by STRETCH m (between the tank top and the nose base; nose shape unchanged): Starlab's
    stowed deployables (folded solar-array stacks at 14.6-16.6 m up to r 3.62 m, petal radiators up to r 3.70 m at 14.5 m)
    are full width almost to the top, so the V4 ogive has to start higher to clear them.
"""
import bpy, bmesh, math, os, sys, importlib.util
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import starship_asset as sa
import ssv4_doors_lib as DL                    # the SatDeploy template (left untouched)

# a private copy of the template module whose layout constants we can change without touching DL
_spec = importlib.util.spec_from_file_location("ssv4_nosebay_starlab", os.path.join(HERE, "ssv4_doors_lib.py"))
NB = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(NB)

TAU = sa.TAU
V4 = sa.PRESETS["V4"]["ship"]
STRETCH = float(os.environ.get("SSV4SL_STRETCH", "7.2"))   # payload-section stretch (m), see check report
SHIP = dict(V4); SHIP.update(barrel_top=V4["barrel_top"] + STRETCH, height=V4["height"] + STRETCH)
R, H, ZB = SHIP["radius"], SHIP["height"], SHIP["barrel_top"]
DOME_APEX = V4["fwd_dome"] + (R - 0.05) * 0.55            # 48.85: top of the (hidden) forward tank dome
Z0 = 49.00                                                # bay floor
SL_Z0 = Z0 + 0.25                                         # Starlab aft face
SL_H = 17.0
Z1 = SL_Z0 + SL_H + 0.50                                  # bay ceiling / door top line (0.5 m over the station's forward port)
HALF_STEPS = 30
BAY_IN = 0.12
RIB_DEPTH = 0.06
OPEN_DEG = 105.0                                          # SatDeploy value
GAP_MIN = 0.15

def configure():
    NB.V4 = SHIP
    NB.R, NB.H, NB.ZB = R, H, ZB
    NB.NOSE_PTS, NB.NOSE_R = sa.ogive(R, ZB, H)
    NB.Z_TAN = NB.NOSE_PTS[69][0]
    NB.Z0, NB.Z1 = Z0, Z1
    NB.HALF = HALF_STEPS * NB.STEP
    NB.BODY_ARC = (NB.PHI_C + NB.HALF, NB.PHI_C + TAU - NB.HALF)
    NB.BAY_IN = BAY_IN
    NB.OPEN_DEG = OPEN_DEG
    NB.Z_FULL = H - 2.2
    NB.build_door = build_door

r_of = lambda z: NB.r_of(z)
bay_r = lambda z: NB.bay_r(z)

def build_door(pre, side, coll, m):
    """NB.build_door with shallower inner ribs (RIB_DEPTH instead of 0.15 m)."""
    ph_h, hinge, centre, sgn = NB.door_phis(side)
    zs = NB.door_rows(); ncol = 48
    bm = bmesh.new()
    NB.add_shell(bm, NB.arc_grid(zs, hinge, centre, r_of, ncol), NB.arc_grid(zs, hinge, centre, lambda z: r_of(z) - NB.T_DOOR, ncol), 0, 1, 1)
    r_a = lambda z: r_of(z) - NB.T_DOOR + 0.01
    r_b = lambda z: r_of(z) - NB.T_DOOR - RIB_DEPTH
    n_rib = 12
    for k in range(n_rib):
        zc = Z0 + 0.45 + (Z1 - Z0 - 1.1) * k / (n_rib - 1)
        rz = [zc - 0.05, zc + 0.05]
        ha = lambda z: hinge(z) - sgn * 0.10 / r_of(z)
        ca = lambda z: centre(z) + sgn * 0.10 / r_of(z)
        NB.add_shell(bm, NB.arc_grid(rz, ha, ca, r_a, 32), NB.arc_grid(rz, ha, ca, r_b, 32), 1, 1, 1, False)
    zs_s = [z for z in zs if Z0 + 0.15 < z < Z1 - 0.2]
    for a_fn, b_fn in ((lambda z: hinge(z) - sgn * 0.04 / r_of(z), lambda z: hinge(z) - sgn * 0.16 / r_of(z)),
                       (lambda z: centre(z) + sgn * 0.16 / r_of(z), lambda z: centre(z) + sgn * 0.04 / r_of(z))):
        NB.add_shell(bm, NB.arc_grid(zs_s, a_fn, b_fn, r_a, 2), NB.arc_grid(zs_s, a_fn, b_fn, r_b, 2), 1, 1, 1, False)
    return NB.bm_to_obj(f"{pre}_CargoDoor_{side}", bm, [m["steel"], m["door_inner"]], coll)

def build_latches(pre, coll, root, m, spots):
    """Trunnion-style launch latches on the windward back wall. spots = [(phi, z, r_face)]: block from the liner in to r_face."""
    bm = bmesh.new()
    for ph, z, r_face in spots:
        d, t = sa.d_phi(ph), sa.t_phi(ph)
        rot = Matrix((t, d, Vector((0, 0, 1)))).transposed()
        rl = bay_r(z)
        depth = rl - r_face
        NB.add_box(bm, d * (r_face + depth / 2) + Vector((0, 0, z)), (0.55, depth, 0.40), rot)
        NB.add_box(bm, d * (rl - 0.06) + Vector((0, 0, z)), (0.9, 0.12, 0.7), rot)
    return NB.bm_to_obj(pre + "_Bay_LaunchLatches", bm, [m["jamb"]], coll, root)

def _flap_onto_door(flap, hinge, mount):
    """Flap rides on its door: re-parent to the hinge, and pull the buried root face back to 3 cm inside the door skin."""
    me = flap.data
    Mw = flap.matrix_basis.copy()                 # root (and rig) sit at the origin
    Mi = Mw.inverted()
    for v in me.vertices:
        w = Mw @ v.co
        r = w.xy.length; lim = r_of(w.z) - 0.03
        if r < lim:
            w2 = Vector((w.x * lim / r, w.y * lim / r, w.z))
            v.co = Mi @ w2
    flap.parent = hinge
    flap.matrix_parent_inverse = mount.matrix_basis.inverted()

def build_starlab_carrier(coll, prefix="SSV4SL", rig_name="SS_V4_Starlab_Rig"):
    configure()
    m = NB.mats()
    root = sa.build_ship("V4", dict(SHIP), coll, "tanker")          # tanker variant = no PEZ door (as the template)
    bpy.data.objects.remove(bpy.data.objects["V4_Ship_tanker_Hull"], do_unlink=True)
    for ob in list(coll.objects):
        if ob.name.startswith("V4_Ship_tanker"):
            ob.name = ob.name.replace("V4_Ship_tanker", prefix)
    # leeward raceways stop below the bay floor (they would cross the doors)
    for k, dph in enumerate((-0.16, 0.16)):
        nm = f"{prefix}_Raceway_{k + 1}"
        ob = bpy.data.objects.get(nm)
        if ob:
            me = ob.data; bpy.data.objects.remove(ob, do_unlink=True); bpy.data.meshes.remove(me)
        sa.raceway(nm, math.pi + dph, 4.0, Z0 - 0.6, R, 0.34, 0.26, coll, root, m["steel"])
    NB.build_hull(prefix, coll, root, m)
    NB.build_bay_hollow(prefix, coll, root, m)
    rig, doors, hinges = NB.build_rig_and_doors(prefix, coll, root, m, rig_name)
    for side in ("L", "R"):
        hg = hinges[side][0]
        hg["hinge_info"] = hg["hinge_info"].replace("SS_V4_Rig", rig_name)
        _flap_onto_door(bpy.data.objects[f"{prefix}_Flap_Fwd_{side}"], hg, hg.parent)
    return rig, root, doors, hinges, m

configure()
HALF = NB.HALF
