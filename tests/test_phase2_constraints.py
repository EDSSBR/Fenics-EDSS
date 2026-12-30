"""Testes da Fase 2 — *EQUATION, *SPRING (SPRINGA/1/2), *RIGID BODY e *MPC."""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from fc_profile import FCProfileError
from inp_capabilities import InpNotImplementedError, validate_capabilities
from inp_parser import effective_steps, parse_inp


CUBE = """*NODE, NSET=NALL
1, 0., 0., 0.
2, 1., 0., 0.
3, 1., 1., 0.
4, 0., 1., 0.
5, 0., 0., 1.
6, 1., 0., 1.
7, 1., 1., 1.
8, 0., 1., 1.
*ELEMENT, TYPE=C3D8, ELSET=EALL
1, 1, 2, 3, 4, 5, 6, 7, 8
*NSET, NSET=FIX
1, 4, 5, 8
*NSET, NSET=TIP
2, 3, 6, 7
*MATERIAL, NAME=MAT
*ELASTIC
210000., 0.3
*SOLID SECTION, ELSET=EALL, MATERIAL=MAT
*BOUNDARY
FIX, 1, 3, 0.
"""


def _w(tmp_path: Path, name: str, text: str) -> Path:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return p


def _run_cli(inp_path: Path, out_dir: Path, solver: str = "lu"):
    res = subprocess.run(
        [sys.executable, str(ROOT / "src" / "run_from_inp.py"), str(inp_path),
         "--solver", solver, "--output-dir", str(out_dir)],
        capture_output=True, text=True,
    )
    return res


# --- Recusas explicitas (D1) ------------------------------------------------

@pytest.mark.parametrize("mpc_kind", ["PLANE", "STRAIGHT", "BEAM"])
def test_mpc_nao_linear_recusado_citando_ccx_sec_7_92(tmp_path, mpc_kind):
    inp = CUBE + f"*MPC\n{mpc_kind}, 2, 3, 6, 7\n*STEP\n*STATIC\n*CLOAD\n2, 3, -1.\n*END STEP\n"
    model = parse_inp(str(_w(tmp_path, "mpc.inp", inp)))
    with pytest.raises(InpNotImplementedError) as exc:
        validate_capabilities(model)
    msg = str(exc.value)
    assert mpc_kind in msg
    assert "nao linear" in msg
    assert "NLGEOM" in msg


def test_spring_nonlinear_orientation_e_temp_recusados(tmp_path):
    base_sp = (
        CUBE
        + "*ELEMENT, TYPE=SPRING1, ELSET=ESP\n2, 2\n"
    )
    for bad_card, frag in [
        ("*SPRING, ELSET=ESP, NONLINEAR\n1\n0., 0.\n10., 1.\n", "NONLINEAR"),
        ("*SPRING, ELSET=ESP, ORIENTATION=O1\n1\n10.\n", "ORIENTATION"),
        ("*SPRING, ELSET=ESP\n1\n10., , 20.\n5., , 200.\n", "dependente de temperatura"),
    ]:
        m = parse_inp(str(_w(tmp_path, "sp.inp", base_sp + bad_card + "*STEP\n*STATIC\n*END STEP\n")))
        with pytest.raises(InpNotImplementedError, match=frag):
            validate_capabilities(m)


def test_rigid_body_nlgeom_e_rot_node_solido_recusados(tmp_path):
    inp_nl = (
        CUBE
        + "*NODE\n9, 1., 0.5, 0.5\n10, 1., 0.5, 0.5\n"
        + "*RIGID BODY, NSET=TIP, REF NODE=9, ROT NODE=10\n"
        + "*STEP, NLGEOM\n*STATIC\n*CLOAD\n9, 3, -10.\n*END STEP\n"
    )
    with pytest.raises(InpNotImplementedError, match="RIGID BODY com NLGEOM"):
        validate_capabilities(parse_inp(str(_w(tmp_path, "rb_nl.inp", inp_nl))))

    inp_rot_solid = (
        CUBE
        + "*RIGID BODY, NSET=TIP, REF NODE=2, ROT NODE=3\n"
        + "*STEP\n*STATIC\n*CLOAD\n2, 3, -10.\n*END STEP\n"
    )
    with pytest.raises(InpNotImplementedError, match="pertence a um elemento solido"):
        validate_capabilities(parse_inp(str(_w(tmp_path, "rb_rot.inp", inp_rot_solid))))


