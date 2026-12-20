import bpy, sys
from mathutils import Vector
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=sys.argv[sys.argv.index("--") + 1])
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3)
for o in objs:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
print("NOBJ", len(objs), "BBOX", tuple(round(v, 3) for v in mn), tuple(round(v, 3) for v in mx))
for o in objs[:12]:
    print("OBJ", o.name, [s.material.name for s in o.material_slots if s.material][:4], tuple(round(v, 2) for v in o.matrix_world.translation))
print("MATS", sorted({m.name for m in bpy.data.materials}))
import collections
cnt = collections.Counter(o.name.split(" [")[0] for o in objs)
for k, v in sorted(cnt.items()): print("TYPE", v, k)
def bb(o):
    ws=[o.matrix_world @ Vector(c) for c in o.bound_box]
    return [min(w[i] for w in ws) for i in range(3)], [max(w[i] for w in ws) for i in range(3)]
for o in objs:
    a,b=bb(o)
    if a[0] < -1.5 or b[0] > 11.6 or a[1] < -2.5 or b[1] > 16.5:
        print("OUT", o.name, [round(x,2) for x in a], [round(x,2) for x in b])
