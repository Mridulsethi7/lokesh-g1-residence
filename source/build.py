import os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
import ezdxf
from engine import render_mpl, render_dxf, setup_dxf, Dwg
import drawings as dr
from geom import *

OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/out"
os.makedirs(OUT, exist_ok=True)
PW, PH = 16.535, 11.693          # A3 landscape, inches
SCALE = 100
IPF = 12.0 / SCALE               # paper inches per real foot
NSHEETS = 6
FS = 7.0                         # base font size for panels

# ---------------------------------------------------------------- data tables
def room_rows(floor):
    rows, tot = [], 0
    for name, x1, y1, x2, y2 in ROOMS[floor]:
        w, d = clear_size(floor, x1, y1, x2, y2)
        a = w * d
        tot += a
        rows.append([name.title() if not name.startswith("GUEST") else "Guest / Study", f"{fmt(w)} x {fmt(d)}",
                     f"{a:,.0f}", f"{a * 0.092903:.1f}"])
    rows.append(["Total carpet (clear) area", "", f"{tot:,.0f}", f"{tot * 0.092903:.1f}"])
    return rows


def opening_rows():
    cnt = {k: {"GF": 0, "FF": 0} for k in TYPES}
    for f in ("GF", "FF"):
        for o in OPEN[f]:
            cnt[o[0]][f] += 1
    rows = []
    for k, (desc, w, h, sill, mat) in TYPES.items():
        if k == "O1":
            wtxt = "3'-0\" to 8'-0\""
            wmm = "915-2440"
        else:
            wtxt = fmt(w)
            wmm = f"{round(w * 304.8 / 5) * 5:.0f}"
        rows.append([k, desc, f"{wtxt} x {fmt(h)}", f"{wmm} x {round(h * 304.8 / 5) * 5:.0f}",
                     fmt(sill) if sill else "-", mat, str(cnt[k]["GF"]), str(cnt[k]["FF"]),
                     str(cnt[k]["GF"] + cnt[k]["FF"])])
    return rows


# ---------------------------------------------------------------- sheet helpers
def new_sheet(num, title, scale_txt):
    fig = plt.figure(figsize=(PW, PH))
    fig.patch.set_facecolor("white")
    add = lambda r: fig.add_artist(r)
    L, B, R, T = 0.6, 0.35, PW - 0.35, PH - 0.35
    add(Rectangle((L / PW, B / PH), (R - L) / PW, (T - B) / PH, transform=fig.transFigure, fill=False, lw=1.6))
    # title strip
    tb = 0.85
    add(Rectangle((L / PW, B / PH), (R - L) / PW, tb / PH, transform=fig.transFigure, fill=False, lw=1.2))
    cells = [(L, 5.6, "PROJECT", "PROPOSED G+1 RESIDENTIAL BUILDING, BENGALURU\nSite 40'-0\" x 60'-0\" (2,400 sq ft) | Plinth 1,800 sq ft | Batch B3 - Variant I2"),
             (L + 5.6, 4.1, "COURSE", "RV College of Engineering - CV236AI\nBuilding Systems, Construction & Planning (Project-based lab exam)"),
             (L + 9.7, 3.3, "SHEET TITLE", title),
             (L + 13.0, 1.25, "SCALE", scale_txt),
             (L + 14.25, R - (L + 14.25), "SHEET", f"{num} of {NSHEETS}")]
    for x, w, head, body in cells:
        add(Rectangle((x / PW, B / PH), w / PW, tb / PH, transform=fig.transFigure, fill=False, lw=0.8))
        fig.text((x + 0.08) / PW, (B + tb - 0.08) / PH, head, fontsize=5.5, color="#666666", va="top")
        fig.text((x + 0.08) / PW, (B + tb - 0.25) / PH, body, fontsize=7.2 if head != "SHEET TITLE" else 8.5,
                 va="top", fontweight="bold" if head in ("SHEET TITLE", "SHEET") else "normal", linespacing=1.3)
    fig.text((L + 0.08) / PW, (B - 0.18) / PH, "Student: ____________________   USN: ______________   "
             "Units: feet-inches (metric in brackets). Drawn with Python (ezdxf + matplotlib); DXF in model space at 1 unit = 1 ft.",
             fontsize=5.5, color="#555555", va="center")
    return fig