def test_equation_nlgeom_e_dof_invalido_recusados(tmp_path):
    inp_nl = CUBE + "*EQUATION\n2\n2, 1, 1., 3, 1, -1.\n*STEP, NLGEOM\n*STATIC\n*END STEP\n"
    with pytest.raises(InpNotImplementedError, match="EQUATION com NLGEOM"):
        validate_capabilities(parse_inp(str(_w(tmp_path, "eq_nl.inp", inp_nl))))

    inp_dof = CUBE + "*EQUATION\n2\n2, 4, 1., 3, 4, -1.\n*STEP\n*STATIC\n*END STEP\n"
    with pytest.raises(InpNotImplementedError, match="DOF 4"):
        validate_capabilities(parse_inp(str(_w(tmp_path, "eq_d4.inp", inp_dof))))


# --- *SPRING + *EQUATION (0020 estatico contra CCX 2.23) + CG+GAMG ----------

@pytest.mark.parametrize("solver", ["lu", "cg-gamg"])
def test_0020_springa_equation_bate_ccx223_em_lu_e_cg_gamg(tmp_path, solver):
    inp = """*HEADING
0020 static SPRINGA + C3D8 + EQUATION
*NODE,NSET=NALL
1,0.,0.,0.
2,1.,0.,0.
3,1.,-.1,.1
4,1.2,-.1,.1
5,1.2,-.1,-.1
6,1.,-.1,-.1
7,1.,.1,.1
8,1.2,.1,.1
9,1.2,.1,-.1
10,1.,.1,-.1
*ELEMENT,TYPE=SPRINGA,ELSET=ESPRING
1,1,2
*ELEMENT,TYPE=C3D8,ELSET=EMASSA
2,3,4,5,6,7,8,9,10
*BOUNDARY
1,1,3
2,2,3
*NSET,NSET=NMASSA,GENERATE
3,10
*BOUNDARY
NMASSA,2,3
*SPRING,ELSET=ESPRING

10.
*MATERIAL,NAME=EL
*ELASTIC
210000.,.3
*SOLID SECTION,ELSET=EMASSA,MATERIAL=EL
*EQUATION
5
2,1,1.,3,1,-.25,6,1,-.25,7,1,-.25,
10,1,-.25
*STEP
*STATIC
*CLOAD
4,1,1.
5,1,1.
8,1,1.
9,1,1.
*NODE FILE
U
*END STEP
"""
    p = _w(tmp_path, "spring3_stat.inp", inp)
    out = tmp_path / f"out_{solver}"
    res = _run_cli(p, out, solver=solver)
    assert res.returncode == 0, res.stdout + res.stderr
    mf = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))
    st0 = mf["steps"][0]
    # CCX 2.23 referencia: u_max = 4.000707e-01 mm; no auxiliar 2: u_x = 0.400000 mm exato (4 N / 10 N/mm)
    assert abs(st0["u_max"] - 4.000707e-01) / 4.000707e-01 < 1e-4
    assert math.isclose(st0["aux_displacements"]["2"][0], 0.4, rel_tol=1e-7)
    assert math.isclose(st0["aux_reactions"]["1"][0], -4.0, rel_tol=1e-7)


