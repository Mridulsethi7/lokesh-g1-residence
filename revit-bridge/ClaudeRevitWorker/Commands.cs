// Commands Claude sends to Revit through the bridge. Hot-reloaded on every call.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using Autodesk.Revit.ApplicationServices;
using Autodesk.Revit.DB;
using Autodesk.Revit.DB.Architecture;
using Autodesk.Revit.DB.Structure;
using Autodesk.Revit.UI;

namespace ClaudeRevitWorker
{
    public static class Commands
    {
        static List<string> Log;

        public static string Run(UIApplication uiapp, string request)
        {
            Log = new List<string>();
            var req = JsonDocument.Parse(request).RootElement;
            string cmd = req.GetProperty("cmd").GetString();
            object result;
            switch (cmd)
            {
                case "ping":
                    result = new { version = uiapp.Application.VersionName, build = uiapp.Application.VersionBuild,
                        active = uiapp.ActiveUIDocument?.Document?.PathName,
                        docs = uiapp.Application.Documents.Cast<Document>().Select(d => d.Title).ToList() };
                    break;
                case "families":
                    result = ListFamilies(Doc(uiapp, req));
                    break;
                case "build":
                    result = Build(uiapp, req);
                    break;
                case "open":
                    uiapp.OpenAndActivateDocument(Str(req, "path"));
                    result = "opened";
                    break;
                case "save":
                    Doc(uiapp, req).Save();
                    result = "saved";
                    break;
                case "export_fbx":
                    result = ExportFbx(Doc(uiapp, req), Str(req, "folder"), Str(req, "name"), Str(req, "view", "WALKTHROUGH 3D"));
                    break;
                case "export_ifc":
                    result = ExportIfc(Doc(uiapp, req), Str(req, "folder"), Str(req, "name"));
                    break;
                case "export_images":
                    result = ExportImages(Doc(uiapp, req), req);
                    break;
                case "roof":
                    result = Roof(uiapp);
                    break;
                case "export_obj":
                    result = ObjExport.Run(Doc(uiapp, req), Str(req, "path"), Str(req, "view", "WALKTHROUGH 3D"));
                    break;
                case "doors":
                    {
                        var d = Doc(uiapp, req);
                        result = new FilteredElementCollector(d).OfCategory(BuiltInCategory.OST_Doors).WhereElementIsNotElementType().Cast<FamilyInstance>()
                            .Where(x => x.Symbol.Name.StartsWith("SD") || x.Symbol.Name.StartsWith("D1"))
                            .Select(x => new { x.Symbol.Name, host = x.Host?.Name, hostId = x.Host?.Id.Value, lvl = d.GetElement(x.LevelId)?.Name,
                                pt = (x.Location as LocationPoint)?.Point.ToString(), bb = x.get_BoundingBox(null)?.Min + " " + x.get_BoundingBox(null)?.Max,
                                hostInserts = (x.Host as Wall)?.FindInserts(true, false, false, false).Count }).ToList();
                    }
                    break;
                case "close_others":
                    {
                        var act = uiapp.ActiveUIDocument.Document;
                        var closed = new List<string>();
                        foreach (var d in uiapp.Application.Documents.Cast<Document>().ToList())
                            if (!d.Equals(act) && !d.IsFamilyDocument) { closed.Add(d.Title); d.Close(false); }
                        result = closed;
                    }
                    break;
                case "saveas":
                    uiapp.ActiveUIDocument.Document.SaveAs(Str(req, "path"), new SaveAsOptions { OverwriteExistingFile = true });
                    result = uiapp.ActiveUIDocument.Document.PathName;
                    break;
                case "fix_stair":
                    {
                        var d = uiapp.ActiveUIDocument.Document;
                        var info = new List<string>();
                        Tx(d, "stair type limits", () =>
                        {
                            foreach (var s in new FilteredElementCollector(d).OfClass(typeof(Stairs)).Cast<Stairs>())
                            {
                                var st = d.GetElement(s.GetTypeId()) as StairsType;
                                info.Add($"before: type={st.Name} minTread={st.MinTreadDepth * 12:0.##}in maxRiser={st.MaxRiserHeight * 12:0.##}in actualTread={s.ActualTreadDepth * 12:0.##}in actualRiser={s.ActualRiserHeight * 12:0.##}in");
                                st.MinTreadDepth = 10.0 / 12;
                                if (st.MaxRiserHeight < 7.0 / 12) st.MaxRiserHeight = 7.0 / 12;
                                try { st.Name = "RCC dog-legged stair - 250mm tread, 175mm riser (NBC 2016)"; } catch { }
                                info.Add($"after: minTread={st.MinTreadDepth * 12:0.##}in maxRiser={st.MaxRiserHeight * 12:0.##}in");
                            }
                        });
                        d.Save();
                        result = info;
                    }
                    break;
                case "info":
                    result = Info(Doc(uiapp, req));
                    break;
                default:
                    throw new Exception("unknown cmd " + cmd);
            }
            return JsonSerializer.Serialize(new { ok = true, result, log = Log });
        }

        static Document Doc(UIApplication uiapp, JsonElement req)
        {
            var t = Str(req, "doc", null);
            if (t != null)
                foreach (Document d in uiapp.Application.Documents)
                    if (d.Title == t || d.PathName == t) return d;
            return uiapp.ActiveUIDocument?.Document
                   ?? uiapp.Application.Documents.Cast<Document>().FirstOrDefault(d => !d.IsFamilyDocument)
                   ?? throw new Exception("no open document");
        }

        static string Str(JsonElement e, string k, string def = "")
        {
            return e.TryGetProperty(k, out var v) && v.ValueKind == JsonValueKind.String ? v.GetString() : def;
        }
        static double D(JsonElement e, string k) => e.GetProperty(k).GetDouble();
        static double[] A(JsonElement e, string k) => e.GetProperty(k).EnumerateArray().Select(x => x.GetDouble()).ToArray();
        static XYZ P(double x, double y, double z = 0) => new XYZ(x, y, z);

