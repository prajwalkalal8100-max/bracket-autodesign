"""Find the lightest bracket that meets the stress and deflection limits.

Stage 1 (search): COBYLA, which needs no gradients. That suits this problem,
because remeshing adds a little noise to every stress value.
Stage 2 (sizing): move to 0.5 mm steps a workshop can work with, then trim one
step at a time on a finer mesh while every limit still holds.
"""
from __future__ import annotations

import math
import time
from dataclasses import dataclass
from typing import Callable

import numpy as np
from scipy.optimize import minimize

from . import fea, geometry
from .config import VARIABLES, Problem

SEARCH_MESH = dict(size=8.0, fine=2.0)
CHECK_MESH = dict(size=6.0, fine=1.5)
STEP = 0.5


@dataclass
class Design:
    n: int
    stage: str                  # "search" or "sizing"
    x: dict[str, float]
    mass: float                 # g
    result: fea.Result
    ok: bool
    cad_seconds: float = 0.0

    @property
    def stress(self) -> float:
        return self.result.max_vm

    @property
    def tip(self) -> float:
        return self.result.tip


class Optimiser:
    def __init__(self, problem: Problem, on_design: Callable[[Design], None] = lambda d: None):
        self.p = problem
        self.on_design = on_design
        self.history: list[Design] = []
        self._cache: dict[tuple, Design] = {}

    def evaluate(self, x: dict[str, float], stage: str = "search") -> Design:
        """CAD -> mesh -> solve -> check, for one set of dimensions."""
        key = (stage, *(round(x[k], 4) for k in VARIABLES))
        if key not in self._cache:
            t0 = time.perf_counter()
            model = geometry.bracket(**x, reach=self.p.reach)
            cad = time.perf_counter() - t0
            mesh = SEARCH_MESH if stage == "search" else CHECK_MESH
            r = fea.analyse(model, self.p.material, self.p.force, x_fine=geometry.PLATE_T, **mesh)
            ok = r.max_vm <= self.p.allowable and r.tip <= self.p.max_deflection
            d = Design(len(self.history) + 1, stage, dict(x),
                       geometry.volume(model) * self.p.material.rho, r, ok, cad)
            self._cache[key] = d
            self.history.append(d)
            self.on_design(d)
        return self._cache[key]

    def _search(self, max_evals: int) -> Design:
        lo = np.array([self.p.bounds[k][0] for k in VARIABLES])
        hi = np.array([self.p.bounds[k][1] for k in VARIABLES])

        def design(v):
            real = lo + np.clip(v, 0, 1) * (hi - lo)
            return self.evaluate(dict(zip(VARIABLES, map(float, real))))

        start = self.evaluate(self.p.start)
        x0 = (np.array([self.p.start[k] for k in VARIABLES]) - lo) / (hi - lo)
        minimize(
            lambda v: design(v).mass / start.mass, x0, method="COBYLA",
            bounds=[(0, 1)] * len(VARIABLES),
            constraints=[
                {"type": "ineq", "fun": lambda v: 1 - design(v).stress / self.p.allowable},
                {"type": "ineq", "fun": lambda v: 1 - design(v).tip / self.p.max_deflection},
            ],
            options={"rhobeg": 0.25, "tol": 0.01, "maxiter": max_evals},
        )
        good = [d for d in self.history if d.ok]
        if not good:
            raise RuntimeError("No design in the search range meets the limits. "
                               "Widen the bounds, change the material or relax the limits.")
        return min(good, key=lambda d: d.mass)

    def _size(self, best: Design) -> Design:
        lim = self.p.bounds
        x = {k: min(math.ceil(best.x[k] / STEP - 1e-6) * STEP, lim[k][1]) for k in VARIABLES}
        cur = self.evaluate(x, "sizing")
        while not cur.ok:                       # the finer mesh may find more stress
            up = {k: min(v + STEP, lim[k][1]) for k, v in cur.x.items()}
            if up == cur.x:
                raise RuntimeError("Largest allowed dimensions still miss a limit.")
            cur = self.evaluate(up, "sizing")
        while True:
            trims = [self.evaluate({**cur.x, k: cur.x[k] - STEP}, "sizing")
                     for k in VARIABLES if cur.x[k] - STEP >= lim[k][0]]
            better = [d for d in trims if d.ok and d.mass < cur.mass]
            if not better:
                return cur
            cur = min(better, key=lambda d: d.mass)

    def run(self, max_evals: int = 45) -> Design:
        return self._size(self._search(max_evals))