def test_spring_unidades_m_n_kg_s_convertidas_corretamente(tmp_path):
    # Mesmo 0020 em metros e N/m (k = 10000 N/m = 10 N/mm; E = 210e9 Pa; F = 4 N -> u_2 = 0.4 mm)
    inp = """*HEADING
units: m, N, kg, s
*NODE,NSET=NALL
1,0.,0.,0.
2,0.001,0.,0.
3,0.001,-0.0001,0.0001
4,0.0012,-0.0001,0.0001
5,0.0012,-0.0001,-0.0001
6,0.001,-0.0001,-0.0001
7,0.001,0.0001,0.0001
8,0.0012,0.0001,0.0001
9,0.0012,0.0001,-0.0001
10,0.001,0.0001,-0.0001
*ELEMENT,TYPE=SPRINGA,ELSET=ESPRING
1,1,2
*ELEMENT,TYPE=C3D8,ELSET=EMASSA
2,3,4,5,6,7,8,9,10
*BOUNDARY
1,1,3
2,2,3
*NSET,NSET=NMASSA,GENERATE
3,10
*BOUNDARY
NMASSA,2,3
*SPRING,ELSET=ESPRING

10000.
*MATERIAL,NAME=EL
*ELASTIC
210.e9,.3
*SOLID SECTION,ELSET=EMASSA,MATERIAL=EL
*EQUATION
5
2,1,1.,3,1,-.25,6,1,-.25,7,1,-.25,
10,1,-.25
*STEP
*STATIC
*CLOAD
4,1,1.
5,1,1.
8,1,1.
9,1,1.
*NODE FILE
U
*END STEP
"""
    p = _w(tmp_path, "spring_si.inp", inp)
    out = tmp_path / "out_si"
    res = _run_cli(p, out)
    assert res.returncode == 0, res.stdout + res.stderr
    mf = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))
    st0 = mf["steps"][0]
    assert math.isclose(st0["aux_displacements"]["2"][0], 0.4, rel_tol=1e-6)


# --- *RIGID BODY (NSET com REF/ROT e ELSET com nos automaticos) -------------

def test_rigid_body_nset_rotacao_e_momento_e_elset_automatico(tmp_path):
    inp = (
        CUBE
        + "*NODE\n9, 1., 0.5, 0.5\n10, 1., 0.5, 0.5\n"
        + "*RIGID BODY, NSET=TIP, REF NODE=9, ROT NODE=10\n"
        + "*STEP\n*STATIC\n*BOUNDARY\n10, 3, 3, 0.01\n*NODE FILE\nU\n*END STEP\n"
        + "*STEP\n*STATIC\n*BOUNDARY, OP=NEW\nFIX, 1, 3, 0.\n*CLOAD\n10, 2, 100.\n9, 3, -50.\n*NODE FILE\nU\n*END STEP\n"
    )
    p = _w(tmp_path, "rb.inp", inp)
    out = tmp_path / "out_rb"
    res = _run_cli(p, out)
    assert res.returncode == 0, res.stdout + res.stderr
    mf = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))
    assert len(mf["steps"]) == 2
    assert math.isclose(mf["steps"][0]["aux_displacements"]["10"][2], 0.01, rel_tol=1e-12)
    # Equilibrio no passo 2: RFz = +50 N
    assert math.isclose(mf["steps"][1]["reaction_totals"]["RFz"], 50.0, rel_tol=1e-6)

    # ELSET sem REF/ROT NODE (usa origem + no rotacional interno)
    inp_el = (
        CUBE
        + "*RIGID BODY, ELSET=EALL\n"
        + "*STEP\n*STATIC\n*CLOAD\n2, 3, -10.\n*NODE FILE\nU\n*END STEP\n"
    )
    p2 = _w(tmp_path, "rb_el.inp", inp_el)
    out2 = tmp_path / "out_rb_el"
    res2 = _run_cli(p2, out2)
    # Pendencia F2: ELSET=EALL inclui os nos de FIX com *BOUNDARY; o CCX 2.23 recusa
    # (exit 201, "dependent side of a MPC and a SPC"), logo o FenicsEDSS tambem recusa.
    assert res2.returncode == 2, res2.stdout + res2.stderr
    assert "dependent side of a MPC and a SPC" in res2.stdout + res2.stderr


# --- *EQUATION REMOVE / REMOVE ALL -----------------------------------------

