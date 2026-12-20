"""Join rendered frames into an MP4 with captions.
blender -b --factory-startup --python assemble_video.py -- <frames_dir> <captions.json> <out.mp4>
"""
import bpy, sys, os, json, glob

frames_dir, cap_path, out = sys.argv[sys.argv.index("--") + 1:]
FPS = 24
files = sorted(glob.glob(os.path.join(frames_dir, "f_*.png")))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS
_im = bpy.data.images.load(files[0])
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = _im.size[0], _im.size[1], 100
se = sc.sequence_editor_create()
coll = se.strips if hasattr(se, "strips") else se.sequences

img = coll.new_image("frames", files[0], channel=1, frame_start=1)
for f in files[1:]:
    img.elements.append(os.path.basename(f))
sc.frame_start, sc.frame_end = 1, len(files)

captions = json.load(open(cap_path))
labels = {"Approach from the road": "G+1 Residence  |  40' x 60' site  |  road side (north)",
          "Ground floor": "Ground floor  |  Living, dining, kitchen, bedrooms",
          "Staircase": "Dog-legged staircase  |  18 risers of 7\"",
          "First floor": "First floor  |  Bedrooms, family lounge, balconies",
          "Exterior": "RCC frame, AAC walls  |  Revit 2027 model rendered in Blender"}
for i, (title, t0, t1) in enumerate(captions):
    s = int(t0 * FPS) + 1
    e = min(int(t0 * FPS) + 1 + int(3.5 * FPS), len(files))
    if e - s < 2:
        continue
    try:
        t = coll.new_effect("cap%d" % i, "TEXT", channel=2 + (i % 2), frame_start=s, frame_end=e)
    except TypeError:
        t = coll.new_effect("cap%d" % i, "TEXT", channel=2 + (i % 2), frame_start=s, length=e - s)
    t.text = labels.get(title, title)
    t.font_size = int(30 * sc.render.resolution_y / 720)
    t.use_shadow = True
    try:
        t.location = (0.05, 0.07)
        t.anchor_x = "LEFT"
    except Exception:
        pass
    try:
        t.use_box = True
        t.box_color = (0, 0, 0, 0.45)
    except Exception:
        pass

r = sc.render
try:
    r.image_settings.media_type = "VIDEO"
except Exception:
    pass
r.image_settings.file_format = "FFMPEG"
r.ffmpeg.format = "MPEG4"
r.ffmpeg.codec = "H264"
r.ffmpeg.constant_rate_factor = "HIGH"
r.ffmpeg.ffmpeg_preset = "GOOD"
r.filepath = out
bpy.ops.render.render(animation=True)
print("VIDEO", out)
