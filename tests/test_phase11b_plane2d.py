"""Fase 11b: elementos 2D de estado plano CPS/CPE, pela CLI (subprocess)."""
from __future__ import annotations

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "f11b"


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


def read_u(out: Path, name: str):
    f = next(out.glob(name + "_*_nodal.csv"))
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


# Referencias .dat.ref oficiais do CCX 2.23. Tolerancia: precisao de impressao quando a
# formulacao coincide; planestress3 (CPS4) difere 2,34% do CCX expandido (D9: ate 5%).
@pytest.mark.parametrize("name,tol", [
    ("planestrain", 1e-6),
    ("planestrain2", 1e-6),
    ("planestress", 1e-6),
    ("planestress3", 0.05),
])
def test_official_plane_decks_match_ccx(tmp_path, name, tol):
    r, out = cli(tmp_path, FIX / (name + ".inp"), name)
    assert r.returncode == 0, r.stdout
    assert list(out.glob("*plane2d.vtu")), "VTU ausente"
    man = json.loads((out / "run_manifest.json").read_text())
    assert man["status"] == "ok"
    err = rel_err(read_u(out, name), read_ref(FIX / (name + ".dat.ref")))
    assert err <= tol, err


def test_cpe_s33_in_vtu(tmp_path):
    r, out = cli(tmp_path, FIX / "planestrain.inp", "planestrain")
    assert r.returncode == 0, r.stdout
    txt = next(out.glob("*plane2d.vtu")).read_text().split('Name="S"')[1].split("</DataArray>")[0]
    vals = [float(v) for v in txt.split(">", 1)[1].split()]
    s11, s22, s33 = vals[0], vals[1], vals[2]
    assert abs(s33 - 0.3 * (s11 + s22)) < 1e-6 * max(1.0, abs(s22))
    assert abs(s33 - 30.0) < 1e-4


def quad_deck(et, load="cload", nlgeom=""):
    """Retangulo 2 x 1, um elemento; borda esquerda ux=0, canto inferior uy=0; tracao 100 na direita."""
    q8 = et[3] == "8"
    if q8:
        nodes = [(1, 0, 0), (2, 2, 0), (3, 2, 1), (4, 0, 1), (5, 1, 0), (6, 2, 0.5), (7, 1, 1), (8, 0, 0.5)]
        conn = "1, 2, 3, 4, 5, 6, 7, 8"
        left = [1, 4, 8]
        right = [(2, 1 / 6), (3, 1 / 6), (6, 2 / 3)]
    else:
        nodes = [(1, 0, 0), (2, 2, 0), (3, 2, 1), (4, 0, 1)]
        conn = "1, 2, 3, 4"
        left = [1, 4]
        right = [(2, 0.5), (3, 0.5)]
    L = ["*NODE, NSET=NALL"]
    L += ["%d, %g, %g, 0." % n for n in nodes]
    L += ["*ELEMENT, TYPE=%s, ELSET=EALL" % et, "1, " + conn]
    L += ["*MATERIAL, NAME=EL", "*ELASTIC", "210000., 0.3", "*DENSITY", "7.8e-9"]
    L += ["*SOLID SECTION, ELSET=EALL, MATERIAL=EL", "0.5", "*BOUNDARY"]
    L += ["%d, 1, 1" % n for n in left] + ["1, 2, 2"]
    L += ["*STEP" + nlgeom, "*STATIC"]
    if load == "cload":
        L += ["*CLOAD"] + ["%d, 1, %g" % (n, 100.0 * 0.5 * w) for n, w in right]
    elif load == "pressure":
        L += ["*DLOAD", "1, P2, -100."]
    L += ["*NODE PRINT, NSET=NALL", "U", "*END STEP"]
    return "\n".join(L) + "\n"


def analytic_ux(et):
    E, nu, Lx, sig = 210000.0, 0.3, 2.0, 100.0
    if et.startswith("CPS"):
        return sig / E * Lx
    return sig * (1 - nu * nu) / E * Lx


@pytest.mark.parametrize("et", ["CPS4", "CPS4R", "CPS8", "CPS8R", "CPE4", "CPE4R", "CPE8", "CPE8R"])
@pytest.mark.parametrize("load", ["cload", "pressure"])
def test_uniaxial_tension_matches_analytical(tmp_path, et, load):
    name = et.lower() + "_" + load
    r, out = cli_text(tmp_path, quad_deck(et, load), name)
    assert r.returncode == 0, r.stdout
    u = read_u(out, name)
    exp = analytic_ux(et)
    for n in ((2, 3, 6) if et[3] == "8" else (2, 3)):
        assert abs(u[n][0] - exp) <= 1e-6 * exp, (et, load, n, u[n], exp)
    assert list(out.glob("*plane2d.vtu"))
    assert (out / "run_manifest.json").is_file()


