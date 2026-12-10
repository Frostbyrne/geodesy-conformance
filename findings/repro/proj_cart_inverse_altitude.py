"""PROJ +proj=cart inverse (geocentric -> geodetic) loses mm accuracy at satellite altitudes.
Run: python -I proj_cart_inverse_altitude.py   (needs pyproj; tested pyproj 3.8.0 / PROJ 9.8.1)
Reference: closed-form forward (exact), so (lat, lon, h) is the true answer for the XYZ fed to PROJ.
Independent check: GeographicLib 2.5 Geocentric::Reverse returns the input to < 1e-9 m (oracle/glref)."""
import math, pyproj
a, f = 6378137.0, 1 / 298.257223563
e2 = f * (2 - f)
t = pyproj.Transformer.from_pipeline("+proj=cart +ellps=WGS84")
print("PROJ", pyproj.proj_version_str)
for lat, h in [(53.8, 1e4), (53.8, 1e5), (53.8, 1e6), (45.0, 1e6), (30.0, 2e7)]:
    phi, lam = math.radians(lat), math.radians(120.0)
    N = a / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    X = (N + h) * math.cos(phi) * math.cos(lam); Y = (N + h) * math.cos(phi) * math.sin(lam)
    Z = (N * (1 - e2) + h) * math.sin(phi)
    lon2, lat2, h2 = t.transform(X, Y, Z, direction="INVERSE")
    M = a * (1 - e2) / (1 - e2 * math.sin(phi) ** 2) ** 1.5
    print("lat=%5.1f h=%9.0f m: dlat=%.3e deg (%.2f mm along meridian at h)  dh=%.2f mm"
          % (lat, h, lat2 - lat, math.radians(lat2 - lat) * (M + h) * 1e3, (h2 - h) * 1e3))
