"""Testes da Fase 1 — *SURFACE, *DSLOAD, *AMPLITUDE e *INCLUDE (vs CCX 2.23)."""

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
from inp_parser import effective_steps, eval_amplitude, parse_inp, Amplitude


def _write(tmp_path: Path, rel: str, text: str) -> Path:
    p = tmp_path / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


CUBE_MESH = """*NODE, NSET=NALL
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
*MATERIAL, NAME=STEEL
*ELASTIC
210000., 0.3
*DENSITY
7.85e-9
*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL
*BOUNDARY
FIX, 1, 3, 0.
"""


# --- *AMPLITUDE: avaliacao matematica (clamping, interpolacao, SHIFTX/Y) ----

def test_eval_amplitude_interpolacao_clamping_e_shifts(tmp_path):
    inp = (
        CUBE_MESH
        + "*AMPLITUDE, NAME=A, SHIFTX=0.2, SHIFTY=0.1\n0.0, 0.0, 1.0, 0.5, 2.0, 1.0\n"
        + "*STEP\n*STATIC\n*END STEP\n"
    )
    amp = parse_inp(str(_write(tmp_path, "a.inp", inp))).amplitudes["A"]
    assert math.isclose(eval_amplitude(amp, 0.0), 0.1, rel_tol=1e-12)      # clamp left
    assert math.isclose(eval_amplitude(amp, 0.2), 0.1, rel_tol=1e-12)      # t_eff=0.0
    assert math.isclose(eval_amplitude(amp, 0.7), 0.35, rel_tol=1e-12)     # t_eff=0.5 -> 0.25+0.1
    assert math.isclose(eval_amplitude(amp, 1.2), 0.6, rel_tol=1e-12)      # t_eff=1.0 -> 0.5+0.1
    assert math.isclose(eval_amplitude(amp, 5.0), 1.1, rel_tol=1e-12)      # clamp right


def test_amplitude_step_time_vs_total_time_em_dois_passos(tmp_path):
    inp = (
        CUBE_MESH
        + "*AMPLITUDE, NAME=A_STEP\n0.0, 0.0, 1.0, 0.8\n"
        + "*AMPLITUDE, NAME=A_TOT, TIME=TOTAL TIME\n0.0, 0.0, 1.0, 0.5, 2.0, 1.0\n"
        + "*SURFACE, NAME=S_TOP, TYPE=ELEMENT\n1, S2\n"
        + "*STEP\n*STATIC\n1.0, 1.0\n"
        + "*CLOAD, AMPLITUDE=A_STEP\n2, 3, -10.0\n"
        + "*DSLOAD, AMPLITUDE=A_TOT\nS_TOP, P, 4.0\n"
        + "*END STEP\n"
        + "*STEP\n*STATIC\n0.5, 0.5\n"
        + "*END STEP\n"
    )
    model = parse_inp(str(_write(tmp_path, "amp.inp", inp)))
    validate_capabilities(model)
    steps = effective_steps(model)
    assert len(steps) == 2
    # Passo 1 (t_step=1.0, t_total=1.0): CLOAD = -10*0.8 = -8.0, DSLOAD = 4.0*0.5 = 2.0
    assert math.isclose(steps[0].loads[0].value, -8.0, rel_tol=1e-12)
    assert math.isclose(steps[0].dloads[0].value, 2.0, rel_tol=1e-12)
    # Passo 2 (t_total=1.5): A_STEP virou constante -8.0; A_TOT reavalia em 1.5 -> 0.75 -> 4.0*0.75 = 3.0
    assert math.isclose(steps[1].loads[0].value, -8.0, rel_tol=1e-12)
    assert math.isclose(steps[1].dloads[0].value, 3.0, rel_tol=1e-12)


# --- *SURFACE e *DSLOAD -----------------------------------------------------

def test_surface_extensivel_e_tipo_node(tmp_path):
    inp = (
        CUBE_MESH
        + "*SURFACE, NAME=S1\n1, S2\n"
        + "*SURFACE, NAME=S1, TYPE=ELEMENT\n1, S5\n"
        + "*SURFACE, NAME=SN, TYPE=NODE\nFIX\n"
        + "*STEP\n*STATIC\n*DSLOAD\nS1, P, 5.0\n*END STEP\n"
    )
    model = parse_inp(str(_write(tmp_path, "surf.inp", inp)))
    validate_capabilities(model)
    assert len(model.surfaces["S1"].faces) == 2
    assert model.surfaces["SN"].surf_type == "NODE"
    assert model.surfaces["SN"].nodes == ["FIX"]
    steps = effective_steps(model)
    faces = {(d.elset, d.face, d.value) for d in steps[0].dloads}
    assert faces == {("1", "P2", 5.0), ("1", "P5", 5.0)}


def test_dsload_em_surface_node_ou_inexistente_recusado(tmp_path):
    inp_node = (
        CUBE_MESH
        + "*SURFACE, NAME=SN, TYPE=NODE\nFIX\n"
        + "*STEP\n*STATIC\n*DSLOAD\nSN, P, 5.0\n*END STEP\n"
    )
    m = parse_inp(str(_write(tmp_path, "snode.inp", inp_node)))
    with pytest.raises(FCProfileError, match="TYPE=NODE"):
        effective_steps(m)

    inp_miss = CUBE_MESH + "*STEP\n*STATIC\n*DSLOAD\nNAO_EXISTE, P, 5.0\n*END STEP\n"
    m2 = parse_inp(str(_write(tmp_path, "smiss.inp", inp_miss)))
    with pytest.raises(FCProfileError, match="inexistente"):
        effective_steps(m2)


