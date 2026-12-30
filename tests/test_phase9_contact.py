"""Testes da Fase 9: *TIE e *CONTACT PAIR (NODE TO SURFACE, LINEAR/EXPONENTIAL, *CLEARANCE)."""

from __future__ import annotations

import json
import os
import pathlib
import subprocess
import sys

import numpy as np
import pytest

REPO = pathlib.Path(__file__).resolve().parent.parent
SRC = REPO / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from inp_parser import parse_inp, effective_steps
from inp_capabilities import validate_capabilities, InpNotImplementedError
from fc_profile import FCProfileError
from fc_contact import resolve_tie_bindings, run_contact_static_step
from fc_constraints import _build_node_maps
from run_from_inp import StaticContext, run_linear_static_step


def _run_cli(inp_path: pathlib.Path, out_dir: pathlib.Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable, str(SRC / "run_from_inp.py"),
            str(inp_path), "--output-dir", str(out_dir),
            "--units", "mm-N-MPa-t-s", "--solver", "lu",
        ],
        capture_output=True, text=True,
    )


def _solve_tie(inp_path: pathlib.Path, out_dir: pathlib.Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    m = parse_inp(str(inp_path))
    validate_capabilities(m)
    resolve_tie_bindings(m, adjust=True)
    ctx = StaticContext(m, debug=0)
    st = effective_steps(m)[0]
    uh, extra = run_linear_static_step(m, st, str(out_dir / "res_1"), debug=0, solver="lu", ctx=ctx)
    _m = _build_node_maps(ctx, m, st)
    solid_map, dof_of = _m[2], _m[-2]
    ua = uh.x.array
    u_by_node = {
        nid: np.array([ua[dof_of(nid, 1)], ua[dof_of(nid, 2)], ua[dof_of(nid, 3)]])
        for nid in solid_map
    }
    return u_by_node, extra


def _solve_contact(inp_path: pathlib.Path, out_dir: pathlib.Path):
    out_dir.mkdir(parents=True, exist_ok=True)
    m = parse_inp(str(inp_path))
    validate_capabilities(m)
    ctx = StaticContext(m, debug=0)
    st = effective_steps(m)[0]
    uh, extra = run_contact_static_step(m, st, str(out_dir / "res_1"), ctx, solver="lu", debug=0)
    _m = _build_node_maps(ctx, m, st)
    solid_map, dof_of = _m[2], _m[-2]
    ua = uh.x.array
    u_by_node = {
        nid: np.array([ua[dof_of(nid, 1)], ua[dof_of(nid, 2)], ua[dof_of(nid, 3)]])
        for nid in solid_map
    }
    return u_by_node, extra


# ---------------------------------------------------------------------------
# Parte 1: *TIE
# ---------------------------------------------------------------------------

def test_tie_catalog_beamptied1_c3d20r(tmp_path):
    """0023 - TIE_beamptied1 (C3D20R, 282 nos): bate com CCX 2.23 (max_U = 8.806897e-2)."""
    inp = REPO / "examples" / "0023 - TIE_beamptied1" / "beamptied1.inp"
    if not inp.exists():
        pytest.skip("Catalogo 0023 ausente")
    u_map, _ = _solve_tie(inp, tmp_path / "out")
    max_u = max(float(np.linalg.norm(v)) for v in u_map.values())
    assert abs(max_u - 8.806897e-2) / 8.806897e-2 < 1e-6
    # No 1 do CCX: (1.537638e-4, 2.733636e-2, 6.100749e-3)
    assert np.allclose(u_map[1], [1.537638e-4, 2.733636e-2, 6.100749e-3], rtol=1e-5, atol=1e-8)


def test_tie_adjust_yes_vs_no(tmp_path):
    """*TIE com folga 0.1: ADJUST=YES move escravos (uz=-0.021), ADJUST=NO mantem (uz=-0.020)."""
    base = """*NODE, NSET=Nall
1, 0., 0., 0.
2, 1., 0., 0.
3, 1., 1., 0.
4, 0., 1., 0.
5, 0., 0., 1.
6, 1., 0., 1.
7, 1., 1., 1.
8, 0., 1., 1.
9, 0., 0., 1.1
10, 1., 0., 1.1
11, 1., 1., 1.1
12, 0., 1., 1.1
13, 0., 0., 2.1
14, 1., 0., 2.1
15, 1., 1., 2.1
16, 0., 1., 2.1
*ELEMENT, TYPE=C3D8, ELSET=Ebot
1, 1, 2, 3, 4, 5, 6, 7, 8
*ELEMENT, TYPE=C3D8, ELSET=Etop
2, 9, 10, 11, 12, 13, 14, 15, 16
*ELSET, ELSET=Eall
Ebot, Etop
*NSET, NSET=Nfix
1, 2, 3, 4
*NSET, NSET=Nxy
5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16
*NSET, NSET=Ntop
13, 14, 15, 16
*SURFACE, NAME=Smast, TYPE=ELEMENT
Ebot, S2
*SURFACE, NAME=Sslav, TYPE=ELEMENT
Etop, S1
*TIE, NAME=T1, POSITION TOLERANCE=0.2, ADJUST={adj}
Sslav, Smast
*MATERIAL, NAME=EL
*ELASTIC
10000., 0.0
*SOLID SECTION, ELSET=Eall, MATERIAL=EL
*BOUNDARY
Nfix, 1, 3
Nxy, 1, 2
*STEP
*STATIC
*CLOAD
Ntop, 3, -25.
*END STEP
"""
    p_yes = tmp_path / "yes.inp"
    p_yes.write_text(base.format(adj="YES"))
    u_yes, _ = _solve_tie(p_yes, tmp_path / "out_yes")
    assert abs(u_yes[13][2] - (-0.021)) < 1e-12
    assert abs(u_yes[9][2] - (-0.010)) < 1e-12

    p_no = tmp_path / "no.inp"
    p_no.write_text(base.format(adj="NO"))
    u_no, _ = _solve_tie(p_no, tmp_path / "out_no")
    assert abs(u_no[13][2] - (-0.020)) < 1e-12
    assert abs(u_no[9][2] - (-0.010)) < 1e-12


def test_tie_noncoincident_1x1_to_2x2(tmp_path):
    """*TIE malha nao coincidente 1x1 -> 2x2 C3D8 com carga 3D: bate com CCX (max_U=1.635449e-2)."""
    deck = """*NODE, NSET=Nall
1, 0., 0., 0.
2, 2., 0., 0.
3, 2., 2., 0.
4, 0., 2., 0.
5, 0., 0., 1.
6, 2., 0., 1.
7, 2., 2., 1.
8, 0., 2., 1.
11, 0., 0., 1.
12, 1., 0., 1.
13, 2., 0., 1.
14, 0., 1., 1.
15, 1., 1., 1.
16, 2., 1., 1.
17, 0., 2., 1.
18, 1., 2., 1.
19, 2., 2., 1.
21, 0., 0., 2.
22, 1., 0., 2.
23, 2., 0., 2.
24, 0., 1., 2.
25, 1., 1., 2.
26, 2., 1., 2.
27, 0., 2., 2.
28, 1., 2., 2.
29, 2., 2., 2.
*ELEMENT, TYPE=C3D8, ELSET=Ebot
1, 1, 2, 3, 4, 5, 6, 7, 8
*ELEMENT, TYPE=C3D8, ELSET=Etop
2, 11, 12, 15, 14, 21, 22, 25, 24
3, 12, 13, 16, 15, 22, 23, 26, 25
4, 14, 15, 18, 17, 24, 25, 28, 27
5, 15, 16, 19, 18, 25, 26, 29, 28
*ELSET, ELSET=Eall
Ebot, Etop
*NSET, NSET=Nfix
1, 2, 3, 4
*SURFACE, NAME=Smast, TYPE=ELEMENT
Ebot, S2
*SURFACE, NAME=Sslav, TYPE=ELEMENT
Etop, S1
*TIE, NAME=T_NC, POSITION TOLERANCE=0.05
Sslav, Smast
*MATERIAL, NAME=EL
*ELASTIC
210000., 0.3
*SOLID SECTION, ELSET=Eall, MATERIAL=EL
*BOUNDARY
Nfix, 1, 3
*STEP
*STATIC
*CLOAD
21, 1, 100.
29, 3, -400.
25, 2, 50.
*END STEP
"""
    p = tmp_path / "nc.inp"
    p.write_text(deck)
    u_map, _ = _solve_tie(p, tmp_path / "out_nc")
    max_u = max(float(np.linalg.norm(v)) for v in u_map.values())
    assert abs(max_u - 1.635449e-2) / 1.635449e-2 < 1e-5
    # No central escravo 15 deve ser media exata dos 4 cantos mestres 5,6,7,8
    u_mid = 0.25 * (u_map[5] + u_map[6] + u_map[7] + u_map[8])
    assert np.allclose(u_map[15], u_mid, atol=1e-12)


# ---------------------------------------------------------------------------
# Parte 2: *CONTACT PAIR (NODE TO SURFACE), *SURFACE BEHAVIOR, *CLEARANCE
# ---------------------------------------------------------------------------

def _two_blocks_contact_deck(gap: float = 0.0, clearance: float | None = None, disp_bc: bool = False) -> str:
    z0 = 1.0 + gap
    z1 = 2.0 + gap
    cl_line = f"*CLEARANCE, MASTER=Smast, SLAVE=Sslav, VALUE={clearance}\n" if clearance is not None else ""
    if disp_bc:
        step_body = "*STATIC, DIRECT\n0.25, 1.0\n*BOUNDARY\nNtop, 3, 3, -0.02"
    else:
        step_body = "*STATIC\n*CLOAD\nNtop, 3, -25."
    return f"""*NODE, NSET=Nall
1, 0., 0., 0.
2, 1., 0., 0.
3, 1., 1., 0.
4, 0., 1., 0.
5, 0., 0., 1.
6, 1., 0., 1.
7, 1., 1., 1.
8, 0., 1., 1.
9, 0., 0., {z0}
10, 1., 0., {z0}
11, 1., 1., {z0}
12, 0., 1., {z0}
13, 0., 0., {z1}
14, 1., 0., {z1}
15, 1., 1., {z1}
16, 0., 1., {z1}
*ELEMENT, TYPE=C3D8, ELSET=Ebot
1, 1, 2, 3, 4, 5, 6, 7, 8
*ELEMENT, TYPE=C3D8, ELSET=Etop
2, 9, 10, 11, 12, 13, 14, 15, 16
*ELSET, ELSET=Eall
Ebot, Etop
*NSET, NSET=Nfix
1, 2, 3, 4
*NSET, NSET=Nxy
5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16
*NSET, NSET=Ntop
13, 14, 15, 16
*SURFACE, NAME=Smast, TYPE=ELEMENT
Ebot, S2
*SURFACE, NAME=Sslav, TYPE=ELEMENT
Etop, S1
*MATERIAL, NAME=EL
*ELASTIC
10000., 0.0
*SOLID SECTION, ELSET=Eall, MATERIAL=EL
*BOUNDARY
Nfix, 1, 3
Nxy, 1, 2
*SURFACE INTERACTION, NAME=SI1
*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR
100000., 1.e-6, 1.e-6
*CONTACT PAIR, INTERACTION=SI1, TYPE=NODE TO SURFACE
Sslav, Smast
{cl_line}*STEP
{step_body}
*END STEP
"""


def test_contact_linear_two_blocks_exact(tmp_path):
    """Dois blocos C3D8 empilhados com *CONTACT PAIR LINEAR: U, CPRESS e RF exatos."""
    p = tmp_path / "blocks.inp"
    p.write_text(_two_blocks_contact_deck(gap=0.0, disp_bc=False))
    out = tmp_path / "out"
    u_map, extra = _solve_contact(p, out)
    assert abs(u_map[5][2] - (-0.010)) < 1e-12
    assert abs(u_map[9][2] - (-0.011)) < 1e-12
    assert abs(u_map[13][2] - (-0.021)) < 1e-12
    cinfo = extra["contact"]
    assert cinfo["n_increments"] == 1
    assert abs(cinfo["increments"][0]["total_contact_force"] - 100.0) < 1e-9
    assert abs(cinfo["increments"][0]["max_cpress"] - 100.0) < 1e-9
    assert abs(cinfo["increments"][0]["reactions"]["Rz"] - 100.0) < 1e-9
    assert (out / "res_1_contact.json").exists()
    assert (out / "res_1_contact.csv").exists()


def test_contact_incremental_gap_and_clearance(tmp_path):
    """Folga 0.005 (geometrica e via *CLEARANCE) em 4 incrementos: bate com CCX 2.23."""
    expected_fn = [0.0, 23.809524, 47.619048, 71.428571]
    for tag, deck in [
        ("geom", _two_blocks_contact_deck(gap=0.005, disp_bc=True)),
        ("clear", _two_blocks_contact_deck(gap=0.0, clearance=0.005, disp_bc=True)),
    ]:
        p = tmp_path / f"{tag}.inp"
        p.write_text(deck)
        _, extra = _solve_contact(p, tmp_path / f"out_{tag}")
        incs = extra["contact"]["increments"]
        assert len(incs) == 4
        for inc, ref_fn in zip(incs, expected_fn):
            assert abs(inc["total_contact_force"] - ref_fn) < 1e-4


def test_contact_hertz_partial_active_set(tmp_path):
    """Indentador curvo (Hertz aproximado, conjunto ativo parcial 6/10 nos) vs CCX 2.23."""
    deck = """*NODE, NSET=Nall
1, -2., 0., 0.
2, -1., 0., 0.
3,  0., 0., 0.
4,  1., 0., 0.
5,  2., 0., 0.
6, -2., 1., 0.
7, -1., 1., 0.
8,  0., 1., 0.
9,  1., 1., 0.
10, 2., 1., 0.
11, -2., 0., 1.
12, -1., 0., 1.
13,  0., 0., 1.
14,  1., 0., 1.
15,  2., 0., 1.
16, -2., 1., 1.
17, -1., 1., 1.
18,  0., 1., 1.
19,  1., 1., 1.
20,  2., 1., 1.
21, -2., 0., 1.020
22, -1., 0., 1.005
23,  0., 0., 1.000
24,  1., 0., 1.005
25,  2., 0., 1.020
26, -2., 1., 1.020
27, -1., 1., 1.005
28,  0., 1., 1.000
29,  1., 1., 1.005
30,  2., 1., 1.020
31, -2., 0., 2.
32, -1., 0., 2.
33,  0., 0., 2.
34,  1., 0., 2.
35,  2., 0., 2.
36, -2., 1., 2.
37, -1., 1., 2.
38,  0., 1., 2.
39,  1., 1., 2.
40,  2., 1., 2.
*ELEMENT, TYPE=C3D8, ELSET=Ebase
1, 1, 2, 7, 6, 11, 12, 17, 16
2, 2, 3, 8, 7, 12, 13, 18, 17
3, 3, 4, 9, 8, 13, 14, 19, 18
4, 4, 5, 10, 9, 14, 15, 20, 19
*ELEMENT, TYPE=C3D8, ELSET=Eind
5, 21, 22, 27, 26, 31, 32, 37, 36
6, 22, 23, 28, 27, 32, 33, 38, 37
7, 23, 24, 29, 28, 33, 34, 39, 38
8, 24, 25, 30, 29, 34, 35, 40, 39
*ELSET, ELSET=Eall
Ebase, Eind
*NSET, NSET=Nbot
1, 2, 3, 4, 5, 6, 7, 8, 9, 10
*NSET, NSET=Ntop
31, 32, 33, 34, 35, 36, 37, 38, 39, 40
*SURFACE, NAME=Smast, TYPE=ELEMENT
Ebase, S2
*SURFACE, NAME=Sslav, TYPE=ELEMENT
Eind, S1
*MATERIAL, NAME=EL
*ELASTIC
10000., 0.3
*SOLID SECTION, ELSET=Eall, MATERIAL=EL
*BOUNDARY
Nbot, 1, 3
Nall, 2, 2
Ntop, 1, 1
*SURFACE INTERACTION, NAME=SI1
*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR
100000., 1.e-6, 1.e-6
*CONTACT PAIR, INTERACTION=SI1, TYPE=NODE TO SURFACE
Sslav, Smast
*STEP
*STATIC, DIRECT
0.5, 1.0
*BOUNDARY
Ntop, 3, 3, -0.015
*END STEP
"""
    p = tmp_path / "hertz.inp"
    p.write_text(deck)
    _, extra = _solve_contact(p, tmp_path / "out_hertz")
    incs = extra["contact"]["increments"]
    assert len(incs) == 2
    assert incs[1]["n_active"] == 6
    # CCX 2.23: inc 1 = 76.1585, inc 2 = 210.389187
    assert abs(incs[0]["total_contact_force"] - 76.1585) / 76.1585 < 1e-3
    assert abs(incs[1]["total_contact_force"] - 210.389187) / 210.389187 < 1e-3


def test_contact_exponential_catalog_contact1_adapted(tmp_path):
    """0058 - CONTACT_PAIR_contact1 (sem NLGEOM, EXPONENTIAL + *EQUATION): bate com CCX 2.23."""
    orig = REPO / "examples" / "0058 - CONTACT_PAIR_contact1" / "contact1.inp"
    if not orig.exists():
        pytest.skip("Catalogo 0058 ausente")
    p = tmp_path / "contact1_lin.inp"
    p.write_text(orig.read_text().replace("*STEP,NLGEOM", "*STEP"))
    u_map, extra = _solve_contact(p, tmp_path / "out_c1")
    max_u = max(float(np.linalg.norm(v)) for v in u_map.values())
    assert abs(max_u - 2.987417e-6) / 2.987417e-6 < 1e-5
    assert abs(extra["contact"]["increments"][0]["reactions"]["Rz"] - 1.0) < 1e-9


# ---------------------------------------------------------------------------
# Recusas D1 (exit 2 antes do solve)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("case,snippet", [
    ("s2s", _two_blocks_contact_deck().replace("NODE TO SURFACE", "SURFACE TO SURFACE")),
    ("hard", _two_blocks_contact_deck().replace("PRESSURE-OVERCLOSURE=LINEAR\n100000., 1.e-6, 1.e-6", "PRESSURE-OVERCLOSURE=HARD")),
    ("friction", _two_blocks_contact_deck().replace("*CONTACT PAIR", "*FRICTION\n0.2, 1000.\n*CONTACT PAIR")),
    ("tie_cyclic", _two_blocks_contact_deck().replace("*SURFACE INTERACTION", "*TIE, NAME=T1, CYCLIC SYMMETRY\nSslav, Smast\n*SURFACE INTERACTION")),
])
def test_phase9_d1_rejections_exit2(tmp_path, case, snippet):
    """Recursos de contato nao implementados devem ser recusados com exit 2 (D1)."""
    p = tmp_path / f"rej_{case}.inp"
    p.write_text(snippet)
    res = _run_cli(p, tmp_path / f"out_{case}")
    assert res.returncode == 2, f"{case}: esperado exit 2, obtido {res.returncode}\n{res.stdout}\n{res.stderr}"


