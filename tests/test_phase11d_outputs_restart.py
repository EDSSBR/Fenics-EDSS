"""Fase 11d: saidas extras (CENT, EVOL, THE, ENER, ELSE), E(T) e nu(T), e recusas D1."""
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


def test_cent_refused_on_el_file(tmp_path):
    deck = (FIX / "achtelp_cent.inp").read_text().replace("*EL PRINT,ELSET=SET2\nS,CENT", "*EL FILE\nS,CENT")
    msg = _refusal(tmp_path, deck, "cent_file")
    assert "CENT" in msg


def test_no_extra_file_when_not_requested(tmp_path):
    deck = (FIX / "achtelp_cent.inp").read_text().replace("S,CENT", "S")
    r, out = run(tmp_path, text=deck, name="plain")
    assert r.returncode == 0, r.stdout
    assert not list(out.glob("*_extra_output.dat"))


# --- F11d: E(T), nu(T) nos pontos de integracao e energia interna ---

import math
import xml.etree.ElementTree as ET

sys.path.insert(0, str(ROOT / "tools"))
import classify_ccx_suite as _classifier


def _ref(path: Path, title: str, keys: int):
    """Linhas do bloco CCX: chave (elemento/no, ponto) -> tokens impressos."""
    data, on = {}, False
    for ln in path.read_text().splitlines():
        if not on:
            if ln.strip().startswith(title):
                on = True
            continue
        p = ln.split()
        if p and p[0].isdigit():
            data[tuple(int(x) for x in p[:keys])] = p[keys:]
        elif data and not ln.strip():
            break
    return data


def _assert_printed(pairs, label):
    # Duas impressoes com 7 algarismos podem diferir em ate uma unidade do ultimo
    # digito (ate meia unidade de arredondamento em cada uma). Usa a unidade do
    # ultimo digito do maior componente, analogamente ao classificador.
    ev = _classifier.evaluate([(a, t, 1.0) for a, t in pairs], 0.0)
    print("%s: erro %.6e, n=%d, meia unidade=%s" % (label, ev["error"], ev["n"], ev["print_precision"]))
    largest = max((t for _, t in pairs), key=lambda t: abs(float(t)))
    scale_unit = 2.0 * _classifier.half_unit(largest)
    for actual, tok in pairs:
        ref = float(tok)
        unit = max(2.0 * _classifier.half_unit(tok), scale_unit)
        fp = 32 * sys.float_info.epsilon * max(abs(actual), abs(ref))
        assert math.isfinite(actual) and abs(actual - ref) <= unit + fp, (label, actual, tok, ev)

@pytest.fixture(scope="module", params=["beam20t", "beamt4"])
def thermal_case(request, tmp_path_factory):
    return _thermal_run(request.param, tmp_path_factory.mktemp(request.param))


_CACHE = {}


def _thermal_run(name, tmp_path):
    if name not in _CACHE:
        folder = FIX if name == "beam20t" else ROOT / "tests" / "fixtures" / "f11a"
        r, out = run(tmp_path, deck=folder / (name + ".inp"), name=name)
        assert r.returncode == 0, r.stdout
        _CACHE[name] = (folder, out)
    return _CACHE[name]


def test_temperature_dependent_elasticity_matches_ccx(thermal_case):
    folder, out = thermal_case
    name = out.name[:-len("_out")]
    coords, block = {}, None
    for ln in (folder / (name + ".inp")).read_text().splitlines():
        s = ln.strip()
        if not s or s.startswith("**"):
            continue
        if s.startswith("*"):
            block = s.split(",")[0].upper()
            continue
        if block == "*NODE":
            p = s.split(",")
            vals = [float(x) if x.strip() else 0.0 for x in p[1:4]]
            coords[int(p[0])] = vals + [0.0] * (3 - len(vals))
    root = ET.parse(out / (name + "_1_p0_000000.vtu")).getroot()
    points = [float(x) for x in root.find(".//Points/DataArray").text.split()]
    disp = [float(x) for x in root.find(".//PointData/DataArray[@Name='displacement']").text.split()]
    mesh = [points[i:i + 3] for i in range(0, len(points), 3)]
    ref = _ref(folder / (name + ".dat.ref"), "displacements", 1)
    assert len(ref) == len(coords)
    pairs = []
    for (nid,), toks in ref.items():
        c = coords[nid]
        j = min(range(len(mesh)), key=lambda k: sum((mesh[k][d] - c[d]) ** 2 for d in range(3)))
        assert math.dist(mesh[j], c) < 1e-8
        for d in range(3):
            pairs.append((disp[3 * j + d], toks[d]))
    _assert_printed(pairs, name + " U")


def test_beam20t_energy_matches_ccx(tmp_path):
    # Reaproveita a execucao se ja feita; senao executa o deck original.
    folder, out = _thermal_run("beam20t", tmp_path)
    path = next(out.glob("*_extra_output.dat"))
    for title, keys, count in [
        ("internal energy density", 2, 32 * 27),
        ("internal energy (element", 1, 32),
    ]:
        ref = _ref(folder / "beam20t.dat.ref", title, keys)
        actual = _ref(path, title, keys)
        assert len(ref) == count
        assert set(actual) == set(ref)
        _assert_printed([(float(actual[k][0]), ref[k][0]) for k in ref], "beam20t " + title)


@pytest.mark.parametrize("field", ["ENER", "ELSE"])
@pytest.mark.parametrize("scope", ["multistep", "constraints", "node"])
def test_energy_fields_refused_outside_scope(tmp_path, field, scope):
    deck = (FIX / "achtelp_cent.inp").read_text().replace("S,CENT", "S," + field)
    if scope == "multistep":
        deck += "*STEP\n*STATIC\n*END STEP\n"
    elif scope == "constraints":
        deck = deck.replace("*STEP\n", "*EQUATION\n2\n2,3,1.,5,3,-1.\n*STEP\n", 1)
    else:
        deck = deck.replace("*EL PRINT,ELSET=SET2\nS," + field, "*NODE PRINT\nU," + field)
    msg = _refusal(tmp_path, deck, "en_" + field + "_" + scope)
    assert "'{0}'".format(field) in msg
