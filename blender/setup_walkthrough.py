"""Build the Blender walkthrough scene from the Revit export.
blender -b --factory-startup --python setup_walkthrough.py -- <model.obj> <model.json> <out.blend> [res_pct]
Coordinates: Revit building-local feet -> metres (x right, y front->back, y=0 road side), Z up.
"""
import bpy, sys, json, math, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
OBJ, MODEL, OUT = argv[0], argv[1], argv[2]
FT = 0.3048
FPS = 24
model = json.load(open(MODEL))

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# ------------------------------------------------------------------ import
try:
    bpy.ops.wm.obj_import(filepath=OBJ, forward_axis="Y", up_axis="Z")
except TypeError:
    bpy.ops.wm.obj_import(filepath=OBJ)
objs = [o for o in sc.objects if o.type == "MESH"]
print("imported", len(objs))


def V(x, y, z):
    return Vector((x * FT, y * FT, z * FT))


# ------------------------------------------------------------------ open the doors the camera walks through
# (Revit door families are modelled closed; remove the shutter so the doorway reads as open)
WALK_DOORS = [(16.75, 0.375), (15.5, 38), (19, 0.375), (32, 32), (15.5, 12)]   # D1, master, SD1, SD2, bed-4
for o in objs:
    if not o.name.startswith("Doors"):
        continue
    c = sum((o.matrix_world @ Vector(b) for b in o.bound_box), Vector()) / 8
    cf = (c.x / FT, c.y / FT, c.z / FT)
    for dx, dy in WALK_DOORS:
        floor_ok = True
        if (dx, dy) in [(19, 0.375), (32, 32), (15.5, 12)]:
            floor_ok = cf[2] > 12
        elif (dx, dy) in [(16.75, 0.375), (15.5, 38)]:
            floor_ok = cf[2] < 12
        if floor_ok and abs(cf[0] - dx) < 2.2 and abs(cf[1] - dy) < 1.2:
            me = o.data
            keep = [] if ("Sliding" in o.name or "|SD" in o.name) else [i for i, s in enumerate(o.material_slots) if s.material and any(k in s.material.name for k in ("Trim",))]
            import bmesh
            bm = bmesh.new(); bm.from_mesh(me)
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index not in keep], context="FACES")
            bm.to_mesh(me); bm.free()
            print("opened door", o.name)

# ------------------------------------------------------------------ materials
def principled(m):
    m.use_nodes = True
    return m.node_tree.nodes.get("Principled BSDF")


def setmat(m, color, rough=0.6, metal=0.0, alpha=1.0, transmission=0.0, spec=0.5):
    p = principled(m)
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["Alpha"].default_value = alpha
    for nm in ("Transmission Weight", "Transmission"):
        if nm in p.inputs:
            p.inputs[nm].default_value = transmission
    if alpha < 1 or transmission > 0:
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            m.blend_method = "BLEND"
    return p


def add_tex(m, kind, scale, c1, c2, mortar=None):
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    if kind == "brick":
        t = nt.nodes.new("ShaderNodeTexBrick")
        t.inputs["Scale"].default_value = scale
        t.inputs["Color1"].default_value = (*c1, 1)
        t.inputs["Color2"].default_value = (*c2, 1)
        t.inputs["Mortar"].default_value = (*(mortar or c2), 1)
        t.inputs["Mortar Size"].default_value = 0.004
        t.offset = 0.0
        t.inputs["Row Height"].default_value = 0.5
        t.inputs["Brick Width"].default_value = 1.0
        nt.links.new(tc.outputs["Object"], t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], p.inputs["Base Color"])
    else:
        t = nt.nodes.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = scale
        r = nt.nodes.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].color = (*c1, 1)
        r.color_ramp.elements[1].color = (*c2, 1)
        nt.links.new(tc.outputs["Object"], t.inputs["Vector"])
        nt.links.new(t.outputs["Fac"], r.inputs["Fac"])
        nt.links.new(r.outputs["Color"], p.inputs["Base Color"])


