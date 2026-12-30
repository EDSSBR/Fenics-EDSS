"""Regressoes das correcoes das Fases 0 e 1 apos a validacao do Luiz (30/12/2026).

Os valores de referencia foram obtidos na Nitro com CalculiX 2.23
(imagem ubuntu-calculix:condaforge-2.23), executando os mesmos decks.
"""
from __future__ import annotations

import math
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from inp_capabilities import validate_capabilities
from inp_parser import parse_inp
from inp_units import detect_units


NODES = {
    1: (0., 0., 0.),
    2: (1., 0., 0.),
    3: (1., 1., 0.),
    4: (0., 1., 0.),
    5: (0., 0., 1.),
    6: (1., 0., 1.),
    7: (1., 1., 1.),
    8: (0., 1., 1.),
}
MESH = "*NODE, NSET=NALL\n" + "".join(
    f"{n},{x:g},{y:g},{z:g}\n" for n, (x, y, z) in NODES.items()
) + "*ELEMENT, TYPE=C3D8, ELSET=EALL\n1,1,2,3,4,5,6,7,8\n"
MATERIAL = "*MATERIAL, NAME=M\n*ELASTIC\n210000., 0.3\n*SOLID SECTION, ELSET=EALL, MATERIAL=M\n"

ZERO = (0., 0., 0.)
CCX_INCLUDE = {
    1: ZERO,
    2: (3.254195e-03, 1.315533e-03, 1.315533e-03),
    3: (-5.952381e-04, 7.053288e-04, 6.624717e-04),
    4: ZERO,
    5: ZERO,
    6: (-5.952381e-04, 6.624717e-04, 7.053288e-04),
    7: (-3.303855e-04, 9.012472e-04, 9.012472e-04),
    8: ZERO,
}
CCX_LOADED = {
    1: ZERO,
    2: (-4.016474e-05, -1.551312e-05, -9.097871e-05),
    3: (-4.016474e-05, 1.551312e-05, -9.097871e-05),
    4: ZERO,
    5: ZERO,
    6: (4.945046e-05, 5.711533e-06, -1.224470e-04),
    7: (4.945046e-05, -5.711533e-06, -1.224470e-04),
    8: ZERO,
}

UNLOAD_DECK = (
    "*HEADING\nTest DSLOAD OP=NEW clears GRAV\n"
    + MESH
    + "*NSET, NSET=FIX\n1, 4, 5, 8\n"
    + "*SURFACE, NAME=S_TOP, TYPE=ELEMENT\n1, S2\n"
    + "*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n*DENSITY\n7.85e-9\n"
    + "*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n"
    + "*BOUNDARY\nFIX, 1, 3, 0.\n"
    + "*STEP\n*STATIC\n1.0, 1.0\n*DLOAD\nEALL, GRAV, 9810., 0., 0., -1.\n"
    + "*DSLOAD\nS_TOP, P, 10.0\n*NODE PRINT, NSET=NALL\nU\n*END STEP\n"
    + "*STEP\n*STATIC\n1.0, 1.0\n*DSLOAD, OP=NEW\nS_TOP, P, 0.0\n"
    + "*NODE PRINT, NSET=NALL\nU\n*END STEP\n"
)


def _write(base: Path, rel: str, text: str) -> Path:
    p = base / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


def _run(inp: Path, extra=(), cwd=None):
    out = inp.parent / "out"
    res = subprocess.run(
        [sys.executable, str(ROOT / "src" / "run_from_inp.py"), str(inp),
         "--output-dir", str(out), *extra],
        capture_output=True, text=True, cwd=str(cwd) if cwd else None,
    )
    return res, out


