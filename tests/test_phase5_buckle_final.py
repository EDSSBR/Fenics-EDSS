"""Fase 5: ajustes finais do *BUCKLE apos a reconferencia do Luiz."""
import contextlib
import io
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from fc_eigen import BuckleSolverError
from run_from_inp import run_from_inp

FIX = os.path.join(ROOT, "tests", "fixtures", "f5")


def _ccx(name):
    values = []
    with open(os.path.join(FIX, name + ".ccx.dat"), encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) == 2 and parts[0].isdigit():
                values.append(float(parts[1]))
    return values


def _read(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


class TestPhase5BuckleFinal(unittest.TestCase):
    def _run(self, inp):
        with tempfile.TemporaryDirectory() as tmp:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                run_from_inp(inp, output_dir=tmp)
            return _read(os.path.join(tmp, "run_manifest.json")), buf.getvalue(), sorted(os.listdir(tmp))

    def test_coluna_fina_C3D20R_h3_euler_e_ccx_p100(self):
        # Coluna engastada-livre 200 x 10 x 3 mm. A fixtura e copia do deck do Luiz.
        man, _, _ = self._run(os.path.join(FIX, "coluna_fina_C3D20R_h3.inp"))
        man100, _, _ = self._run(os.path.join(FIX, "coluna_fina_C3D20R_h3_P100.inp"))
        got = man["steps"][0]["buckling_factors"]
        got100 = man100["steps"][0]["buckling_factors"]
        self.assertEqual(len(got), 4)
        self.assertEqual(len(got100), 4)

        # Erro medido contra Euler: 0,746%. Limite de 1% cobre a discretizacao
        # (8 elementos no comprimento) e fica dentro dos 5% de D9 para solucao analitica.
        for load, factors in ((1000.0, got), (100.0, got100)):
            euler = math.pi ** 2 * 210000.0 * (10.0 * 3.0 ** 3 / 12.0) / (4.0 * 200.0 ** 2) / load
            self.assertLess(abs(factors[0] - euler) / euler, 0.01)

        # O CCX imprime 7 algarismos significativos (arredondamento <= 5e-7 relativo).
        # Erros medidos < 2e-7; 1e-6 = margem sobre a precisao de impressao.
        ccx100 = _ccx("coluna_fina_C3D20R_h3_P100")
        self.assertEqual(len(ccx100), 4)
        for a, b, c in zip(got, got100, ccx100):
            self.assertLess(abs(b - c) / c, 1e-6)
            self.assertLess(abs(a * 10.0 - c) / c, 1e-6)

        # Divergencia conhecida: com P=1000 N o CCX perde o primeiro modo
        # (shift sigma=1) e lista a partir do segundo.
        ccx1000 = _ccx("coluna_fina_C3D20R_h3")
        self.assertEqual(len(ccx1000), 4)
        self.assertLess(got[0], 0.5)
        for i in range(3):
            self.assertLess(abs(got[i + 1] - ccx1000[i]) / ccx1000[i], 1e-6)
        self.assertNotAlmostEqual(ccx1000[0], got[0], places=2)

    def test_fatores_negativos_separados_dos_modos_positivos(self):
        with open(os.path.join(FIX, "coluna_fina_C3D20R_h3.inp"), encoding="utf-8") as f:
            deck = f.read()
        head, tail = deck.split("*CLOAD\n")
        loads, rest = tail.split("*NODE FILE")
        # Carga transversal: espectro aproximadamente simetrico (+ e -).
        lateral = "".join("{0}, 2, 10\n".format(line.split(",")[0]) for line in loads.strip().splitlines())
        with tempfile.TemporaryDirectory() as tmp:
            inp = os.path.join(tmp, "lateral.inp")
            with open(inp, "w", encoding="utf-8") as f:
                f.write(head + "*CLOAD\n" + lateral + "*NODE FILE" + rest)
            man, log, files = self._run(inp)
        step = man["steps"][0]
        pos = step["buckling_factors"]
        neg = step["negative_buckling_factors"]
        self.assertEqual(len(pos), 4)
        self.assertTrue(all(x > 0 for x in pos))
        self.assertEqual(pos, sorted(pos))
        self.assertEqual([m["mode"] for m in step["modes"]], [1, 2, 3, 4])
        self.assertEqual([m["buckling_factor"] for m in step["modes"]], pos)
        self.assertGreater(len(neg), 0)
        self.assertTrue(all(x < 0 for x in neg))
        self.assertEqual(neg, sorted(neg, reverse=True))
        # Simetria aproximada da coluna sob flexao: cada negativo corresponde a um positivo.
        for p, n in zip(pos, neg):
            self.assertLess(abs(p + n) / p, 1e-5)
        self.assertIn("AVISO [F5 *BUCKLE]", log)
        self.assertTrue(any("negativos" in w for w in man["warnings"]))

    def test_somente_fatores_negativos_falha_com_manifesto(self):
        with open(os.path.join(FIX, "coluna_fina_C3D20R_h3.inp"), encoding="utf-8") as f:
            deck = f.read().replace(", 1, -47.61904762", ", 1, 47.61904762")
        with tempfile.TemporaryDirectory() as tmp:
            inp = os.path.join(tmp, "tracao.inp")
            out = os.path.join(tmp, "out")
            with open(inp, "w", encoding="utf-8") as f:
                f.write(deck)
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(BuckleSolverError):
                    run_from_inp(inp, output_dir=out)
            man = _read(os.path.join(out, "run_manifest.json"))
        self.assertEqual(man["status"], "failed")
        self.assertEqual(man["steps"][0]["buckling_factors"], [])
        self.assertEqual(len(man["steps"][0]["negative_buckling_factors"]) > 0, True)
        self.assertIn("fallback_used", man)
        self.assertIn("solver_attempts", man)

    def test_falha_do_eigensolver_grava_manifesto_exit_2(self):
        inp = os.path.join(FIX, "buckle_c3d20r_1x1.inp")
        with tempfile.TemporaryDirectory() as tmp:
            # Manifesto antigo de sucesso nao pode sobrar como resultado desta run.
            with open(os.path.join(tmp, "run_manifest.json"), "w", encoding="utf-8") as f:
                json.dump({"status": "ok", "run_id": "antigo"}, f)
            proc = subprocess.run(
                [sys.executable, os.path.join(ROOT, "src", "run_from_inp.py"), inp, "--output-dir", tmp],
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"),
            )
            self.assertEqual(proc.returncode, 2, proc.stdout)
            man = _read(os.path.join(tmp, "run_manifest.json"))
            status = _read(os.path.join(tmp, "run_status.json"))
        self.assertIn("fallback para GHIEP+SINVERT", proc.stdout)
        self.assertEqual(status["status"], "failed")
        self.assertEqual(man["status"], "failed")
        self.assertEqual(man["run_id"], status["run_id"])
        self.assertNotEqual(man["run_id"], "antigo")
        self.assertIs(man["fallback_used"], True)
        self.assertEqual(len(man["solver_attempts"]), 2)
        self.assertEqual(man["steps"][0]["solver"], man["solver"])
        self.assertIs(man["solver"]["ok"], False)
        self.assertEqual(man["steps"][0]["buckling_factors"], [])
        self.assertEqual(man["artifacts"], [])


if __name__ == "__main__":
    unittest.main()

