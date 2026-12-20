"""v2 camera: one smooth continuous walk + crane intro + exterior orbit (~50 s).
blender -b walkthrough.blend --python camera_v2.py -- <out.blend> <width> <height>
Positions in feet (building-local), converted to metres.
"""
import bpy, sys, os, json, math
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
OUT, RW, RH = argv[0], int(argv[1]), int(argv[2])
FT, FPS = 0.3048, 24
sc = bpy.context.scene
cam = sc.camera
cam.animation_data_clear()
cam.data.animation_data_clear()


def smoothstep(u):
    u = max(0.0, min(1.0, u))
    return u * u * u * (u * (6 * u - 15) + 10)


def trapezoid(u, a=0.12):
    """distance fraction for time fraction u with smooth accel/decel over fraction a at each end."""
    u = max(0.0, min(1.0, u))
    vmax = 1.0 / (1.0 - a)
    if u < a:
        return 0.5 * vmax * u * u / a
    if u > 1 - a:
        r = 1 - u
        return 1.0 - 0.5 * vmax * r * r / a
    return 0.5 * vmax * a + vmax * (u - a)


def centripetal(points, n=60):
    P = [Vector(p) for p in points]
    P = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        def tj(ti, a, b):
            return ti + max((b - a).length, 1e-4) ** 0.5
        t0 = 0.0; t1 = tj(t0, p0, p1); t2 = tj(t1, p1, p2); t3 = tj(t2, p2, p3)
        for k in range(n):
            t = t1 + (t2 - t1) * k / n
            a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
            a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
            a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
            b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
            b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
            out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out.append(P[-2].copy())
    return out


# ---------------------------------------------------------------- walk path (x, y, eye z) in feet
GF, FFE = 1.5 + 5.25, 12.0 + 5.25
WALK = [
    (16.75, -32, 5.5), (16.75, -20, 5.5), (16.75, -9, 5.5), (16.75, -4.2, 5.6),
    (16.75, -1.6, 6.5), (16.75, 1.5, GF), (18.6, 7.0, GF), (19.3, 12.0, GF),
    (18.4, 17.0, GF), (16.8, 21.0, GF), (13.4, 21.4, GF), (9.4, 21.2, GF),
    (6.2, 20.6, GF), (3.7, 21.2, 8.0), (2.95, 23.5, 9.8), (2.95, 26.0, 11.75),
    (4.4, 29.0, 12.0), (7.6, 29.2, 12.0), (9.3, 26.8, 12.0), (9.3, 23.5, 14.2),
    (9.3, 20.6, 16.5), (9.8, 18.3, FFE), (11.2, 15.9, FFE), (14.0, 14.4, FFE),
    (15.5, 12.0, FFE), (17.2, 8.4, FFE), (18.9, 4.4, FFE), (19.0, 0.8, FFE), (19.0, -1.7, FFE),
]
# indices where captions start
CAP_IDX = {"Ground floor": 5, "Staircase": 12, "First floor": 21}

dense = centripetal(WALK)
# arc length (z weighted so the stair is walked a little slower)
cum = [0.0]
for a, b in zip(dense, dense[1:]):
    d = b - a
    cum.append(cum[-1] + math.sqrt(d.x ** 2 + d.y ** 2 + (1.6 * d.z) ** 2))
L = cum[-1]
SPEED = 3.7  # ft per second
T_WALK = L / SPEED


def at_s(s):
    s = max(0.0, min(L, s))
    lo, hi = 0, len(cum) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if cum[mid] <= s: lo = mid
        else: hi = mid
    u = (s - cum[lo]) / max(cum[hi] - cum[lo], 1e-9)
    return dense[lo].lerp(dense[hi], u)


def s_of_index(i):
    target = Vector(WALK[i]); best = min(range(len(dense)), key=lambda k: (dense[k] - target).length)
    return cum[best]