def place(fig, dwg, ext, x_in, y_in, scale=SCALE, caption=None):
    xmin, xmax, ymin, ymax = ext
    ipf = 12.0 / scale
    w, h = (xmax - xmin) * ipf, (ymax - ymin) * ipf
    ax = fig.add_axes([x_in / PW, y_in / PH, w / PW, h / PH])
    ax.set_xlim(xmin, xmax); ax.set_ylim(ymin, ymax); ax.set_aspect("equal"); ax.axis("off")
    render_mpl(ax, dwg, scale)
    if caption:
        fig.text((x_in + w / 2) / PW, (y_in - 0.05) / PH, caption, ha="center", va="top", fontsize=9.5,
                 fontweight="bold")
        fig.text((x_in + w / 2) / PW, (y_in - 0.23) / PH, f"SCALE 1:{scale}", ha="center", va="top", fontsize=6.5)
    return w, h


def table(fig, x, y, colw, rows, header=True, fs=FS, rowh=0.19, bold_last=False, title=None, wrap=None):
    """x,y = top-left in inches. colw in inches."""
    if title:
        fig.text(x / PW, (y + 0.08) / PH, title, fontsize=fs + 1.5, fontweight="bold", va="bottom")
    yy = y
    for i, r in enumerate(rows):
        nlines = max(str(c).count("\n") + 1 for c in r)
        rh = rowh * nlines
        xx = x
        is_head = header and i == 0
        is_last = bold_last and i == len(rows) - 1
        for j, c in enumerate(r):
            fig.add_artist(Rectangle((xx / PW, (yy - rh) / PH), colw[j] / PW, rh / PH, transform=fig.transFigure,
                                     fill=is_head, facecolor="#e9eef4", lw=0.5, edgecolor="#555555"))
            fig.text((xx + 0.05) / PW, (yy - rh / 2) / PH, str(c), fontsize=fs, va="center",
                     fontweight="bold" if (is_head or is_last) else "normal", linespacing=1.15)
            xx += colw[j]
        yy -= rh
    return yy


def notes(fig, x, y, title, lines, fs=FS, width_chars=None, lh=0.155):
    fig.text(x / PW, y / PH, title, fontsize=fs + 1.5, fontweight="bold", va="top")
    yy = y - 0.24
    for ln in lines:
        n = ln.count("\n") + 1
        fig.text(x / PW, yy / PH, ln, fontsize=fs, va="top", linespacing=1.3)
        yy -= lh * n + 0.05
    return yy