        // ------------------------------------------------------------------ info
        static object ListFamilies(Document doc)
        {
            return new FilteredElementCollector(doc).OfClass(typeof(FamilySymbol)).Cast<FamilySymbol>()
                .Where(s => s.Category != null && (s.Category.Id.Value == (long)BuiltInCategory.OST_Doors
                    || s.Category.Id.Value == (long)BuiltInCategory.OST_Windows
                    || s.Category.Id.Value == (long)BuiltInCategory.OST_Columns
                    || s.Category.Id.Value == (long)BuiltInCategory.OST_StructuralColumns
                    || s.Category.Id.Value == (long)BuiltInCategory.OST_Furniture
                    || s.Category.Id.Value == (long)BuiltInCategory.OST_PlumbingFixtures))
                .Select(s => s.Category.Name + " | " + s.FamilyName + " | " + s.Name).OrderBy(x => x).ToList();
        }

        static object Info(Document doc)
        {
            int Count(BuiltInCategory c) => new FilteredElementCollector(doc).OfCategory(c).WhereElementIsNotElementType().GetElementCount();
            return new
            {
                path = doc.PathName,
                walls = Count(BuiltInCategory.OST_Walls),
                floors = Count(BuiltInCategory.OST_Floors),
                roofs = Count(BuiltInCategory.OST_Roofs),
                doors = Count(BuiltInCategory.OST_Doors),
                windows = Count(BuiltInCategory.OST_Windows),
                stairs = Count(BuiltInCategory.OST_Stairs),
                railings = Count(BuiltInCategory.OST_StairsRailing),
                rooms = Count(BuiltInCategory.OST_Rooms),
                columns = Count(BuiltInCategory.OST_Columns) + Count(BuiltInCategory.OST_StructuralColumns),
                levels = new FilteredElementCollector(doc).OfClass(typeof(Level)).Cast<Level>().Select(l => l.Name + " @ " + l.Elevation).ToList(),
                views = new FilteredElementCollector(doc).OfClass(typeof(View)).Cast<View>().Where(v => !v.IsTemplate && (v is ViewPlan || v is View3D || v is ViewSection)).Select(v => v.ViewType + ": " + v.Name).ToList(),
            };
        }

        // ------------------------------------------------------------------ failures
        class Quiet : IFailuresPreprocessor
        {
            public FailureProcessingResult PreprocessFailures(FailuresAccessor fa)
            {
                bool resolved = false;
                foreach (var f in fa.GetFailureMessages().ToList())
                {
                    if (f.GetSeverity() == FailureSeverity.Warning) fa.DeleteWarning(f);
                    else
                    {
                        Log?.Add("revit error: " + f.GetDescriptionText());
                        if (f.HasResolutions()) { fa.ResolveFailure(f); resolved = true; }
                    }
                }
                return resolved ? FailureProcessingResult.ProceedWithCommit : FailureProcessingResult.Continue;
            }
        }

        static void Tx(Document doc, string name, Action a)
        {
            using var t = new Transaction(doc, name);
            var o = t.GetFailureHandlingOptions();
            o.SetFailuresPreprocessor(new Quiet());
            o.SetClearAfterRollback(true);
            t.SetFailureHandlingOptions(o);
            t.Start();
            try { a(); }
            catch (Exception ex) { Log.Add(name + " FAILED: " + ex.GetType().Name + " " + ex.Message + " param=" + (ex as ArgumentException)?.ParamName + " src=" + ex.Source + " @ " + (ex.StackTrace ?? "").Split('\n').FirstOrDefault(l => l.Contains("Commands"))); t.RollBack(); return; }
            var st = t.Commit();
            if (st != TransactionStatus.Committed) Log.Add(name + " status " + st);
        }

        // ------------------------------------------------------------------ materials
        static ElementId Mat(Document doc, string name, int r, int g, int b, int transparency = 0, int shine = 10)
        {
            var m = new FilteredElementCollector(doc).OfClass(typeof(Material)).Cast<Material>().FirstOrDefault(x => x.Name == name);
            if (m == null) m = doc.GetElement(Material.Create(doc, name)) as Material;
            m.Color = new Color((byte)r, (byte)g, (byte)b);
            m.Transparency = transparency;
            m.Shininess = shine;
            m.UseRenderAppearanceForShading = false;
            return m.Id;
        }

        static CompoundStructure Layers(params (double w, MaterialFunctionAssignment f, ElementId m)[] ls)
        {
            var list = ls.Select(l => new CompoundStructureLayer(l.w, l.f, l.m)).ToList();
            var cs = CompoundStructure.CreateSimpleCompoundStructure(list);
            if (list.Count >= 3)
            {
                cs.SetNumberOfShellLayers(ShellLayerType.Exterior, 1);
                cs.SetNumberOfShellLayers(ShellLayerType.Interior, 1);
            }
            int core = Math.Max(0, list.FindIndex(l => l.Function == MaterialFunctionAssignment.Structure));
            cs.StructuralMaterialIndex = core;
            return cs;
        }

        static void SetCS(HostObjAttributes t, CompoundStructure cs)
        {
            var old = t.GetCompoundStructure();
            if (old != null)
            {
                try { cs.EndCap = old.EndCap; } catch { }
                try { cs.OpeningWrapping = old.OpeningWrapping; } catch { }
            }
            try { t.SetCompoundStructure(cs); }
            catch (Exception ex)
            {
                try { cs.EndCap = EndCapCondition.NoEndCap; cs.OpeningWrapping = OpeningWrappingCondition.None; t.SetCompoundStructure(cs); }
                catch { Log.Add("compound " + t.Name + ": " + ex.Message); }
            }
        }

        static T DupType<T>(Document doc, string name, Func<T, bool> pick) where T : ElementType
        {
            var all = new FilteredElementCollector(doc).OfClass(typeof(T)).Cast<T>().ToList();
            var ex = all.FirstOrDefault(x => x.Name == name);
            if (ex != null) return ex;
            var src = all.FirstOrDefault(pick) ?? all.First();
            return (T)src.Duplicate(name);
        }

        // ------------------------------------------------------------------ build
        class WallRec { public string Floor; public Wall Wall; public XYZ P, Q; }

