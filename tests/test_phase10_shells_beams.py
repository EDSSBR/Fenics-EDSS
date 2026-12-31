"""Testes da Fase 10: cascas Reissner-Mindlin e vigas Timoshenko nativas (D4, D1, D8, D9)."""

import csv
import math
import os
import sys

import pytest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(REPO, "src"))

from inp_capabilities import InpNotImplementedError, validate_capabilities
from inp_parser import parse_inp
from run_from_inp import run_from_inp


def _write_and_run(tmp_path, name, deck):
    inp = tmp_path / f"{name}.inp"
    inp.write_text(deck, encoding="utf-8")
    out_dir = tmp_path / f"{name}_out"
    res = run_from_inp(str(inp), output_dir=str(out_dir))
    return res[0], out_dir


def _make_plate_deck(etype, nx, L=1000.0, t=10.0, E=210000.0, nu=0.3, q=0.01, bc="SS", analysis="static", rho=7.85e-9):
    quad8 = etype in ("S8", "S8R")
    tri6 = etype == "S6"
    step = 2 if (quad8 or tri6) else 1
    gx = nx * step
    nodes, nmap = {}, {}
    nid = 1
    for j in range(gx + 1):
        for i in range(gx + 1):
            if quad8 and (i % 2 == 1 and j % 2 == 1):
                continue
            nodes[nid] = (L * i / gx, L * j / gx, 0.0)
            nmap[(i, j)] = nid
            nid += 1
    elems, eid = [], 1
    for j in range(nx):
        for i in range(nx):
            i0, j0 = i * step, j * step
            if etype in ("S4", "S4R"):
                elems.append((eid, [nmap[(i0, j0)], nmap[(i0 + 1, j0)], nmap[(i0 + 1, j0 + 1)], nmap[(i0, j0 + 1)]]))
                eid += 1
            elif etype in ("S8", "S8R"):
                elems.append((eid, [
                    nmap[(i0, j0)], nmap[(i0 + 2, j0)], nmap[(i0 + 2, j0 + 2)], nmap[(i0, j0 + 2)],
                    nmap[(i0 + 1, j0)], nmap[(i0 + 2, j0 + 1)], nmap[(i0 + 1, j0 + 2)], nmap[(i0, j0 + 1)],
                ]))
                eid += 1
            elif etype == "S3":
                if (i + j) % 2 == 0:
                    elems.append((eid, [nmap[(i0, j0)], nmap[(i0 + 1, j0)], nmap[(i0 + 1, j0 + 1)]])); eid += 1
                    elems.append((eid, [nmap[(i0, j0)], nmap[(i0 + 1, j0 + 1)], nmap[(i0, j0 + 1)]])); eid += 1
                else:
                    elems.append((eid, [nmap[(i0, j0)], nmap[(i0 + 1, j0)], nmap[(i0, j0 + 1)]])); eid += 1
                    elems.append((eid, [nmap[(i0 + 1, j0)], nmap[(i0 + 1, j0 + 1)], nmap[(i0, j0 + 1)]])); eid += 1
            elif etype == "S6":
                n1, n2, n3, n4 = nmap[(i0, j0)], nmap[(i0 + 2, j0)], nmap[(i0 + 2, j0 + 2)], nmap[(i0, j0 + 2)]
                n5, n6, n7, n8, n9 = nmap[(i0 + 1, j0)], nmap[(i0 + 2, j0 + 1)], nmap[(i0 + 1, j0 + 2)], nmap[(i0, j0 + 1)], nmap[(i0 + 1, j0 + 1)]
                elems.append((eid, [n1, n2, n3, n5, n6, n9])); eid += 1
                elems.append((eid, [n1, n3, n4, n9, n7, n8])); eid += 1
    lines = ["*NODE, NSET=NALL"] + [f"{k}, {x}, {y}, {z}" for k, (x, y, z) in nodes.items()]
    lines += [f"*ELEMENT, TYPE={etype}, ELSET=EALL"] + [f"{k}, " + ", ".join(map(str, ns)) for k, ns in elems]
    lines += ["*MATERIAL, NAME=MAT", "*ELASTIC", f"{E}, {nu}"]
    if analysis == "frequency":
        lines += ["*DENSITY", f"{rho}"]
    lines += ["*SHELL SECTION, ELSET=EALL, MATERIAL=MAT", f"{t}", "*BOUNDARY"]
    for k, (x, y, z) in nodes.items():
        if abs(x) < 1e-9 or abs(x - L) < 1e-9 or abs(y) < 1e-9 or abs(y - L) < 1e-9:
            if bc == "C":
                lines.append(f"{k}, 1, 6")
            elif bc == "SS":
                lines.append(f"{k}, 3, 3")
                if abs(x) < 1e-9 or abs(x - L) < 1e-9:
                    lines.append(f"{k}, 4, 4")
                if abs(y) < 1e-9 or abs(y - L) < 1e-9:
                    lines.append(f"{k}, 5, 5")
                if abs(x) < 1e-9 and abs(y) < 1e-9:
                    lines.append(f"{k}, 1, 2")
                elif abs(x - L) < 1e-9 and abs(y) < 1e-9:
                    lines.append(f"{k}, 2, 2")
            elif bc == "SS_BUCKLE":
                lines.append(f"{k}, 3, 3")
                if abs(x) < 1e-9:
                    lines.append(f"{k}, 1, 1")
                if abs(x) < 1e-9 and abs(y) < 1e-9:
                    lines.append(f"{k}, 2, 2")
    lines += ["*STEP"]
    if analysis == "static":
        lines += ["*STATIC", "*DLOAD", f"EALL, P, {q}"]
    elif analysis == "frequency":
        lines += ["*FREQUENCY", "4"]
    elif analysis == "buckle":
        lines += ["*BUCKLE", "4", "*CLOAD"]
        rnodes = sorted([k for k, (x, y, z) in nodes.items() if abs(x - L) < 1e-9], key=lambda k: nodes[k][1])
        ys = [nodes[k][1] for k in rnodes]
        for idx_r, k in enumerate(rnodes):
            wt = 0.5 * (ys[1] - ys[0]) if idx_r == 0 else (
                0.5 * (ys[-1] - ys[-2]) if idx_r == len(rnodes) - 1 else 0.5 * (ys[idx_r + 1] - ys[idx_r - 1])
            )
            lines.append(f"{k}, 1, {-wt:.12g}")
    lines += ["*NODE PRINT, NSET=NALL", "U", "*END STEP"]
    return "\n".join(lines) + "\n", nmap[(gx // 2, gx // 2)]


def _make_beam_deck(etype, ne, L, sec, dims, E=210000.0, nu=0.3, load_kind="tip", load_val=-100.0, analysis="static", rho=7.85e-9):
    step = 2 if etype in ("B32", "B32R") else 1
    nn = ne * step + 1
    lines = ["*NODE, NSET=NALL"] + [f"{i + 1}, {L * i / (nn - 1):.12g}, 0.0, 0.0" for i in range(nn)]
    lines += [f"*ELEMENT, TYPE={etype}, ELSET=EALL"]
    for e in range(ne):
        lines.append(f"{e + 1}, {e + 1}, {e + 2}" if step == 1 else f"{e + 1}, {2 * e + 1}, {2 * e + 2}, {2 * e + 3}")
    lines += ["*MATERIAL, NAME=MAT", "*ELASTIC", f"{E}, {nu}"]
    if analysis == "frequency":
        lines += ["*DENSITY", f"{rho}"]
    lines += [f"*BEAM SECTION, ELSET=EALL, MATERIAL=MAT, SECTION={sec}", f"{dims[0]}, {dims[1]}", "0.0, 0.0, 1.0",
              "*BOUNDARY", "1, 1, 6", "*STEP"]
    if analysis == "static":
        lines += ["*STATIC"]
        if load_kind == "tip":
            lines += ["*CLOAD", f"{nn}, 3, {load_val}"]
        elif load_kind == "p1":
            lines += ["*DLOAD", f"EALL, P1, {load_val}"]
        elif load_kind == "torque":
            lines += ["*CLOAD", f"{nn}, 4, {load_val}"]
    elif analysis == "frequency":
        lines += ["*FREQUENCY", "4"]
    elif analysis == "buckle":
        lines += ["*BUCKLE", "4", "*CLOAD", f"{nn}, 1, {load_val}"]
    lines += ["*NODE PRINT, NSET=NALL", "U", "*END STEP"]
    return "\n".join(lines) + "\n", nn


@pytest.mark.parametrize("etype,nx,tol", [
    ("S4", 12, 0.01),
    ("S4R", 12, 0.01),
    ("S8", 8, 0.01),
    ("S8R", 8, 0.01),
    ("S6", 8, 0.015),
    ("S3", 12, 0.05),
])
def test_plate_simply_supported_navier(tmp_path, etype, nx, tol):
    L, t, E, nu, q = 1000.0, 10.0, 210000.0, 0.3, 0.01
    D = E * t ** 3 / (12.0 * (1.0 - nu ** 2))
    w_ref = 0.00406235 * q * L ** 4 / D
    dk, cn = _make_plate_deck(etype, nx, L, t, E, nu, q, bc="SS")
    (out, extra), out_dir = _write_and_run(tmp_path, f"plate_ss_{etype}", dk)
    wc = out["u"][6 * out["nid_to_idx"][cn] + 2]
    assert abs(wc - w_ref) / w_ref < tol
    # Verifica artefatos VTU e tensões topo/base opostas em flexão pura
    assert any(a["kind"] == "vtu" and os.path.exists(a["path"]) for a in extra["artifacts"])
    ecsv = [a["path"] for a in extra["artifacts"] if a["path"].endswith("_elements.csv")][0]
    with open(ecsv) as f:
        rows = list(csv.DictReader(f))
    sxx_t = float(rows[len(rows) // 2]["sxx_top"])
    sxx_b = float(rows[len(rows) // 2]["sxx_bot"])
    assert abs(sxx_t + sxx_b) < 1e-6 * max(1.0, abs(sxx_t))


@pytest.mark.parametrize("etype,nx,tol", [
    ("S4", 12, 0.01),
    ("S6", 12, 0.01),
    ("S8", 8, 0.01),
    ("S8R", 8, 0.01),
    ("S3", 12, 0.05),
])
def test_plate_clamped_timoshenko(tmp_path, etype, nx, tol):
    L, t, E, nu, q = 1000.0, 10.0, 210000.0, 0.3, 0.01
    D = E * t ** 3 / (12.0 * (1.0 - nu ** 2))
    w_ref = 0.00126532 * q * L ** 4 / D
    dk, cn = _make_plate_deck(etype, nx, L, t, E, nu, q, bc="C")
    (out, _extra), _ = _write_and_run(tmp_path, f"plate_c_{etype}", dk)
    wc = out["u"][6 * out["nid_to_idx"][cn] + 2]
    assert abs(wc - w_ref) / w_ref < tol


@pytest.mark.parametrize("bc,w_ref", [
    ("SS", 2.112422),  # Navier
    ("C", 0.657966),   # Timoshenko, placa engastada
])
def test_s3_plate_convergence(tmp_path, bc, w_ref):
    # Decisão do Luiz (F10): S3/DSG3 em malha grossa é limitação conhecida;
    # a partir de 16x16 o erro deve ser <= 5% e decrescer com o refino.
    errors = []
    for nx in (8, 16, 32):
        dk, cn = _make_plate_deck("S3", nx, bc=bc)
        (out, extra), _ = _write_and_run(tmp_path, f"s3_conv_{bc}_{nx}", dk)
        wc = float(out["u"][6 * out["nid_to_idx"][cn] + 2])
        err = (wc - w_ref) / w_ref
        errors.append(abs(err))
        print(f"S3-CONV bc={bc} mesh={nx}x{nx} w={wc:.6f} ref={w_ref:.6f} err={100.0 * err:+.2f}%")
        assert any(a["kind"] == "vtu" and os.path.exists(a["path"]) for a in extra["artifacts"])
        if nx >= 16:
            assert abs(err) <= 0.05, (bc, nx, wc, w_ref, err)
    assert errors[0] > errors[1] > errors[2], (bc, errors)


@pytest.mark.parametrize("etype,nx", [("S4", 16), ("S8R", 8)])
def test_scordelis_lo_roof(tmp_path, etype, nx):
    R, halfL, th_max, t = 25.0, 25.0, math.radians(40.0), 0.25
    E, nu = 4.32e8, 0.0
    quad8 = etype in ("S8", "S8R")
    step = 2 if quad8 else 1
    gx = nx * step
    nodes, nmap = {}, {}
    nid = 1
    for j in range(gx + 1):
        for i in range(gx + 1):
            if quad8 and (i % 2 == 1 and j % 2 == 1):
                continue
            th = th_max * i / gx
            y = halfL * j / gx
            nodes[nid] = (R * math.sin(th), y, R * math.cos(th))
            nmap[(i, j)] = nid
            nid += 1
    elems, eid = [], 1
    for j in range(nx):
        for i in range(nx):
            i0, j0 = i * step, j * step
            if etype == "S4":
                elems.append((eid, [nmap[(i0, j0)], nmap[(i0 + 1, j0)], nmap[(i0 + 1, j0 + 1)], nmap[(i0, j0 + 1)]]))
            else:
                elems.append((eid, [
                    nmap[(i0, j0)], nmap[(i0 + 2, j0)], nmap[(i0 + 2, j0 + 2)], nmap[(i0, j0 + 2)],
                    nmap[(i0 + 1, j0)], nmap[(i0 + 2, j0 + 1)], nmap[(i0 + 1, j0 + 2)], nmap[(i0, j0 + 1)],
                ]))
            eid += 1
    lines = ["*NODE, NSET=NALL"] + [f"{k}, {x:.12g}, {y:.12g}, {z:.12g}" for k, (x, y, z) in nodes.items()]
    lines += [f"*ELEMENT, TYPE={etype}, ELSET=EALL"] + [f"{k}, " + ", ".join(map(str, ns)) for k, ns in elems]
    lines += ["*MATERIAL, NAME=MAT", "*ELASTIC", f"{E}, {nu}", "*DENSITY", "1.0",
              "*SHELL SECTION, ELSET=EALL, MATERIAL=MAT", f"{t}", "*BOUNDARY"]
    for k, (x, y, z) in nodes.items():
        if abs(y) < 1e-9:
            lines += [f"{k}, 1, 1", f"{k}, 3, 3", f"{k}, 5, 5"]
        if abs(y - halfL) < 1e-9:
            lines += [f"{k}, 2, 2", f"{k}, 4, 4", f"{k}, 6, 6"]
        if abs(x) < 1e-9:
            lines += [f"{k}, 1, 1", f"{k}, 5, 5", f"{k}, 6, 6"]
    lines += ["*STEP", "*STATIC", "*DLOAD", "EALL, GRAV, 360.0, 0.0, 0.0, -1.0",
              "*NODE PRINT, NSET=NALL", "U", "*END STEP"]
    (out, _), _ = _write_and_run(tmp_path, f"scordelis_{etype}", "\n".join(lines) + "\n")
    uz = out["u"][6 * out["nid_to_idx"][nmap[(gx, gx)]] + 2]
    assert abs(uz - (-0.3024)) / 0.3024 < 0.015


def test_shell_normal_and_rotational_cload(tmp_path):
    # Casca em balanço com momento aplicado na ponta (DOF 5) e *NORMAL explícito
    L, b, t, E, nu, M = 100.0, 20.0, 2.0, 210000.0, 0.0, 1000.0
    dk = f"""*NODE, NSET=NALL
1, 0, 0, 0
2, 50, 0, 0
3, 100, 0, 0
4, 0, {b}, 0
5, 50, {b}, 0
6, 100, {b}, 0
*ELEMENT, TYPE=S4, ELSET=EALL
1, 1, 2, 5, 4
2, 2, 3, 6, 5
*MATERIAL, NAME=MAT
*ELASTIC
{E}, {nu}
*SHELL SECTION, ELSET=EALL, MATERIAL=MAT
{t}
*NORMAL
1, 1, 0.0, 0.0, 1.0
2, 3, 0.0, 0.0, 1.0
*BOUNDARY
1, 1, 6
4, 1, 6
*STEP
*STATIC
*CLOAD
3, 5, {M/2}
6, 5, {M/2}
*NODE PRINT, NSET=NALL
U
*END STEP
"""
    (out, _), _ = _write_and_run(tmp_path, "shell_moment", dk)
    I = b * t ** 3 / 12.0
    # Momento +M em torno de +y produz rotação +theta_y = ML/(EI) e deflexão uz = -ML^2/(2EI)
    th_ref = M * L / (E * I)
    uz_ref = -M * L * L / (2.0 * E * I)
    uz = out["u"][6 * out["nid_to_idx"][3] + 2]
    ry = out["u"][6 * out["nid_to_idx"][3] + 4]
    assert abs(ry - th_ref) / abs(th_ref) < 1e-4
    assert abs(uz - uz_ref) / abs(uz_ref) < 1e-4


@pytest.mark.parametrize("etype", ["B31", "B32"])
def test_beam_cantilever_rect_circ_pipe_timoshenko(tmp_path, etype):
    L, E, nu = 1000.0, 210000.0, 0.3
    G = E / (2.0 * (1.0 + nu))
    # RECT tip
    a, b = 20.0, 10.0
    I2, A = b * a ** 3 / 12.0, a * b
    w_ti = -100.0 * L ** 3 / (3.0 * E * I2) - 100.0 * L / ((5.0 / 6.0) * G * A)
    dk, tip = _make_beam_deck(etype, 10, L, "RECT", [a, b], E, nu, "tip", -100.0)
    (out, extra), _ = _write_and_run(tmp_path, f"beam_rect_{etype}", dk)
    uz = out["u"][6 * out["nid_to_idx"][tip] + 2]
    assert abs(uz - w_ti) / abs(w_ti) < 1e-4

    # Short Timoshenko beam L/h = 5
    Ls = 100.0
    w_ti_s = -1000.0 * Ls ** 3 / (3.0 * E * I2) - 1000.0 * Ls / ((5.0 / 6.0) * G * A)
    dk_s, tip_s = _make_beam_deck(etype, 10, Ls, "RECT", [a, b], E, nu, "tip", -1000.0)
    (out_s, _), _ = _write_and_run(tmp_path, f"beam_short_{etype}", dk_s)
    uz_s = out_s["u"][6 * out_s["nid_to_idx"][tip_s] + 2]
    assert abs(uz_s - w_ti_s) / abs(w_ti_s) < 1e-4

    # Distributed P1
    q1 = 1.0 * b
    w_p1 = q1 * L ** 4 / (8.0 * E * I2) + q1 * L ** 2 / (2.0 * (5.0 / 6.0) * G * A)
    dk_p1, tip_p1 = _make_beam_deck(etype, 10, L, "RECT", [a, b], E, nu, "p1", 1.0)
    (out_p1, _), _ = _write_and_run(tmp_path, f"beam_p1_{etype}", dk_p1)
    assert abs(out_p1["u"][6 * out_p1["nid_to_idx"][tip_p1] + 2] - w_p1) / abs(w_p1) < 1e-4

    # CIRC tip & torsion
    I_c = math.pi * 20.0 ** 4 / 64.0
    A_c = math.pi * 20.0 ** 2 / 4.0
    J_c = math.pi * 20.0 ** 4 / 32.0
    ks_c = 6.0 * (1.0 + nu) / (7.0 + 6.0 * nu)
    w_c = -100.0 * L ** 3 / (3.0 * E * I_c) - 100.0 * L / (ks_c * G * A_c)
    dk_c, tip_c = _make_beam_deck(etype, 10, L, "CIRC", [20.0, 20.0], E, nu, "tip", -100.0)
    (out_c, _), _ = _write_and_run(tmp_path, f"beam_circ_{etype}", dk_c)
    assert abs(out_c["u"][6 * out_c["nid_to_idx"][tip_c] + 2] - w_c) / abs(w_c) < 1e-4

    dk_t, tip_t = _make_beam_deck(etype, 4, L, "CIRC", [20.0, 20.0], E, nu, "torque", 5000.0)
    (out_t, _), _ = _write_and_run(tmp_path, f"beam_torq_{etype}", dk_t)
    rx = out_t["u"][6 * out_t["nid_to_idx"][tip_t] + 3]
    assert abs(rx - 5000.0 * L / (G * J_c)) / (5000.0 * L / (G * J_c)) < 1e-4

    # PIPE tip
    ri = 18.0
    I_p = math.pi * (20.0 ** 4 - ri ** 4) / 4.0
    A_p = math.pi * (20.0 ** 2 - ri ** 2)
    m = ri / 20.0
    ks_p = 6.0 * (1.0 + nu) * (1.0 + m ** 2) ** 2 / ((7.0 + 6.0 * nu) * (1.0 + m ** 2) ** 2 + (20.0 + 12.0 * nu) * m ** 2)
    w_p = -100.0 * L ** 3 / (3.0 * E * I_p) - 100.0 * L / (ks_p * G * A_p)
    et_p = "B32R" if etype == "B32" else "B31"
    dk_p, tip_p = _make_beam_deck(et_p, 10, L, "PIPE", [20.0, 2.0], E, nu, "tip", -100.0)
    (out_p, _), _ = _write_and_run(tmp_path, f"beam_pipe_{et_p}", dk_p)
    assert abs(out_p["u"][6 * out_p["nid_to_idx"][tip_p] + 2] - w_p) / abs(w_p) < 1e-4


def test_shell_and_beam_modal_and_buckle(tmp_path):
    L, t, E, nu, rho = 1000.0, 10.0, 210000.0, 0.3, 7.85e-9
    D = E * t ** 3 / (12.0 * (1.0 - nu ** 2))
    # Shell modal
    dk_sm, _ = _make_plate_deck("S4", 10, L, t, E, nu, 0.0, bc="SS", analysis="frequency", rho=rho)
    (out_sm, _), _ = _write_and_run(tmp_path, "shell_modal", dk_sm)
    f11 = (math.pi / (L ** 2)) * math.sqrt(D / (rho * t))
    assert abs(out_sm["frequencies_hz"][0] - f11) / f11 < 0.015

    # Shell buckle
    dk_sb, _ = _make_plate_deck("S4", 10, L, t, E, nu, 0.0, bc="SS_BUCKLE", analysis="buckle")
    (out_sb, _), _ = _write_and_run(tmp_path, "shell_buckle", dk_sb)
    Ncr = 4.0 * math.pi ** 2 * D / (L ** 2)
    assert abs(out_sb["buckling_factors"][0] - Ncr) / Ncr < 0.015

    # Beam modal & buckle
    a, b = 20.0, 10.0
    I_min = a * b ** 3 / 12.0
    A = a * b
    dk_bm, _ = _make_beam_deck("B31", 10, L, "RECT", [a, b], E, nu, analysis="frequency", rho=rho)
    (out_bm, _), _ = _write_and_run(tmp_path, "beam_modal", dk_bm)
    f1_b = (1.87510407 ** 2 / (2.0 * math.pi * L ** 2)) * math.sqrt(E * I_min / (rho * A))
    assert abs(out_bm["frequencies_hz"][0] - f1_b) / f1_b < 0.005

    dk_bb, _ = _make_beam_deck("B31", 10, L, "RECT", [a, b], E, nu, load_val=-1.0, analysis="buckle")
    (out_bb, _), _ = _write_and_run(tmp_path, "beam_buckle", dk_bb)
    Pcr = math.pi ** 2 * E * I_min / (4.0 * L ** 2)
    assert abs(out_bb["buckling_factors"][0] - Pcr) / Pcr < 0.005


@pytest.mark.parametrize("case,deck", [
    ("nodal_thickness", """*NODE
1,0,0,0
2,10,0,0
3,10,10,0
4,0,10,0
*ELEMENT, TYPE=S4, ELSET=EALL
1,1,2,3,4
*MATERIAL, NAME=M
*ELASTIC
210000,0.3
*NODAL THICKNESS
1,2.0
*SHELL SECTION, ELSET=EALL, MATERIAL=M, NODAL THICKNESS
*BOUNDARY
1,1,6
*STEP
*STATIC
*END STEP
"""),
    ("shell_offset", """*NODE
1,0,0,0
2,10,0,0
3,10,10,0
4,0,10,0
*ELEMENT, TYPE=S4, ELSET=EALL
1,1,2,3,4
*MATERIAL, NAME=M
*ELASTIC
210000,0.3
*SHELL SECTION, ELSET=EALL, MATERIAL=M, OFFSET=0.5
2.0
*BOUNDARY
1,1,6
*STEP
*STATIC
*END STEP
"""),
    ("shell_composite", """*NODE
1,0,0,0
2,10,0,0
3,10,10,0
4,0,10,0
*ELEMENT, TYPE=S4, ELSET=EALL
1,1,2,3,4
*MATERIAL, NAME=M
*ELASTIC
210000,0.3
*SHELL SECTION, ELSET=EALL, MATERIAL=M, COMPOSITE
1.0,,M
*BOUNDARY
1,1,6
*STEP
*STATIC
*END STEP
"""),
    ("membrane", """*NODE
1,0,0,0
2,10,0,0
3,10,10,0
4,0,10,0
*ELEMENT, TYPE=S4, ELSET=EALL
1,1,2,3,4
*MATERIAL, NAME=M
*ELASTIC
210000,0.3
*MEMBRANE SECTION, ELSET=EALL, MATERIAL=M
1.0
*BOUNDARY
1,1,6
*STEP
*STATIC
*END STEP
"""),
    ("mixed_shell_solid", """*NODE
1,0,0,0
2,10,0,0
3,10,10,0
4,0,10,0
5,0,0,10
6,10,0,10
7,10,10,10
8,0,10,10
*ELEMENT, TYPE=C3D8, ELSET=ESOL
1,1,2,3,4,5,6,7,8
*ELEMENT, TYPE=S4, ELSET=ESH
2,5,6,7,8
*MATERIAL, NAME=M
*ELASTIC
210000,0.3
*SOLID SECTION, ELSET=ESOL, MATERIAL=M
*SHELL SECTION, ELSET=ESH, MATERIAL=M
1.0
*BOUNDARY
1,1,3
*STEP
*STATIC
*END STEP
"""),
    ("shell_nlgeom", """*NODE
1,0,0,0
2,10,0,0
3,10,10,0
4,0,10,0
*ELEMENT, TYPE=S4, ELSET=EALL
1,1,2,3,4
*MATERIAL, NAME=M
*ELASTIC
210000,0.3
*SHELL SECTION, ELSET=EALL, MATERIAL=M
2.0
*BOUNDARY
1,1,6
*STEP, NLGEOM
*STATIC
*END STEP
"""),
    ("beam_offset", """*NODE
1,0,0,0
2,100,0,0
*ELEMENT, TYPE=B31, ELSET=EALL
1,1,2
*MATERIAL, NAME=M
*ELASTIC
210000,0.3
*BEAM SECTION, ELSET=EALL, MATERIAL=M, SECTION=RECT, OFFSET1=0.5
10,20
*BOUNDARY
1,1,6
*STEP
*STATIC
*END STEP
"""),
    ("beam_box_unsupported", """*NODE
1,0,0,0
2,100,0,0
*ELEMENT, TYPE=B31, ELSET=EALL
1,1,2
*MATERIAL, NAME=M
*ELASTIC
210000,0.3
*BEAM SECTION, ELSET=EALL, MATERIAL=M, SECTION=BOX
10,20,1,1,1,1
*BOUNDARY
1,1,6
*STEP
*STATIC
*END STEP
"""),
])
def test_phase10_strict_refusals_d1(tmp_path, case, deck):
    inp = tmp_path / f"refuse_{case}.inp"
    inp.write_text(deck, encoding="utf-8")
    model = parse_inp(str(inp))
    with pytest.raises(InpNotImplementedError):
        validate_capabilities(model)



@pytest.mark.parametrize("case,material_extra,model_extra,step_extra,card", [
    ("plastic", "*PLASTIC\n250, 0\n300, 0.1\n", "", "", "*PLASTIC"),
    ("temperature", "*EXPANSION\n1.2e-5\n", "", "*TEMPERATURE\n1, 100\n", "*TEMPERATURE"),
    ("initial_temperature", "", "*INITIAL CONDITIONS, TYPE=TEMPERATURE\n1, 20\n", "", "*INITIAL CONDITIONS"),
    ("peeq", "", "", "*EL PRINT, ELSET=EALL\nPEEQ\n", "PEEQ"),
])
def test_structural_refuses_cross_phase_features_cli(tmp_path, case, material_extra, model_extra, step_extra, card):
    import subprocess

    dk, _ = _make_beam_deck("B31", 2, 100.0, "RECT", (10.0, 5.0))
    dk = dk.replace("*BEAM SECTION", material_extra + model_extra + "*BEAM SECTION")
    dk = dk.replace("*END STEP", step_extra + "*END STEP")
    inp = tmp_path / f"{case}.inp"
    inp.write_text(dk, encoding="utf-8")
    proc = subprocess.run(
        [sys.executable, "-B", os.path.join(REPO, "src", "run_from_inp.py"), str(inp),
         "--output-dir", str(tmp_path / "out")],
        capture_output=True, text=True,
    )
    assert proc.returncode == 2, proc.stdout + proc.stderr
    text = proc.stdout + proc.stderr
    assert card in text and "cascas/vigas" in text, text
    assert not list((tmp_path / "out").glob("**/*.vtu"))


@pytest.mark.parametrize("etype", ["S4", "B31"])
@pytest.mark.parametrize("case", ["tie", "contact", "clearance"])
def test_structural_refuses_tie_and_contact_cli(tmp_path, etype, case):
    import json
    import subprocess

    if etype == "S4":
        mesh = "*NODE\n1,0,0,0\n2,10,0,0\n3,10,10,0\n4,0,10,0\n*ELEMENT, TYPE=S4, ELSET=EALL\n1,1,2,3,4\n"
        section = "*SHELL SECTION, ELSET=EALL, MATERIAL=M\n2.0\n"
    else:
        mesh = "*NODE\n1,0,0,0\n2,10,0,0\n3,20,0,0\n4,30,0,0\n*ELEMENT, TYPE=B31, ELSET=EALL\n1,1,2\n2,3,4\n"
        section = "*BEAM SECTION, ELSET=EALL, MATERIAL=M, SECTION=RECT\n10,20\n0,0,1\n"

    deck = mesh + "*NSET, NSET=NFIRST\n1,2\n*NSET, NSET=NLAST\n3,4\n"
    deck += "*MATERIAL, NAME=M\n*ELASTIC\n210000,0.3\n" + section
    deck += "*BOUNDARY\n1,1,6\n*SURFACE, NAME=Sslav, TYPE=NODE\nNFIRST, 1\n*SURFACE, NAME=Smast, TYPE=NODE\nNLAST, 1\n"
    interaction = "*TIE, NAME=T1, ADJUST=NO\nSslav, Smast\n"
    expected = [("*TIE", "NAME=T1"), ("*TIE", "ADJUST=NO")]
    if case != "tie":
        deck += "*SURFACE INTERACTION, NAME=SI1\n*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n100000.,1.e-6,1.e-6\n"
        interaction = "*CONTACT PAIR, INTERACTION=SI1, TYPE=NODE TO SURFACE\nSslav, Smast\n"
        expected = [("*CONTACT PAIR", "INTERACTION=SI1"), ("*CONTACT PAIR", "TYPE=NODE TO SURFACE")]
    if case == "clearance":
        deck += interaction + "*CLEARANCE, MASTER=Smast, SLAVE=Sslav, VALUE=0\n*STEP\n*STATIC\n*END STEP\n"
        expected.append(("*CLEARANCE", "VALUE=0"))
    else:
        deck += interaction + "*STEP\n*STATIC\n*END STEP\n"

    inp = tmp_path / "refuse.inp"
    inp.write_text(deck, encoding="utf-8")
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, "-B", os.path.join(REPO, "src", "run_from_inp.py"), str(inp),
         "--output-dir", str(out), "--units", "mm-N-MPa-t-s"],
        capture_output=True, text=True,
    )
    text = proc.stdout + proc.stderr
    assert proc.returncode == 2, text
    lines = deck.splitlines()
    for card, param in expected:
        ln = next(i for i, line in enumerate(lines, 1) if line.startswith(card + ","))
        matching = [line for line in text.splitlines() if f"L{ln}: {card} com cascas/vigas" in line]
        assert matching, text
        assert any(param in line and f"TYPE={etype}" in line for line in matching), text
    assert not list(out.glob("**/*.vtu"))
    statuses = [json.loads(f.read_text()) for f in out.glob("**/*.json")]
    for status in statuses:
        if isinstance(status, dict) and "solver_run" in status:
            assert status["solver_run"] is False, status


@pytest.mark.parametrize("etype,section", [("B31", "PIPE"), ("B32R", "PIPE"), ("B31", "RECT")])
def test_pipe_b31_warns_ccx_incompatibility_cli(tmp_path, etype, section):
    import subprocess

    dims = (10.0, 2.0) if section == "PIPE" else (10.0, 5.0)
    dk, _ = _make_beam_deck(etype, 2, 100.0, section, dims)
    inp = tmp_path / "beam.inp"
    inp.write_text(dk, encoding="utf-8")
    out = tmp_path / "out"
    proc = subprocess.run(
        [sys.executable, "-B", os.path.join(REPO, "src", "run_from_inp.py"), str(inp),
         "--output-dir", str(out)],
        capture_output=True, text=True,
    )
    text = proc.stdout + proc.stderr
    assert proc.returncode == 0, text
    assert list(out.glob("**/*.vtu"))
    if etype == "B31" and section == "PIPE":
        assert text.count("AVISO:") == 1, text
        assert "*BEAM SECTION, SECTION=PIPE" in text
        assert "CCX so aceita PIPE em B32R" in text
        assert "este deck nao roda no CCX" in text
    else:
        assert "nao roda no CCX" not in text


def test_shell_normal_defines_top_bottom_and_pressure(tmp_path):
    results = {}
    for name, conn, nz in [
        ("default", "1,2,3,4", None),
        ("plus", "1,2,3,4", 1),
        ("minus", "1,4,3,2", -1),
        ("opposite", "1,2,3,4", -1),
    ]:
        deck = (
            "*NODE\n1,0,0,0\n2,100,0,0\n3,100,20,0\n4,0,20,0\n"
            f"*ELEMENT, TYPE=S4, ELSET=EALL\n1,{conn}\n"
            "*MATERIAL, NAME=M\n*ELASTIC\n210000,0.0\n"
            "*SHELL SECTION, ELSET=EALL, MATERIAL=M\n2.0\n"
            "*BOUNDARY\n1,1,6\n4,1,6\n"
        )
        if nz is not None:
            deck += "*NORMAL\n" + "".join(f"1,{n},0,0,{nz}\n" for n in range(1, 5))
        deck += "*STEP\n*STATIC\n*DLOAD\nEALL,P,0.001\n*END STEP\n"
        if name == "opposite":
            # *NORMAL oposto à conectividade: recusa D1 antes do solve; o CCX 2.23 também rejeita.
            with pytest.raises(ValueError, match=r"L\d+: \*NORMAL"):
                _write_and_run(tmp_path, name, deck)
            continue
        (out, _), out_dir = _write_and_run(tmp_path, name, deck)
        with open(next(out_dir.glob("*_elements.csv")), newline="", encoding="utf-8") as f:
            row = next(csv.DictReader(f))
        uz = float(out["u"][6 * out["nid_to_idx"][2] + 2])
        results[name] = (uz, float(row["sxx_top"]), float(row["sxx_bot"]))

    uz, top, bot = results["default"]
    assert uz > 0.0 and top < 0.0 < bot
    assert results["plus"] == pytest.approx(results["default"], rel=1e-6, abs=1e-8)
    # Normal -z com conectividade invertida: pressão no sentido da nova normal;
    # a face superior continua comprimida e a inferior continua tracionada.
    assert results["minus"] == pytest.approx((-uz, top, bot), rel=1e-6, abs=1e-8)

