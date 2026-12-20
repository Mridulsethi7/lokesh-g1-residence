"""Builds every drawing of the I2 set as engine.Dwg objects (units: feet)."""
from shapely.geometry import box
from shapely.ops import unary_union
from geom import *
from engine import Dwg

WALL_FILL = "#3b3b3b"
GLASS = "#dbe9f5"
WOOD = "#d8c09a"
CONC = "#6e6e6e"


def axis_of(o):
    return ("y", "x") if o == "h" else ("x", "y")   # (perpendicular axis of const, along axis)


def wall_geom(floor):
    rects = []
    for o, c, a, b, t in WALLS[floor]:
        perp, along = axis_of(o)
        cc = m(c, perp)
        ea = EXT / 2 if is_ext(a, along) else INT / 2
        eb = EXT / 2 if is_ext(b, along) else INT / 2
        a2, b2 = m(a, along) - ea, m(b, along) + eb
        rects.append(box(a2, cc - t / 2, b2, cc + t / 2) if o == "h" else box(cc - t / 2, a2, cc + t / 2, b2))
    walls = unary_union(rects)
    cuts = []
    for tag, o, c, a, b, sw, hg in OPEN[floor]:
        perp, _ = axis_of(o)
        cc = m(c, perp)
        cuts.append(box(a, cc - 0.45, b, cc + 0.45) if o == "h" else box(cc - 0.45, a, cc + 0.45, b))
    return walls.difference(unary_union(cuts))


def draw_polys(d, geom, fill, lw=0.6, layer="WALLS"):
    gs = getattr(geom, "geoms", [geom])
    for g in gs:
        d.poly(list(g.exterior.coords)[:-1], fill=fill, lw=lw, layer=layer)
        for hole in g.interiors:
            d.poly(list(hole.coords)[:-1], fill="#ffffff", lw=lw, layer=layer)


def wc(d, x, y, direction):
    """WC: (x,y) = point on wall face centre; direction = where bowl points"""
    dx, dy = {"u": (0, 1), "d": (0, -1), "l": (-1, 0), "r": (1, 0)}[direction]
    px, py = -dy, dx
    tank = [(x + px * 0.8, y + py * 0.8), (x - px * 0.8, y - py * 0.8),
            (x - px * 0.8 + dx * 0.6, y - py * 0.8 + dy * 0.6), (x + px * 0.8 + dx * 0.6, y + py * 0.8 + dy * 0.6)]
    d.poly(tank, lw=0.35, layer="FIXTURES")
    d.circle((x + dx * 1.25, y + dy * 1.25), 0.6, lw=0.35, layer="FIXTURES")
    d.text((x + dx * 1.25, y + dy * 1.25), "WC", h=0.38, layer="FIXTURES")


def basin(d, x, y, direction):
    dx, dy = {"u": (0, 1), "d": (0, -1), "l": (-1, 0), "r": (1, 0)}[direction]
    px, py = -dy, dx
    pts = [(x + px * 0.8, y + py * 0.8), (x - px * 0.8, y - py * 0.8),
           (x - px * 0.8 + dx * 1.2, y - py * 0.8 + dy * 1.2), (x + px * 0.8 + dx * 1.2, y + py * 0.8 + dy * 1.2)]
    d.poly(pts, lw=0.35, layer="FIXTURES")
    d.circle((x + dx * 0.65, y + dy * 0.65), 0.38, lw=0.3, layer="FIXTURES")


def shower(d, x1, y1, s=3.0):
    d.rect(x1, y1, x1 + s, y1 + s, lw=0.25, ls="hidden", layer="FIXTURES")
    d.circle((x1 + s / 2, y1 + s / 2), 0.15, fill="#000000", lw=0.2, layer="FIXTURES")
    d.text((x1 + s / 2, y1 + s / 2 - 0.6), "shower", h=0.35, layer="FIXTURES")


def stair(d, floor):
    tr = 10 / 12
    y0 = 20.75
    f1 = (0.75, 5.75)
    f2 = (6.81, 11.81)
    ys = [y0 + i * tr for i in range(9)]
    for x1, x2 in (f1, f2):
        for y in ys:
            d.line([(x1, y), (x2, y)], lw=0.35, layer="FIXTURES")
        d.line([(x1, ys[0]), (x1, ys[-1])], lw=0.35, layer="FIXTURES")
        d.line([(x2, ys[0]), (x2, ys[-1])], lw=0.35, layer="FIXTURES")
    d.rect(5.75, ys[0], 6.81, ys[-1], lw=0.35, fill="#d0d0d0", layer="FIXTURES")  # well / central wall
    d.line([(0.75, ys[-1]), (11.81, ys[-1])], lw=0.35, layer="FIXTURES")       # landing edge
    # walking line
    path = [(3.25, 19.0), (3.25, 29.6), (9.3, 29.6), (9.3, 20.4)]
    d.line(path, lw=0.35, color="#000000", layer="FIXTURES")
    d.poly([(9.3, 19.9), (9.0, 20.6), (9.6, 20.6)], fill="#000000", lw=0.2, layer="FIXTURES")
    if floor == "GF":
        d.text((1.0, 20.3), "UP", h=0.55, ha="left", bold=True)
        # break line across flight 2 (portion above cut plane)
        d.line([(6.6, 25.0), (8.6, 25.0), (9.0, 25.6), (9.5, 24.4), (9.9, 25.0), (12.0, 25.0)], lw=0.4, layer="FIXTURES")
    else:
        d.text((0.9, 20.25), "UP (terrace)", h=0.45, ha="left", bold=True)
        d.text((10.2, 20.0), "DN", h=0.5, ha="left", va="center", bold=True)
    d.text((6.28, 30.8), "18 R @ 7\" (178)  |  T 10\" (254)", h=0.42)
    d.text((6.28, 30.15), "flight 5'-0\" wide, landing 4'-5\"", h=0.42)


