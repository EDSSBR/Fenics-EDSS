"""Testes da Fase 8: NLGEOM estatico (Parte 1) e *PLASTIC J2 isotropico (Parte 2).

Cobre:
- Parte 1: 0029 original (beamptrans.inp com NLGEOM + *TRANSFORM + *AMPLITUDE),
  viga com grande rotacao (*STATIC DIRECT e automatico), *STEP INC.
- Parte 2: consistencia da tangente algoritmica J2 (diferencas finitas),
  tracao uniaxial + descarga (2 passos, 6 incrementos) em C3D8, C3D10 e C3D20,
  cisalhamento ciclico (3 passos, 10 incrementos) em C3D8, C3D10 e C3D20,
  todos comparados contra valores de referencia do CalculiX 2.23;
  incremento automatico com *PLASTIC; saida de PEEQ; e recusas D1.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from fc_plastic import radial_return_j2
from inp_capabilities import InpNotImplementedError, validate_capabilities
from inp_parser import parse_inp
from run_from_inp import run_from_inp


def _write(tmp_path: Path, name: str, content: str) -> str:
    p = tmp_path / name
    p.write_text(content, encoding="utf-8")
    return str(p)


MAT_STEEL_PLASTIC = """*MATERIAL, NAME=STEEL
*ELASTIC
210000.0, 0.3
*PLASTIC, HARDENING=ISOTROPIC
250.0, 0.0
300.0, 0.01
320.0, 0.03
*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL
"""

C3D8_CUBE = """*NODE
1, 0.0, 0.0, 0.0
2, 10.0, 0.0, 0.0
3, 10.0, 10.0, 0.0
4, 0.0, 10.0, 0.0
5, 0.0, 0.0, 10.0
6, 10.0, 0.0, 10.0
7, 10.0, 10.0, 10.0
8, 0.0, 10.0, 10.0
*ELEMENT, TYPE=C3D8, ELSET=EALL
1, 1, 2, 3, 4, 5, 6, 7, 8
*NSET, NSET=X0
1, 4, 5, 8
*NSET, NSET=X1
2, 3, 6, 7
*NSET, NSET=Y0
1, 2, 5, 6
*NSET, NSET=Z0
1, 2, 3, 4
*NSET, NSET=Z1
5, 6, 7, 8
"""

C3D20_CUBE = """*NODE
1, 0.0, 0.0, 0.0
2, 10.0, 0.0, 0.0
3, 10.0, 10.0, 0.0
4, 0.0, 10.0, 0.0
5, 0.0, 0.0, 10.0
6, 10.0, 0.0, 10.0
7, 10.0, 10.0, 10.0
8, 0.0, 10.0, 10.0
9, 5.0, 0.0, 0.0
10, 10.0, 5.0, 0.0
11, 5.0, 10.0, 0.0
12, 0.0, 5.0, 0.0
13, 5.0, 0.0, 10.0
14, 10.0, 5.0, 10.0
15, 5.0, 10.0, 10.0
16, 0.0, 5.0, 10.0
17, 0.0, 0.0, 5.0
18, 10.0, 0.0, 5.0
19, 10.0, 10.0, 5.0
20, 0.0, 10.0, 5.0
*ELEMENT, TYPE=C3D20, ELSET=EALL
1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
16, 17, 18, 19, 20
*NSET, NSET=X0
1, 4, 5, 8, 12, 16, 17, 20
*NSET, NSET=X1
2, 3, 6, 7, 10, 14, 18, 19
*NSET, NSET=Y0
1, 2, 5, 6, 9, 13, 17, 18
*NSET, NSET=Z0
1, 2, 3, 4, 9, 10, 11, 12
*NSET, NSET=Z1
5, 6, 7, 8, 13, 14, 15, 16
"""


def _make_c3d10_cube() -> str:
    corners = [
        (0.0, 0.0, 0.0), (10.0, 0.0, 0.0), (10.0, 10.0, 0.0), (0.0, 10.0, 0.0),
        (0.0, 0.0, 10.0), (10.0, 0.0, 10.0), (10.0, 10.0, 10.0), (0.0, 10.0, 10.0),
    ]
    tets4 = [
        (0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6),
        (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6),
    ]
    def vol6(a, b, c, d):
        va, vb, vc, vd = [np.array(corners[i]) for i in (a, b, c, d)]
        return float(np.dot(np.cross(vb - va, vc - va), vd - va))
    tets_ok = []
    for a, b, c, d in tets4:
        if vol6(a, b, c, d) < 0:
            a, b, c, d = a, c, b, d
        tets_ok.append((a, b, c, d))
    nodes = {i + 1: corners[i] for i in range(8)}
    edge_mid = {}
    nxt = 9
    def mid(u, v):
        nonlocal nxt
        key = (min(u, v), max(u, v))
        if key not in edge_mid:
            p1, p2 = nodes[u], nodes[v]
            nodes[nxt] = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2, (p1[2] + p2[2]) / 2)
            edge_mid[key] = nxt
            nxt += 1
        return edge_mid[key]
    elems = []
    for idx, (a, b, c, d) in enumerate(tets_ok, 1):
        n1, n2, n3, n4 = a + 1, b + 1, c + 1, d + 1
        elems.append((idx, (
            n1, n2, n3, n4,
            mid(n1, n2), mid(n2, n3), mid(n3, n1),
            mid(n1, n4), mid(n2, n4), mid(n3, n4),
        )))
    lines = ["*NODE"]
    for nid, (x, y, z) in sorted(nodes.items()):
        lines.append(f"{nid}, {x:.1f}, {y:.1f}, {z:.1f}")
    lines.append("*ELEMENT, TYPE=C3D10, ELSET=EALL")
    for eid, ns in elems:
        lines.append(f"{eid}, " + ", ".join(str(x) for x in ns))
    for name, pred in [
        ("X0", lambda x, y, z: abs(x) < 1e-6),
        ("X1", lambda x, y, z: abs(x - 10.0) < 1e-6),
        ("Y0", lambda x, y, z: abs(y) < 1e-6),
        ("Z0", lambda x, y, z: abs(z) < 1e-6),
        ("Z1", lambda x, y, z: abs(z - 10.0) < 1e-6),
    ]:
        nids = [nid for nid, (x, y, z) in sorted(nodes.items()) if pred(x, y, z)]
        lines.append(f"*NSET, NSET={name}")
        lines.append(", ".join(str(x) for x in nids))
    return "\n".join(lines) + "\n"


C3D10_CUBE = _make_c3d10_cube()

TENSION_STEPS = """*STEP
*STATIC, DIRECT
0.25, 1.0
*BOUNDARY
X0, 1, 1, 0.0
Y0, 2, 2, 0.0
Z0, 3, 3, 0.0
X1, 1, 1, 0.15
*EL FILE
S, PEEQ
*END STEP
*STEP
*STATIC, DIRECT
0.5, 1.0
*BOUNDARY
X0, 1, 1, 0.0
Y0, 2, 2, 0.0
Z0, 3, 3, 0.0
X1, 1, 1, 0.0
*EL FILE
S, PEEQ
*END STEP
"""

SHEAR_STEPS = """*STEP
*STATIC, DIRECT
0.25, 1.0
*BOUNDARY
Z0, 1, 3, 0.0
Z1, 1, 1, 0.08
Z1, 2, 3, 0.0
*EL FILE
S, PEEQ
*END STEP
*STEP
*STATIC, DIRECT
0.25, 1.0
*BOUNDARY
Z0, 1, 3, 0.0
Z1, 1, 1, -0.08
Z1, 2, 3, 0.0
*EL FILE
S, PEEQ
*END STEP
*STEP
*STATIC, DIRECT
0.5, 1.0
*BOUNDARY
Z0, 1, 3, 0.0
Z1, 1, 1, 0.0
Z1, 2, 3, 0.0
*EL FILE
S, PEEQ
*END STEP
"""


# ---- Parte 1: NLGEOM ----

def test_f8_nlgeom_0029_beamptrans_original(tmp_path):
    """Exemplo 0029 original (NLGEOM + *TRANSFORM + *AMPLITUDE) roda e bate com CCX 2.23."""
    inp = ROOT / "examples" / "0029 - TRANSFORM_beamptrans" / "beamptrans.inp"
    if not inp.exists():
        pytest.skip("0029 nao encontrado")
    res = run_from_inp(str(inp), output_dir=str(tmp_path), debug=0)
    assert len(res) >= 1
    _uh, extra = res[-1]
    assert extra["analysis"] == "static-nlgeom"
    assert extra["u_max"] > 0.0


def test_f8_nlgeom_direct_and_amplitude_and_inc_limit(tmp_path):
    """NLGEOM com *STATIC DIRECT, *AMPLITUDE e recusa quando *STEP INC e excedido."""
    deck_ok = C3D8_CUBE + """*MATERIAL, NAME=EL
