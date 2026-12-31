"""Elementos axissimetricos CAX nativos (Fase 11c): CAX3, CAX4, CAX4R, CAX6, CAX8, CAX8R.

Coordenadas: x = r (raio), y = z (eixo); o eixo de simetria e x = 0.

O CCX 2.23 expande cada elemento CAX em um solido 3D de um setor de 2 graus
(solidsections.f: iaxial=180, thickness = 8*atan(1)/180 = 2 graus; o valor da
linha de dados de *SOLID SECTION e ignorado para CAX) e divide cada *CLOAD por
180 (cloads.f). Portanto o *CLOAD do deck e a forca total na volta completa
(360 graus), e a formulacao nativa integrada com 2*pi*r usa o valor do *CLOAD
sem escala. *DLOAD (pressao, GRAV, CENTRIF) nao e escalado no CCX.

Deformacoes: [eps_rr, eps_zz, eps_tt, gamma_rz], com eps_tt = u_r / r.
Tensoes na saida: S = (S11=s_rr, S22=s_zz, S33=s_tt, S12=s_rz, 0, 0).
"""
from __future__ import annotations

import csv
import math
from typing import Dict, List, Optional

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

from fc_plane2d import PLANE_NODES, _grad, _iso_D3, edges_of, signed_area, _g1, c3d8r_mean_stiffness
from fc_profile import FCProfileError
from job_io import mark_solver_started

CAX_NODES = {"CAX3": 3, "CAX4": 4, "CAX4R": 4, "CAX6": 6, "CAX8": 8, "CAX8R": 8}
CAX_ELEMENTS = set(CAX_NODES)


def is_cax_model(model) -> bool:
    types = {el.type.upper() for el in model.elements.values()}
    return bool(types) and all(t in CAX_ELEMENTS for t in types)


def _quad(et):
    n = CAX_NODES[et]
    if n == 3:
        return [np.array([1 / 3, 1 / 3])], [0.5]
    if n == 6:
        a, b = 1 / 6, 2 / 3
        return [np.array([a, a]), np.array([b, a]), np.array([a, b])], [1 / 6] * 3
    reduced = et.endswith("R")
    k = 1 if (n == 4 and reduced) else (2 if (n == 4 or reduced) else 3)
    g, w = _g1(k)
    pts, ws = [], []
    for i in range(k):
        for j in range(k):
            pts.append(np.array([g[i], g[j]]))
            ws.append(w[i] * w[j])
    return pts, ws


def _shape_key(et):
    return {3: "CPS3", 6: "CPS6", 4: "CPS4", 8: "CPS8"}[CAX_NODES[et]]


def _D4(E, nu):
    D3 = _iso_D3(E, nu)
    idx = [0, 1, 2, 3]
    return D3[np.ix_(idx, idx)]


def _B(N, gx, gy, r):
    n = len(N)
    B = np.zeros((4, 2 * n))
    B[0, 0::2] = gx
    B[1, 1::2] = gy
    B[2, 0::2] = N / r
    B[3, 0::2] = gy
    B[3, 1::2] = gx
    return B