for m in bpy.data.materials:
    n = m.name
    if "Exterior_Plaster" in n:
        setmat(m, (0.78, 0.62, 0.42), 0.85)
    elif "Interior_Plaster" in n:
        setmat(m, (0.92, 0.91, 0.88), 0.9)
    elif "Vitrified_Tile" in n:
        setmat(m, (0.85, 0.81, 0.73), 0.18)
        add_tex(m, "brick", 1.6, (0.86, 0.82, 0.74), (0.83, 0.79, 0.71), (0.55, 0.52, 0.48))
    elif "Lawn" in n:
        setmat(m, (0.12, 0.28, 0.06), 0.95)
        add_tex(m, "noise", 25, (0.08, 0.22, 0.04), (0.20, 0.36, 0.09))
    elif "Pavers" in n:
        setmat(m, (0.45, 0.33, 0.25), 0.8)
        add_tex(m, "brick", 3.0, (0.50, 0.36, 0.27), (0.40, 0.29, 0.22), (0.25, 0.23, 0.2))
    elif "Granite" in n:
        setmat(m, (0.08, 0.075, 0.07), 0.25)
    elif "Terrace" in n:
        setmat(m, (0.55, 0.28, 0.18), 0.8)
    elif "Compound" in n:
        setmat(m, (0.55, 0.53, 0.5), 0.9)
    elif "RCC" in n or "Default_Wall" in n:
        setmat(m, (0.86, 0.86, 0.84), 0.9)
    elif n.startswith("Glass"):
        setmat(m, (0.75, 0.85, 0.9), 0.02, alpha=0.18, transmission=1.0)
    elif any(k in n for k in ("Cherry", "Wood", "Door_-_Panel")):
        setmat(m, (0.32, 0.17, 0.08), 0.45)
    elif any(k in n for k in ("Frame", "Trim", "Sash", "Clad")):
        setmat(m, (0.93, 0.93, 0.92), 0.35)
    elif "Paints" in n:
        setmat(m, (0.15, 0.15, 0.16), 0.4, metal=0.6)
    else:
        setmat(m, (0.7, 0.7, 0.7), 0.7)
for o in objs:
    if o.name.startswith("Railings") or "Handrail" in o.name or "Top_Rail" in o.name:
        for s in o.material_slots:
            if s.material and not s.material.name.startswith("Glass"):
                s.material = bpy.data.materials.get("RAIL") or bpy.data.materials.new("RAIL")
rail = bpy.data.materials.get("RAIL")
if rail:
    setmat(rail, (0.75, 0.75, 0.76), 0.25, metal=1.0)

