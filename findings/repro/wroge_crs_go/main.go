// wroge/crs: UTM inverse vs PROJ 9.8.1. Points are PROJ forward results for (6,30) and (5,60), zone 31N.
package main

import (
	"fmt"

	"github.com/wroge/crs"
)

func main() {
	inv, err := crs.Transform(32631, 4326)
	if err != nil {
		panic(err)
	}
	for _, p := range [][2]float64{{789409.6532, 3322575.9044}, {611544.0420, 6653097.4353}} {
		lon, lat, _, err := inv(p[0], p[1], 0)
		fmt.Printf("%.4f %.4f -> lon %.9f lat %.9f err=%v\n", p[0], p[1], lon, lat, err)
	}
	fmt.Println("expected (PROJ 9.8.1): 6.000000000 30.000000000 / 5.000000000 60.000000000")
}
