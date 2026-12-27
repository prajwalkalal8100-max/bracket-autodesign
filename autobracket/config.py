"""Problem definition: material, load, limits and design variables."""
from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

VARIABLES = ("shelf_t", "rib_t", "rib_h")


@dataclass(frozen=True)
class Material:
    name: str
    E: float        # Young's modulus, MPa
    nu: float       # Poisson's ratio
    yield_: float   # yield strength, MPa
    rho: float      # density, g/mm^3


# Typical room-temperature values. Replace them with your certificate values.
MATERIALS = {
    m.name: m
    for m in (
        Material("AL6061-T6", 68900.0, 0.33, 276.0, 2.70e-3),
        Material("S235", 210000.0, 0.30, 235.0, 7.85e-3),
        Material("TI6AL4V", 113800.0, 0.34, 880.0, 4.43e-3),
    )
}


@dataclass(frozen=True)
class Problem:
    material: Material
    force: float
    reach: float
    safety_factor: float
    max_deflection: float
    start: dict[str, float]
    bounds: dict[str, tuple[float, float]]

    @property
    def allowable(self) -> float:
        """Allowable von Mises stress, MPa."""
        return self.material.yield_ / self.safety_factor


def load_problem(path: str | Path) -> Problem:
    raw = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    if raw["material"] not in MATERIALS:
        raise ValueError(f"Unknown material {raw['material']!r}. Known: {', '.join(MATERIALS)}")
    bounds = {k: (float(raw["bounds"][k][0]), float(raw["bounds"][k][1])) for k in VARIABLES}
    start = {k: float(raw["start"][k]) for k in VARIABLES}
    for k in VARIABLES:
        lo, hi = bounds[k]
        if not lo < hi:
            raise ValueError(f"{k}: lower bound must be below upper bound")
        if not lo <= start[k] <= hi:
            raise ValueError(f"{k}: start value {start[k]} is outside [{lo}, {hi}]")
    p = Problem(
        MATERIALS[raw["material"]],
        float(raw["load"]["force"]),
        float(raw["load"]["reach"]),
        float(raw["limits"]["safety_factor"]),
        float(raw["limits"]["max_deflection"]),
        start,
        bounds,
    )
    if min(p.force, p.reach, p.safety_factor, p.max_deflection) <= 0:
        raise ValueError("force, reach, safety_factor and max_deflection must be positive")
    return p
