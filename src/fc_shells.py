"""Formulações nativas de casca Reissner-Mindlin 3D (Fase 10, D4).

Elementos suportados (sem expansão para sólido):
- S3:  triângulo linear 3 nós, DSG3 (Discrete Shear Gap, sem shear locking).
- S4/S4R: quadrilátero bilinear 4 nós, MITC4 (Bathe-Dvorkin 1984, sem shear locking).
- S6:  triângulo quadrático 6 nós, quadratura interior 3 pontos.
- S8:  quadrilátero serendipity 8 nós, integração seletiva reduzida (3x3 memb/flex, 2x2 cis).
- S8R: quadrilátero serendipity 8 nós, integração reduzida 2x2.

6 DOFs globais por nó: (ux, uy, uz, rx, ry, rz).
Convenção de rotação (regra da mão direita):
  u(z) = u0 + z * (theta x e3)  =>  beta1 = theta2, beta2 = -theta1.
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy import sparse

KAPPA_SHEAR = 5.0 / 6.0
DRILLING_ALPHA = 1e-3  # Estabilização de drilling invariante a movimento de corpo rígido (Hughes-Brezzi)


def _gauss_1d(n: int) -> Tuple[np.ndarray, np.ndarray]:
    if n == 1:
        return np.array([0.0]), np.array([2.0])
    if n == 2:
        g = 1.0 / math.sqrt(3.0)
        return np.array([-g, g]), np.array([1.0, 1.0])
    if n == 3:
        g = math.sqrt(3.0 / 5.0)
        return np.array([-g, 0.0, g]), np.array([5.0 / 9.0, 8.0 / 9.0, 5.0 / 9.0])
    raise ValueError(f"Regra de Gauss 1D não suportada: {n}")


def _gauss_tri(n: int) -> Tuple[np.ndarray, np.ndarray]:
    if n == 1:
        return np.array([[1.0 / 3.0, 1.0 / 3.0]]), np.array([0.5])
    if n == 3:
        a, b = 1.0 / 6.0, 2.0 / 3.0
        return np.array([[a, a], [b, a], [a, b]]), np.array([1.0 / 6.0, 1.0 / 6.0, 1.0 / 6.0])
    raise ValueError(f"Regra de Gauss triangular não suportada: {n}")


def _shape_q4(xi: float, eta: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    N = 0.25 * np.array([
        (1.0 - xi) * (1.0 - eta),
        (1.0 + xi) * (1.0 - eta),
        (1.0 + xi) * (1.0 + eta),
        (1.0 - xi) * (1.0 + eta),
    ])
    dN_dxi = 0.25 * np.array([-(1.0 - eta), (1.0 - eta), (1.0 + eta), -(1.0 + eta)])
    dN_deta = 0.25 * np.array([-(1.0 - xi), -(1.0 + xi), (1.0 + xi), (1.0 - xi)])
    return N, dN_dxi, dN_deta


def _shape_q8(xi: float, eta: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    N = np.array([
        0.25 * (1.0 - xi) * (1.0 - eta) * (-xi - eta - 1.0),
        0.25 * (1.0 + xi) * (1.0 - eta) * (xi - eta - 1.0),
        0.25 * (1.0 + xi) * (1.0 + eta) * (xi + eta - 1.0),
        0.25 * (1.0 - xi) * (1.0 + eta) * (-xi + eta - 1.0),
        0.5 * (1.0 - xi * xi) * (1.0 - eta),
        0.5 * (1.0 + xi) * (1.0 - eta * eta),
        0.5 * (1.0 - xi * xi) * (1.0 + eta),
        0.5 * (1.0 - xi) * (1.0 - eta * eta),
    ])
    dN_dxi = np.array([
        0.25 * (1.0 - eta) * (2.0 * xi + eta),
        0.25 * (1.0 - eta) * (2.0 * xi - eta),
        0.25 * (1.0 + eta) * (2.0 * xi + eta),
        0.25 * (1.0 + eta) * (2.0 * xi - eta),
        -xi * (1.0 - eta),
        0.5 * (1.0 - eta * eta),
        -xi * (1.0 + eta),
        -0.5 * (1.0 - eta * eta),
    ])
    dN_deta = np.array([
        0.25 * (1.0 - xi) * (xi + 2.0 * eta),
        0.25 * (1.0 + xi) * (-xi + 2.0 * eta),
        0.25 * (1.0 + xi) * (xi + 2.0 * eta),
        0.25 * (1.0 - xi) * (-xi + 2.0 * eta),
        -0.5 * (1.0 - xi * xi),
        -(1.0 + xi) * eta,
        0.5 * (1.0 - xi * xi),
        -(1.0 - xi) * eta,
    ])
    return N, dN_dxi, dN_deta


def _shape_t3(xi: float, eta: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    N = np.array([1.0 - xi - eta, xi, eta])
    dN_dxi = np.array([-1.0, 1.0, 0.0])
    dN_deta = np.array([-1.0, 0.0, 1.0])
    return N, dN_dxi, dN_deta


def _shape_t6(xi: float, eta: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    L1 = 1.0 - xi - eta
    L2 = xi
    L3 = eta
    N = np.array([
        L1 * (2.0 * L1 - 1.0),
        L2 * (2.0 * L2 - 1.0),
        L3 * (2.0 * L3 - 1.0),
        4.0 * L1 * L2,
        4.0 * L2 * L3,
        4.0 * L3 * L1,
    ])
    dN_dxi = np.array([
        1.0 - 4.0 * L1,
        4.0 * L2 - 1.0,
        0.0,
        4.0 * (L1 - L2),
        4.0 * L3,
        -4.0 * L3,
    ])
    dN_deta = np.array([
        1.0 - 4.0 * L1,
        0.0,
        4.0 * L3 - 1.0,
        -4.0 * L2,
        4.0 * L2,
        4.0 * (L1 - L3),
    ])
    return N, dN_dxi, dN_deta


def _plane_stress_D(E: float, nu: float) -> np.ndarray:
    c = E / (1.0 - nu * nu)
    return c * np.array([
        [1.0, nu, 0.0],
        [nu, 1.0, 0.0],
        [0.0, 0.0, 0.5 * (1.0 - nu)],
    ])


def _frame_from_tangents(g1: np.ndarray, g2: np.ndarray, ref_normal: Optional[np.ndarray] = None) -> np.ndarray:
    """Retorna matriz Q (3x3) cujas linhas são [e1, e2, e3] ortonormais."""
    n = np.cross(g1, g2)
    nn = float(np.linalg.norm(n))
    if nn < 1e-14:
        raise ValueError("Elemento de casca degenerado (área nula).")
    e3 = n / nn
    if ref_normal is not None:
        rn = np.asarray(ref_normal, dtype=float)
        rn_norm = float(np.linalg.norm(rn))
        if rn_norm > 1e-14:
            rn = rn / rn_norm
            if float(np.dot(e3, rn)) < 0.0:
                e3 = -e3
            else:
                e3 = rn
    e1 = g1 - float(np.dot(g1, e3)) * e3
    e1n = float(np.linalg.norm(e1))
    if e1n < 1e-14:
        cand = np.array([1.0, 0.0, 0.0]) if abs(e3[0]) < 0.9 else np.array([0.0, 1.0, 0.0])
        e1 = cand - float(np.dot(cand, e3)) * e3
        e1n = float(np.linalg.norm(e1))
    e1 = e1 / e1n
    e2 = np.cross(e3, e1)
    e2 /= float(np.linalg.norm(e2))
    return np.vstack([e1, e2, e3])


def _block_transform(Q: np.ndarray, n_nodes: int) -> np.ndarray:
    """Matriz de rotação global -> local (6*n x 6*n) para um frame Q (3x3)."""
    T = np.zeros((6 * n_nodes, 6 * n_nodes))
    for i in range(n_nodes):
        b = 6 * i
        T[b:b + 3, b:b + 3] = Q
        T[b + 3:b + 6, b + 3:b + 6] = Q
    return T


def _s3_dsg3_element(
    coords: np.ndarray, E: float, nu: float, t: float, rho: float = 0.0,
    pressure: float = 0.0, grav: Optional[np.ndarray] = None,
    ref_normal: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Elemento S3 nativo com DSG3 (sem shear locking)."""
    g1 = coords[1] - coords[0]
    g2 = coords[2] - coords[0]
    Q = _frame_from_tangents(g1, g2, ref_normal=ref_normal)
    orig = coords[0]
    xy = (coords - orig) @ Q[:2].T  # (3, 2)
    x1, y1 = xy[0]
    x2, y2 = xy[1]
    x3, y3 = xy[2]
    a1, a2 = x2 - x1, y2 - y1
    a4, a3 = x3 - x1, y3 - y1
    detJ = a1 * a3 - a2 * a4
    area = 0.5 * abs(detJ)
    if area < 1e-16:
        raise ValueError("Elemento S3 degenerado (área nula).")

    # Derivadas cartesianas locais das funções de forma lineares
    dN_dx = np.array([y2 - y3, y3 - y1, y1 - y2]) / detJ
    dN_dy = np.array([x3 - x2, x1 - x3, x2 - x1]) / detJ

    D0 = _plane_stress_D(E, nu)
    Dm = t * D0
    Db = (t ** 3 / 12.0) * D0
    G = E / (2.0 * (1.0 + nu))
    h2_e = 2.0 * area
    alpha_s3 = (t * t) / (t * t + 0.1 * h2_e)
    Ds = alpha_s3 * KAPPA_SHEAR * G * t * np.eye(2)

    # Local DOFs per node: [u1, u2, w, th1, th2, th3]
    Bm = np.zeros((3, 18))
    Bb = np.zeros((3, 18))
    for i in range(3):
        c = 6 * i
        Bm[0, c + 0] = dN_dx[i]
        Bm[1, c + 1] = dN_dy[i]
        Bm[2, c + 0] = dN_dy[i]
        Bm[2, c + 1] = dN_dx[i]
        # beta1 = th2, beta2 = -th1
        Bb[0, c + 4] = dN_dx[i]
        Bb[1, c + 3] = -dN_dy[i]
        Bb[2, c + 4] = dN_dy[i]
        Bb[2, c + 3] = -dN_dx[i]

    # DSG3 shear strain in parametric coords [gamma_xi, gamma_eta]
    # gamma_xi = (w2 - w1) + 0.5*a1*(th2_1 + th2_2) - 0.5*a2*(th1_1 + th1_2)
    # gamma_eta = (w3 - w1) + 0.5*a4*(th2_1 + th2_3) - 0.5*a3*(th1_1 + th1_3)
    B_par = np.zeros((2, 18))
    # row 0 (xi)
    B_par[0, 2] = -1.0
    B_par[0, 8] = 1.0
    B_par[0, 4] = 0.5 * a1
    B_par[0, 10] = 0.5 * a1
    B_par[0, 3] = -0.5 * a2
    B_par[0, 9] = -0.5 * a2
    # row 1 (eta)
    B_par[1, 2] = -1.0
    B_par[1, 14] = 1.0
    B_par[1, 4] = 0.5 * a4
    B_par[1, 16] = 0.5 * a4
    B_par[1, 3] = -0.5 * a3
    B_par[1, 15] = -0.5 * a3

    J = np.array([[a1, a2], [a4, a3]])
    Bs = np.linalg.solve(J, B_par)

    # Hughes-Brezzi drilling stabilization (invariant to rigid body rotation)
    # omega_z = 0.5 * (du2/dx - du1/dy)
    B_drill = np.zeros((3, 18))
    for i in range(3):
        c = 6 * i
        B_drill[i, c + 5] = 1.0
        for j in range(3):
            cj = 6 * j
            B_drill[i, cj + 1] -= 0.5 * dN_dx[j]
            B_drill[i, cj + 0] += 0.5 * dN_dy[j]

    Ke_loc = (
        area * (Bm.T @ Dm @ Bm + Bb.T @ Db @ Bb + Bs.T @ Ds @ Bs)
        + (DRILLING_ALPHA * G * t * area / 3.0) * (B_drill.T @ B_drill)
    )

    # Consistent mass matrix in local frame
    Me_loc = np.zeros((18, 18))
    if rho > 0.0:
        # int_A N_i N_j dA = (area/12) * (1 + delta_ij)
        mt = rho * t
        mr = rho * (t ** 3) / 12.0
        for i in range(3):
            for j in range(3):
                fac = (area / 12.0) * (2.0 if i == j else 1.0)
                bi, bj = 6 * i, 6 * j
                for d in range(3):
                    Me_loc[bi + d, bj + d] = mt * fac
                Me_loc[bi + 3, bj + 3] = mr * fac
                Me_loc[bi + 4, bj + 4] = mr * fac
                Me_loc[bi + 5, bj + 5] = 1e-4 * mr * fac

    # Load vector in global frame
    Fe_glob = np.zeros(18)
    if pressure != 0.0:
        f_node = (pressure * area / 3.0) * Q[2]
        for i in range(3):
            Fe_glob[6 * i:6 * i + 3] += f_node
    if grav is not None and rho > 0.0:
        f_node = (rho * t * area / 3.0) * grav
        for i in range(3):
            Fe_glob[6 * i:6 * i + 3] += f_node

    T = _block_transform(Q, 3)
    Ke = T.T @ Ke_loc @ T
    Me = T.T @ Me_loc @ T
    return Ke, Me, Fe_glob, Q


