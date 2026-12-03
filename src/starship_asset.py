"""Parametric SpaceX Starship (ship + Super Heavy booster) for Blender 4.2, V3 and V4 presets.

Import from a Blender Python session (or run build_asset_file.py):

    import starship_asset as sa
    root = sa.build_starship(version="V3", part="ship", variant="standard", collection=my_coll)

Conventions
- Metres, +Z up. Each vehicle's lowest point sits at Z = 0 (ship: bottom edge of the aft skirt;
  booster: the lowest nozzle exit, which is how SpaceX's 72 m booster height appears to be measured).
- Azimuth phi: 0 = windward (-Y, heat-shield tiles), pi = leeward (+Y, bare steel, PEZ door).
- Every part is parented to an empty "<V>_<Part>_Root" at the origin. Flap objects have their origin
  on the hinge line, so rotating a flap about its local Z axis folds it.
- Hull materials are procedural (no image files): stainless steel with ring seams, hex-ish black tiles.
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix

# ------------------------------------------------------------------ presets (metres)
# Sources and confidence are listed in README.md. V4 values are early claims / our estimates.
PRESETS = {
    "V3": {
        "ship": dict(
            height=52.1, barrel_top=33.6, radius=4.5,
            # tank split (z of the domes, approximate): engine bay | LOX | CH4 | payload bay
            aft_dome=4.5, common_dome=17.5, fwd_dome=28.5,
            sl_engines=3, sl_exit_r=0.65, sl_ring_r=0.85,
            vac_engines=3, vac_exit_r=1.15, vac_ring_r=3.15, vac_bell=2.6,
            aft_flap=dict(z0=0.8, z1=11.0, span=4.0, tip_top=6.6, thick=0.5),
            fwd_flap=dict(dz0=-1.0, dz1=7.6, span_root=3.2, span_tip=1.0, thick=0.42, phi_deg=110),
            door=(30.8, 33.0, 0.62),          # PEZ / payload door z0, z1, half-width (rad)
        ),
        "booster": dict(
            height=72.3, skirt=2.6, truss=3.6, radius=4.5,
            aft_dome=6.6, common_dome=40.0, fwd_dome=66.5,
            engines=(3, 10, 20), ring_r=(0.85, 2.45, 3.85), exit_r=(0.65, 0.65, 0.59),
            exit_z=(0.0, 0.2, 0.45),
            grid_fin_z=61.0, grid_fin_phis_deg=(90, 180, -90),
            chine=(8.0, 40.0),
        ),
    },
    "V4": {
        "ship": dict(
            height=70.0, barrel_top=51.5, radius=4.5,
            aft_dome=4.5, common_dome=27.2, fwd_dome=46.4,
            sl_engines=3, sl_exit_r=0.65, sl_ring_r=0.85,
            vac_engines=6, vac_exit_r=1.0, vac_ring_r=3.2, vac_bell=2.4,
            aft_flap=dict(z0=0.8, z1=11.0, span=4.0, tip_top=6.6, thick=0.5),
            fwd_flap=dict(dz0=-1.0, dz1=7.6, span_root=3.2, span_tip=1.0, thick=0.42, phi_deg=110),
            door=(48.7, 50.9, 0.62),
        ),
        "booster": dict(
            height=80.0, skirt=2.6, truss=3.6, radius=4.5,
            aft_dome=6.6, common_dome=44.2, fwd_dome=74.2,
            engines=(3, 10, 20), ring_r=(0.85, 2.45, 3.85), exit_r=(0.65, 0.65, 0.59),
            exit_z=(0.0, 0.2, 0.45),
            grid_fin_z=68.7, grid_fin_phis_deg=(90, 180, -90),
            chine=(8.0, 44.0),
        ),
    },
}

N_SEG = 128
TAU = 2 * math.pi

def d_phi(phi):
    return Vector((math.sin(phi), -math.cos(phi), 0.0))

def t_phi(phi):
    return Vector((math.cos(phi), math.sin(phi), 0.0))

def wrap(phi):
    return (phi + math.pi) % TAU - math.pi

# ------------------------------------------------------------------ materials (shared, created once)
MATS = {}

def _principled(name, color, rough, metal=0.0, emit=None, strength=0.0, wb=None):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*emit, 1)
        b.inputs["Emission Strength"].default_value = strength
    m.diffuse_color = (*(wb or color), 1)
    m.roughness = rough
    return m

def _steel(name="SS_Stainless_Steel", ring_h=1.83, base=(0.60, 0.61, 0.63), wb=(0.62, 0.63, 0.66)):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links.new
    b = N["Principled BSDF"]
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Base Color"].default_value = (*base, 1)
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ"); L(tc.outputs["Object"], sep.inputs[0])
    # vertical brushed streaks: noise stretched along Z
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (3.0, 3.0, 0.08)
    L(tc.outputs["Object"], mp.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 2.5
    nz.inputs["Detail"].default_value = 6.0
    L(mp.outputs["Vector"], nz.inputs["Vector"])
    rr = N.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value = 0.16; rr.inputs["To Max"].default_value = 0.34
    L(nz.outputs["Fac"], rr.inputs["Value"]); L(rr.outputs["Result"], b.inputs["Roughness"])
    # slight colour mottling (heat tint / weld discolouration)
    nz2 = N.new("ShaderNodeTexNoise"); nz2.inputs["Scale"].default_value = 0.08
    L(tc.outputs["Object"], nz2.inputs["Vector"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = (*base, 1)
    mix.inputs[7].default_value = (base[0] * 0.86, base[1] * 0.84, base[2] * 0.80, 1)
    fr = N.new("ShaderNodeMapRange"); fr.inputs["From Min"].default_value = 0.45; fr.inputs["From Max"].default_value = 0.7
    L(nz2.outputs["Fac"], fr.inputs["Value"]); L(fr.outputs["Result"], mix.inputs[0])
    L(mix.outputs[2], b.inputs["Base Color"])
    # ring weld seams every ring_h metres (object Z), as a bump groove
    dv = N.new("ShaderNodeMath"); dv.operation = 'DIVIDE'; dv.inputs[1].default_value = ring_h
    L(sep.outputs["Z"], dv.inputs[0])
    fc = N.new("ShaderNodeMath"); fc.operation = 'FRACT'; L(dv.outputs[0], fc.inputs[0])
    pp = N.new("ShaderNodeMath"); pp.operation = 'PINGPONG'; pp.inputs[1].default_value = 0.5
    L(fc.outputs[0], pp.inputs[0])
    sm = N.new("ShaderNodeMapRange"); sm.interpolation_type = 'SMOOTHSTEP'
    sm.inputs["From Min"].default_value = 0.0; sm.inputs["From Max"].default_value = 0.012
    L(pp.outputs[0], sm.inputs["Value"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.6
    bump.inputs["Distance"].default_value = 0.01
    L(sm.outputs["Result"], bump.inputs["Height"]); L(bump.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*wb, 1); m.metallic = 1.0; m.roughness = 0.25
    return m

def _tiles(name="TPS_Black_Tiles", cell=0.40):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; L = nt.links.new
    b = N["Principled BSDF"]
    b.inputs["Specular IOR Level"].default_value = 0.25
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / cell, 1 / cell, 1.15 / cell)
    L(tc.outputs["Object"], mp.inputs["Vector"])
    vo = N.new("ShaderNodeTexVoronoi"); vo.feature = 'DISTANCE_TO_EDGE'; vo.inputs["Randomness"].default_value = 0.15
    L(mp.outputs["Vector"], vo.inputs["Vector"])
    vc = N.new("ShaderNodeTexVoronoi"); vc.feature = 'F1'; vc.inputs["Randomness"].default_value = 0.15
    L(mp.outputs["Vector"], vc.inputs["Vector"])
    # per-tile shade: mostly near-black, a few lighter "replacement" tiles
    ramp = N.new("ShaderNodeValToRGB")
    e = ramp.color_ramp.elements
    e[0].position = 0.0; e[0].color = (0.018, 0.018, 0.02, 1)
    e[1].position = 0.93; e[1].color = (0.03, 0.03, 0.033, 1)
    e3 = e.new(0.965); e3.color = (0.075, 0.075, 0.08, 1)
    ramp.color_ramp.interpolation = 'CONSTANT'
    sepc = N.new("ShaderNodeSeparateColor"); L(vc.outputs["Color"], sepc.inputs[0])
    L(sepc.outputs[0], ramp.inputs["Fac"])
    # grout lines
    gr = N.new("ShaderNodeMapRange"); gr.inputs["From Min"].default_value = 0.0; gr.inputs["From Max"].default_value = 0.09
    L(vo.outputs["Distance"], gr.inputs["Value"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = (0.09, 0.09, 0.095, 1)   # lighter gap filler shows the tile pattern
    L(ramp.outputs["Color"], mix.inputs[7]); L(gr.outputs["Result"], mix.inputs[0])
    L(mix.outputs[2], b.inputs["Base Color"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.9; rr.inputs["To Max"].default_value = 0.68
    L(gr.outputs["Result"], rr.inputs["Value"]); L(rr.outputs["Result"], b.inputs["Roughness"])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.8; bump.inputs["Distance"].default_value = 0.012
    L(gr.outputs["Result"], bump.inputs["Height"]); L(bump.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (0.035, 0.035, 0.04, 1); m.roughness = 0.7
    return m

def materials():
    if not MATS:
        MATS["steel"] = _steel()
        MATS["tiles"] = _tiles()
        # flat flap faces mirror the studio horizon and read as white; a darker steel keeps them metallic
        MATS["flap_steel"] = _steel("SS_Flap_Steel", base=(0.40, 0.41, 0.43), wb=(0.5, 0.51, 0.54))
        MATS["black"] = _principled("Paint_Black_Aft", (0.025, 0.025, 0.028), 0.55)
        MATS["white"] = _principled("HLS_White_Paint", (0.80, 0.81, 0.82), 0.4, wb=(0.86, 0.87, 0.88))
        MATS["bell"] = _principled("Raptor_Nozzle", (0.16, 0.12, 0.09), 0.38, metal=0.9, wb=(0.20, 0.16, 0.12))
        MATS["engine"] = _principled("Raptor_Body", (0.30, 0.30, 0.31), 0.45, metal=0.8)
        MATS["dark"] = _principled("Interior_Dark", (0.03, 0.03, 0.033), 0.6)
        MATS["gridfin"] = _principled("GridFin_Steel", (0.35, 0.35, 0.36), 0.42, metal=1.0)
        MATS["window"] = _principled("HLS_Window", (0.01, 0.012, 0.02), 0.05, emit=(0.5, 0.7, 1.0), strength=0.6)
    return MATS

# ------------------------------------------------------------------ mesh helpers
def _obj(name, me, coll, parent=None):
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    if parent:
        ob.parent = parent
    return ob

def _mesh(name, verts, faces, mats, mat_idx=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.validate(); me.update()
    for m in mats:
        me.materials.append(m)
    if mat_idx is not None:
        me.polygons.foreach_set("material_index", mat_idx)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return me

def revolve(name, prof, mats, mat_fn=None, nseg=N_SEG, phi_range=None, smooth=True):
    """Surface of revolution. prof = [(z, r), ...] bottom->top; r == 0 at the end makes an apex.
    mat_fn(z_mid, phi_mid) -> material index. phi_range=(phi0, phi1) makes an open patch."""
    apex = prof[-1][1] == 0.0
    rings = prof[:-1] if apex else prof
    if phi_range:
        phis = [phi_range[0] + (phi_range[1] - phi_range[0]) * k / nseg for k in range(nseg + 1)]
        ncol = nseg
    else:
        phis = [TAU * k / nseg for k in range(nseg)]
        ncol = nseg
    P = len(phis)
    verts, faces, idx = [], [], []
    for z, r in rings:
        for ph in phis:
            verts.append(r * d_phi(ph) + Vector((0, 0, z)))
    for i in range(len(rings) - 1):
        zm = 0.5 * (rings[i][0] + rings[i + 1][0])
        for j in range(ncol):
            j2 = (j + 1) % P
            faces.append((i * P + j, i * P + j2, (i + 1) * P + j2, (i + 1) * P + j))
            pm = phis[j] + 0.5 * (TAU / nseg if not phi_range else (phis[1] - phis[0]))
            idx.append(mat_fn(zm, wrap(pm)) if mat_fn else 0)
    if apex:
        top = len(verts); verts.append(Vector((0, 0, prof[-1][0])))
        i = len(rings) - 1
        zm = 0.5 * (rings[-1][0] + prof[-1][0])
        for j in range(ncol):
            j2 = (j + 1) % P
            faces.append((i * P + j, i * P + j2, top))
            pm = phis[j] + 0.5 * TAU / nseg
            idx.append(mat_fn(zm, wrap(pm)) if mat_fn else 0)
    return _mesh(name, verts, faces, mats, idx, smooth)

def bm_box(bm, center, size, rot=Matrix.Identity(3)):
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    vs = []
    for x, y, z in ((-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                    (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)):
        vs.append(bm.verts.new(Vector(center) + rot @ Vector((x, y, z))))
    for f in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
        bm.faces.new([vs[i] for i in f])

def prism(name, poly, thick, mats, tile_sign=1):
    """Extrude a 2D polygon [(u, v), ...] (u = local X, v = local Z) by thick along local Y (centred).
    Faces whose world-ish normal points to -Y in local space get material 1 (tiles)."""
    n = len(poly)
    verts = [Vector((u, -thick / 2, v)) for u, v in poly] + [Vector((u, thick / 2, v)) for u, v in poly]
    faces = [tuple(reversed(range(n))), tuple(range(n, 2 * n))]
    for k in range(n):
        k2 = (k + 1) % n
        faces.append((k, k2, n + k2, n + k))
    me = _mesh(name, verts, faces, mats, None, smooth=False)
    # recompute: make normals consistent, then tile the -Y face
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = 1 if (len(mats) > 1 and f.normal.y * tile_sign < -0.5) else 0
    bm.to_mesh(me); bm.free()
    return me

def lathe(name, prof, mats, nseg=48, smooth=True, cap_top=False):
    me = revolve(name, prof, mats, None, nseg, smooth=smooth)
    return me

# ------------------------------------------------------------------ nose (spherically blunted tangent ogive)
def ogive(R, z_base, z_tip, rn=0.7):
    L = z_tip - z_base
    for _ in range(60):
        rho = (R * R + L * L) / (2 * R)
        x0 = L - math.sqrt((rho - rn) ** 2 - (rho - R) ** 2)
        L = (z_tip - z_base) + (x0 - rn)
    rho = (R * R + L * L) / (2 * R)
    x0 = L - math.sqrt((rho - rn) ** 2 - (rho - R) ** 2)
    z_sharp = z_base + L
    yt = rn * (rho - R) / (rho - rn)
    xt = x0 - math.sqrt(rn * rn - yt * yt)
    z_tan = z_sharp - xt
    z_sc = z_sharp - x0

    def r_of(z):
        if z <= z_base:
            return R
        if z >= z_tan:
            return math.sqrt(max(rn * rn - (z - z_sc) ** 2, 0.0))
        x = z_sharp - z
        return math.sqrt(max(rho * rho - (L - x) ** 2, 0.0)) + R - rho

    pts = []
    n = 70
    for i in range(1, n + 1):
        z = z_base + (z_tan - z_base) * (1 - (1 - i / n) ** 1.4)
        pts.append((z, r_of(z)))
    a0 = math.asin(max(-1.0, min((z_tan - z_sc) / rn, 1.0)))
    for i in range(1, 11):
        t = a0 + (math.pi / 2 - a0) * i / 10
        pts.append((z_sc + rn * math.sin(t), 0.0 if i == 10 else rn * math.cos(t)))
    return pts, r_of

# ------------------------------------------------------------------ engines
def raptor(name, exit_r, bell_len, xy, z_exit, coll, parent, vac=False):
    m = materials()
    throat = exit_r * (0.26 if vac else 0.36)
    prof = []
    for i in range(13):
        s = i / 12                        # 0 at exit, 1 at throat
        r = exit_r - (exit_r - throat) * (s ** 0.62)
        prof.append((z_exit + bell_len * s, r))
    bell = revolve(name + "_Bell", prof, [m["bell"]], None, 40)
    ob = _obj(name, bell, coll, parent)
    ob.location = (xy[0], xy[1], 0)
    sol = ob.modifiers.new("Solidify", 'SOLIDIFY'); sol.thickness = 0.03
    # powerhead: short cylinder + dome
    ph_r = max(throat * 1.25, 0.42)
    zt = z_exit + bell_len
    body_prof = [(zt - 0.05, throat * 1.05), (zt + 0.25, ph_r * 0.8), (zt + 0.5, ph_r),
                 (zt + 1.05, ph_r), (zt + 1.25, ph_r * 0.7), (zt + 1.32, 0.0)]
    body = revolve(name + "_Powerhead", body_prof, [m["engine"]], None, 24)
    pb = _obj(name + "_Powerhead", body, coll, ob)
    return ob

def engine_ring(prefix, count, ring_r, exit_r, bell_len, z_exit, phase, coll, parent, vac=False):
    obs = []
    for k in range(count):
        a = phase + TAU * k / count
        xy = (ring_r * math.cos(a), ring_r * math.sin(a)) if ring_r > 0 else (0, 0)
        obs.append(raptor(f"{prefix}_{k + 1:02d}", exit_r, bell_len, xy, z_exit, coll, parent, vac))
    return obs

# ------------------------------------------------------------------ misc parts
def seam_band(name, z, R, coll, parent, h=0.12, out=0.025):
    m = materials()
    prof = [(z, R - 0.002), (z, R + out), (z + h, R + out), (z + h, R - 0.002)]
    return _obj(name, revolve(name, prof, [m["steel"]], None, N_SEG, smooth=False), coll, parent)

def raceway(name, phi, z0, z1, R, w, d, coll, parent, mat):
    bm = bmesh.new()
    c = d_phi(phi) * (R + d / 2 - 0.02)
    rot = Matrix((t_phi(phi), d_phi(phi), Vector((0, 0, 1)))).transposed()
    bm_box(bm, (c.x, c.y, (z0 + z1) / 2), (w, d, z1 - z0), rot)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
    return _obj(name, me, coll, parent)

def chine(name, phi, z0, z1, R, coll, parent, out=0.42, half_deg=2.2):
    """Wedge strake along the hull at azimuth phi (tiles on its windward face)."""
    m = materials()
    a = math.radians(half_deg)
    sec = [R * d_phi(phi - a) * 0.998, (R + out) * d_phi(phi), R * d_phi(phi + a) * 0.998]
    verts = [Vector((p.x, p.y, z0 + 0.6)) for p in sec] + [Vector((p.x, p.y, z1 - 0.6)) for p in sec]
    verts[1].z = z0 + 2.5; verts[4].z = z1 - 2.5      # taper the ends
    faces = [(0, 1, 4, 3), (1, 2, 5, 4), (0, 3, 5, 2), (2, 1, 0), (3, 4, 5)]
    me = _mesh(name, verts, faces, [m["steel"], m["tiles"]], None, smooth=False)
    bm = bmesh.new(); bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for f in bm.faces:
        f.material_index = 1 if f.normal.y < -0.2 else 0
    bm.to_mesh(me); bm.free()
    return _obj(name, me, coll, parent)

def dome(name, z_mid, R, coll, parent, up=True, depth=None):
    m = materials()
    depth = depth or R * 0.55
    prof = []
    for i in range(13):
        t = i / 12
        r = R * math.cos(t * math.pi / 2)
        prof.append((z_mid + (1 if up else -1) * depth * math.sin(t * math.pi / 2), r if i < 12 else 0.0))
    if not up:
        prof = prof  # normals irrelevant for hidden domes
    return _obj(name, revolve(name, prof, [m["dark"]], None, 48), coll, parent)

# ------------------------------------------------------------------ ship
def build_ship(V, P, coll, variant="standard"):
    m = materials()
    pre = f"{V}_Ship" if variant == "standard" else f"{V}_Ship_{variant}"
    R, H, Zb = P["radius"], P["height"], P["barrel_top"]
    root = bpy.data.objects.new(pre + "_Root", None); coll.objects.link(root)
    root.empty_display_type = 'SINGLE_ARROW'; root.empty_display_size = 6
    hls = variant == "HLS"

    nose_pts, nose_r = ogive(R, Zb, H)
    zs = sorted(set([round(i * 0.5, 4) for i in range(int(Zb / 0.5) + 1)] + [Zb]))
    prof = [(z, R) for z in zs] + nose_pts
    z_full = H - 2.2               # nose tip tiled all round

    def tile_half(z):
        zig = math.radians(3.0) * ((int(z / 0.92) % 2) * 2 - 1)
        return math.radians(90) + zig

    def mat_fn(z, ph):
        if hls:
            return 3 if z > 0.42 * H else 0
        if z > z_full:
            return 1
        return 1 if abs(ph) <= tile_half(z) else 0

    hull_me = revolve(pre + "_Hull", prof, [m["steel"], m["tiles"], m["black"], m["white"]], mat_fn)
    hull = _obj(pre + "_Hull", hull_me, coll, root)
    sol = hull.modifiers.new("Solidify", 'SOLIDIFY'); sol.thickness = 0.06; sol.offset = -1

    # tank split: seam bands outside + hidden domes inside
    for nm, z in (("AftDome", P["aft_dome"]), ("CommonDome", P["common_dome"]), ("FwdDome", P["fwd_dome"])):
        seam_band(f"{pre}_Seam_{nm}", z - 0.06, R, coll, root)
    tanks = []
    tanks.append(dome(f"{pre}_Tank_AftDome", P["aft_dome"], R - 0.05, coll, root, up=False))
    tanks.append(dome(f"{pre}_Tank_CommonDome", P["common_dome"], R - 0.05, coll, root, up=False))
    tanks.append(dome(f"{pre}_Tank_FwdDome", P["fwd_dome"], R - 0.05, coll, root, up=True))
    for t in tanks:
        t.hide_render = True; t.hide_viewport = True

    # engine bay floor (blocks the view up the skirt) and engines
    floor = revolve(pre + "_EngineBayFloor", [(4.2, R - 0.06), (4.2, 0.0)], [m["dark"]], None, 64)
    _obj(pre + "_EngineBayFloor", floor, coll, root)
    engine_ring(pre + "_Raptor_SL", P["sl_engines"], P["sl_ring_r"], P["sl_exit_r"], 1.7, 1.0,
                math.radians(90), coll, root)
    engine_ring(pre + "_Raptor_RVac", P["vac_engines"], P["vac_ring_r"], P["vac_exit_r"], P["vac_bell"], 0.3,
                math.radians(30) if P["vac_engines"] == 3 else 0.0, coll, root, vac=True)

    # leeward raceways (conduits)
    for k, dph in enumerate((-0.16, 0.16)):
        raceway(f"{pre}_Raceway_{k + 1}", math.pi + dph, 4.0, Zb - 1.2, R, 0.34, 0.26, coll, root, m["steel"])

    if hls:
        # crew windows band, landing thrusters, no flaps or tiles
        for k in range(8):
            ph = math.pi + math.radians(-35 + 10 * k)
            r = nose_r(Zb + 2.0) + 0.02
            raceway(f"{pre}_Window_{k + 1}", ph, Zb + 1.6, Zb + 2.4, r - 0.05, 0.7, 0.08, coll, root, m["window"])
        for k in range(12):
            ph = TAU * k / 12
            raceway(f"{pre}_LandingThruster_{k + 1:02d}", ph, Zb - 5.2, Zb - 3.6, R, 0.9, 0.35, coll, root, m["dark"])
        return root

    # PEZ / payload door (leeward). Tanker: no door.
    if variant != "tanker":
        dz0, dz1, hw = P["door"]
        fr = revolve(pre + "_PayloadDoor_Frame", [(dz0 - 0.08, R + 0.008), (dz1 + 0.08, R + 0.008)],
                     [m["dark"]], None, 48, phi_range=(math.pi - hw - 0.02, math.pi + hw + 0.02))
        _obj(pre + "_PayloadDoor_Frame", fr, coll, root)
        dr = revolve(pre + "_PayloadDoor", [(dz0, R + 0.016), (dz1, R + 0.016)], [m["steel"]], None, 48,
                     phi_range=(math.pi - hw, math.pi + hw))
        _obj(pre + "_PayloadDoor", dr, coll, root)

    # chines along the tile edge, both sides
    af, ff = P["aft_flap"], P["fwd_flap"]
    for side, ph in (("L", -math.pi / 2), ("R", math.pi / 2)):
        chine(f"{pre}_Chine_{side}", ph, af["z1"] - 1.0, Zb - 0.3, R, coll, root)

    # aft flaps at +-90 deg; origin on the hinge line (local Z = body axis)
    poly = [(0.0, af["z0"]), (af["span"], af["z0"]), (af["span"], af["tip_top"]),
            (0.0, af["z1"])]
    for side, ph in (("L", -math.pi / 2), ("R", math.pi / 2)):
        me = prism(f"{pre}_Flap_Aft_{side}", [(u, v - af["z0"]) for u, v in poly], af["thick"],
                   [m["flap_steel"], m["tiles"]], tile_sign=1 if ph > 0 else -1)
        ob = _obj(f"{pre}_Flap_Aft_{side}", me, coll, root)
        p = d_phi(ph) * (R - 0.05)
        ob.location = (p.x, p.y, af["z0"])
        ob.rotation_euler = (0, 0, math.atan2(d_phi(ph).y, d_phi(ph).x))

    # forward flaps on the nose, ~140 deg apart (shifted to leeward)
    z0, z1 = Zb + ff["dz0"], Zb + ff["dz1"]
    for side, sgn in (("L", -1), ("R", 1)):
        ph = sgn * math.radians(ff["phi_deg"])
        n = 10
        root_pts = []
        for i in range(n + 1):
            z = z0 + (z1 - z0) * i / n
            root_pts.append((nose_r(z) - 0.08, z))
        # tip edge: span shrinks toward the top, leading edge swept
        tip_pts = [(nose_r(z1) + ff["span_tip"], z1 - 0.8), (R + ff["span_root"], z0 + 2.2),
                   (R + ff["span_root"] - 0.3, z0)]
        poly2 = [(u, v - z0) for u, v in root_pts] + [(u, v - z0) for u, v in tip_pts]
        poly2 = [poly2[0]] + list(reversed(poly2[n + 1:])) + list(reversed(poly2[1:n + 1]))
        me = prism(f"{pre}_Flap_Fwd_{side}", poly2, ff["thick"], [m["flap_steel"], m["tiles"]], tile_sign=sgn)
        ob = _obj(f"{pre}_Flap_Fwd_{side}", me, coll, root)
        ob.location = (0, 0, z0)
        ob.rotation_euler = (0, 0, math.atan2(d_phi(ph).y, d_phi(ph).x))
    return root

# ------------------------------------------------------------------ booster
def grid_fin(name, phi, zc, R, coll, parent):
    m = materials()
    bm = bmesh.new()
    L, W, T, s = 3.7, 4.3, 0.85, 0.07       # radial length, tangential width, thickness, slat
    u0 = 0.45                               # gap from hull (mount)
    # frame
    bm_box(bm, (u0 + L / 2, -W / 2, 0), (L, 0.16, T))
    bm_box(bm, (u0 + L / 2, W / 2, 0), (L, 0.16, T))
    bm_box(bm, (u0, 0, 0), (0.18, W, T))
    bm_box(bm, (u0 + L, 0, 0), (0.18, W, T))
    # diagonal lattice
    rot45 = Matrix.Rotation(math.radians(45), 3, 'Z')
    rotm45 = Matrix.Rotation(math.radians(-45), 3, 'Z')
    pitch = 0.42
    for rot in (rot45, rotm45):
        for k in range(-14, 15):
            off = k * pitch
            # line through centre offset perpendicular; clip length to rectangle (approximate)
            cx, cy = u0 + L / 2, 0
            nrm = rot @ Vector((0, 1, 0))
            dirv = rot @ Vector((1, 0, 0))
            c = Vector((cx, cy, 0)) + nrm * off
            # intersect with box |x-cx|<=L/2, |y|<=W/2
            tmin, tmax = -1e9, 1e9
            for axis, half, cc in ((0, L / 2, cx), (1, W / 2, cy)):
                dv = dirv[axis]
                if abs(dv) < 1e-6:
                    continue
                t1 = (cc - half - c[axis]) / dv; t2 = (cc + half - c[axis]) / dv
                tmin = max(tmin, min(t1, t2)); tmax = min(tmax, max(t1, t2))
            if tmax - tmin < 0.2:
                continue
            mid = c + dirv * ((tmin + tmax) / 2)
            bm_box(bm, mid, (tmax - tmin, s, T * 0.96), rot)
    # mount block
    bm_box(bm, (u0 / 2, 0, 0), (u0 + 0.1, 1.6, T * 1.2))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(m["gridfin"])
    ob = _obj(name, me, coll, parent)
    p = d_phi(phi) * (R - 0.05)
    ob.location = (p.x, p.y, zc)
    ob.rotation_euler = (math.radians(0), math.radians(-8), math.atan2(d_phi(phi).y, d_phi(phi).x))
    return ob

def build_booster(V, P, coll):
    m = materials()
    pre = f"{V}_Booster"
    R, H, zs, tr = P["radius"], P["height"], P["skirt"], P["truss"]
    Zb = H - tr
    root = bpy.data.objects.new(pre + "_Root", None); coll.objects.link(root)
    root.empty_display_type = 'SINGLE_ARROW'; root.empty_display_size = 6
    z_list = sorted(set([zs] + [round(zs + i * 0.5, 4) for i in range(int((Zb - zs) / 0.5) + 1)] + [Zb]))
    z_list = [z for z in z_list if z <= Zb]
    aft_black = zs + 3.4

    def mat_fn(z, ph):
        return 2 if z < aft_black else 0
    hull = _obj(pre + "_Hull", revolve(pre + "_Hull", [(z, R) for z in z_list],
                                        [m["steel"], m["tiles"], m["black"]], mat_fn), coll, root)
    sol = hull.modifiers.new("Solidify", 'SOLIDIFY'); sol.thickness = 0.06; sol.offset = -1

    # hot-staging vented truss: posts between a bottom ring and a top band
    bm = bmesh.new()
    n_posts = 36
    band_h = 0.7
    for k in range(n_posts):
        ph = TAU * (k + 0.5) / n_posts
        c = d_phi(ph) * (R - 0.12)
        rot = Matrix((t_phi(ph), d_phi(ph), Vector((0, 0, 1)))).transposed()
        bm_box(bm, (c.x, c.y, Zb + (tr - band_h) / 2), (0.32, 0.24, tr - band_h + 0.05), rot)
    me = bpy.data.meshes.new(pre + "_HotStage_Posts"); bm.to_mesh(me); bm.free(); me.materials.append(m["steel"])
    _obj(pre + "_HotStage_Posts", me, coll, root)
    band = revolve(pre + "_HotStage_Band", [(H - band_h, R), (H, R), (H, R - 0.55), (H - band_h, R - 0.55), (H - band_h, R)],
                   [m["steel"]], None, N_SEG, smooth=False)
    _obj(pre + "_HotStage_Band", band, coll, root)
    # forward dome visible through the vents (dark, heat-stained) + inner shield
    dm = _obj(pre + "_FwdDome_Shield", revolve(pre + "_FwdDome_Shield",
              [(Zb - 0.2, R - 0.2)] + [(Zb + 1.8 * math.sin(t * math.pi / 2), (R - 0.2) * math.cos(t * math.pi / 2)) for t in [i / 10 for i in range(1, 10)]] + [(Zb + 1.8, 0.0)],
              [m["black"]], None, 64), coll, root)

    # tank split seams + hidden domes
    for nm, z in (("AftDome", P["aft_dome"]), ("CommonDome", P["common_dome"]), ("FwdDome", P["fwd_dome"])):
        seam_band(f"{pre}_Seam_{nm}", z - 0.06, R, coll, root)
    for nm, z, up in (("AftDome", P["aft_dome"], False), ("CommonDome", P["common_dome"], False)):
        d = dome(f"{pre}_Tank_{nm}", z, R - 0.05, coll, root, up=up)
        d.hide_render = True; d.hide_viewport = True

    # aft heat shield / thrust plate and 33 engines (3 + 10 + 20)
    _obj(pre + "_AftHeatShield", revolve(pre + "_AftHeatShield", [(zs + 0.5, R - 0.06), (zs + 0.5, 0.0)],
                                          [m["dark"]], None, 64), coll, root)
    labels = ("Center", "Inner", "Outer")
    phases = (math.radians(90), math.radians(18), math.radians(9))
    for i in range(3):
        engine_ring(f"{pre}_Raptor_{labels[i]}", P["engines"][i], P["ring_r"][i], P["exit_r"][i], 1.7,
                    P["exit_z"][i], phases[i], coll, root)

    # grid fins (T layout), chines, raceways
    for k, deg in enumerate(P["grid_fin_phis_deg"]):
        grid_fin(f"{pre}_GridFin_{k + 1}", math.radians(deg), P["grid_fin_z"], R, coll, root)
    for side, ph in (("L", -math.pi / 2), ("R", math.pi / 2)):
        chine(f"{pre}_Chine_{side}", ph, P["chine"][0], P["chine"][1], R, coll, root, out=0.38)
    for k, dph in enumerate((-0.2, 0.2)):
        raceway(f"{pre}_Raceway_{k + 1}", math.pi + dph, zs + 0.5, P["grid_fin_z"] - 1.5, R, 0.38, 0.3,
                coll, root, m["steel"])
    return root

# ------------------------------------------------------------------ public entry point
def build_starship(version="V3", part="ship", variant="standard", collection=None, overrides=None):
    """Build one vehicle into `collection` (created if None). Returns the root empty.
    part: "ship" | "booster" | "stack". variant (ship only): "standard" | "HLS" | "tanker".
    overrides: dict merged into the preset (e.g. {"height": 72.0}) for what-if versions."""
    pre = PRESETS[version]
    if collection is None:
        collection = bpy.data.collections.new(f"{version}_{part.capitalize()}")
        bpy.context.scene.collection.children.link(collection)
    if part == "ship":
        P = dict(pre["ship"]); P.update(overrides or {})
        return build_ship(version, P, collection, variant)
    if part == "booster":
        P = dict(pre["booster"]); P.update(overrides or {})
        return build_booster(version, P, collection)
    if part == "stack":
        b = build_booster(version, dict(pre["booster"]), collection)
        s = build_ship(version, dict(pre["ship"]), collection, variant)
        s.location.z = pre["booster"]["height"]
        return b
    raise ValueError(part)