# ---------------------------------------------------------------------------
# Correções após a validação do Luiz (30/12/2026): CLI, DIRECT e K padrão
# ---------------------------------------------------------------------------

def _assert_cli_ok(res, out: pathlib.Path, base: str):
    assert res.returncode == 0, f"exit {res.returncode}\n{res.stdout}\n{res.stderr}"
    manifest = out / "run_manifest.json"
    assert manifest.exists(), "run_manifest.json ausente"
    man = json.loads(manifest.read_text())
    assert man.get("status", "ok") == "ok"
    names = [pathlib.Path(a["path"]).name for a in man["artifacts"]]
    assert f"{base}.pvd" in names, names
    pvd = out / f"{base}.pvd"
    assert pvd.exists(), "PVD de U ausente"
    vtus = list(out.glob(f"{base}_p*.vtu")) + list(out.glob(f"{base}.vtu"))
    pvtu = list(out.glob(f"{base}*.pvtu"))
    assert vtus or pvtu or ".vtu" in pvd.read_text(), "VTU de U ausente"
    for n in names:
        assert (out / n).exists(), f"artefato do manifesto ausente: {n}"
    return man


@pytest.mark.parametrize("tag,deck", [
    ("force", _two_blocks_contact_deck(gap=0.0, disp_bc=False)),
    ("geom", _two_blocks_contact_deck(gap=0.005, disp_bc=True)),
    ("clear", _two_blocks_contact_deck(gap=0.0, clearance=0.005, disp_bc=True)),
    ("expon", None),
])
def test_cli_contact_pair_exit0_vtu_manifest(tmp_path, tag, deck):
    """Todo caso com *CONTACT PAIR pela CLI (run_from_inp.py) sai com exit 0, VTU de U e manifesto."""
    if deck is None:
        deck = _two_blocks_contact_deck(gap=0.0, disp_bc=False).replace(
            "PRESSURE-OVERCLOSURE=LINEAR\n100000., 1.e-6, 1.e-6",
            "PRESSURE-OVERCLOSURE=EXPONENTIAL\n1.e-4, 1.0")
    p = tmp_path / f"{tag}.inp"
    p.write_text(deck)
    out = tmp_path / f"cli_{tag}"
    man = _assert_cli_ok(_run_cli(p, out), out, f"{tag}_1")
    names = [pathlib.Path(a["path"]).name for a in man["artifacts"]]
    assert f"{tag}_1_contact.json" in names and f"{tag}_1_contact.csv" in names