def cax_element(et, xy, E, nu, rho=0.0, edge_pressure=None, body=None, need_mass=False):
    """body(r, z) -> (b_r, b_z) forca de corpo por unidade de volume."""
    n = CAX_NODES[et]
    sk = _shape_key(et)
    D = _D4(E, nu)
    nd = 2 * n
    Ke = np.zeros((nd, nd))
    Me = np.zeros((nd, nd)) if need_mass else None
    Fe = np.zeros(nd)
    if np.any(xy[:, 0] < -1e-12 * max(1.0, float(np.max(np.abs(xy))))):
        raise ValueError("no com raio x < 0; em CAX a coordenada x e o raio")
    pts, ws = _quad(et)
    for p, w in zip(pts, ws):
        N, gx, gy, detJ = _grad(sk, p[0], p[1], xy)
        r = float(N @ xy[:, 0])
        z = float(N @ xy[:, 1])
        if r <= 0.0:
            raise ValueError("ponto de integracao com raio nao positivo")
        B = _B(N, gx, gy, r)
        wgt = 2.0 * math.pi * r * detJ * w
        Ke += (B.T @ D @ B) * wgt
        if need_mass or body is not None:
            Nm = np.zeros((2, nd))
            Nm[0, 0::2] = N
            Nm[1, 1::2] = N
            if need_mass:
                Me += rho * (Nm.T @ Nm) * wgt
            if body is not None:
                Fe += rho * (Nm.T @ np.asarray(body(r, z), dtype=float)) * wgt
    if edge_pressure:
        edges = edges_of(sk)
        orient = 1.0 if signed_area(sk, xy) >= 0 else -1.0
        for face, pval in edge_pressure.items():
            k = int(face[1]) - 1
            if k < 0 or k >= len(edges):
                raise ValueError("aresta %s inexistente em %s" % (face, et))
            en = edges[k]
            quad_edge = len(en) == 3
            # CAX4R: o CCX expande em C3D8R e integra a pressao com 1 ponto (e_c3d.f).
            # Em aresta linear com pressao uniforme a resultante e preservada.
            g, w = _g1(3 if quad_edge else (1 if et == "CAX4R" else 2))
            for s, ww in zip(g, w):
                if quad_edge:
                    Ne = np.array([0.5 * s * (s - 1), 0.5 * s * (s + 1), 1 - s * s])
                    dNe = np.array([s - 0.5, s + 0.5, -2 * s])
                else:
                    Ne = np.array([0.5 * (1 - s), 0.5 * (1 + s)])
                    dNe = np.array([-0.5, 0.5])
                pe = xy[list(en)]
                tang = dNe @ pe
                jac = float(np.linalg.norm(tang))
                nout = orient * np.array([tang[1], -tang[0]]) / jac
                trac = -pval * nout
                r = float(Ne @ pe[:, 0])
                for a, ni in enumerate(en):
                    f = Ne[a] * 2.0 * math.pi * r * jac * ww
                    Fe[2 * ni] += trac[0] * f
                    Fe[2 * ni + 1] += trac[1] * f
    return Ke, Me, Fe


def cax_stress_strain(et, xy, ue, E, nu):
    sk = _shape_key(et)
    D = _D4(E, nu)
    s_acc = np.zeros(4)
    e_acc = np.zeros(4)
    wsum = 0.0
    pts, ws = _quad(et)
    for p, w in zip(pts, ws):
        N, gx, gy, detJ = _grad(sk, p[0], p[1], xy)
        r = float(N @ xy[:, 0])
        B = _B(N, gx, gy, r)
        eps = B @ ue
        sig = D @ eps
        ww = detJ * w * r
        s_acc += sig * ww
        e_acc += eps * ww
        wsum += ww
    s = s_acc / wsum
    e = e_acc / wsum
    # ordem CCX: sxx=s_rr, syy=s_zz, szz=s_tt, sxy=s_rz
    S = np.array([s[0], s[1], s[2], s[3], 0.0, 0.0])
    EE = np.array([e[0], e[1], e[2], e[3], 0.0, 0.0])
    return S, EE


def _sections(model):
    mat_by_name = {k.upper(): v for k, v in model.materials.items()}
    elset_by_name = {k.upper(): v for k, v in model.elsets.items()}
    out = {}
    for sname, mname in model.solid_sections.items():
        for eid in elset_by_name.get(sname.upper(), []):
            out.setdefault(int(eid), mat_by_name.get(mname.upper()))
    return out


def _loads(model, step):
    elset_by_name = {k.upper(): v for k, v in model.elsets.items()}
    edge = {}
    for dl in getattr(step, "dloads", []):
        face = dl.face.upper()
        ref = str(dl.elset).strip()
        eids = [int(ref)] if ref.lstrip("-").isdigit() else elset_by_name.get(ref.upper(), [])
        for eid in eids:
            d = edge.setdefault(int(eid), {})
            d[face] = d.get(face, 0.0) + float(dl.value)
    return edge, list(getattr(step, "body_loads", []) or [])


def _body_fn(body_loads):
    if not body_loads:
        return None

    def fn(r, z):
        b = np.zeros(2)
        for bl in body_loads:
            if bl.kind.upper() == "GRAV":
                b += float(bl.magnitude) * np.asarray(bl.direction[:2], dtype=float)
            elif bl.kind.upper() == "CENTRIF":
                # eixo de rotacao paralelo a y passando por (px, *, pz): distancia perpendicular
                px, _py, pz = bl.point
                d = math.hypot(r - px, pz)
                b[0] += float(bl.magnitude) * d * (1.0 if r >= px else -1.0)
        return b
    return fn


