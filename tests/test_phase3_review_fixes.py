"""Revisao da Fase 3: C3D6 com a integracao de 2 pontos do CalculiX 2.23."""
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))
FIX = ROOT / "tests" / "fixtures" / "c3d6"


def _run(inp, out):
    return subprocess.run([sys.executable, str(SRC / "run_from_inp.py"), str(inp), "--output-dir", str(out)],
                          capture_output=True, text=True, timeout=120)


def _status(out):
    return json.loads((out / "run_status.json").read_text())


@pytest.mark.parametrize("name,expected_max", [
    ("wedge_dist", 5.482811e-06),
    ("c3d6", 5.230933526e-06),
])
def test_c3d6_contra_ccx223(tmp_path, name, expected_max):
    """wedge_dist: copia do 0028 com nos 3, 8 e 11 deslocados (deck do Luiz)."""
    from inp_parser import parse_inp
    inp = FIX / (name + ".inp")
    out = tmp_path / "out"
    res = _run(inp, out)
    assert res.returncode == 0, res.stdout + res.stderr
    assert _status(out)["solver_run"] is True

    ccx = {}
    active = False
    for line in (FIX / (name + ".dat.ref")).read_text().splitlines():
        if "displacements (vx,vy,vz)" in line.lower():
            active = True
            continue
        if active:
            parts = line.split()
            if len(parts) == 4:
                ccx[int(parts[0])] = np.array([float(v) for v in parts[1:]])
            elif parts:
                active = False
    model = parse_inp(str(inp))
    assert set(ccx) == set(model.nodes)

    root = ET.parse(out / (name + "_1_p0_000000.vtu")).getroot()
    pts, disp = [], []
    for piece in root.findall(".//Piece"):
        pts.append(np.fromstring(piece.find("./Points/DataArray").text, sep=" ").reshape(-1, 3))
        da = [d for d in piece.findall("./PointData/DataArray") if d.get("Name") == "displacement"][0]
        disp.append(np.fromstring(da.text, sep=" ").reshape(-1, 3))
    pts = np.concatenate(pts)
    disp = np.concatenate(disp)

    diffs = []
    fe = []
    matched = set()
    for nid, uc in ccx.items():
        nd = model.nodes[nid]
        # Arredondamento de coordenadas na gravacao do VTK: usar o ponto mais proximo.
        d2 = np.sum((pts - np.array([nd.x, nd.y, nd.z])) ** 2, axis=1)
        j = int(np.argmin(d2))
        assert j not in matched, nid
        matched.add(j)
        fe.append(disp[j])
        diffs.append(float(np.linalg.norm(disp[j] - uc)))
    ccx_max = max(float(np.linalg.norm(v)) for v in ccx.values())
    fe_max = max(float(np.linalg.norm(v)) for v in fe)
    rel = max(diffs) / ccx_max
    print("{0}: CCX |U|max={1:.9e} Fenics |U|max={2:.9e} max dif nodal rel={3:.6e}".format(
        name, ccx_max, fe_max, rel))
    assert abs(ccx_max - expected_max) / expected_max < 1e-6
    # D9: mesma malha, mesma formulacao e mesmas BCs -> 1% no deslocamento.
    assert abs(fe_max - ccx_max) / ccx_max <= 0.01
    assert rel <= 0.01


