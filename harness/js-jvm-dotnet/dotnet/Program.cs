// geodesy-conformance harness: ProjNet (independent lineage; reads WKT1 only).
// argv: <defsDir> epsgwkt|proj4wkt
//   epsgwkt : EPSG codes -> WKT1 from defs/epsg_wkt1.json (projinfo --boundcrs-to-wgs84 export)
//   proj4wkt: proj4 strings -> WKT1 from defs/proj4_wkt1.json (projinfo export)
// A case-supplied "wkt" on both sides is always preferred. JSON lines in/out, never crashes.
// ProjNet geographic coordinates are lon/lat degrees (x=lon, y=lat), so no axis swapping is needed.
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using ProjNet.CoordinateSystems;
using ProjNet.CoordinateSystems.Transformations;

static class Program
{
    static readonly Dictionary<string, MathTransform> Cache = new();
    static readonly Dictionary<string, string> Rejects = new();
    static readonly CoordinateSystemFactory Csf = new();
    static readonly CoordinateTransformationFactory Ctf = new();
    static Dictionary<string, string> Table = new();
    static string Mode = "", TableForm = "", TableMeta = "";

    static string Trunc(Exception e, int n)
    {
        var m = (e.GetType().Name + ": " + e.Message).Replace('\n', ' ');
        return m.Length > n ? m.Substring(0, n) : m;
    }

    static string Str(JsonObject o, string k)
    {
        if (o == null || !o.TryGetPropertyValue(k, out var v) || v == null) return null;
        if (v.GetValueKind() != JsonValueKind.String) return null;
        var s = v.GetValue<string>();
        return string.IsNullOrEmpty(s) ? null : s;
    }

    static JsonNode Info()
    {
        var asm = typeof(CoordinateSystemFactory).Assembly;
        var ver = asm.GetCustomAttributes(typeof(System.Reflection.AssemblyInformationalVersionAttribute), false)
            .OfType<System.Reflection.AssemblyInformationalVersionAttribute>().FirstOrDefault()?.InformationalVersion
            ?? asm.GetName().Version?.ToString();
        return new JsonObject
        {
            ["impl"] = $"ProjNet {ver} (.NET {Environment.Version})",
            ["lineage"] = "independent",
            ["config"] = $"{Mode}: {TableForm} -> WKT1 via {TableMeta}"
        };
    }

    static JsonNode Handle(JsonObject req)
    {
        var op = Str(req, "op");
        if (op == "info") return Info();
        if (op != "transform") return new JsonObject { ["error"] = "bad op" };
        var s = req["src"] as JsonObject;
        var d = req["dst"] as JsonObject;
        string form = null, a = null, b = null;
        if (Str(s, "wkt") != null && Str(d, "wkt") != null) { form = "wkt"; a = Str(s, "wkt"); b = Str(d, "wkt"); }
        else
        {
            var ks = Str(s, TableForm); var kd = Str(d, TableForm);
            if (ks != null && kd != null && Table.TryGetValue(ks, out var ws) && Table.TryGetValue(kd, out var wd))
            { form = TableForm; a = ws; b = wd; }
        }
        if (form == null) return new JsonObject { ["error"] = "unsupported_form" };
        var key = a + "\u0001" + b;
        if (!Cache.TryGetValue(key, out var mt))
        {
            if (!Rejects.TryGetValue(key, out var rej))
            {
                try
                {
                    var cs1 = Csf.CreateFromWkt(a);
                    var cs2 = Csf.CreateFromWkt(b);
                    mt = Ctf.CreateFromCoordinateSystems(cs1, cs2).MathTransform;
                    Cache[key] = mt;
                }
                catch (Exception e) { rej = Trunc(e, 300); Rejects[key] = rej; }
            }
            if (mt == null) return new JsonObject { ["error"] = "reject:" + rej, ["used"] = form };
        }
        var outArr = new JsonArray();
        var pts = req["pts"] as JsonArray ?? new JsonArray();
        foreach (var pn in pts)
        {
            try
            {
                var pa = (JsonArray)pn;
                double x = pa[0].GetValue<double>(), y = pa[1].GetValue<double>();
                double[] r;
                if (pa.Count >= 3)
                {
                    double z = pa[2].GetValue<double>();
                    mt.Transform(ref x, ref y, ref z);
                    r = new[] { x, y, z };
                }
                else
                {
                    mt.Transform(ref x, ref y);
                    r = new[] { x, y };
                }
                if (r.Any(v => !double.IsFinite(v))) { outArr.Add("err:non-finite result"); continue; }
                var ra = new JsonArray();
                foreach (var v in r) ra.Add(v);
                outArr.Add(ra);
            }
            catch (Exception e) { outArr.Add("err:" + Trunc(e, 200)); }
        }
        return new JsonObject { ["r"] = outArr, ["used"] = form };
    }

    static int Main(string[] args)
    {
        var stdout = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = false };
        string initError = null;
        try
        {
            if (args.Length < 2 || (args[1] != "epsgwkt" && args[1] != "proj4wkt"))
                throw new ArgumentException("usage: ProjNetHarness <defsDir> epsgwkt|proj4wkt");
            Mode = args[1];
            TableForm = Mode == "epsgwkt" ? "epsg" : "proj4";
            var file = Path.Combine(args[0], Mode == "epsgwkt" ? "epsg_wkt1.json" : "proj4_wkt1.json");
            var root = JsonNode.Parse(File.ReadAllText(file)) as JsonObject;
            foreach (var kv in (JsonObject)root["defs"]) Table[kv.Key] = kv.Value.GetValue<string>();
            var meta = root["_meta"] as JsonObject;
            TableMeta = $"projinfo {meta?["PROJ.VERSION"]}, EPSG {meta?["EPSG.VERSION"]} ({Path.GetFileName(file)})";
        }
        catch (Exception e) { initError = Trunc(e, 300); Console.Error.WriteLine("init failed: " + initError); }

        string line;
        while ((line = Console.In.ReadLine()) != null)
        {
            line = line.Trim();
            if (line.Length == 0) continue;
            JsonNode resp;
            try
            {
                var req = JsonNode.Parse(line) as JsonObject;
                if (initError != null && Str(req, "op") != "info") resp = new JsonObject { ["error"] = "harness:init failed: " + initError };
                else resp = Handle(req);
            }
            catch (Exception e) { resp = new JsonObject { ["error"] = "harness:" + Trunc(e, 300) }; }
            stdout.Write(resp.ToJsonString());
            stdout.Write('\n');
            stdout.Flush();
        }
        return 0;
    }
}
