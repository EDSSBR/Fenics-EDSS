"""Testes da Fase 5: analise modal (*FREQUENCY) e flambagem linear (*BUCKLE)."""

import json
import math
import os
import sys
import tempfile
import unittest

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from inp_parser import parse_inp
from inp_capabilities import validate_capabilities
from fc_profile import FCProfileError
from run_from_inp import run_from_inp


def _gen_beam_mesh(nx, ny, nz, L=100.0, b=10.0, h=12.0, etype="C3D8"):
    dx, dy, dz = L / nx, b / ny, h / nz
    nodes = {}
    nid_of = {}
    nid = 1

    def get_node(ix, iy, iz):
        nonlocal nid
        key = (round(ix, 6), round(iy, 6), round(iz, 6))
        if key not in nid_of:
            nid_of[key] = nid
            nodes[nid] = (ix * dx, iy * dy, iz * dz)
            nid += 1
        return nid_of[key]

    def mid(u, v):
        xu, yu, zu = nodes[u]
        xv, yv, zv = nodes[v]
        return get_node((xu + xv) / (2 * dx), (yu + yv) / (2 * dy), (zu + zv) / (2 * dz))

    elems = []
    eid = 1
    for i in range(nx):
        for j in range(ny):
            for k in range(nz):
                n1 = get_node(i, j, k)
                n2 = get_node(i + 1, j, k)
                n3 = get_node(i + 1, j + 1, k)
                n4 = get_node(i, j + 1, k)
                n5 = get_node(i, j, k + 1)
                n6 = get_node(i + 1, j, k + 1)
                n7 = get_node(i + 1, j + 1, k + 1)
                n8 = get_node(i, j + 1, k + 1)
                if etype == "C3D8":
                    elems.append((eid, [n1, n2, n3, n4, n5, n6, n7, n8]))
                    eid += 1
                elif etype == "C3D6":
                    elems.append((eid, [n1, n2, n3, n5, n6, n7]))
                    eid += 1
                    elems.append((eid, [n1, n3, n4, n5, n7, n8]))
                    eid += 1
                elif etype in ("C3D4", "C3D10"):
                    tets = [
                        (n1, n2, n3, n7), (n1, n3, n4, n7), (n1, n4, n8, n7),
                        (n1, n8, n5, n7), (n1, n5, n6, n7), (n1, n6, n2, n7),
                    ]
                    if etype == "C3D4":
                        for t in tets:
                            elems.append((eid, list(t)))
                            eid += 1
                    else:
                        for a, bb, c, d in tets:
                            elems.append((eid, [
                                a, bb, c, d,
                                mid(a, bb), mid(bb, c), mid(c, a),
                                mid(a, d), mid(bb, d), mid(c, d),
                            ]))
                            eid += 1
                elif etype in ("C3D20", "C3D20R"):
                    elems.append((eid, [
                        n1, n2, n3, n4, n5, n6, n7, n8,
                        mid(n1, n2), mid(n2, n3), mid(n3, n4), mid(n4, n1),
                        mid(n5, n6), mid(n6, n7), mid(n7, n8), mid(n8, n5),
                        mid(n1, n5), mid(n2, n6), mid(n3, n7), mid(n4, n8),
                    ]))
                    eid += 1

    fix_nodes = sorted(k for k, (x, _, _) in nodes.items() if abs(x) < 1e-9)
    tip_nodes = sorted(k for k, (x, _, _) in nodes.items() if abs(x - L) < 1e-9)
    lines = ["*NODE, NSET=NALL"]
    for k in sorted(nodes):
        x, y, z = nodes[k]
        lines.append("{0}, {1:.8g}, {2:.8g}, {3:.8g}".format(k, x, y, z))
    lines.append("*ELEMENT, TYPE={0}, ELSET=EALL".format(etype))
    for eid_, conn in elems:
        row = [str(eid_)] + [str(c) for c in conn]
        if len(row) <= 16:
            lines.append(", ".join(row))
        else:
            lines.append(", ".join(row[:16]) + ",")
            lines.append(", ".join(row[16:]))
    lines.append("*NSET, NSET=FIX")
    for idx in range(0, len(fix_nodes), 10):
        lines.append(", ".join(str(x) for x in fix_nodes[idx:idx + 10]))
    lines.append("*NSET, NSET=TIP")
    for idx in range(0, len(tip_nodes), 10):
        lines.append(", ".join(str(x) for x in tip_nodes[idx:idx + 10]))
    return "\n".join(lines), nodes, fix_nodes, tip_nodes


def _run_deck_text(text):
    with tempfile.TemporaryDirectory() as tmp:
        inp = os.path.join(tmp, "job.inp")
        out = os.path.join(tmp, "out")
        with open(inp, "w", encoding="utf-8") as f:
            f.write(text)
        res = run_from_inp(inp, output_dir=out, units="mm-N-MPa-t-s")
        manifest = json.load(open(os.path.join(out, "run_manifest.json"), encoding="utf-8"))
        return res, manifest, os.listdir(out)