# ---------------------------------------------------------------- sheets
def sheet_site(pdf):
    fig = new_sheet(1, "SITE PLAN, ROOF PLAN,\nAREA STATEMENT & BYLAW CHECK", "1:100")
    d = dr.site_plan()
    ext = (-9, 52, -15, 63)
    place(fig, d, ext, 0.75, 1.62, caption="SITE PLAN + ROOF / TERRACE PLAN")
    X = 8.35
    y = table(fig, X, 10.95, [2.2, 2.6, 0.8, 1.95], [
        ["Item", "Value", "m²", "Remark"],
        ["Site area", "40'-0\" x 60'-0\" = 2,400 sq ft", "222.97", "B3 / I2 (given)"],
        ["Ground-floor plinth area", "36'-0\" x 50'-0\" = 1,800 sq ft", "167.23", "as per exam brief"],
        ["First-floor built-up area", "1,800 sq ft (+30 sq ft balcony)", "167.23", "balcony = projection"],
        ["Total built-up area", "3,600 sq ft", "334.45", ""],
        ["Ground coverage", "1,800 / 2,400 = 75.0 %", "", "at the usual 75% cap"],
        ["FAR / FSI", "3,600 / 2,400 = 1.50", "", "typ. limit 1.75 (verify)"],
        ["Building height", "6.86 m to terrace (G+1)", "", "< 11.5-12 m limit"],
        ["Open space on site", "600 sq ft (25 %)", "55.74", "setbacks"],
    ], title="AREA STATEMENT")
    y = table(fig, X, y - 0.45, [1.0, 1.5, 2.45, 2.6], [
        ["Setback", "Provided", "Required*", "Status"],
        ["Front (N)", "6'-0\" (1.83 m)", "12% of 60' = 7'-2\" (2.19 m)", "SHORT by 1'-2\""],
        ["Rear (S)", "4'-0\" (1.22 m)", "8% of 60' = 4'-10\" (1.46 m)", "SHORT by 0'-10\""],
        ["Side (E)", "2'-0\" (0.61 m)", "8% of 40' = 3'-2\" (0.98 m)", "SHORT by 1'-2\""],
        ["Side (W)", "2'-0\" (0.61 m)", "8% of 40' = 3'-2\" (0.98 m)", "SHORT by 1'-2\""],
    ], title="SETBACK CHECK (Bengaluru)")
    lines = [
        "* Values as reported for plots above 150 m² under the Nov-2025 draft amendment to the RMP-2015 Zoning Regulations\n"
        "  (front 12% of depth, rear 8% of depth, sides 8% of width). Confirm the notified values with BBMP / GBA before use.",
        "FINDING: the 1,800 sq ft plinth fixed by the exam leaves only 600 sq ft for all four setbacks. With the setbacks above,\n"
        "  the largest buildable footprint is 33'-7\" x 48'-0\" = about 1,613 sq ft, so 1,800 sq ft does NOT fit with full setbacks.",
        "DECISION: this drawing set follows the exam brief (1,800 sq ft plinth). Setbacks are reduced to 6' front, 4' rear and 2' sides.\n"
        "  For a sanctionable design, shrink the footprint to 33'-6\" x 48'-0\" (about 1,610 sq ft) or apply for setback relaxation.",
        "NBC 2016 Part 3 checks (met): habitable rooms >= 9.5 m² and 2.4 m wide (smallest bedroom 11.4 m², 3.38 m);\n"
        "  kitchen >= 5.0 m² (14.1 m²); bath + WC >= 2.8 m² (3.7 m²); clear height >= 2.75 m (3.05 m); stair riser <= 190 mm\n"
        "  (178), tread >= 250 mm (254), width 1.52 m; parapet >= 1.0 m (1.07 m); window area >= 1/10 of floor area in every\n"
        "  habitable room. Exception: Dining is an inner room lit and ventilated through 8'-0\" and 4'-0\" openings to Living / Stair.",
        "ASSUMPTIONS: residential use (single family, G+1); road of 9.0 m on the NORTH (front) side; plot is level; Bengaluru,\n"
        "  seismic zone II, NBC climate zone 'temperate'; RCC framed structure with 230 mm AAC / brick walls.",
    ]
    notes(fig, X, y - 0.3, "NOTES / FLAGS", lines, fs=6.6, lh=0.135)
    pdf.savefig(fig); fig.savefig(f"{OUT}/png/01_site_plan.png", dpi=150); plt.close(fig)
    return [(d, ext)]


