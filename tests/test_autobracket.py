import shutil

import numpy as np
import pytest

from autobracket import fea, geometry, verify
from autobracket.config import MATERIALS, load_problem

EXAMPLE = "examples/bracket.toml"
needs_ccx = pytest.mark.skipif(not shutil.which("ccx"), reason="CalculiX is not installed")


def test_bracket_volume_matches_hand_calculation():
    st, rt, rh, reach = 8.0, 6.0, 40.0, 120.0
    v = geometry.volume(geometry.bracket(st, rt, rh, reach))
    plate = 8 * 60 * 105 - 4 * np.pi / 4 * 9 ** 2 * 8
    arm = 40 * st * reach + rt * reach * (rh + geometry.RIB_TIP_H) / 2
    assert v > plate + arm                              # fillets only add material
    assert v == pytest.approx(plate + arm, rel=0.02)


def test_bracket_is_one_valid_solid_over_the_whole_range():
    p = load_problem(EXAMPLE)
    for st in p.bounds["shelf_t"]:
        for rt in p.bounds["rib_t"]:
            for rh in p.bounds["rib_h"]:
                s = geometry.bracket(st, rt, rh, p.reach)
                assert s.solids().size() == 1 and s.val().isValid()


def test_von_mises_known_cases():
    s = np.array([[100, 0, 0, 0, 0, 0], [0, 0, 0, 100, 0, 0], [50, 50, 50, 0, 0, 0]], float)
    assert fea.von_mises(s) == pytest.approx([100, 100 * 3 ** 0.5, 0])


def test_start_outside_bounds_is_rejected(tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_text(open(EXAMPLE).read().replace("shelf_t = 12.0", "shelf_t = 99.0"))
    with pytest.raises(ValueError, match="shelf_t"):
        load_problem(bad)


@needs_ccx
def test_fea_matches_beam_theory():
    for name, (got, want) in verify.beam_check().items():
        assert got == pytest.approx(want, rel=0.005), name


@needs_ccx
def test_deeper_rib_is_stiffer_and_load_is_balanced():
    m = MATERIALS["AL6061-T6"]
    a, b = (fea.analyse(geometry.bracket(8, 8, h, 120), m, 1000, 10, 4) for h in (25, 40))
    assert b.tip < a.tip and b.max_vm < a.max_vm
    assert a.reaction == pytest.approx(1000, rel=1e-3)
