"""Elementos 2D de estado plano nativos (Fase 11b): CPS (tensao plana) e CPE (deformacao plana).

O CCX 2.23 expande cada elemento 2D em um solido 3D de uma camada (gen3delem.f):
CPS3/CPE3 -> C3D6, CPS4/CPE4 -> C3D8, CPS4R/CPE4R -> C3D8R, CPS6/CPE6 -> C3D15,
CPS8/CPE8 -> C3D20, CPS8R/CPE8R -> C3D20R, com MPCs que impoem o estado plano.
Aqui a formulacao e a 2D classica (2 DOFs por no, ux e uy), com a espessura de
*SOLID SECTION (padrao 1, como no CCX).

Convencoes de *DLOAD (como no CCX/Abaqus para continuos 2D):
- P1..P4: pressao na aresta S1..S4; pressao positiva empurra para dentro do elemento.
- GRAV: rho * g * espessura * area.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np

PLANE_CPS = {"CPS3", "CPS4", "CPS4R", "CPS6", "CPS8", "CPS8R"}
PLANE_CPE = {"CPE3", "CPE4", "CPE4R", "CPE6", "CPE8", "CPE8R"}
PLANE_ELEMENTS = PLANE_CPS | PLANE_CPE
PLANE_NODES = {"CPS3": 3, "CPE3": 3, "CPS4": 4, "CPE4": 4, "CPS4R": 4, "CPE4R": 4,
               "CPS6": 6, "CPE6": 6, "CPS8": 8, "CPE8": 8, "CPS8R": 8, "CPE8R": 8}

_EDGES_QUAD = [(0, 1, 4), (1, 2, 5), (2, 3, 6), (3, 0, 7)]
_EDGES_QUAD4 = [(0, 1), (1, 2), (2, 3), (3, 0)]
_EDGES_TRI3 = [(0, 1), (1, 2), (2, 0)]
_EDGES_TRI6 = [(0, 1, 3), (1, 2, 4), (2, 0, 5)]


def plane_D(E: float, nu: float, plane_strain: bool) -> np.ndarray:
    if plane_strain:
        c = E / ((1.0 + nu) * (1.0 - 2.0 * nu))
        return c * np.array([
            [1.0 - nu, nu, 0.0],
            [nu, 1.0 - nu, 0.0],
            [0.0, 0.0, 0.5 * (1.0 - 2.0 * nu)],
        ])
    c = E / (1.0 - nu * nu)
    return c * np.array([
        [1.0, nu, 0.0],
        [nu, 1.0, 0.0],
        [0.0, 0.0, 0.5 * (1.0 - nu)],
    ])


def _g1(n):
    if n == 1:
        return np.array([0.0]), np.array([2.0])
    if n == 2:
        g = 1.0 / math.sqrt(3.0)
        return np.array([-g, g]), np.array([1.0, 1.0])
    g = math.sqrt(3.0 / 5.0)
    return np.array([-g, 0.0, g]), np.array([5.0 / 9.0, 8.0 / 9.0, 5.0 / 9.0])


def _shape_q4(xi, eta):
    N = 0.25 * np.array([(1 - xi) * (1 - eta), (1 + xi) * (1 - eta), (1 + xi) * (1 + eta), (1 - xi) * (1 + eta)])
    dx = 0.25 * np.array([-(1 - eta), (1 - eta), (1 + eta), -(1 + eta)])
    dy = 0.25 * np.array([-(1 - xi), -(1 + xi), (1 + xi), (1 - xi)])
    return N, dx, dy


def _shape_q8(xi, eta):
    N = np.array([
        0.25 * (1 - xi) * (1 - eta) * (-xi - eta - 1),
        0.25 * (1 + xi) * (1 - eta) * (xi - eta - 1),
        0.25 * (1 + xi) * (1 + eta) * (xi + eta - 1),
        0.25 * (1 - xi) * (1 + eta) * (-xi + eta - 1),
        0.5 * (1 - xi * xi) * (1 - eta),
        0.5 * (1 + xi) * (1 - eta * eta),
        0.5 * (1 - xi * xi) * (1 + eta),
        0.5 * (1 - xi) * (1 - eta * eta),
    ])
    dx = np.array([
        0.25 * (1 - eta) * (2 * xi + eta),
        0.25 * (1 - eta) * (2 * xi - eta),
        0.25 * (1 + eta) * (2 * xi + eta),
        0.25 * (1 + eta) * (2 * xi - eta),
        -xi * (1 - eta),
        0.5 * (1 - eta * eta),
        -xi * (1 + eta),
        -0.5 * (1 - eta * eta),
    ])
    dy = np.array([
        0.25 * (1 - xi) * (xi + 2 * eta),
        0.25 * (1 + xi) * (-xi + 2 * eta),
        0.25 * (1 + xi) * (xi + 2 * eta),
        0.25 * (1 - xi) * (-xi + 2 * eta),
        -0.5 * (1 - xi * xi),
        -(1 + xi) * eta,
        0.5 * (1 - xi * xi),
        -(1 - xi) * eta,
    ])
    return N, dx, dy


def _shape_t3(xi, eta):
    return np.array([1 - xi - eta, xi, eta]), np.array([-1.0, 1.0, 0.0]), np.array([-1.0, 0.0, 1.0])


def _shape_t6(xi, eta):
    L1, L2, L3 = 1 - xi - eta, xi, eta
    N = np.array([L1 * (2 * L1 - 1), L2 * (2 * L2 - 1), L3 * (2 * L3 - 1), 4 * L1 * L2, 4 * L2 * L3, 4 * L3 * L1])
    dx = np.array([1 - 4 * L1, 4 * L2 - 1, 0.0, 4 * (L1 - L2), 4 * L3, -4 * L3])
    dy = np.array([1 - 4 * L1, 0.0, 4 * L3 - 1, -4 * L2, 4 * L2, 4 * (L1 - L3)])
    return N, dx, dy


def _shape(et: str):
    return {3: _shape_t3, 6: _shape_t6, 4: _shape_q4, 8: _shape_q8}[PLANE_NODES[et]]


def quadrature(et: str):
    n = PLANE_NODES[et]
    reduced = et.endswith("R")
    pts, ws = [], []
    if n in (3, 6):
        if n == 3:
            return [np.array([1 / 3, 1 / 3])], [0.5]
        a, b = 1 / 6, 2 / 3
        return [np.array([a, a]), np.array([b, a]), np.array([a, b])], [1 / 6] * 3
    k = 1 if (n == 4 and reduced) else (2 if (n == 4 or reduced) else 3)
    g, w = _g1(k)
    for i in range(k):
        for j in range(k):
            pts.append(np.array([g[i], g[j]]))
            ws.append(w[i] * w[j])
    return pts, ws


def _B(dNdx: np.ndarray, dNdy: np.ndarray) -> np.ndarray:
    n = len(dNdx)
    B = np.zeros((3, 2 * n))
    B[0, 0::2] = dNdx
    B[1, 1::2] = dNdy
    B[2, 0::2] = dNdy
    B[2, 1::2] = dNdx
    return B


def _grad(et, xi, eta, xy):
    N, dx, dy = _shape(et)(xi, eta)
    J = np.array([[dx @ xy[:, 0], dx @ xy[:, 1]], [dy @ xy[:, 0], dy @ xy[:, 1]]])
    detJ = float(np.linalg.det(J))
    if detJ <= 0.0:
        raise ValueError("Jacobiano nao positivo")
    g = np.linalg.solve(J, np.vstack([dx, dy]))
    return N, g[0], g[1], detJ


def edges_of(et: str):
    n = PLANE_NODES[et]
    if n == 3:
        return _EDGES_TRI3
    if n == 6:
        return _EDGES_TRI6
    if n == 4:
        return _EDGES_QUAD4
    return _EDGES_QUAD


def signed_area(et: str, xy: np.ndarray) -> float:
    nc = 3 if PLANE_NODES[et] in (3, 6) else 4
    p = xy[:nc]
    return 0.5 * float(sum(p[i, 0] * p[(i + 1) % nc, 1] - p[(i + 1) % nc, 0] * p[i, 1] for i in range(nc)))


def plane_element(et: str, xy: np.ndarray, E: float, nu: float, t: float, rho: float = 0.0,
                  edge_pressure: Optional[Dict[str, float]] = None, grav: Optional[np.ndarray] = None,
                  need_mass: bool = False):
    n = PLANE_NODES[et]
    D = plane_D(E, nu, et.startswith("CPE"))
    nd = 2 * n
    Ke = np.zeros((nd, nd))
    Me = np.zeros((nd, nd)) if need_mass else None
    Fe = np.zeros(nd)
    pts, ws = quadrature(et)
    for p, w in zip(pts, ws):
        N, gx, gy, detJ = _grad(et, p[0], p[1], xy)
        B = _B(gx, gy)
        Ke += (B.T @ D @ B) * (t * detJ * w)
        if need_mass or grav is not None:
            Nm = np.zeros((2, nd))
            Nm[0, 0::2] = N
            Nm[1, 1::2] = N
            if need_mass:
                Me += rho * t * (Nm.T @ Nm) * detJ * w
            if grav is not None:
                Fe += rho * t * (Nm.T @ grav[:2]) * detJ * w
    if edge_pressure:
        edges = edges_of(et)
        orient = 1.0 if signed_area(et, xy) >= 0 else -1.0
        for face, pval in edge_pressure.items():
            k = int(face[1]) - 1
            if k < 0 or k >= len(edges):
                raise ValueError("aresta %s inexistente em %s" % (face, et))
            en = edges[k]
            quad_edge = len(en) == 3
            g, w = _g1(3 if quad_edge else 2)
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
                for a, ni in enumerate(en):
                    Fe[2 * ni] += Ne[a] * trac[0] * t * jac * ww
                    Fe[2 * ni + 1] += Ne[a] * trac[1] * t * jac * ww
    return Ke, Me, Fe


def plane_stress_strain(et: str, xy: np.ndarray, ue: np.ndarray, E: float, nu: float):
    D = plane_D(E, nu, et.startswith("CPE"))
    pts, ws = quadrature(et)
    s_acc = np.zeros(3)
    e_acc = np.zeros(3)
    wsum = 0.0
    for p, w in zip(pts, ws):
        N, gx, gy, detJ = _grad(et, p[0], p[1], xy)
        B = _B(gx, gy)
        eps = B @ ue
        sig = D @ eps
        s_acc += sig * detJ * w
        e_acc += eps * detJ * w
        wsum += detJ * w
    s = s_acc / wsum
    e = e_acc / wsum
    if et.startswith("CPE"):
        s33 = nu * (s[0] + s[1])
        e33 = 0.0
    else:
        s33 = 0.0
        e33 = -nu / E * (s[0] + s[1])
    S = np.array([s[0], s[1], s33, s[2], 0.0, 0.0])
    EE = np.array([e[0], e[1], e33, e[2], 0.0, 0.0])
    return S, EE


# ---------------------------------------------------------------------------
# Driver (montagem global, solucao e saidas)
# ---------------------------------------------------------------------------
import csv
import os

from scipy import sparse
from scipy.sparse.linalg import spsolve

from fc_profile import FCProfileError
from job_io import mark_solver_started


def is_plane_model(model) -> bool:
    types = {el.type.upper() for el in model.elements.values()}
    return bool(types) and all(t in PLANE_ELEMENTS for t in types)


def _section_thickness(model):
    """eid -> (espessura, material). Espessura padrao 1 quando *SOLID SECTION nao traz a linha de dados."""
    mat_by_name = {k.upper(): v for k, v in model.materials.items()}
    elset_by_name = {k.upper(): v for k, v in model.elsets.items()}
    thick = {k.upper(): v for k, v in (getattr(model, "solid_section_thickness", {}) or {}).items()}
    out = {}
    for sname, mname in model.solid_sections.items():
        mat = mat_by_name.get(mname.upper())
        t = thick.get(sname.upper(), 1.0)
        for eid in elset_by_name.get(sname.upper(), []):
            out.setdefault(int(eid), (float(t), mat))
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
    grav = None
    for bl in getattr(step, "body_loads", []):
        if bl.kind.upper() == "GRAV":
            g = float(bl.magnitude) * np.array(bl.direction, dtype=float)
            grav = g if grav is None else grav + g
    return edge, grav


def _assemble(model, step, need_mass=False):
    nids = sorted(model.nodes.keys())
    idx = {n: i for i, n in enumerate(nids)}
    coords = np.array([[model.nodes[n].x, model.nodes[n].y, model.nodes[n].z] for n in nids], dtype=float)
    ndof = 2 * len(nids)
    sec = _section_thickness(model)
    edge, grav = _loads(model, step)
    dens = getattr(model, "density_resolution", None) or {}
    rho_map = dens.get("rho_by_element", {}) if isinstance(dens, dict) else {}
    rows, cols, vals = [], [], []
    mr, mc, mv = [], [], []
    F = np.zeros(ndof)
    meta = []
    for eid in sorted(model.elements):
        el = model.elements[eid]
        et = el.type.upper()
        enodes = [int(n) for n in el.nodes]
        eidx = [idx[n] for n in enodes]
        xy = coords[eidx][:, :2]
        if eid not in sec or sec[eid][1] is None:
            raise FCProfileError("Elemento plano {0} ({1}) sem *SOLID SECTION com material.".format(eid, et))
        t, mat = sec[eid]
        E, nu = float(mat.E), float(mat.nu)
        rho = float(rho_map.get(eid, rho_map.get(str(eid), getattr(mat, "density", 0.0) or 0.0)) or 0.0)
        try:
            Ke, Me, Fe = plane_element(et, xy, E, nu, t, rho=rho, edge_pressure=edge.get(eid), grav=grav,
                                       need_mass=need_mass)
            if et in ("CPS4R", "CPE4R"):
                Ke = q4r_stiffness(et, xy, E, nu, t)
        except ValueError as exc:
            raise FCProfileError("Elemento plano {0} ({1}): {2} (verifique a ordem dos nos e se o elemento esta no plano x-y).".format(eid, et, exc))
        dofs = np.array([d for i in eidx for d in (2 * i, 2 * i + 1)], dtype=np.int32)
        rows.extend(np.repeat(dofs, ndof_e := len(dofs)).tolist())
        cols.extend(np.tile(dofs, len(dofs)).tolist())
        vals.extend(Ke.ravel().tolist())
        if need_mass:
            mr.extend(np.repeat(dofs, len(dofs)).tolist())
            mc.extend(np.tile(dofs, len(dofs)).tolist())
            mv.extend(Me.ravel().tolist())
        F[dofs] += Fe
        meta.append((eid, et, enodes, eidx, dofs, E, nu, t))
    for cl in getattr(step, "loads", []):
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
        raise FCProfileError("Modelo 2D sem condicoes de contorno (*BOUNDARY) para analise estatica.")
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
            raise FCProfileError("Sistema 2D singular ou mal condicionado (verifique os apoios).")
        u[free] = sol
    return u


_VTK = {3: 5, 6: 22, 4: 9, 8: 23}


def _write_vtu(path, coords, meta, pdata, cdata):
    conn, offs, types, acc = [], [], [], 0
    for m in meta:
        eidx = list(m[3])
        conn.extend(eidx)
        acc += len(eidx)
        offs.append(acc)
        types.append(_VTK[PLANE_NODES[m[1]]])

    def fmt(a):
        return " ".join("{0:.12g}".format(v) for v in np.asarray(a, dtype=float).ravel())

    L = ['<?xml version="1.0"?>', '<VTKFile type="UnstructuredGrid" version="0.1" byte_order="LittleEndian">',
         '  <UnstructuredGrid>', '    <Piece NumberOfPoints="{0}" NumberOfCells="{1}">'.format(len(coords), len(meta)),
         '      <Points>', '        <DataArray type="Float64" NumberOfComponents="3" format="ascii">',
         '          ' + fmt(coords), '        </DataArray>', '      </Points>', '      <Cells>',
         '        <DataArray type="Int32" Name="connectivity" format="ascii">', '          ' + " ".join(map(str, conn)),
         '        </DataArray>', '        <DataArray type="Int32" Name="offsets" format="ascii">',
         '          ' + " ".join(map(str, offs)), '        </DataArray>',
         '        <DataArray type="UInt8" Name="types" format="ascii">', '          ' + " ".join(map(str, types)),
         '        </DataArray>', '      </Cells>', '      <PointData>']
    for k, a in pdata.items():
        L.append('        <DataArray type="Float64" Name="{0}" NumberOfComponents="{1}" format="ascii">'.format(k, a.shape[1] if a.ndim > 1 else 1))
        L.append('          ' + fmt(a))
        L.append('        </DataArray>')
    L.append('      </PointData>')
    L.append('      <CellData>')
    for k, a in cdata.items():
        L.append('        <DataArray type="Float64" Name="{0}" NumberOfComponents="{1}" format="ascii">'.format(k, a.shape[1] if a.ndim > 1 else 1))
        L.append('          ' + fmt(a))
        L.append('        </DataArray>')
    L += ['      </CellData>', '    </Piece>', '  </UnstructuredGrid>', '</VTKFile>']
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def run_plane_static_step(model, step, output_base: str, debug: int = 0):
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
        eid, et, enodes, eidx, dofs, E, nu, t = m
        S, EE = plane_stress_strain(et, coords[eidx][:, :2], u[dofs], E, nu)
        S_list.append(S)
        E_list.append(EE)
        rows.append((eid, et, S, EE))
    S_arr = np.array(S_list)
    E_arr = np.array(E_list)
    vm = np.sqrt(0.5 * ((S_arr[:, 0] - S_arr[:, 1]) ** 2 + (S_arr[:, 1] - S_arr[:, 2]) ** 2 +
                        (S_arr[:, 2] - S_arr[:, 0]) ** 2) + 3.0 * S_arr[:, 3] ** 2)
    vtu = output_base + "_plane2d.vtu"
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
        "solver_info": {"solver": "lu-plane2d-native", "formulation": "estado plano 2D nativo (CPS/CPE)",
                        "ndofs": int(K.shape[0])},
        "artifacts": [
            {"kind": "vtu", "path": vtu, "field": "U,RF,S,E,VON_MISES"},
            {"kind": "csv", "path": ncsv, "field": "U,RF"},
            {"kind": "csv", "path": ecsv, "field": "S,E"},
        ],
    }
    return {"u": u}, extra


# ---------------------------------------------------------------------------
# CPS4R/CPE4R: reproducao da expansao do CCX (C3D8R de deformacao media com
# controle de hourglass de Flanagan-Belytschko, shape8hr.f/hgstiffness.f) e
# condensacao dos DOFs de espessura conforme os MPCs de gen3dfrom2d.f.
# ---------------------------------------------------------------------------
_HEX_NAT = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1],
                     [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], dtype=float)
_GB = np.array([[1, 1, 1, -1], [1, -1, -1, 1], [-1, -1, 1, -1], [-1, 1, -1, 1],
                [-1, -1, 1, 1], [-1, 1, -1, -1], [1, 1, 1, 1], [1, -1, -1, -1]], dtype=float)


def _hex_shape_deriv(xi, eta, ze):
    d = np.zeros((3, 8))
    for i, (a, b, c) in enumerate(_HEX_NAT):
        d[0, i] = a * (1 + b * eta) * (1 + c * ze) / 8
        d[1, i] = b * (1 + a * xi) * (1 + c * ze) / 8
        d[2, i] = c * (1 + a * xi) * (1 + b * eta) / 8
    return d


def _iso_D3(E, nu):
    lam = E * nu / ((1 + nu) * (1 - 2 * nu))
    mu = E / (2 * (1 + nu))
    D = np.zeros((6, 6))
    D[:3, :3] = lam
    D[0, 0] = D[1, 1] = D[2, 2] = lam + 2 * mu
    D[3, 3] = D[4, 4] = D[5, 5] = mu
    return D


def _B3(g):
    B = np.zeros((6, 24))
    for i in range(8):
        gx, gy, gz = g[:, i]
        B[0, 3 * i] = gx
        B[1, 3 * i + 1] = gy
        B[2, 3 * i + 2] = gz
        B[3, 3 * i] = gy
        B[3, 3 * i + 1] = gx
        B[4, 3 * i] = gz
        B[4, 3 * i + 2] = gx
        B[5, 3 * i + 1] = gz
        B[5, 3 * i + 2] = gy
    return B


def c3d8r_mean_stiffness(xl, E, nu):
    """Rigidez 24x24 do C3D8R do CCX: deformacao media (media 2x2x2) + hourglass."""
    gavg = np.zeros((3, 8))
    vol = 0.0
    gp, gw = _g1(2)
    for a in range(2):
        for b in range(2):
            for c in range(2):
                d = _hex_shape_deriv(gp[a], gp[b], gp[c])
                J = d @ xl
                detJ = float(np.linalg.det(J))
                gavg += np.linalg.solve(J, d) * detJ * gw[a] * gw[b] * gw[c]
                vol += detJ * gw[a] * gw[b] * gw[c]
    shp = gavg / vol  # derivadas medias (integrais de dN/dx)
    B = _B3(shp)
    D = _iso_D3(E, nu)
    K = B.T @ D @ B * vol
    # hourglass (shape8hr.f)
    S = shp.T @ xl.T  # sum(i,j)
    gs = _GB - S @ _GB
    a = 0.005 * float(np.sum(shp * shp) * vol)
    ahr = E * a  # hgstiffness.f: ahr = elas(1) * a, com elas(1) = E
    Kh = ahr * (gs @ gs.T)
    for i in range(8):
        for j in range(8):
            for c in range(3):
                K[3 * i + c, 3 * j + c] += Kh[i, j]
    return K


def q4r_expanded(et, xy, E, nu, t):
    """Rigidez 8x8 e transformacao T (24x8) dos DOFs 2D para os DOFs do C3D8R expandido."""
    xl = np.zeros((8, 3))
    xl[:4, :2] = xy
    xl[:4, 2] = -t / 2
    xl[4:, :2] = xy
    xl[4:, 2] = t / 2
    K3 = c3d8r_mean_stiffness(xl, E, nu)
    plane_stress = et.startswith("CPS")
    nd = 8 + (4 if plane_stress else 0)
    T = np.zeros((24, nd))
    for i in range(4):
        for side in (i, i + 4):
            T[3 * side, 2 * i] = 1.0
            T[3 * side + 1, 2 * i + 1] = 1.0
        if plane_stress:
            # w_baixo + w_cima = 0 (gen3dfrom2d.f); DOF extra = w_cima
            T[3 * (i + 4) + 2, 8 + i] = 1.0
            T[3 * i + 2, 8 + i] = -1.0
    return K3, T


def q4r_stiffness(et, xy, E, nu, t):
    K3, T = q4r_expanded(et, xy, E, nu, t)
    K = T.T @ K3 @ T
    if et.startswith("CPS"):
        Kaa = K[:8, :8]
        Kab = K[:8, 8:]
        Kbb = K[8:, 8:]
        K = Kaa - Kab @ np.linalg.solve(Kbb, Kab.T)
    return K