def test_equation_remove_e_remove_all_em_dois_passos(tmp_path):
    inp = (
        CUBE
        + "*NODE\n9, 2., 0., 0.\n"
        + "*BOUNDARY\n9, 1, 1, 0.01\n9, 2, 3, 0.\n"
        + "*EQUATION\n2\nTIP, 1, 1., 9, 1, -1.\n"
        + "*STEP\n*STATIC\n*CLOAD\nTIP, 3, -1.\n*END STEP\n"
        + "*STEP\n*STATIC\n*EQUATION, REMOVE ALL\n*CLOAD\nTIP, 3, -1.\n*END STEP\n"
    )
    steps = effective_steps(parse_inp(str(_w(tmp_path, "eq_rm.inp", inp))))
    assert len(steps[0].equations) == 4
    assert len(steps[1].equations) == 0


# --- Revisao do Luiz: DOF dependente de *EQUATION unico (CCX 2.23 sec. 7.56) ---

def _assert_recusa_antes_do_solve(tmp_path, monkeypatch, inp, expected):
    p = _w(tmp_path, "conflito.inp", inp)
    out = tmp_path / "out_conflito"
    res = _run_cli(p, out)
    msg = res.stdout + res.stderr
    assert res.returncode == 2, msg
    errors = [line for line in msg.splitlines() if "*EQUATION" in line and "dependente" in line]
    assert errors, msg
    for fragment in expected:
        assert any(fragment in line for line in errors), (fragment, msg)
    assert not list(out.glob("*.vtk"))
    assert not list(out.glob("*.vtu"))
    assert not (out / "run_manifest.json").exists()

    # Chamada direta: nenhuma construcao de malha ou passo pode comecar.
    import run_from_inp

    def _nao_deve_resolver(*args, **kwargs):
        raise AssertionError("o deck recusado chegou a etapa de solucao")

    monkeypatch.setattr(run_from_inp, "run_linear_static_step", _nao_deve_resolver)
    monkeypatch.setattr(run_from_inp, "StaticContext", _nao_deve_resolver)
    with pytest.raises(FCProfileError):
        run_from_inp.run_from_inp(str(p), output_dir=str(tmp_path / "out_direto"))


def test_equation_dependente_com_boundary_recusado_antes_do_solve(tmp_path, monkeypatch, capsys):
    prefix = CUBE + "*EQUATION\n"
    inp = prefix + "2\n1, 1, 1., 2, 1, -1.\n*STEP\n*STATIC\n*CLOAD\n2, 3, -1.\n*END STEP\n"
    line = len(CUBE.splitlines()) + 2
    fragments = ["L{0}:".format(line), "no 1,", "DOF 1", "*BOUNDARY"]
    _assert_recusa_antes_do_solve(tmp_path, monkeypatch, inp, fragments)

    from fc_constraints import build_transformation
    with pytest.raises(FCProfileError, match="DOF 1") as exc:
        build_transformation(2, [[(0, 1.0), (1, -1.0)]], {0: 0.0}, equation_info=[(line, 1, 1)])
    print("FenicsEDSS:", "; ".join(fragments))
    print("build_transformation:", str(exc.value))


def test_equation_mesmo_dof_dependente_em_duas_equacoes_recusado_antes_do_solve(tmp_path, monkeypatch):
    inp = (
        CUBE
        + "*EQUATION\n2\n2, 3, 1., 3, 3, -1.\n"
        + "*EQUATION\n2\n2, 3, 1., 6, 3, -1.\n"
        + "*STEP\n*STATIC\n*CLOAD\n2, 3, -1.\n*END STEP\n"
    )
    first = len(CUBE.splitlines()) + 2
    second = first + 3
    fragments = ["L{0}:".format(second), "no 2,", "DOF 3", "L{0}".format(first)]
    _assert_recusa_antes_do_solve(tmp_path, monkeypatch, inp, fragments)

    from fc_constraints import build_transformation
    with pytest.raises(FCProfileError, match="DOF 3") as exc:
        build_transformation(
            3,
            [[(0, 1.0), (1, -1.0)], [(0, 1.0), (2, -1.0)]],
            {},
            equation_info=[(first, 2, 3), (second, 2, 3)],
        )
    print("build_transformation:", str(exc.value))