def opening_symbols(d, floor):
    for tag, o, c, a, b, sw, hg in OPEN[floor]:
        perp, along = axis_of(o)
        cc = m(c, perp)
        t = wall_t(floor, o, c, (a + b) / 2) or EXT
        ext = is_ext(c, perp)
        w = b - a
        L = (lambda u, v: (u, v)) if o == "h" else (lambda u, v: (v, u))   # (along, perp) -> (x, y)
        if tag.startswith(("W", "V")):
            for k in (-t / 2, 0, t / 2):
                d.line([L(a, cc + k), L(b, cc + k)], lw=0.35 if k == 0 else 0.5, layer="OPENINGS")
            d.line([L(a, cc - t / 2), L(a, cc + t / 2)], lw=0.5, layer="OPENINGS")
            d.line([L(b, cc - t / 2), L(b, cc + t / 2)], lw=0.5, layer="OPENINGS")
        elif tag.startswith("SD"):
            d.line([L(a, cc - 0.08), L(a + w * 0.55, cc - 0.08)], lw=0.8, layer="OPENINGS")
            d.line([L(b - w * 0.55, cc + 0.08), L(b, cc + 0.08)], lw=0.8, layer="OPENINGS")
            d.line([L(a, cc - t / 2), L(a, cc + t / 2)], lw=0.5, layer="OPENINGS")
            d.line([L(b, cc - t / 2), L(b, cc + t / 2)], lw=0.5, layer="OPENINGS")
        elif tag == "O1":
            for k in (-t / 2, t / 2):
                d.line([L(a, cc + k), L(b, cc + k)], lw=0.3, ls="hidden", layer="OPENINGS")
        else:   # hinged doors
            hpos = a if hg == "a" else b
            face = cc + sw * t / 2
            leaf_end = L(hpos, face + sw * w)
            hinge = L(hpos, face)
            d.line([hinge, leaf_end], lw=0.9, layer="OPENINGS")
            if o == "h":
                ang = {("a", 1): (0, 90), ("b", 1): (90, 180), ("a", -1): (270, 360), ("b", -1): (180, 270)}[(hg, sw)]
            else:
                ang = {("a", 1): (0, 90), ("b", 1): (270, 360), ("a", -1): (90, 180), ("b", -1): (180, 270)}[(hg, sw)]
            d.arc(hinge, w, ang[0], ang[1], lw=0.3)
        # tag label
        if ext:
            side = -1 if abs(c) < 1e-9 else 1
            off = side * (t / 2 + 0.75) if tag != "D1" else 1.4
        elif tag == "O1":
            off = -(t / 2 + 0.55)
        else:
            off = -sw * (t / 2 + 0.55) if sw else t / 2 + 0.55
        d.text(L((a + b) / 2, cc + off), tag, h=0.55, color="#0b4f8a", bold=True, layer="OPENINGS")


def fixtures(d, floor):
    if floor == "GF":
        # car
        d.rect(3.0, 1.6, 9.2, 16.2, lw=0.35, ls="hidden", layer="FIXTURES")
        d.line([(3.0, 4.6), (9.2, 4.6)], lw=0.3, ls="hidden", layer="FIXTURES")
        d.line([(3.0, 12.6), (9.2, 12.6)], lw=0.3, ls="hidden", layer="FIXTURES")
                # kitchen platform (L) along y=18 wall and x=36 wall
        d.poly([(24.19, 18.19), (35.25, 18.19), (35.25, 31.81), (33.25, 31.81), (33.25, 20.19), (24.19, 20.19)],
               lw=0.4, fill="#f1f1f1", layer="FIXTURES")
        d.rect(33.55, 23.0, 35.0, 25.2, lw=0.35, layer="FIXTURES")
        d.text((34.3, 24.1), "sink", h=0.35, rot=90)
        for cx in (28.2, 29.6):
            d.circle((cx, 19.2), 0.45, lw=0.3, layer="FIXTURES")
        d.text((26.2, 19.2), "hob", h=0.4)
        d.text((30.0, 21.0), "granite platform 2'-0\" wide, 2'-9\" high", h=0.38)
        # utility: washing machine
        d.rect(32.6, 38.5, 35.1, 41.6, lw=0.35, layer="FIXTURES")
        d.text((33.85, 40.0), "WM", h=0.45)
        # toilets
        wc(d, 6.4, 32.19, "u"); basin(d, 7.81, 36.6, "l"); shower(d, 0.85, 32.3, 2.9)
        wc(d, 33.4, 49.25, "d"); basin(d, 33.4, 42.19, "u"); shower(d, 29.2, 46.2, 3.0)
    else:
        wc(d, 6.4, 17.81, "d"); basin(d, 7.81, 13.6, "l"); shower(d, 0.85, 14.8, 2.9)
        wc(d, 35.25, 6.0, "l"); basin(d, 31.2, 7.81, "d"); shower(d, 32.3, 0.85, 2.9)
        wc(d, 6.4, 32.19, "u"); basin(d, 7.81, 36.6, "l"); shower(d, 0.85, 32.3, 2.9)
        wc(d, 33.4, 49.25, "d"); basin(d, 33.4, 42.19, "u"); shower(d, 29.2, 46.2, 3.0)
        # balcony railings
        d.rect(35.62, 32.19, 35.9, 41.81, lw=0.5, fill="#9a9a9a", layer="WALLS")
        d.text((37.0, 37.0), "MS railing\n3'-6\" high", h=0.45, ha="left")


def room_labels(d, floor, small=False):
    for name, x1, y1, x2, y2 in ROOMS[floor]:
        cw, cd = clear_size(floor, x1, y1, x2, y2)
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
        if name in ("STAIR HALL", "STAIR"):
            cx, cy = 3.25, 32.6 if False else 25.0
            continue
        if name == "KITCHEN":
            cx, cy = 28.5, 26.0
        if name == "UTILITY":
            cy = 35.5
        if name.startswith("TOILET"):
            cy = cy + (0.6 if floor == "GF" and name == "TOILET-1" else 0)
        hs = 0.62 if (x2 - x1) <= 8 or (y2 - y1) <= 6 else 0.82
        if small:
            d.text((cx, cy), name, h=hs * 0.85, bold=True)
            continue
        d.text((cx, cy + hs * 0.55), name, h=hs, bold=True)
        d.text((cx, cy - hs * 0.6), f"{fmt(cw)} x {fmt(cd)}", h=hs * 0.72)


