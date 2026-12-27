"""Check the FEA against beam theory, and the answer against the mesh size."""
from __future__ import annotations

import numpy as np

from . import fea, geometry
from .config import Material, Problem


def beam_check(size: float = 5.0) -> dict[str, tuple[float, float]]:
    """Rectangular cantilever: {quantity: (FEA, theory)}.

    Poisson's ratio is zero here. A rigid wall also stops the root from
    contracting sideways, which beam theory ignores; with 0.33 that alone makes
    this beam about 0.9% stiffer than theory.
    """
    mat = Material("check", 68900.0, 0.0, 276.0, 2.7e-3)
    F, L, b, h = 1000.0, 200.0, 20.0, 20.0
    r = fea.analyse(geometry.beam(L, b, h), mat, F, size=size, fine=size)
    I, A, G = b * h ** 3 / 12, b * h, mat.E / (2 * (1 + mat.nu))
    k = 10 * (1 + mat.nu) / (12 + 11 * mat.nu)          # shear factor (Cowper)
    # Bending stress on the top face, away from the wall and the load.
    top = (np.abs(r.xyz[:, 2] - h / 2) < 1e-6) & (np.abs(r.xyz[:, 0] - L / 2) < 15)
    ratio = r.stress[top, 0] / (F * (L - r.xyz[top, 0]) * h / 2 / I)
    mid = F * (L / 2) * h / 2 / I
    return {
        "End deflection, mm": (r.tip, F * L ** 3 / (3 * mat.E * I) + F * L / (k * G * A)),
        "Bending stress at mid-span, MPa": (float(ratio.mean() * mid), mid),
        "Vertical reaction, N": (r.reaction, F),
    }


def mesh_check(p: Problem, x: dict[str, float]) -> list[tuple[float, int, float, float]]:
    """Rows of (local element size, elements, peak stress, deflection)."""
    model = geometry.bracket(**x, reach=p.reach)
    rows = []
    for size, fine in ((8.0, 3.0), (8.0, 2.0), (6.0, 1.5), (5.0, 1.2)):
        r = fea.analyse(model, p.material, p.force, size, fine, geometry.PLATE_T)
        rows.append((fine, r.n_elements, r.max_vm, r.tip))
    return rows


def as_markdown(p: Problem, x: dict[str, float]) -> str:
    out = ["# Verification", "", "## Plain cantilever against beam theory", "",
           "Poisson's ratio is set to zero, because beam theory ignores the sideways restraint at a rigid wall.", "",
           "| Quantity | FEA | Theory | Difference |", "|---|---|---|---|"]
    out += [f"| {k} | {a:.4g} | {b:.4g} | {100 * (a / b - 1):+.2f}% |"
            for k, (a, b) in beam_check().items()]
    out += ["", "## Mesh refinement on the final bracket", "",
            "| Element size at the junction, mm | Elements (half model) | Peak stress, MPa | Deflection, mm |",
            "|---|---|---|---|"]
    out += [f"| {f:g} | {n} | {s:.1f} | {u:.4f} |" for f, n, s, u in mesh_check(p, x)]
    return "\n".join(out) + "\n"