        static object Build(UIApplication uiapp, JsonElement req)
        {
            var app = uiapp.Application;
            var model = JsonDocument.Parse(File.ReadAllText(Str(req, "model"))).RootElement;
            string template = Str(req, "template");
            string outPath = Str(req, "out");

            var doc = app.NewProjectDocument(template);
            var lv = model.GetProperty("levels");
            double GL = D(lv, "GL"), GF = D(lv, "GF"), FF = D(lv, "FF"), TER = D(lv, "TERRACE");
            double slab = D(model, "slab"), parapetH = D(model, "parapet_h");
            var levels = new Dictionary<string, Level>();
            var plans = new Dictionary<string, ViewPlan>();
            var walls = new List<WallRec>();

            // ---------------- project info, levels, views
            Tx(doc, "levels", () =>
            {
                try
                {
                    var pi = doc.ProjectInformation;
                    pi.Name = "G+1 Residence, 40'x60' site (B3-I2)";
                    pi.Address = "Bengaluru";
                    pi.ClientName = "LOKESH - BSCP";
                } catch { }
                var want = new (string key, string name, double el)[] {
                    ("GL", "GROUND LEVEL (GL +0'-0\")", GL), ("GF", "GROUND FLOOR (FFL +1'-6\")", GF),
                    ("FF", "FIRST FLOOR (FFL +12'-0\")", FF), ("TER", "TERRACE (+22'-6\")", TER) };
                var existing = new FilteredElementCollector(doc).OfClass(typeof(Level)).Cast<Level>().OrderBy(l => l.Elevation).ToList();
                for (int i = 0; i < want.Length; i++)
                {
                    Level l = i < existing.Count ? existing[i] : Level.Create(doc, want[i].el);
                    l.Elevation = want[i].el;
                    try { l.Name = want[i].name; } catch { l.Name = want[i].name + " "; }
                    levels[want[i].key] = l;
                }
                for (int i = want.Length; i < existing.Count; i++) doc.Delete(existing[i].Id);

                var fpType = new FilteredElementCollector(doc).OfClass(typeof(ViewFamilyType)).Cast<ViewFamilyType>()
                    .First(v => v.ViewFamily == ViewFamily.FloorPlan);
                var planNames = new Dictionary<string, string> { ["GL"] = "SITE PLAN", ["GF"] = "GROUND FLOOR PLAN", ["FF"] = "FIRST FLOOR PLAN", ["TER"] = "TERRACE PLAN" };
                var existingPlans = new FilteredElementCollector(doc).OfClass(typeof(ViewPlan)).Cast<ViewPlan>()
                    .Where(v => !v.IsTemplate && v.ViewType == ViewType.FloorPlan).ToList();
                foreach (var kv in levels)
                {
                    var vp = existingPlans.FirstOrDefault(v => v.GenLevel != null && v.GenLevel.Id == kv.Value.Id)
                             ?? ViewPlan.Create(doc, fpType.Id, kv.Value.Id);
                    try { vp.Name = planNames[kv.Key]; } catch { }
                    vp.DetailLevel = ViewDetailLevel.Fine;
                    plans[kv.Key] = vp;
                }
            });

            // ---------------- materials and types
            ElementId mPlasterExt = default, mPaintInt = default, mAAC = default, mRCC = default, mTile = default, mWood = default,
                mStone = default, mLawn = default, mPaving = default, mGlass = default, mTerrace = default, mCompound = default, mGranite = default;
            WallType wExt = null, wInt = null, wPar = null, wPlinth = null, wCompound = null;
            FloorType fGF = null, fFF = null, fSite = null, fPave = null, fStep = null;
            RoofType rRoof = null;
            Tx(doc, "materials+types", () =>
            {
                mPlasterExt = Mat(doc, "Exterior Plaster - Cream Paint", 236, 226, 204);
                mPaintInt = Mat(doc, "Interior Plaster - White Emulsion", 245, 243, 238);
                mAAC = Mat(doc, "AAC Block Masonry", 200, 200, 196);
                mRCC = Mat(doc, "RCC M25", 170, 170, 168);
                mTile = Mat(doc, "Vitrified Tile 600x600 - Ivory", 226, 216, 196, 0, 60);
                mWood = Mat(doc, "Teak Wood", 120, 76, 40, 0, 40);
                mStone = Mat(doc, "Plinth - Sadarahalli Granite", 110, 106, 100);
                mLawn = Mat(doc, "Site - Lawn", 92, 140, 60);
                mPaving = Mat(doc, "Site - Interlocking Pavers", 150, 130, 115);
                mGlass = Mat(doc, "Glass - Clear Toughened", 170, 200, 215, 70, 90);
                mTerrace = Mat(doc, "Terrace - Weathering Course + Tiles", 190, 120, 95);
                mCompound = Mat(doc, "Compound Wall - Grey Texture Paint", 165, 160, 150);
                mGranite = Mat(doc, "Stair - Granite Treads", 60, 58, 56, 0, 70);

                const MaterialFunctionAssignment F1 = MaterialFunctionAssignment.Finish1, F2 = MaterialFunctionAssignment.Finish2,
                    S = MaterialFunctionAssignment.Structure;
                var basicWall = new Func<WallType, bool>(w => w.Kind == WallKind.Basic);
                wExt = DupType(doc, "EXT - 230mm AAC + plaster both sides", basicWall);
                SetCS(wExt, Layers((0.0625, F1, mPlasterExt), (0.625, S, mAAC), (0.0625, F2, mPaintInt)));
                wExt.Function = WallFunction.Exterior;
                wInt = DupType(doc, "INT - 115mm AAC + plaster both sides", basicWall);
                SetCS(wInt, Layers((0.0417, F2, mPaintInt), (0.2916, S, mAAC), (0.0417, F2, mPaintInt)));
                wInt.Function = WallFunction.Interior;
                wPar = DupType(doc, "PARAPET - 230mm AAC + plaster", basicWall);
                SetCS(wPar, Layers((0.0625, F1, mPlasterExt), (0.625, S, mAAC), (0.0625, F1, mPlasterExt)));
                wPlinth = DupType(doc, "PLINTH - 230mm granite masonry", basicWall);
                SetCS(wPlinth, Layers((0.75, S, mStone)));
                wCompound = DupType(doc, "COMPOUND WALL - 150mm", basicWall);
                SetCS(wCompound, Layers((0.5, S, mCompound)));

                var anyFloor = new Func<FloorType, bool>(f => !f.IsFoundationSlab);
                fGF = DupType(doc, "GF - 1'-6\" plinth fill + PCC + vitrified tile", anyFloor);
                SetCS(fGF, Layers((0.0833, F1, mTile), (1.4167, S, mRCC)));
                fFF = DupType(doc, "FF - 150mm RCC slab + vitrified tile", anyFloor);
                SetCS(fFF, Layers((0.0833, F1, mTile), (0.4167, S, mRCC)));
                fSite = DupType(doc, "SITE - lawn", anyFloor);
                SetCS(fSite, Layers((0.25, S, mLawn)));
                fPave = DupType(doc, "SITE - interlocking paver driveway", anyFloor);
                SetCS(fPave, Layers((0.25, S, mPaving)));
                fStep = DupType(doc, "ENTRANCE STEP - granite", anyFloor);
                SetCS(fStep, Layers((0.5, S, mGranite)));

                rRoof = DupType(doc, "TERRACE - 150mm RCC + weathering course", new Func<RoofType, bool>(r => r.FamilyName.Contains("Basic")));
                SetCS(rRoof, Layers((0.0833, F1, mTerrace), (0.4167, S, mRCC)));
            });