def _displacements(out: Path, step: int):
    files = sorted(out.glob(f"job_{step}_p*_*.vtu"))
    assert files, f"sem VTU para o passo {step} em {out}"
    result = {}
    for f in files:
        piece = ET.parse(f).getroot().find(".//Piece")
        pts = [float(x) for x in piece.find("Points/DataArray").text.split()]
        arr = [d for d in piece.findall("PointData/DataArray") if d.attrib.get("Name") == "displacement"][0]
        u = [float(x) for x in arr.text.split()]
        for i in range(0, len(pts), 3):
            p = pts[i:i + 3]
            matches = [n for n, xyz in NODES.items()
                       if all(abs(p[k] - xyz[k]) < 1e-6 for k in range(3))]
            assert len(matches) == 1, p
            result[matches[0]] = tuple(u[i:i + 3])
    assert set(result) == set(NODES)
    return result


def _compare(label, actual, reference):
    max_ref = max(math.sqrt(sum(c * c for c in v)) for v in reference.values())
    diff = max(
        math.sqrt(sum((actual[n][k] - reference[n][k]) ** 2 for k in range(3)))
        for n in reference
    )
    max_fe = max(math.sqrt(sum(c * c for c in v)) for v in actual.values())
    if max_ref == 0.0:
        print(f"{label}: max|U| CCX=0 max|U| FE={max_fe:.6e} mm; diferenca absoluta={diff:.6e} mm")
        assert all(c == 0.0 for v in actual.values() for c in v), actual
    else:
        rel = diff / max_ref
        print(f"{label}: max|U| CCX={max_ref:.6e} max|U| FE={max_fe:.6e} mm; erro relativo={rel * 100:.6f}%")
        # Mesmo limite de regressao interna usado em test_phase1_static.py.
        assert rel < 1e-4, (label, rel)


def _nested(tmp_path: Path, nested: str) -> Path:
    root = tmp_path / "root"
    _write(root, "sub1/sub2/mat.inc", MATERIAL)
    _write(root, "sub1/mesh.inc", MESH + f"*INCLUDE, INPUT={nested}\n")
    return _write(
        root, "job.inp",
        "*HEADING\nCCX-valid nested include\n"
        "*INCLUDE, INPUT=sub1/mesh.inc\n"
        "*BOUNDARY\n1,1,3,0.\n4,1,3,0.\n5,1,3,0.\n8,1,3,0.\n"
        "*STEP\n*STATIC\n1.,1.\n*CLOAD\n2,1,100.\n"
        "*NODE PRINT, NSET=NALL\nU\n*END STEP\n",
    )


def test_include_dois_niveis_relativo_ao_deck_raiz_vs_ccx223(tmp_path):
    # CCX 2.23: este deck termina com exit 0.
    inp = _nested(tmp_path, "sub1/sub2/mat.inc")
    model = parse_inp(str(inp))
    assert [Path(i["path"]).name for i in model.includes] == ["mesh.inc", "mat.inc"]
    assert "M" in model.materials
    detect_units(str(inp))
    # Fora da pasta do deck: a base continua sendo a pasta do deck raiz.
    res, out = _run(inp, cwd=tmp_path)
    assert res.returncode == 0, res.stdout + res.stderr
    _compare("INCLUDE 2 niveis", _displacements(out, 1), CCX_INCLUDE)


def test_include_relativo_ao_arquivo_incluido_recusado(tmp_path):
    # CCX 2.23: "*ERROR in readinput: cannot open file sub2/mat.inc", exit 201.
    # O arquivo existe em sub1/sub2/mat.inc, relativo ao arquivo que inclui,
    # mas nao em sub2/mat.inc a partir do deck raiz. Nao ha caminho alternativo.
    inp = _nested(tmp_path, "sub2/mat.inc")
    res, out = _run(inp)
    text = res.stdout + res.stderr
    assert res.returncode == 2, text
    assert "*INCLUDE arquivo nao encontrado: 'sub2/mat.inc'" in text
    assert "diretorio do deck raiz" in text
    assert str(inp.parent / "sub2" / "mat.inc") in text
    assert not (out.exists() and list(out.glob("*.vtu")))
    print(next(line for line in text.splitlines() if "arquivo nao encontrado" in line))


