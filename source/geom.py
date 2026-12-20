"""Building data for RVCE CV236AI B3-I2: 40'x60' site, 1800 sq ft plinth, G+1 residence.
All units in feet. Building-local coords: x 0..36 (width), y 0..50 (depth), y=0 = front (road side).
"""
W, D = 36.0, 50.0           # outer face of building
SITE_W, SITE_D = 40.0, 60.0
OFF = (2.0, 6.0)            # building origin inside site (side setback 2', front setback 6')
EXT, INT = 0.75, 0.375      # 9" and 4.5" walls

FFL = {"GF": 1.5, "FF": 12.0}
FLOOR_H = 10.5
SLAB = 0.5
ROOF_TOP = 22.5
PARAPET_TOP = 26.0


def m(v, axis):
    """map grid value to wall-centreline value (outer faces sit on grid 0 / W / D)."""
    lim = W if axis == "x" else D
    if abs(v) < 1e-9:
        return EXT / 2
    if abs(v - lim) < 1e-9:
        return lim - EXT / 2
    return v


def is_ext(v, axis):
    lim = W if axis == "x" else D
    return abs(v) < 1e-9 or abs(v - lim) < 1e-9


# walls: (orient, const, start, end, thickness)  orient 'h' => horizontal line y=const
WALLS = {
    "GF": [
        ("v", 0, 18, 50, EXT), ("h", 50, 0, 36, EXT), ("v", 36, 0, 50, EXT), ("h", 0, 12, 36, EXT),
        ("v", 12, 0, 18, EXT), ("h", 18, 0, 12, EXT),            # parking enclosure walls
        ("h", 18, 12, 36, INT), ("v", 24, 18, 32, INT), ("v", 12, 18, 32, INT),
        ("h", 32, 0, 36, INT), ("v", 8, 32, 38, INT), ("h", 38, 0, 28, INT),
        ("v", 12, 38, 50, INT), ("v", 20, 32, 38, INT), ("v", 28, 32, 50, INT), ("h", 42, 28, 36, INT),
    ],
    "FF": [
        ("v", 0, 0, 50, EXT), ("h", 50, 0, 36, EXT), ("v", 36, 0, 32, EXT), ("v", 36, 42, 50, EXT),
        ("h", 0, 0, 36, EXT),
        ("h", 12, 0, 28, INT), ("v", 12, 0, 12, INT), ("v", 8, 12, 18, INT), ("v", 20, 12, 18, INT),
        ("v", 28, 0, 18, INT), ("h", 8, 28, 36, INT), ("h", 18, 0, 36, INT), ("v", 12, 18, 32, INT),
        ("h", 32, 0, 36, INT), ("v", 8, 32, 38, INT), ("h", 38, 0, 28, INT),
        ("v", 12, 38, 50, INT), ("v", 20, 32, 38, INT), ("v", 28, 32, 50, INT), ("h", 42, 28, 36, INT),
    ],
}

# opening types: (description, width ft, height ft, sill ft, material)
TYPES = {
    "D1": ("Main entrance door, panelled", 3.5, 7.0, 0.0, "Seasoned teak wood frame & panelled shutter"),
    "D":  ("Internal door", 3.0, 7.0, 0.0, "Sal wood frame, 35 mm flush shutter"),
    "D2": ("Toilet / pooja / store door", 2.5, 7.0, 0.0, "WPC frame & shutter (water-proof)"),
    "D3": ("External utility / service door", 3.0, 7.0, 0.0, "Pressed steel frame, FRP/steel shutter"),
    "SD1": ("Sliding glazed door to balcony", 6.0, 7.0, 0.0, "UPVC 2-track sliding, 6 mm toughened glass"),
    "SD2": ("Sliding glazed door to covered balcony", 5.0, 7.0, 0.0, "UPVC 2-track sliding, 6 mm toughened glass"),
    "W1": ("Window, large", 6.0, 4.0, 3.0, "UPVC 3-track sliding + MS grill + mosquito mesh"),
    "W2": ("Window, kitchen/study", 5.0, 3.5, 3.5, "UPVC 2-track sliding + MS grill"),
    "W3": ("Staircase window", 4.0, 4.0, 3.0, "UPVC casement + MS grill"),
    "W4": ("Window, bedroom", 5.0, 4.0, 3.0, "UPVC 3-track sliding + MS grill + mosquito mesh"),
    "V":  ("Ventilator (toilet)", 2.0, 1.5, 5.5, "UPVC louvered, frosted glass, exhaust fan provision"),
    "O1": ("Opening without shutter (arch/lintel)", None, 7.0, 0.0, "RCC lintel over"),
}