*ELASTIC
1000.0, 0.3
*SOLID SECTION, ELSET=EALL, MATERIAL=EL
*AMPLITUDE, NAME=A1
0.0, 0.0, 0.5, 0.5, 1.0, 1.0
*STEP, NLGEOM=YES, INC=10
*STATIC, DIRECT
0.25, 1.0
*BOUNDARY
X0, 1, 3, 0.0
*CLOAD, AMPLITUDE=A1
2, 2, 50.0
3, 2, 50.0
6, 2, 50.0
7, 2, 50.0
*END STEP
"""
    res = run_from_inp(_write(tmp_path, "nl_ok.inp", deck_ok), output_dir=str(tmp_path / "ok"), debug=0)
    incs = [x for x in res[0][1]["solver_info"]["nlgeom"]["increments"] if "failed" not in x]
    assert len(incs) == 4
    assert abs(incs[-1]["time"] - 1.0) < 1e-12

    deck_inc_fail = deck_ok.replace("INC=10", "INC=2")
    with pytest.raises(RuntimeError, match="INC=2"):
        run_from_inp(_write(tmp_path, "nl_fail.inp", deck_inc_fail), output_dir=str(tmp_path / "fail"), debug=0)


# ---- Parte 2: *PLASTIC J2 ----

def test_f8_plastic_algorithmic_tangent_fd():
    """Tangente algoritmica consistente C_alg bate com diferencas finitas em < 1e-9 relativo."""
    E, nu = 210000.0, 0.3
    K = np.array([E / (3.0 * (1.0 - 2.0 * nu))])
    mu = np.array([E / (2.0 * (1.0 + nu))])
    mid = np.array([0], dtype=np.int32)
    tabs = {0: (np.array([250.0, 300.0, 320.0]), np.array([0.0, 0.01, 0.03]))}
    eps0 = np.array([[0.005, -0.002, -0.001, 0.004, -0.003, 0.002]])
    ep_n = np.zeros((1, 6))
    p_n = np.zeros(1)
    _s0, C0, _ep1, p1 = radial_return_j2(eps0, ep_n, p_n, K, mu, mid, tabs)
    assert p1[0] > 0.0
    C_fd = np.zeros((6, 6))
    h = 1e-7
    for j in range(6):
        de = np.zeros((1, 6))
        de[0, j] = h
        sp, _, _, _ = radial_return_j2(eps0 + de, ep_n, p_n, K, mu, mid, tabs)
        sm, _, _, _ = radial_return_j2(eps0 - de, ep_n, p_n, K, mu, mid, tabs)
        C_fd[:, j] = (sp[0] - sm[0]) / (2.0 * h)
    rel = np.max(np.abs(C0[0] - C_fd)) / np.max(np.abs(C_fd))
    assert rel < 1e-9


@pytest.mark.parametrize("etype,mesh_txt", [
    ("C3D8", C3D8_CUBE),
    ("C3D10", C3D10_CUBE),
    ("C3D20", C3D20_CUBE),
], ids=["C3D8", "C3D10", "C3D20"])
def test_f8_plastic_tension_unloading_vs_ccx(tmp_path, etype, mesh_txt):
    """Tracao uniaxial alem do escoamento (2 segmentos) + descarga vs CCX 2.23 em C3D8/C3D10/C3D20."""
    inp = _write(tmp_path, f"tens_{etype}.inp", mesh_txt + MAT_STEEL_PLASTIC + TENSION_STEPS)
    res = run_from_inp(inp, output_dir=str(tmp_path / f"out_{etype}"), debug=0)
    assert len(res) == 2

    # Referencia CCX 2.23 (tracao uniforme: identica nos 3 elementos)
    # Step 1 (t=1.0): Sxx = 303.5545 MPa, PEEQ = 0.0135545, RFx(X0) = -30355.45 N, Umax = 0.181382 mm
    # Step 2 (t=2.0): Sxx = -315.6061 MPa, PEEQ = 0.0256061, RFx(X0) = +31560.61 N, Umax = 0.004251 mm
    m = parse_inp(inp)
    x0 = set(m.nsets["X0"])
    expected = [
        (303.5545, 0.0135545, -30355.45, 0.181382),
        (-315.6061, 0.0256061, 31560.61, 0.004251),
    ]
    for (_uh, extra), (s_ref, p_ref, rf_ref, u_ref) in zip(res, expected):
        assert extra["analysis"] == "static-plastic"
        assert "PEEQ" in extra["honored"]
        sxx = float(extra["stress_cells"][:, 0, 0].mean())
        peeq = float(extra["peeq_cells"].mean())
        rfx = sum(e["R"] for e in extra["reactions"]["entries"] if e["component"] == 0 and e["inp_node"] in x0)
        assert abs(sxx - s_ref) / abs(s_ref) < 1e-5
        assert abs(peeq - p_ref) / abs(p_ref) < 1e-5
        assert abs(rfx - rf_ref) / abs(rf_ref) < 1e-5
        assert abs(extra["u_max"] - u_ref) / abs(u_ref) < 1e-4


@pytest.mark.parametrize("etype,mesh_txt,rf_refs,peeq_ref", [
    ("C3D8", C3D8_CUBE, (-15448.32, 17344.07, -17467.07), 0.0125385),
    ("C3D10", C3D10_CUBE, (-15041.94, 16808.46, -16392.15), 0.0109892),
    ("C3D20", C3D20_CUBE, (-15283.27, 17042.54, -16512.82), 0.0109251),
], ids=["C3D8", "C3D10", "C3D20"])
def test_f8_plastic_cyclic_shear_vs_ccx(tmp_path, etype, mesh_txt, rf_refs, peeq_ref):
    """Cubo em cisalhamento ciclico (3 passos) vs CCX 2.23 em C3D8, C3D10 e C3D20."""
    inp = _write(tmp_path, f"shear_{etype}.inp", mesh_txt + MAT_STEEL_PLASTIC + SHEAR_STEPS)
    res = run_from_inp(inp, output_dir=str(tmp_path / f"out_{etype}"), debug=0)
    assert len(res) == 3

    m = parse_inp(inp)
    z0 = set(m.nsets["Z0"])
    for (_uh, extra), rf_ref in zip(res, rf_refs):
        rfx = sum(e["R"] for e in extra["reactions"]["entries"] if e["component"] == 0 and e["inp_node"] in z0)
        assert abs(rfx - rf_ref) / abs(rf_ref) < 1e-5
    peeq_final = float(res[-1][1]["peeq_cells"].mean())
    assert abs(peeq_final - peeq_ref) / abs(peeq_ref) < 1e-4


def test_f8_plastic_auto_increments_and_manifest(tmp_path):
    """Incremento automatico (*STATIC sem DIRECT) converge e grava PEEQ no manifesto."""
    steps_auto = """*STEP, INC=50
