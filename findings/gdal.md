# GDAL 3.13.2 OGRCoordinateTransformation (PROJ 9.8.1) — lineage: wraps-PROJ

Same PASS / OUT_OF_TOLERANCE rows as PROJ. Difference: operations PROJ cannot instantiate (geocentric BoundCRS pairs,
Polar Stereographic C) are accepted by `OGRCreateCoordinateTransformation` and then fail every point with
"No inverse operation" (ERROR instead of REJECT). This is behaviour, not a wrong answer, and the root cause is PROJ B2.
**Nothing to file with GDAL.** (GDAL's LLM policy bans autonomous agents in any case.)