def sheet_plan(pdf, num, floor, title):
    fig = new_sheet(num, title, "1:100")
    d = dr.plan(floor)
    ext = (-10, 47, -14, 58)
    place(fig, d, ext, 0.85, 1.65, caption=title.split("\n")[0])
    X = 8.3
    y = table(fig, X, 10.95, [2.0, 2.0, 0.9, 0.9], [["Room", "Clear size", "sq ft", "m²"]] + room_rows(floor),
              bold_last=True, title=f"ROOM SCHEDULE - {'GROUND' if floor == 'GF' else 'FIRST'} FLOOR")
    leg = [
        "Walls: dark fill = 230 mm (9\") external walls; thin = 115 mm (4.5\") internal partitions.",
        "Tags D1, D, D2, D3, SD1, SD2 = doors; W1-W4 = windows; V = ventilator; O1 = opening\n  without shutter. Sizes in the Schedule of Openings (sheet 5).",
        "Grid dims are to wall centre-lines (outer face at the ends). Room sizes are clear internal sizes.",
        "Red chain line = site boundary 40'-0\" x 60'-0\". Section A-A cuts through x = 16'-6\" from the E face.",
        "Floor-to-floor height 10'-6\" (3.20 m); plinth +1'-6\" (0.45 m) above GL; clear room height 10'-0\".",
        "Staircase: dog-legged, 2 flights x 9 risers of 178 mm, treads 254 mm, flights 1.52 m wide,\n  MS handrail 900 mm high; continues to terrace (headroom with OHT above).",
    ]
    if floor == "GF":
        leg += ["Car parking is open on N and E sides under the first floor; it is counted in the plinth area.",
                "Separate door from the parking to the stair hall allows the first floor to be let out\n  independently in future without passing through the ground-floor unit."]
    else:
        leg += ["Front balcony (10'-0\" x 3'-0\") cantilevers over the front setback; it is not counted in FAR.",
                "Covered balcony on the W side is open above a 3'-6\" MS railing (cross-ventilation for the lounge)."]
    notes(fig, X, y - 0.35, "LEGEND & NOTES", leg, fs=6.8, lh=0.14)
    pdf.savefig(fig); fig.savefig(f"{OUT}/png/0{num}_{floor.lower()}_plan.png", dpi=150); plt.close(fig)
    return [(d, ext)]


def sheet_elev(pdf):
    fig = new_sheet(4, "FRONT (NORTH) & SIDE (WEST)\nELEVATIONS", "1:100")
    fr, rt = dr.elevation("front"), dr.elevation("right")
    e1, e2 = (-13, 42, -2, 37), (-13, 56, -2, 37)
    place(fig, fr, e1, 0.75, 6.25, caption="FRONT ELEVATION (from road, facing S)")
    place(fig, rt, e2, 0.75 + 55 * IPF + 0.25, 6.25, caption="SIDE ELEVATION (W face, front at left)")
    col = [
        ("PASSIVE DESIGN FOR BENGALURU (NBC 'temperate' climate)", [
            "Main glazing faces N (road) and S: soft daylight, little direct sun.",
            "RCC chajjas 600 mm over every opening; 900 mm + vertical fins on\n  W-facing windows (kitchen, study, lounge) to cut afternoon heat gain.",
            "Cross-ventilation: windows on opposite walls in every bedroom and\n  the lounge; covered W balcony and stair window act as a stack vent.",
            "Cool roof: high-SRI (white) terrace tiles over weathering course;\n  solar panels also shade about 30% of the terrace.",
            "Light-coloured external paint (low heat absorption).",
        ]),
        ("SUSTAINABLE TECHNOLOGIES", [
            "Rooftop solar PV ~5.4 kWp (12 x 450 Wp), net-metered with BESCOM,\n  tilt 13° (= latitude) facing S; hybrid inverter + battery backup.",
            "Solar water heater 300 LPD on the headroom roof for bathrooms.",
            "Rainwater harvesting: 4 RWPs -> filter -> recharge well Ø0.9 m x 3 m\n  + 6,000 L sump (BWSSB requirement for sites of 2,400 sq ft and above).",
            "Greywater from showers and basins filtered for WC flushing and garden.",
            "Low-flow fittings: dual-flush 6/3 L WCs, 6 L/min taps; LED + BLDC fans.",
            "EV-ready parking (7 kW charger point); permeable paving in setbacks.",
        ]),
        ("CONSTRUCTION PRACTICES & MATERIALS", [
            "AAC blocks (or fly-ash bricks) for walls: lower U-value and embodied\n  energy than burnt clay bricks.",
            "Filler-slab roof (clay pots / tiles in tension zone) as an option:\n  about 20-25% less concrete and steel, better insulation.",
            "PPC / GGBS-blended cement; M-sand instead of river sand;\n  curing compounds to save water.",
            "Elevation finish: plaster + light paint; UPVC windows; MS railings.",
            "Construction waste segregated on site; excavated soil reused for plinth fill.",
        ]),
    ]
    x = 0.85
    for head, lines in col:
        notes(fig, x, 5.35, head, lines, fs=6.8, lh=0.14)
        x += 5.15
    pdf.savefig(fig); fig.savefig(f"{OUT}/png/04_elevations.png", dpi=150); plt.close(fig)
    return [(fr, e1), (rt, e2)]


