"""Write the result files: report.md, figures, final STEP and STL."""
from __future__ import annotations

from pathlib import Path

import cadquery as cq
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from . import geometry
from .config import Problem
from .optimise import Design

INK, TEAL, RED = "#14262a", "#11808f", "#d8432f"
plt.rcParams.update({"font.size": 10, "text.color": INK, "axes.labelcolor": INK,
                     "axes.spines.top": False, "axes.spines.right": False})


def _history(history: list[Design], best: Design, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(8, 3.6), layout="constrained")
    for ok, label in ((True, "meets both limits"), (False, "fails a limit")):
        pts = [d for d in history if d.ok is ok]
        ax.scatter([d.n for d in pts], [d.mass for d in pts], s=34, linewidths=1.5, label=label,
                   facecolors=TEAL if ok else "none", edgecolors=TEAL if ok else RED)
    ax.annotate(f"final: {best.mass:.0f} g", (best.n, best.mass), (0, 32), ha="center",
                textcoords="offset points", arrowprops={"arrowstyle": "-", "color": INK})
    ax.set(xlabel="trial", ylabel="mass, g")
    ax.grid(axis="y", color="#dfe7e8")
    ax.set_axisbelow(True)
    ax.legend(frameon=False)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def _section(first: Design, best: Design, limit: float, path: Path) -> None:
    """Von Mises stress on the symmetry plane through the middle of the rib."""
    fig, axes = plt.subplots(1, 2, figsize=(10, 4.2), sharey=True, layout="constrained")
    for ax, d, name in zip(axes, (first, best), ("First guess", "Final design")):
        r = d.result
        cut = r.skin[(r.xyz[r.skin][:, :, 1] < 1e-6).all(axis=1)]
        im = ax.tripcolor(r.xyz[:, 0], r.xyz[:, 2], cut, r.vm, shading="gouraud",
                          cmap="viridis", vmin=0, vmax=limit)
        ax.set(title=f"{name}: {d.mass:.0f} g, peak {d.stress:.0f} MPa", xlabel="x, mm",
               aspect="equal")
    axes[0].set_ylabel("z, mm")
    fig.colorbar(im, ax=axes, label="von Mises stress, MPa (top of scale = limit)", shrink=0.8)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def write(problem: Problem, history: list[Design], best: Design, out: Path) -> None:
    first = history[0]
    _history(history, best, out / "history.png")
    _section(first, best, problem.allowable, out / "stress.png")
    model = geometry.bracket(**best.x, reach=problem.reach)
    cq.exporters.export(model, str(out / "bracket.step"))
    cq.exporters.export(model, str(out / "bracket.stl"))
    peak = best.result.xyz[np.argmax(best.result.vm)]
    near = [n for n, used in (("stress", best.stress / problem.allowable),
                              ("deflection", best.tip / problem.max_deflection)) if used > 0.95]
    at_bound = [k for k, v in best.x.items() if v in problem.bounds[k]]
    rows = "\n".join(f"| {name} | {first.x[k]:.1f} mm | {best.x[k]:.1f} mm |" for k, name in
                     (("shelf_t", "Shelf thickness"), ("rib_t", "Rib thickness"),
                      ("rib_h", "Rib depth at the wall")))
    notes = [f"What stops it getting lighter: {' and '.join(near) or 'the size limits'}."]
    if at_bound:
        notes.append(f"At the edge of its allowed range: {', '.join(at_bound)}. "
                     "A wider range could give a lighter part.")
    (out / "report.md").write_text(f"""# Bracket design report

**{best.mass:.0f} g, {100 * (1 - best.mass / first.mass):.0f}% lighter than the first guess, with both limits met.**

Material {problem.material.name}, {problem.force:.0f} N downwards at {problem.reach:.0f} mm from the wall plate, safety factor {problem.safety_factor:g} on yield.

| | First guess | Final |
|---|---|---|
{rows}
| Mass | {first.mass:.0f} g | {best.mass:.0f} g |
| Peak von Mises stress (limit {problem.allowable:.0f} MPa) | {first.stress:.0f} MPa | {best.stress:.0f} MPa |
| Deflection at the free end (limit {problem.max_deflection:.2f} mm) | {first.tip:.3f} mm | {best.tip:.3f} mm |

{' '.join(notes)} The peak stress is at x = {peak[0]:.0f}, y = ±{abs(peak[1]):.0f}, z = {peak[2]:.0f} mm.

![Stress on the middle section](stress.png)

![Mass of every trial](history.png)

{len(history)} designs were analysed: {sum(d.stage == 'search' for d in history)} in the search and {sum(d.stage == 'sizing' for d in history)} in 0.5 mm sizing steps on a finer mesh.

## Not covered

Linear static analysis with the wall face held rigid. Bolts, wall flexibility, fatigue, buckling, impact and manufacturing defects are not checked. Have a qualified engineer check any part that carries a real load.
""", encoding="utf-8")