def plan(floor, services=False):
    d = Dwg(f"{floor} plan")
    # site boundary + setbacks
    d.rect(-2, -6, 38, 54, lw=0.6, color="#b00000", ls="center", layer="SITE")
    draw_polys(d, wall_geom(floor), "#9a9a9a" if services else WALL_FILL)
    if floor == "GF":
        for (cx, cy) in COLUMNS_GF:
            d.rect(cx - 0.375, cy - 0.5, cx + 0.375, cy + 0.5, fill=WALL_FILL, lw=0.5, layer="WALLS")
        # outline of FF above parking + balcony above
        d.line([(0, 0), (12, 0)], lw=0.35, ls="hidden", layer="LINES")
        d.line([(0, 0), (0, 18)], lw=0.35, ls="hidden", layer="LINES")
        d.rect(*BALCONY[:2], *BALCONY[2:], lw=0.35, ls="hidden", layer="LINES")
        if not services:
            d.text((19.0, -3.6), "FF balcony above (dashed)", h=0.4, color="#555555")
            d.text((6.0, -0.9), "FF slab edge above", h=0.4, color="#555555")
        # entrance steps
        for k, yy in enumerate((-0.0, -1.0, -2.0, -3.0)):
            d.line([(14.5, yy), (19.0, yy)], lw=0.4, layer="LINES")
        d.line([(14.5, -3.0), (14.5, 0)], lw=0.4)
        d.line([(19.0, -3.0), (19.0, 0)], lw=0.4)
        if not services:
            d.text((16.75, -1.5), "3 steps", h=0.4)
            d.text((6.0, 0.9), "ramp 1:10 from GL", h=0.4, color="#555555")
    else:
        x1, y1, x2, y2 = BALCONY
        d.rect(x1, y1, x2, y2, lw=0.6, layer="WALLS")
        d.rect(x1 + 0.15, y1 + 0.15, x2 - 0.15, y2, lw=0.3, layer="WALLS")
        if not services:
            d.text(((x1 + x2) / 2, -2.35), "BALCONY 10'-0\" x 3'-0\" (cantilever)", h=0.42, bold=True)
    opening_symbols(d, floor) if not services else None
    if services:
        for tag, o, c, a, b, sw, hg in OPEN[floor]:
            pass
    stair(d, floor) if not services else None
    if not services:
        fixtures(d, floor)
    room_labels(d, floor, small=services)
    if services:
        return d
    # ---- dimensions
    xs = [0, 12, 24, 36] if floor == "GF" else [0, 12, 28, 36]
    ys = [0, 18, 32, 38, 50] if floor == "GF" else [0, 12, 18, 32, 38, 50]
    for p, q in zip(xs, xs[1:]):
        d.dim((p, -6.0), (q, -6.0), -2.6, fmt(q - p), ext=False)
    d.dim((0, -6.0), (36, -6.0), -4.6, "36'-0\" (10.97 m) overall", ext=False)
    for p, q in zip(ys, ys[1:]):
        d.dim((-2.0, p), (-2.0, q), -3.6, fmt(q - p), ext=False)
    d.dim((-2.0, 0), (-2.0, 50), -5.8, "50'-0\" (15.24 m) overall", ext=False)
    for y in (0, 50):
        d.line([(-6.4, y), (-0.2, y)], lw=0.2, layer="DIMS")
    for x in (0, 36):
        d.line([(x, -0.2), (x, -11.2)], lw=0.2, layer="DIMS")
    # setbacks
    d.dim((38, -6), (38, 0), 2.0, "6'-0\" FRONT", ext=False)
    d.dim((38, 50), (38, 54), 2.0, "4'-0\" REAR", ext=False)
    d.dim((-2, 54), (0, 54), 1.6, "2'-0\"", ext=False)
    d.dim((36, 54), (38, 54), 1.6, "2'-0\"", ext=False)
    d.text((28, 55.4), "SIDE SETBACKS 2'-0\" EACH", h=0.5)
    d.text((18, 53.1), "SITE BOUNDARY 40'-0\" x 60'-0\"", h=0.5, color="#b00000")
    # section line A-A at x = 16.5
    d.line([(16.5, -5.0), (16.5, 1.5)], lw=0.8, color="#b00000", ls="center", layer="SECTION")
    d.line([(16.5, 48.5), (16.5, 55.0)], lw=0.8, color="#b00000", ls="center", layer="SECTION")
    d.line([(16.5, 1.5), (16.5, 48.5)], lw=0.3, color="#b00000", ls="center", layer="SECTION")
    for yy in (-5.0, 55.0):
        d.poly([(15.0, yy), (16.5, yy + 0.5), (16.5, yy - 0.5)], fill="#b00000", color="#b00000", lw=0.2, layer="SECTION")
        d.text((13.9, yy), "A", h=0.9, bold=True, color="#b00000", layer="SECTION")
    # road + north
    d.text((18, -12.6), "ROAD SIDE  (assumed 30'-0\" / 9.0 m wide road on NORTH)", h=0.6, bold=True)
    north(d, 43.5, -9.5)
    return d


def north(d, x, y, up=False):
    s = -1 if not up else 1
    d.circle((x, y), 1.8, lw=0.4)
    d.poly([(x, y + s * 1.8), (x - 0.7, y - s * 1.2), (x, y - s * 0.5)], fill="#000000", lw=0.3)
    d.poly([(x, y + s * 1.8), (x + 0.7, y - s * 1.2), (x, y - s * 0.5)], fill="#ffffff", lw=0.3)
    d.text((x, y + s * 2.6), "N", h=0.9, bold=True)


# ================================================================ ELEVATIONS
def openings_on(face):
    out = []
    for floor in ("GF", "FF"):
        for tag, o, c, a, b, sw, hg in OPEN[floor]:
            if face == "front" and o == "h" and c == 0 or face == "right" and o == "v" and c == 36 \
                    or face == "rear" and o == "h" and c == 50 or face == "left" and o == "v" and c == 0:
                out.append((floor, tag, a, b))
    return out