def test_cli_tie_exit0_vtu_manifest(tmp_path):
    """*TIE (0023 beamptied1) pela CLI: exit 0, VTU de U e manifesto."""
    inp = REPO / "examples" / "0023 - TIE_beamptied1" / "beamptied1.inp"
    if not inp.exists():
        pytest.skip("Catalogo 0023 ausente")
    out = tmp_path / "cli_tie"
    _assert_cli_ok(_run_cli(inp, out), out, "beamptied1_1")


def test_cli_clearance_direct_4_increments(tmp_path):
    """*CLEARANCE 0.005 com *STATIC, DIRECT 0.25, 1.0 pela CLI: 4 incrementos, Fn [0, 23.8095, 47.6190, 71.4286]."""
    p = tmp_path / "clear.inp"
    p.write_text(_two_blocks_contact_deck(gap=0.0, clearance=0.005, disp_bc=True))
    out = tmp_path / "cli_clear"
    _assert_cli_ok(_run_cli(p, out), out, "clear_1")
    c = json.loads((out / "clear_1_contact.json").read_text())
    assert c["n_increments"] == 4
    for inc, ref in zip(c["increments"], [0.0, 23.809524, 47.619048, 71.428571]):
        assert abs(inc["total_contact_force"] - ref) < 1e-4


