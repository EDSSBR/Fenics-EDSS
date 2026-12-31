"""Fase 11d: saidas extras (CENT, EVOL, THE) e recusas D1 (*RESTART, *SECTION PRINT, ENER/ELSE)."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "f11d"


def run(tmp_path, text=None, deck=None, name="deck"):
    p = tmp_path / (name + ".inp")
    if deck is not None:
        shutil.copy2(deck, p)
    else:
        p.write_text(text, encoding="utf-8")
    out = tmp_path / (name + "_out")
    cmd = [sys.executable, "-B", str(ROOT / "src" / "run_from_inp.py"), str(p), "--output-dir", str(out)]
    r = subprocess.run(cmd, cwd=str(tmp_path), text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    return r, out


def extra_block(out: Path, title: str):
    f = next(out.glob("*_extra_output.dat"))
    rows, on = [], False
    for ln in f.read_text().splitlines():
        if title in ln:
            on = True
            continue
        if on:
            p = ln.split()
            if p and p[0].isdigit():
                rows.append([int(p[0])] + [float(x) for x in p[1:]])
            elif rows and not ln.strip():
                break
    return rows


def test_cent_centrifugal_omega_square(tmp_path):
    # CCX 2.23 achtelc.dat.ref: centrifugal force (element, omega square) = 1.0
    r, out = run(tmp_path, deck=FIX / "achtelc_cent.inp", name="cent")
    assert r.returncode == 0, r.stdout
    rows = extra_block(out, "centrifugal force")
    assert rows and all(abs(v[1] - 1.0) < 1e-12 for v in rows)


def test_cent_without_centrif_is_zero(tmp_path):
    # CCX 2.23 achtelp.dat.ref: omega square = 0
    r, out = run(tmp_path, deck=FIX / "achtelp_cent.inp", name="cent0")
    assert r.returncode == 0, r.stdout
    rows = extra_block(out, "centrifugal force")
    assert rows and all(v[1] == 0.0 for v in rows)


def test_evol_matches_ccx(tmp_path):
    # CCX 2.23: volume (element, volume) = 1.250000E-01
    r, out = run(tmp_path, deck=FIX / "achtelp_evol.inp", name="evol")
    assert r.returncode == 0, r.stdout
    rows = extra_block(out, "volume (element")
    assert rows and all(abs(v[1] - 0.125) <= 0.5e-7 for v in rows)


def test_the_thermal_strain_matches_ccx(tmp_path):
    # CCX 2.23 beamt.frd.ref THSTRAIN: 2.06992E-04 = 1e-6 * (500 - 293)
    r, out = run(tmp_path, deck=FIX / "beamt_the.inp", name="the")
    assert r.returncode == 0, r.stdout
    rows = extra_block(out, "thermal strains")
    assert rows
    for v in rows:
        assert all(abs(x - 2.07e-4) <= 0.5e-9 for x in v[2:5])
        assert all(abs(x) < 1e-15 for x in v[5:8])


def _refusal(tmp_path, deck_text, name):
    r, out = run(tmp_path, text=deck_text, name=name)
    assert r.returncode == 2, r.stdout
    return r.stdout


def test_restart_refused_d1(tmp_path):
    deck = (FIX / "achtelp_cent.inp").read_text().replace("*STEP\n", "*STEP\n*RESTART,WRITE,FREQUENCY=1\n", 1)
    msg = _refusal(tmp_path, deck, "restart")
    assert "*RESTART" in msg and "L" in msg


def test_section_print_refused_d1(tmp_path):
    deck = (FIX / "achtelp_cent.inp").read_text().replace("*END STEP", "*SECTION PRINT,SURFACE=S1,NAME=SP1\nSOF\n*END STEP", 1)
    msg = _refusal(tmp_path, deck, "secprint")
    assert "SECTION PRINT" in msg


@pytest.mark.parametrize("field", ["ENER", "ELSE"])
def test_energy_fields_refused_d1(tmp_path, field):
    deck = (FIX / "achtelp_cent.inp").read_text().replace("S,CENT", "S," + field)
    msg = _refusal(tmp_path, deck, "en_" + field)
    assert "'{0}'".format(field) in msg and "EL PRINT" in msg


def test_cent_refused_on_el_file(tmp_path):
    deck = (FIX / "achtelp_cent.inp").read_text().replace("*EL PRINT,ELSET=SET2\nS,CENT", "*EL FILE\nS,CENT")
    msg = _refusal(tmp_path, deck, "cent_file")
    assert "CENT" in msg


def test_no_extra_file_when_not_requested(tmp_path):
    deck = (FIX / "achtelp_cent.inp").read_text().replace("S,CENT", "S")
    r, out = run(tmp_path, text=deck, name="plain")
    assert r.returncode == 0, r.stdout
    assert not list(out.glob("*_extra_output.dat"))