def draw_opening_elev(d, tag, a, b, z0):
    desc, wdt, h, sill, mat = TYPES[tag]
    zb, zt = z0 + sill, z0 + sill + h
    if tag.startswith(("W", "V")):
        d.rect(a, zb, b, zt, fill=GLASS, lw=0.6, layer="ELEV")
        n = 3 if (b - a) >= 5 else 2
        if tag == "V":
            for k in range(1, 4):
                d.line([(a, zb + k * (zt - zb) / 4), (b, zb + k * (zt - zb) / 4)], lw=0.3, layer="ELEV")
        else:
            for k in range(1, n):
                d.line([(a + k * (b - a) / n, zb), (a + k * (b - a) / n, zt)], lw=0.4, layer="ELEV")
            d.rect(a - 0.15, zb - 0.25, b + 0.15, zb, fill="#bdbdbd", lw=0.3, layer="ELEV")   # sill
    elif tag.startswith("SD"):
        d.rect(a, zb, b, zt, fill=GLASS, lw=0.6, layer="ELEV")
        d.line([((a + b) / 2, zb), ((a + b) / 2, zt)], lw=0.5, layer="ELEV")
    else:
        d.rect(a, zb, b, zt, fill=WOOD, lw=0.6, layer="ELEV")
        mid = (a + b) / 2
        if tag == "D1":
            d.line([(mid, zb), (mid, zt)], lw=0.4, layer="ELEV")
            for xa, xb in ((a + 0.3, mid - 0.3), (mid + 0.3, b - 0.3)):
                d.rect(xa, zb + 0.6, xb, zb + 3.2, lw=0.3, layer="ELEV")
                d.rect(xa, zb + 3.7, xb, zt - 0.4, lw=0.3, layer="ELEV")
        else:
            d.rect(a + 0.3, zb + 0.5, b - 0.3, zt - 0.5, lw=0.25, layer="ELEV")
    # chajja (sunshade) over every external opening
    d.rect(a - 0.5, zt + 0.0, b + 0.5, zt + 0.35, fill="#8c8c8c", lw=0.4, layer="ELEV")


def elevation(face):
    d = Dwg(f"{face} elevation")
    Wf = W if face == "front" else D
    d.line([(-6, 0), (Wf + 6, 0)], lw=1.4, layer="ELEV")
    for k in range(int(-6), int(Wf + 6), 2):
        d.line([(k, 0), (k - 0.8, -0.8)], lw=0.25, layer="ELEV")
    # plinth
    if face == "front":
        d.rect(11.625, 0, 36, 1.5, fill="#cfc6b8", lw=0.5, layer="ELEV")
        # parking: columns, recess, beam
        d.rect(0.0, 0, 11.625, 9.5, fill="#e4e4e4", lw=0.3, layer="ELEV")
        d.rect(0.0, 0, 0.75, 11.5, fill="#cfcfcf", lw=0.6, layer="ELEV")
        d.rect(0.0, 9.5, 11.625, 11.5, fill="#cfcfcf", lw=0.6, layer="ELEV")
        d.text((6.2, 5.0), "CAR PARKING\n(open, under FF)", h=0.6, color="#444444")
        d.rect(11.625, 1.5, 36, 11.5, lw=0.8, layer="ELEV")
        for i, zz in enumerate((0.5, 1.0)):
            d.line([(14.5, zz), (19.0, zz)], lw=0.4, layer="ELEV")
        d.rect(14.5, 0, 19.0, 1.5, lw=0.4, layer="ELEV")
    else:
        d.rect(0, 0, Wf, 1.5, fill="#cfc6b8", lw=0.5, layer="ELEV")
        d.rect(0, 1.5, Wf, 11.5, lw=0.8, layer="ELEV")
    # floor band and FF walls
    d.rect(-0.25, 11.5, Wf + 0.25, 12.0, fill="#a8a8a8", lw=0.5, layer="ELEV")
    d.rect(0, 12.0, Wf, 22.0, lw=0.8, layer="ELEV")
    d.rect(-0.25, 22.0, Wf + 0.25, 22.5, fill="#a8a8a8", lw=0.5, layer="ELEV")
    d.rect(0, 22.5, Wf, 25.75, lw=0.8, layer="ELEV")
    d.rect(-0.2, 25.75, Wf + 0.2, 26.0, fill="#a8a8a8", lw=0.4, layer="ELEV")
    if face == "right":
        d.rect(32.19, 12.0, 41.81, 22.0, fill="#d6d6d6", lw=0.6, layer="ELEV")
        d.text((37.0, 19.5), "COVERED\nBALCONY", h=0.5, color="#444444")
    # headroom + OHT + solar (seen above parapet)
    if face == "front":
        hx, ox = (0.0, 12.0), (2.0, 8.0)
        sx = (14.0, 34.0)
    else:
        hx, ox = (18.0, 32.0), (19.0, 25.0)
        sx = None
    d.rect(hx[0], 26.0, hx[1], 31.0, lw=0.7, layer="ELEV")
    d.rect(hx[0] - 0.4, 31.0, hx[1] + 0.4, 31.5, fill="#a8a8a8", lw=0.4, layer="ELEV")
    d.rect(ox[0], 31.5, ox[1], 35.5, fill="#f2f2f2", lw=0.6, layer="ELEV")
    d.text(((ox[0] + ox[1]) / 2, 33.5), "OHT\n2000 L", h=0.5)
    if face == "right":
        d.rect(30.0, 26.0, 31.4, 30.0, fill=WOOD, lw=0.4, layer="ELEV")    # terrace door in headroom
        for y1 in (34.0, 42.0):
            d.line([(y1, 27.7), (y1 + 5.4, 26.5)], lw=1.6, color="#2f4f7f", layer="ELEV")
            d.line([(y1 + 0.6, 26.0), (y1 + 0.6, 27.6)], lw=0.4, layer="ELEV")
            d.line([(y1 + 4.8, 26.0), (y1 + 4.8, 26.6)], lw=0.4, layer="ELEV")
    else:
        n = 6
        pw = (sx[1] - sx[0]) / n
        for k in range(n):
            d.rect(sx[0] + k * pw + 0.05, 26.5, sx[0] + (k + 1) * pw - 0.05, 27.7, fill="#2f4f7f", lw=0.3, layer="ELEV")
        for xx in (sx[0] + 0.5, sx[1] - 0.5):
            d.line([(xx, 26.0), (xx, 26.5)], lw=0.4)
    # openings
    for floor, tag, a, b in openings_on(face):
        draw_opening_elev(d, tag, a, b, FFL[floor])
    # balcony
    if face == "front":
        x1, _, x2, _ = BALCONY
        d.rect(x1, 11.5, x2, 12.0, fill="#8c8c8c", lw=0.5, layer="ELEV")
        d.rect(x1, 12.0, x2, 15.5, fill="#ffffff", lw=0.6, layer="ELEV")
        d.rect(x1, 15.2, x2, 15.5, fill="#555555", lw=0.3, layer="ELEV")
        k = x1 + 0.4
        while k < x2:
            d.line([(k, 12.0), (k, 15.2)], lw=0.3, layer="ELEV")
            k += 0.4
    else:
        d.rect(-3.0, 11.5, 0, 12.0, fill="#8c8c8c", lw=0.5, layer="ELEV")
        d.rect(-3.0, 12.0, -2.85, 15.5, fill="#555555", lw=0.3, layer="ELEV")
        d.rect(-3.0, 15.2, 0, 15.5, fill="#555555", lw=0.3, layer="ELEV")
        for zz, uu in ((0.5, -2.0), (1.0, -1.0)):
            pass
        d.poly([(-3.0, 0), (-3.0, 0.5), (-2.0, 0.5), (-2.0, 1.0), (-1.0, 1.0), (-1.0, 1.5), (0, 1.5), (0, 0)],
               lw=0.4, layer="ELEV")
        # railing on covered balcony
        d.rect(32.19, 12.0, 41.81, 15.5, fill="#ffffff", lw=0.5, layer="ELEV")
        k = 32.6
        while k < 41.8:
            d.line([(k, 12.0), (k, 15.5)], lw=0.3, layer="ELEV")
            k += 0.4
    # level markers
    for z, lab in ((0, "GL  ±0.00"), (1.5, "GF FFL  +0.45 m (1'-6\")"), (12.0, "FF FFL  +3.66 m (12'-0\")"),
                   (22.5, "TERRACE  +6.86 m (22'-6\")"), (26.0, "PARAPET  +7.92 m"), (31.5, "HEADROOM  +9.60 m")):
        d.level(-5.0, z, lab, h=0.5, side=-1)
    return d


