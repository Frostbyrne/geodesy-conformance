import com.google.gson.JsonObject;
import org.locationtech.proj4j.*;

// Proj4J (proj4-port lineage). Geographic coordinates are lon/lat in degrees in Proj4J's API.
public class Proj4jBackend implements Harness.Backend {
    final String prefer;
    final CRSFactory crsf = new CRSFactory();
    final CoordinateTransformFactory ctf = new CoordinateTransformFactory();

    Proj4jBackend(String prefer) {
        if (!prefer.equals("epsg") && !prefer.equals("proj4")) throw new IllegalArgumentException("prefer must be epsg|proj4");
        this.prefer = prefer;
    }

    static String version() {
        String v = CRSFactory.class.getPackage().getImplementationVersion();
        return v != null ? v : "1.5.0";
    }

    public JsonObject info() {
        JsonObject o = new JsonObject();
        o.addProperty("impl", "Proj4J " + version() + " (org.locationtech.proj4j, proj4j-epsg " + version() + "; Temurin " + System.getProperty("java.version") + ")");
        o.addProperty("lineage", "proj4-port");
        o.addProperty("config", "prefer=" + prefer);
        return o;
    }

    public String[] order() {
        return prefer.equals("epsg") ? new String[]{"epsg", "proj4"} : new String[]{"proj4", "epsg"};
    }

    CoordinateReferenceSystem crs(String form, String def) {
        if (form.equals("epsg")) return crsf.createFromName(def);
        return crsf.createFromParameters(null, def);
    }

    public Object build(String form, String a, String b, boolean want3d) {
        return ctf.createTransform(crs(form, a), crs(form, b));
    }

    public double[] apply(Object t, double[] p) {
        CoordinateTransform ct = (CoordinateTransform) t;
        ProjCoordinate src = p.length >= 3 ? new ProjCoordinate(p[0], p[1], p[2]) : new ProjCoordinate(p[0], p[1]);
        ProjCoordinate dst = new ProjCoordinate();
        ct.transform(src, dst);
        if (p.length >= 3) return new double[]{dst.x, dst.y, dst.z};
        return new double[]{dst.x, dst.y};
    }
}
