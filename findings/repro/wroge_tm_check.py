"""Re-implements wroge/wgs84 v1.1.7 transverseMercator.FromLonLat (system.go) in Python, then
swaps in e'^2 = e^2/(1-e^2) for sph.ei2() (which is e1^2, e1=(1-sqrt(1-e^2))/(1+sqrt(1-e^2))).
Shows that the 1.03 m forward error at 3 deg from the CM disappears. Reference: PROJ 9.8.1 / GeographicLib."""
import math
a, fi = 6378137.0, 298.257223563
f = 1 / fi; e2 = 2 * f - f * f
e1 = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
def M(p):
    return a * ((1 - e2/4 - 3*e2**2/64 - 5*e2**3/256)*p - (3*e2/8 + 3*e2**2/32 + 45*e2**3/1024)*math.sin(2*p)
                + (15*e2**2/256 + 45*e2**3/1024)*math.sin(4*p) - (35*e2**3/3072)*math.sin(6*p))
def fwd(lon, lat, lon0, k, ei2):
    p = math.radians(lat); A = math.radians(lon - lon0) * math.cos(p)
    N = a / math.sqrt(1 - e2 * math.sin(p)**2); T = math.tan(p)**2; C = ei2 * math.cos(p)**2
    E = k*N*(A + (1-T+C)*A**3/6 + (5-18*T+T*T+72*C-58*ei2)*A**5/120) + 500000
    Nn = k*(M(p) + N*math.tan(p)*(A*A/2 + (5-T+9*C+4*C*C)*A**4/24 + (61-58*T+T*T+600*C-330*ei2)*A**6/720))
    return E, Nn
ep2 = e2 / (1 - e2)
for lon, lat in [(6.0, 0.0), (6.0, 30.0), (5.0, 60.0)]:
    print("lon=%g lat=%g  as-shipped (e1^2): %.4f %.4f   with e'^2: %.4f %.4f" % ((lon, lat) + fwd(lon, lat, 3, 0.9996, e1*e1) + fwd(lon, lat, 3, 0.9996, ep2)))
print("PROJ 9.8.1 cs2cs +proj=utm +zone=31 +datum=WGS84: 833978.5569 0.0000 / 789409.6532 3322575.9044 / 611544.0420 6653097.4353")
