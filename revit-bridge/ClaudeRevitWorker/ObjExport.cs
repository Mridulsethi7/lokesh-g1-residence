// Writes the visible geometry of a 3D view to OBJ + MTL (metres, Z up),
// one OBJ object per Revit element, with real Revit material names and colours.
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Text;
using Autodesk.Revit.DB;

namespace ClaudeRevitWorker
{
    public static class ObjExport
    {
        public static object Run(Document doc, string path, string viewName)
        {
            var v = new FilteredElementCollector(doc).OfClass(typeof(View3D)).Cast<View3D>().First(x => x.Name == viewName);
            var ctx = new Ctx(doc, path);
            var ex = new CustomExporter(doc, ctx) { IncludeGeometricObjects = false, ShouldStopOnError = false };
            ex.Export(v);
            return new { path, objects = ctx.Objects, materials = ctx.Mats.Count, vertices = ctx.VCount };
        }

        class Ctx : IExportContext
        {
            readonly Document _doc;
            readonly StreamWriter _w;
            readonly string _mtlPath;
            readonly Stack<Transform> _tf = new Stack<Transform>();
            public readonly Dictionary<string, (Color c, int t)> Mats = new Dictionary<string, (Color, int)>();
            string _mat = "Default";
            string _lastMat = null;
            public int Objects, VCount;
            const double FT = 0.3048;
            static readonly CultureInfo IC = CultureInfo.InvariantCulture;

            public Ctx(Document doc, string path)
            {
                _doc = doc;
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                _w = new StreamWriter(path, false, new UTF8Encoding(false));
                _mtlPath = Path.ChangeExtension(path, ".mtl");
                _w.WriteLine("mtllib " + Path.GetFileName(_mtlPath));
                _tf.Push(Transform.Identity);
            }

            public bool Start() => true;
            public void Finish()
            {
                _w.Close();
                using var m = new StreamWriter(_mtlPath, false, new UTF8Encoding(false));
                foreach (var kv in Mats)
                {
                    var c = kv.Value.c;
                    m.WriteLine("newmtl " + kv.Key);
                    m.WriteLine(string.Format(IC, "Kd {0:0.###} {1:0.###} {2:0.###}", c.Red / 255.0, c.Green / 255.0, c.Blue / 255.0));
                    m.WriteLine(string.Format(IC, "d {0:0.###}", 1 - kv.Value.t / 100.0));
                    m.WriteLine();
                }
            }
            public bool IsCanceled() => false;
            public RenderNodeAction OnViewBegin(ViewNode node) => RenderNodeAction.Proceed;
            public void OnViewEnd(ElementId elementId) { }

            public RenderNodeAction OnElementBegin(ElementId id)
            {
                var e = _doc.GetElement(id);
                if (e == null || e.Category == null) return RenderNodeAction.Skip;
                if (e is Level || e.Category.Id.Value == (long)BuiltInCategory.OST_Levels) return RenderNodeAction.Skip;
                string type = (_doc.GetElement(e.GetTypeId()) as ElementType)?.Name ?? e.Name;
                string fam = (e as FamilyInstance)?.Symbol?.FamilyName ?? "";
                _w.WriteLine("o " + Clean(e.Category.Name + "|" + fam + "|" + type + "|" + id.Value));
                _lastMat = null;
                Objects++;
                return RenderNodeAction.Proceed;
            }
            public void OnElementEnd(ElementId id) { }

            public RenderNodeAction OnInstanceBegin(InstanceNode node) { _tf.Push(_tf.Peek().Multiply(node.GetTransform())); return RenderNodeAction.Proceed; }
            public void OnInstanceEnd(InstanceNode node) => _tf.Pop();
            public RenderNodeAction OnLinkBegin(LinkNode node) => RenderNodeAction.Skip;
            public void OnLinkEnd(LinkNode node) { }
            public RenderNodeAction OnFaceBegin(FaceNode node) => RenderNodeAction.Proceed;
            public void OnFaceEnd(FaceNode node) { }
            public void OnRPC(RPCNode node) { }
            public void OnLight(LightNode node) { }

            public void OnMaterial(MaterialNode node)
            {
                string name = "Default";
                if (node.MaterialId != ElementId.InvalidElementId)
                    name = (_doc.GetElement(node.MaterialId) as Material)?.Name ?? "Default";
                name = Clean(name);
                if (!Mats.ContainsKey(name)) Mats[name] = (node.Color, (int)Math.Round(node.Transparency * 100));
                _mat = name;
            }

            public void OnPolymesh(PolymeshTopology pm)
            {
                if (_lastMat != _mat) { _w.WriteLine("usemtl " + _mat); _lastMat = _mat; }
                var t = _tf.Peek();
                int baseIdx = VCount;
                foreach (var p0 in pm.GetPoints())
                {
                    var p = t.OfPoint(p0);
                    _w.WriteLine(string.Format(IC, "v {0:0.#####} {1:0.#####} {2:0.#####}", p.X * FT, p.Y * FT, p.Z * FT));
                }
                VCount += pm.NumberOfPoints;
                foreach (var f in pm.GetFacets())
                    _w.WriteLine("f " + (baseIdx + f.V1 + 1) + " " + (baseIdx + f.V2 + 1) + " " + (baseIdx + f.V3 + 1));
            }

            static string Clean(string s) => new string(s.Select(ch => char.IsLetterOrDigit(ch) || "|-_.+".IndexOf(ch) >= 0 ? ch : '_').ToArray());
        }
    }
}
