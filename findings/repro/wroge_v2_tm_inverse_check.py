"""wroge/wgs84 main branch (v2.0.0-alpha.20, transverse_mercator.go) inverse JHS coefficients vs
EPSG G7-2 sec. 3.5.3.1 / Karney (2011) eq. (36):
  h1' = n/2 - 2/3 n^2 + 37/96 n^3 - 1/360 n^4      (v2 has +1/360 n^4)
  h2' = 1/48 n^2 + 1/15 n^3 - 437/1440 n^4         (v2 has -1/15 n^3 + 437/1440 n^4)
Effect: run the v2 inverse with both coefficient sets on a UTM point and compare."""
import math
a, f = 6378137.0, 1/298.257223563
n = f/(2-f); e = math.sqrt(f*(2-f)); B = a/(1+n)*(1+n*n/4+n**4/64)
def inv(E, N, k=0.9996, lon0=3.0, coeff="v2"):
    if coeff == "v2":
        h = [n/2-2/3*n**2+37/96*n**3+1/360*n**4, 1/48*n**2-1/15*n**3+437/1440*n**4, 17/480*n**3-37/840*n**4, 4397/161280*n**4]
    else:
        h = [n/2-2/3*n**2+37/96*n**3-1/360*n**4, 1/48*n**2+1/15*n**3-437/1440*n**4, 17/480*n**3-37/840*n**4, 4397/161280*n**4]
    eta = (E-500000)/(B*k); xi = N/(B*k)
    xi0 = xi - sum(h[j]*math.sin(2*(j+1)*xi)*math.cosh(2*(j+1)*eta) for j in range(4))
    eta0 = eta - sum(h[j]*math.cos(2*(j+1)*xi)*math.sinh(2*(j+1)*eta) for j in range(4))
    beta = math.asin(math.sin(xi0)/math.cosh(eta0)); Q = math.asinh(math.tan(beta)); Qi = Q
    for _ in range(20): Qi = Q + e*math.atanh(e*math.tanh(Qi))
    return lon0 + math.degrees(math.asin(math.tanh(eta0)/math.cos(beta))), math.degrees(math.atan(math.sinh(Qi)))
for E, N in [(789409.6532, 3322575.9044), (611544.0420, 6653097.4353)]:   # PROJ forward of (6,30), (5,60)
    lo2, la2 = inv(E, N); lo, la = inv(E, N, coeff="G7-2")
    print("v2 coeffs: %.9f %.9f   G7-2 coeffs: %.9f %.9f   dlat=%.2e deg (~%.1f mm)" % (lo2, la2, lo, la, la2-la, (la2-la)*111.2e3*1e3))
