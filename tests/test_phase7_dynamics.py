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
