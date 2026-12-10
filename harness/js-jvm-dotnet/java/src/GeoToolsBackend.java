import com.google.gson.JsonObject;
import org.geotools.api.metadata.citation.Citation;
import org.geotools.api.referencing.crs.CoordinateReferenceSystem;
import org.geotools.api.referencing.crs.GeographicCRS;
import org.geotools.api.referencing.operation.MathTransform;
import org.geotools.referencing.CRS;
import org.geotools.referencing.ReferencingFactoryFinder;
import org.geotools.referencing.crs.DefaultCompoundCRS;
import org.geotools.referencing.crs.DefaultVerticalCRS;
import org.geotools.util.factory.GeoTools;

import java.util.Collections;

// GeoTools gt-referencing + gt-epsg-hsql (independent lineage). EPSG codes only.
// CRS.decode(code, longitudeFirst=true) gives x=lon/easting, y=lat/northing.
// CRS.findMathTransform(src, dst, lenient=false): a datum change without Bursa-Wolf parameters is a reject.
public class GeoToolsBackend implements Harness.Backend {
    final String epsgEdition;

    GeoToolsBackend() throws Exception {
        System.setProperty("org.geotools.referencing.forceXY", "true");
        CRS.decode("EPSG:4326", true); // force EPSG database start-up here, not inside the first request
        String ed = "?";
        try {
            Citation c = ReferencingFactoryFinder.getCRSAuthorityFactory("EPSG", null).getVendor();
            Citation au = ReferencingFactoryFinder.getCRSAuthorityFactory("EPSG", null).getAuthority();
            ed = (au.getEdition() != null ? au.getEdition().toString() : "?");
        } catch (Throwable e) { /* informational only */ }
        epsgEdition = ed;
    }

    public JsonObject info() {
        JsonObject o = new JsonObject();
        o.addProperty("impl", "GeoTools " + GeoTools.getVersion() + " (gt-referencing + gt-epsg-hsql, EPSG dataset " + epsgEdition
                + "; Temurin " + System.getProperty("java.version") + ")");
        o.addProperty("lineage", "independent");
        o.addProperty("config", "epsg; longitudeFirst=true; lenient=false");
        return o;
    }

    public String[] order() { return new String[]{"epsg"}; }

    static CoordinateReferenceSystem promote(CoordinateReferenceSystem c, boolean want3d) {
        if (want3d && c instanceof GeographicCRS && c.getCoordinateSystem().getDimension() == 2) {
            return new DefaultCompoundCRS(Collections.singletonMap("name", c.getName().getCode() + " + ellipsoidal height"),
                    c, DefaultVerticalCRS.ELLIPSOIDAL_HEIGHT);
        }
        return c;
    }

    public Object build(String form, String a, String b, boolean want3d) throws Exception {
        CoordinateReferenceSystem s = promote(CRS.decode(a, true), want3d);
        CoordinateReferenceSystem d = promote(CRS.decode(b, true), want3d);
        return CRS.findMathTransform(s, d, false);
    }

    public double[] apply(Object t, double[] p) throws Exception {
        MathTransform mt = (MathTransform) t;
        int sd = mt.getSourceDimensions(), td = mt.getTargetDimensions();
        double[] in = new double[sd];
        for (int i = 0; i < sd; i++) in[i] = i < p.length ? p[i] : 0.0;
        double[] out = new double[td];
        mt.transform(in, 0, out, 0, 1);
        if (p.length >= 3 && sd == 2 && td == 2) return new double[]{out[0], out[1], p[2]}; // 2D->2D: height passes through (as PROJ)
        return out;
    }
}