# ---------------------------------------------------------------- timeline
T_CRANE = 6.0
T_ORBIT = 9.0
t_walk0 = T_CRANE
t_walk1 = t_walk0 + T_WALK
t_end = t_walk1 + T_ORBIT
N = int(round(t_end * FPS))
pos, look = [], []
LOOKAHEAD = 7.5
walk_end_dir = (dense[-1] - dense[-25]).normalized()
for f in range(N):
    t = f / FPS
    if t < t_walk0:  # crane down from the sky to the road in front of the gate
        u = smoothstep(t / T_CRANE)
        p = Vector((-26, -78, 48)).lerp(Vector(WALK[0]), u)
        p.x = -26 + (WALK[0][0] + 26) * smoothstep(min(1, t / (T_CRANE * 0.9)))
        lk = Vector((18, 24, 9)).lerp(Vector((16.75, 0, 5.5)), u)
    elif t < t_walk1:
        s = L * trapezoid((t - t_walk0) / T_WALK, 0.06)
        p = at_s(s)
        if s + LOOKAHEAD <= L:
            lk = at_s(s + LOOKAHEAD)
        else:
            lk = dense[-1] + walk_end_dir * (s + LOOKAHEAD - L)
        lk = Vector((lk.x, lk.y, p.z + (lk.z - p.z) * 0.9 - 0.4))
        if s > L - 6:  # on the balcony: tilt down to the road
            lk.z -= 3.0 * smoothstep((s - (L - 6)) / 6)
    else:  # exterior orbit
        u = smoothstep((t - t_walk1) / T_ORBIT)
        ang = math.radians(212 + 118 * u)
        r = 78 - 8 * u
        p = Vector((18 + r * math.cos(ang), 24 + r * math.sin(ang), 34 + 10 * u))
        lk = Vector((18, 23, 9))
    pos.append(p); look.append(lk)

# smooth the look direction (gaussian) inside the walk only, keep cuts sharp
def gauss_smooth(vals, i0, i1, sigma):
    rad = int(3 * sigma); w = [math.exp(-0.5 * (k / sigma) ** 2) for k in range(-rad, rad + 1)]
    out = vals[:]
    for i in range(i0, i1):
        acc = Vector((0, 0, 0)); ws = 0
        for k in range(-rad, rad + 1):
            j = min(i1 - 1, max(i0, i + k))
            acc += vals[j] * w[k + rad]; ws += w[k + rad]
        out[i] = acc / ws
    return out

dirs = [(l - p).normalized() for p, l in zip(pos, look)]
i_w0, i_w1 = int(t_walk0 * FPS), int(t_walk1 * FPS)
dirs = gauss_smooth(dirs, 0, i_w1, 14)
dirs = gauss_smooth(dirs, i_w1, N, 6)

cam.rotation_mode = "QUATERNION"
for f in range(N):
    cam.location = pos[f] * FT
    cam.rotation_quaternion = dirs[f].normalized().to_track_quat("-Z", "Y")
    cam.keyframe_insert("location", frame=f + 1)
    cam.keyframe_insert("rotation_quaternion", frame=f + 1)

cam.data.lens = 24
cam.data.keyframe_insert("lens", frame=1)
cam.data.lens = 24
cam.data.keyframe_insert("lens", frame=int(t_walk0 * FPS))
cam.data.lens = 17
cam.data.keyframe_insert("lens", frame=int((t_walk0 + 4.5) * FPS))
cam.data.keyframe_insert("lens", frame=i_w1 - 1)
cam.data.lens = 26
cam.data.keyframe_insert("lens", frame=i_w1 + 1)

sc.frame_start, sc.frame_end = 1, N
captions = [("Approach from the road", 0.0, t_walk0)]
for name, idx in CAP_IDX.items():
    ts = t_walk0 + 0  # find time when s reaches index
    s_i = s_of_index(idx)
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if L * trapezoid(mid, 0.06) < s_i: lo = mid
        else: hi = mid
    captions.append((name, t_walk0 + lo * T_WALK, 0))
captions.append(("Exterior", t_walk1, t_end))
json.dump(captions, open(os.path.join(os.path.dirname(OUT), "captions_v2.json"), "w"))

# ---------------------------------------------------------------- render settings
r = sc.render
r.resolution_x, r.resolution_y, r.resolution_percentage = RW, RH, 100
try:
    r.use_motion_blur = True
    r.motion_blur_shutter = 0.5
except Exception as e:
    print("mblur", e)
try:
    sc.eevee.taa_render_samples = 32
except Exception:
    pass
r.filepath = os.path.join(os.path.dirname(OUT), "frames_v2", "f_")
bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("V2", OUT, "frames", N, "walk s %.1f" % T_WALK, "total s %.1f" % t_end, "captions", captions)
