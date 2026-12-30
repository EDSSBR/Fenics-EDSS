"""Fase 3: solidos 3D C3D20, C3D20R e C3D6; recusa explicita de C3D15, C3D8R e C3D8I."""
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from inp_parser import parse_inp  # noqa: E402
from inp_capabilities import validate_capabilities, InpNotImplementedError  # noqa: E402

EX = Path(__file__).resolve().parents[1] / "examples"


def _cube20(etype):
    # Cubo unitario C3D20: cantos 1..8, meios de aresta 9..20 (ordem CCX).
    c = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]
    edges = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4), (0, 4), (1, 5), (2, 6), (3, 7)]
    pts = c + [tuple(0.5 * (c[a][k] + c[b][k]) for k in range(3)) for a, b in edges]
    lines = ["*NODE"] + ["{0}, {1}, {2}, {3}".format(i + 1, *p) for i, p in enumerate(pts)]
    lines += ["*ELEMENT, TYPE={0}, ELSET=EALL".format(etype), "1, " + ", ".join(str(i) for i in range(1, 21))]
    lines += ["*MATERIAL, NAME=MAT", "*ELASTIC", "210000., 0.3", "*SOLID SECTION, ELSET=EALL, MATERIAL=MAT",
              "*BOUNDARY", "1, 1, 3", "4, 1, 3", "5, 1, 3", "8, 1, 3",
              "*STEP", "*STATIC", "*CLOAD", "2, 1, 10.", "*END STEP"]
    return chr(10).join(lines) + chr(10)


@pytest.mark.parametrize("etype", ["C3D20", "C3D20R"])
def test_hex20_aceito(tmp_path, etype):
    p = tmp_path / "cube.inp"
    p.write_text(_cube20(etype))
    model = parse_inp(str(p))
    assert len(model.elements[1].nodes) == 20
    validate_capabilities(model)


def _wedge_deck(etype, nnodes):
    nodes = [(0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1)]
    lines = ["*NODE"] + ["{0}, {1}, {2}, {3}".format(i + 1, *p) for i, p in enumerate(nodes[:nnodes])]
    lines += ["*ELEMENT, TYPE={0}, ELSET=EALL".format(etype), "1, " + ", ".join(str(i) for i in range(1, nnodes + 1))]
    lines += ["*MATERIAL, NAME=MAT", "*ELASTIC", "210000., 0.3", "*SOLID SECTION, ELSET=EALL, MATERIAL=MAT",
              "*STEP", "*STATIC", "*END STEP"]
    return chr(10).join(lines) + chr(10)


def test_c3d6_aceito(tmp_path):
    p = tmp_path / "w.inp"
    p.write_text(_wedge_deck("C3D6", 6))
    validate_capabilities(parse_inp(str(p)))


@pytest.mark.parametrize("etype,n", [("C3D15", 6), ("C3D8R", 8), ("C3D8I", 8)])
def test_nao_implementados_recusados_exit_2(tmp_path, etype, n):
    p = tmp_path / "r.inp"
    p.write_text(_wedge_deck(etype, n))
    out = tmp_path / "out"
    res = subprocess.run([sys.executable, str(SRC / "run_from_inp.py"), str(p), "--output-dir", str(out)],
                         capture_output=True, text=True)
    msg = res.stdout + res.stderr
    assert res.returncode == 2, msg
    assert "{0} nao implementado".format(etype) in msg, msg
    assert not list(out.glob("*.vtu")) if out.exists() else True


def test_malha_mista_c3d8_c3d20_recusada(tmp_path):
    txt = _cube20("C3D20")
    txt = txt.replace("*MATERIAL, NAME=MAT", "*ELEMENT, TYPE=C3D8, ELSET=E2" + chr(10) +
                      "2, 1, 2, 3, 4, 5, 6, 7, 8" + chr(10) + "*MATERIAL, NAME=MAT")
    p = tmp_path / "mix.inp"
    p.write_text(txt)
    with pytest.raises(InpNotImplementedError, match="misturados"):
        validate_capabilities(parse_inp(str(p)))


def test_hex20_elemento_serendipity_nodal():
    pytest.importorskip("basix")
    import numpy as np
    from fc_solids3d import hex20_displacement_element, nodal_serendipity_scalar
    b = nodal_serendipity_scalar().basix_element
    t = b.tabulate(0, b.points)[0][:, :, 0]
    assert b.dim == 20
    assert np.allclose(t, np.eye(20), atol=1e-12)
    assert hex20_displacement_element() is not None
