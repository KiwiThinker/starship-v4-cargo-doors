"""Large_Satellite: a big foil-wrapped comsat stack sized to fill ~90% of the Starship V4 hollow bay.

Frame: metres, +Z up along the satellite axis, root empty at the centre of the base plane (the separation plane).
In the ship, root = (0, 0, SAT_Z0) and the satellite leaves along +Y (the bay opening direction).
Everything stays inside the "usable envelope": a circle of radius rho_use(z) about the bay axis, which is the biggest
circle that fits the bay liner (15 cm clear) and still slides out through the opening (20 cm clear of the edges).
Folded array stacks, radiators, dishes and thruster pods are shallow so the body fills most of that envelope.
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import ssv4_doors_lib as L

TAU = 2 * math.pi
HS = L.SAT_Z1 - L.SAT_Z0                       # satellite height (m)
N_CORE = 16                                    # sides of the bus prism
Z_SEP, Z_AD, Z_A, Z_B1, Z_B, Z_C1, Z_C, Z_TOP = 0.20, 1.30, 6.30, 6.55, 10.70, 10.95, 14.80, HS - 0.30

def P(z):
    return L.rho_use(z + L.SAT_Z0)

# ------------------------------------------------------------------ materials
def _grid(N, nt, tc_out, scale, axes="XYZ", width=0.06):
    """Cube-lattice line mask (1 on lines) from object coordinates; orientation independent."""
    sep = N.new("ShaderNodeSeparateXYZ"); nt.links.new(tc_out, sep.inputs[0])
    prev = None
    for ax in axes:
        mu = N.new("ShaderNodeMath"); mu.operation = 'MULTIPLY'; mu.inputs[1].default_value = scale
        nt.links.new(sep.outputs[ax], mu.inputs[0])
        fr = N.new("ShaderNodeMath"); fr.operation = 'FRACT'; nt.links.new(mu.outputs[0], fr.inputs[0])
        pp = N.new("ShaderNodeMath"); pp.operation = 'PINGPONG'; pp.inputs[1].default_value = 0.5
        nt.links.new(fr.outputs[0], pp.inputs[0])
        lt = N.new("ShaderNodeMath"); lt.operation = 'LESS_THAN'; lt.inputs[1].default_value = width
        nt.links.new(pp.outputs[0], lt.inputs[0])
        if prev is None:
            prev = lt
        else:
            mx = N.new("ShaderNodeMath"); mx.operation = 'MAXIMUM'
            nt.links.new(prev.outputs[0], mx.inputs[0]); nt.links.new(lt.outputs[0], mx.inputs[1]); prev = mx
    return prev.outputs[0]

def _foil(name, base, rough, wrinkle=0.45, scale=2.4):
    """Crumpled multi-layer insulation: faceted creases (Voronoi cells) plus a little fine noise."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new
    b = N["Principled BSDF"]
    b.inputs["Metallic"].default_value = 1.0
    b.inputs["Base Color"].default_value = (*base, 1)
    tc = N.new("ShaderNodeTexCoord")
    vo = N.new("ShaderNodeTexVoronoi"); vo.inputs["Scale"].default_value = scale; vo.inputs["Randomness"].default_value = 1.0
    Lk(tc.outputs["Object"], vo.inputs["Vector"])
    nz = N.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = scale * 5.0; nz.inputs["Detail"].default_value = 4.0
    nz.inputs["Roughness"].default_value = 0.5; Lk(tc.outputs["Object"], nz.inputs["Vector"])
    mix = N.new("ShaderNodeMix"); mix.data_type = 'FLOAT'; mix.inputs[0].default_value = 0.22
    Lk(vo.outputs["Distance"], mix.inputs[2]); Lk(nz.outputs["Fac"], mix.inputs[3])
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = wrinkle; bump.inputs["Distance"].default_value = 0.02
    Lk(mix.outputs[0], bump.inputs["Height"]); Lk(bump.outputs["Normal"], b.inputs["Normal"])
    rr = N.new("ShaderNodeMapRange"); rr.inputs["To Min"].default_value = rough * 0.75; rr.inputs["To Max"].default_value = rough * 1.35
    Lk(vo.outputs["Distance"], rr.inputs["Value"]); Lk(rr.outputs["Result"], b.inputs["Roughness"])
    m.diffuse_color = (*base, 1)
    return m