def test_dsload_op_new_limpa_pressao_e_gravidade_como_ccx(tmp_path):
    inp = (
        CUBE_MESH
        + "*SURFACE, NAME=S_TOP\n1, S2\n"
        + "*STEP\n*STATIC\n*DSLOAD\nS_TOP, P, 3.0\n"
        + "*DLOAD\nEALL, GRAV, 9810., 0., 0., -1.\n*END STEP\n"
        + "*STEP\n*STATIC\n*DSLOAD, OP=NEW\nS_TOP, P, 1.0\n*END STEP\n"
    )
    steps = effective_steps(parse_inp(str(_write(tmp_path, "opnew.inp", inp))))
    assert len(steps[0].body_loads) == 1
    assert len(steps[1].body_loads) == 0
    assert len(steps[1].dloads) == 1 and math.isclose(steps[1].dloads[0].value, 1.0)


def test_dsload_e_amplitude_recusados_em_nlgeom(tmp_path):
    inp_ds = (
        CUBE_MESH + "*SURFACE, NAME=S_TOP\n1, S2\n"
        + "*STEP, NLGEOM\n*STATIC\n*DSLOAD\nS_TOP, P, 1.0\n*END STEP\n"
    )
    with pytest.raises(InpNotImplementedError, match="DSLOAD com NLGEOM"):
        validate_capabilities(parse_inp(str(_write(tmp_path, "ds_nl.inp", inp_ds))))

    inp_amp = (
        CUBE_MESH + "*AMPLITUDE, NAME=A1\n0., 0., 1., 1.\n"
        + "*STEP, NLGEOM\n*STATIC\n*CLOAD, AMPLITUDE=A1\n2, 1, 10.\n*END STEP\n"
    )
    with pytest.raises(InpNotImplementedError, match="AMPLITUDE com NLGEOM"):
        validate_capabilities(parse_inp(str(_write(tmp_path, "amp_nl.inp", inp_amp))))


# --- *INCLUDE: relativo, aninhado, erro arquivo ausente, circular -----------

def test_include_relativo_e_aninhado(tmp_path):
    _write(tmp_path, "sub/mat.inc", "*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n")
    _write(
        tmp_path, "mesh.inc",
        """*NODE, NSET=NALL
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
*SURFACE, NAME=S_TOP
1, S2
*INCLUDE, INPUT=sub/mat.inc
""",
    )
    main = _write(
        tmp_path, "job.inp",
        "*INCLUDE, INPUT=mesh.inc\n*BOUNDARY\nFIX, 1, 3, 0.\n*STEP\n*STATIC\n*DSLOAD\nS_TOP, P, 10.\n*END STEP\n",
    )
    model = parse_inp(str(main))
    validate_capabilities(model)
    assert len(model.nodes) == 8
    assert "STEEL" in model.materials
    assert len(model.includes) == 2


def test_include_arquivo_faltando_erro_explicito(tmp_path):
    main = _write(tmp_path, "job.inp", "*INCLUDE, INPUT=nao_existe.inc\n")
    with pytest.raises(FCProfileError, match="nao encontrado"):
        parse_inp(str(main))


def test_include_circular_erro_explicito(tmp_path):
    _write(tmp_path, "a.inc", "*INCLUDE, INPUT=b.inc\n")
    _write(tmp_path, "b.inc", "*INCLUDE, INPUT=a.inc\n")
    main = _write(tmp_path, "job.inp", "*INCLUDE, INPUT=a.inc\n")
    with pytest.raises(FCProfileError, match="circular"):
        parse_inp(str(main))


# --- Regressao numerica contra CalculiX 2.23 (D9: < 0.01% em estatica linear)

def test_regressao_numerica_surface_dsload_amplitude_include_vs_ccx223(tmp_path):
    # Mesmo cubo [0,1]^3 C3D8 validado no CCX 2.23 (0013_surface_c3d8):
    # CCX 2.23 max|U| = 1.321778e-04 mm; com *AMPLITUDE=0.6 -> 0.6 * 1.321778e-04 = 7.930668e-05 mm
    _write(tmp_path, "sub/mat.inc", "*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n")
    _write(
        tmp_path, "mesh.inc",
        """*NODE, NSET=NALL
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
*SURFACE, NAME=S1, TYPE=ELEMENT
1, S2
*SURFACE, NAME=SN_FIX, TYPE=NODE
FIX
*INCLUDE, INPUT=sub/mat.inc
""",
    )
    main = _write(
        tmp_path, "job.inp",
        """*HEADING
Regressao Fase 1 contra CCX 2.23
*INCLUDE, INPUT=mesh.inc
*AMPLITUDE, NAME=A60
0.0, 0.0, 1.0, 0.6
*BOUNDARY
FIX, 1, 3, 0.
*STEP
*STATIC
1.0, 1.0
*DSLOAD, AMPLITUDE=A60
S1, P, 10.0
*NODE FILE
U
*END STEP
""",
    )
    out_dir = tmp_path / "out"
    res = subprocess.run(
        [sys.executable, str(ROOT / "src" / "run_from_inp.py"), str(main), "--output-dir", str(out_dir)],
        capture_output=True, text=True, check=True,
    )
    manifest = json.loads((out_dir / "run_manifest.json").read_text(encoding="utf-8"))
    st0 = manifest["steps"][0]
    u_max = st0.get("max_displacement") or st0.get("u_max") or st0["metrics"]["u_max"]
    ccx_ref = 0.6 * 1.321778e-4
    rel = abs(u_max - ccx_ref) / ccx_ref
    assert rel < 1e-4, f"u_max={u_max} vs ccx_ref={ccx_ref} (rel={rel:.6%})"
