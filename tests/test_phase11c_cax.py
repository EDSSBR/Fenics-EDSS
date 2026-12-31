"""Fase 11c: elementos axissimetricos CAX, pela CLI (subprocess)."""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "f11c"


def cli(tmp_path, deck: Path, name="deck"):
    p = tmp_path / (name + ".inp")
    shutil.copy2(deck, p)
    out = tmp_path / (name + "_out")
    cmd = [sys.executable, "-B", str(ROOT / "src" / "run_from_inp.py"), str(p), "--output-dir", str(out)]
    r = subprocess.run(cmd, cwd=str(tmp_path), text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    return r, out


def cli_text(tmp_path, text, name="deck"):
    p = tmp_path / (name + ".inp")
    p.write_text(text, encoding="utf-8")
    out = tmp_path / (name + "_out")
    cmd = [sys.executable, "-B", str(ROOT / "src" / "run_from_inp.py"), str(p), "--output-dir", str(out)]
    r = subprocess.run(cmd, cwd=str(tmp_path), text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=120)
    return r, out


def read_u(out: Path):
    f = next(out.glob("*_nodal.csv"))
    return {int(r["node_id"]): (float(r["ux"]), float(r["uy"])) for r in csv.DictReader(open(f))}


def read_ref(path: Path):
    ref, on = {}, False
    for ln in path.read_text().splitlines():
        if "displacements" in ln:
            on = True
            continue
        if on:
            p = ln.split()
            if len(p) == 4 and p[0].isdigit():
                ref[int(p[0])] = (float(p[1]), float(p[2]))
            elif ref and not ln.strip():
                break
    return ref


def rel_err(got, ref):
    scale = max(abs(v) for u in ref.values() for v in u)
    return max(abs(got[n][k] - ref[n][k]) for n in ref for k in range(2)) / scale


def coords(deck: Path):
    co, mode = {}, None
    for l in deck.read_text().splitlines():
        u = l.upper()
        if u.startswith("*NODE") and "PRINT" not in u:
            mode = 1
            continue
        if l.startswith("*"):
            mode = None
        if mode and l.strip():
            q = l.split(",")
            co[int(q[0])] = (float(q[1]), float(q[2]))
    return co


def _refused(r, out, *parts):
    assert r.returncode == 2, r.stdout
    for p in parts:
        assert p in r.stdout, r.stdout
    st = json.loads((out / "run_status.json").read_text())
    assert st["solver_run"] is False
    assert not list(out.rglob("*.vtu"))


# axial.inp: CAX8R, *DLOAD CENTRIF. Diferenca de 1,5e-4 contra o .dat.ref (setor de 2 graus do CCX).
def test_official_axial_matches_dat_ref(tmp_path):
    r, out = cli(tmp_path, FIX / "axial.inp", "axial")
    assert r.returncode == 0, r.stdout
    assert list(out.glob("*cax.vtu")), "VTU ausente"
    man = json.loads((out / "run_manifest.json").read_text())
    assert man["status"] == "ok"
    err = rel_err(read_u(out), read_ref(FIX / "axial.dat.ref"))
    assert err <= 1e-3, err


def test_ax6_nlgeom_refused(tmp_path):
    r, out = cli(tmp_path, FIX / "ax6.inp", "ax6")
    _refused(r, out, "NLGEOM", "CAX6")


def test_ax6_linear_cload_matches_dat_ref(tmp_path):
    # ax6.inp sem NLGEOM: *CLOAD axial; o .dat.ref do deck com NLGEOM difere ~1,7e-5 (linear).
    txt = (FIX / "ax6.inp").read_text().replace("*STEP,NLGEOM", "*STEP")
    r, out = cli_text(tmp_path, txt, "ax6lin")
    assert r.returncode == 0, r.stdout
    err = rel_err(read_u(out), read_ref(FIX / "ax6.dat.ref"))
    assert err <= 1e-4, err


# Cilindro de parede espessa de Lame (a=1, b=2, pressao interna 100, deformacao axial impedida
# nas faces z=0 e z=1: deformacao plana generalizada com eps_z=0).
def _lame(r):
    E, nu, a, b, p = 210000.0, 0.3, 1.0, 2.0, 100.0
    A = p * a * a / (b * b - a * a)
    B = p * a * a * b * b / (b * b - a * a)
    return (1 + nu) / E * ((1 - 2 * nu) * A * r + B / r)


@pytest.mark.parametrize("name,tol", [("lame_cax8r", 1e-9), ("lame_cax4", 1e-3)])
def test_lame_thick_cylinder(tmp_path, name, tol):
    r, out = cli(tmp_path, FIX / (name + ".inp"), name)
    assert r.returncode == 0, r.stdout
    co = coords(FIX / (name + ".inp"))
    u = read_u(out)
    for n, (x, z) in co.items():
        if abs(x - 1.0) < 1e-9 or abs(x - 2.0) < 1e-9:
            assert abs(u[n][0] - _lame(x)) <= tol * _lame(x), (name, n, u[n][0], _lame(x))


def test_lame_s33_hoop_and_szz(tmp_path):
    r, out = cli(tmp_path, FIX / "lame_cax8r.inp", "lame_s")
    assert r.returncode == 0, r.stdout
    rows = list(csv.DictReader(open(next(out.glob("*elements.csv")))))
    # sigma_zz = nu*(sigma_rr + sigma_tt) = 2*nu*A = 20 em deformacao plana
    for row in rows:
        assert abs(float(row["syy"]) - 20.0) < 1e-6
    inner = rows[0]
    assert 150.0 < float(inner["szz"]) < 166.7  # S33 = sigma_tt, media do elemento junto a r=a


def _base(et="CAX4"):
    return (FIX / "lame_cax4.inp").read_text().replace("TYPE=CAX4", "TYPE=" + et)


def test_refuse_nlgeom(tmp_path):
    r, out = cli_text(tmp_path, _base().replace("*STEP\n*STATIC", "*STEP, NLGEOM\n*STATIC"), "nl")
    _refused(r, out, "NLGEOM")


def test_refuse_frequency(tmp_path):
    r, out = cli_text(tmp_path, _base().replace("*STATIC", "*FREQUENCY\n3"), "fr")
    _refused(r, out, "frequency", "CAX4")


def test_refuse_contact(tmp_path):
    r, out = cli_text(tmp_path, _base().replace("*STEP", "*CONTACT PAIR, INTERACTION=I1\nA, B\n*STEP", 1), "ct")
    _refused(r, out, "CONTACT PAIR")


def test_refuse_expansion(tmp_path):
    r, out = cli_text(tmp_path, _base().replace("*DENSITY", "*EXPANSION\n1e-5\n*DENSITY", 1), "th")
    _refused(r, out, "EXPANSION")


def test_refuse_negative_radius(tmp_path):
    txt = _base()
    lines = txt.splitlines()
    i = next(k for k, l in enumerate(lines) if l.upper().startswith("*NODE") and "PRINT" not in l.upper()) + 1
    q = lines[i].split(",")
    q[1] = "-1.0"
    lines[i] = ",".join(q)
    r, out = cli_text(tmp_path, "\n".join(lines) + "\n", "neg")
    _refused(r, out, "negativo")


def test_refuse_dof3(tmp_path):
    txt = _base().replace("*BOUNDARY\n", "*BOUNDARY\n1, 3, 3\n", 1)
    r, out = cli_text(tmp_path, txt, "dof3")
    _refused(r, out, "DOFs 1 e 2")


# Flexao em 4R contra o CCX 2.23 no mesmo deck. D9: mesma malha, formulacao e condicoes
# de contorno -> 1% em deslocamento. O hourglass usa E, como hgstiffness.f.
# Placa circular engastada R=10, t=1, pressao 1, CAX4R 5x1 (no 1: centro, face inferior).
# Viga em balanco L=100, h=10, espessura 1, P=100, CPS4R 10x2 (no 22: meio da ponta).
@pytest.mark.parametrize("name,node", [
    ("plate_cax4r_5x1", 1),
    ("beam_cps4r_10x2", 22),
])
def test_bending_4r_matches_ccx(tmp_path, name, node):
    r, out = cli(tmp_path, FIX / (name + ".inp"), name)
    assert r.returncode == 0, r.stdout
    got = read_u(out)
    ref = read_ref(FIX / (name + ".dat.ref"))
    assert set(got) == set(ref)
    err = abs(got[node][1] - ref[node][1]) / abs(ref[node][1])
    print("%s: uy FE=%.9e CCX=%.9e erro=%.5g" % (name, got[node][1], ref[node][1], err))
    assert err <= 0.01, (name, got[node], ref[node], err)
    assert rel_err(got, ref) <= 0.01, (name, rel_err(got, ref))
