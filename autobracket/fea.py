"""Mesh with Gmsh, solve with CalculiX, read the results back.

Part and load are symmetric about y = 0, so only the half with y >= 0 is solved.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import cadquery as cq
import gmsh
import numpy as np

from .config import Material


class SolverError(RuntimeError):
    pass


@dataclass
class Result:
    xyz: np.ndarray         # node coordinates, mm
    u: np.ndarray           # displacements, mm
    stress: np.ndarray      # sxx syy szz sxy syz szx per node, MPa
    vm: np.ndarray          # von Mises per node, MPa
    skin: np.ndarray        # corner-node triangles of the outer surface
    n_elements: int
    tip: float              # load-weighted downward deflection of the free end, mm
    reaction: float         # vertical reaction of the whole part, N
    seconds: dict           # wall time of the mesh, solve and read steps

    @property
    def max_vm(self) -> float:
        return float(self.vm.max())


def _mesh(step: Path, size: float, fine: float, x_fine: float):
    """Second-order tetrahedra, refined around the plate-arm junction."""
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber("General.Terminal", 0)
        gmsh.option.setNumber("General.NumThreads", os.cpu_count() or 1)
        gmsh.model.occ.importShapes(str(step))
        gmsh.model.occ.synchronize()
        f = gmsh.model.mesh.field
        f.add("Box", 1)
        for k, v in dict(VIn=fine, VOut=size, XMin=x_fine - 1, XMax=x_fine + 7, YMin=-1e3,
                         YMax=1e3, ZMin=-1e3, ZMax=1e3, Thickness=25).items():
            f.setNumber(1, k, v)
        f.setAsBackgroundMesh(1)
        for o in ("MeshSizeExtendFromBoundary", "MeshSizeFromPoints", "MeshSizeFromCurvature"):
            gmsh.option.setNumber("Mesh." + o, 0)
        gmsh.model.mesh.generate(3)
        gmsh.model.mesh.setOrder(2)
        gmsh.model.mesh.optimize("HighOrder")
        tags, xyz, _ = gmsh.model.mesh.getNodes()
        index = np.zeros(int(tags.max()) + 1, dtype=int)
        index[tags.astype(int)] = np.arange(len(tags))
        tets = index[gmsh.model.mesh.getElementsByType(11)[1].astype(int)].reshape(-1, 10)
        tris = index[gmsh.model.mesh.getElementsByType(9)[1].astype(int)].reshape(-1, 6)
        return xyz.reshape(-1, 3), tets, tris
    finally:
        gmsh.finalize()


def _read_frd(path: Path, n: int):
    """Read nodal displacement, stress and reaction blocks from a .frd file."""
    blocks = {"DISP": np.zeros((n, 3)), "STRESS": np.zeros((n, 6)), "FORC": np.zeros((n, 3))}
    seen, cur = set(), None
    with open(path) as fh:
        for line in fh:
            key = line[:3]
            if key == " -4":
                name = line[5:13].strip()
                cur = blocks.get(name)
                if cur is not None:
                    seen.add(name)
            elif key == " -3":
                cur = None
            elif key == " -1" and cur is not None:
                w = cur.shape[1]
                cur[int(line[3:13]) - 1] = [float(line[13 + 12 * i:25 + 12 * i]) for i in range(w)]
    if missing := set(blocks) - seen:
        raise SolverError(f"CalculiX output has no {', '.join(sorted(missing))}")
    return blocks["DISP"], blocks["STRESS"], blocks["FORC"]


def von_mises(s: np.ndarray) -> np.ndarray:
    x, y, z, xy, yz, zx = s.T
    return np.sqrt(0.5 * ((x - y) ** 2 + (y - z) ** 2 + (z - x) ** 2)
                   + 3 * (xy ** 2 + yz ** 2 + zx ** 2))


def analyse(model: cq.Workplane, mat: Material, force: float, size: float = 6.0,
            fine: float = 2.0, x_fine: float = 8.0) -> Result:
    """Fix the face at x = 0 and pull the face at the far end down with `force`.

    `model` is the whole part and `force` the whole load; the result covers the
    half with y >= 0.
    """
    ccx = os.environ.get("CCX") or shutil.which("ccx")
    if not ccx:
        raise SolverError("CalculiX (ccx) not found. Install it or set the CCX variable.")
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        t0 = time.perf_counter()
        half = model.intersect(cq.Workplane("XY").box(2e3, 1e3, 2e3, centered=(True, False, True)))
        cq.exporters.export(half, str(d / "part.step"))
        xyz, tets, tris = _mesh(d / "part.step", size, fine, x_fine)
        n = len(xyz)
        t1 = time.perf_counter()

        end = xyz[:, 0].max()
        fixed = np.flatnonzero(xyz[:, 0] < 1e-6)
        mirror = np.flatnonzero((xyz[:, 1] < 1e-6) & (xyz[:, 0] >= 1e-6))
        face = tris[(np.abs(xyz[tris][:, :, 0] - end) < 1e-6).all(axis=1)]
        # Uniform traction on 6-node triangles: each mid-side node takes a third
        # of the triangle's share and the corner nodes take none.
        a, b, c = (xyz[face[:, i]] for i in range(3))
        area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
        fz = np.zeros(n)
        for i in (3, 4, 5):
            np.add.at(fz, face[:, i], -force / 2 * area / area.sum() / 3)

        with open(d / "job.inp", "w") as fh:
            fh.write("*NODE, NSET=NALL\n")
            fh.writelines(f"{i + 1},{x:.9g},{y:.9g},{z:.9g}\n" for i, (x, y, z) in enumerate(xyz))
            fh.write("*ELEMENT, TYPE=C3D10, ELSET=EALL\n")
            # Gmsh and CalculiX number the last two mid-side nodes the other way round.
            order = [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]
            fh.writelines(f"{i + 1}," + ",".join(map(str, t)) + "\n"
                          for i, t in enumerate((tets[:, order] + 1).tolist()))
            fh.write("*NSET, NSET=FIX\n" + "".join(f"{i + 1},\n" for i in fixed))
            fh.write("*NSET, NSET=SYM\n" + "".join(f"{i + 1},\n" for i in mirror))
            fh.write(f"*MATERIAL, NAME=M\n*ELASTIC\n{mat.E},{mat.nu}\n"
                     "*SOLID SECTION, ELSET=EALL, MATERIAL=M\n"
                     "*STEP\n*STATIC\n*BOUNDARY\nFIX,1,3\nSYM,2,2\n*CLOAD\n")
            fh.writelines(f"{i + 1},3,{fz[i]:.9g}\n" for i in np.flatnonzero(fz))
            fh.write("*NODE FILE\nU,RF\n*EL FILE\nS\n*END STEP\n")
        run = subprocess.run([ccx, "-i", "job"], cwd=d, capture_output=True, text=True,
                             env={**os.environ, "OMP_NUM_THREADS": str(os.cpu_count() or 1)})
        if run.returncode or "*ERROR" in run.stdout or not (d / "job.frd").exists():
            raise SolverError("CalculiX failed:\n" + run.stdout[-1500:] + run.stderr[-500:])
        t2 = time.perf_counter()
        u, s, rf = _read_frd(d / "job.frd", n)
        t3 = time.perf_counter()

    return Result(xyz, u, s, von_mises(s), tris[:, :3], len(tets),
                  float(-fz @ u[:, 2] / fz.sum()), float(2 * rf[fixed, 2].sum()),
                  {"mesh": t1 - t0, "solve": t2 - t1, "read": t3 - t2})