# ================================================================ SECTION A-A  (cut x = 16.5, u = y)
def section():
    d = Dwg("section A-A")
    X = 16.5
    d.line([(-8, 0), (58, 0)], lw=1.4, layer="SECTION")
    lines = {}
    for floor in ("GF", "FF"):
        for o, c, a, b, t in WALLS[floor]:
            if o == "h" and a <= X <= b:
                lines.setdefault(floor, []).append((c, t))
    # foundations under GF wall lines
    for c, t in lines["GF"]:
        cc = m(c, "y")
        d.rect(cc - 2.25, -5.33, cc + 2.25, -5.0, hatch="..", fill="#eeeeee", lw=0.3, layer="SECTION")
        d.rect(cc - 2.0, -5.0, cc + 2.0, -4.0, fill=CONC, lw=0.5, layer="SECTION")
        d.rect(cc - 0.375, -4.0, cc + 0.375, -0.25, fill=CONC, lw=0.5, layer="SECTION")
        d.rect(cc - 0.375, -0.25, cc + 0.375, 1.0, fill="#4a4a4a", lw=0.5, layer="SECTION")
        d.rect(cc - t / 2, 1.0, cc + t / 2, 1.5, hatch="////", fill="#ffffff", lw=0.4, layer="SECTION")
    # earth fill + floor bed
    d.rect(0.75, 0.0, 49.25, 1.0, hatch="..", fill="#f3eee4", lw=0.2, layer="SECTION")
    d.rect(0.0, 1.0, 50.0, 1.5, fill="#c9c9c9", lw=0.3, layer="SECTION")
    # walls per floor with openings
    for floor in ("GF", "FF"):
        z0 = FFL[floor]
        ztop = z0 + 10.0
        for c, t in lines[floor]:
            cc = m(c, "y")
            ops = [(tag, a, b) for tag, o, cc2, a, b, sw, hg in OPEN[floor] if o == "h" and cc2 == c and a <= X <= b]
            if not ops:
                d.rect(cc - t / 2, z0, cc + t / 2, ztop, hatch="////", fill="#ffffff", lw=0.5, layer="SECTION")
                continue
            tag = ops[0][0]
            desc, wdt, h, sill, mat = TYPES[tag]
            zb, zt = z0 + sill, z0 + sill + h
            if sill > 0:
                d.rect(cc - t / 2, z0, cc + t / 2, zb, hatch="////", fill="#ffffff", lw=0.5, layer="SECTION")
                d.line([(cc - 0.05, zb), (cc - 0.05, zt)], lw=0.3, layer="SECTION")
                d.line([(cc + 0.05, zb), (cc + 0.05, zt)], lw=0.3, layer="SECTION")
            d.rect(cc - t / 2, zt, cc + t / 2, zt + 0.5, fill="#4a4a4a", lw=0.4, layer="SECTION")   # lintel
            if zt + 0.5 < ztop:
                d.rect(cc - t / 2, zt + 0.5, cc + t / 2, ztop, hatch="////", fill="#ffffff", lw=0.5, layer="SECTION")
            d.text((cc, zt - 0.6), tag, h=0.45, color="#0b4f8a", bold=True)
    # beams + slabs
    ff_lines = set(c for c, t in lines["GF"]) | set(c for c, t in lines["FF"])
    for c in ff_lines:
        cc = m(c, "y")
        d.rect(cc - 0.375, 10.5, cc + 0.375, 11.5, fill="#4a4a4a", lw=0.4, layer="SECTION")
    for c, t in lines["FF"]:
        cc = m(c, "y")
        d.rect(cc - 0.375, 21.0, cc + 0.375, 22.0, fill="#4a4a4a", lw=0.4, layer="SECTION")
    d.rect(-3.0, 11.5, 50.0, 12.0, fill="#4a4a4a", lw=0.5, layer="SECTION")
    d.rect(0.0, 22.0, 50.0, 22.5, fill="#4a4a4a", lw=0.5, layer="SECTION")
    d.rect(0.75, 22.5, 49.25, 22.85, fill="#c49a6c", lw=0.3, layer="SECTION")      # weathering course
    for u1 in (0.0, 49.25):
        d.rect(u1, 22.5, u1 + 0.75, 25.75, hatch="////", fill="#ffffff", lw=0.5, layer="SECTION")
        d.rect(u1 - 0.15, 25.75, u1 + 0.9, 26.0, fill="#4a4a4a", lw=0.3, layer="SECTION")
    # balcony railing, steps
    d.rect(-3.0, 12.0, -2.85, 15.5, fill="#555555", lw=0.3, layer="SECTION")
    d.line([(-3.0, 15.5), (0, 15.5)], lw=0.8, layer="SECTION")
    d.poly([(-3.0, 0), (-3.0, 0.5), (-2.0, 0.5), (-2.0, 1.0), (-1.0, 1.0), (-1.0, 1.5), (0, 1.5), (0, 0)],
           fill="#c9c9c9", lw=0.4, layer="SECTION")
    # solar beyond (profile)
    for y1 in (34.0, 42.0):
        d.line([(y1, 27.7), (y1 + 5.4, 26.5)], lw=1.6, color="#2f4f7f", layer="SECTION")
        d.line([(y1 + 0.6, 22.85), (y1 + 0.6, 27.6)], lw=0.4, layer="SECTION")
        d.line([(y1 + 4.8, 22.85), (y1 + 4.8, 26.6)], lw=0.4, layer="SECTION")
    # room names
    for u, z, s in ((9.0, 6.0, "LIVING"), (25.0, 6.0, "DINING"), (35.0, 8.5, "LOBBY"), (44.0, 6.0, "MASTER BED"),
                    (6.0, 17.0, "BEDROOM-4"), (15.0, 19.5, "LOBBY"), (25.0, 17.0, "FAMILY LOUNGE"), (35.0, 19.5, "LOBBY"),
                    (44.0, 17.0, "GUEST / STUDY")):
        d.text((u, z), s, h=0.6, bold=True)
    # levels
    for z, lab in ((0, "GL ±0.00"), (1.5, "GF FFL +0.45 m"), (12.0, "FF FFL +3.66 m"), (22.5, "TERRACE +6.86 m"),
                   (26.0, "PARAPET +7.92 m"), (-5.0, "FOUNDATION -1.52 m")):
        d.level(-6.0, z, lab, h=0.5)
    # vertical dims on right
    d.dim((50.0, 0.0), (50.0, 1.5), 3.0, "1'-6\"", ext=False, h=0.5)
    d.dim((50.0, 1.5), (50.0, 12.0), 3.0, "10'-6\" floor to floor", ext=False, h=0.5)
    d.dim((50.0, 12.0), (50.0, 22.5), 3.0, "10'-6\"", ext=False, h=0.5)
    d.dim((50.0, 22.5), (50.0, 26.0), 3.0, "3'-6\"", ext=False, h=0.5)
    d.dim((50.0, -5.0), (50.0, 0.0), 3.0, "5'-0\"", ext=False, h=0.5)
    d.dim((50.0, 1.5), (50.0, 11.5), 5.2, "10'-0\" clear", ext=False, h=0.5)
    # leaders / spec notes
    notes = [
        ((47.0, 26.5), (56.0, 30.0), "Solar PV on raised MS frame (beyond)"),
        ((49.6, 25.9), (56.0, 28.0), "RCC coping over 230 parapet, 1050 high"),
        ((40.0, 22.7), (56.0, 24.6), "Weathering course + heat-reflective (high-SRI) tiles"),
        ((44.0, 22.25), (56.0, 22.8), "125-150 thk RCC roof slab (M20)"),
        ((49.6, 18.0), (56.0, 18.5), "230 thk AAC block / brick wall, plastered"),
        ((38.0, 10.9), (56.0, 12.2), "RCC beam 230 x 300 under slab"),
        ((49.6, 0.5), (56.0, 3.0), "Plinth beam 230 x 375 + DPC 40 thk"),
        ((25.0, 0.5), (56.0, 0.9), "Rammed earth fill + 100 PCC 1:4:8 + flooring"),
        ((50.1, -2.0), (56.0, -1.5), "RCC pedestal / masonry footing wall"),
        ((51.5, -4.5), (56.0, -3.8), "RCC footing on 75 PCC bed (as per soil test)"),
    ]
    for p, q, s in notes:
        d.leader(p, q, s, h=0.5)
    return d


