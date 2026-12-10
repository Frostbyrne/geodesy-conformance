// proj4j 1.5.0: inverse of the ellipsoidal equatorial stereographic (+proj=stere, lat_0=0) returns (0,0) for every point.
// Run: java -cp proj4j-1.5.0.jar Proj4jStereEquator.java
import org.locationtech.proj4j.*;
public class Proj4jStereEquator {
    public static void main(String[] a) {
        CRSFactory f = new CRSFactory();
        CoordinateReferenceSystem ll = f.createFromParameters("ll", "+proj=longlat +ellps=GRS80");
        CoordinateTransformFactory ctf = new CoordinateTransformFactory();
        for (String def : new String[] {"+proj=stere +ellps=GRS80", "+proj=stere +lat_0=20 +ellps=GRS80"}) {
            CoordinateReferenceSystem st = f.createFromParameters("st", def);
            ProjCoordinate fwd = new ProjCoordinate(), inv = new ProjCoordinate();
            ctf.createTransform(ll, st).transform(new ProjCoordinate(17.927005501, -8.807361890), fwd);
            ctf.createTransform(st, ll).transform(new ProjCoordinate(2000000, -1000000), inv);
            System.out.printf("%-36s fwd(17.927005501,-8.807361890)=%.3f %.3f  inv(2000000,-1000000)=%.9f %.9f%n",
                              def, fwd.x, fwd.y, inv.x, inv.y);
        }
        // PROJ 9.8.1 cs2cs: +proj=stere +ellps=GRS80 inverse (2000000,-1000000) -> 17.927005501 -8.807361890
    }
}