def sheet_section(pdf):
    fig = new_sheet(5, "SECTION A-A &\nSCHEDULE OF OPENINGS", "1:100 / NTS")
    s = dr.section()
    ext = (-14, 79, -7, 31)
    place(fig, s, ext, 0.85, 6.55, caption="SECTION A-A (cut at 16'-6\" from E face, looking E)")
    rows = [["Tag", "Description", "Size W x H (ft-in)", "Size (mm)", "Sill", "Material / specification", "GF", "FF", "Total"]] + opening_rows()
    table(fig, 0.85, 5.25, [0.45, 2.75, 1.65, 1.35, 0.7, 4.6, 0.4, 0.4, 0.5], rows, fs=6.8, rowh=0.205,
          title="SCHEDULE OF OPENINGS (doors, windows, ventilators)")
    lines = [
        "All lintels RCC 230 x 150 mm, bearing 150 mm each side; lintel level 7'-0\" (2.13 m) above floor; chajjas cast with lintel.",
        "Window sills 3'-0\" (915 mm) above floor; kitchen and study windows 3'-6\" (1065 mm) to clear the platform / desk;\n"
        "ventilators at 5'-6\" (1675 mm) sill with exhaust fans. Bedroom windows have MS grills: one per floor hinged for rescue.",
        "Opening area check: every habitable room has window + door glazing >= 1/10 of its floor area (NBC 2016 Part 3).",
    ]
    notes(fig, 0.85, 2.3, "NOTES", lines, fs=6.8, lh=0.14)
    pdf.savefig(fig); fig.savefig(f"{OUT}/png/05_section_schedule.png", dpi=150); plt.close(fig)
    return [(s, ext)]