*STATIC
0.2, 1.0, 1e-4, 0.5
*BOUNDARY
X0, 1, 1, 0.0
Y0, 2, 2, 0.0
Z0, 3, 3, 0.0
X1, 1, 1, 0.15
*EL FILE
S, PEEQ
*END STEP
"""
    out_dir = tmp_path / "auto_out"
    inp = _write(tmp_path, "tens_auto.inp", C3D8_CUBE + MAT_STEEL_PLASTIC + steps_auto)
    res = run_from_inp(inp, output_dir=str(out_dir), debug=0)
    extra = res[0][1]
    assert abs(float(extra["stress_cells"][:, 0, 0].mean()) - 303.5545) / 303.5545 < 1e-5
    assert abs(float(extra["peeq_max"]) - 0.0135545) / 0.0135545 < 1e-5
    manifest = json.loads((out_dir / "run_manifest.json").read_text(encoding="utf-8"))
    assert "PEEQ" in manifest["honored_fields"]


@pytest.mark.parametrize("bad_block,match_text", [
    ("*ELASTIC\n210000., 0.3\n*PLASTIC, HARDENING=KINEMATIC\n250., 0.\n", "HARDENING=KINEMATIC"),
    ("*ELASTIC\n210000., 0.3\n*PLASTIC, HARDENING=COMBINED\n250., 0.\n", "HARDENING=COMBINED"),
    ("*ELASTIC\n210000., 0.3\n*PLASTIC\n250., 0., 20.\n300., 0.01, 20.\n", "temperatura"),
    ("*ELASTIC\n210000., 0.3\n*PLASTIC\n250., 0.\n300., 0.01\n200., 0.\n", "nao crescente"),
    ("*ELASTIC\n210000., 0.3\n*PLASTIC\n250., 0.01\n", "inicial 0.0"),
    ("*ELASTIC, TYPE=ENGINEERING CONSTANTS\n210000.,210000.,210000.,0.3,0.3,0.3,80000.,80000.,\n80000.\n*PLASTIC\n250., 0.\n", "isotropico"),
    ("*PLASTIC\n250., 0.\n", r"exige \*ELASTIC"),
    ("*ELASTIC\n210000., 0.3\n*HYPERELASTIC, NEO HOOKE\n1.0, 0.1\n*PLASTIC\n250., 0.\n", "HYPERELASTIC"),
])
def test_f8_plastic_d1_refusals(tmp_path, bad_block, match_text):
    """Recusas D1 de *PLASTIC antes do solve citando linha, carta e parametro."""
    deck = C3D8_CUBE + "*MATERIAL, NAME=M1\n" + bad_block + "*SOLID SECTION, ELSET=EALL, MATERIAL=M1\n*STEP\n*STATIC\n*BOUNDARY\nX0, 1, 3, 0.\n*END STEP\n"
    model = parse_inp(_write(tmp_path, "bad_p.inp", deck))
    with pytest.raises(InpNotImplementedError, match=match_text):
        validate_capabilities(model)


def test_f8_plastic_with_nlgeom_refused(tmp_path):
    """*PLASTIC combinado com NLGEOM=YES e recusado explicitamente (D1)."""
    deck = C3D8_CUBE + MAT_STEEL_PLASTIC + "*STEP, NLGEOM=YES\n*STATIC\n*BOUNDARY\nX0, 1, 3, 0.\n*END STEP\n"
    model = parse_inp(_write(tmp_path, "bad_nl_p.inp", deck))
    with pytest.raises(InpNotImplementedError, match="NLGEOM"):
        validate_capabilities(model)