# ================================================================ SITE PLAN (site coords 0..40, 0..60)
def site_plan():
    d = Dwg("site plan")
    ox, oy = OFF
    # road
    d.rect(-6, -14, 46, -2.5, fill="#d9d9d9", lw=0.4, layer="SITE")
    d.line([(-6, -8.25), (46, -8.25)], lw=0.6, ls="dashed", color="#ffffff", layer="SITE")
    d.rect(-6, -2.5, 46, 0, fill="#efefef", lw=0.3, layer="SITE")
    d.text((20, -11.3), "30'-0\" (9.0 m) WIDE ROAD  (assumed)", h=0.9, bold=True)
    d.text((32, -1.25), "footpath", h=0.5)
    # compound wall with gates
    cw = 0.75
    d.rect(0, 0 - 0, cw, 60, fill="#bdbdbd", lw=0.3, layer="SITE")
    d.rect(40 - cw, 0, 40, 60, fill="#bdbdbd", lw=0.3, layer="SITE")
    d.rect(0, 60 - cw, 40, 60, fill="#bdbdbd", lw=0.3, layer="SITE")
    for x1, x2 in ((0, 2.0), (14.0, 15.0), (18.5, 40)):
        d.rect(x1, 0, x2, cw, fill="#bdbdbd", lw=0.3, layer="SITE")
    d.text((8.0, -0.9), "12' sliding gate", h=0.5)
    d.text((16.75, -0.9), "3'6\" gate", h=0.45)
    d.rect(0, 0, 40, 60, lw=1.0, color="#b00000", ls="center", layer="SITE")
    # permeable driveway
    d.rect(2.0, 0.75, 14.0, 6.0, fill="#e8e2d6", lw=0.3, layer="SITE")
    d.text((8.0, 3.4), "permeable\npaver drive", h=0.5)
    # building footprint (roof plan)
    d.rect(ox, oy, ox + W, oy + D, fill="#f6ead6", lw=1.2, layer="WALLS")
    d.rect(ox + 0.75, oy + 0.75, ox + W - 0.75, oy + D - 0.75, lw=0.4, layer="WALLS")
    d.rect(ox + 0, oy + 18, ox + 12, oy + 32, hatch="////", fill="#e8dcc6", lw=0.6, layer="WALLS")
    d.rect(ox + 2, oy + 19, ox + 8, oy + 25, fill="#ffffff", lw=0.5, layer="SERVICES")
    d.text((ox + 5, oy + 22), "OHT\n2000 L", h=0.5)
    d.text((ox + 6, oy + 28.5), "STAIR HEADROOM\n(roof +9.60 m)", h=0.5)
    for r0 in (34.0, 42.0):
        for k in range(6):
            x1 = ox + 14 + k * 3.33
            d.rect(x1 + 0.05, oy + r0, x1 + 3.28, oy + r0 + 5.4, fill="#2f4f7f", lw=0.3, layer="SERVICES")
    d.text((ox + 24, oy + 32.6), "SOLAR PV ~5.4 kWp (12 x 450 Wp), tilt 13° facing S", h=0.5)
    d.text((ox + 24, oy + 10.0), "ROOF / TERRACE  +6.86 m", h=0.8, bold=True)
    d.text((ox + 24, oy + 8.4), "Plinth / footprint 36'-0\" x 50'-0\" = 1,800 sq ft", h=0.6)
    d.text((ox + 24, oy + 15.0), "Terrace: heat-reflective tiles, slope 1:100 to RWPs", h=0.5)
    x1, y1, x2, y2 = BALCONY
    d.rect(ox + x1, oy + y1, ox + x2, oy + y2, lw=0.5, ls="hidden", layer="WALLS")
    # rain-water pipes at corners
    for (px, py) in ((ox + 0.6, oy + 0.6), (ox + W - 0.6, oy + 0.6), (ox + 0.6, oy + D - 0.6), (ox + W - 0.6, oy + D - 0.6)):
        d.circle((px, py), 0.35, fill="#1f77b4", lw=0.3, layer="SERVICES")
    d.text((ox + W - 2.6, oy + 1.6), "RWP", h=0.45, color="#1f77b4")
    # RWH, sump, tree
    d.circle((22.5, 3.2), 1.6, fill="#cfe3f5", lw=0.5, layer="SERVICES")
    d.text((22.5, 3.2), "RWH\nwell", h=0.42)
    d.rect(19.6, 1.2, 20.8, 2.4, fill="#cfe3f5", lw=0.4, layer="SERVICES")
    d.rect(27.5, 1.2, 38.0, 4.8, fill="#cfe3f5", lw=0.5, layer="SERVICES")
    d.text((32.75, 3.0), "UG SUMP ~6,000 L\n(10'x3'6\"x6' deep)", h=0.42)
    d.circle((25.4, 3.2), 1.0, fill="#cde8c5", lw=0.4, layer="SITE")
    d.text((25.4, 3.2), "tree", h=0.35)
    # IC chambers & sewer
    for y in (38.0, 52.0, 58.0):
        d.rect(38.3, y - 0.6, 39.5, y + 0.6, lw=0.4, layer="SERVICES")
    d.line([(38.9, 58.0), (38.9, 5.0), (38.9, -6.0)], lw=0.6, ls="dashed", color="#8c564b", layer="SERVICES")
    d.text((39.3, 30.0), "IC", h=0.45)
    d.text((44.0, -6.0), "to BWSSB\nUGD manhole", h=0.45)
    # dims
    d.dim((0, 60), (40, 60), 2.2, "40'-0\" (12.19 m) SITE WIDTH", ext=False)
    d.dim((40, 0), (40, 60), 3.8, "60'-0\" (18.29 m) SITE DEPTH", ext=False)
    d.dim((0, 60), (2, 60), 0.9, "2'", ext=False, h=0.5)
    d.dim((38, 60), (40, 60), 0.9, "2'", ext=False, h=0.5)
    d.dim((0, 0), (0, 6), -2.0, "6' front", ext=False, h=0.5)
    d.dim((0, 56), (0, 60), -2.0, "4' rear", ext=False, h=0.5)
    d.dim((0, 6), (0, 56), -2.0, "50'-0\" building", ext=False, h=0.5)
    d.dim((2, 56.4), (38, 56.4), 1.6, "36'-0\" building", ext=False, h=0.5)
    north(d, 47.0, 52.0)
    d.text((47.0, 47.8), "(road faces N)", h=0.45)
    return d