def test_direct_no_cutback_explicit_error(tmp_path):
    """Com *STATIC, DIRECT o incremento nao e cortado: sem convergencia -> erro explicito (exit 2)."""
    deck = _two_blocks_contact_deck(gap=0.0, clearance=0.005, disp_bc=False).replace(
        "*STATIC\n", "*STATIC, DIRECT\n1., 1.\n")
    p = tmp_path / "nodirect_conv.inp"
    p.write_text(deck)
    res = _run_cli(p, tmp_path / "out_direct_fail")
    assert res.returncode == 2, f"exit {res.returncode}\n{res.stdout}\n{res.stderr}"
    assert "DIRECT" in (res.stdout + res.stderr)
    assert "cutback" not in (res.stdout + res.stderr)


def test_linear_without_k_uses_ccx_default_50E(tmp_path):
    """*SURFACE BEHAVIOR LINEAR sem K: padrao do CCX 2.23 K = 50*E, com aviso."""
    deck = _two_blocks_contact_deck(gap=0.0, disp_bc=False).replace(
        "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n100000., 1.e-6, 1.e-6\n",
        "*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n")
    assert "100000." not in deck
    p = tmp_path / "nok.inp"
    p.write_text(deck)
    out = tmp_path / "cli_nok"
    res = _run_cli(p, out)
    _assert_cli_ok(res, out, "nok_1")
    assert "50*E" in res.stdout and "500000" in res.stdout  # E = 10000
    c = json.loads((out / "nok_1_contact.json").read_text())
    # Dois blocos em serie: 1/k_total = 2/E + 1/K, K = 50*E = 5e5; F = 100 -> delta_total
    assert abs(c["increments"][-1]["total_contact_force"] - 100.0) < 1e-6