def _assemble(model, step, need_mass=False):
    nids = sorted(model.nodes.keys())
    idx = {n: i for i, n in enumerate(nids)}
    coords = np.array([[model.nodes[n].x, model.nodes[n].y, model.nodes[n].z] for n in nids], dtype=float)
    ndof = 2 * len(nids)
    sec = _sections(model)
    edge, body_loads = _loads(model, step)
    body = _body_fn(body_loads)
    dens = getattr(model, "density_resolution", None) or {}
    rho_map = dens.get("rho_by_element", {}) if isinstance(dens, dict) else {}
    rows, cols, vals = [], [], []
    mr, mc, mv = [], [], []
    F = np.zeros(ndof)
    meta = []
    for eid in sorted(model.elements):
        el = model.elements[eid]
        et = el.type.upper()
        enodes = [int(n) for n in el.nodes][:CAX_NODES[et]]
        eidx = [idx[n] for n in enodes]
        xy = coords[eidx][:, :2]
        mat = sec.get(eid)
        if mat is None:
            raise FCProfileError("Elemento axissimetrico {0} ({1}) sem *SOLID SECTION com material.".format(eid, et))
        E, nu = float(mat.E), float(mat.nu)
        rho = float(rho_map.get(eid, rho_map.get(str(eid), getattr(mat, "density", 0.0) or 0.0)) or 0.0)
        try:
            Ke, Me, Fe = cax_element(et, xy, E, nu, rho=rho, edge_pressure=edge.get(eid), body=body,
                                     need_mass=need_mass)
        except ValueError as exc:
            raise FCProfileError("Elemento axissimetrico {0} ({1}): {2} (verifique a ordem dos nos).".format(eid, et, exc))
        if et == "CAX4R":
            Ke = cax4r_stiffness(xy, E, nu)
        dofs = np.array([d for i in eidx for d in (2 * i, 2 * i + 1)], dtype=np.int32)
        m = len(dofs)
        rows.extend(np.repeat(dofs, m).tolist())
        cols.extend(np.tile(dofs, m).tolist())
        vals.extend(Ke.ravel().tolist())
        if need_mass:
            mr.extend(np.repeat(dofs, m).tolist())
            mc.extend(np.tile(dofs, m).tolist())
            mv.extend(Me.ravel().tolist())
        F[dofs] += Fe
        meta.append((eid, et, enodes, eidx, dofs, E, nu))
    for cl in getattr(step, "loads", []):
        # *CLOAD em CAX: forca total na volta de 360 graus (CCX divide por 180 e aplica no setor de 2 graus).
        if cl.node in idx and cl.dof in (1, 2):
            F[2 * idx[cl.node] + cl.dof - 1] += float(cl.value)
    K = sparse.coo_matrix((vals, (rows, cols)), shape=(ndof, ndof)).tocsc()
    M = sparse.coo_matrix((mv, (mr, mc)), shape=(ndof, ndof)).tocsc() if need_mass else None
    return nids, idx, coords, K, M, F, meta


def _bcs(step, idx):
    bc = {}
    for b in getattr(step, "boundary", []) or []:
        if b.node in idx and b.dof in (1, 2):
            bc[2 * idx[b.node] + b.dof - 1] = float(b.value)
    return bc


def _solve(K, F, bc):
    u = np.zeros(K.shape[0])
    if not bc:
        raise FCProfileError("Modelo axissimetrico sem condicoes de contorno (*BOUNDARY) para analise estatica.")
    fixed = np.array(sorted(bc), dtype=np.int32)
    uf = np.array([bc[d] for d in fixed])
    u[fixed] = uf
    mask = np.ones(K.shape[0], dtype=bool)
    mask[fixed] = False
    free = np.nonzero(mask)[0]
    if len(free):
        rhs = F[free] - K[free, :][:, fixed].dot(uf)
        sol = spsolve(K[free, :][:, free].tocsc(), rhs)
        if not np.all(np.isfinite(sol)):
            raise FCProfileError("Sistema axissimetrico singular ou mal condicionado (verifique os apoios).")
        u[free] = sol
    return u


_VTK = {3: 5, 6: 22, 4: 9, 8: 23}


