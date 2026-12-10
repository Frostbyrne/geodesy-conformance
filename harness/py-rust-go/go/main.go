// geodesy-conformance harness for pure-Go libraries.  JSON lines in/out, one configuration per process.
//
//	--lib wroge      github.com/wroge/wgs84 v1.1.7 (independent; EPSG repository only, no proj4 parser)
//	--lib gospatial  github.com/go-spatial/proj v0.3.0 (Go port of PROJ.4 core)
//	   --prefer epsg  : the public proj.Convert/proj.Inverse API (EPSG:4326 <-> 3395/3857/4087 only)
//	   --prefer proj4 : core.NewSystem on the supplied proj4 strings; inverse(src) then forward(dst).
//	                    The library has no datum-transformation step, so CRS pairs whose ellipsoid /
//	                    datum / prime meridian differ are rejected rather than silently mis-transformed.
//
// Axis order: both libraries are natively x=easting/longitude, y=northing/latitude, degrees.
package main

import (
	"bufio"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"strconv"
	"strings"

	gsproj "github.com/go-spatial/proj"
	"github.com/go-spatial/proj/core"
	"github.com/go-spatial/proj/support"
	"github.com/wroge/wgs84"
)

var lib, prefer string

type obj = map[string]interface{}

func forms(v interface{}) (epsg, p4 string) {
	switch t := v.(type) {
	case string:
		if strings.HasPrefix(strings.ToUpper(t), "EPSG:") {
			return t, ""
		}
		return "", t
	case map[string]interface{}:
		if s, ok := t["epsg"].(string); ok {
			epsg = s
		}
		if s, ok := t["proj4"].(string); ok {
			p4 = s
		}
	}
	return
}

func code(s string) (int, error) {
	i := strings.Index(s, ":")
	return strconv.Atoi(strings.TrimSpace(s[i+1:]))
}

// ---------------------------------------------------------------- wroge/wgs84
var repo = wgs84.EPSG()

type xyzFn func(a, b, c float64) (float64, float64, float64, error)

func wrogeBuild(a, b string) (xyzFn, error) {
	ca, err := code(a)
	if err != nil {
		return nil, err
	}
	cb, err := code(b)
	if err != nil {
		return nil, err
	}
	sa, sb := repo.Code(ca), repo.Code(cb)
	if sa == nil || sb == nil {
		return nil, fmt.Errorf("EPSG code not in wgs84 repository")
	}
	f := wgs84.SafeTransform(sa, sb)
	return func(x, y, z float64) (float64, float64, float64, error) { return f(x, y, z) }, nil
}

// ---------------------------------------------------------------- go-spatial/proj
type gsCRS struct {
	latlong bool
	sys     *core.System
	conv    core.IConvertLPToXY
}

func isLatLong(ps *support.ProjString) bool {
	for _, n := range []string{"longlat", "latlong", "lonlat", "latlon"} {
		for i := 0; i < ps.Len(); i++ {
			p := ps.Get(i)
			if p.Key == "proj" && p.Value == n {
				return true
			}
		}
	}
	return false
}

func gsCRSFrom(s string) (*gsCRS, error) {
	ps, err := support.NewProjString(s)
	if err != nil {
		return nil, err
	}
	c := &gsCRS{latlong: isLatLong(ps)}
	src := s
	if c.latlong {
		// go-spatial has no latlong operation; build an eqc system from the same string only to obtain
		// the ellipsoid / datum / prime-meridian parameters for the datum-compatibility check.
		r := strings.NewReplacer("+proj=longlat", "+proj=eqc", "+proj=latlong", "+proj=eqc",
			"+proj=lonlat", "+proj=eqc", "+proj=latlon", "+proj=eqc")
		src = r.Replace(s)
		ps, err = support.NewProjString(src)
		if err != nil {
			return nil, err
		}
	}
	sys, op, err := core.NewSystem(ps)
	if err != nil {
		return nil, err
	}
	c.sys = sys
	if !c.latlong {
		cv, ok := op.(core.IConvertLPToXY)
		if !ok || !op.GetDescription().IsConvertLPToXY() {
			return nil, fmt.Errorf("operation is not a projection")
		}
		c.conv = cv
	}
	return c, nil
}

