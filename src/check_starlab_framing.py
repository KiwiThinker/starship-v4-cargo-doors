"""Framing check for the Starlab deploy cameras (no rendering): projects the ship's upper body and every station vertex
(sampled) into each camera at key frames and reports the screen-space bounds (0..1 = in frame)."""
import bpy, bmesh, sys
from bpy_extras.object_utils import world_to_camera_view
FR = [2, 195, 300, 420, 600, 780, 900]
for sn in ("SSV4_StarlabDeploy_16x9", "SSV4_StarlabDeploy_9x16_Portrait"):
    sc = bpy.data.scenes[sn]; bpy.context.window.scene = sc
    for f in FR:
        sc.frame_set(f); dg = bpy.context.evaluated_depsgraph_get()
        res = {}
        for tag, coll, zmin in (("ship", "Starship_V4_Starlab", 40.0), ("station", "Starlab_Launch", -1e9)):
            us, vs = [], []
            for o in bpy.data.collections[coll].all_objects:
                if o.type != 'MESH' or "Deck" in o.name:
                    continue
                e = o.evaluated_get(dg); me = e.to_mesh()
                for v in list(me.vertices)[::7]:
                    w = e.matrix_world @ v.co
                    if w.z < zmin:
                        continue
                    c = world_to_camera_view(sc, sc.camera, w); us.append(c.x); vs.append(c.y)
                e.to_mesh_clear()
            res[tag] = (min(us), max(us), min(vs), max(vs))
        print(f"FRAME {sn} f{f}: " + "  ".join(f"{k} u {a:.2f}..{b:.2f} v {c:.2f}..{d:.2f}" for k, (a, b, c, d) in res.items()))
