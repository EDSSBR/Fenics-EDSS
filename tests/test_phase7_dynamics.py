"""Fase 7: regressao da dinamica contra valores do CalculiX 2.23."""
import csv
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FIX = ROOT / "tests" / "fixtures" / "f7"
CASES = json.loads((FIX / "cases.json").read_text(encoding="utf-8"))

# Erro interno de regressao (D9), independente dos criterios de 1%, 2% e 5%.
# Os erros medidos contra o CCX 2.23 vao de ~1e-10 a 2,2e-7 e sao dominados
# pelo arredondamento da impressao do .dat/.frd do CCX (7 ou 6 algarismos).
# 1e-6 fica acima do maior erro medido, com margem, e 10.000 vezes abaixo de 1%.
TOL = 1.0e-6
U_COUNTS = {
    "0042_dyncube": 3, "0042_transform": 3, "0045_rayleigh": 10,
    "0043_modal": 40, "0043_rayleigh": 40,
    "0043_zeta": 40, "0043_amplitude": 40,
    "harmonica": 11, "harmonica_zeta": 11,
}


@pytest.mark.parametrize("name", list(U_COUNTS))
def test_dinamica_contra_ccx(name, tmp_path):
    case = CASES[name]
    out = tmp_path / "out"
    r = subprocess.run(
        [sys.executable, str(ROOT / "src" / "run_from_inp.py"),
         str(FIX / (name + ".inp")), "--output-dir", str(out)],
        capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    status = json.loads((out / "run_status.json").read_text())
    assert status["status"] == "ok", status
    suffix = "ssd_history" if case["harmonica"] else "dyn_history"
    histories = list(out.glob("*_" + suffix + ".csv"))
    assert len(histories) == 1, histories
    with open(histories[0], newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        fe = [list(map(float, row)) for row in reader]
    with open(FIX / (name + "_ccx.csv"), newline="") as f:
        ref = [list(map(float, row)) for row in list(csv.reader(f))[1:]]
    assert len(ref) == U_COUNTS[name]

    node = case["no"]
    if case["harmonica"]:
        cols = [f"U1_{node}_re", f"U1_{node}_im"]
    elif name in ("0042_dyncube", "0042_transform"):
        cols = [f"U{k}_{node}" for k in (1, 2, 3)]
    else:
        cols = [f"U1_{node}"]
    indexes = [header.index(c) for c in cols]
    if case["harmonica"]:
        assert len(fe) == len(ref)

    compared = []
    excluded = []
    used = set()
    for row in ref:
        t = row[0]
        # O .dat do CCX imprime tempo/frequencia com 7 algarismos significativos;
        # meio ultimo digito corresponde a no maximo 5e-7 relativo.
        matches = [i for i, x in enumerate(fe)
                   if abs(x[0] - t) <= 5.000001e-7 * abs(t)]
        assert len(matches) == 1, (name, t, matches)
        i = matches[0]
        assert i not in used
        used.add(i)
        values = row[1:]
        if not all(math.isfinite(v) for v in values):
            # Somente a ressonancia exata do harmonico sem amortecimento:
            # o ponto e singular e o CCX imprime NaN.
            excluded.append(t)
            continue
        actual = [fe[i][j] for j in indexes]
        assert all(math.isfinite(v) for v in actual), (name, t, actual)
        compared.extend(zip(actual, values))

    if name == "harmonica":
        assert len(excluded) == 1
        assert excluded[0] == pytest.approx(63711.56, rel=1e-7)
    else:
        assert not excluded
    assert compared
    scale = max(abs(b) for _, b in compared)
    assert scale > 0
    error = max(abs(a - b) for a, b in compared) / scale
    print(f"F7 {name}: erro normalizado = {error:.6e}")
    assert error <= TOL, (name, error, TOL)


# --- Ressalvas do Luiz na validacao da Fase 7 (6dea2ff) ---

def _run(name, tmp_path):
    out = tmp_path / "out"
    r = subprocess.run(
        [sys.executable, str(ROOT / "src" / "run_from_inp.py"),
         str(FIX / (name + ".inp")), "--output-dir", str(out)],
        capture_output=True, text=True,
    )
    return r, out, r.stdout + r.stderr


def _read_csv(path):
    with open(path, newline="") as f:
        reader = csv.reader(f)
        header = next(reader)
        return header, [list(map(float, row)) for row in reader]


def test_modal_dynamic_ignora_damping_do_material(tmp_path):
    # Deck do Luiz: *MODAL DYNAMIC sem *MODAL DAMPING, com *DAMPING Rayleigh no material.
    # O CCX 2.23 ignora esse *DAMPING; antes da correcao o U3 diferia 3,6%.
    r, out, log = _run("md_damping_material", tmp_path)
    assert r.returncode == 0, log
    assert "*DAMPING" in log and "ignorado em *MODAL DYNAMIC" in log, log
    hist = list(out.glob("*_dyn_history.csv"))
    assert len(hist) == 1
    header, fe = _read_csv(hist[0])
    _, ref = _read_csv(FIX / "md_damping_material_ccx.csv")
    assert len(ref) == 160
    col = header.index("U3_13")
    fd = {round(row[0], 10): row[col] for row in fe}
    pairs = [(fd[round(t, 10)], u) for t, u in ref]
    scale = max(abs(u) for _, u in pairs)
    error = max(abs(a - b) for a, b in pairs) / scale
    print(f"F7 md_damping_material: erro normalizado = {error:.6e}")
    assert error <= TOL, error
    manifest = json.loads((out / "run_manifest.json").read_text())
    assert manifest["honored_fields"] == ["U", "V"], manifest["honored_fields"]
    md = [s for s in manifest["steps"] if s["analysis"] == "modal dynamic"]
    assert md and md[0]["honored"] == ["U", "V"]
    assert any(c.startswith("V3_13") for c in header)


def test_ssd_ignora_damping_do_material(tmp_path):
    # *STEADY STATE DYNAMICS sem *MODAL DAMPING, com *DAMPING Rayleigh no material.
    r, out, log = _run("ssd_damping_material", tmp_path)
    assert r.returncode == 0, log
    assert "*DAMPING" in log and "ignorado em *STEADY STATE DYNAMICS" in log, log
    hist = list(out.glob("*_ssd_history.csv"))
    assert len(hist) == 1
    header, fe = _read_csv(hist[0])
    _, ref = _read_csv(FIX / "ssd_damping_material_ccx.csv")
    ir, ii = header.index("U3_13_re"), header.index("U3_13_im")
    assert len(fe) == len(ref)
    compared = []
    singular = 0
    # Sem amortecimento a resposta na ressonancia exata e singular: o Fenics-EDSS
    # grava NaN ou um valor enorme, e o CCX imprime um valor enorme de sinal
    # arbitrario (limitacao conhecida, backlog). Esses pontos ficam fora.
    finite_ref = sorted(max(abs(ur), abs(ui)) for _, ur, ui in ref if math.isfinite(ur))
    typical = finite_ref[len(finite_ref) // 2]
    for row, (f, ur, ui) in zip(fe, ref):
        assert abs(row[0] - f) <= 5.000001e-7 * abs(f)
        if max(abs(ur), abs(ui)) > 1e6 * typical:
            singular += 1
            continue
        if not (math.isfinite(row[ir]) and math.isfinite(row[ii])):
            # Ressonancia exata sem amortecimento: ponto singular (limitacao conhecida).
            singular += 1
            continue
        compared += [(row[ir], ur), (row[ii], ui)]
    assert singular <= 2
    scale = max(abs(b) for _, b in compared)
    error = max(abs(a - b) for a, b in compared) / scale
    print(f"F7 ssd_damping_material: erro normalizado = {error:.6e}, singulares = {singular}")
    assert error <= TOL, error


def test_amplitude_periodic_recusada(tmp_path):
    r, out, log = _run("periodic", tmp_path)
    assert r.returncode == 2, log
    assert "L1: *AMPLITUDE 'SEN', DEFINITION=PERIODIC nao suportado" in log, log
    assert "tempos fora de ordem" not in log


def test_node_print_ener_avisa(tmp_path):
    # O CCX 2.23 avisa ("label not applicable or unknown") e segue; nunca silencioso.
    r, out, log = _run("ener_node_print", tmp_path)
    assert r.returncode == 0, log
    assert "AVISO: L194: campo 'ENER' em *NODE PRINT" in log, log
    manifest = json.loads((out / "run_manifest.json").read_text())
    assert manifest["honored_fields"] == ["U", "V"], manifest["honored_fields"]
