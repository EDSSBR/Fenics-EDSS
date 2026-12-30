"""Testes de regressao da Fase 0 — validador estrito (D1) e itens da issue #3."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from inp_capabilities import InpNotImplementedError, validate_capabilities
from inp_parser import parse_inp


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
*MATERIAL, NAME=MAT
*ELASTIC
210000., 0.3
*SOLID SECTION, ELSET=EALL, MATERIAL=MAT
*BOUNDARY
FIX, 1, 3, 0.
"""


def _write(tmp_path: Path, name: str, text: str) -> str:
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    return str(p)


# --- Parametros antes ignorados em silencio (issue #3 / D1) -----------------

@pytest.mark.parametrize("bad_inp,expected_card,expected_param", [
    (
        CUBE.replace("*NODE, NSET=NALL", "*NODE, NSET=NALL, SYSTEM=C")
        + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n",
        "NODE", "SYSTEM",
    ),
    (
        CUBE.replace("*NODE, NSET=NALL", "*NODE, NSET=NALL, INPUT=nodes.inc")
        + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n",
        "NODE", "INPUT",
    ),
    (
        CUBE + "*STEP, AMPLITUDE=STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n",
        "STEP", "AMPLITUDE",
    ),
    (
        CUBE.replace(
            "*SOLID SECTION, ELSET=EALL, MATERIAL=MAT",
            "*SOLID SECTION, ELSET=EALL, MATERIAL=MAT, ORIENTATION=ORI1",
        ) + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n",
        "SOLID SECTION", "ORIENTATION",
    ),
    (
        CUBE + "*STEP\n*STATIC, DIRECT\n*CLOAD\n2, 1, 10.\n*END STEP\n",
        "STATIC", "DIRECT",
    ),
    (
        CUBE + "*STEP\n*STATIC, SOLVER=SPOOLES\n*CLOAD\n2, 1, 10.\n*END STEP\n",
        "STATIC", "SOLVER",
    ),
    (
        CUBE + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*NODE FILE, FREQUENCY=2\nU\n*END STEP\n",
        "NODE FILE", "FREQUENCY",
    ),
    (
        CUBE + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*NODE FILE, GLOBAL=NO\nU\n*END STEP\n",
        "NODE FILE", "GLOBAL",
    ),
    (
        CUBE + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*EL FILE, FREQUENCY=2\nS\n*END STEP\n",
        "EL FILE", "FREQUENCY",
    ),
    (
        CUBE + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*EL FILE, GLOBAL=FOO\nS\n*END STEP\n",
        "EL FILE", "GLOBAL",
    ),
])
def test_parametros_nao_implementados_recusados_com_carta_param_e_linha(
    tmp_path, bad_inp, expected_card, expected_param
):
    model = parse_inp(_write(tmp_path, "bad.inp", bad_inp))
    with pytest.raises(InpNotImplementedError) as exc:
        validate_capabilities(model)
    msg = str(exc.value)
    assert expected_card in msg
    assert expected_param in msg
    assert "L" in msg


def test_elastic_dependente_de_temperatura_recusado_duas_linhas(tmp_path):
    inp = CUBE.replace(
        "*ELASTIC\n210000., 0.3\n",
        "*ELASTIC\n210000., 0.3, 20.\n190000., 0.3, 200.\n",
    ) + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n"
    model = parse_inp(_write(tmp_path, "etemp2.inp", inp))
    # Fase 4: sem campo de temperatura o CCX 2.23 usa a primeira temperatura da tabela.
    validate_capabilities(model)
    assert any("primeira temperatura" in w for w in model.phase4_warnings)
    inp_t = inp.replace("*STEP\n", "*INITIAL CONDITIONS, TYPE=TEMPERATURE\n" + "1, 50.\n*STEP\n", 1)
    model_t = parse_inp(_write(tmp_path, "etemp2t.inp", inp_t))
    # Fase 6 (D10): *ELASTIC isotropico dependente de temperatura com campo de
    # temperatura e interpolado como no CCX 2.23.
    validate_capabilities(model_t)


def test_elastic_dependente_de_temperatura_recusado_terceira_coluna(tmp_path):
    inp = CUBE.replace(
        "*ELASTIC\n210000., 0.3\n",
        "*ELASTIC\n210000., 0.3, 25.\n",
    ) + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n"
    model = parse_inp(_write(tmp_path, "etemp1.inp", inp))
    # Fase 4: uma linha com temperatura, sem campo de temperatura: aceito como o CCX.
    validate_capabilities(model)
    assert model.materials["MAT"].E == 210000.0 or list(model.materials.values())[0].E == 210000.0


# --- Cartas e parametros do deck FreeCAD (avaliacao D1) ---------------------

def test_freecad_step_inc_e_output_frequency_1_aceitos_em_estatica_linear(tmp_path):
    inp = (
        "*HEADING\nDeck FreeCAD linear\n"
        + CUBE
        + "*STEP, INC=100\n*STATIC\n*CLOAD\n2, 1, 10.\n"
        + "*OUTPUT, FREQUENCY=1\n*NODE FILE\nU\n*EL FILE\nS\n*END STEP\n"
    )
    model = parse_inp(_write(tmp_path, "fc_ok.inp", inp))
    validate_capabilities(model)


