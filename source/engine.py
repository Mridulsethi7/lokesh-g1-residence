"""Tiny drawing engine: record primitives once (in feet), render to matplotlib and to ezdxf."""
import math
from matplotlib.patches import Polygon as MPoly, Arc as MArc, Circle as MCircle
from ezdxf.enums import TextEntityAlignment

LS_MPL = {"-": "-", "dashed": (0, (6, 3)), "hidden": (0, (3, 2)), "center": (0, (10, 3, 2, 3))}
LS_DXF = {"-": "CONTINUOUS", "dashed": "DASHED", "hidden": "HIDDEN", "center": "CENTER"}


def hex2rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class Dwg:
    def __init__(self, name):
        self.name = name
        self.items = []

    def line(self, pts, lw=0.5, color="#000000", ls="-", layer="LINES"):
        self.items.append(("line", [tuple(p) for p in pts], dict(lw=lw, color=color, ls=ls, layer=layer)))

    def rect(self, x1, y1, x2, y2, **kw):
        self.poly([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], **kw)

    def poly(self, pts, fill=None, hatch=None, lw=0.5, color="#000000", ls="-", layer="LINES", hatch_scale=1.0):
        self.items.append(("poly", [tuple(p) for p in pts],
                           dict(fill=fill, hatch=hatch, lw=lw, color=color, ls=ls, layer=layer, hs=hatch_scale)))

    def circle(self, c, r, fill=None, lw=0.5, color="#000000", ls="-", layer="LINES"):
        self.items.append(("circle", (tuple(c), r), dict(fill=fill, lw=lw, color=color, ls=ls, layer=layer)))

    def arc(self, c, r, a1, a2, lw=0.35, color="#000000", ls="-", layer="OPENINGS"):
        self.items.append(("arc", (tuple(c), r, a1, a2), dict(lw=lw, color=color, ls=ls, layer=layer)))

    def text(self, p, s, h=0.7, ha="center", va="center", rot=0, color="#000000", bold=False, layer="TEXT"):
        self.items.append(("text", (tuple(p), s), dict(h=h, ha=ha, va=va, rot=rot, color=color, bold=bold, layer=layer)))

    # ---- helpers -------------------------------------------------------
    def dim(self, p1, p2, off, text, h=0.62, layer="DIMS", ext=True):
        """aligned horizontal / vertical dimension. off = perpendicular offset of dim line from p1/p2 base."""
        (x1, y1), (x2, y2) = p1, p2
        horiz = abs(y2 - y1) < 1e-9
        if horiz:
            yd = y1 + off
            if ext:
                s = 1 if off > 0 else -1
                self.line([(x1, y1 + 0.3 * s), (x1, yd + 0.4 * s)], lw=0.25, layer=layer)
                self.line([(x2, y2 + 0.3 * s), (x2, yd + 0.4 * s)], lw=0.25, layer=layer)
            self.line([(x1 - 0.3, yd), (x2 + 0.3, yd)], lw=0.3, layer=layer)
            for x in (x1, x2):
                self.line([(x - 0.3, yd - 0.3), (x + 0.3, yd + 0.3)], lw=0.6, layer=layer)
            self.text(((x1 + x2) / 2, yd + 0.25), text, h=h, va="bottom", layer=layer)
        else:
            xd = x1 + off
            if ext:
                s = 1 if off > 0 else -1
                self.line([(x1 + 0.3 * s, y1), (xd + 0.4 * s, y1)], lw=0.25, layer=layer)
                self.line([(x2 + 0.3 * s, y2), (xd + 0.4 * s, y2)], lw=0.25, layer=layer)
            self.line([(xd, y1 - 0.3), (xd, y2 + 0.3)], lw=0.3, layer=layer)
            for y in (y1, y2):
                self.line([(xd - 0.3, y - 0.3), (xd + 0.3, y + 0.3)], lw=0.6, layer=layer)
            self.text((xd - 0.25, (y1 + y2) / 2), text, h=h, rot=90, va="bottom", layer=layer)

    def level(self, x, z, label, h=0.6, side=-1):
        """level marker (triangle + text) at x, height z"""
        s = 0.5
        self.poly([(x, z), (x - s, z + s), (x + s, z + s)], fill="#000000", lw=0.3, layer="DIMS")
        self.line([(x - 1.2, z), (x + 1.2, z)], lw=0.3, layer="DIMS")
        self.text((x + side * 1.0, z + 0.9), label, h=h, ha="right" if side < 0 else "left", va="bottom", layer="DIMS")

    def leader(self, p_from, p_text, s, h=0.55, ha="left"):
        self.line([p_from, p_text], lw=0.25, layer="TEXT")
        self.circle(p_from, 0.12, fill="#000000", lw=0.2, layer="TEXT")
        self.text((p_text[0] + (0.3 if ha == "left" else -0.3), p_text[1]), s, h=h, ha=ha, layer="TEXT")


