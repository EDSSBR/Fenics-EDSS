"""Fase 11a sobre a F10: correcoes das falhas e recusas D1, pela CLI."""
from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "tests"))

import classify_ccx_suite as c
from test_phase11a_suite import CUBE, assert_refused, cli

FIXTURES = ROOT / "tests" / "fixtures" / "f11a"


def classify(tmp_path, name):
    deck = tmp_path / (name + ".inp")
    work = tmp_path / "classification"
    c.main([str(deck), "--work-dir", str(work), "--workers", "1", "--no-ccx"])
    result = json.loads((work / "classification.json").read_text())["results"][0]
    return result


@pytest.mark.parametrize("name", ["beamt4", "disk2", "largerot3", "opt2"])
def test_former_exit3_decks_are_approved(tmp_path, name):
    for p in FIXTURES.glob(name + ".*"):
        shutil.copy2(p, tmp_path / p.name)
    # largerot3: as referencias oficiais nao trazem deslocamentos; o fixture contem
    # os deslocamentos gerados pelo CCX 2.23 com pedido adicional de U.
    r = classify(tmp_path, name)
    assert r["exit"] == 0, r
    assert r["class"] == "APROVADO", r
    assert (tmp_path / "classification" / name / "out" / "run_manifest.json").is_file()
    if name in ("beamt4", "disk2"):
        assert r["error_dat_ref"] is not None


SHELL = """*NODE
1,0,0,0
2,100,0,0
3,100,20,0
4,0,20,0
*ELEMENT, TYPE=S4, ELSET=EALL
1,{conn}
*MATERIAL, NAME=M
*ELASTIC
210000,0.0
*SHELL SECTION, ELSET=EALL, MATERIAL=M
2.0
*BOUNDARY
1,1,6
4,1,6
*NORMAL
{normal}
*STEP{nl}
*STATIC
*DLOAD
EALL,P,0.001
*END STEP
"""


def shell(conn="1,2,3,4", normal=(0, 0, -1), nl=""):
    return SHELL.format(
        conn=conn, nl=nl,
        normal="\n".join("1,%d,%s,%s,%s" % (n, *normal) for n in range(1, 5)))


@pytest.mark.parametrize("normal", [(0, 0, -1), (1, 0, 0)])
def test_opposite_or_perpendicular_normal_refused_cli(tmp_path, normal):
    r, out = cli(tmp_path, shell(normal=normal))
    assert_refused(r, out, "L17: *NORMAL", "(nx, ny, nz)")


def test_reversed_connectivity_with_negative_normal_runs(tmp_path):
    r, out = cli(tmp_path, shell(conn="1,4,3,2", normal=(0, 0, -1)))
    assert r.returncode == 0, r.stdout


def test_structural_nlgeom_refusal_names_line_and_card(tmp_path):
    r, out = cli(tmp_path, shell(normal=(0, 0, 1), nl=", NLGEOM"))
    assert_refused(r, out, "L21: *STEP", "NLGEOM")


def beam(etype="B32", ne=2, step="*STATIC\n*CLOAD\n{tip}, 4, 10.\n"):
    stride = 2 if etype in ("B32", "B32R") else 1
    nn = ne * stride + 1
    lines = ["*NODE"] + ["%d, %g, 0, 0" % (i + 1, 1000.0 * i / (nn - 1)) for i in range(nn)]
    lines += ["*ELEMENT, TYPE=%s, ELSET=EALL" % etype]
    for e in range(ne):
        start = e * stride + 1
        lines.append(", ".join(str(v) for v in [e + 1] + list(range(start, start + stride + 1))))
    lines += [
        "*MATERIAL, NAME=MAT", "*ELASTIC", "210000., 0.3", "*DENSITY", "7.8e-9",
        "*BEAM SECTION, ELSET=EALL, MATERIAL=MAT, SECTION=CIRC", "10., 10.", "0., 0., 1.",
        "*BOUNDARY", "1,1,6", "*STEP",
    ]
    return "\n".join(lines) + "\n" + step.format(tip=nn) + "*END STEP\n"


@pytest.mark.parametrize("dof", [5, 6])
def test_beam_bending_moment_refused(tmp_path, dof):
    r, out = cli(tmp_path, beam(step="*STATIC\n*CLOAD\n{tip}, %d, 10.\n" % dof))
    assert_refused(r, out, "*CLOAD", "DOF=%d" % dof, "momento de flexao")


def test_beam_torsion_still_runs(tmp_path):
    r, out = cli(tmp_path, beam())
    assert r.returncode == 0, r.stdout
    with open(next(out.glob("*_nodal.csv")), newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert float(rows[-1]["rx"]) > 0.0


def test_single_b31_transverse_force_refused_but_axial_runs(tmp_path):
    r, out = cli(tmp_path, beam("B31", 1, "*STATIC\n*CLOAD\n{tip}, 3, 10.\n"), "transverse")
    assert_refused(r, out, "*CLOAD", "DOF=3", "B31")
    r, out = cli(tmp_path, beam("B31", 1, "*STATIC\n*CLOAD\n{tip}, 1, 10.\n"), "axial")
    assert r.returncode == 0, r.stdout


def test_structural_frequency_respects_requested_modes(tmp_path):
    r, out = cli(tmp_path, beam(ne=4, step="*FREQUENCY\n7\n"))
    assert r.returncode == 0, r.stdout
    m = json.loads((out / "run_manifest.json").read_text())
    assert len(m["steps"][0]["modes"]) == 7


def test_structural_frequency_range_refused(tmp_path):
    r, out = cli(tmp_path, beam(step="*FREQUENCY\n3, 0., 1000.\n"))
    assert_refused(r, out, "*FREQUENCY", "faixa de frequencias")


def test_dat_ref_takes_priority_over_other_outputs(tmp_path):
    deck = tmp_path / "ok.inp"
    deck.write_text(CUBE + "*STEP\n*STATIC\n*CLOAD\n3, 1, 0.\n*NODE FILE\nU\n*END STEP\n")

    def dat(value):
        lines = ["                        S T E P       1", "",
                 " displacements (vx,vy,vz) for set NALL and time  0.1000000E+01", ""]
        for n in range(1, 9):
            v = value if n == 3 else 0.0
            lines.append("%10d  %.6E  %.6E  %.6E" % (n, v, 0.0, 0.0))
        return "\n".join(lines) + "\n"

    (tmp_path / "ok.dat.ref").write_text(dat(0.0))
    (tmp_path / "ok.dat").write_text(dat(1.0))
    r = classify(tmp_path, "ok")
    assert r["class"] == "APROVADO", r
    assert r["error_dat_ref"] == 0.0
    assert r["comparisons"][0]["source"] == "ok.dat.ref"


def test_expanded_beam_torsion_frd_comparison(tmp_path):
    for p in FIXTURES.glob("simplebeampipe4.*"):
        shutil.copy2(p, tmp_path / p.name)
    r = classify(tmp_path, "simplebeampipe4")
    assert r["exit"] == 0, r
    assert r["class"] == "APROVADO", r
    assert r["error"] <= 0.05
    assert r["error_dat_ref"] is None