def test_equation_termos_independentes_com_boundary_e_remocao_aceitos(tmp_path):
    inp = (
        CUBE
        + "*EQUATION\n2\n2, 3, 1., 3, 3, -1.\n"
        + "*EQUATION\n2\n3, 2, 1., 1, 2, -1.\n"
        + "*STEP\n*STATIC\n*END STEP\n"
        + "*STEP\n*STATIC\n*EQUATION, REMOVE ALL\n*BOUNDARY\n2, 3, 3, 0.\n*END STEP\n"
    )
    validate_capabilities(parse_inp(str(_w(tmp_path, "aceito.inp", inp))))

    # Conflito que surge apenas no passo 2 tambem e recusado antes do passo 1.
    later = (
        CUBE
        + "*EQUATION\n2\n2, 3, 1., 3, 3, -1.\n"
        + "*STEP\n*STATIC\n*END STEP\n"
        + "*STEP\n*STATIC\n*BOUNDARY\n2, 3, 3, 0.\n*END STEP\n"
    )
    with pytest.raises(FCProfileError, match="passo 2"):
        validate_capabilities(parse_inp(str(_w(tmp_path, "depois.inp", later))))




# --- Pendencia F2: *RIGID BODY x *BOUNDARY / *EQUATION (CCX 2.23, exit 201) ---

RB_CUBE = CUBE + "*NODE\n9, 2., 0.5, 0.5\n10, 2., 0.5, 0.5\n*RIGID BODY, NSET=TIP, REF NODE=9, ROT NODE=10\n"


def _rb_cli(tmp_path, name, inp):
    p = _w(tmp_path, name, inp)
    out = tmp_path / ("out_" + name)
    res = _run_cli(p, out)
    return res, res.stdout + res.stderr, out


def test_rigid_body_com_boundary_em_no_do_corpo_recusado_antes_do_solve(tmp_path):
    # CCX 2.23: exit 201, "*ERROR in cascade: the DOF corresponding to node 2 in
    # direction 2 is detected on the dependent side of a MPC and a SPC".
    inp = RB_CUBE + "*BOUNDARY\n2, 2, 2, 0.\n*STEP\n*STATIC\n*CLOAD\n9, 3, -1.\n*END STEP\n"
    res, msg, out = _rb_cli(tmp_path, "rb_bnd.inp", inp)
    assert res.returncode == 2, msg
    line = [l for l in msg.splitlines() if "*RIGID BODY" in l and "*BOUNDARY" in l]
    assert line, msg
    assert "no 2, DOF 2" in line[0], msg
    assert "passo 1" in line[0], msg
    assert not list(out.glob("*.vt*"))


def test_equation_dependente_em_no_de_rigid_body_recusado_antes_do_solve(tmp_path):
    # CCX 2.23: exit 201, "*ERROR reading *EQUATION: the DOF corresponding to node 2
    # in direction 2 is detected on the dependent side of two different MPC's".
    inp = RB_CUBE + "*EQUATION\n2\n2, 2, 1., 3, 2, -1.\n*STEP\n*STATIC\n*CLOAD\n9, 3, -1.\n*END STEP\n"
    res, msg, out = _rb_cli(tmp_path, "rb_eq.inp", inp)
    assert res.returncode == 2, msg
    eq_line = len(RB_CUBE.splitlines()) + 2
    line = [l for l in msg.splitlines() if "*EQUATION" in l and "*RIGID BODY" in l]
    assert line, msg
    assert "L{0}:".format(eq_line) in line[0], msg
    assert "no 2, DOF 2" in line[0], msg
    assert not list(out.glob("*.vt*"))


def test_rigid_body_boundary_no_ref_node_e_equation_independente_aceitos(tmp_path):
    # CCX 2.23 aceita (exit 0): *BOUNDARY no REF NODE.
    # independente de corpo rigido ja e coberto por 0017/0019; aqui so o REF NODE.
    inp = RB_CUBE + "*BOUNDARY\n9, 1, 2, 0.\n*STEP\n*STATIC\n*CLOAD\n9, 3, -1.\n*END STEP\n"
    res, msg, out = _rb_cli(tmp_path, "rb_ok.inp", inp)
    assert res.returncode == 0, msg
