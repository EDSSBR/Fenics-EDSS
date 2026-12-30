"""F4.1: tensoes e deformacoes no sistema local da *ORIENTATION."""
from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from inp_parser import parse_inp

FIX = ROOT / "tests" / "fixtures" / "f41"
PRINT = "*EL PRINT, ELSET=EALL\nS, E\n"
VOIGT = ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))


def _deck(kind="ring"):
    return (FIX / (kind + ".inp")).read_text(encoding="utf-8")


def _run(base, name, text):
    d = base / name
    d.mkdir(parents=True, exist_ok=True)
    p = d / "ring.inp"
    p.write_text(text, encoding="utf-8")
    out = d / "out"
    r = subprocess.run([sys.executable, str(ROOT / "src" / "run_from_inp.py"), str(p),
                        "--solver", "lu", "--output-dir", str(out)],
                       capture_output=True, text=True)
    return r, out, p


def _elprint(out, step=1):
    rows, suffixes = {}, {}
    mode = None
    for line in (out / ("ring_%d_elprint.dat" % step)).read_text().splitlines():
        s = line.strip()
        if s.startswith("stresses (elem"):
            mode = "S"
            continue
        if s.startswith("strains (elem"):
            mode = "E"
            continue
        p = s.split()
        if mode and len(p) >= 8:
            key = (mode, int(p[0]), int(p[1]))
            rows[key] = np.array([float(x) for x in p[2:8]])
            suffixes[key] = p[8] if len(p) > 8 else ""
    return rows, suffixes


def _vtu(out, step=1):
    fields = {}
    cells = {}
    for path in sorted(out.glob("ring_%d_cell_p0_*.vtu" % step)):
        root = ET.parse(path).getroot()
        cd = root.find(".//CellData")
        pts = np.fromstring(root.find("./UnstructuredGrid/Piece/Points/DataArray").text or "", sep=" ").reshape(-1, 3)
        conn = None
        for a in root.findall("./UnstructuredGrid/Piece/Cells/DataArray"):
            if a.get("Name") == "connectivity":
                conn = np.fromstring(a.text or "", sep=" ", dtype=int)
        for a in cd.findall("DataArray"):
            if a.get("NumberOfComponents") == "9":
                fields[a.get("Name")] = np.fromstring(a.text or "", sep=" ").reshape(-1, 3, 3)
                if conn is not None and len(conn):
                    cells = {tuple(np.round(c, 6)): i for i, c in
                             enumerate(pts[conn.reshape(len(fields[a.get("Name")]), -1)].mean(axis=1))}
    return fields, cells


def _element_cells(deck, cells):
    model = parse_inp(str(deck))
    result = {}
    for eid, el in model.elements.items():
        ids = getattr(el, "nodes", None)
        if ids is None:
            ids = el.connectivity
        center = np.mean([[model.nodes[n].x, model.nodes[n].y, model.nodes[n].z] for n in ids], axis=0)
        hit = [i for k, i in cells.items() if np.linalg.norm(np.array(k) - center) < 1e-4]
        assert len(hit) == 1, (eid, center, hit)
        result[int(eid)] = hit[0]
    return result


@pytest.fixture(scope="module")
def ring_runs(tmp_path_factory):
    base = tmp_path_factory.mktemp("f41")
    runs = {}
    requests = {
        "default": "",
        "local": "*EL PRINT, ELSET=EALL, GLOBAL=NO\nS, E\n",
        "global": "*EL PRINT, ELSET=EALL, GLOBAL=YES\nS, E\n",
    }
    for name, req in requests.items():
        r, out, p = _run(base, name, _deck().replace(PRINT, req))
        assert r.returncode == 0, r.stdout + r.stderr
        runs[name] = (out, p)
    return runs


def _array(rows, mode):
    return np.array([rows[(mode, e, j)] for e in range(1, 13) for j in range(1, 9)])


@pytest.mark.parametrize("name", ["default", "local", "global"])
def test_anel_pontos_integracao_contra_ccx(ring_runs, name):
    out, _ = ring_runs[name]
    rows, suffixes = _elprint(out)
    ref = json.loads((FIX / ("ccx_global.json" if name == "global" else "ccx_local.json")).read_text())
    assert len(rows) == 192
    for mode in ("S", "E"):
        a = np.array(ref[mode])
        b = _array(rows, mode)
        err = np.abs(a - b).max(axis=0) / np.abs(a).max()
        assert err.max() <= 1e-5, (name, mode, err)
    assert set(suffixes.values()) == ({""} if name == "global" else {"CYL"})


