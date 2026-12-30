"""Fase 6: regressao das correcoes pedidas pelo Luiz na revisao da F6 (ec9be63).

Referencias: CalculiX 2.23 (tests/fixtures/f6_luiz/*.ccx.json, valores nodais do .dat).
Nos casos k(T) a referencia CCX foi rodada com *CONTROLS, PARAMETERS=FIELD, 1e-8,
porque com a tolerancia padrao o CCX para com correcao de temperatura de ~0,1 %
(erro aparente de 0,007 a 0,037 K).

Tolerancias (absolutas), justificadas pelo erro medido apos a correcao:
- deslocamento com gradiente termico: erro medido <= 1,7e-8 mm; tolerancia 1e-6 mm.
- temperatura (transiente, k(T), nome com ponto): erro medido <= 5e-6 K; tolerancia 1e-4 K.
"""

from __future__ import annotations

import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "f6_luiz"

TOL_U = 1e-6
TOL_T = 1e-4


def _run(tmp_path, name):
    src = FIX / (name + ".inp")
    p = tmp_path / (name + ".inp")
    p.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "out"
    res = subprocess.run([sys.executable, str(ROOT / "src" / "run_from_inp.py"), str(p),
                          "--output-dir", str(out)], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr
    return out


def _inp_nodes(path):
    nodes = {}
    mode = False
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("*"):
            mode = s.upper().startswith("*NODE") and not s.upper().startswith("*NODE PRINT") \
                and not s.upper().startswith("*NODE FILE") and not s.upper().startswith("*NODE OUTPUT")
            continue
        if mode and s:
            q = [x.strip() for x in s.split(",")]
            nodes[int(q[0])] = np.array([float(v) for v in q[1:4]])
    return nodes


def _read_vtu(path, field):
    root = ET.parse(path).getroot()
    pts = np.fromstring(root.find(".//Piece/Points/DataArray").text, sep=" ").reshape(-1, 3)
    for da in root.findall(".//Piece/PointData/DataArray"):
        if da.attrib.get("Name") == field:
            nc = int(da.attrib.get("NumberOfComponents", "1"))
            arr = np.fromstring(da.text, sep=" ")
            return pts, (arr.reshape(-1, nc) if nc > 1 else arr)
    raise AssertionError("campo {0} ausente em {1}".format(field, path))


def _point_vtu(out, suffix_exclude=("_cell", "_rfl", "_RF")):
    vs = [v for v in sorted(out.glob("*.vtu")) if not any(s in v.name for s in suffix_exclude)]
    assert len(vs) == 1, [v.name for v in out.glob("*.vtu")]
    return vs[0]


def _max_diff(out, name, field, vtu=None):
    ref = json.loads((FIX / (name.replace(".", "_") + ".ccx.json")).read_text(encoding="utf-8"))
    nodes = _inp_nodes(FIX / (name + ".inp"))
    pts, arr = _read_vtu(vtu or _point_vtu(out), field)
    worst = 0.0
    for nid, vals in ref["valores"].items():
        xyz = nodes[int(nid)]
        j = int(np.argmin(np.sum((pts - xyz) ** 2, axis=1)))
        assert np.sum((pts[j] - xyz) ** 2) < 1e-12, nid
        fv = np.atleast_1d(arr[j])
        cv = np.asarray(vals, dtype=float)
        worst = max(worst, float(np.max(np.abs(fv[: len(cv)] - cv))))
    return worst


def _max_diff_dir(tmp_path, name, field):
    d = tmp_path / name
    d.mkdir()
    return _max_diff(_run(d, name), name, field)


@pytest.mark.parametrize("name", ["iso_grad", "ortho_grad"])
def test_deformacao_termica_c3d8_com_gradiente(tmp_path, name):
    """CCX e_c3d.f: C3D8 usa a media das temperaturas nodais do elemento."""
    assert _max_diff_dir(tmp_path, name, "displacement") < TOL_U


@pytest.mark.parametrize("name", ["trans_c3d4", "trans_c3d8", "trans_c3d10", "trans_c3d20"])
def test_transiente_com_salto(tmp_path, name):
    """Temperatura anterior prescrita nos nos com *BOUNDARY dof 11 e capacidade C3D4 com 1 ponto."""
    error = _max_diff_dir(tmp_path, name, "temperature")
    print(f"F6 {name}: erro maximo = {error:.6e} K")
    assert error < TOL_T


@pytest.mark.parametrize("name", ["steady_c3d8_kconst", "steady_c3d8_kT_plain"])
def test_condutividade_dependente_da_temperatura_c3d8(tmp_path, name):
    """CCX resultstherm.f: k(T) do C3D8 avaliado na media das temperaturas nodais do elemento."""
    assert _max_diff_dir(tmp_path, name, "temperature") < TOL_T


def test_nome_de_job_com_ponto(tmp_path):
    """cp_0.5 nao pode truncar em cp_0.vtu nem deixar o RFL sobrescrever a temperatura."""
    out = _run(tmp_path, "cp_0.5")
    names = sorted(v.name for v in out.glob("*.vtu"))
    assert "cp_0.vtu" not in names, names
    assert "cp_0_5_1_p0_000000.vtu" in names, names
    assert "cp_0_5_1_rfl_p0_000000.vtu" in names, names
    vtu = out / "cp_0_5_1_p0_000000.vtu"
    _read_vtu(vtu, "temperature")
    assert _max_diff(out, "cp_0.5", "temperature", vtu=vtu) < TOL_T


@pytest.mark.parametrize("name", ["cp_0.5", "cp_0_5"])
def test_aviso_nome_de_job_sanitizado(tmp_path, name):
    """Aviso apenas quando a sanitizacao altera o nome do job."""
    p = tmp_path / (name + ".inp")
    p.write_text((FIX / "cp_0.5.inp").read_text(encoding="utf-8"), encoding="utf-8")
    out = tmp_path / "out"
    res = subprocess.run([sys.executable, str(ROOT / "src" / "run_from_inp.py"), str(p),
                          "--output-dir", str(out)], capture_output=True, text=True)
    log = res.stdout + res.stderr
    assert res.returncode == 0, log
    avisos = [line for line in log.splitlines() if "nome do job sanitizado" in line]
    if name == "cp_0.5":
        assert len(avisos) == 1, log
        assert avisos[0].startswith("AVISO:")
        assert "cp_0.5 -> cp_0_5" in avisos[0]
    else:
        assert not avisos, log
    assert (out / "cp_0_5_1_p0_000000.vtu").is_file()
