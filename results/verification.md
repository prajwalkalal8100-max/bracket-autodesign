# Verification

## Plain cantilever against beam theory

Poisson's ratio is set to zero, because beam theory ignores the sideways restraint at a rigid wall.

| Quantity | FEA | Theory | Difference |
|---|---|---|---|
| End deflection, mm | 2.92 | 2.92 | -0.00% |
| Bending stress at mid-span, MPa | 74.99 | 75 | -0.01% |
| Vertical reaction, N | 1000 | 1000 | +0.00% |

## Mesh refinement on the final bracket

| Element size at the junction, mm | Elements (half model) | Peak stress, MPa | Deflection, mm |
|---|---|---|---|
| 3 | 4809 | 116.5 | 0.4968 |
| 2 | 10208 | 117.2 | 0.4970 |
| 1.5 | 22006 | 116.8 | 0.4975 |
| 1.2 | 40072 | 116.7 | 0.4976 |
