"""Parametric CAD model (CadQuery).

Axes: x points out from the wall, y across the bracket, z up.
The wall face of the plate is x = 0 and the top of the shelf is z = 0.
"""
from __future__ import annotations

import cadquery as cq

PLATE_T = 8.0           # wall plate thickness
PLATE_W = 60.0
PLATE_TOP = 25.0        # plate edge above the shelf top
PLATE_BOTTOM = -80.0
SHELF_W = 40.0
RIB_TIP_H = 3.0         # rib depth left at the free end
FILLET = 4.0
BOLT_D = 9.0            # clearance for M8
BOLT_YZ = ((-20.0, 15.0), (20.0, 15.0), (-20.0, -69.0), (20.0, -69.0))


def bracket(shelf_t: float, rib_t: float, rib_h: float, reach: float) -> cq.Workplane:
    """Wall plate + shelf + tapered rib. rib_h is the rib depth at the plate."""
    end = PLATE_T + reach
    plate = (
        cq.Workplane("XY")
        .box(PLATE_T, PLATE_W, PLATE_TOP - PLATE_BOTTOM, centered=(False, True, False))
        .translate((0, 0, PLATE_BOTTOM))
    )
    shelf = (
        cq.Workplane("XY")
        .box(end, SHELF_W, shelf_t, centered=(False, True, False))
        .translate((0, 0, -shelf_t))
    )
    rib = (
        cq.Workplane("XZ")
        .polyline([
            (0, -shelf_t / 2),
            (0, -shelf_t - rib_h),
            (PLATE_T, -shelf_t - rib_h),
            (end, -shelf_t - RIB_TIP_H),
            (end, -shelf_t / 2),
        ])
        .close()
        .extrude(rib_t / 2, both=True)
    )
    body = plate.union(shelf).union(rib).clean()
    # Round every edge where the arm meets the plate: a sharp inside corner has
    # no finite stress, so the FEA result there would only follow the mesh.
    tol = 1e-3
    root = cq.selectors.BoxSelector(
        (PLATE_T - tol, -SHELF_W / 2 - tol, -shelf_t - rib_h - tol),
        (PLATE_T + tol, SHELF_W / 2 + tol, tol),
        boundingbox=True,
    )
    body = body.edges(root).fillet(FILLET)
    holes = (
        cq.Workplane("YZ").pushPoints(BOLT_YZ).circle(BOLT_D / 2).extrude(PLATE_T)
    )
    return body.cut(holes)


def beam(length: float, width: float, height: float) -> cq.Workplane:
    """Plain rectangular cantilever, used to check the FEA against theory."""
    return cq.Workplane("XY").box(length, width, height, centered=(False, True, True))


def volume(model: cq.Workplane) -> float:
    return model.val().Volume()