def test_vtu_local_independe_de_global(ring_runs):
    values = {}
    for name, (out, p) in ring_runs.items():
        fields, cells = _vtu(out)
        assert {"cauchy_stress", "cauchy_stress_local", "strain", "strain_local"} <= set(fields)
        values[name] = fields
        mapping = _element_cells(p, cells)
        rows, _ = _elprint(ring_runs["local"][0])
        glob = json.loads((FIX / "ccx_global.json").read_text())
        for mode, local_name, global_name in (("S", "cauchy_stress_local", "cauchy_stress"),
                                              ("E", "strain_local", "strain")):
            scale = max(abs(x) for row in glob[mode] for x in row)
            for eid in range(1, 13):
                c = mapping[eid]
                loc = np.mean([rows[(mode, eid, j)] for j in range(1, 9)], axis=0)
                g = np.mean(glob[mode][(eid - 1) * 8:eid * 8], axis=0)
                for k, (i, j) in enumerate(VOIGT):
                    assert abs(fields[local_name][c, i, j] - loc[k]) <= 1e-5 * scale
                    assert abs(fields[global_name][c, i, j] - g[k]) <= 1e-5 * scale


def test_elemento_sem_orientation_continua_global(tmp_path):
    text = _deck("rot30")
    text = text.replace("*SOLID SECTION, ELSET=EALL, MATERIAL=ORT, ORIENTATION=CYL",
                        "*ELSET, ELSET=EOUT\n2, 4, 6, 8, 10, 12\n"
                        "*SOLID SECTION, ELSET=EIN, MATERIAL=ORT, ORIENTATION=CYL\n"
                        "*SOLID SECTION, ELSET=EOUT, MATERIAL=ORT")
    r, out, p = _run(tmp_path, "mixed", text)
    assert r.returncode == 0, r.stdout + r.stderr
    fields, cells = _vtu(out)
    mapping = _element_cells(p, cells)
    _, suffixes = _elprint(out)
    for eid, c in mapping.items():
        if eid % 2 == 0:
            np.testing.assert_allclose(fields["cauchy_stress_local"][c], fields["cauchy_stress"][c],
                                       rtol=1e-10, atol=1e-9)
            np.testing.assert_allclose(fields["strain_local"][c], fields["strain"][c],
                                       rtol=1e-10, atol=1e-12)
            assert suffixes[("S", eid, 1)] == ""
        else:
            assert suffixes[("S", eid, 1)] == "CYL"
    assert np.max(np.abs(fields["cauchy_stress_local"][mapping[3]] -
                         fields["cauchy_stress"][mapping[3]])) > 1.0


def test_modelo_sem_orientation_mantem_saida_anterior(tmp_path):
    r, out, _ = _run(tmp_path, "none", _deck().replace(", ORIENTATION=CYL", ""))
    assert r.returncode == 0, r.stdout + r.stderr
    fields, _ = _vtu(out)
    assert set(fields) == {"cauchy_stress", "strain"}
    assert not list(out.glob("*_elprint.dat"))


@pytest.mark.parametrize("param,expected", [("", ""), (", GLOBAL=YES", ""), (", GLOBAL=NO", "CYL")])
def test_el_file_global(tmp_path, param, expected):
    # Como no CCX 2.23, o padrao de *EL FILE e global; *EL PRINT tem padrao local.
    text = _deck().replace(PRINT, "*EL FILE" + param + "\nS, E\n")
    r, out, _ = _run(tmp_path, "file", text)
    assert r.returncode == 0, r.stdout + r.stderr
    _, suffixes = _elprint(out)
    assert set(suffixes.values()) == {expected}
    fields, _ = _vtu(out)
    assert "cauchy_stress_local" in fields


@pytest.mark.parametrize("card", ["*EL PRINT, ELSET=EALL", "*EL FILE"])
@pytest.mark.parametrize("value", ["FOO", ""])
def test_global_invalido_recusado_antes_do_solve(tmp_path, card, value):
    text = _deck().replace(PRINT, card + ", GLOBAL=" + value + "\nS, E\n")
    r, out, _ = _run(tmp_path, "bad", text)
    assert r.returncode == 2, r.stdout + r.stderr
    assert "GLOBAL" in r.stdout + r.stderr


def test_global_por_passo(tmp_path):
    text = _deck()
    text += ("*STEP\n*STATIC\n*EL PRINT, ELSET=EALL, GLOBAL=YES\nS, E\n*END STEP\n"
             "*STEP\n*STATIC\n*END STEP\n"
             "*STEP\n*STATIC\n*EL PRINT, ELSET=EALL, GLOBAL=NO\nS, E\n*END STEP\n")
    r, out, _ = _run(tmp_path, "steps", text)
    assert r.returncode == 0, r.stdout + r.stderr
    for step, expected in ((1, "CYL"), (2, ""), (3, ""), (4, "CYL")):
        _, suffixes = _elprint(out, step)
        assert set(suffixes.values()) == {expected}, step
        fields, _ = _vtu(out, step)
        assert "cauchy_stress_local" in fields