            // ---------------- walls
            var wallsArr = model.GetProperty("walls").EnumerateArray().ToList();
            Tx(doc, "walls", () =>
            {
                foreach (var w in wallsArr)
                {
                    string fl = Str(w, "floor");
                    var p = A(w, "p"); var q = A(w, "q");
                    bool ext = w.GetProperty("ext").GetBoolean() && Math.Abs(D(w, "t") - 0.75) < 1e-6;
                    var lvl = levels[fl];
                    var top = fl == "GF" ? levels["FF"] : levels["TER"];
                    var line = Line.CreateBound(P(p[0], p[1]), P(q[0], q[1]));
                    var wall = Wall.Create(doc, line, (ext ? wExt : wInt).Id, lvl.Id, top.Elevation - lvl.Elevation, 0, false, false);
                    wall.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE).Set(top.Id);
                    wall.get_Parameter(BuiltInParameter.WALL_TOP_OFFSET).Set(fl == "FF" ? -slab : 0);
                    walls.Add(new WallRec { Floor = fl, Wall = wall, P = P(p[0], p[1]), Q = P(q[0], q[1]) });
                }
                // free-standing RCC columns at the open car-parking corner (as 9"x9" piers)
                foreach (var c in model.GetProperty("columns").EnumerateArray())
                {
                    var cc = c.EnumerateArray().Select(x => x.GetDouble()).ToArray();
                    var line = Line.CreateBound(P(cc[0], cc[1] - 0.375), P(cc[0], cc[1] + 0.375));
                    var col = Wall.Create(doc, line, wExt.Id, levels["GF"].Id, FF - GF, 0, false, true);
                    col.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE).Set(levels["FF"].Id);
                    try { col.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set("RCC column 230x230"); } catch { }
                }
                // plinth band GL -> GF around the footprint (except open parking side)
                var fp = A(model, "footprint");
                double e = 0.375;
                var ring = new[] { P(e, 0 + e), P(fp[2] - e, e), P(fp[2] - e, fp[3] - e), P(e, fp[3] - e) };
                for (int i = 0; i < 4; i++)
                {
                    var pl = Wall.Create(doc, Line.CreateBound(ring[i], ring[(i + 1) % 4]), wPlinth.Id, levels["GL"].Id, GF - GL, 0, false, false);
                    pl.get_Parameter(BuiltInParameter.WALL_HEIGHT_TYPE).Set(levels["GF"].Id);
                }
                // parapet on terrace
                for (int i = 0; i < 4; i++)
                    Wall.Create(doc, Line.CreateBound(ring[i], ring[(i + 1) % 4]), wPar.Id, levels["TER"].Id, parapetH, 0, false, false);
                // compound wall around the 40x60 site with vehicle + pedestrian gates on the road side
                var site = model.GetProperty("site");
                var off = A(site, "off");
                double sx0 = -off[0] + 0.25, sy0 = -off[1] + 0.25, sx1 = -off[0] + D(site, "w") - 0.25, sy1 = -off[1] + D(site, "d") - 0.25;
                var cw = new List<(XYZ, XYZ)> {
                    (P(sx0, sy0), P(sx0, sy1)), (P(sx0, sy1), P(sx1, sy1)), (P(sx1, sy1), P(sx1, sy0)),
                    (P(sx1, sy0), P(19.5, sy0)), (P(14.0, sy0), P(12.5, sy0)) };
                foreach (var (a, b) in cw)
                    Wall.Create(doc, Line.CreateBound(a, b), wCompound.Id, levels["GL"].Id, 4.0, 0, false, false);
            });

            // make every exterior/parapet/plinth wall face outward (exterior finish layer on the outside)
            Tx(doc, "orient walls", () =>
            {
                var ctr = P(18, 25);
                int flipped = 0;
                foreach (var w in new FilteredElementCollector(doc).OfClass(typeof(Wall)).Cast<Wall>())
                {
                    var n = w.WallType.Name;
                    if (!(n.StartsWith("EXT") || n.StartsWith("PARAPET") || n.StartsWith("PLINTH") || n.StartsWith("COMPOUND"))) continue;
                    var lc = (w.Location as LocationCurve)?.Curve;
                    if (lc == null) continue;
                    var mid = lc.Evaluate(0.5, true);
                    var outv = new XYZ(mid.X - ctr.X, mid.Y - ctr.Y, 0);
                    if (w.Orientation.DotProduct(outv) < 0) { w.Flip(); flipped++; }
                }
                Log.Add("flipped walls: " + flipped);
            });