def test_omitted_coordinates_are_zero(tmp_path):
    txt = quad_deck("CPS4").replace("1, 0, 0, 0.", "1", 1)
    r, out = cli_text(tmp_path, txt, "omit")
    assert r.returncode == 0, r.stdout
    u = read_u(out, "omit")
    assert abs(u[2][0] - analytic_ux("CPS4")) < 1e-9


def _refused(r, out, *parts):
    assert r.returncode == 2, r.stdout
    for p in parts:
        assert p in r.stdout, r.stdout
    st = json.loads((out / "run_status.json").read_text())
    assert st["solver_run"] is False
    assert not list(out.rglob("*.vtu"))


def test_cax_now_implemented_in_phase11c(tmp_path):
    # CAX deixou de ser recusado na Fase 11c (testes em tests/test_phase11c_cax.py).
    r, out = cli_text(tmp_path, quad_deck("CPS4").replace("TYPE=CPS4", "TYPE=CAX4"), "cax")
    assert r.returncode == 0, r.stdout


def test_refuse_nlgeom(tmp_path):
    r, out = cli_text(tmp_path, quad_deck("CPE4", nlgeom=", NLGEOM"), "nl")
    _refused(r, out, "NLGEOM")


def test_refuse_frequency(tmp_path):
    txt = quad_deck("CPS4").replace("*STATIC", "*FREQUENCY\n3")
    r, out = cli_text(tmp_path, txt, "fr")
    _refused(r, out, "frequency")


def test_refuse_dof3(tmp_path):
    r, out = cli_text(tmp_path, quad_deck("CPS4").replace("1, 2, 2", "1, 3, 3"), "dof3")
    _refused(r, out, "DOFs 1 e 2")


def test_refuse_contact(tmp_path):
    txt = quad_deck("CPS8R").replace("*STEP", "*CONTACT PAIR, INTERACTION=I1\nA, B\n*STEP", 1)
    r, out = cli_text(tmp_path, txt, "ct")
    _refused(r, out, "CONTACT PAIR")


def test_refuse_mixed_plane_and_solid(tmp_path):
    txt = quad_deck("CPS4").replace("*MATERIAL", "*ELEMENT, TYPE=C3D8, ELSET=E3\n9, 1, 2, 3, 4, 1, 2, 3, 4\n*MATERIAL", 1)
    r, out = cli_text(tmp_path, txt, "mix")
    _refused(r, out, "mistura")


def _load_plane2d_synth():
    import importlib.util
    spec = importlib.util.spec_from_file_location("plane2d_synth", ROOT / "tests" / "plane2d_synth.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Malha 4 x 2 corrigida: somente os 37 nos usados pelos 8 elementos de serendipidade.
# Comparacao com CCX 2.23 no mesmo deck. D9: 5% entre a formulacao 2D nativa e o CCX expandido.
@pytest.mark.parametrize("et", ["CPS8", "CPS8R", "CPE8", "CPE8R"])
@pytest.mark.parametrize("load", ["trac", "press", "grav"])
def test_q8_mesh_analytical_and_ccx(tmp_path, et, load):
    name = et.lower() + "_" + load
    txt, nodes, els = _load_plane2d_synth().serendipity_deck(
        et, 4, 2, grav=load == "grav", pressure=load == "press")
    used = {n for c in els for n in c}
    declared = set()
    for ln in txt.splitlines()[1:]:
        if ln.startswith("*"):
            break
        declared.add(int(ln.split(",")[0]))
    assert declared == used == set(nodes)
    assert len(nodes) == 37 and len(els) == 8

    if load == "trac":
        forces = txt.split("*CLOAD\n", 1)[1].split("*NODE PRINT", 1)[0]
        total = sum(float(ln.split(",")[2]) for ln in forces.splitlines())
        assert total == pytest.approx(100.0 * 0.5 * 4.0, rel=1e-10)
    r, out = cli_text(tmp_path, txt, name)
    assert r.returncode == 0, r.stdout
    assert list(out.glob("*plane2d.vtu")), "VTU ausente"
    man = json.loads((out / "run_manifest.json").read_text())
    assert man["status"] == "ok"
    got = read_u(out, name)
    ref = read_ref(FIX / "q8" / (name + ".dat.ref"))
    assert set(got) == set(ref) == set(nodes)

    if load != "grav":
        E, nu, sig = 210000.0, 0.3, 100.0
        if et.startswith("CPS"):
            exx, eyy = sig / E, -nu * sig / E
        else:
            exx = sig * (1 - nu * nu) / E
            eyy = -nu * (1 + nu) * sig / E
        exact = {n: (exx * x, eyy * y) for n, (x, y) in nodes.items()}
        assert rel_err(got, exact) <= 1e-6, (name, rel_err(got, exact))
        # O .dat do CCX imprime 6 casas decimais em notacao cientifica.
        assert rel_err(ref, exact) <= 0.05, (name, "CCX", rel_err(ref, exact))

    err = rel_err(got, ref)
    print("Q8 %s erro CCX=%.8g" % (name, err))
    assert err <= 0.05, (name, err)