func near(a, b float64) bool { return math.Abs(a-b) <= 1e-12*math.Max(1, math.Abs(a)) }

func sameDatum(a, b *core.System) bool {
	if !near(a.Ellipsoid.A, b.Ellipsoid.A) || !near(a.Ellipsoid.Es, b.Ellipsoid.Es) || !near(a.FromGreenwich, b.FromGreenwich) {
		return false
	}
	norm := func(s *core.System) (core.DatumType, [7]float64) {
		if s.DatumType == core.DatumType3Param || s.DatumType == core.DatumType7Param {
			zero := true
			for _, v := range s.DatumParams {
				if v != 0 {
					zero = false
				}
			}
			if zero {
				return core.DatumTypeWGS84, [7]float64{}
			}
		}
		return s.DatumType, s.DatumParams
	}
	ta, pa := norm(a)
	tb, pb := norm(b)
	if ta == core.DatumTypeUnknown || tb == core.DatumTypeUnknown { // PROJ.4 semantics: no shift if either unknown
		return true
	}
	return ta == tb && pa == pb
}

func gsBuild(a, b string) (xyzFn, error) {
	s, err := gsCRSFrom(a)
	if err != nil {
		return nil, fmt.Errorf("src: %v", err)
	}
	d, err := gsCRSFrom(b)
	if err != nil {
		return nil, fmt.Errorf("dst: %v", err)
	}
	// PROJ.4 pj_transform semantics: +nadgrids=@null makes the CRS a (null) grid-shift datum whose
	// geographic coordinates are taken as WGS84 ones unchanged (the EPSG:3857 idiom), so no shift.
	nullGrid := strings.Contains(a, "+nadgrids=@null") || strings.Contains(b, "+nadgrids=@null")
	if !nullGrid && !sameDatum(s.sys, d.sys) {
		return nil, fmt.Errorf("different ellipsoid/datum/prime meridian: go-spatial/proj has no datum transformation")
	}
	return func(x, y, z float64) (float64, float64, float64, error) {
		var lp core.CoordLP
		if s.latlong {
			lp = core.CoordLP{Lam: support.DDToR(x), Phi: support.DDToR(y)}
		} else {
			r, err := s.conv.Inverse(&core.CoordXY{X: x, Y: y})
			if err != nil {
				return 0, 0, 0, err
			}
			lp = *r
		}
		if d.latlong {
			return support.RToDD(lp.Lam), support.RToDD(lp.Phi), z, nil
		}
		r, err := d.conv.Forward(&lp)
		if err != nil {
			return 0, 0, 0, err
		}
		return r.X, r.Y, z, nil
	}, nil
}

func gsEPSGBuild(a, b string) (xyzFn, error) {
	ca, err := code(a)
	if err != nil {
		return nil, err
	}
	cb, err := code(b)
	if err != nil {
		return nil, err
	}
	switch {
	case ca == 4326 && cb == 4326:
		return func(x, y, z float64) (float64, float64, float64, error) { return x, y, z, nil }, nil
	case ca == 4326 && gsproj.IsKnownConversionSRID(gsproj.EPSGCode(cb)):
		return func(x, y, z float64) (float64, float64, float64, error) {
			r, err := gsproj.Convert(gsproj.EPSGCode(cb), []float64{x, y})
			if err != nil {
				return 0, 0, 0, err
			}
			return r[0], r[1], z, nil
		}, nil
	case cb == 4326 && gsproj.IsKnownConversionSRID(gsproj.EPSGCode(ca)):
		return func(x, y, z float64) (float64, float64, float64, error) {
			r, err := gsproj.Inverse(gsproj.EPSGCode(ca), []float64{x, y})
			if err != nil {
				return 0, 0, 0, err
			}
			return r[0], r[1], z, nil
		}, nil
	}
	return nil, fmt.Errorf("go-spatial/proj Convert API supports only EPSG:4326 <-> 3395/3857/4087")
}

// ---------------------------------------------------------------- protocol
type cached struct {
	f   xyzFn
	err error
}

var cache = map[string]cached{}

