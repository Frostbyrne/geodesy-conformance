// geodesy-conformance JVM harness: Proj4J or GeoTools, one library configuration per process.
// argv: proj4j epsg|proj4      (Proj4J; EPSG codes via proj4j-epsg's bundled table, or proj4 strings)
//       geotools               (GeoTools gt-referencing + gt-epsg-hsql; EPSG codes only,
//                               CRS.decode(code, longitudeFirst=true), CRS.findMathTransform(lenient=false))
// JSON lines in/out (see ../../../README.md "Harness protocol"). Never exits on bad input.
import com.google.gson.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class Harness {
    interface Backend {
        JsonObject info();
        String[] order();                       // definition forms to try, in preference order
        Object build(String form, String a, String b, boolean want3d) throws Exception; // reject on throw
        double[] apply(Object t, double[] p) throws Exception;   // per-point
    }

    static final Gson G = new GsonBuilder().serializeSpecialFloatingPointValues().create();
    static final Map<String, Object> cache = new HashMap<>();
    static final Map<String, String> rejectCache = new HashMap<>();

    static String str(JsonObject o, String k) {
        if (o == null || !o.has(k) || o.get(k).isJsonNull()) return null;
        String s = o.get(k).getAsString();
        return s.isEmpty() ? null : s;
    }

    static String trunc(Throwable e, int n) {
        String m = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage());
        m = m.replace('\n', ' ');
        return m.length() > n ? m.substring(0, n) : m;
    }

    static JsonObject handle(Backend be, JsonObject req) {
        JsonObject resp = new JsonObject();
        String op = str(req, "op");
        if ("info".equals(op)) return be.info();
        if (!"transform".equals(op)) { resp.addProperty("error", "bad op"); return resp; }
        JsonObject s = req.has("src") && req.get("src").isJsonObject() ? req.getAsJsonObject("src") : null;
        JsonObject d = req.has("dst") && req.get("dst").isJsonObject() ? req.getAsJsonObject("dst") : null;
        String form = null, a = null, b = null;
        for (String f : be.order()) {
            if (str(s, f) != null && str(d, f) != null) { form = f; a = str(s, f); b = str(d, f); break; }
        }
        if (form == null) { resp.addProperty("error", "unsupported_form"); return resp; }
        JsonArray pts = req.has("pts") ? req.getAsJsonArray("pts") : new JsonArray();
        boolean want3d = false;
        for (JsonElement p : pts) if (p.isJsonArray() && p.getAsJsonArray().size() >= 3) want3d = true;
        String key = form + "\u0001" + a + "\u0001" + b + "\u0001" + want3d;
        Object t = cache.get(key);
        if (t == null) {
            String rej = rejectCache.get(key);
            if (rej == null) {
                try { t = be.build(form, a, b, want3d); cache.put(key, t); }
                catch (Throwable e) { rej = trunc(e, 300); rejectCache.put(key, rej); }
            }
            if (t == null) {
                resp.addProperty("error", "reject:" + rej);
                resp.addProperty("used", form);
                return resp;
            }
        }
        JsonArray out = new JsonArray();
        for (JsonElement pe : pts) {
            try {
                JsonArray pa = pe.getAsJsonArray();
                double[] p = new double[pa.size()];
                for (int i = 0; i < p.length; i++) p[i] = pa.get(i).getAsDouble();
                double[] r = be.apply(t, p);
                boolean fin = true;
                for (double v : r) if (!Double.isFinite(v)) fin = false;
                if (!fin) { out.add("err:non-finite result"); continue; }
                JsonArray ra = new JsonArray();
                for (double v : r) ra.add(v);
                out.add(ra);
            } catch (Throwable e) {
                out.add("err:" + trunc(e, 200));
            }
        }
        resp.add("r", out);
        resp.addProperty("used", form);
        return resp;
    }

    public static void main(String[] args) throws Exception {
        // keep library logging off stdout
        java.util.logging.LogManager.getLogManager().reset();
        PrintStream realOut = new PrintStream(new FileOutputStream(FileDescriptor.out), false, StandardCharsets.UTF_8);
        System.setOut(new PrintStream(new FileOutputStream(FileDescriptor.err), true, StandardCharsets.UTF_8));
        Backend be;
        String lib = args.length > 0 ? args[0] : "";
        try {
            if (lib.equals("proj4j")) be = new Proj4jBackend(args.length > 1 ? args[1] : "epsg");
            else if (lib.equals("geotools")) be = new GeoToolsBackend();
            else throw new IllegalArgumentException("usage: Harness proj4j epsg|proj4 | geotools");
        } catch (Throwable e) {
            System.err.println("init failed: " + e);
            final String msg = trunc(e, 300);
            be = new Backend() {
                public JsonObject info() { JsonObject o = new JsonObject(); o.addProperty("impl", "init-failed"); o.addProperty("error", msg); return o; }
                public String[] order() { return new String[0]; }
                public Object build(String f, String a, String b, boolean w) { throw new RuntimeException(msg); }
                public double[] apply(Object t, double[] p) { throw new RuntimeException(msg); }
            };
        }
        BufferedReader in = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        String line;
        while ((line = in.readLine()) != null) {
            line = line.trim();
            if (line.isEmpty()) continue;
            JsonObject resp;
            try {
                resp = handle(be, JsonParser.parseString(line).getAsJsonObject());
            } catch (Throwable e) {
                resp = new JsonObject();
                resp.addProperty("error", "harness:" + trunc(e, 300));
            }
            realOut.println(G.toJson(resp));
            realOut.flush();
        }
    }
}
