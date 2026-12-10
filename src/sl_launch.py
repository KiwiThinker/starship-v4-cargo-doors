"""Starlab in launch configuration, as a linked copy of the appended Starlab asset (Blender 4.2).

append_starlab(path)  -> appends the 'Starlab' asset collection (kept unchanged, fake user, not in any scene)
make_launch_copy()    -> 'Starlab_Launch' collection with its own root 'Starlab_Root_Launch' (shares meshes with the
                         asset; cutaway node groups, light-driven materials and every driver re-targeted to the new root)
launch_config(root)   -> what we think rides up inside Starship (our guess, see README):
    * docking-port adapter (nadir), science airlock and the two payload platforms are NOT on board (berthed later by
      the arm; ICES-2026 says the docking-port adapters are berthed after launch) -> flush launch covers on the openings
    * the four hab grapple fixtures stick out 0.53 m (past the 8 m envelope) -> left off the launch mesh
    * robotic arm folded down the cone (ICES-2026: the cone is the arm's launch/stowage location), new prop arm_deploy
    * arrays_deploy = radiators_deploy = 0
"""
import bpy, bmesh, math
from mathutils import Vector, Matrix, Euler

SUF = "_Launch"
ASSET_NAME = "Starlab"
ARM_AZ = 157.5          # arm stows on the cone between the dish (135) and a nitrox tank (180)
ARM_ZB = 8.75           # base on the cone, just above the hab/cone seam ring
ARM_JOINTS = ["SL_Arm_J1_ShoulderRoll", "SL_Arm_J2_ShoulderPitch", "SL_Arm_J3_Elbow", "SL_Arm_J4_WristPitch", "SL_Arm_J5_WristYaw"]
# joint Euler angles (deg) in the stowed and deployed poses (base at ARM_AZ / ARM_ZB on the cone)
ARM_STOW = {"SL_Arm_J1_ShoulderRoll": (0, 0, 0), "SL_Arm_J2_ShoulderPitch": (0, -102, 0), "SL_Arm_J3_Elbow": (0, 0, -172),
            "SL_Arm_J4_WristPitch": (0, 0, -120), "SL_Arm_J5_WristYaw": (0, 0, 0)}
ARM_DEPLOY = {"SL_Arm_J1_ShoulderRoll": (0, 0, 0), "SL_Arm_J2_ShoulderPitch": (0, -45, 0), "SL_Arm_J3_Elbow": (0, 0, -90),
              "SL_Arm_J4_WristPitch": (0, 0, 0), "SL_Arm_J5_WristYaw": (0, 0, 10)}
ARM_OFF = 0.30          # base sits this far out from the cone surface, on a stowage pedestal
def cone_r(z):
    return 2.15 - (2.15 - 0.86) * (z - 8.49) / (12.1 - 8.49)
# when each joint moves within arm_deploy 0..1: shoulder swings the folded pair out first, then the elbow and wrist unfold
ARM_WIN = {"SL_Arm_J1_ShoulderRoll": (0.0, 1.0), "SL_Arm_J2_ShoulderPitch": (0.0, 0.45), "SL_Arm_J3_Elbow": (0.35, 1.0),
           "SL_Arm_J4_WristPitch": (0.35, 1.0), "SL_Arm_J5_WristYaw": (0.6, 1.0)}
DROP = ["SL_Science_Airlock", "SL_Payload_Platform_A", "SL_Payload_Platform_B", "SL_Port_Nadir_IDSS"]
GRAPPLES = [(132.0, 7.15), (40.0, 1.6), (220.0, 1.6), (315.0, 7.0)]
R_HULL = 3.85

def append_starlab(path):
    if ASSET_NAME in bpy.data.collections:
        return bpy.data.collections[ASSET_NAME]
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [ASSET_NAME]
    c = bpy.data.collections[ASSET_NAME]
    c.use_fake_user = True
    return c

