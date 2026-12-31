"""Fase 11a: recusas D1 da suite oficial do CCX, pela CLI."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import shlex
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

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
*DENSITY
7.8e-9
*SOLID SECTION, ELSET=EALL, MATERIAL=MAT
*BOUNDARY
FIX, 1, 3, 0.
"""


def cli(tmp_path, text, name="deck"):
    p = tmp_path / (name + ".inp")
    p.write_text(text, encoding="utf-8")
    out = tmp_path / (name + "_out")
    cmd = [sys.executable, "-B", str(ROOT / "src" / "run_from_inp.py"), str(p), "--output-dir", str(out)]
    log = os.environ.get("F11_COMMAND_LOG")
    if log:
        with open(log, "a") as f:
            f.write(time.strftime("[%Y-%m-%d %H:%M:%S] $ ") + shlex.join(cmd) + "\n")
    r = subprocess.run(cmd, cwd=str(tmp_path), text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    return r, out


def assert_refused(r, out, *parts):
    assert r.returncode == 2, r.stdout
    assert re.search(r"\bL\d+\b", r.stdout), r.stdout
    for part in parts:
        assert part in r.stdout, r.stdout
    status = json.loads((out / "run_status.json").read_text())
    assert status["solver_run"] is False
    assert not list(out.rglob("*.vtu"))


@pytest.mark.parametrize("data", ["3,,,3.e-8", "3,0.,1000.,3.e-8", "3,,,,5"])
def test_frequency_selective_mass_scaling_refused(tmp_path, data):
    text = CUBE + "*STEP\n*FREQUENCY\n" + data + "\n*NODE FILE\nU\n*END STEP\n"
    r, out = cli(tmp_path, text)
    assert_refused(r, out, "*FREQUENCY", "4o campo")


def test_frequency_empty_trailing_fields_still_accepted(tmp_path):
    from inp_parser import parse_inp
    from inp_capabilities import validate_capabilities
    p = tmp_path / "ok.inp"
    p.write_text(CUBE + "*STEP\n*FREQUENCY\n3,,,\n*END STEP\n")
    validate_capabilities(parse_inp(str(p)))


@pytest.mark.parametrize("inc", ["2", "0", "abc"])
def test_dynamic_inc_limit_refused_before_solve(tmp_path, inc):
    text = (CUBE + "*STEP, INC=" + inc + "\n*DYNAMIC, DIRECT\n0.001, 0.004\n"
            "*CLOAD\n3, 1, 10.\n*NODE FILE\nU\n*END STEP\n")
    r, out = cli(tmp_path, text)
    assert_refused(r, out, "*STEP", "INC")


@pytest.mark.parametrize("step", [
    "*STEP, INC=400\n*DYNAMIC, DIRECT\n0.001, 0.002\n*CLOAD\n3, 1, 10.\n*NODE FILE\nU\n*END STEP\n",
    "*STEP, INC=100\n*STATIC\n*CLOAD\n3, 1, 10.\n*NODE FILE\nU\n*END STEP\n",
])
def test_inc_sufficient_is_honored_not_recorded_as_ignored(tmp_path, step):
    r, out = cli(tmp_path, CUBE + step)
    assert r.returncode == 0, r.stdout
    m = json.loads((out / "run_manifest.json").read_text())
    assert m["ignored_cards"] == []


@pytest.mark.parametrize("replacement", ["1, 0., 0.\n", "1, 0., 0.,\n"])
def test_node_omitted_coordinate_is_zero_like_ccx(tmp_path, replacement):
    # F11b implementa a leitura que havia ficado no backlog da F11a: omitida = 0.
    from inp_parser import parse_inp
    text = CUBE.replace("1, 0., 0., 0.\n", replacement, 1)
    p = tmp_path / "parse.inp"
    p.write_text(text)
    node = parse_inp(str(p)).nodes[1]
    assert (node.x, node.y, node.z) == (0.0, 0.0, 0.0)
    r, out = cli(tmp_path, text + "*STEP\n*STATIC\n*END STEP\n")
    assert r.returncode == 0, r.stdout
    assert json.loads((out / "run_manifest.json").read_text())["status"] == "ok"


def test_node_without_id_refused(tmp_path):
    text = CUBE.replace("1, 0., 0., 0.\n", ", 0., 0., 0.\n", 1)
    r, out = cli(tmp_path, text + "*STEP\n*STATIC\n*END STEP\n")
    assert_refused(r, out, "L2", "*NODE", "sem numero")


def test_nlgeom_constraint_refusal_names_line(tmp_path):
    src = ROOT / "examples" / "0019 - RIGID_BODY_beamrb" / "beamrb.inp"
    r, out = cli(tmp_path, src.read_text())
    assert_refused(r, out, "*RIGID BODY")


def test_official_example_dynamic_refusal_before_solve(tmp_path):
    text = (CUBE + "*STEP\n*DYNAMIC, DIRECT\n0.001, 0.002\n"
            "*BOUNDARY\n3, 1, 1, 0.1\n*NODE FILE\nU\n*END STEP\n")
    r, out = cli(tmp_path, text)
    assert_refused(r, out, "*DYNAMIC", "*BOUNDARY")


def test_classifier_cli_comparison_and_refusal(tmp_path):
    import classify_ccx_suite as c

    ok = tmp_path / "ok"
    ok.mkdir()
    deck = ok / "ok.inp"
    deck.write_text(CUBE + "*STEP\n*STATIC\n*CLOAD\n3, 1, 0.\n*NODE FILE\nU\n*END STEP\n")
    lines = ["                        S T E P       1", "",
             " displacements (vx,vy,vz) for set NALL and time  0.1000000E+01", ""]
    lines += ["%10d  0.000000E+00  0.000000E+00  0.000000E+00" % n for n in range(1, 9)]
    (ok / "ok.dat.ref").write_text("\n".join(lines) + "\n")

    bad = tmp_path / "bad"
    bad.mkdir()
    shutil.copy2(deck, bad / "bad.inp")
    ref = "\n".join(lines).replace(
        "         3  0.000000E+00", "         3  1.000000E+00")
    (bad / "bad.dat.ref").write_text(ref + "\n")

    refused = tmp_path / "refused"
    refused.mkdir()
    (refused / "refused.inp").write_text(CUBE + "*STEP\n*CFD\n*END STEP\n")

    work = tmp_path / "work"
    rc = c.main([str(deck), str(bad / "bad.inp"), str(refused / "refused.inp"),
                 "--work-dir", str(work), "--workers", "1", "--no-ccx"])
    result = json.loads((work / "classification.json").read_text())
    classes = {r["id"]: r["class"] for r in result["results"]}
    assert classes == {"ok": "APROVADO", "bad": "ACEITO SILENCIOSO", "refused": "RECUSADO"}
    assert rc == 1


def test_frd_uses_actual_step_number(tmp_path):
    import classify_ccx_suite as c
    src = ROOT / "examples" / "0042 - DYNAMIC_dyncube"
    files = list(src.glob("*.frd.ref"))
    if not files:
        files = list(ROOT.glob("examples/0042*/*.frd.ref"))
    assert files
    blocks = c.parse_frd(files[0])
    assert [b["time"] for b in blocks if b["field"] == "U"] == [1.0, 2.0, 3.0]
    assert {b["step"] for b in blocks} == {1}
