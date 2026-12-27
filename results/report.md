# Bracket design report

**270 g, 23% lighter than the first guess, with both limits met.**

Material AL6061-T6, 2500 N downwards at 120 mm from the wall plate, safety factor 2 on yield.

| | First guess | Final |
|---|---|---|
| Shelf thickness | 12.0 mm | 5.5 mm |
| Rib thickness | 12.0 mm | 8.5 mm |
| Rib depth at the wall | 30.0 mm | 45.0 mm |
| Mass | 352 g | 270 g |
| Peak von Mises stress (limit 138 MPa) | 109 MPa | 117 MPa |
| Deflection at the free end (limit 0.50 mm) | 0.390 mm | 0.497 mm |

What stops it getting lighter: deflection. At the edge of its allowed range: rib_h. A wider range could give a lighter part. The peak stress is at x = 101, y = ±1, z = -18 mm.

![Stress on the middle section](stress.png)

![Mass of every trial](history.png)

40 designs were analysed: 30 in the search and 10 in 0.5 mm sizing steps on a finer mesh.

## Not covered

Linear static analysis with the wall face held rigid. Bolts, wall flexibility, fatigue, buckling, impact and manufacturing defects are not checked. Have a qualified engineer check any part that carries a real load.