def retarget(idb, old, new):
    ad = getattr(idb, "animation_data", None)
    if not ad:
        return 0
    n = 0
    for fc in ad.drivers:
        for v in fc.driver.variables:
            for t in v.targets:
                if t.id == old:
                    t.id = new; n += 1
    return n

def make_launch_copy():
    ASSET = bpy.data.collections[ASSET_NAME]
    src_root = next(o for o in ASSET.all_objects if o.name.startswith("Starlab_Root"))
    new_root = src_root.copy(); new_root.name = "Starlab_Root" + SUF
    new_root.animation_data_clear()
    for k in src_root.keys():
        try:
            new_root.id_properties_ui(k).update(**src_root.id_properties_ui(k).as_dict())
        except TypeError:
            pass
    top = bpy.data.collections.new("Starlab" + SUF)
    cmap = {ASSET: top}
    def mirror(c):
        for ch in c.children:
            n = bpy.data.collections.new(ch.name + SUF); cmap[c].children.link(n); cmap[ch] = n; mirror(ch)
    mirror(ASSET)
    top.objects.link(new_root)
    obmap = {src_root: new_root}
    ngmap, matmap, nret = {}, {}, 0
    for ng in {m.node_group for o in ASSET.all_objects for m in o.modifiers if m.type == 'NODES'}:
        c = ng.copy(); c.name = ng.name + SUF; ngmap[ng] = c; nret += retarget(c, src_root, new_root)
        for nd in c.nodes:
            if nd.bl_idname == "GeometryNodeObjectInfo":
                nd.inputs["Object"].default_value = new_root
    for m in bpy.data.materials:
        if m.node_tree and m.node_tree.animation_data and m.node_tree.animation_data.drivers and \
                any(o.type == 'MESH' and m in [s.material for s in o.material_slots] for o in ASSET.all_objects):
            c = m.copy(); c.name = m.name + SUF; matmap[m] = c; nret += retarget(c.node_tree, src_root, new_root)
    for o in ASSET.all_objects:
        if o is src_root:
            continue
        n = o.copy(); n.name = o.name + SUF
        if o.type == 'LIGHT':
            n.data = o.data.copy(); n.data.name = o.data.name + SUF; nret += retarget(n.data, src_root, new_root)
        nret += retarget(n, src_root, new_root)
        for md in n.modifiers:
            if md.type == 'NODES':
                md.node_group = ngmap[md.node_group]
        if o.type == 'MESH':
            for i, s in enumerate(o.material_slots):
                if s.material in matmap:
                    n.material_slots[i].link = 'OBJECT'; n.material_slots[i].material = matmap[s.material]
        obmap[o] = n
        for c in o.users_collection:
            if c in cmap:
                cmap[c].objects.link(n)
    for o, n in obmap.items():
        if o is src_root:
            continue
        n.parent = obmap[o.parent]; n.matrix_parent_inverse = o.matrix_parent_inverse.copy()
    bad = [o.name for o in obmap.values() if o.animation_data and any(t.id == src_root for fc in o.animation_data.drivers for v in fc.driver.variables for t in v.targets)]
    assert not bad, bad
    print(f"launch copy: {len(obmap)} objects, {len(ngmap)} node groups, {len(matmap)} materials, {nret} drivers re-targeted")
    return new_root, top, obmap

def _cyl(bm, p0, p1, r, seg=48):
    d = (p1 - p0); L = d.length
    M = Matrix.Translation((p0 + p1) / 2) @ d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r, depth=L, matrix=M)