# ================================================================ SERVICES OVERLAY (on GF plan, building coords)
def services_plan():
    d = plan("GF", services=True)
    blue, brown, red, orange, green = "#1f77b4", "#8c564b", "#d62728", "#ff7f0e", "#2ca02c"
    # site-level items in building coords (site minus OFF)
    sx, sy = -OFF[0], -OFF[1]
    d.rect(27.5 + sx, 1.2 + sy, 38.0 + sx, 4.8 + sy, fill="#cfe3f5", lw=0.5, layer="SERVICES")
    d.text((32.75 + sx, 3.0 + sy), "SUMP", h=0.5)
    d.circle((22.5 + sx, 3.2 + sy), 1.6, fill="#cfe3f5", lw=0.5, layer="SERVICES")
    d.text((22.5 + sx, 3.2 + sy), "RWH", h=0.45)
    # water supply: BWSSB main -> meter -> sump -> pump -> OHT (rising main up stair shaft)
    d.line([(32.0, -9.0), (32.0, -3.4)], lw=1.0, color=blue, layer="SERVICES")
    d.rect(31.4, -8.2, 32.6, -7.4, fill=blue, lw=0.3, color=blue, layer="SERVICES")
    d.text((33.0, -7.8), "BWSSB water meter", h=0.45, ha="left", color=blue)
    d.line([(28.0, -3.0), (28.0, 0.6), (37.0, 0.6), (37.0, 30.0)], lw=0.9, color=blue, ls="dashed", layer="SERVICES")
    d.circle((28.0, -3.0), 0.45, fill="#ffffff", color=blue, lw=0.6, layer="SERVICES")
    d.text((27.4, -3.0), "P", h=0.45, ha="right", color=blue)
    d.text((38.2, 16.0), "rising main (side passage)\nto OHT via stair shaft", h=0.42, ha="left", color=blue)
    d.line([(37.0, 30.0), (37.0, 33.5)], lw=0.9, color=blue, ls="dashed", layer="SERVICES")
    d.line([(0.3, 19.0), (0.3, 31.0)], lw=1.0, color=blue, layer="SERVICES")
    d.text((1.0, 30.4), "down-take from OHT", h=0.4, ha="left", color=blue)
    for (x, y) in ((1.0, 33.0), (34.0, 30.5), (33.0, 43.0), (33.5, 37.0)):
        d.circle((x, y), 0.3, fill=blue, color=blue, lw=0.3, layer="SERVICES")
    # drainage: toilets / kitchen -> gully / IC -> UGD
    for path in ([(6.4, 33.6), (6.4, 36.5), (-1.0, 36.5)], [(33.4, 47.8), (37.0 + 0.9, 47.8)],
                 [(34.3, 24.1), (37.9, 24.1)], [(33.85, 40.0), (37.9, 40.0)]):
        d.line(path, lw=0.9, color=brown, layer="SERVICES")
    d.line([(-1.0, 36.5), (-1.0, 51.6), (37.9, 51.6), (37.9, -12.0)], lw=0.9, color=brown, ls="dashed", layer="SERVICES")
    for (x, y) in ((-1.0, 36.5), (-1.0, 51.6), (37.9, 51.6), (37.9, 47.8), (37.9, 40.0), (37.9, 24.1), (37.9, -5.0)):
        d.rect(x - 0.55, y - 0.55, x + 0.55, y + 0.55, fill="#ffffff", color=brown, lw=0.6, layer="SERVICES")
    d.text((37.3, -11.0), "to BWSSB UGD", h=0.45, ha="right", color=brown)
    # rain water: RWPs -> filter -> recharge well / sump
    for (x, y) in ((0.6, 0.6), (35.4, 0.6), (0.6, 49.4), (35.4, 49.4)):
        d.circle((x, y), 0.4, fill=green, color=green, lw=0.3, layer="SERVICES")
    d.line([(35.4, 0.6), (35.4, -1.2), (21.0, -1.2), (21.0, -3.0)], lw=0.9, color=green, layer="SERVICES")
    d.line([(0.6, 0.6), (0.6, -1.2), (14.0, -1.2)], lw=0.9, color=green, layer="SERVICES")
    d.line([(0.6, 49.4), (-1.5, 49.4), (-1.5, -1.2), (0.6, -1.2)], lw=0.9, color=green, ls="dashed", layer="SERVICES")
    d.line([(35.4, 49.4), (36.8, 49.4), (36.8, 46.0)], lw=0.9, color=green, ls="dashed", layer="SERVICES")
    d.text((10.0, -2.2), "RWP lines → filter → recharge well / sump", h=0.42, color=green)
    # electrical
    d.rect(-1.9, -5.6, -0.4, -4.6, fill=red, color=red, lw=0.3, layer="SERVICES")
    d.text((-0.1, -5.1), "BESCOM meter + MCB (at gate)", h=0.42, ha="left", color=red)
    d.rect(10.3, 18.6, 11.4, 19.6, fill=red, color=red, lw=0.3, layer="SERVICES")
    d.text((10.85, 20.3), "DB", h=0.42, color=red)
    d.rect(8.4, 13.5, 11.2, 14.5, fill=orange, color=orange, lw=0.3, layer="SERVICES")
    d.text((9.8, 15.2), "EV charger 7 kW", h=0.42, color=orange)
    d.rect(1.0, 13.5, 3.0, 15.5, fill="#ffffff", color=orange, lw=0.6, layer="SERVICES")
    d.text((2.0, 14.5), "INV", h=0.4, color=orange)
    d.text((2.0, 12.7), "solar inverter\n+ battery", h=0.38, color=orange)
    for (x, y) in ((-1.0, -4.0), (-1.0, -2.5)):
        d.circle((x, y), 0.35, fill="#ffffff", color=red, lw=0.6, layer="SERVICES")
    d.text((-1.6, -3.25), "earth pits (2)", h=0.4, ha="right", color=red)
    # fire & safety
    for (x, y, s) in ((26.0, 30.5, "FE"), (1.5, 21.0, "FE"), (11.0, 3.0, "FE")):
        d.poly([(x, y + 0.6), (x - 0.55, y - 0.4), (x + 0.55, y - 0.4)], fill=red, color=red, lw=0.3, layer="SERVICES")
        d.text((x, y - 1.0), s, h=0.4, color=red)
    for (x, y) in ((28.0, 12.0), (16.0, 28.0), (6.0, 46.5), (20.0, 46.5), (11.0, 36.5)):
        d.circle((x, y), 0.35, fill="#ffffff", color=red, lw=0.6, layer="SERVICES")
        d.circle((x, y), 0.1, fill=red, color=red, lw=0.2, layer="SERVICES")
    d.text((30.0, 23.8), "LPG leak\ndetector", h=0.38, color=red)
    north(d, 43.5, -9.5)
    d.rect(-2, -6, 38, 54, lw=0.6, color="#b00000", ls="center", layer="SITE")
    return d
