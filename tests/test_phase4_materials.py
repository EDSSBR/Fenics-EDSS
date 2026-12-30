"""Testes da Fase 4: materiais ortotropicos/anisotropicos, *ORIENTATION, *TRANSFORM."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from inp_capabilities import InpNotImplementedError, validate_capabilities
from inp_parser import parse_inp

NL = chr(10)
CUBE = NL.join([
    "*NODE, NSET=NALL",
    "1, 0., 0., 0.", "2, 1., 0., 0.", "3, 1., 1., 0.", "4, 0., 1., 0.",
    "5, 0., 0., 1.", "6, 1., 0., 1.", "7, 1., 1., 1.", "8, 0., 1., 1.",
    "*ELEMENT, TYPE=C3D8, ELSET=EALL",
    "1, 1, 2, 3, 4, 5, 6, 7, 8",
    "*NSET, NSET=FIX", "1, 4, 5, 8",
    "*NSET, NSET=TIP", "2, 3, 6, 7",
    "*MATERIAL, NAME=MAT",
]) + NL


def _deck(mat_lines, extra_before_step="", bnd="*BOUNDARY" + NL + "FIX, 1, 3, 0." + NL,
          load="*CLOAD" + NL + "TIP, 1, 10." + NL, section_extra=""):
    return (CUBE + NL.join(mat_lines) + NL
            + "*SOLID SECTION, ELSET=EALL, MATERIAL=MAT" + section_extra + NL
            + bnd + extra_before_step
            + "*STEP" + NL + "*STATIC" + NL + load + "*NODE PRINT, NSET=NALL" + NL + "U" + NL + "*END STEP" + NL)


def _run(tmp_path, name, text):
    p = tmp_path / name
    p.write_text(text, encoding="utf-8")
    out = tmp_path / ("out_" + name)
    res = subprocess.run([sys.executable, str(ROOT / "src" / "run_from_inp.py"), str(p),
                          "--solver", "lu", "--output-dir", str(out)], capture_output=True, text=True)
    return res, res.stdout + res.stderr, p


def _u_tip(out_dir):
    import json
    mf = json.loads((out_dir / "run_manifest.json").read_text(encoding="utf-8"))
    return mf["steps"][0]["u_max"]


def test_ortho_equivalente_isotropico(tmp_path):
    E, nu = 210000.0, 0.3
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    mu = E / (2 * (1 + nu))
    d = lam + 2 * mu
    iso = _deck(["*ELASTIC", "210000., 0.3"])
    ortho = _deck(["*ELASTIC, TYPE=ORTHO",
                   "{0}, {1}, {0}, {1}, {1}, {0}, {2}, {2},".format(d, lam, mu), "{0}".format(mu)])
    r1, m1, _ = _run(tmp_path, "iso.inp", iso)
    r2, m2, _ = _run(tmp_path, "ortho.inp", ortho)
    assert r1.returncode == 0, m1
    assert r2.returncode == 0, m2
    assert _u_tip(tmp_path / "out_ortho.inp") == pytest.approx(_u_tip(tmp_path / "out_iso.inp"), rel=1e-10)


def test_engineering_constants_equivalente_isotropico(tmp_path):
    iso = _deck(["*ELASTIC", "210000., 0.3"])
    eng = _deck(["*ELASTIC, TYPE=ENGINEERING CONSTANTS",
                 "210000., 210000., 210000., 0.3, 0.3, 0.3, 80769.23076923077, 80769.23076923077,",
                 "80769.23076923077"])
    r1, m1, _ = _run(tmp_path, "iso.inp", iso)
    r2, m2, _ = _run(tmp_path, "eng.inp", eng)
    assert r1.returncode == 0, m1
    assert r2.returncode == 0, m2
    assert _u_tip(tmp_path / "out_eng.inp") == pytest.approx(_u_tip(tmp_path / "out_iso.inp"), rel=1e-9)


def test_orientation_girada_em_material_isotropico_nao_altera(tmp_path):
    iso = _deck(["*ELASTIC", "210000., 0.3"])
    ori = _deck(["*ELASTIC", "210000., 0.3"],
                extra_before_step="*ORIENTATION, NAME=OR1" + NL + "0.7071, 0.7071, 0., -0.7071, 0.7071, 0." + NL,
                section_extra=", ORIENTATION=OR1")
    r1, m1, _ = _run(tmp_path, "iso.inp", iso)
    r2, m2, _ = _run(tmp_path, "ori.inp", ori)
    assert r1.returncode == 0, m1
    assert r2.returncode == 0, m2
    assert _u_tip(tmp_path / "out_ori.inp") == pytest.approx(_u_tip(tmp_path / "out_iso.inp"), rel=1e-10)


def test_transform_retangular_carga_local_equivale_global(tmp_path):
    # local x = global y (a = (0,1,0), b = (-1,0,0)); carga local 1 = carga global y
    a = _deck(["*ELASTIC", "210000., 0.3"], load="*CLOAD" + NL + "TIP, 2, 10." + NL)
    b = _deck(["*ELASTIC", "210000., 0.3"],
              extra_before_step="*TRANSFORM, NSET=TIP, TYPE=R" + NL + "0., 1., 0., -1., 0., 0." + NL,
              load="*CLOAD" + NL + "TIP, 1, 10." + NL)
    r1, m1, _ = _run(tmp_path, "g.inp", a)
    r2, m2, _ = _run(tmp_path, "l.inp", b)
    assert r1.returncode == 0, m1
    assert r2.returncode == 0, m2
    assert _u_tip(tmp_path / "out_l.inp") == pytest.approx(_u_tip(tmp_path / "out_g.inp"), rel=1e-10)


def test_node_system_continua_recusado(tmp_path):
    inp = _deck(["*ELASTIC", "210000., 0.3"]).replace("*NODE, NSET=NALL", "*NODE, NSET=NALL, SYSTEM=C")
    p = tmp_path / "ns.inp"
    p.write_text(inp, encoding="utf-8")
    with pytest.raises(InpNotImplementedError, match="SYSTEM"):
        validate_capabilities(parse_inp(str(p)))


def test_orientation_inexistente_recusada(tmp_path):
    inp = _deck(["*ELASTIC, TYPE=ORTHO", "1., 1., 1., 1., 1., 1., 1., 1.,", "1."], section_extra=", ORIENTATION=NAO")
    res, msg, _ = _run(tmp_path, "bad.inp", inp)
    assert res.returncode == 2, msg
    assert "ORIENTATION=NAO" in msg


def test_elastic_tipo_desconhecido_recusado(tmp_path):
    inp = _deck(["*ELASTIC, TYPE=FOO", "1., 1."])
    res, msg, _ = _run(tmp_path, "foo.inp", inp)
    assert res.returncode == 2, msg
    assert "TYPE=FOO" in msg

@pytest.mark.parametrize("card", ["NODE PRINT, NSET=NALL", "NODE FILE"])
def test_saida_nodal_global_yes_aceita_com_transform(tmp_path, card):
    base = _deck(["*ELASTIC", "210000., 0.3"],
                 extra_before_step="*TRANSFORM, NSET=TIP, TYPE=R" + NL + "0., 1., 0., -1., 0., 0." + NL,
                 load="*CLOAD" + NL + "TIP, 1, 10." + NL)
    glob = base.replace("*NODE PRINT, NSET=NALL", "*" + card + ", GLOBAL=YES")
    r1, m1, _ = _run(tmp_path, "base.inp", base)
    r2, m2, _ = _run(tmp_path, "global.inp", glob)
    assert r1.returncode == 0, m1
    assert r2.returncode == 0, m2
    assert _u_tip(tmp_path / "out_global.inp") > 0
    assert _u_tip(tmp_path / "out_global.inp") == pytest.approx(
        _u_tip(tmp_path / "out_base.inp"), rel=1e-10, abs=0)


@pytest.mark.parametrize("card", ["NODE PRINT, NSET=NALL", "NODE FILE"])
@pytest.mark.parametrize("value", ["NO", "FOO"])
@pytest.mark.parametrize("transformed", [False, True])
def test_saida_nodal_global_local_ou_invalido_recusado(tmp_path, card, value, transformed):
    extra = ("*TRANSFORM, NSET=TIP, TYPE=R" + NL + "0., 1., 0., -1., 0., 0." + NL) if transformed else ""
    inp = _deck(["*ELASTIC", "210000., 0.3"], extra_before_step=extra)
    inp = inp.replace("*NODE PRINT, NSET=NALL", "*" + card + ", GLOBAL=" + value)
    res, msg, _ = _run(tmp_path, "recusa.inp", inp)
    assert res.returncode == 2, msg
    assert "*" + card.split(",")[0] + ", GLOBAL=" + value in msg
    line = next(i + 1 for i, l in enumerate(inp.splitlines()) if "GLOBAL=" in l)
    assert "L{0}:".format(line) in msg
    status = tmp_path / "out_recusa.inp" / "run_status.json"
    if status.exists():
        import json
        assert json.loads(status.read_text(encoding="utf-8")).get("solver_run") is False