def test_step_inc_recusado_em_nlgeom(tmp_path):
    inp = CUBE + "*STEP, NLGEOM, INC=100\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n"
    model = parse_inp(_write(tmp_path, "inc_nl.inp", inp))
    with pytest.raises(InpNotImplementedError, match="INC=100 com NLGEOM"):
        validate_capabilities(model)


def test_output_frequency_diferente_de_1_recusado(tmp_path):
    inp = CUBE + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*OUTPUT, FREQUENCY=2\n*END STEP\n"
    model = parse_inp(_write(tmp_path, "out2.inp", inp))
    with pytest.raises(InpNotImplementedError, match="FREQUENCY=2"):
        validate_capabilities(model)


def test_expansion_aceito_sem_fisica_termica_e_recusado_com_termica(tmp_path):
    inp_ok = (
        CUBE.replace("*ELASTIC\n210000., 0.3\n", "*ELASTIC\n210000., 0.3\n*EXPANSION\n1.2e-5\n")
        + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n"
    )
    validate_capabilities(parse_inp(_write(tmp_path, "exp_ok.inp", inp_ok)))

    inp_bad = (
        CUBE.replace("*ELASTIC\n210000., 0.3\n", "*ELASTIC\n210000., 0.3\n*EXPANSION\n1.2e-5\n")
        + "*STEP\n*HEAT TRANSFER, STEADY STATE\n*END STEP\n"
    )
    # Fase 6: *EXPANSION com passo termico e aceito (a dilatacao nao entra na conducao).
    validate_capabilities(parse_inp(_write(tmp_path, "exp_bad.inp", inp_bad)))


def test_physical_constants_aceito_em_estatica_e_recusado_com_radiacao(tmp_path):
    inp_ok = (
        "*PHYSICAL CONSTANTS, ABSOLUTE ZERO=-273.15\n"
        + CUBE
        + "*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n*END STEP\n"
    )
    validate_capabilities(parse_inp(_write(tmp_path, "pc_ok.inp", inp_ok)))

    inp_bad = (
        "*PHYSICAL CONSTANTS, ABSOLUTE ZERO=-273.15\n"
        + CUBE
        + "*STEP\n*STATIC\n*RADIATE\n1, R1, 300., 0.8\n*END STEP\n"
    )
    with pytest.raises(InpNotImplementedError, match="PHYSICAL CONSTANTS"):
        validate_capabilities(parse_inp(_write(tmp_path, "pc_bad.inp", inp_bad)))


# --- Campos de saida validados ANTES do solve (issue #3) --------------------

@pytest.mark.parametrize("card,field", [
    ("*NODE FILE", "NT"),
    ("*EL FILE", "PEEQ"),
    ("*EL FILE", "HFL"),
    ("*NODE PRINT, NSET=NALL", "NT"),
    ("*EL PRINT, ELSET=EALL", "PEEQ"),
])
def test_campo_saida_nao_implementado_recusado_antes_do_solve(tmp_path, card, field):
    inp = (
        CUBE
        + f"*STEP\n*STATIC\n*CLOAD\n2, 1, 10.\n{card}\n{field}\n*END STEP\n"
    )
    model = parse_inp(_write(tmp_path, "out_bad.inp", inp))
    with pytest.raises(InpNotImplementedError) as exc:
        validate_capabilities(model)
    msg = str(exc.value)
    assert field in msg
    assert "nao implementado" in msg
    assert "Perfil FC" not in msg


# --- C3D20R: mensagem "nao implementado", nunca "incompleto (17 nos)" -------

def test_c3d20r_recusado_como_nao_implementado_e_nao_incompleto(tmp_path):
    # Elemento C3D20R em duas linhas (16 nos + 4 nos), como o CCX gera.
    nodes_lines = ["*NODE, NSET=NALL"] + [f"{i}, {i*0.1}, 0., 0." for i in range(1, 21)]
    inp = "\n".join(nodes_lines) + """
*ELEMENT, TYPE=C3D20R, ELSET=EALL
1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15,
16, 17, 18, 19, 20
*MATERIAL, NAME=MAT
*ELASTIC
210000., 0.3
*SOLID SECTION, ELSET=EALL, MATERIAL=MAT
*STEP
*STATIC
*END STEP
"""
    # Fase 3: C3D20R passou a ser implementado; o elemento em duas linhas deve ser
    # lido com os 20 nos (nunca "incompleto") e aceito pelo validador.
    model = parse_inp(_write(tmp_path, "c3d20r.inp", inp))
    assert len(model.elements[1].nodes) == 20
    validate_capabilities(model)


def test_cli_exit_2_antes_do_solve_para_parametro_e_campo_invalidos(tmp_path):
    inp_path = _write(
        tmp_path, "cli_bad.inp",
        CUBE + "*STEP\n*STATIC, DIRECT\n*CLOAD\n2, 1, 10.\n*NODE FILE\nNT\n*END STEP\n",
    )
    out_dir = tmp_path / "out"
    res = subprocess.run(
        [sys.executable, str(ROOT / "src" / "run_from_inp.py"), inp_path, "--output-dir", str(out_dir)],
        capture_output=True, text=True,
    )
    assert res.returncode == 2
    combined = res.stdout + res.stderr
    assert "DIRECT" in combined
    assert "NT" in combined