def launch_config(root, top):
    obs = {o.name[:-len(SUF)]: o for o in top.all_objects if o.name.endswith(SUF)}
    # 1. not on board at launch
    for nm in DROP:
        o = obs.get(nm)
        if o:
            for ch in o.children_recursive:
                bpy.data.objects.remove(ch, do_unlink=True)
            bpy.data.objects.remove(o, do_unlink=True)
    # 2. flush launch covers over the nadir port and airlock openings (hull holes r 0.80 and 0.64)
    clad = obs["SL_Hull_Cladding"]
    cover_mat = obs["SL_Port_Aft_IDSS"].material_slots[0].material
    bm = bmesh.new()
    for (az, z), r in (((270.0, 4.33), 0.86), ((0.0, 4.33), 0.70)):
        a = math.radians(az); w = Vector((math.cos(a), math.sin(a), 0))
        _cyl(bm, w * (R_HULL - 0.14) + Vector((0, 0, z)), w * (R_HULL - 0.005) + Vector((0, 0, z)), r)
        _cyl(bm, w * (R_HULL - 0.005) + Vector((0, 0, z)), w * (R_HULL + 0.015) + Vector((0, 0, z)), r * 0.55, 32)
    # arm stowage fixture on the cone (pedestal the folded arm's base sits on)
    a = math.radians(ARM_AZ); w = Vector((math.cos(a), math.sin(a), 0))
    rc = cone_r(ARM_ZB)
    _cyl(bm, w * (rc - 0.15) + Vector((0, 0, ARM_ZB)), w * (rc + ARM_OFF - 0.02) + Vector((0, 0, ARM_ZB)), 0.26, 24)
    me = bpy.data.meshes.new("SL_Launch_Fittings" + SUF); bm.to_mesh(me); bm.free(); me.materials.append(cover_mat)
    cov = bpy.data.objects.new(me.name, me); clad.users_collection[0].objects.link(cov); cov.parent = root
    # 3. hab grapple fixtures off the launch mesh
    hw = obs["SL_Cone_And_Hull_Hardware"]
    me = hw.data.copy(); me.name = hw.data.name + SUF
    bm = bmesh.new(); bm.from_mesh(me)
    kill = []
    for v in bm.verts:
        r = v.co.xy.length
        if r < R_HULL - 0.01:
            continue
        az = math.degrees(math.atan2(v.co.y, v.co.x)) % 360
        for ga, gz in GRAPPLES:
            if abs((az - ga + 180) % 360 - 180) < 6.0 and abs(v.co.z - gz) < 0.4:
                kill.append(v); break
    bmesh.ops.delete(bm, geom=kill, context='VERTS'); bm.to_mesh(me); bm.free()
    hw.data = me
    # 4. arm: base moved onto the cone; joints driven by arm_deploy (0 stowed -> 1 deployed)
    base = obs["SL_Arm_J0_Base"]
    a = math.radians(ARM_AZ)
    rb = cone_r(ARM_ZB) + ARM_OFF
    base.location = (rb * math.cos(a), rb * math.sin(a), ARM_ZB)
    base.rotation_euler = (0, 0, a)
    root["arm_deploy"] = 0.0
    root.id_properties_ui("arm_deploy").update(min=0.0, max=1.0, default=0.0,
                                               description="Robotic arm: 0 = folded down the cone (launch), 1 = unfolded")
    for jn in ARM_JOINTS:
        j = obs[jn]; s, d = ARM_STOW[jn], ARM_DEPLOY[jn]
        for i in range(3):
            fc = j.driver_add("rotation_euler", i); dr = fc.driver; dr.type = 'SCRIPTED'
            v = dr.variables.new(); v.name = "k"; v.type = 'SINGLE_PROP'
            v.targets[0].id = root; v.targets[0].data_path = '["arm_deploy"]'
            a, b = ARM_WIN[jn]
            dr.expression = f"radians({s[i]:.3f} + ({d[i] - s[i]:.3f})*smoothstep({a}, {b}, k))"
    # 5. stowed deployables, no cutaway, all shown, lights off
    for k, v in dict(cut_enable=0, arrays_deploy=0, radiators_deploy=0, arrays_rotate_deg=0, show_hull=1,
                     show_deployables=1, lights_on=0, section_top_z=18).items():
        if k in root.keys():
            root[k] = float(v)
    for i in range(7):
        if f"show_deck_{i}" in root.keys():
            root[f"show_deck_{i}"] = 1.0
    return obs