def test_small_sliding_freezes_active_set_like_ccx(tmp_path):
    """SMALL SLIDING: conjunto ativo congelado no incremento (CCX 2.23, contactpairs.f).
    Contato plano com folga geometrica 0.005 e *STATIC, DIRECT 0.25, 1.0:
    CCX 2.23 RF total Fz = [0, 23.80952, 47.61905, 71.42857]."""
    deck = _two_blocks_contact_deck(gap=0.005, disp_bc=True).replace(
        "TYPE=NODE TO SURFACE", "TYPE=NODE TO SURFACE, SMALL SLIDING")
    p = tmp_path / "flatss.inp"
    p.write_text(deck)
    out = tmp_path / "cli_flatss"
    _assert_cli_ok(_run_cli(p, out), out, "flatss_1")
    c = json.loads((out / "flatss_1_contact.json").read_text())
    assert c["n_increments"] == 4
    for inc, ref in zip(c["increments"], [0.0, 23.809524, 47.619048, 71.428571]):
        assert abs(inc["total_contact_force"] - ref) < 1e-4


def test_small_sliding_delayed_activation(tmp_path):
    """SMALL SLIDING: no que estava aberto no inicio do incremento nao gera contato nesse
    incremento, mesmo que penetre durante ele (ativacao so no incremento seguinte)."""
    deck = _two_blocks_contact_deck(gap=0.005, disp_bc=True).replace(
        "TYPE=NODE TO SURFACE", "TYPE=NODE TO SURFACE, SMALL SLIDING").replace(
        "*STATIC, DIRECT\n0.25, 1.0", "*STATIC, DIRECT\n0.5, 1.0")
    assert "0.5, 1.0" in deck
    p = tmp_path / "flatss2.inp"
    p.write_text(deck)
    _, extra = _solve_contact(p, tmp_path / "out_flatss2")
    incs = extra["contact"]["increments"]
    assert len(incs) == 2
    # CCX 2.23 com SMALL SLIDING: inc 1 (t=0.5) RF Fz = 0 (no aberto no inicio do incremento,
    # penetra durante ele sem contato); inc 2 = 71.42857. Sem SMALL SLIDING: 23.80952 e 71.42857.
    assert incs[0]["total_contact_force"] == 0.0
    assert incs[0]["n_active"] == 0
    assert abs(incs[1]["total_contact_force"] - 71.428571) < 1e-4