class TestPhase5Frequency(unittest.TestCase):
    def test_0020_spring_frequency_linear_matches_ccx(self):
        orig = os.path.join(ROOT, "examples", "0020 - SPRING_FREQUENCY_spring3", "spring3.inp")
        txt = open(orig, encoding="utf-8").read().replace("*STEP,NLGEOM", "*STEP")
        res, manifest, files = _run_deck_text(txt)
        self.assertEqual(manifest["status"], "ok")
        self.assertEqual(len(manifest["steps"]), 2)
        self.assertAlmostEqual(manifest["steps"][0]["u_max"], 0.4000707, delta=1e-6)
        s2 = manifest["steps"][1]
        self.assertEqual(s2["analysis"], "frequency")
        self.assertAlmostEqual(s2["frequencies_hz"][0], 63711.56, delta=0.05)
        self.assertAlmostEqual(s2["participation_factors"][0]["X"], 7.899367e-6, delta=1e-11)
        self.assertAlmostEqual(s2["effective_modal_mass"][0]["X"], 6.24e-11, delta=1e-16)
        self.assertAlmostEqual(s2["total_effective_mass"]["X"], 6.24e-11, delta=1e-16)
        self.assertAlmostEqual(s2["total_effective_mass"]["RY"], 2.08e-13, delta=1e-18)
        self.assertTrue(any(fn.endswith("_mode_001.pvd") for fn in files))

    def test_cantilever_all_solid_elements_vs_ccx(self):
        refs = {
            ("C3D8", (10, 2, 2)): [1001.95, 1146.32, 6093.96, 6856.67, 7908.54, 13069.22],
            ("C3D4", (8, 2, 2)): [1514.04, 1740.09, 8868.12, 9885.12, 13208.74, 16941.04],
            ("C3D10", (4, 1, 1)): [861.73, 1028.64, 5366.17, 6270.75, 7947.57, 13061.47],
            ("C3D20", (4, 1, 1)): [857.15, 1022.47, 5270.81, 6150.61, 7900.31, 13053.02],
            ("C3D20R", (4, 2, 2)): [838.909, 1002.141, 5057.742, 5937.512, 7365.596, 12979.81],
            ("C3D6", (8, 2, 2)): [1088.91, 1547.78, 6695.66, 9090.19, 11812.04, 13131.89],
        }
        for (et, (nx, ny, nz)), ccx_f in refs.items():
            mstr, _, _, _ = _gen_beam_mesh(nx, ny, nz, L=100.0, b=10.0, h=12.0, etype=et)
            deck = (
                mstr + "\n*BOUNDARY\nFIX, 1, 3\n"
                "*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n*DENSITY\n7.85e-9\n"
                "*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n"
                "*STEP\n*FREQUENCY\n6\n*END STEP\n"
            )
            _, man, _ = _run_deck_text(deck)
            got = man["steps"][0]["frequencies_hz"]
            self.assertEqual(len(got), 6, et)
            for g, r in zip(got, ccx_f):
                self.assertLess(abs(g - r) / r, 1e-4, "{0}: got {1} vs ccx {2}".format(et, g, r))

        # Checagem analitica extra (Euler-Bernoulli): L=100, b=10, h=12, E=210000, rho=7.85e-9
        f1_eb = (1.87510407 ** 2 / (2.0 * math.pi * 100.0 ** 2)) * math.sqrt(
            210000.0 * (12.0 * 10.0 ** 3 / 12.0) / (7.85e-9 * 120.0)
        )
        self.assertLess(abs(838.909 - f1_eb) / f1_eb, 0.01)

    def test_free_free_rigid_body_modes(self):
        mstr, _, _, _ = _gen_beam_mesh(4, 2, 2, L=40.0, b=10.0, h=12.0, etype="C3D8")
        deck = (
            mstr + "\n*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n*DENSITY\n7.85e-9\n"
            "*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n"
            "*STEP\n*FREQUENCY\n10\n*END STEP\n"
        )
        _, man, _ = _run_deck_text(deck)
        freqs = man["steps"][0]["frequencies_hz"]
        self.assertEqual(len(freqs), 10)
        for f in freqs[:6]:
            self.assertLess(f, 1.0)
        ccx_el = [35561.87, 38613.92, 40457.54, 66341.55]
        for g, r in zip(freqs[6:], ccx_el):
            self.assertLess(abs(g - r) / r, 2e-4)

    def test_multiplicity_and_frequency_range_storage(self):
        mstr, _, _, _ = _gen_beam_mesh(10, 2, 2, L=100.0, b=10.0, h=10.0, etype="C3D8")
        deck = (
            mstr + "\n*BOUNDARY\nFIX, 1, 3\n"
            "*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n*DENSITY\n7.85e-9\n"
            "*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n"
            "*STEP\n*FREQUENCY\n4\n*END STEP\n"
        )
        _, man, _ = _run_deck_text(deck)
        f = man["steps"][0]["frequencies_hz"]
        self.assertAlmostEqual(f[0], f[1], delta=1e-4)
        self.assertAlmostEqual(f[2], f[3], delta=1e-3)

        mstr2, _, _, _ = _gen_beam_mesh(10, 2, 2, L=100.0, b=10.0, h=12.0, etype="C3D8")
        deck_r = (
            mstr2 + "\n*BOUNDARY\nFIX, 1, 3\n"
            "*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n*DENSITY\n7.85e-9\n"
            "*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n"
            "*STEP\n*FREQUENCY, STORAGE=YES\n5, 2000., 12000.\n*END STEP\n"
        )
        _, man_r, _ = _run_deck_text(deck_r)
        fr = man_r["steps"][0]["frequencies_hz"]
        self.assertEqual(len(fr), 3)
        for g, r in zip(fr, [6093.96, 6856.67, 7908.54]):
            self.assertLess(abs(g - r) / r, 1e-4)

    def test_d7_missing_density_defaults_to_water_with_warning(self):
        mstr, _, _, _ = _gen_beam_mesh(6, 2, 2, L=100.0, b=10.0, h=12.0, etype="C3D8")
        deck = (
            mstr + "\n*BOUNDARY\nFIX, 1, 3\n"
            "*MATERIAL, NAME=M1\n*ELASTIC\n210000., 0.3\n"
            "*SOLID SECTION, ELSET=EALL, MATERIAL=M1\n"
            "*STEP\n*FREQUENCY\n3\n*END STEP\n"
        )
        _, man, _ = _run_deck_text(deck)
        self.assertEqual(man["density"]["materials"]["M1"]["density_source"], "default_agua")
        self.assertAlmostEqual(man["density"]["materials"]["M1"]["density"], 1.0e-9)
        self.assertTrue(any("default_agua" in w for w in man["warnings"]))
        for g, r in zip(man["steps"][0]["frequencies_hz"], [3411.896, 3754.245, 21141.38]):
            self.assertLess(abs(g - r) / r, 1e-4)

    def test_frequency_with_rigid_body_constraint(self):
        mstr, nodes, _, _ = _gen_beam_mesh(8, 2, 2, L=100.0, b=10.0, h=12.0, etype="C3D8")
        ref_n, rot_n = max(nodes) + 1, max(nodes) + 2
        deck = (
            mstr + "\n*NODE\n{0}, 100., 5., 6.\n{1}, 100., 5., 6.\n"
            "*BOUNDARY\nFIX, 1, 3\n"
            "*RIGID BODY, NSET=TIP, REF NODE={0}, ROT NODE={1}\n"
            "*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n*DENSITY\n7.85e-9\n"
            "*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n"
            "*STEP\n*FREQUENCY\n4\n*END STEP\n"
        ).format(ref_n, rot_n)
        _, man, _ = _run_deck_text(deck)
        for g, r in zip(man["steps"][0]["frequencies_hz"], [1075.41, 1211.508, 6580.73, 7290.082]):
            self.assertLess(abs(g - r) / r, 1e-4)