def test_c3d6_quadratura_ccx():
    import ufl
    from dolfinx import fem
    from inp_parser import parse_inp
    from fc_solids3d import build_wedge6_mesh, wedge6_quadrature_metadata

    md = wedge6_quadrature_metadata()
    assert len(md["quadrature_weights"]) == 2
    ccx = np.array(md["quadrature_points"], copy=True)
    ccx[:, 2] = 2.0 * ccx[:, 2] - 1.0
    np.testing.assert_allclose(ccx, [[1 / 3, 1 / 3, -1 / np.sqrt(3)], [1 / 3, 1 / 3, 1 / np.sqrt(3)]],
                               rtol=0, atol=1e-15)
    np.testing.assert_allclose(md["quadrature_weights"], [0.25, 0.25], rtol=0, atol=0)

    domain, _ = build_wedge6_mesh(parse_inp(str(FIX / "wedge_dist.inp")))
    from run_from_inp import element_dx
    x = ufl.SpatialCoordinate(domain)
    vol = fem.assemble_scalar(fem.form(fem.Constant(domain, 1.0) * element_dx(domain, "C3D6")))
    default = fem.assemble_scalar(fem.form(
        fem.Constant(domain, 1.0) * ufl.dx(domain=domain, metadata={"quadrature_degree": 3})))
    assert abs(vol - default) < 1e-12
    # Verificacao independente: soma exata nos 2 pontos do CCX para f = x^2.
    model = parse_inp(str(FIX / "wedge_dist.inp"))
    expected = 0.0
    for el in model.elements.values():
        xl = np.array([[model.nodes[k].x, model.nodes[k].y, model.nodes[k].z] for k in el.nodes])
        for i in range(2):
            xi, et, ze = ccx[i]
            a = 1.0 - xi - et
            sh = np.array([
                0.5 * a * (1 - ze), 0.5 * xi * (1 - ze), 0.5 * et * (1 - ze),
                0.5 * a * (1 + ze), 0.5 * xi * (1 + ze), 0.5 * et * (1 + ze)])
            d = np.array([
                [-0.5 * (1 - ze), 0.5 * (1 - ze), 0, -0.5 * (1 + ze), 0.5 * (1 + ze), 0],
                [-0.5 * (1 - ze), 0, 0.5 * (1 - ze), -0.5 * (1 + ze), 0, 0.5 * (1 + ze)],
                [-0.5 * a, -0.5 * xi, -0.5 * et, 0.5 * a, 0.5 * xi, 0.5 * et]])
            expected += 0.5 * (sh @ xl)[0] ** 2 * np.linalg.det(d @ xl)
    a_val = fem.assemble_scalar(fem.form(x[0] ** 2 * element_dx(domain, "C3D6")))
    previous = fem.assemble_scalar(fem.form(
        x[0] ** 2 * ufl.dx(domain=domain, metadata={"quadrature_degree": 2})))
    assert abs(a_val - expected) < 1e-12
    assert abs(previous - a_val) > 1e-6


def test_c3d15_recusado_antes_do_despacho(tmp_path):
    import run_from_inp
    from inp_parser import parse_inp
    from inp_capabilities import InpNotImplementedError
    import fc_solids3d

    # Um unico prisma C3D15: a recusa deve citar linha, carta e tipo.
    deck = "\n".join([
        "*NODE",
        *["{0}, {1}, {2}, {3}".format(i + 1, *p) for i, p in enumerate([
            (0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1), (1, 0, 1), (0, 1, 1),
            (0.5, 0, 0), (0.5, 0.5, 0), (0, 0.5, 0), (0.5, 0, 1), (0.5, 0.5, 1), (0, 0.5, 1),
            (0, 0, 0.5), (1, 0, 0.5), (0, 1, 0.5)])],
        "*ELEMENT, TYPE=C3D15, ELSET=EALL",
        "1, " + ", ".join(str(i) for i in range(1, 16)),
        "*MATERIAL, NAME=MAT", "*ELASTIC", "210000., 0.3",
        "*SOLID SECTION, ELSET=EALL, MATERIAL=MAT",
        "*BOUNDARY", "1, 1, 3",
        "*STEP", "*STATIC", "*CLOAD", "4, 1, 10.", "*END STEP", ""])
    p = tmp_path / "c15.inp"
    p.write_text(deck)
    model = parse_inp(str(p))
    with pytest.raises(InpNotImplementedError, match="C3D15 nao implementado"):
        run_from_inp.build_mesh_dispatch(model)
    with pytest.raises(InpNotImplementedError, match="C3D15 nao implementado"):
        run_from_inp.StaticContext(model)
    assert not hasattr(fc_solids3d, "build_wedge15_mesh")
    assert not hasattr(fc_solids3d, "wedge15_displacement_element")
    assert "C3D15" not in run_from_inp.CCX_QUADRATURE_DEGREE

    out = tmp_path / "out"
    res = _run(p, out)
    msg = res.stdout + res.stderr
    assert res.returncode == 2, msg
    assert "C3D15" in msg
    assert _status(out)["status"] == "failed"
    assert _status(out)["solver_run"] is False


def test_solver_run_falso_sem_condicoes_de_contorno(tmp_path):
    """Sistema sem condicoes de contorno e recusado antes de entrar no solver."""
    txt = (FIX / "c3d6.inp").read_text()
    # Remove todas as condicoes de contorno -> recusa antes do solver.
    lines = txt.splitlines()
    kept = []
    skip = False
    for ln in lines:
        if ln.upper().startswith("*BOUNDARY"):
            skip = True
            continue
        if ln.startswith("*") and not ln.startswith("**"):
            skip = False
        if not skip:
            kept.append(ln)
    p = tmp_path / "sem_bc.inp"
    p.write_text("\n".join(kept) + "\n")
    out = tmp_path / "out"
    res = _run(p, out)
    assert res.returncode != 0
    st = _status(out)
    assert st["status"] == "failed"
    assert st["solver_run"] is False, res.stdout + res.stderr