def test_passo_com_carga_nula_apos_op_new_vs_ccx223(tmp_path):
    inp = _write(tmp_path, "job.inp", UNLOAD_DECK)
    res, out = _run(inp)
    assert res.returncode == 0, res.stdout + res.stderr
    _compare("Carga nula passo 1", _displacements(out, 1), CCX_LOADED)
    _compare("Carga nula passo 2", _displacements(out, 2), {n: ZERO for n in NODES})


@pytest.mark.parametrize("after_step", [False, True])
def test_boundary_amplitude_fora_de_step_recusado(tmp_path, after_step):
    deck = (
        MESH + MATERIAL
        + "*AMPLITUDE, NAME=A1\n0., 0., 1., 1.\n"
        + "*BOUNDARY\n1,1,3,0.\n4,1,3,0.\n5,1,3,0.\n8,1,3,0.\n"
    )
    step = "*STEP\n*STATIC\n*CLOAD\n2,1,100.\n*END STEP\n"
    bad = "*BOUNDARY, AMPLITUDE=A1\n2,1,1,0.001\n"
    text = deck + (step + bad if after_step else bad + step)
    inp = _write(tmp_path, "job.inp", text)
    line = text.splitlines().index("*BOUNDARY, AMPLITUDE=A1") + 1
    res, out = _run(inp)
    msg = res.stdout + res.stderr
    assert res.returncode == 2, msg
    assert f"L{line}: *BOUNDARY parametro AMPLITUDE=A1" in msg
    assert not (out.exists() and list(out.glob("*.vtu")))


def _tet(etype: str) -> str:
    coords = [(0., 0., 0.), (1., 0., 0.), (0., 1., 0.), (0., 0., 1.)]
    if etype == "C3D10":
        for a, b in [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]:
            coords.append(tuple((coords[a][k] + coords[b][k]) / 2 for k in range(3)))
    return (
        "*NODE, NSET=NALL\n"
        + "".join(f"{i},{x:g},{y:g},{z:g}\n" for i, (x, y, z) in enumerate(coords, 1))
        + f"*ELEMENT, TYPE={etype}, ELSET=EALL\n1, "
        + ", ".join(str(i) for i in range(1, len(coords) + 1)) + "\n"
        + MATERIAL
        + "*BOUNDARY\n1,1,3,0.\n"
    )


@pytest.mark.parametrize("etype", ["C3D4", "C3D10"])
@pytest.mark.parametrize("face", ["S1", "S2", "S3", "S4"])
def test_tetraedro_aceita_s1_a_s4(tmp_path, etype, face):
    text = _tet(etype) + f"*SURFACE, NAME=SF\nEALL, {face}\n*STEP\n*STATIC\n*DSLOAD\nSF, P, 10.\n*END STEP\n"
    validate_capabilities(parse_inp(str(_write(tmp_path, "job.inp", text))))


@pytest.mark.parametrize("etype", ["C3D4", "C3D10"])
@pytest.mark.parametrize("face", [5, 6])
@pytest.mark.parametrize("card", ["SURFACE", "DLOAD"])
def test_tetraedro_recusa_faces_5_e_6_antes_do_solve(tmp_path, etype, face, card):
    if card == "SURFACE":
        text = _tet(etype) + (
            f"*SURFACE, NAME=SF\n1, S{face}\n*STEP\n*STATIC\n"
            "*DSLOAD\nSF, P, 10.\n*END STEP\n"
        )
    else:
        text = _tet(etype) + f"*STEP\n*STATIC\n*DLOAD\nEALL, P{face}, 10.\n*END STEP\n"
    inp = _write(tmp_path, "job.inp", text)
    res, out = _run(inp)
    msg = res.stdout + res.stderr
    assert res.returncode == 2, msg
    assert f"*{card}" in msg and etype in msg and "tetraedros aceitam somente" in msg
    assert not (out.exists() and list(out.glob("*.vtu")))