class TestPhase5Buckle(unittest.TestCase):
    def test_0032_beam8b_original_deck_matches_ccx_10_modes(self):
        inp = os.path.join(ROOT, "examples", "0032 - BUCKLE_beam8b", "beam8b.inp")
        ref = [53.53338, 112.3187, 442.5644, 838.5897, 1063.985,
               1751.251, 1770.198, 2406.977, 2597.970, 2992.558]
        with tempfile.TemporaryDirectory() as tmp:
            run_from_inp(inp, output_dir=tmp, units="mm-N-MPa-t-s")
            man = json.load(open(os.path.join(tmp, "run_manifest.json"), encoding="utf-8"))
            self.assertEqual(man["status"], "ok")
            got = man["steps"][0]["buckling_factors"]
            self.assertEqual(len(got), 10)
            for g, r in zip(got, ref):
                self.assertLess(abs(g - r) / r, 1e-5)

    def test_euler_column_elements_and_dsload(self):
        # Analitico Euler (fixed-free): P_cr = pi^2 E I / (4 L^2), L=200, b=h=10, E=210000, P=1000
        lam_euler = (math.pi ** 2 * 210000.0 * (10.0 ** 4 / 12.0) / (4.0 * 200.0 ** 2)) / 1000.0
        for (et, (nx, ny, nz)), ccx_f1 in [
            (("C3D8", (20, 2, 2)), 15.4393),
            (("C3D20", (8, 1, 1)), 10.9450),
            (("C3D20R", (6, 2, 2)), 10.84063),
            (("C3D10", (8, 1, 1)), 10.9823),
            (("C3D6", (16, 2, 2)), 13.1234),
        ]:
            mstr, _, _, tip = _gen_beam_mesh(nx, ny, nz, L=200.0, b=10.0, h=10.0, etype=et)
            fz = -1000.0 / len(tip)
            cloads = "\n".join("{0}, 1, {1:.12g}".format(n, fz) for n in tip)
            deck = (
                mstr + "\n*BOUNDARY\nFIX, 1, 3\n"
                "*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n"
                "*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n"
                "*STEP\n*BUCKLE\n2, 0.01\n*CLOAD\n" + cloads + "\n*END STEP\n"
            )
            _, man, _ = _run_deck_text(deck)
            got1 = man["steps"][0]["buckling_factors"][0]
            self.assertLess(abs(got1 - ccx_f1) / ccx_f1, 1e-4, et)
            if et == "C3D20R":
                self.assertLess(abs(got1 - lam_euler) / lam_euler, 0.01)

        # *BUCKLE com *DSLOAD
        mstr2, _, _, _ = _gen_beam_mesh(12, 2, 2, L=200.0, b=10.0, h=10.0, etype="C3D8")
        deck_ds = (
            mstr2 + "\n*SURFACE, NAME=S_TIP, TYPE=ELEMENT\n45, S4\n46, S4\n47, S4\n48, S4\n"
            "*BOUNDARY\nFIX, 1, 3\n"
            "*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n"
            "*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n"
            "*STEP\n*BUCKLE\n2, 0.01\n*DSLOAD\nS_TIP, P, 10.0\n*END STEP\n"
        )
        _, man_ds, _ = _run_deck_text(deck_ds)
        self.assertLess(abs(man_ds["steps"][0]["buckling_factors"][0] - 22.89548) / 22.89548, 1e-5)