# openings: (tag, orient, const, a, b, swing_side(+1/-1/0), hinge 'a'/'b')
OPEN = {
    "GF": [
        ("D1", "h", 0, 15, 18.5, +1, "a"),
        ("W1", "h", 0, 23, 29, 0, "a"),
        ("W1", "v", 36, 5, 11, 0, "a"),
        ("D", "h", 18, 1.5, 4.5, -1, "a"),          # parking -> stair hall (opens out)
        ("O1", "h", 18, 14, 22, 0, "a"),          # living -> dining
        ("D", "v", 24, 24, 27, +1, "b"),          # dining -> kitchen
        ("W2", "v", 36, 21.5, 26.5, 0, "a"),
        ("O1", "v", 12, 19, 23, 0, "a"),          # stair hall -> dining
        ("W3", "v", 0, 23, 27, 0, "a"),
        ("O1", "h", 32, 13, 18, 0, "a"),          # dining -> lobby
        ("D", "h", 32, 30, 33, +1, "a"),          # kitchen -> utility
        ("D3", "v", 36, 35, 38, -1, "b"),         # utility -> side passage
        ("D2", "h", 38, 2, 4.5, -1, "a"),         # bed1 -> toilet1
        ("V", "v", 0, 34, 36, 0, "a"),
        ("D", "h", 38, 8.5, 11.5, +1, "b"),       # lobby -> bed1
        ("D", "h", 38, 14, 17, +1, "a"),          # lobby -> master
        ("D2", "v", 20, 34, 36.5, +1, "a"),       # lobby -> pooja
        ("D2", "v", 28, 44, 46.5, +1, "a"),       # master -> toilet2
        ("V", "v", 36, 46, 48, 0, "a"),
        ("W4", "v", 0, 42, 47, 0, "a"),
        ("W4", "h", 50, 4, 9, 0, "a"),
        ("W1", "h", 50, 16, 22, 0, "a"),
    ],
    "FF": [
        ("W4", "h", 0, 3, 8, 0, "a"),
        ("SD1", "h", 0, 16, 22, 0, "a"),
        ("V", "h", 0, 31, 33, 0, "a"),
        ("W4", "v", 0, 3, 8, 0, "a"),
        ("V", "v", 0, 14, 16, 0, "a"),
        ("W3", "v", 0, 23, 27, 0, "a"),
        ("W4", "v", 0, 42, 47, 0, "a"),
        ("V", "v", 0, 34, 36, 0, "a"),
        ("W2", "v", 36, 10.5, 15.5, 0, "a"),
        ("W1", "v", 36, 22, 28, 0, "a"),
        ("V", "v", 36, 46, 48, 0, "a"),
        ("W4", "h", 50, 4, 9, 0, "a"),
        ("W1", "h", 50, 16, 22, 0, "a"),
        ("D2", "h", 12, 2, 4.5, +1, "a"),         # bed3 -> toilet3
        ("D", "h", 12, 8.5, 11.5, -1, "b"),       # lobby -> bed3
        ("D", "h", 12, 14, 17, -1, "a"),          # lobby -> bed4
        ("D2", "v", 20, 13.5, 16, +1, "a"),       # lobby -> linen
        ("D2", "v", 28, 2, 4.5, +1, "a"),         # bed4 -> toilet4
        ("D", "v", 28, 8.5, 11.5, +1, "b"),       # bed4 -> study
        ("O1", "h", 18, 8.5, 11.5, 0, "a"),       # stair -> lobby
        ("O1", "h", 18, 13, 19, 0, "a"),          # lobby -> lounge
        ("O1", "h", 32, 13, 18, 0, "a"),          # lounge -> lobby
        ("SD2", "h", 32, 29.5, 34.5, 0, "a"),     # lounge -> covered balcony
        ("D2", "h", 38, 2, 4.5, -1, "a"),
        ("D", "h", 38, 8.5, 11.5, +1, "b"),
        ("D", "h", 38, 14, 17, +1, "a"),
        ("D2", "v", 20, 34, 36.5, +1, "a"),
        ("D2", "v", 28, 44, 46.5, +1, "a"),
    ],
}

# rooms: (name, x1, y1, x2, y2)  grid coords
ROOMS = {
    "GF": [
        ("CAR PARKING", 0, 0, 12, 18), ("LIVING", 12, 0, 36, 18), ("STAIR HALL", 0, 18, 12, 32),
        ("DINING", 12, 18, 24, 32), ("KITCHEN", 24, 18, 36, 32), ("TOILET-1", 0, 32, 8, 38),
        ("LOBBY", 8, 32, 20, 38), ("POOJA", 20, 32, 28, 38), ("UTILITY", 28, 32, 36, 42),
        ("BEDROOM-1", 0, 38, 12, 50), ("MASTER BED", 12, 38, 28, 50), ("TOILET-2", 28, 42, 36, 50),
    ],
    "FF": [
        ("BEDROOM-3", 0, 0, 12, 12), ("BEDROOM-4", 12, 0, 28, 12), ("TOILET-4", 28, 0, 36, 8),
        ("STUDY", 28, 8, 36, 18), ("TOILET-3", 0, 12, 8, 18), ("LOBBY", 8, 12, 20, 18),
        ("LINEN", 20, 12, 28, 18), ("STAIR", 0, 18, 12, 32), ("FAMILY LOUNGE", 12, 18, 36, 32),
        ("TOILET-5", 0, 32, 8, 38), ("LOBBY", 8, 32, 20, 38), ("STORE", 20, 32, 28, 38),
        ("BALCONY", 28, 32, 36, 42), ("BEDROOM-5", 0, 38, 12, 50),
        ("GUEST / STUDY", 12, 38, 28, 50), ("TOILET-6", 28, 42, 36, 50),
    ],
}

BALCONY = (14.0, -3.0, 24.0, 0.0)   # FF cantilever balcony over front setback
COLUMNS_GF = [(0.375, 0.5), (0.375, 9.0)]  # free-standing parking columns (centre)


def wall_t(floor, orient, const, s):
    for o, c, a, b, t in WALLS[floor]:
        if o == orient and abs(c - const) < 1e-6 and a - 1e-6 <= s <= b + 1e-6:
            return t
    return 0.0


def clear_size(floor, x1, y1, x2, y2):
    xm, ym = (x1 + x2) / 2, (y1 + y2) / 2
    w = m(x2, "x") - m(x1, "x") - wall_t(floor, "v", x1, ym) / 2 - wall_t(floor, "v", x2, ym) / 2
    d = m(y2, "y") - m(y1, "y") - wall_t(floor, "h", y1, xm) / 2 - wall_t(floor, "h", y2, xm) / 2
    return w, d


def fmt(v):
    neg = v < 0
    v = abs(v)
    inches = round(v * 12)
    f, i = divmod(inches, 12)
    s = f"{f}'-{i}\""
    return "-" + s if neg else s
