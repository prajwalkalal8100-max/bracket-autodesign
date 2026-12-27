"""Save every trial so the dashboard can replay it, or follow a run live."""
from __future__ import annotations

import base64
import json
import time
from pathlib import Path

import numpy as np

from .config import Problem
from .optimise import Design

PAGE = Path(__file__).with_name("dashboard.html")


def _b64(a: np.ndarray) -> str:
    return base64.b64encode(a.tobytes()).decode()


class Recorder:
    """Writes run.json: one JSON array with one record per line."""

    def __init__(self, problem: Problem, out: Path):
        self.out = out
        m = problem.material
        self.lines = [json.dumps({
            "material": m.name, "yield": m.yield_, "allowable": problem.allowable,
            "safety_factor": problem.safety_factor, "force": problem.force,
            "reach": problem.reach, "max_deflection": problem.max_deflection})]
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(PAGE.read_text(encoding="utf-8"), encoding="utf-8")
        self._write()

    def _write(self) -> None:
        tmp = self.out / "run.json.tmp"
        tmp.write_text("[\n" + ",\n".join(self.lines) + "\n]\n", encoding="utf-8")
        for _ in range(50):
            try:
                tmp.replace(self.out / "run.json")
                return
            except PermissionError:     # Windows, while the browser is reading it
                time.sleep(0.1)
        raise OSError("run.json is locked by another program")

    def add(self, d: Design) -> None:
        r = d.result
        outer = r.skin[(r.xyz[r.skin][:, :, 1] > 1e-6).any(axis=1)]    # drop the symmetry cut
        used, tri = np.unique(outer, return_inverse=True)
        xyz, u = r.xyz[used], r.u[used]
        ks, ku = np.abs(xyz).max() / 32000, max(np.abs(u).max(), 1e-9) / 32000
        self.lines.append(json.dumps({
            "n": d.n, "stage": d.stage, "x": {k: round(v, 3) for k, v in d.x.items()},
            "mass": round(d.mass, 2), "stress": round(d.stress, 2), "tip": round(d.tip, 4),
            "ok": d.ok, "elements": r.n_elements,
            "seconds": {"cad": round(d.cad_seconds, 2),
                        **{k: round(v, 2) for k, v in r.seconds.items()}},
            "ks": ks, "ku": ku, "vmax": d.stress,
            "xyz": _b64((xyz / ks).round().astype("<i2")), "u": _b64((u / ku).round().astype("<i2")),
            "vm": _b64((r.vm[used] / d.stress * 255).round().astype("u1")),
            "tri": _b64(tri.reshape(-1, 3).astype("<u2"))}))
        self._write()

    def finish(self, best: Design) -> None:
        self.lines.append(json.dumps({"best": best.n}))
        self._write()
        # This copy has the data inside, so it opens by double-click without a server.
        data = (self.out / "run.json").read_text(encoding="utf-8")
        page = PAGE.read_text(encoding="utf-8")
        mark = '<script type="application/json" id="run"></script>'
        assert mark in page
        (self.out / "dashboard.html").write_text(
            page.replace(mark, mark.replace("></", ">" + data + "</")), encoding="utf-8")