# ------------------------------------------------------------------ context: ground, road, neighbours
def box(name, x0, y0, z0, x1, y1, z1, mat):
    bpy.ops.mesh.primitive_cube_add()
    o = bpy.context.object
    o.name = name
    o.scale = ((x1 - x0) * FT / 2, (y1 - y0) * FT / 2, (z1 - z0) * FT / 2)
    o.location = V((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    o.data.materials.append(mat)
    return o

ground = bpy.data.materials.new("CTX_Ground"); setmat(ground, (0.10, 0.13, 0.06), 0.95)
road = bpy.data.materials.new("CTX_Asphalt"); setmat(road, (0.05, 0.05, 0.055), 0.9)
foot = bpy.data.materials.new("CTX_Footpath"); setmat(foot, (0.5, 0.48, 0.45), 0.9)
nb = bpy.data.materials.new("CTX_Neighbour"); setmat(nb, (0.82, 0.8, 0.76), 0.9)
box("ground", -200, -200, -0.6, 240, 260, -0.05, ground)
box("road 30ft", -200, -36, -0.3, 240, -9, -0.02, road)
box("footpath", -200, -9, -0.3, 240, -6, 0.3, foot)




# ------------------------------------------------------------------ lighting
world = bpy.data.worlds.new("Sky"); sc.world = world
world.use_nodes = True
wn = world.node_tree.nodes
bg = wn["Background"]
try:
    sky = wn.new("ShaderNodeTexSky")
    try:
        sky.sky_type = "NISHITA"
    except Exception:
        pass
    try:
        sky.sun_elevation = math.radians(38); sky.sun_rotation = math.radians(150)
    except Exception:
        pass
    world.node_tree.links.new(sky.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.35
except Exception as e:
    print("sky fallback", e)
    bg.inputs["Color"].default_value = (0.55, 0.7, 0.95, 1); bg.inputs["Strength"].default_value = 1.0

sun_data = bpy.data.lights.new("Sun", "SUN"); sun_data.energy = 3.0; sun_data.angle = math.radians(1.5)
sun_data.color = (1.0, 0.95, 0.88)
sun = bpy.data.objects.new("Sun", sun_data); sc.collection.objects.link(sun)
sun.rotation_euler = (math.radians(52), 0, math.radians(150))

# ceiling lights in every room
for r in model["rooms"]:
    x1, y1, x2, y2 = r["box"]
    z = (11.3 if r["floor"] == "GF" else 21.8)
    if r["name"] in ("CAR PARKING", "BALCONY"):
        z -= 0.2
    w, d = (x2 - x1) * 0.45, (y2 - y1) * 0.45
    ld = bpy.data.lights.new("L " + r["name"], "AREA")
    ld.shape = "RECTANGLE"; ld.size = w * FT; ld.size_y = d * FT
    ld.energy = 5.0 * (x2 - x1) * (y2 - y1) * FT * FT
    ld.color = (1.0, 0.93, 0.82)
    ld.use_shadow = False
    lo = bpy.data.objects.new("L " + r["floor"] + " " + r["name"], ld)
    lo.location = V((x1 + x2) / 2, (y1 + y2) / 2, z)
    sc.collection.objects.link(lo)

# ------------------------------------------------------------------ camera path
GF_EYE, FF_EYE = 1.5 + 5.25, 12.0 + 5.25
# shots: list of keys (time_s, (x,y,z) camera, (x,y,z) look-at) in feet; hard cut between shots
SHOTS = [
    ("Approach from the road", [
        (0.0, (-34, -62, 40), (18, 22, 8)),
        (4.0, (-6, -44, 22), (18, 20, 10)),
        (8.0, (16.75, -24, 6.0), (16.75, 10, 10)),
        (11.0, (16.75, -9, 5.8), (16.75, 2, 7)),
        (13.5, (16.75, -2.2, GF_EYE - 0.5), (16.75, 6, GF_EYE)),
    ]),
    ("Ground floor", [
        (13.5, (16.75, -2.2, GF_EYE - 0.5), (16.75, 6, GF_EYE)),
        (16.0, (16.75, 2.5, GF_EYE), (22, 8, GF_EYE)),
        (19.0, (21, 7, GF_EYE), (32, 5, GF_EYE - 0.5)),
        (22.0, (23, 9, GF_EYE), (22, 22, GF_EYE - 0.5)),
        (25.0, (18, 17, GF_EYE), (18, 26, GF_EYE - 0.5)),
        (28.0, (18, 23, GF_EYE), (30, 26, GF_EYE - 1)),
        (31.0, (16.5, 28.5, GF_EYE), (15.5, 36, GF_EYE)),
        (33.5, (15.5, 34.5, GF_EYE), (16, 40, GF_EYE)),
        (36.5, (16.5, 40.5, GF_EYE), (22, 47, GF_EYE - 0.5)),
        (39.0, (20, 43, GF_EYE), (25, 48, GF_EYE - 1)),
        (41.5, (16.5, 40.5, GF_EYE), (15.5, 33, GF_EYE)),
        (42.8, (15.5, 38, GF_EYE), (15.5, 30, GF_EYE)),
        (44.0, (15.5, 34, GF_EYE), (15.5, 25, GF_EYE)),
        (46.5, (15.5, 24, GF_EYE), (8, 21, GF_EYE)),
        (49.0, (9.5, 21, GF_EYE), (3, 21, GF_EYE)),
        (51.0, (3.2, 18.9, GF_EYE), (2.9, 26, GF_EYE + 4)),
    ]),
    ("Staircase", [
        (51.0, (3.2, 18.9, GF_EYE), (2.9, 26, GF_EYE + 4)),
        (55.0, (2.9, 26.0, GF_EYE + 5.0), (3.0, 31, GF_EYE + 5.5)),
        (57.0, (5.5, 29.2, GF_EYE + 5.25), (10, 27, GF_EYE + 6)),
        (59.0, (9.3, 27.0, GF_EYE + 5.5), (9.3, 20, FF_EYE)),
        (63.0, (9.3, 20.2, FF_EYE - 0.2), (10, 14, FF_EYE)),
    ]),
    ("First floor", [
        (63.0, (9.3, 20.2, FF_EYE - 0.2), (10, 14, FF_EYE)),
        (65.0, (10, 17, FF_EYE), (15.5, 13, FF_EYE)),
        (67.0, (14.5, 14.8, FF_EYE), (15.5, 8, FF_EYE)),
        (69.5, (15.5, 10.5, FF_EYE), (20, 3, FF_EYE - 0.5)),
        (72.0, (19, 5, FF_EYE), (19, -4, FF_EYE - 0.5)),
        (75.0, (19, -1.2, FF_EYE), (19, -30, FF_EYE - 6)),
        (77.0, (19, -1.0, FF_EYE), (8, -25, FF_EYE - 6)),
        (80.0, (19, 5, FF_EYE), (15.5, 14, FF_EYE)),
        (82.5, (15.5, 13, FF_EYE), (16, 22, FF_EYE)),
        (85.0, (16, 19.5, FF_EYE), (26, 26, FF_EYE - 0.5)),
        (88.0, (25, 24, FF_EYE), (32, 34, FF_EYE - 0.5)),
        (90.0, (32, 27.5, FF_EYE), (32, 40, FF_EYE - 0.5)),
        (92.0, (32, 32.5, FF_EYE), (32, 42, FF_EYE - 0.5)),
        (94.0, (32, 37, FF_EYE), (50, 38, FF_EYE - 2)),
    ]),
    ("Exterior", [
        (94.0, (70, -40, 48), (18, 25, 8)),
        (99.0, (45, -70, 38), (18, 25, 8)),
        (104.0, (5, -78, 34), (18, 25, 8)),
        (109.0, (-38, -55, 42), (18, 25, 8)),
    ]),
]
END = SHOTS[-1][1][-1][0]
sc.render.fps = FPS
sc.frame_start = 1
sc.frame_end = int(round(END * FPS))

cam_data = bpy.data.cameras.new("Cam"); cam_data.lens = 18; cam_data.clip_start = 0.05; cam_data.clip_end = 500
cam = bpy.data.objects.new("Cam", cam_data); sc.collection.objects.link(cam); sc.camera = cam


def catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    return 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3)


def sample(keys, ts):
    times = [k[0] for k in keys]
    P = [Vector(k[1]) for k in keys]
    L = [Vector(k[2]) for k in keys]
    i = max(0, min(len(keys) - 2, max(j for j in range(len(keys)) if times[j] <= ts)))
    u = (ts - times[i]) / (times[i + 1] - times[i])
    u = u * u * (3 - 2 * u) if len(keys) == 2 else u
    g = lambda arr, j: arr[max(0, min(len(arr) - 1, j))]
    pos = catmull(g(P, i - 1), g(P, i), g(P, i + 1), g(P, i + 2), u)
    look = catmull(g(L, i - 1), g(L, i), g(L, i + 1), g(L, i + 2), u)
    return pos, look


captions = []
for si, (title, keys) in enumerate(SHOTS):
    t0, t1 = keys[0][0], keys[-1][0]
    captions.append((title, t0, t1))
    f0 = int(round(t0 * FPS)) + 1
    f1 = int(round(t1 * FPS)) + (1 if si == len(SHOTS) - 1 else 0)
    for f in range(f0, f1):
        ts = (f - 1) / FPS
        # ease in at the very start and out at the very end of the film
        pos, look = sample(keys, min(max(ts, t0), t1 - 1e-6))
        p = pos * FT; l = look * FT
        cam.location = p
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = (l - p).to_track_quat("-Z", "Y")
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_quaternion", frame=f)
    # interior shots: wider lens
    cam_data.lens = 16 if title in ("Ground floor", "Staircase", "First floor") else 24
    cam_data.keyframe_insert("lens", frame=f0)
for fc in (cam.animation_data.action.fcurves if hasattr(cam.animation_data.action, "fcurves") else []):
    for kp in fc.keyframe_points:
        kp.interpolation = "LINEAR"
try:
    for fc in cam_data.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "CONSTANT"
except Exception:
    pass

json.dump(captions, open(os.path.join(os.path.dirname(OUT), "captions.json"), "w"))

# ------------------------------------------------------------------ render settings
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in eng else "BLENDER_EEVEE_NEXT"
ee = sc.eevee
for k, v in (("taa_render_samples", 24), ("use_raytracing", True), ("use_shadows", True), ("use_gtao", True),
             ("fast_gi_method", "GLOBAL_ILLUMINATION"), ("ray_tracing_method", "SCREEN")):
    try:
        setattr(ee, k, v)
    except Exception as e:
        print("eevee", k, e)
try:
    ee.ray_tracing_options.resolution_scale = "2"
except Exception:
    pass
sc.render.resolution_x, sc.render.resolution_y = 1280, 720
sc.render.resolution_percentage = int(argv[3]) if len(argv) > 3 else 100
try:
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    pass
sc.view_settings.exposure = -1.3
sc.render.image_settings.file_format = "PNG"
sc.render.use_overwrite = False
sc.render.use_placeholder = True
sc.render.filepath = os.path.join(os.path.dirname(OUT), "frames", "f_")
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SAVED", OUT, "frames", sc.frame_end)
