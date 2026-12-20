"""Turn the 2D drawing data (01_2D_drawings/source/geom.py) into model.json for the Revit bridge.

Units: feet.  Coordinates: same building-local system as the drawings
(x 0..36 left->right, y 0..50 front->back, y=0 is the road side).
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "01_2D_drawings", "source"))
import geom as g  # noqa: E402


def wall_line(o, c, a, b):
    if o == "h":
        return [g.m(a, "x"), g.m(c, "y")], [g.m(b, "x"), g.m(c, "y")]
    return [g.m(c, "x"), g.m(a, "y")], [g.m(c, "x"), g.m(b, "y")]


walls = []
for fl in ("GF", "FF"):
    for o, c, a, b, t in g.WALLS[fl]:
        p, q = wall_line(o, c, a, b)
        ext = g.is_ext(c, "x" if o == "v" else "y") or t == g.EXT
        walls.append({"floor": fl, "p": p, "q": q, "t": t, "ext": bool(ext)})

openings = []
for fl in ("GF", "FF"):
    for tag, o, c, a, b, swing, hinge in g.OPEN[fl]:
        desc, w, h, sill, mat = g.TYPES[tag]
        mid = (a + b) / 2
        if o == "h":
            pt = [mid, g.m(c, "y")]
        else:
            pt = [g.m(c, "x"), mid]
        kind = "opening" if tag == "O1" else ("window" if tag[0] in "WV" else "door")
        openings.append({
            "floor": fl, "tag": tag, "kind": kind, "orient": o, "pt": pt,
            "w": float(b - a) if w is None else w, "h": h, "sill": sill,
            "swing": swing, "hinge": hinge, "desc": desc,
        })

rooms = []
for fl in ("GF", "FF"):
    for name, x1, y1, x2, y2 in g.ROOMS[fl]:
        rooms.append({"floor": fl, "name": name, "c": [(x1 + x2) / 2, (y1 + y2) / 2],
                      "box": [x1, y1, x2, y2]})

model = {
    "units": "feet",
    "site": {"w": g.SITE_W, "d": g.SITE_D, "off": list(g.OFF)},
    "footprint": [0, 0, g.W, g.D],
    "levels": {"GL": 0.0, "GF": g.FFL["GF"], "FF": g.FFL["FF"], "TERRACE": g.ROOF_TOP},
    "slab": g.SLAB,
    "parapet_h": g.PARAPET_TOP - g.ROOF_TOP,
    "walls": walls,
    "openings": openings,
    "rooms": rooms,
    "balcony": list(g.BALCONY),
    "columns": [list(c) for c in g.COLUMNS_GF],
    # stair hall (grid 0..12 x 18..32): dog-legged, 18 risers of 7", 10" treads
    # flight 1 (west) climbs +y from y_start, landing at the back, flight 2 (east) climbs -y
    # and arrives at y_start next to the FF lobby opening.
    "stair": {"hall": [0.375, 18.375, 11.8125, 31.8125], "risers": 18, "tread": 10 / 12.0,
              "width": 5.0, "x_flight1": 2.875, "x_flight2": 9.3125, "y_start": 19.6},
    # floor opening in FF slab over the stair hall (strip y 18.375..19.6 kept as arrival landing)
    "ff_slab_hole": [0.375, 19.6, 11.8125, 31.8125],
}

out = os.path.join(HERE, "model.json")
with open(out, "w") as f:
    json.dump(model, f, indent=1)
print("wrote", out, len(walls), "walls", len(openings), "openings", len(rooms), "rooms")