def _write_vtu(path, coords, meta, pdata, cdata):
    from fc_plane2d import _write_vtu as w
    meta2 = [(m[0], _shape_key(m[1]), None, m[3]) for m in meta]
    w(path, coords, meta2, pdata, cdata)


def run_cax_static_step(model, step, output_base: str, debug: int = 0):
    mark_solver_started()
    nids, idx, coords, K, _M, F, meta = _assemble(model, step)
    bc = _bcs(step, idx)
    u = _solve(K, F, bc)
    R = K.dot(u) - F
    U = np.zeros((len(nids), 3))
    RF = np.zeros((len(nids), 3))
    U[:, 0] = u[0::2]
    U[:, 1] = u[1::2]
    for d in bc:
        RF[d // 2, d % 2] = R[d]
    S_list, E_list, rows = [], [], []
    for m in meta:
        eid, et, enodes, eidx, dofs, E, nu = m
        S, EE = cax_stress_strain(et, coords[eidx][:, :2], u[dofs], E, nu)
        S_list.append(S)
        E_list.append(EE)
        rows.append((eid, et, S, EE))
    S_arr = np.array(S_list)
    E_arr = np.array(E_list)
    vm = np.sqrt(0.5 * ((S_arr[:, 0] - S_arr[:, 1]) ** 2 + (S_arr[:, 1] - S_arr[:, 2]) ** 2 +
                        (S_arr[:, 2] - S_arr[:, 0]) ** 2) + 3.0 * S_arr[:, 3] ** 2)
    vtu = output_base + "_cax.vtu"
    _write_vtu(vtu, coords, meta, {"U": U, "RF": RF}, {"S": S_arr, "E": E_arr, "von_Mises": vm})
    ncsv = output_base + "_nodal.csv"
    with open(ncsv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["node_id", "ux", "uy", "uz", "rx", "ry", "rz", "rfx", "rfy", "rfz", "rmx", "rmy", "rmz"])
        for i, n in enumerate(nids):
            w.writerow([n, U[i, 0], U[i, 1], 0.0, 0, 0, 0, RF[i, 0], RF[i, 1], 0.0, 0, 0, 0])
    ecsv = output_base + "_elements.csv"
    with open(ecsv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["elem_id", "type", "sxx", "syy", "szz", "sxy", "sxz", "syz", "exx", "eyy", "ezz", "exy", "exz", "eyz"])
        for eid, et, S, EE in rows:
            w.writerow([eid, et, *S.tolist(), *EE.tolist()])
    umax = float(np.max(np.linalg.norm(U, axis=1))) if len(U) else 0.0
    extra = {
        "analysis": "static",
        "u_max": umax,
        "honored": ["U", "S", "E", "RF", "PRINCIPAL", "VON_MISES", "NOE"],
        "reactions": {"totals": RF.sum(axis=0).tolist(),
                      "applied_totals": [float(F[0::2].sum()), float(F[1::2].sum()), 0.0]},
        "solver_info": {"solver": "lu-cax-native", "formulation": "axissimetrico nativo (CAX), 2*pi*r",
                        "ndofs": int(K.shape[0])},
        "artifacts": [
            {"kind": "vtu", "path": vtu, "field": "U,RF,S,E,VON_MISES"},
            {"kind": "csv", "path": ncsv, "field": "U,RF"},
            {"kind": "csv", "path": ecsv, "field": "S,E"},
        ],
    }
    return {"u": u}, extra


def cax4r_stiffness(xy, E, nu):
    alpha = math.pi / 180.0
    dc, ds = math.cos(alpha), math.sin(alpha)
    xl = np.zeros((8, 3))
    for i in range(4):
        r, z = xy[i]
        xl[i] = (r * dc, z, -r * ds)
        xl[4 + i] = (r * dc, z, r * ds)
    K3 = c3d8r_mean_stiffness(xl, E, nu)
    T = np.zeros((24, 8))
    for i in range(4):
        for side, sgn in ((i, -1.0), (4 + i, 1.0)):
            T[3 * side, 2 * i] = dc
            T[3 * side + 1, 2 * i + 1] = 1.0
            T[3 * side + 2, 2 * i] = sgn * ds
    # setor de 2 graus = 1/180 da volta; escala para a volta completa (2*pi*r)
    return 180.0 * (T.T @ K3 @ T)