            // ---------------- floors, roof
            var fpA = A(model, "footprint");
            var bal = A(model, "balcony");
            var hole = A(model, "ff_slab_hole");
            Tx(doc, "floors", () =>
            {
                CurveLoop Rect(double x0, double y0, double x1, double y1) => CurveLoop.Create(new List<Curve> {
                    Line.CreateBound(P(x0, y0), P(x1, y0)), Line.CreateBound(P(x1, y0), P(x1, y1)),
                    Line.CreateBound(P(x1, y1), P(x0, y1)), Line.CreateBound(P(x0, y1), P(x0, y0)) });
                CurveLoop Poly(params XYZ[] pts)
                {
                    var cs = new List<Curve>();
                    for (int i = 0; i < pts.Length; i++) cs.Add(Line.CreateBound(pts[i], pts[(i + 1) % pts.Length]));
                    return CurveLoop.Create(cs);
                }
                Floor.Create(doc, new List<CurveLoop> { Rect(fpA[0], fpA[1], fpA[2], fpA[3]) }, fGF.Id, levels["GF"].Id);
                var ffOuter = Poly(P(0, 0), P(bal[0], 0), P(bal[0], bal[1]), P(bal[2], bal[1]), P(bal[2], 0), P(fpA[2], 0), P(fpA[2], fpA[3]), P(0, fpA[3]));
                Floor.Create(doc, new List<CurveLoop> { ffOuter, Rect(hole[0], hole[1], hole[2], hole[3]) }, fFF.Id, levels["FF"].Id);

                // site: lawn everywhere except the building, driveway paving in front of parking + path to entrance
                var site = model.GetProperty("site");
                var off = A(site, "off");
                double sx0 = -off[0], sy0 = -off[1], sx1 = sx0 + D(site, "w"), sy1 = sy0 + D(site, "d");
                var lawn = Floor.Create(doc, new List<CurveLoop> { Rect(sx0, sy0, sx1, sy1), Rect(-0.05, -0.05, fpA[2] + 0.05, fpA[3] + 0.05) }, fSite.Id, levels["GL"].Id);
                var drive = Floor.Create(doc, new List<CurveLoop> { Rect(sx0 + 0.5, sy0, 12.0, -0.05) }, fPave.Id, levels["GL"].Id);
                drive.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).Set(0.02);
                var path = Floor.Create(doc, new List<CurveLoop> { Rect(14.0, sy0, 19.5, -3.0) }, fPave.Id, levels["GL"].Id);
                path.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).Set(0.02);
                // entrance steps up to plinth (+1'-6") in front of main door D1
                var s1 = Floor.Create(doc, new List<CurveLoop> { Rect(14.0, -3.0, 19.5, -0.05) }, fStep.Id, levels["GL"].Id);
                s1.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).Set(0.5);
                var s2 = Floor.Create(doc, new List<CurveLoop> { Rect(14.0, -2.0, 19.5, -0.05) }, fStep.Id, levels["GL"].Id);
                s2.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).Set(1.0);
                // parking ramp-in: paved apron raised to plinth inside the car parking
                var s3 = Floor.Create(doc, new List<CurveLoop> { Rect(14.0, -1.0, 19.5, -0.05) }, fStep.Id, levels["GL"].Id);
                s3.get_Parameter(BuiltInParameter.FLOOR_HEIGHTABOVELEVEL_PARAM).Set(1.5);
            });

            // ---------------- doors, windows, openings
            var opens = model.GetProperty("openings").EnumerateArray().ToList();
            var symCache = new Dictionary<string, FamilySymbol>();
            var allSyms = new FilteredElementCollector(doc).OfClass(typeof(FamilySymbol)).Cast<FamilySymbol>().ToList();
            List<FamilySymbol> Cat(BuiltInCategory c) => allSyms.Where(s => s.Category != null && s.Category.Id.Value == (long)c).ToList();
            var doorSyms = Cat(BuiltInCategory.OST_Doors);
            var winSyms = Cat(BuiltInCategory.OST_Windows);
            Log.Add("door families: " + string.Join(", ", doorSyms.Select(s => s.FamilyName).Distinct()));
            Log.Add("window families: " + string.Join(", ", winSyms.Select(s => s.FamilyName).Distinct()));

            FamilySymbol Pick(List<FamilySymbol> syms, params string[] prefs)
            {
                foreach (var p in prefs)
                {
                    var s = syms.FirstOrDefault(x => x.FamilyName.IndexOf(p, StringComparison.OrdinalIgnoreCase) >= 0);
                    if (s != null) return s;
                }
                return syms.FirstOrDefault();
            }
            bool SetLen(Element e, double v, params BuiltInParameter[] bips)
            {
                foreach (var b in bips)
                {
                    var p = e.get_Parameter(b);
                    if (p != null && !p.IsReadOnly && p.StorageType == StorageType.Double) { p.Set(v); return true; }
                }
                return false;
            }
            FamilySymbol Sym(string tag, string kind, double w, double h)
            {
                string key = tag + "_" + w + "x" + h;
                if (symCache.TryGetValue(key, out var s)) return s;
                FamilySymbol baseSym;
                if (kind == "door")
                    baseSym = tag.StartsWith("SD") ? Pick(doorSyms, "Double-Glass", "Glass", "Double", "Sliding")
                            : tag == "D1" ? Pick(doorSyms, "Panel", "Double-Panel", "Single-Flush", "Flush")
                            : Pick(doorSyms, "Single-Flush", "Flush", "Single");
                else
                    baseSym = tag == "V" ? Pick(winSyms, "Fixed", "Awning", "Casement")
                            : Pick(winSyms, "Slider", "Sliding", "Casement", "Double Hung", "Fixed");
                if (baseSym == null) throw new Exception("no " + kind + " family in template");
                string name = tag + " " + FormatFtIn(w) + " x " + FormatFtIn(h);
                var existing = allSyms.FirstOrDefault(x => x.FamilyName == baseSym.FamilyName && x.Name == name);
                s = existing ?? (FamilySymbol)baseSym.Duplicate(name);
                if (!SetLen(s, w, BuiltInParameter.DOOR_WIDTH, BuiltInParameter.WINDOW_WIDTH, BuiltInParameter.FAMILY_WIDTH_PARAM, BuiltInParameter.FURNITURE_WIDTH))
                    s.LookupParameter("Width")?.Set(w);
                if (!SetLen(s, h, BuiltInParameter.DOOR_HEIGHT, BuiltInParameter.WINDOW_HEIGHT, BuiltInParameter.FAMILY_HEIGHT_PARAM, BuiltInParameter.GENERIC_HEIGHT))
                    s.LookupParameter("Height")?.Set(h);
                try { s.get_Parameter(BuiltInParameter.ALL_MODEL_TYPE_MARK)?.Set(tag); } catch { }
                if (!s.IsActive) s.Activate();
                symCache[key] = s;
                return s;
            }

            int nDoor = 0, nWin = 0, nOpen = 0;
            Tx(doc, "openings", () =>
            {
                foreach (var o in opens)
                {
                    string fl = Str(o, "floor"), tag = Str(o, "tag"), kind = Str(o, "kind"), orient = Str(o, "orient");
                    var pt = A(o, "pt");
                    double w = D(o, "w"), h = D(o, "h"), sill = D(o, "sill");
                    var host = walls.Where(r => r.Floor == fl).OrderBy(r => DistToSeg(P(pt[0], pt[1]), r.P, r.Q)).First();
                    if (DistToSeg(P(pt[0], pt[1]), host.P, host.Q) > 0.2) { Log.Add("no host wall for " + tag + " at " + pt[0] + "," + pt[1]); continue; }
                    var lvl = levels[fl];
                    try
                    {
                        if (kind == "opening")
                        {
                            var dir = orient == "h" ? XYZ.BasisX : XYZ.BasisY;
                            var c = P(pt[0], pt[1], lvl.Elevation);
                            doc.Create.NewOpening(host.Wall, c - dir * (w / 2), c + dir * (w / 2) + XYZ.BasisZ * h);
                            nOpen++;
                            continue;
                        }
                        var sym = Sym(tag, kind, w, h);
                        var fi = doc.Create.NewFamilyInstance(P(pt[0], pt[1], lvl.Elevation), sym, host.Wall, lvl, StructuralType.NonStructural);
                        if (kind == "window")
                        {
                            fi.get_Parameter(BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM)?.Set(sill);
                            nWin++;
                        }
                        else
                        {
                            fi.get_Parameter(BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM)?.Set(0.0);
                            nDoor++;
                        }
                        if (fl == "FF" && nDoor + nWin < 400) { doc.Regenerate(); var lp = (fi.Location as LocationPoint)?.Point; if (tag.StartsWith("SD")) Log.Add(tag + " z=" + lp?.Z + " sill=" + fi.get_Parameter(BuiltInParameter.INSTANCE_SILL_HEIGHT_PARAM)?.AsDouble()); }
                        try { fi.get_Parameter(BuiltInParameter.ALL_MODEL_INSTANCE_COMMENTS).Set(Str(o, "desc")); } catch { }
                        fi.get_Parameter(BuiltInParameter.ALL_MODEL_MARK)?.Set(fl + "-" + tag + "-" + (nDoor + nWin));
                        // swing side: +1 opens toward +y (h wall) / +x (v wall)
                        int swing = o.GetProperty("swing").GetInt32();
                        if (kind == "door" && swing != 0)
                        {
                            doc.Regenerate();
                            var want = (orient == "h" ? XYZ.BasisY : XYZ.BasisX) * swing;
                            // Revit doors swing away from their facing direction
                            if (fi.FacingOrientation.DotProduct(want) > 0 && fi.CanFlipFacing) fi.flipFacing();
                            if (Str(o, "hinge") == "b" && fi.CanFlipHand) fi.flipHand();
                        }
                        if (kind == "window")
                        {
                            // exterior side of windows faces outward from the building centre
                            doc.Regenerate();
                            var outward = P(pt[0] - 18, pt[1] - 25);
                            if (fi.FacingOrientation.DotProduct(outward) < 0 && fi.CanFlipFacing) fi.flipFacing();
                        }
                    }
                    catch (Exception ex) { Log.Add("opening " + fl + " " + tag + " failed: " + ex.Message); }
                }
            });
            Log.Add($"placed doors={nDoor} windows={nWin} wall-openings={nOpen}");

            // ---------------- stair
            BuildStair(doc, model, levels, mGranite);

            // ---------------- railings (front cantilever balcony, covered balcony, stair void on FF)
            Tx(doc, "railings", () =>
            {
                var rt = new FilteredElementCollector(doc).OfClass(typeof(RailingType)).Cast<RailingType>()
                    .OrderBy(r => r.Name.Contains("Glass") ? 0 : r.Name.Contains("Pipe") ? 1 : 2).FirstOrDefault();
                if (rt == null) { Log.Add("no railing type"); return; }
                Log.Add("railing type: " + rt.Name);
                void Rail(params XYZ[] pts)
                {
                    var cs = new List<Curve>();
                    for (int i = 0; i + 1 < pts.Length; i++) cs.Add(Line.CreateBound(pts[i], pts[i + 1]));
                    Railing.Create(doc, CurveLoop.Create(cs), rt.Id, levels["FF"].Id);
                }
                double i0 = 0.25;
                Rail(P(bal[0] + i0, 0), P(bal[0] + i0, bal[1] + i0), P(bal[2] - i0, bal[1] + i0), P(bal[2] - i0, 0));
                Rail(P(35.75, 32.2), P(35.75, 41.8));
                // guard rail along the stair void edge at first floor (y = hole start)
                Rail(P(6.2, hole[1] + 0.1), P(hole[2] - 0.1, hole[1] + 0.1));
                Rail(P(6.1, hole[1] + 0.1), P(6.1, hole[3] - 6.3));
            });

            // ---------------- rooms
            Tx(doc, "rooms", () =>
            {
                foreach (var r in model.GetProperty("rooms").EnumerateArray())
                {
                    var c = A(r, "c");
                    var fl = Str(r, "floor");
                    try
                    {
                        var room = doc.Create.NewRoom(levels[fl], new UV(c[0], c[1]));
                        room.Name = Str(r, "name");
                        room.Number = (fl == "GF" ? "G" : "F") + (room.Id.Value % 1000);
                        doc.Create.NewRoomTag(new LinkElementId(room.Id), new UV(c[0], c[1]), plans[fl].Id);
                    }
                    catch (Exception ex) { Log.Add("room " + Str(r, "name") + ": " + ex.Message); }
                }
            });

            // ---------------- 3D views
            Tx(doc, "views", () =>
            {
                var t3 = new FilteredElementCollector(doc).OfClass(typeof(ViewFamilyType)).Cast<ViewFamilyType>().First(v => v.ViewFamily == ViewFamily.ThreeDimensional);
                var v1 = View3D.CreateIsometric(doc, t3.Id);
                v1.Name = "WALKTHROUGH 3D";
                v1.DetailLevel = ViewDetailLevel.Fine;
                v1.DisplayStyle = DisplayStyle.Shading;
                var v2 = View3D.CreateIsometric(doc, t3.Id);
                v2.Name = "3D - FRONT (ROAD SIDE)";
                v2.DetailLevel = ViewDetailLevel.Fine;
                v2.DisplayStyle = DisplayStyle.ShadingWithEdges;
                // look from the road side (y<0), above, toward the back-right
                v2.SetOrientation(new ViewOrientation3D(P(-45, -70, 55), new XYZ(0.45, 0.65, -0.4).Normalize().CrossProduct(XYZ.BasisZ).CrossProduct(new XYZ(0.45, 0.65, -0.4).Normalize()).Normalize(), new XYZ(0.45, 0.65, -0.4).Normalize()));
                var v3 = View3D.CreateIsometric(doc, t3.Id);
                v3.Name = "3D - SECTION BOX GF";
                v3.DisplayStyle = DisplayStyle.ShadingWithEdges;
                v3.IsSectionBoxActive = true;
                v3.SetSectionBox(new BoundingBoxXYZ { Min = P(-3, -7, -1), Max = P(39, 53, FF - 3) });
                var v4 = View3D.CreateIsometric(doc, t3.Id);
                v4.Name = "3D - SECTION BOX FF";
                v4.DisplayStyle = DisplayStyle.ShadingWithEdges;
                v4.IsSectionBoxActive = true;
                v4.SetSectionBox(new BoundingBoxXYZ { Min = P(-3, -7, -1), Max = P(39, 53, TER - 3) });
                foreach (var vp in plans.Values) { try { vp.get_Parameter(BuiltInParameter.VIEW_SCALE)?.Set(96); } catch { } }
            });

            var opts = new SaveAsOptions { OverwriteExistingFile = true };
            Directory.CreateDirectory(Path.GetDirectoryName(outPath));
            doc.SaveAs(outPath, opts);
            doc.Close(false);
            if (req.TryGetProperty("activate", out var act) && act.GetBoolean())
            {
                var ui = uiapp.OpenAndActivateDocument(outPath);
                var adoc = ui.Document;
                var terLevel = new FilteredElementCollector(adoc).OfClass(typeof(Level)).Cast<Level>().OrderBy(l => l.Elevation).Last();
                var roofType = new FilteredElementCollector(adoc).OfClass(typeof(RoofType)).Cast<RoofType>().First(r => r.Name.StartsWith("TERRACE"));
                var terPlan = new FilteredElementCollector(adoc).OfClass(typeof(ViewPlan)).Cast<ViewPlan>().First(v => !v.IsTemplate && v.GenLevel != null && v.GenLevel.Id == terLevel.Id);
                ui.ActiveView = terPlan;
                Roof(uiapp);
                foreach (var bv in new FilteredElementCollector(adoc).OfClass(typeof(ViewPlan)).Cast<ViewPlan>().Where(x => !x.IsTemplate && x.Name.Contains("Basement")).Select(x => x.Id).ToList()) Tx(adoc, "del view", () => adoc.Delete(bv));
                adoc.Save();
                var v = new FilteredElementCollector(ui.Document).OfClass(typeof(View3D)).Cast<View3D>().FirstOrDefault(x => x.Name == "3D - FRONT (ROAD SIDE)");
                if (v != null) ui.ActiveView = v;
            }
            return new { saved = outPath };
        }

        static object Roof(UIApplication uiapp)
        {
            var adoc = uiapp.ActiveUIDocument.Document;
            var terLevel = new FilteredElementCollector(adoc).OfClass(typeof(Level)).Cast<Level>().OrderBy(l => l.Elevation).Last();
            var types = new FilteredElementCollector(adoc).OfClass(typeof(RoofType)).Cast<RoofType>().ToList();
            Log.Add("roof types: " + string.Join("; ", types.Select(t => t.FamilyName + "/" + t.Name)));
            foreach (var rt in types.OrderBy(t => t.Name.StartsWith("TERRACE") ? 0 : 1))
            {
                bool ok = false;
                Tx(adoc, "roof " + rt.Name, () =>
                {
                    var ca = new CurveArray();
                    var pts = new[] { P(0, 0, terLevel.Elevation), P(36, 0, terLevel.Elevation), P(36, 50, terLevel.Elevation), P(0, 50, terLevel.Elevation) };
                    for (int i = 0; i < 4; i++) ca.Append(Line.CreateBound(pts[i], pts[(i + 1) % 4]));
                    var mca = new ModelCurveArray();
                    var roof = adoc.Create.NewFootPrintRoof(ca, terLevel, rt, out mca);
                    foreach (ModelCurve mc in mca) roof.set_DefinesSlope(mc, false);
                    roof.get_Parameter(BuiltInParameter.ROOF_LEVEL_OFFSET_PARAM)?.Set(-0.5);
                    ok = true;
                });
                if (ok) { Log.Add("roof created with " + rt.Name); return "ok"; }
            }
            return "failed";
        }

        static void BuildStair(Document doc, JsonElement model, Dictionary<string, Level> levels, ElementId mat)
        {
            var st = model.GetProperty("stair");
            int risers = st.GetProperty("risers").GetInt32();
            double tread = D(st, "tread"), width = D(st, "width"), x1 = D(st, "x_flight1"), x2 = D(st, "x_flight2"), y0 = D(st, "y_start");
            int r1 = risers / 2;               // risers in flight 1
            int t1 = r1 - 1;                   // treads in flight 1
            double run = t1 * tread;
            try
            {
                using var scope = new StairsEditScope(doc, "Stair");
                var sid = scope.Start(levels["GF"].Id, levels["FF"].Id);
                using (var t = new Transaction(doc, "stair runs"))
                {
                    t.Start();
                    var stairs = doc.GetElement(sid) as Stairs;
                    stairs.DesiredRisersNumber = risers;
                    try { stairs.ActualTreadDepth = tread; } catch (Exception ex) { Log.Add("tread depth: " + ex.Message); }
                    StairsRun runA = null; double zBase = 0;
                    foreach (var zc in new[] { 0.0, levels["GF"].Elevation })
                    {
                        try { runA = StairsRun.CreateStraightRun(doc, sid, Line.CreateBound(P(x1, y0, zc), P(x1, y0 + run, zc)), StairsRunJustification.Center); zBase = zc; break; }
                        catch (Exception ex) { Log.Add("runA z=" + zc + ": " + ex.Message); }
                    }
                    if (runA == null) throw new Exception("could not create flight 1");
                    runA.ActualRunWidth = width;
                    Log.Add("runA base=" + runA.BaseElevation + " top=" + runA.TopElevation + " risers=" + runA.ActualRisersNumber);
                    double zTop = runA.TopElevation + (zBase > 0 && runA.TopElevation < zBase ? zBase : 0);
                    StairsRun runB = null;
                    foreach (var zc in new[] { zBase + runA.TopElevation, zTop })
                    {
                        try { runB = StairsRun.CreateStraightRun(doc, sid, Line.CreateBound(P(x2, y0 + run, zc), P(x2, y0, zc)), StairsRunJustification.Center); break; }
                        catch (Exception ex) { Log.Add("runB z=" + zc + ": " + ex.Message); }
                    }
                    if (runB == null) throw new Exception("could not create flight 2");
                    runB.ActualRunWidth = width;
                    StairsLanding.CreateAutomaticLanding(doc, runA.Id, runB.Id);
                    t.Commit();
                }
                scope.Commit(new Quiet());
                Log.Add("stair created, risers=" + risers);
                Tx(doc, "stair railings", () =>
                {
                    var rt = new FilteredElementCollector(doc).OfClass(typeof(RailingType)).Cast<RailingType>().FirstOrDefault();
                    if (rt != null) Railing.Create(doc, sid, rt.Id, RailingPlacementPosition.Treads);
                });
            }
            catch (Exception ex) { Log.Add("stair FAILED: " + ex.Message); }
        }

        static double DistToSeg(XYZ p, XYZ a, XYZ b)
        {
            var ab = b - a; var t = Math.Max(0, Math.Min(1, (p - a).DotProduct(ab) / ab.DotProduct(ab)));
            return (a + ab * t - p).GetLength();
        }

        static string FormatFtIn(double v)
        {
            int inches = (int)Math.Round(v * 12);
            return (inches / 12) + "'-" + (inches % 12) + "\"";
        }

        // ------------------------------------------------------------------ exports
        static object ExportFbx(Document doc, string folder, string name, string viewName)
        {
            var v = new FilteredElementCollector(doc).OfClass(typeof(View3D)).Cast<View3D>().First(x => x.Name == viewName);
            using (var tt = new Transaction(doc, "style")) { tt.Start(); v.DisplayStyle = DisplayStyle.Realistic; tt.Commit(); }
            var vs = new ViewSet(); vs.Insert(v);
            Directory.CreateDirectory(folder);
            var o = new FBXExportOptions { LevelsOfDetailValue = 15, UseLevelsOfDetail = false, WithoutBoundaryEdges = true, StopOnError = false };
            bool ok = doc.Export(folder, name, vs, o);
            return new { ok, file = Path.Combine(folder, name + ".fbx") };
        }

        static object ExportIfc(Document doc, string folder, string name)
        {
            Directory.CreateDirectory(folder);
            using var t = new Transaction(doc, "ifc");
            t.Start();
            var o = new IFCExportOptions { FileVersion = IFCVersion.IFC4, ExportBaseQuantities = true };
            doc.Export(folder, name + ".ifc", o);
            t.RollBack();
            return Path.Combine(folder, name + ".ifc");
        }

        static object ExportImages(Document doc, JsonElement req)
        {
            string folder = Str(req, "folder");
            Directory.CreateDirectory(folder);
            var names = req.GetProperty("views").EnumerateArray().Select(x => x.GetString()).ToList();
            var all = new FilteredElementCollector(doc).OfClass(typeof(View)).Cast<View>().Where(v => !v.IsTemplate).ToList();
            var outFiles = new List<string>();
            foreach (var n in names)
            {
                var v = all.FirstOrDefault(x => x.Name == n);
                if (v == null) { Log.Add("no view " + n); continue; }
                var o = new ImageExportOptions
                {
                    ExportRange = ExportRange.SetOfViews,
                    FilePath = Path.Combine(folder, n.Replace("/", "-").Replace("\"", "").Replace("(", "").Replace(")", "")),
                    ZoomType = ZoomFitType.FitToPage,
                    PixelSize = req.TryGetProperty("px", out var px) ? px.GetInt32() : 1600,
                    HLRandWFViewsFileType = ImageFileType.PNG,
                    ShadowViewsFileType = ImageFileType.PNG,
                    ImageResolution = ImageResolution.DPI_150,
                };
                o.SetViewsAndSheets(new List<ElementId> { v.Id });
                doc.ExportImage(o);
                outFiles.Add(o.FilePath);
            }
            return outFiles;
        }
    }
}