def sheet_services(pdf):
    fig = new_sheet(6, "SERVICES, FIRE & LIFE SAFETY\n(GROUND FLOOR + SITE)", "1:100")
    d = dr.services_plan()
    ext = (-10, 47, -14, 58)
    place(fig, d, ext, 0.85, 1.65, caption="SERVICES LAYOUT - GROUND FLOOR & SITE")
    X = 8.3
    leg = [["Symbol", "Meaning"],
           ["blue line / dot", "Water supply (CPVC/UPVC) / outlet point"],
           ["brown line + box", "Soil & waste drain (UPVC 110/75) / inspection chamber"],
           ["green line / dot", "Rain-water pipe (110 mm) / RWP down-take"],
           ["red square", "Meter board / distribution board (DB)"],
           ["red triangle FE", "Fire extinguisher, ABC 4 kg"],
           ["red ring", "Smoke detector (heat / LPG detector in kitchen)"],
           ["orange", "EV charger, solar inverter + battery"]]
    y = table(fig, X, 10.95, [1.5, 5.3], leg, fs=6.8, title="LEGEND")
    groups = [
        ("PLUMBING & DRAINAGE", [
            "BWSSB main -> meter -> UG sump 6,000 L -> 1 HP pump -> OHT 2,000 L on stair headroom\n  -> CPVC down-takes to toilets, kitchen and utility (hot water from the solar heater).",
            "Two-pipe system: soil and waste pipes UPVC 110 / 75 mm via gully traps -> inspection\n  chambers at every junction -> BWSSB underground drainage; 75 mm vent pipes 1.5 m above terrace.",
            "Toilets stacked GF over FF (T1/T5, T2/T6) to share shafts and cut pipe runs.",
            "4 rain-water pipes 110 mm -> silt-trap filter -> recharge well; overflow to sump / storm drain.",
        ]),
        ("ELECTRICAL", [
            "BESCOM 3-phase supply; meter + main switch at gate pillar; main DB in stair hall with\n  30 mA RCCB and MCBs; separate circuits for lighting, power, kitchen, AC and EV.",
            "2 earth pits (IS 3043) in front setback; concealed PVC conduits; LED lighting, BLDC fans.",
            "Solar PV hybrid inverter + battery in parking; net meter; 7 kW EV charger point.",
        ]),
        ("FIRE & LIFE SAFETY (NBC 2016 Part 4, low-rise residential)", [
            "Building < 15 m, so no fire NOC needed; still provide: ABC extinguishers at kitchen,\n  stair hall and parking; smoke detectors in bedrooms/lobbies; LPG leak detector.",
            "LPG cylinder kept in ventilated utility; stair is the escape route, kept free, with natural\n  ventilation (W3) on both floors and direct exit to the parking / road.",
            "One hinged (padlockable) window grill per floor for rescue; RCCB against shock and fire.",
            "Structural: RCC frame to IS 456 and IS 1893 (zone II); anti-termite treatment to IS 6313.",
        ]),
    ]
    y -= 0.3
    for head, lines in groups:
        y = notes(fig, X, y, head, lines, fs=6.7, lh=0.135) - 0.12
    pdf.savefig(fig); fig.savefig(f"{OUT}/png/06_services_safety.png", dpi=150); plt.close(fig)
    return [(d, ext)]


def main():
    os.makedirs(f"{OUT}/png", exist_ok=True)
    pdf_path = f"{OUT}/B3-I2_G+1_residence_drawings.pdf"
    placed = []
    with PdfPages(pdf_path) as pdf:
        placed.append(("SITE PLAN + ROOF PLAN", sheet_site(pdf)))
        placed.append(("GROUND FLOOR PLAN", sheet_plan(pdf, 2, "GF", "GROUND FLOOR PLAN\n(+0.45 m)")))
        placed.append(("FIRST FLOOR PLAN", sheet_plan(pdf, 3, "FF", "FIRST FLOOR PLAN\n(+3.66 m)")))
        placed.append(("ELEVATIONS", sheet_elev(pdf)))
        placed.append(("SECTION A-A", sheet_section(pdf)))
        placed.append(("SERVICES LAYOUT", sheet_services(pdf)))
        info = pdf.infodict()
        info["Title"] = "B3-I2 G+1 residence: plans, elevations, section, schedule"
    # DXF: every drawing in model space, side by side, 1 unit = 1 ft
    doc = ezdxf.new("R2010", setup=True)
    setup_dxf(doc)
    msp = doc.modelspace()
    x = 0.0
    for title, items in placed:
        for dwg, (xmin, xmax, ymin, ymax) in items:
            ox, oy = x - xmin, -ymin
            render_dxf(msp, dwg, (ox, oy))
            t = msp.add_text(f"{title} - {dwg.name.upper()}", height=1.5, dxfattribs={"layer": "TEXT"})
            t.set_placement((x, -4.0))
            x += (xmax - xmin) + 15
    doc.saveas(f"{OUT}/B3-I2_G+1_residence_drawings.dxf")
    print("done", pdf_path)


if __name__ == "__main__":
    main()