class TestPhase5StrictRefusals(unittest.TestCase):
    BASE_MESH = (
        "*NODE\n1,0,0,0\n2,1,0,0\n3,0,1,0\n4,0,0,1\n"
        "*ELEMENT, TYPE=C3D4, ELSET=E1\n1,1,2,3,4\n"
        "*BOUNDARY\n1,1,3\n2,1,3\n3,1,3\n"
        "*MATERIAL, NAME=M1\n*ELASTIC\n210000.,0.3\n*DENSITY\n7.85e-9\n"
        "*SOLID SECTION, ELSET=E1, MATERIAL=M1\n"
    )

    def _expect_refused(self, extra_text, expected_substr):
        with tempfile.TemporaryDirectory() as tmp:
            p = os.path.join(tmp, "bad.inp")
            with open(p, "w", encoding="utf-8") as f:
                f.write(self.BASE_MESH + extra_text)
            with self.assertRaises((FCProfileError, Exception)) as cm:
                m = parse_inp(p)
                validate_capabilities(m)
            self.assertIn(expected_substr.lower(), str(cm.exception).lower())

    def test_refuse_perturbation(self):
        self._expect_refused("*STEP, PERTURBATION\n*FREQUENCY\n2\n*END STEP\n", "perturbation")

    def test_refuse_complex_frequency(self):
        self._expect_refused("*STEP\n*COMPLEX FREQUENCY\n2\n*END STEP\n", "complex frequency")

    def test_refuse_frequency_global_param(self):
        self._expect_refused("*STEP\n*FREQUENCY, GLOBAL=YES\n2\n*END STEP\n", "global")

    def test_refuse_frequency_nlgeom(self):
        self._expect_refused("*STEP, NLGEOM\n*FREQUENCY\n2\n*END STEP\n", "nlgeom")

    def test_refuse_buckle_nlgeom(self):
        self._expect_refused("*STEP, NLGEOM\n*BUCKLE\n2\n*CLOAD\n4,3,-1.\n*END STEP\n", "nlgeom")

    def test_refuse_frequency_missing_modes_and_bad_range(self):
        self._expect_refused("*STEP\n*FREQUENCY\n*END STEP\n", "modos")
        self._expect_refused("*STEP\n*FREQUENCY\n2, 500., 100.\n*END STEP\n", "faixa")

    def test_refuse_buckle_missing_modes(self):
        self._expect_refused("*STEP\n*BUCKLE\n*CLOAD\n4,3,-1.\n*END STEP\n", "modos")

    def test_refuse_heat_plus_frequency(self):
        self._expect_refused(
            "*STEP\n*HEAT TRANSFER, STEADY STATE\n*END STEP\n*STEP\n*FREQUENCY\n2\n*END STEP\n",
            "acoplamento",
        )


if __name__ == "__main__":
    unittest.main()