def _plain(name, color, rough, metal=0.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1); b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    m.diffuse_color = (*color, 1)
    return m

def _gridded(name, cell, line, scale, axes, width, rough, metal, line_metal=0.8):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links.new
    b = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    g = _grid(N, nt, tc.outputs["Object"], scale, axes, width)
    mix = N.new("ShaderNodeMix"); mix.data_type = 'RGBA'
    mix.inputs[6].default_value = (*cell, 1); mix.inputs[7].default_value = (*line, 1)
    Lk(g, mix.inputs[0]); Lk(mix.outputs[2], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    bump = N.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.4; bump.inputs["Distance"].default_value = 0.01
    Lk(g, bump.inputs["Height"]); Lk(bump.outputs["Normal"], b.inputs["Normal"])
    m.diffuse_color = (*cell, 1)
    return m

def sat_mats():
    return dict(
        gold=_foil("LSat_Foil_Gold", (0.92, 0.62, 0.20), 0.26, wrinkle=0.35, scale=9.0),
        silver=_foil("LSat_Foil_Silver", (0.80, 0.82, 0.85), 0.24, wrinkle=0.3, scale=10.0),
        kapton=_foil("LSat_Foil_Kapton", (0.55, 0.22, 0.04), 0.30, wrinkle=0.35, scale=8.0),
        alu=_plain("LSat_Aluminium", (0.58, 0.59, 0.61), 0.35, 1.0),
        dark=_plain("LSat_Black_Paint", (0.03, 0.03, 0.035), 0.5, 0.2),
        white=_gridded("LSat_Radiator_White", (0.86, 0.87, 0.88), (0.55, 0.56, 0.58), 1.6, "Z", 0.025, 0.42, 0.0, 0.0),
        cells=_gridded("LSat_Solar_Cells", (0.012, 0.025, 0.11), (0.45, 0.46, 0.50), 5.0, "XYZ", 0.05, 0.22, 0.65),
        back=_plain("LSat_Panel_Back", (0.70, 0.72, 0.74), 0.55, 0.3),
        strap=_plain("LSat_Strap_Grey", (0.16, 0.16, 0.17), 0.6, 0.1),
        horn=_plain("LSat_Horn_Copper", (0.72, 0.42, 0.22), 0.3, 1.0),
        dish=_plain("LSat_Dish_Mesh", (0.35, 0.30, 0.20), 0.45, 0.9),
        red=_plain("LSat_Red_Tag", (0.65, 0.05, 0.04), 0.5, 0.0),
    )

# ------------------------------------------------------------------ geometry helpers
class Acc:
    def __init__(self):
        self.d = {}
    def bm(self, name, mat, solid=True, smooth=False):
        if name not in self.d:
            self.d[name] = [bmesh.new(), mat, solid, smooth]
        return self.d[name][0]

def lathe(bm, prof, n=16, phase=0.0, xf=None):
    rows = []
    for z, r in prof:
        if r < 1e-9:
            rows.append([bm.verts.new((0, 0, z))])
        else:
            rows.append([bm.verts.new((r * math.cos(phase + TAU * j / n), r * math.sin(phase + TAU * j / n), z)) for j in range(n)])
    for a, b in zip(rows[:-1], rows[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        for j in range(n):
            j2 = (j + 1) % n
            if len(a) == 1:
                bm.faces.new((a[0], b[j2], b[j]))
            elif len(b) == 1:
                bm.faces.new((a[j], a[j2], b[0]))
            else:
                bm.faces.new((a[j], a[j2], b[j2], b[j]))
    for row in (rows[0], rows[-1]):
        if len(row) > 2:
            try:
                bm.faces.new(row)
            except ValueError:
                pass
    if xf is not None:
        bmesh.ops.transform(bm, matrix=xf, verts=[v for row in rows for v in row])

def hexa(bm, base, top):
    """Closed solid from 4 base corners and 4 top corners (same order)."""
    vb = [bm.verts.new(p) for p in base]; vt = [bm.verts.new(p) for p in top]
    bm.faces.new(vb[::-1]); bm.faces.new(vt)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((vb[i], vb[j], vt[j], vt[i]))

def box(bm, center, size, rot=Matrix.Identity(3)):
    hx, hy, hz = size[0] / 2, size[1] / 2, size[2] / 2
    c = Vector(center)
    p = [c + rot @ Vector(q) for q in ((-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                                       (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz))]
    hexa(bm, p[:4], p[4:])

def align_z(normal):
    return Vector((0, 0, 1)).rotation_difference(Vector(normal)).to_matrix().to_4x4()

def dish(bm, center, normal, R, depth=0.12, thick=0.03, n=32):
    N = 8
    zf = lambda r: -depth * (1 - (r / R) ** 2)
    prof = [(zf(0), 0.0)] + [(zf(R * i / N), R * i / N) for i in range(1, N + 1)]
    prof += [(zf(R) - thick, R)] + [(zf(R * i / N) - thick, R * i / N) for i in range(N - 1, 0, -1)] + [(zf(0) - thick, 0.0)]
    xf = Matrix.Translation(Vector(center) + Vector(normal).normalized() * (depth + thick)) @ align_z(normal)
    lathe(bm, prof, n, 0.0, xf)

# ------------------------------------------------------------------ core pieces on the faces of the bus prism
STEP = 1.0
PACK_Z0, PACK_Z1 = 1.6, 10.6
PACK_FACES = (1, 5, 9, 13)
RAD_FACES = (3, 7, 11, 15)
POD_FACES = (0, 4, 8, 12)
DISH_FACES = ((3, 3.4), (11, 3.4), (7, 12.3), (15, 12.3), (0, 8.3), (8, 8.3))

class Sat:
    def __init__(self, kc):
        self.kc = kc
    def apothem(self, z):
        return self.kc * P(z) * math.cos(math.pi / N_CORE)
    def halfchord(self, z):
        return self.kc * P(z) * math.sin(math.pi / N_CORE)
    def face_dir(self, k):
        th = (k + 0.5) * TAU / N_CORE
        return Vector((math.cos(th), math.sin(th), 0)), Vector((-math.sin(th), math.cos(th), 0))
    def ring(self, k, z, wf):
        """Face-plane frame at height z for face k: (centre point, tangent, half width)."""
        u, t = self.face_dir(k)
        return u * self.apothem(z) + Vector((0, 0, z)), t, wf * self.halfchord(z)
    def t_limit(self, k, z, wf, frac=0.995):
        u, t = self.face_dir(k)
        a, w = self.apothem(z), wf * self.halfchord(z)
        return max(0.0, math.sqrt(max((frac * P(z)) ** 2 - w * w, 0.0)) - a)

def seg_layers(sat, bm, k, za, zb, f0, f1, wf=0.8, frac=0.98, embed=0.03):
    """Slab between fractions f0..f1 of the free thickness above the face, between heights za..zb (inside one segment)."""
    base, top = [], []
    cs = []
    for z in (za, zb):
        c, t, w = sat.ring(k, z, wf)
        cs.append((c, t, w, z))
    (c0, t0, w0, _), (c1, t1, w1, _) = cs
    A0, A1 = c0 - t0 * w0, c0 + t0 * w0
    B1, B0 = c1 + t1 * w1, c1 - t1 * w1
    nrm = (A1 - A0).cross(B0 - A0).normalized()
    if nrm.dot(sat.face_dir(k)[0]) < 0:
        nrm = -nrm
    Ta, Tb = sat.t_limit(k, za, wf, frac), sat.t_limit(k, zb, wf, frac)
    def off(p, T, f):
        return p + nrm * (T * f - (embed if f == 0 else 0.0))
    bq = (A0, A1, B1, B0)
    Ts = (Ta, Ta, Tb, Tb)
    hexa(bm, [off(p, T, f0) for p, T in zip(bq, Ts)], [off(p, T, f1) for p, T in zip(bq, Ts)])

def build_panels(sat, acc, m):
    N_L = 5
    n = int(round((PACK_Z1 - PACK_Z0) / STEP))
    for k in PACK_FACES:
        for i in range(n):
            za, zb = PACK_Z0 + i * STEP, PACK_Z0 + (i + 1) * STEP
            for j in range(N_L):
                f0, f1 = (j + 0.12) / N_L, (j + 0.88) / N_L
                if j == 0:
                    f0 = 0.0
                if j == N_L - 1:
                    seg_layers(sat, acc.bm("LSat_ArrayCells", m["cells"]), k, za, zb, f0, f1)
                else:
                    seg_layers(sat, acc.bm("LSat_ArrayPanels", m["back"]), k, za, zb, f0, f1)
        for zr in (2.0, 6.1, 10.1):                     # hold-down straps
            i = int((zr - PACK_Z0) // STEP)
            za = PACK_Z0 + i * STEP + (zr - PACK_Z0 - i * STEP)
            seg_layers(sat, acc.bm("LSat_ArrayStraps", m["strap"]), k, za, za + 0.14, 0.0, 1.0, wf=0.84, frac=0.995)
        # hinge bracket at the top end of each stack
        seg_layers(sat, acc.bm("LSat_ArrayYokes", m["dark"]), k, PACK_Z1 - 0.30, PACK_Z1, 0.0, 1.0, wf=0.9, frac=0.995)
    for k in RAD_FACES:
        for i in range(4):
            za = 6.9 + i * 0.95
            seg_layers(sat, acc.bm("LSat_Radiators", m["white"]), k, za, za + 0.9, 0.0, 1.0, wf=0.84, frac=0.985)
    for k in POD_FACES:                                    # thruster pods
        c, t, w = sat.ring(k, 1.85, 0.7)
        u, _ = sat.face_dir(k)
        zc = 1.85
        cc, tt, ww = sat.ring(k, zc, 0.7)
        lim = sat.t_limit(k, zc, 0.7, 0.99)
        depth = min(0.2, lim)
        rot = Matrix((u, tt, Vector((0, 0, 1)))).transposed()
        box(acc.bm("LSat_ThrusterPods", m["dark"]), cc + u * (depth / 2 - 0.02), (depth + 0.04, 0.9 * ww * 2 * 0.5, 0.34), rot)
        for sx in (-1, 1):                                # twin nozzles pointing down (-Z) from the pod
            lathe(acc.bm("LSat_Nozzles", m["horn"]), [(-0.17, 0.045), (-0.33, 0.085)], 12, 0.0,
                  Matrix.Translation(cc + u * 0.0 + tt * (sx * 0.14)))
    # dishes: stowed reflectors lying on the faces, with a feed puck
    for k, z in DISH_FACES:
        c, t, w = sat.ring(k, z, 1.0)
        u, _ = sat.face_dir(k)
        # tilt the dish normal to the face slope
        c2, _, _ = sat.ring(k, z + 0.5, 1.0); c1, _, _ = sat.ring(k, z - 0.5, 1.0)
        nrm = (t.cross(c2 - c1)).normalized()
        if nrm.dot(u) < 0:
            nrm = -nrm
        R = min(0.5 * sat.halfchord(z) * 2 * 0.80 / 1.0, 0.62)
        lim = sat.t_limit(k, z, 0.8 * R / max(sat.halfchord(z), 1e-6), 0.99)
        dep = min(0.09, lim * 0.30)
        dish(acc.bm("LSat_Dishes", m["dish"], solid=True), c, nrm, R, depth=dep, thick=0.03)
        lathe(acc.bm("LSat_DishFeeds", m["horn"]), [(0.0, 0.03), (0.035, 0.045)], 16, 0.0,
              Matrix.Translation(c + nrm * (dep + 0.03 - 0.005)) @ align_z(nrm))

def build_satellite_parts(kc):
    m = sat_mats()
    sat = Sat(kc)
    acc = Acc()
    def core(name, mat, z0, z1, scale=1.0, step=STEP, smooth=False):
        zs = [z0]
        z = z0 + step
        while z < z1 - 1e-6:
            zs.append(z); z += step
        zs.append(z1)
        lathe(acc.bm(name, mat, smooth=smooth), [(z, kc * scale * P(z)) for z in zs], N_CORE, 0.0)
    # separation ring + payload adapter (cone) + clamp lugs
    lathe(acc.bm("LSat_SepRing", m["dark"], smooth=True), [(0.0, 0.78 * P(0.0)), (Z_SEP, 0.78 * P(Z_SEP))], 48, 0.0)
    lathe(acc.bm("LSat_PayloadAdapter", m["alu"], smooth=True),
          [(Z_SEP, 0.77 * P(Z_SEP)), (0.62, 0.82 * P(0.62)), (Z_AD, 0.86 * P(Z_AD))], 48, 0.0)
    rr = 0.78 * P(0.1)
    for j in range(18):
        a = TAU * (j + 0.5) / 18
        rot = Matrix.Rotation(a, 3, 'Z')
        box(acc.bm("LSat_ClampBandLugs", m["strap"]), rot @ Vector((rr + 0.055, 0, 0.1)), (0.11, 0.22, 0.16), rot)
    core("LSat_Bus_A", m["gold"], Z_AD, Z_A)
    core("LSat_Band_AB", m["alu"], Z_A, Z_B1, 1.012, step=0.25)
    core("LSat_Bus_B", m["silver"], Z_B1, Z_B)
    core("LSat_Band_BC", m["alu"], Z_B, Z_C1, 1.012, step=0.25)
    core("LSat_Bus_C", m["kapton"], Z_C1, Z_C)
    # top: tapering neck, then an instrument deck with star trackers
    core("LSat_Neck", m["silver"], Z_C, Z_TOP, 0.98, step=0.5)
    lathe(acc.bm("LSat_TopDeck", m["alu"], smooth=True), [(Z_TOP, 0.85 * P(Z_TOP)), (HS - 0.12, 0.62 * P(HS - 0.12))], 32, 0.0)
    for j in range(3):
        a = TAU * (j + 0.2) / 3
        r0 = 0.45 * P(HS)
        pos = Vector((r0 * math.cos(a), r0 * math.sin(a), HS - 0.12))
        lathe(acc.bm("LSat_StarTrackers", m["dark"], smooth=True), [(0.0, 0.07), (0.10, 0.07)], 16, 0.0, Matrix.Translation(pos))
    build_panels(sat, acc, m)
    # a small red "remove before flight" tag on the adapter
    box(acc.bm("LSat_RedTag", m["red"]), (0.82 * P(0.62) + 0.02, 0, 0.62), (0.03, 0.4, 0.12))
    return acc

def acc_to_objects(acc, coll, root):
    obs, vol = [], 0.0
    for name, (bm, mat, solid, smooth) in acc.d.items():
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if solid:
            vol += abs(bm.calc_volume(signed=True))
        for f in bm.faces:
            f.smooth = smooth
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat)
        ob = bpy.data.objects.new(name, me); coll.objects.link(ob); ob.parent = root
        obs.append(ob)
    return obs, vol

def v_use(n=2000):
    z0, z1 = L.SAT_Z0, L.SAT_Z1
    return sum(math.pi * L.rho_use(z0 + (z1 - z0) * (i + 0.5) / n) ** 2 for i in range(n)) * (z1 - z0) / n

def v_cavity(n=2000):
    z0, z1 = L.Z0, L.Z1
    return sum(math.pi * L.bay_r(z0 + (z1 - z0) * (i + 0.5) / n) ** 2 for i in range(n)) * (z1 - z0) / n

def envelope_report(obs):
    worst, bad = 9.0, []
    for ob in obs:
        for v in ob.data.vertices:
            p = ob.matrix_world @ v.co if ob.parent is None else (ob.parent.matrix_world @ ob.matrix_parent_inverse @ ob.matrix_basis) @ v.co
            r = math.hypot(p.x, p.y)
            sl = P(p.z) - r
            if sl < worst:
                worst = sl
            if sl < -1e-4 or p.z < -1e-4 or p.z > HS + 1e-4:
                bad.append((ob.name, round(sl, 3), round(p.z, 2)))
    return worst, bad

def build_satellite(coll, kc):
    root = bpy.data.objects.new("Large_Satellite_Root", None); coll.objects.link(root)
    root.empty_display_type = 'SINGLE_ARROW'; root.empty_display_size = 4.0
    acc = build_satellite_parts(kc)
    obs, vol = acc_to_objects(acc, coll, root)
    return root, obs, vol

def solve_kc(target=0.90, lo=0.80, hi=0.995):
    vu = v_use()
    tmp = bpy.data.collections.new("_tmp_sat")
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        root, obs, vol = build_satellite(tmp, mid)
        for ob in list(tmp.objects):
            me = ob.data; bpy.data.objects.remove(ob, do_unlink=True)
            if me and me.type != 'EMPTY' if hasattr(me, 'type') else True:
                try:
                    bpy.data.meshes.remove(me)
                except Exception:
                    pass
        if vol / vu < target:
            lo = mid
        else:
            hi = mid
    bpy.data.collections.remove(tmp)
    return 0.5 * (lo + hi)
