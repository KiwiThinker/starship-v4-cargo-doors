"""Starship V4 ship with clamshell cargo-bay doors (Blender 4.2).

Builds on the parametric ship in starship_asset.py (copied from /workspace/projects/starship-asset/src).
The standard hull is replaced by one with a leeward opening in the nose, two door shells hinged on
straight axes, and a payload bay (liner, floor, ceiling, jambs, cargo bar, racks, cargo, bay lights).

Frame: metres, +Z up, ship base at Z=0. Windward (tiles) = -Y, leeward = +Y (azimuth phi = pi).
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import starship_asset as sa

TAU = sa.TAU
V4 = dict(sa.PRESETS["V4"]["ship"])
R, H, ZB = V4["radius"], V4["height"], V4["barrel_top"]
NOSE_PTS, NOSE_R = sa.ogive(R, ZB, H)
Z_TAN = NOSE_PTS[69][0]          # where the ogive meets the spherical tip cap

def r_of(z):
    return R if z <= ZB else NOSE_R(z)

# ------------------------------------------------------------------ door layout (illustrative, read off the concept)
Z0, Z1 = 50.8, 67.4              # bay opening: top of crew section -> just below the nose tip
STEP = TAU / sa.N_SEG
HALF = 20 * STEP                 # opening half-angle 56.25 deg (on the 128-segment hull grid)
PHI_C = math.pi                  # centred on the leeward side
G_HINGE, G_CENTRE = 0.025, 0.015 # seam gaps (m): hinge side, centre (per door)
G_Z0, G_Z1 = 0.03, 0.05          # seam gaps at the bottom and top edges
T_DOOR = 0.07                    # door skin thickness
BAY_IN = 0.45                    # bay liner inset from the hull surface
HINGE_CLEAR = 0.03               # hinge axis sits this far outside the hull at its closest point
OPEN_DEG = 105.0                 # default full-open angle

# ------------------------------------------------------------------ materials
def mat(name, color, rough, metal=0.0, emit=None, strength=0.0):
    return sa._principled(name, color, rough, metal, emit, strength)

def mats():
    m = sa.materials()
    m["door_inner"] = mat("Door_Inner_Grey", (0.42, 0.43, 0.45), 0.55, 0.6)
    m["liner"] = mat("Bay_Liner_Grey", (0.50, 0.51, 0.53), 0.6, 0.2)
    m["liner_rib"] = mat("Bay_Rib_Grey", (0.30, 0.31, 0.33), 0.45, 0.8)
    m["floor"] = mat("Bay_Floor_Grey", (0.36, 0.37, 0.39), 0.5, 0.5)
    m["jamb"] = mat("Bay_Jamb_Dark", (0.08, 0.08, 0.09), 0.5, 0.4)
    m["bar"] = mat("Cargo_Bar_Steel", (0.55, 0.56, 0.58), 0.3, 1.0)
    m["rack"] = mat("Cargo_Rack_Black", (0.025, 0.025, 0.028), 0.45, 0.3)
    m["c_white"] = mat("Cargo_White", (0.78, 0.79, 0.80), 0.45)
    m["c_foil"] = mat("Cargo_Foil_Gold", (0.80, 0.55, 0.20), 0.28, 1.0)
    m["c_dark"] = mat("Cargo_Grey", (0.16, 0.17, 0.18), 0.5, 0.3)
    return m

# ------------------------------------------------------------------ profile shared by hull, doors and bay
def profile():
    zs = [i * 0.5 for i in range(int(ZB / 0.5) + 1)]
    if zs[-1] < ZB:
        zs.append(ZB)
    z = ZB
    while z + 0.2 < Z_TAN - 1e-6:
        z += 0.2
        zs.append(round(z, 4))
    zs = sorted(set([round(v, 4) for v in zs] + [Z0, Z1]))
    out = []
    for v in zs:
        if out and v - out[-1] < 0.06:
            if v in (Z0, Z1):
                out[-1] = v
            continue
        out.append(v)
    return [(z, r_of(z)) for z in out] + list(NOSE_PTS[69:])

Z_FULL = H - 2.2
def tile_half(z):
    zig = math.radians(3.0) * ((int(z / 0.92) % 2) * 2 - 1)
    return math.radians(90) + zig

def hull_mat_fn(z, ph):
    return 1 if (z > Z_FULL or abs(ph) <= tile_half(z)) else 0

# ------------------------------------------------------------------ bmesh helpers
def bm_to_obj(name, bm, mat_list, coll, parent=None, recalc=True):
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me); bm.free()
    for mm in mat_list:
        me.materials.append(mm)
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob

def add_shell(bm, go, gi, mi_out, mi_in, mi_side, smooth=True):
    """Closed solid between two matching vertex grids (rows x cols): outer go, inner gi."""
    vo = [[bm.verts.new(p) for p in row] for row in go]
    vi = [[bm.verts.new(p) for p in row] for row in gi]
    nr, nc = len(go), len(go[0])
    def f(vs, mi, sm):
        fa = bm.faces.new(vs); fa.material_index = mi; fa.smooth = sm
    for i in range(nr - 1):
        for j in range(nc - 1):
            f((vo[i][j], vo[i][j + 1], vo[i + 1][j + 1], vo[i + 1][j]), mi_out, smooth)
            f((vi[i][j], vi[i + 1][j], vi[i + 1][j + 1], vi[i][j + 1]), mi_in, smooth)
    for j in range(nc - 1):
        f((vo[0][j], vi[0][j], vi[0][j + 1], vo[0][j + 1]), mi_side, False)
        f((vo[-1][j], vo[-1][j + 1], vi[-1][j + 1], vi[-1][j]), mi_side, False)
    for i in range(nr - 1):
        f((vo[i][0], vo[i + 1][0], vi[i + 1][0], vi[i][0]), mi_side, False)
        f((vo[i][-1], vi[i][-1], vi[i + 1][-1], vo[i + 1][-1]), mi_side, False)

def arc_grid(zs, pa_fn, pb_fn, r_fn, ncol):
    g = []
    for z in zs:
        pa, pb = pa_fn(z), pb_fn(z)
        g.append([r_fn(z) * sa.d_phi(pa + (pb - pa) * j / ncol) + Vector((0, 0, z)) for j in range(ncol + 1)])
    return g

def add_box(bm, center, size, rot=Matrix.Identity(3)):
    sa.bm_box(bm, center, size, rot)

# ------------------------------------------------------------------ hull with the bay opening
def build_hull(pre, coll, root, m):
    prof = profile()
    ml = [m["steel"], m["tiles"]]
    lower = [p for p in prof if p[0] <= Z0 + 1e-6]
    mid = [p for p in prof if Z0 - 1e-6 <= p[0] <= Z1 + 1e-6]
    upper = [p for p in prof if p[0] >= Z1 - 1e-6]
    meshes = [sa.revolve(pre + "_tmpA", lower, ml, hull_mat_fn),
              sa.revolve(pre + "_tmpB", mid, ml, hull_mat_fn, nseg=sa.N_SEG - 40,
                         phi_range=(PHI_C + HALF, PHI_C + TAU - HALF)),
              sa.revolve(pre + "_tmpC", upper, ml, hull_mat_fn)]
    bm = bmesh.new()
    for me in meshes:
        bm.from_mesh(me); bpy.data.meshes.remove(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-4)
    ob = bm_to_obj(pre + "_Hull", bm, ml, coll, root)
    sol = ob.modifiers.new("Solidify", 'SOLIDIFY'); sol.thickness = 0.06; sol.offset = -1
    return ob

# ------------------------------------------------------------------ hinge axis (straight line just outside the hull)
def hinge_axis(phi_h):
    """Best straight hinge line in the meridian plane at phi_h: tangent to the hull profile at the
    height that minimises the largest gap to the door edge, pushed out by HINGE_CLEAR."""
    best = None
    zs = [Z0 + (Z1 - Z0) * i / 400 for i in range(401)]
    for k in range(40, 361):
        zt = Z0 + (Z1 - Z0) * k / 400
        h = 1e-4; s = (r_of(zt + h) - r_of(zt - h)) / (2 * h)
        g = max(r_of(zt) + s * (z - zt) - r_of(z) for z in zs)
        if best is None or g < best[0]:
            best = (g, zt, s)
    g, zt, s = best
    d = sa.d_phi(phi_h)
    A = (r_of(zt) + HINGE_CLEAR) * d + Vector((0, 0, zt))
    u = (s * d + Vector((0, 0, 1))).normalized()
    return A, u, zt, g + HINGE_CLEAR

def rot_about(p, A, u, ang):
    return Matrix.Rotation(ang, 3, u) @ (p - A) + A

# ------------------------------------------------------------------ doors
def door_rows():
    zs = [z for z, _ in profile() if Z0 + G_Z0 + 0.05 < z < Z1 - G_Z1 - 0.05]
    return [Z0 + G_Z0] + zs + [Z1 - G_Z1]

def door_phis(side):
    """(phi at the hinge edge, phi at the centre edge) as functions of z; sgn +1 = L (phi > pi)."""
    sgn = 1 if side == "L" else -1
    ph_h = PHI_C + sgn * HALF
    hinge = lambda z: ph_h - sgn * G_HINGE / r_of(z)
    centre = lambda z: PHI_C + sgn * G_CENTRE / r_of(z)
    return ph_h, hinge, centre, sgn

def build_door(pre, side, coll, m):
    ph_h, hinge, centre, sgn = door_phis(side)
    zs = door_rows()
    ncol = 40
    bm = bmesh.new()
    go = arc_grid(zs, hinge, centre, r_of, ncol)
    gi = arc_grid(zs, hinge, centre, lambda z: r_of(z) - T_DOOR, ncol)
    add_shell(bm, go, gi, 0, 1, 1)
    # inner frames (horizontal ribs) and edge stiffeners
    r_a = lambda z: r_of(z) - T_DOOR + 0.01
    r_b = lambda z: r_of(z) - T_DOOR - 0.15
    n_rib = 8
    for k in range(n_rib):
        zc = Z0 + 0.45 + (Z1 - Z0 - 1.1) * k / (n_rib - 1)
        rz = [zc - 0.05, zc + 0.05]
        ha = lambda z: hinge(z) - sgn * 0.10 / r_of(z)
        ca = lambda z: centre(z) + sgn * 0.10 / r_of(z)
        add_shell(bm, arc_grid(rz, ha, ca, r_a, 24), arc_grid(rz, ha, ca, r_b, 24), 1, 1, 1, False)
    zs_s = [z for z in zs if Z0 + 0.15 < z < Z1 - 0.2]
    for a_fn, b_fn in ((lambda z: hinge(z) - sgn * 0.04 / r_of(z), lambda z: hinge(z) - sgn * 0.16 / r_of(z)),
                       (lambda z: centre(z) + sgn * 0.16 / r_of(z), lambda z: centre(z) + sgn * 0.04 / r_of(z))):
        add_shell(bm, arc_grid(zs_s, a_fn, b_fn, r_a, 2), arc_grid(zs_s, a_fn, b_fn, r_b, 2), 1, 1, 1, False)
    ob = bm_to_obj(f"{pre}_CargoDoor_{side}", bm, [m["steel"], m["door_inner"]], coll)
    return ob

# ------------------------------------------------------------------ payload bay interior
BODY_ARC = (PHI_C + HALF, PHI_C + TAU - HALF)   # everything except the opening

def revolve_obj(name, prof, mm, coll, root, nseg=96, smooth=True, phi_range=None):
    me = sa.revolve(name, prof, [mm], None, nseg, smooth=smooth, phi_range=phi_range)
    ob = bpy.data.objects.new(name, me); coll.objects.link(ob); ob.parent = root
    return ob

def bay_r(z):
    return r_of(z) - BAY_IN

def build_bay(pre, coll, root, m):
    obs = []
    prof = profile()
    rows = [z for z, _ in prof if Z0 < z < Z1]
    # liner (full circle), floor and ceiling
    obs.append(revolve_obj(pre + "_Bay_Liner", [(Z0 - 0.02, bay_r(Z0))] + [(z, bay_r(z)) for z in rows] +
                           [(Z1, bay_r(Z1))], m["liner"], coll, root, sa.N_SEG - 40, phi_range=BODY_ARC))
    obs.append(revolve_obj(pre + "_Bay_Floor", [(Z0 - 0.14, R - 0.061), (Z0 - 0.002, R - 0.061), (Z0 - 0.002, 0.0)],
                           m["floor"], coll, root, 128, smooth=False))
    zc = Z1 + 0.005
    obs.append(revolve_obj(pre + "_Bay_Ceiling", [(zc, r_of(zc) - 0.09), (zc, 0.0)], m["liner"], coll, root, 96, False))
    # liner frames (rings) and stringers
    z = Z0 + 1.0
    while z < Z1 - 0.6:
        rr = bay_r(z + 0.06)
        obs.append(revolve_obj(f"{pre}_Bay_Frame_{len(obs):02d}",
                               [(z - 0.06, bay_r(z - 0.06) + 0.005), (z - 0.06, rr - 0.09), (z + 0.06, rr - 0.09),
                                (z + 0.06, rr + 0.005)], m["liner_rib"], coll, root, sa.N_SEG - 40, smooth=False,
                               phi_range=BODY_ARC))
        z += 1.6
    # hinge-side jambs: slabs just on the body side of each hinge edge, hull skin -> liner
    bm = bmesh.new()
    zs = [Z0] + rows + [Z1]
    for sgn in (1, -1):
        ph = PHI_C + sgn * HALF
        a = lambda z, ph=ph, sgn=sgn: ph + sgn * 0.002 / r_of(z)
        b = lambda z, ph=ph, sgn=sgn: ph + sgn * 0.04 / r_of(z)
        add_shell(bm, arc_grid(zs, a, b, lambda z: r_of(z) - 0.005, 2),
                  arc_grid(zs, a, b, lambda z: bay_r(z) - 0.01, 2), 0, 0, 0, False)
    obs.append(bm_to_obj(pre + "_Bay_Jambs", bm, [m["jamb"]], coll, root))
    # cargo bar (central spine) + rack shelves + cargo
    obs.append(revolve_obj(pre + "_CargoBar", [(Z0 - 0.002, 0.32), (zc, 0.32), (zc, 0.0)], m["bar"], coll, root, 32))
    shelves = [Z0, 53.9, 57.0, 60.0, 62.8, 65.2]
    bmr = bmesh.new(); bmc = [bmesh.new() for _ in range(3)]
    for t in range(len(shelves)):
        zs0 = shelves[t]
        z_top = shelves[t + 1] if t + 1 < len(shelves) else 66.6
        if t > 0:   # shelf ring (floor is the first shelf)
            rs = bay_r(zs0 + 0.08) - 0.12
            obs.append(revolve_obj(f"{pre}_Rack_Shelf_{t}", [(zs0, 0.32), (zs0, rs), (zs0 + 0.08, rs), (zs0 + 0.08, 0.32)],
                                   m["rack"], coll, root, 64, smooth=False))
            zs0 += 0.08
        # collar on the bar
        obs.append(revolve_obj(f"{pre}_Rack_Collar_{t}", [(zs0, 0.32), (zs0, 0.45), (zs0 + 0.35, 0.45), (zs0 + 0.35, 0.32)],
                               m["rack"], coll, root, 32, smooth=False))
        hb = z_top - zs0 - 0.35
        if hb < 0.6:
            continue
        rr = bay_r(zs0 + hb) - 0.15
        # cargo sits behind and beside the bar; the front (+Y, phi = pi) is left open so the bar shows
        if rr > 2.4:
            angs, ri = (0, 55, -55, 112, -112), 0.9
        else:
            angs, ri = (0, 90, -90), 0.62
        half_gap = math.radians(min(abs(angs[1] - angs[0]), 90) / 2)
        w = max(min(ri * math.tan(half_gap) - 0.06, 0.85), 0.25)
        ro = math.sqrt(max(rr * rr - w * w, 0.0))
        if ro - ri < 0.5:
            continue
        for k, deg in enumerate(angs):
            ph = math.radians(deg)
            dr, tn = sa.d_phi(ph), sa.t_phi(ph)
            rot = Matrix((tn, dr, Vector((0, 0, 1)))).transposed()
            c = dr * ((ri + ro) / 2) + Vector((0, 0, zs0 + hb / 2))
            add_box(bmc[(k + t) % 3], c, (2 * w, ro - ri, hb), rot)
            for sz in (-0.28, 0.28):      # two dark tie-down straps per box
                add_box(bmr, c + Vector((0, 0, sz * hb)), (2 * w + 0.03, ro - ri + 0.03, 0.06), rot)
            # rack post at the outer corners
            for sx in (-1, 1):
                p = dr * (ro - 0.05) + tn * (sx * (w + 0.06)) + Vector((0, 0, zs0 + hb / 2))
                add_box(bmr, p, (0.08, 0.08, hb + 0.2), rot)
    # ladder rails + rungs on the front of the cargo bar
    dr, tn = sa.d_phi(PHI_C), sa.t_phi(PHI_C)
    rot = Matrix((tn, dr, Vector((0, 0, 1)))).transposed()
    zl0, zl1 = Z0, 65.2
    for sx in (-1, 1):
        add_box(bmr, dr * 0.42 + tn * (sx * 0.22) + Vector((0, 0, (zl0 + zl1) / 2)), (0.06, 0.08, zl1 - zl0), rot)
    zr = zl0 + 0.35
    while zr < zl1 - 0.2:
        add_box(bmr, dr * 0.42 + Vector((0, 0, zr)), (0.44, 0.05, 0.05), rot)
        zr += 0.4
    obs.append(bm_to_obj(pre + "_Rack_Straps_Posts", bmr, [m["rack"]], coll, root))
    for i, key in enumerate(("c_white", "c_foil", "c_dark")):
        ob = bm_to_obj(f"{pre}_Cargo_{i + 1}", bmc[i], [m[key]], coll, root)
        bv = ob.modifiers.new("Bevel", 'BEVEL'); bv.width = 0.035; bv.segments = 2; bv.limit_method = 'ANGLE'
        obs.append(ob)
    # bay lights (inside the bay; dark when the doors are shut)
    for nm, loc, size, energy in (("Top", (0, 0.0, Z1 - 0.35), 1.2, 350.0),):
        ld = bpy.data.lights.new(f"{pre}_BayLight_{nm}", 'AREA'); ld.shape = 'DISK'; ld.size = size
        ld.energy = energy; ld.color = (1.0, 0.97, 0.92)
        lo = bpy.data.objects.new(ld.name, ld); coll.objects.link(lo); lo.parent = root; lo.location = loc
    for t in range(len(shelves)):
        z_top = shelves[t + 1] if t + 1 < len(shelves) else 66.6
        zm = (shelves[t] + z_top) / 2
        ld = bpy.data.lights.new(f"{pre}_BayLight_Tier{t}", 'POINT'); ld.shadow_soft_size = 0.15
        ld.energy = 60.0 if t < 4 else 30.0; ld.color = (1.0, 0.97, 0.92)
        lo = bpy.data.objects.new(ld.name, ld); coll.objects.link(lo); lo.parent = root
        lo.location = sa.d_phi(PHI_C) * min(1.4, bay_r(z_top) * 0.5) + Vector((0, 0, zm))
    return obs

# ------------------------------------------------------------------ crew-section details below the doors
def build_crew_details(pre, coll, root, m):
    for k, deg in enumerate((-44, -36, -28, -20, 20, 28, 36, 44)):
        ph = PHI_C + math.radians(deg)
        sa.raceway(f"{pre}_CrewWindow_{k + 1}", ph, 48.7, 49.5, R, 0.5, 0.06, coll, root, m["window"])

# ------------------------------------------------------------------ rig
def add_float_prop(ob, key, val, lo, hi, desc, soft=None):
    ob[key] = val
    ui = ob.id_properties_ui(key)
    kw = dict(min=lo, max=hi, default=val, description=desc)
    if soft:
        kw.update(soft_min=soft[0], soft_max=soft[1])
    ui.update(**kw)
    try:
        ob.property_overridable_library_set(f'["{key}"]', True)
    except Exception:
        pass

def build_rig_and_doors(pre, coll, root, m, rig_name="SS_V4_Rig"):
    rig = bpy.data.objects.new(rig_name, None); coll.objects.link(rig)
    rig.empty_display_type = 'CIRCLE'; rig.empty_display_size = 7.0
    root.parent = rig
    add_float_prop(rig, "doors_open", 0.0, 0.0, 1.0,
                   "Cargo bay doors: 0 = sealed flush, 1 = fully open (open_angle_deg). Eased in and out by the driver")
    add_float_prop(rig, "open_angle_deg", OPEN_DEG, 0.0, 115.0,
                   "Door angle in degrees when doors_open = 1 (clearance-checked up to 110)", soft=(90.0, 110.0))
    doors, hinges, rest = {}, {}, {}
    for side in ("L", "R"):
        ph_h, hinge, centre, sgn = door_phis(side)
        A, u, zt, gmax = hinge_axis(ph_h)
        door = build_door(pre, side, coll, m)
        # which way is "outward"? rotate the door's middle point a little and see if it leaves the hull
        zc = 0.5 * (Z0 + Z1)
        pc = r_of(zc) * sa.d_phi(0.5 * (hinge(zc) + centre(zc))) + Vector((0, 0, zc))
        q = rot_about(pc, A, u, math.radians(10))
        sign = 1.0 if q.xy.length > pc.xy.length else -1.0
        x = sa.d_phi(ph_h); x = (x - u * x.dot(u)).normalized(); y = u.cross(x)
        M = Matrix((x, y, u)).transposed().to_4x4()
        mount = bpy.data.objects.new(f"{pre}_Hinge_{side}_Mount", None); coll.objects.link(mount)
        mount.empty_display_type = 'PLAIN_AXES'; mount.empty_display_size = 0.6
        mount.parent = root; mount.matrix_basis = Matrix.Translation(A) @ M
        rest[side] = Matrix.Translation(A) @ M          # world matrix of the hinge at rest (root and rig sit at the origin)
        hg = bpy.data.objects.new(f"{pre}_Hinge_{side}", None); coll.objects.link(hg)
        hg.empty_display_type = 'SINGLE_ARROW'; hg.empty_display_size = 3.0
        hg.parent = mount
        hg["hinge_info"] = f"Local Z = hinge axis (tangent at z={zt:.2f} m, max edge gap {gmax:.2f} m). Driven by SS_V4_Rig."
        fc = hg.driver_add("rotation_euler", 2)
        dr = fc.driver; dr.type = 'SCRIPTED'
        for vn, path in (("o", '["doors_open"]'), ("a", '["open_angle_deg"]')):
            v = dr.variables.new(); v.name = vn; v.type = 'SINGLE_PROP'
            v.targets[0].id_type = 'OBJECT'; v.targets[0].id = rig; v.targets[0].data_path = path
        dr.expression = f"{sign:+.0f}*radians(a)*smoothstep(0.0, 1.0, o)"
        hinges[side] = (hg, A, u, sign)
        doors[side] = door
    for side in ("L", "R"):
        hg = hinges[side][0]; door = doors[side]
        door.parent = hg
        door.matrix_parent_inverse = rest[side].inverted()      # no view-layer update needed (collection may be unlinked)
    return rig, doors, hinges

# ------------------------------------------------------------------ hollow payload bay (no decks, racks, cargo or bar)
def build_bay_hollow(pre, coll, root, m, strips=True):
    """Clean empty bay: liner (the back wall), floor and ceiling bulkheads, hinge-edge jambs, flush seam strips."""
    obs = []
    prof = profile()
    rows = [z for z, _ in prof if Z0 < z < Z1]
    obs.append(revolve_obj(pre + "_Bay_Liner", [(Z0 - 0.02, bay_r(Z0))] + [(z, bay_r(z)) for z in rows] +
                           [(Z1, bay_r(Z1))], m["liner"], coll, root, sa.N_SEG - 40, phi_range=BODY_ARC))
    obs.append(revolve_obj(pre + "_Bay_Floor", [(Z0 - 0.14, R - 0.061), (Z0 - 0.002, R - 0.061), (Z0 - 0.002, 0.0)],
                           m["floor"], coll, root, 128, smooth=False))
    zc = Z1 + 0.005
    obs.append(revolve_obj(pre + "_Bay_Ceiling", [(zc, r_of(zc) - 0.09), (zc, 0.0)], m["liner"], coll, root, 96, False))
    bm = bmesh.new()
    zs = [Z0] + rows + [Z1]
    for sgn in (1, -1):
        ph = PHI_C + sgn * HALF
        a = lambda z, ph=ph, sgn=sgn: ph + sgn * 0.002 / r_of(z)
        b = lambda z, ph=ph, sgn=sgn: ph + sgn * 0.04 / r_of(z)
        add_shell(bm, arc_grid(zs, a, b, lambda z: r_of(z) - 0.005, 2),
                  arc_grid(zs, a, b, lambda z: bay_r(z) - 0.01, 2), 0, 0, 0, False)
    obs.append(bm_to_obj(pre + "_Bay_Jambs", bm, [m["jamb"]], coll, root))
    if strips:   # thin vertical seam strips on the back wall, 1.2 cm proud (the satellite keeps 15 cm clear of the liner)
        bm = bmesh.new()
        sz = [Z0 + 0.15] + [z for z in rows if Z0 + 0.15 < z < Z1 - 0.15] + [Z1 - 0.15]
        for deg in range(-90, 91, 30):          # about the windward back wall (phi = 0)
            c = math.radians(deg)
            a = lambda z, c=c: c - 0.035 / bay_r(z)
            b = lambda z, c=c: c + 0.035 / bay_r(z)
            add_shell(bm, arc_grid(sz, a, b, lambda z: bay_r(z) - 0.002, 2),
                      arc_grid(sz, a, b, lambda z: bay_r(z) - 0.012, 2), 0, 0, 0, False)
        obs.append(bm_to_obj(pre + "_Bay_LinerSeams", bm, [m["liner_rib"]], coll, root))
    return obs

# ------------------------------------------------------------------ the whole asset
def build_ship_with_doors(coll, hollow=False, prefix="SSV4", rig_name="SS_V4_Rig"):
    m = mats()
    P = dict(V4)
    root = sa.build_ship("V4", P, coll, "tanker")          # tanker variant = no PEZ door
    old = bpy.data.objects.get("V4_Ship_tanker_Hull")
    bpy.data.objects.remove(old, do_unlink=True)
    for ob in list(coll.objects):
        if ob.name.startswith("V4_Ship_tanker"):
            ob.name = ob.name.replace("V4_Ship_tanker", prefix)
    pre = prefix
    build_hull(pre, coll, root, m)
    if hollow:
        build_bay_hollow(pre, coll, root, m)
    else:
        build_bay(pre, coll, root, m)
    build_crew_details(pre, coll, root, m)
    rig, doors, hinges = build_rig_and_doors(pre, coll, root, m, rig_name)
    return rig, root, doors, hinges

# ------------------------------------------------------------------ satellite envelope (what can ride in the bay and still slide out)
SAT_Z0 = Z0 + 0.12               # satellite base plane (ship Z)
SAT_Z1 = Z1 - 0.15               # satellite top
SAT_GAP = 0.15                   # clearance to the bay liner and to the jamb walls while sliding out along +Y

def rho_use(z_ship):
    """Radius of the largest coaxial round cross-section that fits the bay at height z AND can slide out along +Y.
    The hinge-edge jambs are radial walls at +-HALF from the opening axis; their inner ends sit at distance
    bay_r(z) from the axis, so a circle clears them only if rho <= bay_r(z) * sin(HALF) (minus the clearance).
    That is always tighter than the liner (bay_r - 15 cm)."""
    return min(bay_r(z_ship) - SAT_GAP, bay_r(z_ship) * math.sin(HALF) - SAT_GAP)