func build(form, a, b string) (f xyzFn, err error) {
	key := form + "\x00" + a + "\x00" + b
	if c, ok := cache[key]; ok {
		return c.f, c.err
	}
	defer func() {
		if r := recover(); r != nil {
			f, err = nil, fmt.Errorf("panic: %v", r)
		}
		cache[key] = cached{f, err}
	}()
	switch {
	case lib == "wroge":
		return wrogeBuild(a, b)
	case form == "epsg":
		return gsEPSGBuild(a, b)
	default:
		return gsBuild(a, b)
	}
}

func apply(f xyzFn, x, y, z float64) (rx, ry, rz float64, err error) {
	defer func() {
		if r := recover(); r != nil {
			err = fmt.Errorf("panic: %v", r)
		}
	}()
	return f(x, y, z)
}

func info() obj {
	switch lib {
	case "wroge":
		return obj{"impl": "github.com/wroge/wgs84 v1.1.7", "lineage": "independent", "proj_version": nil, "config": "epsg"}
	default:
		return obj{"impl": "github.com/go-spatial/proj v0.3.0", "lineage": "proj4-port", "proj_version": nil, "config": "prefer=" + prefer}
	}
}

func handle(line []byte) (resp obj) {
	defer func() {
		if r := recover(); r != nil {
			resp = obj{"error": fmt.Sprintf("harness:panic %v", r)}
		}
	}()
	var req map[string]interface{}
	if err := json.Unmarshal(line, &req); err != nil {
		return obj{"error": "harness:bad json " + err.Error()}
	}
	switch req["op"] {
	case "info":
		return info()
	case "transform":
	default:
		return obj{"error": "bad op"}
	}
	se, sp := forms(req["src"])
	de, dp := forms(req["dst"])
	var form, a, b string
	useEPSG := se != "" && de != "" && (lib == "wroge" || prefer == "epsg")
	useP4 := sp != "" && dp != "" && lib == "gospatial" && prefer == "proj4"
	switch {
	case useEPSG:
		form, a, b = "epsg", se, de
	case useP4:
		form, a, b = "proj4", sp, dp
	default:
		return obj{"error": "unsupported_form"}
	}
	f, err := build(form, a, b)
	if err != nil {
		return obj{"error": "reject:" + err.Error(), "used": form}
	}
	pts, _ := req["pts"].([]interface{})
	out := make([]interface{}, 0, len(pts))
	for _, p := range pts {
		arr, _ := p.([]interface{})
		c := make([]float64, 0, 3)
		for _, v := range arr {
			if fv, ok := v.(float64); ok {
				c = append(c, fv)
			}
		}
		if len(c) < 2 {
			out = append(out, "err:bad point")
			continue
		}
		z := 0.0
		if len(c) >= 3 {
			z = c[2]
		}
		x, y, zz, err := apply(f, c[0], c[1], z)
		switch {
		case err != nil:
			out = append(out, "err:"+err.Error())
		case math.IsNaN(x) || math.IsInf(x, 0) || math.IsNaN(y) || math.IsInf(y, 0) || math.IsNaN(zz) || math.IsInf(zz, 0):
			out = append(out, "err:non-finite result")
		case len(c) >= 3:
			out = append(out, []float64{x, y, zz})
		default:
			out = append(out, []float64{x, y})
		}
	}
	return obj{"r": out, "used": form}
}

func main() {
	lib, prefer = "gospatial", "proj4"
	for i := 1; i < len(os.Args)-1; i++ {
		switch os.Args[i] {
		case "--lib":
			lib = os.Args[i+1]
		case "--prefer":
			prefer = os.Args[i+1]
		}
	}
	if lib == "wroge" {
		prefer = "epsg"
	}
	in := bufio.NewReaderSize(os.Stdin, 1<<20)
	w := bufio.NewWriter(os.Stdout)
	for {
		line, err := in.ReadBytes('\n')
		if len(strings.TrimSpace(string(line))) > 0 {
			b, e := json.Marshal(handle(line))
			if e != nil {
				b = []byte(`{"error":"harness:marshal"}`)
			}
			w.Write(b)
			w.WriteByte('\n')
			w.Flush()
		}
		if err != nil {
			break
		}
	}
}
