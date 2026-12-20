# G+1 Residence — BSCP Lab Project (Batch B3, Variant I2)

RVCE CV236AI Building Systems, Construction & Planning, project-based lab exam.
Department of Civil Engineering, RV College of Engineering, Bengaluru.

**Team:** Laxmikant Ankalgi (1RV25CV035), Lokesh Khattar (1RV25CV037), Lucky Sinha (1RV25CV038), Rishab R Chowdhary (1RV25CV048)

## Brief

- Site: 40' x 60' (2400 sq ft), road on the North side
- Building: two-storey (G+1) residence, 36' x 50' footprint
- Setbacks: 6' front, 4' rear, 2' sides
- Floor-to-floor height: 3.2 m; stair with 18 risers (~178 mm) and 254 mm treads

Workflow: AutoCAD (2D drawings) → Revit (3D model) → Blender (walkthrough).

## Contents

| Folder | What's in it |
|---|---|
| `drawings/` | Full 6-sheet A3 drawing set as PDF and DXF (open the DXF in AutoCAD) |
| `drawings/png/` | Each sheet as an image: site plan, ground floor, first floor, elevations, section A-A with opening schedule, services and safety |
| `drawings/line-plan/` | Ground floor line plan (PDF and PNG) |
| `revit/` | Revit model (`LOKESH_G+1_Residence.rvt`) |
| `revit/preview/` | Exported Revit views: front 3D, GF/FF section boxes, floor plans |
| `blender/` | Blender walkthrough scenes (`.blend`), the model exported as FBX/OBJ, and the walkthrough camera, caption and video-assembly scripts |
| `walkthrough/` | Walkthrough videos (original and v2 at 1080p) |
| `ieee-abstract/` | One-page IEEE-format abstract (DOCX and PDF) |
| `revit-bridge/` | C# Revit add-in source and the JSON model data used to build the Revit model (compiled binaries not included) |
| `source/` | Python scripts that generate the drawing set (`python build.py <output_dir>`; all walls, openings and rooms are defined in `geom.py`) |

Not included: the ~1,900 rendered Blender frames (about 1.8 GB). The final videos in `walkthrough/` are made from them.