def _s4_mitc4_element(
    coords: np.ndarray, E: float, nu: float, t: float, rho: float = 0.0,
    pressure: float = 0.0, grav: Optional[np.ndarray] = None,
    ref_normal: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Elemento S4/S4R nativo com formulação MITC4 (Bathe-Dvorkin 1984)."""
    d13 = coords[2] - coords[0]
    d24 = coords[3] - coords[1]
    Q = _frame_from_tangents(d13, d24, ref_normal=ref_normal)
    # Orient e1 along edge 1->2 projected on plane for consistent local stress axes
    e12 = coords[1] - coords[0]
    e12_p = e12 - float(np.dot(e12, Q[2])) * Q[2]
    if float(np.linalg.norm(e12_p)) > 1e-14:
        e1 = e12_p / float(np.linalg.norm(e12_p))
        e2 = np.cross(Q[2], e1)
        Q = np.vstack([e1, e2, Q[2]])

    center = coords.mean(axis=0)
    xy = (coords - center) @ Q[:2].T  # (4, 2)

    D0 = _plane_stress_D(E, nu)
    Dm = t * D0
    Db = (t ** 3 / 12.0) * D0
    G = E / (2.0 * (1.0 + nu))
    Ds = KAPPA_SHEAR * G * t * np.eye(2)

    # MITC4 tying points:
    # A=(0,-1) edge 0->1, C=(0,1) edge 3->2, D=(-1,0) edge 0->3, B=(1,0) edge 1->2
    # gamma_xi_A = 0.5*(w1-w0) + 0.25*(x1-x0)*(th2_0+th2_1) - 0.25*(y1-y0)*(th1_0+th1_1)
    def _edge_gamma(i0: int, i1: int) -> np.ndarray:
        row = np.zeros(24)
        dx = xy[i1, 0] - xy[i0, 0]
        dy = xy[i1, 1] - xy[i0, 1]
        row[6 * i0 + 2] = -0.5
        row[6 * i1 + 2] = 0.5
        row[6 * i0 + 4] = 0.25 * dx
        row[6 * i1 + 4] = 0.25 * dx
        row[6 * i0 + 3] = -0.25 * dy
        row[6 * i1 + 3] = -0.25 * dy
        return row

    g_A = _edge_gamma(0, 1)
    g_C = _edge_gamma(3, 2)
    g_D = _edge_gamma(0, 3)
    g_B = _edge_gamma(1, 2)

    gp, gw = _gauss_1d(2)
    Ke_loc = np.zeros((24, 24))
    Me_loc = np.zeros((24, 24))
    Fe_glob = np.zeros(24)

    for ix, xi in enumerate(gp):
        for iy, eta in enumerate(gp):
            w_gp = gw[ix] * gw[iy]
            N, dN_dxi, dN_deta = _shape_q4(xi, eta)
            J = np.array([
                [float(dN_dxi @ xy[:, 0]), float(dN_dxi @ xy[:, 1])],
                [float(dN_deta @ xy[:, 0]), float(dN_deta @ xy[:, 1])],
            ])
            detJ = float(np.linalg.det(J))
            if detJ <= 1e-16:
                raise ValueError("Elemento S4 com Jacobiano não positivo.")
            invJ = np.linalg.inv(J)
            dN_dxy = invJ @ np.vstack([dN_dxi, dN_deta])
            dN_dx, dN_dy = dN_dxy[0], dN_dxy[1]
            dA = detJ * w_gp

            Bm = np.zeros((3, 24))
            Bb = np.zeros((3, 24))
            B_drill = np.zeros((1, 24))
            for i in range(4):
                c = 6 * i
                Bm[0, c + 0] = dN_dx[i]
                Bm[1, c + 1] = dN_dy[i]
                Bm[2, c + 0] = dN_dy[i]
                Bm[2, c + 1] = dN_dx[i]
                Bb[0, c + 4] = dN_dx[i]
                Bb[1, c + 3] = -dN_dy[i]
                Bb[2, c + 4] = dN_dy[i]
                Bb[2, c + 3] = -dN_dx[i]
                B_drill[0, c + 5] = N[i]
                B_drill[0, c + 1] -= 0.5 * dN_dx[i]
                B_drill[0, c + 0] += 0.5 * dN_dy[i]

            g_xi = 0.5 * (1.0 - eta) * g_A + 0.5 * (1.0 + eta) * g_C
            g_eta = 0.5 * (1.0 - xi) * g_D + 0.5 * (1.0 + xi) * g_B
            Bs = invJ @ np.vstack([g_xi, g_eta])

            Ke_loc += dA * (
                Bm.T @ Dm @ Bm
                + Bb.T @ Db @ Bb
                + Bs.T @ Ds @ Bs
                + (DRILLING_ALPHA * G * t) * (B_drill.T @ B_drill)
            )

            if rho > 0.0:
                mt = rho * t * dA
                mr = rho * (t ** 3 / 12.0) * dA
                NN = np.outer(N, N)
                for i in range(4):
                    for j in range(4):
                        bi, bj = 6 * i, 6 * j
                        v_t = mt * NN[i, j]
                        v_r = mr * NN[i, j]
                        Me_loc[bi + 0, bj + 0] += v_t
                        Me_loc[bi + 1, bj + 1] += v_t
                        Me_loc[bi + 2, bj + 2] += v_t
                        Me_loc[bi + 3, bj + 3] += v_r
                        Me_loc[bi + 4, bj + 4] += v_r
                        Me_loc[bi + 5, bj + 5] += 1e-4 * v_r

            if pressure != 0.0:
                for i in range(4):
                    Fe_glob[6 * i:6 * i + 3] += (pressure * N[i] * dA) * Q[2]
            if grav is not None and rho > 0.0:
                for i in range(4):
                    Fe_glob[6 * i:6 * i + 3] += (rho * t * N[i] * dA) * grav

    T = _block_transform(Q, 4)
    return T.T @ Ke_loc @ T, T.T @ Me_loc @ T, Fe_glob, Q


def _curved_iso_shell_element(
    etype: str, coords: np.ndarray, E: float, nu: float, t: float, rho: float = 0.0,
    pressure: float = 0.0, grav: Optional[np.ndarray] = None,
    ref_normal: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Elementos de casca quadráticos curvos S6, S8 (SRI 3x3/2x2) e S8R (2x2)."""
    n_nodes = coords.shape[0]
    ndof = 6 * n_nodes
    D0 = _plane_stress_D(E, nu)
    Dm = t * D0
    Db = (t ** 3 / 12.0) * D0
    G = E / (2.0 * (1.0 + nu))
    Ds = KAPPA_SHEAR * G * t * np.eye(2)

    Ke = np.zeros((ndof, ndof))
    Me = np.zeros((ndof, ndof))
    Fe = np.zeros(ndof)

    if etype == "S6":
        pts_mb, wts_mb = _gauss_tri(3)
        pts_sh, wts_sh = pts_mb, wts_mb
        shape_fn = _shape_t6
        same_rule = True
        xi_c, eta_c = 1.0 / 3.0, 1.0 / 3.0
        # Estabilização de cisalhamento Lyly-Stenberg para S6 fino
        e_area = 0.5 * float(np.linalg.norm(np.cross(coords[1] - coords[0], coords[2] - coords[0])))
        Ds = ((t * t) / (t * t + 0.05 * 2.0 * e_area)) * Ds
    elif etype == "S8R":
        gp, gw = _gauss_1d(2)
        pts_mb = np.array([[x, y] for x in gp for y in gp])
        wts_mb = np.array([wx * wy for wx in gw for wy in gw])
        pts_sh, wts_sh = pts_mb, wts_mb
        shape_fn = _shape_q8
        same_rule = True
        xi_c, eta_c = 0.0, 0.0
    elif etype == "S8":
        gp3, gw3 = _gauss_1d(3)
        pts_mb = np.array([[x, y] for x in gp3 for y in gp3])
        wts_mb = np.array([wx * wy for wx in gw3 for wy in gw3])
        gp2, gw2 = _gauss_1d(2)
        pts_sh = np.array([[x, y] for x in gp2 for y in gp2])
        wts_sh = np.array([wx * wy for wx in gw2 for wy in gw2])
        shape_fn = _shape_q8
        same_rule = False
        xi_c, eta_c = 0.0, 0.0
    else:
        raise ValueError(f"Tipo de casca não suportado: {etype}")

    def _eval_gp(xi: float, eta: float):
        N, dN_dxi, dN_deta = shape_fn(xi, eta)
        g1 = dN_dxi @ coords
        g2 = dN_deta @ coords
        Q = _frame_from_tangents(g1, g2, ref_normal=ref_normal)
        J = np.array([
            [float(np.dot(g1, Q[0])), float(np.dot(g1, Q[1]))],
            [float(np.dot(g2, Q[0])), float(np.dot(g2, Q[1]))],
        ])
        detJ = float(np.linalg.det(J))
        if detJ <= 1e-16:
            raise ValueError(f"Elemento {etype} com Jacobiano não positivo.")
        invJ = np.linalg.inv(J)
        dN_dxy = invJ @ np.vstack([dN_dxi, dN_deta])
        return N, dN_dxy[0], dN_dxy[1], detJ, Q

    # Membrane + bending + drilling + mass + load
    for (xi, eta), wt in zip(pts_mb, wts_mb):
        N, dN_dx, dN_dy, detJ, Q = _eval_gp(float(xi), float(eta))
        dA = detJ * float(wt)
        T = _block_transform(Q, n_nodes)

        Bm = np.zeros((3, ndof))
        Bb = np.zeros((3, ndof))
        Bs = np.zeros((2, ndof))
        B_drill = np.zeros((1, ndof))
        for i in range(n_nodes):
            c = 6 * i
            Bm[0, c + 0] = dN_dx[i]
            Bm[1, c + 1] = dN_dy[i]
            Bm[2, c + 0] = dN_dy[i]
            Bm[2, c + 1] = dN_dx[i]
            Bb[0, c + 4] = dN_dx[i]
            Bb[1, c + 3] = -dN_dy[i]
            Bb[2, c + 4] = dN_dy[i]
            Bb[2, c + 3] = -dN_dx[i]
            if same_rule:
                Bs[0, c + 2] = dN_dx[i]
                Bs[0, c + 4] = N[i]
                Bs[1, c + 2] = dN_dy[i]
                Bs[1, c + 3] = -N[i]
            B_drill[0, c + 5] = N[i]
            B_drill[0, c + 1] -= 0.5 * dN_dx[i]
            B_drill[0, c + 0] += 0.5 * dN_dy[i]

        K_loc = (
            Bm.T @ Dm @ Bm
            + Bb.T @ Db @ Bb
            + (DRILLING_ALPHA * G * t) * (B_drill.T @ B_drill)
        )
        if same_rule:
            K_loc += Bs.T @ Ds @ Bs
        Ke += dA * (T.T @ K_loc @ T)

        if rho > 0.0:
            mt = rho * t * dA
            mr = rho * (t ** 3 / 12.0) * dA
            NN = np.outer(N, N)
            M_loc = np.zeros((ndof, ndof))
            for i in range(n_nodes):
                for j in range(n_nodes):
                    bi, bj = 6 * i, 6 * j
                    v_t = mt * NN[i, j]
                    v_r = mr * NN[i, j]
                    M_loc[bi + 0, bj + 0] = v_t
                    M_loc[bi + 1, bj + 1] = v_t
                    M_loc[bi + 2, bj + 2] = v_t
                    M_loc[bi + 3, bj + 3] = v_r
                    M_loc[bi + 4, bj + 4] = v_r
                    M_loc[bi + 5, bj + 5] = 1e-4 * v_r
            Me += T.T @ M_loc @ T

        if pressure != 0.0:
            for i in range(n_nodes):
                Fe[6 * i:6 * i + 3] += (pressure * N[i] * dA) * Q[2]
        if grav is not None and rho > 0.0:
            for i in range(n_nodes):
                Fe[6 * i:6 * i + 3] += (rho * t * N[i] * dA) * grav

    # Reduced shear integration for S8
    if not same_rule:
        for (xi, eta), wt in zip(pts_sh, wts_sh):
            N, dN_dx, dN_dy, detJ, Q = _eval_gp(float(xi), float(eta))
            dA = detJ * float(wt)
            T = _block_transform(Q, n_nodes)
            Bs = np.zeros((2, ndof))
            for i in range(n_nodes):
                c = 6 * i
                Bs[0, c + 2] = dN_dx[i]
                Bs[0, c + 4] = N[i]
                Bs[1, c + 2] = dN_dy[i]
                Bs[1, c + 3] = -N[i]
            Ke += dA * (T.T @ (Bs.T @ Ds @ Bs) @ T)

    _, _, _, _, Q_c = _eval_gp(xi_c, eta_c)
    return Ke, Me, Fe, Q_c


def shell_element_matrices(
    etype: str, coords: np.ndarray, E: float, nu: float, t: float,
    rho: float = 0.0, pressure: float = 0.0, grav: Optional[np.ndarray] = None,
    ref_normal: Optional[np.ndarray] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Despacha matrizes (Ke, Me, Fe, Q_center) para qualquer elemento de casca suportado."""
    et = etype.upper()
    if et == "S3":
        return _s3_dsg3_element(coords, E, nu, t, rho=rho, pressure=pressure, grav=grav, ref_normal=ref_normal)
    if et in ("S4", "S4R"):
        return _s4_mitc4_element(coords, E, nu, t, rho=rho, pressure=pressure, grav=grav, ref_normal=ref_normal)
    if et in ("S6", "S8", "S8R"):
        return _curved_iso_shell_element(et, coords, E, nu, t, rho=rho, pressure=pressure, grav=grav, ref_normal=ref_normal)
    raise ValueError(f"Elemento de casca não suportado: {etype}")


def shell_element_stresses_and_kg(
    etype: str, coords: np.ndarray, u_elem_glob: np.ndarray,
    E: float, nu: float, t: float, ref_normal: Optional[np.ndarray] = None,
    need_kg: bool = False,
) -> Dict[str, np.ndarray]:
    """Calcula tensões globais 3x3 (6 comp. Voigt) nas faces superior/inferior/média e Kg opcional."""
    et = etype.upper()
    n_nodes = coords.shape[0]
    D0 = _plane_stress_D(E, nu)

    if et == "S3":
        xi_c, eta_c = 1.0 / 3.0, 1.0 / 3.0
        shape_fn = _shape_t3
        pts_kg, wts_kg = _gauss_tri(1)
    elif et in ("S4", "S4R"):
        xi_c, eta_c = 0.0, 0.0
        shape_fn = _shape_q4
        gp, gw = _gauss_1d(2)
        pts_kg = np.array([[x, y] for x in gp for y in gp])
        wts_kg = np.array([wx * wy for wx in gw for wy in gw])
    elif et == "S6":
        xi_c, eta_c = 1.0 / 3.0, 1.0 / 3.0
        shape_fn = _shape_t6
        pts_kg, wts_kg = _gauss_tri(3)
    else:
        xi_c, eta_c = 0.0, 0.0
        shape_fn = _shape_q8
        gp, gw = _gauss_1d(2)
        pts_kg = np.array([[x, y] for x in gp for y in gp])
        wts_kg = np.array([wx * wy for wx in gw for wy in gw])

    def _eval_center(xi: float, eta: float):
        N, dN_dxi, dN_deta = shape_fn(xi, eta)
        g1 = dN_dxi @ coords
        g2 = dN_deta @ coords
        Q = _frame_from_tangents(g1, g2, ref_normal=ref_normal)
        J = np.array([
            [float(np.dot(g1, Q[0])), float(np.dot(g1, Q[1]))],
            [float(np.dot(g2, Q[0])), float(np.dot(g2, Q[1]))],
        ])
        detJ = float(np.linalg.det(J))
        invJ = np.linalg.inv(J)
        dN_dxy = invJ @ np.vstack([dN_dxi, dN_deta])
        return N, dN_dxy[0], dN_dxy[1], detJ, Q

    N, dN_dx, dN_dy, _, Q = _eval_center(xi_c, eta_c)
    T = _block_transform(Q, n_nodes)
    u_loc = T @ u_elem_glob

    eps_m = np.zeros(3)
    kappa = np.zeros(3)
    for i in range(n_nodes):
        c = 6 * i
        u1, u2, th1, th2 = u_loc[c + 0], u_loc[c + 1], u_loc[c + 3], u_loc[c + 4]
        eps_m[0] += dN_dx[i] * u1
        eps_m[1] += dN_dy[i] * u2
        eps_m[2] += dN_dy[i] * u1 + dN_dx[i] * u2
        kappa[0] += dN_dx[i] * th2
        kappa[1] += -dN_dy[i] * th1
        kappa[2] += dN_dy[i] * th2 - dN_dx[i] * th1

    def _to_global_voigt(sig2d: np.ndarray) -> np.ndarray:
        S_loc = np.array([
            [sig2d[0], sig2d[2], 0.0],
            [sig2d[2], sig2d[1], 0.0],
            [0.0, 0.0, 0.0],
        ])
        S_glob = Q.T @ S_loc @ Q
        return np.array([
            S_glob[0, 0], S_glob[1, 1], S_glob[2, 2],
            S_glob[0, 1], S_glob[1, 2], S_glob[0, 2],
        ])

    def _vm(sig2d: np.ndarray) -> float:
        s1, s2, t12 = sig2d
        return float(math.sqrt(max(0.0, s1 * s1 - s1 * s2 + s2 * s2 + 3.0 * t12 * t12)))

    sig_mid_2d = D0 @ eps_m
    sig_top_2d = D0 @ (eps_m + 0.5 * t * kappa)
    sig_bot_2d = D0 @ (eps_m - 0.5 * t * kappa)

    out = {
        "S_mid": _to_global_voigt(sig_mid_2d),
        "S_top": _to_global_voigt(sig_top_2d),
        "S_bot": _to_global_voigt(sig_bot_2d),
        "VM_mid": np.array([_vm(sig_mid_2d)]),
        "VM_top": np.array([_vm(sig_top_2d)]),
        "VM_bot": np.array([_vm(sig_bot_2d)]),
    }

    if need_kg:
        ndof = 6 * n_nodes
        Kg = np.zeros((ndof, ndof))
        for (xi, eta), wt in zip(pts_kg, wts_kg):
            _, dx_i, dy_i, detJ, Qg = _eval_center(float(xi), float(eta))
            Tg = _block_transform(Qg, n_nodes)
            ug_loc = Tg @ u_elem_glob
            em = np.zeros(3)
            for i in range(n_nodes):
                c = 6 * i
                em[0] += dx_i[i] * ug_loc[c + 0]
                em[1] += dy_i[i] * ug_loc[c + 1]
                em[2] += dy_i[i] * ug_loc[c + 0] + dx_i[i] * ug_loc[c + 1]
            N_res = t * (D0 @ em)  # [N11, N22, N12]
            Nmat = np.array([[N_res[0], N_res[2]], [N_res[2], N_res[1]]])
            G_w = np.zeros((2, ndof))
            for i in range(n_nodes):
                G_w[0, 6 * i + 2] = dx_i[i]
                G_w[1, 6 * i + 2] = dy_i[i]
            dA = detJ * float(wt)
            Kg += dA * (Tg.T @ (G_w.T @ Nmat @ G_w) @ Tg)
        out["Kg"] = Kg

    return out

