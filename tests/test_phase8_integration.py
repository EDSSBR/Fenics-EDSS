"""Integracao da Fase 8 com as analises das Fases 5, 6 e 7."""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from inp_capabilities import InpNotImplementedError, validate_capabilities
from inp_parser import parse_inp


def _validate(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    validate_capabilities(parse_inp(str(p)))


@pytest.mark.parametrize("kind", ["linear", "nlgeom", "plastic"])
def test_carga_termica_combinada_com_fase8(tmp_path, kind):
    text = (ROOT / "tests/fixtures/f6_luiz/iso_grad.inp").read_text(encoding="utf-8")
    if kind == "nlgeom":
        text = text.replace("*STEP\n", "*STEP, NLGEOM\n", 1)
    elif kind == "plastic":
        text = text.replace("*EXPANSION", "*PLASTIC\n250., 0.\n*EXPANSION", 1)
    if kind == "linear":
        _validate(tmp_path, "t.inp", text)
    else:
        with pytest.raises(InpNotImplementedError, match="TEMPERATURE.*NLGEOM.*PLASTIC"):
            _validate(tmp_path, "t.inp", text)


@pytest.mark.parametrize("proc", [
    "*FREQUENCY\n2\n",
    "*BUCKLE\n2\n",
    "*DYNAMIC, DIRECT\n0.001, 0.01\n",
])
def test_plastic_recusado_fora_da_estatica(tmp_path, proc):
    text = (ROOT / "tests/fixtures/t2_patch_block.inp").read_text(encoding="utf-8")
    base = text.split("*STEP", 1)[0]
    text = base.replace("*SOLID SECTION", "*PLASTIC\n250., 0.\n*SOLID SECTION", 1)
    text += "*STEP\n" + proc + "*END STEP\n"
    with pytest.raises(InpNotImplementedError, match="PLASTIC em analise"):
        _validate(tmp_path, "p.inp", text)