# ---------------------------------------------------------------- matplotlib
def render_mpl(ax, dwg, scale):
    ppf = 12.0 / scale * 72.0           # points per real foot on paper
    for kind, g, a in dwg.items:
        if kind == "line":
            xs, ys = zip(*g)
            ax.plot(xs, ys, color=a["color"], lw=a["lw"], ls=LS_MPL[a["ls"]], solid_capstyle="butt")
        elif kind == "poly":
            p = MPoly(g, closed=True, facecolor=a["fill"] if a["fill"] else "none",
                      edgecolor=a["color"], lw=a["lw"], ls=LS_MPL[a["ls"]],
                      hatch=a["hatch"])
            ax.add_patch(p)
        elif kind == "circle":
            (c, r) = g
            ax.add_patch(MCircle(c, r, facecolor=a["fill"] if a["fill"] else "none", edgecolor=a["color"],
                                 lw=a["lw"], ls=LS_MPL[a["ls"]]))
        elif kind == "arc":
            c, r, a1, a2 = g
            ax.add_patch(MArc(c, 2 * r, 2 * r, theta1=a1, theta2=a2, color=a["color"], lw=a["lw"],
                              ls=LS_MPL[a["ls"]]))
        elif kind == "text":
            p, s = g
            ax.text(p[0], p[1], s, fontsize=a["h"] * ppf, ha=a["ha"], va=a["va"], rotation=a["rot"],
                    color=a["color"], fontweight="bold" if a["bold"] else "normal", family="DejaVu Sans",
                    rotation_mode="anchor", linespacing=1.15)


# ---------------------------------------------------------------- DXF
LAYERS = {"WALLS": 7, "OPENINGS": 4, "TEXT": 7, "DIMS": 3, "LINES": 7, "SITE": 1, "HATCH": 8,
          "FIXTURES": 5, "SERVICES": 6, "SECTION": 1, "ELEV": 7, "GRID": 8}

ALIGN = {("left", "bottom"): TextEntityAlignment.BOTTOM_LEFT, ("center", "bottom"): TextEntityAlignment.BOTTOM_CENTER,
         ("right", "bottom"): TextEntityAlignment.BOTTOM_RIGHT, ("left", "center"): TextEntityAlignment.MIDDLE_LEFT,
         ("center", "center"): TextEntityAlignment.MIDDLE_CENTER, ("right", "center"): TextEntityAlignment.MIDDLE_RIGHT,
         ("left", "top"): TextEntityAlignment.TOP_LEFT, ("center", "top"): TextEntityAlignment.TOP_CENTER,
         ("right", "top"): TextEntityAlignment.TOP_RIGHT}


def setup_dxf(doc):
    for n, c in LAYERS.items():
        if n not in doc.layers:
            doc.layers.add(n, color=c)
    doc.header["$INSUNITS"] = 2      # feet
    doc.header["$LTSCALE"] = 1.0


def render_dxf(msp, dwg, off=(0, 0)):
    ox, oy = off
    T = lambda p: (p[0] + ox, p[1] + oy)
    for kind, g, a in dwg.items:
        attrs = {"layer": a["layer"], "linetype": LS_DXF[a.get("ls", "-")]}
        if kind == "line":
            msp.add_lwpolyline([T(p) for p in g], dxfattribs=attrs)
        elif kind == "poly":
            pts = [T(p) for p in g]
            if a["fill"] or a["hatch"]:
                h = msp.add_hatch(dxfattribs={"layer": "HATCH" if a["layer"] != "WALLS" else "WALLS"})
                if a["fill"] and not a["hatch"]:
                    h.set_solid_fill(rgb=hex2rgb(a["fill"]))
                else:
                    pat = {"////": "ANSI31", "\\\\\\\\": "ANSI31", "xx": "ANSI37", "..": "AR-SAND",
                           "...": "AR-SAND", "oo": "GRAVEL", "++": "ANSI37", "--": "AR-RROOF"}.get(a["hatch"], "ANSI31")
                    h.set_pattern_fill(pat, scale=0.5 * a["hs"] if pat.startswith("ANSI") else 0.05 * a["hs"], color=8)
                h.paths.add_polyline_path(pts, is_closed=True)
            msp.add_lwpolyline(pts, close=True, dxfattribs=attrs)
        elif kind == "circle":
            c, r = g
            msp.add_circle(T(c), r, dxfattribs=attrs)
        elif kind == "arc":
            c, r, a1, a2 = g
            msp.add_arc(T(c), r, a1, a2, dxfattribs=attrs)
        elif kind == "text":
            p, s = g
            lines = s.split("\n")
            n = len(lines)
            h = a["h"]
            step = h * 1.45
            rot = a["rot"]
            # stack lines perpendicular to text direction
            ux, uy = -math.sin(math.radians(rot)), math.cos(math.radians(rot))
            if a["va"] == "center":
                base = (n - 1) / 2 * step
            elif a["va"] == "bottom":
                base = (n - 1) * step
            else:
                base = 0
            for i, ln in enumerate(lines):
                d = base - i * step
                q = (p[0] + ux * d, p[1] + uy * d)
                t = msp.add_text(ln, height=h, rotation=rot, dxfattribs={"layer": a["layer"], "style": "Standard"})
                t.set_placement(T(q), align=ALIGN[(a["ha"], a["va"] if n == 1 else "center")])
