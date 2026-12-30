"""Formulações nativas de viga Timoshenko 3D (Fase 10, D4).

Elementos suportados (sem expansão para sólido):
- B31:  viga Timoshenko 2 nós (12 DOFs), matriz de rigidez Timoshenko exata (sem shear locking).
- B32/B32R: viga Timoshenko quadrática 3 nós (18 DOFs, ordem CCX: nó1=-1, nó2=0, nó3=+1),
            integração reduzida de Gauss 2 pontos (sem shear locking).

Seções suportadas (*BEAM SECTION):
- RECT (a, b): retangular, a = dimensão em n1, b = dimensão em n2.
- CIRC (a, b): circular/elíptica (diâmetros a em n1, b em n2, convenção CCX 2.23).
- PIPE (r_o, t): tubo circular (raio externo r_o, espessura de parede t, convenção CCX 2.23).

6 DOFs globais por nó: (ux, uy, uz, rx, ry, rz).
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np


def beam_section_props(section: str, dims: List[float], nu: float) -> Dict[str, float]:
    """Calcula A, I1 (em torno de e1), I2 (em torno de e2), J, ks1, ks2, w1 (para P1), w2 (para P2)."""
    sec = section.upper()
    if sec == "RECT":
        a, b = float(dims[0]), float(dims[1])
        A = a * b
        I1 = a * (b ** 3) / 12.0   # flexão em e2 (em torno de e1)
        I2 = b * (a ** 3) / 12.0   # flexão em e1 (em torno de e2)
        hmax, hmin = max(a, b), min(a, b)
        r = hmin / hmax
        J = hmax * (hmin ** 3) * (1.0 / 3.0 - 0.21 * r * (1.0 - (r ** 4) / 12.0))
        ks = 5.0 / 6.0
        return {"A": A, "I1": I1, "I2": I2, "J": J, "ks1": ks, "ks2": ks, "w1": b, "w2": a}
    if sec == "CIRC":
        a, b = float(dims[0]), float(dims[1])  # diâmetros em n1 e n2 (CCX 2.23)
        A = 0.25 * math.pi * a * b
        I1 = math.pi * a * (b ** 3) / 64.0
        I2 = math.pi * b * (a ** 3) / 64.0
        J = math.pi * (a ** 3) * (b ** 3) / (16.0 * (a * a + b * b))
        ks = 6.0 * (1.0 + nu) / (7.0 + 6.0 * nu)
        return {"A": A, "I1": I1, "I2": I2, "J": J, "ks1": ks, "ks2": ks, "w1": b, "w2": a}
    if sec == "PIPE":
        ro, t = float(dims[0]), float(dims[1])
        ri = ro - t
        A = math.pi * (ro * ro - ri * ri)
        I = 0.25 * math.pi * (ro ** 4 - ri ** 4)
        J = 0.5 * math.pi * (ro ** 4 - ri ** 4)
        m = ri / ro
        m2 = m * m
        ks = (6.0 * (1.0 + nu) * ((1.0 + m2) ** 2)) / (
            (7.0 + 6.0 * nu) * ((1.0 + m2) ** 2) + (20.0 + 12.0 * nu) * m2
        )
        return {"A": A, "I1": I, "I2": I, "J": J, "ks1": ks, "ks2": ks, "w1": 2.0 * ro, "w2": 2.0 * ro}
    raise ValueError(f"Seção de viga não suportada: {section}")


def beam_local_frame(coords: np.ndarray, normal_hint: Optional[Tuple[float, float, float]] = None) -> Tuple[np.ndarray, float]:
    """Retorna (Q (3x3) com linhas [ex, e1, e2], L)."""
    p0 = coords[0]
    p1 = coords[-1]
    vec = p1 - p0
    L = float(np.linalg.norm(vec))
    if L < 1e-14:
        raise ValueError("Elemento de viga com comprimento nulo.")
    ex = vec / L
    if normal_hint is not None:
        n1 = np.array(normal_hint, dtype=float)
    else:
        n1 = np.array([0.0, 0.0, -1.0])
    # Ortogonalizar n1 em relação a ex
    e1 = n1 - float(np.dot(n1, ex)) * ex
    e1n = float(np.linalg.norm(e1))
    if e1n < 1e-10:
        cand = np.array([0.0, 1.0, 0.0]) if abs(ex[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
        e1 = cand - float(np.dot(cand, ex)) * ex
        e1n = float(np.linalg.norm(e1))
    e1 = e1 / e1n
    e2 = np.cross(ex, e1)
    e2 /= float(np.linalg.norm(e2))
    return np.vstack([ex, e1, e2]), L


def _block_T(Q: np.ndarray, n_nodes: int) -> np.ndarray:
    T = np.zeros((6 * n_nodes, 6 * n_nodes))
    for i in range(n_nodes):
        b = 6 * i
        T[b:b + 3, b:b + 3] = Q
        T[b + 3:b + 6, b + 3:b + 6] = Q
    return T


def _b31_element(
    coords: np.ndarray, E: float, nu: float, props: Dict[str, float],
    rho: float = 0.0, p1: float = 0.0, p2: float = 0.0,
    grav: Optional[np.ndarray] = None,
    normal_hint: Optional[Tuple[float, float, float]] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    """Viga Timoshenko 2 nós (12 DOFs) com matriz de rigidez exata."""
    Q, L = beam_local_frame(coords, normal_hint)
    G = E / (2.0 * (1.0 + nu))
    A = props["A"]
    I1, I2, J = props["I1"], props["I2"], props["J"]
    ks1, ks2 = props["ks1"], props["ks2"]

    phi1 = 12.0 * E * I2 / (ks1 * G * A * L * L)
    phi2 = 12.0 * E * I1 / (ks2 * G * A * L * L)

    Ke_loc = np.zeros((12, 12))
    # Axial (0, 6)
    ka = E * A / L
    Ke_loc[0, 0] = Ke_loc[6, 6] = ka
    Ke_loc[0, 6] = Ke_loc[6, 0] = -ka
    # Torção (3, 9)
    kt = G * J / L
    Ke_loc[3, 3] = Ke_loc[9, 9] = kt
    Ke_loc[3, 9] = Ke_loc[9, 3] = -kt

    # Flexão no plano (x, e1): DOFs [u1a=1, th2a=5, u1b=7, th2b=11], I2
    c1 = E * I2 / ((1.0 + phi1) * L ** 3)
    idx1 = [1, 5, 7, 11]
    K1 = c1 * np.array([
        [12.0, 6.0 * L, -12.0, 6.0 * L],
        [6.0 * L, (4.0 + phi1) * L * L, -6.0 * L, (2.0 - phi1) * L * L],
        [-12.0, -6.0 * L, 12.0, -6.0 * L],
        [6.0 * L, (2.0 - phi1) * L * L, -6.0 * L, (4.0 + phi1) * L * L],
    ])
    for a_i, ia in enumerate(idx1):
        for b_i, ib in enumerate(idx1):
            Ke_loc[ia, ib] += K1[a_i, b_i]

    # Flexão no plano (x, e2): DOFs [u2a=2, th1a=4, u2b=8, th1b=10], I1 (sinal oposto em th1)
    c2 = E * I1 / ((1.0 + phi2) * L ** 3)
    idx2 = [2, 4, 8, 10]
    K2 = c2 * np.array([
        [12.0, -6.0 * L, -12.0, -6.0 * L],
        [-6.0 * L, (4.0 + phi2) * L * L, 6.0 * L, (2.0 - phi2) * L * L],
        [-12.0, 6.0 * L, 12.0, 6.0 * L],
        [-6.0 * L, (2.0 - phi2) * L * L, 6.0 * L, (4.0 + phi2) * L * L],
    ])
    for a_i, ia in enumerate(idx2):
        for b_i, ib in enumerate(idx2):
            Ke_loc[ia, ib] += K2[a_i, b_i]

    # Matriz de massa consistente (Hermite + inércia rotacional)
    Me_loc = np.zeros((12, 12))
    if rho > 0.0:
        mL = rho * A * L
        # Axial
        Me_loc[0, 0] = Me_loc[6, 6] = mL / 3.0
        Me_loc[0, 6] = Me_loc[6, 0] = mL / 6.0
        # Torção (Ip = I1 + I2)
        mJ = rho * (I1 + I2) * L
        Me_loc[3, 3] = Me_loc[9, 9] = mJ / 3.0
        Me_loc[3, 9] = Me_loc[9, 3] = mJ / 6.0
        # Transversal Hermite + rotacional em (x, e1)
        mt = mL / 420.0
        M1_t = mt * np.array([
            [156.0, 22.0 * L, 54.0, -13.0 * L],
            [22.0 * L, 4.0 * L * L, 13.0 * L, -3.0 * L * L],
            [54.0, 13.0 * L, 156.0, -22.0 * L],
            [-13.0 * L, -3.0 * L * L, -22.0 * L, 4.0 * L * L],
        ])
        mr1 = rho * I2 / (30.0 * L)
        M1_r = mr1 * np.array([
            [36.0, 3.0 * L, -36.0, 3.0 * L],
            [3.0 * L, 4.0 * L * L, -3.0 * L, -L * L],
            [-36.0, -3.0 * L, 36.0, -3.0 * L],
            [3.0 * L, -L * L, -3.0 * L, 4.0 * L * L],
        ])
        M1 = M1_t + M1_r
        for a_i, ia in enumerate(idx1):
            for b_i, ib in enumerate(idx1):
                Me_loc[ia, ib] += M1[a_i, b_i]
        # Transversal Hermite + rotacional em (x, e2) (sinais invertidos em th1)
        M2_t = mt * np.array([
            [156.0, -22.0 * L, 54.0, 13.0 * L],
            [-22.0 * L, 4.0 * L * L, -13.0 * L, -3.0 * L * L],
            [54.0, -13.0 * L, 156.0, 22.0 * L],
            [13.0 * L, -3.0 * L * L, 22.0 * L, 4.0 * L * L],
        ])
        mr2 = rho * I1 / (30.0 * L)
        M2_r = mr2 * np.array([
            [36.0, -3.0 * L, -36.0, -3.0 * L],
            [-3.0 * L, 4.0 * L * L, 3.0 * L, -L * L],
            [-36.0, 3.0 * L, 36.0, 3.0 * L],
            [-3.0 * L, -L * L, 3.0 * L, 4.0 * L * L],
        ])
        M2 = M2_t + M2_r
        for a_i, ia in enumerate(idx2):
            for b_i, ib in enumerate(idx2):
                Me_loc[ia, ib] += M2[a_i, b_i]

    # Cargas distribuídas no frame local
    Fe_loc = np.zeros(12)
    qx = 0.0
    q1 = p1 * props["w1"]
    q2 = p2 * props["w2"]
    if grav is not None and rho > 0.0:
        g_loc = Q @ grav
        qx += rho * A * g_loc[0]
        q1 += rho * A * g_loc[1]
        q2 += rho * A * g_loc[2]
    if qx != 0.0:
        Fe_loc[0] += 0.5 * qx * L
        Fe_loc[6] += 0.5 * qx * L
    if q1 != 0.0:
        Fe_loc[1] += 0.5 * q1 * L
        Fe_loc[5] += q1 * L * L / 12.0
        Fe_loc[7] += 0.5 * q1 * L
        Fe_loc[11] -= q1 * L * L / 12.0
    if q2 != 0.0:
        Fe_loc[2] += 0.5 * q2 * L
        Fe_loc[4] -= q2 * L * L / 12.0
        Fe_loc[8] += 0.5 * q2 * L
        Fe_loc[10] += q2 * L * L / 12.0

    T = _block_T(Q, 2)
    return T.T @ Ke_loc @ T, T.T @ Me_loc @ T, T.T @ Fe_loc, Q, L


def _b32_element(
    coords: np.ndarray, E: float, nu: float, props: Dict[str, float],
    rho: float = 0.0, p1: float = 0.0, p2: float = 0.0,
    grav: Optional[np.ndarray] = None,
    normal_hint: Optional[Tuple[float, float, float]] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    """Viga Timoshenko quadrática 3 nós (18 DOFs, ordem CCX: -1, 0, +1), Gauss 2 pts."""
    Q, L = beam_local_frame(coords, normal_hint)
    G = E / (2.0 * (1.0 + nu))
    A = props["A"]
    I1, I2, J = props["I1"], props["I2"], props["J"]
    ks1, ks2 = props["ks1"], props["ks2"]

    def _shape_b32(xi: float) -> Tuple[np.ndarray, np.ndarray]:
        # Ordem CCX: 0 -> xi=-1, 1 -> xi=0 (meio), 2 -> xi=+1
        N = np.array([0.5 * xi * (xi - 1.0), 1.0 - xi * xi, 0.5 * xi * (xi + 1.0)])
        dN = np.array([xi - 0.5, -2.0 * xi, xi + 0.5])
        return N, dN

    # Rigidez: Gauss 2 pontos (reduzida, sem shear locking)
    g2 = 1.0 / math.sqrt(3.0)
    Ke_loc = np.zeros((18, 18))
    for xi, wt in [(-g2, 1.0), (g2, 1.0)]:
        N, dN_dxi = _shape_b32(xi)
        # Jacobiano ds/dxi (suporta nó do meio deslocado ou viga levemente curva)
        dx_dxi = dN_dxi @ coords
        jac = float(np.linalg.norm(dx_dxi))
        if jac < 1e-14:
            raise ValueError("Elemento B32 com Jacobiano nulo.")
        dN_ds = dN_dxi / jac
        ds = jac * wt

        # B_mat (6 x 18): [eps_x, gam_x1, gam_x2, kap_x, kap_1, kap_2]
        B = np.zeros((6, 18))
        for i in range(3):
            c = 6 * i
            B[0, c + 0] = dN_ds[i]          # eps_x = du_x/ds
            B[1, c + 1] = dN_ds[i]          # gam_x1 = du_1/ds - th_2
            B[1, c + 5] = -N[i]
            B[2, c + 2] = dN_ds[i]          # gam_x2 = du_2/ds + th_1
            B[2, c + 4] = N[i]
            B[3, c + 3] = dN_ds[i]          # kap_x = dth_x/ds
            B[4, c + 4] = dN_ds[i]          # kap_1 = dth_1/ds
            B[5, c + 5] = dN_ds[i]          # kap_2 = dth_2/ds

        D = np.diag([E * A, ks1 * G * A, ks2 * G * A, G * J, E * I1, E * I2])
        Ke_loc += ds * (B.T @ D @ B)

    # Massa e cargas: Gauss 3 pontos (exato até grau 5)
    g3 = math.sqrt(3.0 / 5.0)
    Me_loc = np.zeros((18, 18))
    Fe_loc = np.zeros(18)
    qx = 0.0
    q1 = p1 * props["w1"]
    q2 = p2 * props["w2"]
    if grav is not None and rho > 0.0:
        g_loc = Q @ grav
        qx += rho * A * g_loc[0]
        q1 += rho * A * g_loc[1]
        q2 += rho * A * g_loc[2]
    q_vec = np.array([qx, q1, q2])

    for xi, wt in [(-g3, 5.0 / 9.0), (0.0, 8.0 / 9.0), (g3, 5.0 / 9.0)]:
        N, dN_dxi = _shape_b32(xi)
        jac = float(np.linalg.norm(dN_dxi @ coords))
        ds = jac * wt
        if rho > 0.0:
            m_diag = np.array([rho * A, rho * A, rho * A, rho * (I1 + I2), rho * I1, rho * I2]) * ds
            for i in range(3):
                for j in range(3):
                    fac = N[i] * N[j]
                    bi, bj = 6 * i, 6 * j
                    for d in range(6):
                        Me_loc[bi + d, bj + d] += m_diag[d] * fac
        if np.any(q_vec != 0.0):
            for i in range(3):
                Fe_loc[6 * i:6 * i + 3] += N[i] * ds * q_vec

    T = _block_T(Q, 3)
    return T.T @ Ke_loc @ T, T.T @ Me_loc @ T, T.T @ Fe_loc, Q, L


def beam_element_matrices(
    etype: str, coords: np.ndarray, E: float, nu: float, props: Dict[str, float],
    rho: float = 0.0, p1: float = 0.0, p2: float = 0.0,
    grav: Optional[np.ndarray] = None,
    normal_hint: Optional[Tuple[float, float, float]] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
    et = etype.upper()
    if et == "B31":
        return _b31_element(coords, E, nu, props, rho=rho, p1=p1, p2=p2, grav=grav, normal_hint=normal_hint)
    if et in ("B32", "B32R"):
        return _b32_element(coords, E, nu, props, rho=rho, p1=p1, p2=p2, grav=grav, normal_hint=normal_hint)
    raise ValueError(f"Elemento de viga não suportado: {etype}")


def beam_element_forces_and_kg(
    etype: str, coords: np.ndarray, u_elem_glob: np.ndarray,
    E: float, nu: float, props: Dict[str, float],
    normal_hint: Optional[Tuple[float, float, float]] = None,
    need_kg: bool = False,
) -> Dict[str, np.ndarray]:
    """Calcula esforços internos no centro do elemento [N, V1, V2, Mx, M1, M2] e Kg opcional."""
    et = etype.upper()
    Q, L = beam_local_frame(coords, normal_hint)
    G = E / (2.0 * (1.0 + nu))
    A = props["A"]
    I1, I2, J = props["I1"], props["I2"], props["J"]
    ks1, ks2 = props["ks1"], props["ks2"]
    n_nodes = coords.shape[0]
    T = _block_T(Q, n_nodes)
    u_loc = T @ u_elem_glob

    if et == "B31":
        N_force = (E * A / L) * (u_loc[6] - u_loc[0])
        Mx = (G * J / L) * (u_loc[9] - u_loc[3])
        M1 = (E * I1 / L) * (u_loc[10] - u_loc[4])
        M2 = (E * I2 / L) * (u_loc[11] - u_loc[5])
        gam1 = (u_loc[7] - u_loc[1]) / L - 0.5 * (u_loc[5] + u_loc[11])
        gam2 = (u_loc[8] - u_loc[2]) / L + 0.5 * (u_loc[4] + u_loc[10])
        V1 = ks1 * G * A * gam1
        V2 = ks2 * G * A * gam2
    else:
        # B32/B32R avaliado no ponto médio (xi = 0)
        N_xi = np.array([0.0, 1.0, 0.0])
        dN_dxi = np.array([-0.5, 0.0, 0.5])
        jac = float(np.linalg.norm(dN_dxi @ coords))
        dN_ds = dN_dxi / jac
        dux = sum(dN_ds[i] * u_loc[6 * i + 0] for i in range(3))
        du1 = sum(dN_ds[i] * u_loc[6 * i + 1] for i in range(3))
        du2 = sum(dN_ds[i] * u_loc[6 * i + 2] for i in range(3))
        dtx = sum(dN_ds[i] * u_loc[6 * i + 3] for i in range(3))
        dt1 = sum(dN_ds[i] * u_loc[6 * i + 4] for i in range(3))
        dt2 = sum(dN_ds[i] * u_loc[6 * i + 5] for i in range(3))
        t1 = sum(N_xi[i] * u_loc[6 * i + 4] for i in range(3))
        t2 = sum(N_xi[i] * u_loc[6 * i + 5] for i in range(3))
        N_force = E * A * dux
        V1 = ks1 * G * A * (du1 - t2)
        V2 = ks2 * G * A * (du2 + t1)
        Mx = G * J * dtx
        M1 = E * I1 * dt1
        M2 = E * I2 * dt2

    out: Dict[str, np.ndarray] = {
        "N": np.array([N_force]),
        "V1": np.array([V1]),
        "V2": np.array([V2]),
        "Mx": np.array([Mx]),
        "M1": np.array([M1]),
        "M2": np.array([M2]),
    }

    if need_kg:
        if et == "B31":
            # Matriz de rigidez geométrica cúbica de viga sob força axial N_force
            Kg_loc = np.zeros((12, 12))
            fac = N_force / (30.0 * L)
            g_blk = fac * np.array([
                [36.0, 3.0 * L, -36.0, 3.0 * L],
                [3.0 * L, 4.0 * L * L, -3.0 * L, -L * L],
                [-36.0, -3.0 * L, 36.0, -3.0 * L],
                [3.0 * L, -L * L, -3.0 * L, 4.0 * L * L],
            ])
            idx1 = [1, 5, 7, 11]
            idx2 = [2, 4, 8, 10]
            g_blk2 = fac * np.array([
                [36.0, -3.0 * L, -36.0, -3.0 * L],
                [-3.0 * L, 4.0 * L * L, 3.0 * L, -L * L],
                [-36.0, 3.0 * L, 36.0, 3.0 * L],
                [-3.0 * L, -L * L, 3.0 * L, 4.0 * L * L],
            ])
            for a_i, ia in enumerate(idx1):
                for b_i, ib in enumerate(idx1):
                    Kg_loc[ia, ib] += g_blk[a_i, b_i]
            for a_i, ia in enumerate(idx2):
                for b_i, ib in enumerate(idx2):
                    Kg_loc[ia, ib] += g_blk2[a_i, b_i]
            out["Kg"] = T.T @ Kg_loc @ T
        else:
            # B32/B32R: integração Gauss 2 pontos de N * (u1'^2 + u2'^2)
            Kg_loc = np.zeros((18, 18))
            g2 = 1.0 / math.sqrt(3.0)
            for xi, wt in [(-g2, 1.0), (g2, 1.0)]:
                dN_dxi = np.array([xi - 0.5, -2.0 * xi, xi + 0.5])
                jac = float(np.linalg.norm(dN_dxi @ coords))
                dN_ds = dN_dxi / jac
                ds = jac * wt
                dux = sum(dN_ds[i] * u_loc[6 * i + 0] for i in range(3))
                N_gp = E * A * dux
                for comp in (1, 2):
                    gvec = np.zeros(18)
                    for i in range(3):
                        gvec[6 * i + comp] = dN_ds[i]
                    Kg_loc += ds * N_gp * np.outer(gvec, gvec)
            out["Kg"] = T.T @ Kg_loc @ T

    return out

