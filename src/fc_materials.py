"""Fase 4: materiais ortotropicos/anisotropicos e sistemas de coordenadas.

Convencoes do CalculiX 2.23 (conferidas no fonte do CCX: elastics.f,
orthotropic.f, anisotropic.f, orientations.f, transforms.f, transformatrix.f):

* *ELASTIC, TYPE=ORTHO: D1111, D1122, D2222, D1133, D2233, D3333, G12, G13, G23.
* *ELASTIC, TYPE=ENGINEERING CONSTANTS: E1, E2, E3, nu12, nu13, nu23, G12, G13, G23,
  convertido para D pelo proprio CCX (elastics.f).
* *ELASTIC, TYPE=ANISO: 21 constantes D1111, D1122, D2222, D1133, D2233, D3333,
  D1112, D2212, D3312, D1212, D1113, D2213, D3313, D1213, D1313, D1123, D2223,
  D3323, D1223, D1323, D2323.
* *ORIENTATION / *TRANSFORM retangular: e1 = a/|a| (o ponto "a" e tratado como
  vetor a partir da origem global), e2 = b ortogonalizado a e1, e3 = e1 x e2.
* Cilindrico: e3 = (b - a)/|.| (eixo), e1 = radial (do eixo ate o ponto),
  e2 = e3 x e1 (tangencial).
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np

ANISO_TYPES = {"ORTHO", "ORTHOTROPIC", "ENGINEERING CONSTANTS", "ANISO", "ANISOTROPIC"}


def engineering_to_ortho(c: List[float]) -> List[float]:
    e1, e2, e3, un12, un13, un23, g12, g13, g23 = c[:9]
    un21 = un12 * e2 / e1
    un31 = un13 * e3 / e1
    un32 = un23 * e3 / e2
    gam = 1.0 / (1.0 - un12 * un21 - un23 * un32 - un31 * un13 - 2.0 * un21 * un32 * un13)
    return [
        e1 * (1.0 - un23 * un32) * gam,
        e1 * (un21 + un31 * un23) * gam,
        e2 * (1.0 - un13 * un31) * gam,
        e1 * (un31 + un21 * un32) * gam,
        e2 * (un32 + un12 * un31) * gam,
        e3 * (1.0 - un12 * un21) * gam,
        g12, g13, g23,
    ]


def _ortho_entries(o: List[float]) -> Dict[Tuple[int, int, int, int], float]:
    d = {}
    d[(1, 1, 1, 1)] = o[0]
    d[(1, 1, 2, 2)] = o[1]
    d[(2, 2, 2, 2)] = o[2]
    d[(1, 1, 3, 3)] = o[3]
    d[(2, 2, 3, 3)] = o[4]
    d[(3, 3, 3, 3)] = o[5]
    d[(1, 2, 1, 2)] = o[6]
    d[(1, 3, 1, 3)] = o[7]
    d[(2, 3, 2, 3)] = o[8]
    return d


def _aniso_entries(a: List[float]) -> Dict[Tuple[int, int, int, int], float]:
    a = [0.0] + list(a)  # 1-based
    d = {}
    d[(1, 1, 1, 1)] = a[1]
    d[(1, 1, 1, 2)] = a[7]
    d[(1, 1, 1, 3)] = a[11]
    d[(1, 1, 2, 2)] = a[2]
    d[(1, 1, 2, 3)] = a[16]
    d[(1, 1, 3, 3)] = a[4]
    d[(1, 2, 1, 2)] = a[10]
    d[(1, 3, 1, 3)] = a[15]
    d[(2, 2, 1, 1)] = a[2]
    d[(2, 2, 1, 2)] = a[8]
    d[(2, 2, 1, 3)] = a[12]
    d[(2, 2, 2, 2)] = a[3]
    d[(2, 2, 2, 3)] = a[17]
    d[(2, 2, 3, 3)] = a[5]
    d[(2, 3, 2, 3)] = a[21]
    d[(3, 3, 1, 1)] = a[4]
    d[(3, 3, 1, 2)] = a[9]
    d[(3, 3, 1, 3)] = a[13]
    d[(3, 3, 2, 2)] = a[5]
    d[(3, 3, 2, 3)] = a[18]
    d[(3, 3, 3, 3)] = a[6]
    # demais acoplamentos normais-cisalhantes
    d[(1, 2, 1, 1)] = a[7]
    d[(1, 2, 2, 2)] = a[8]
    d[(1, 2, 3, 3)] = a[9]
    d[(1, 2, 1, 3)] = a[14]
    d[(1, 2, 2, 3)] = a[19]
    d[(1, 3, 1, 1)] = a[11]
    d[(1, 3, 2, 2)] = a[12]
    d[(1, 3, 3, 3)] = a[13]
    d[(1, 3, 1, 2)] = a[14]
    d[(1, 3, 2, 3)] = a[20]
    d[(2, 3, 1, 1)] = a[16]
    d[(2, 3, 2, 2)] = a[17]
    d[(2, 3, 3, 3)] = a[18]
    d[(2, 3, 1, 2)] = a[19]
    d[(2, 3, 1, 3)] = a[20]
    return d


def _symmetrize(entries) -> np.ndarray:
    C = np.zeros((3, 3, 3, 3))
    for (i, j, k, l), v in entries.items():
        for (p, q) in {(i, j), (j, i)}:
            for (r, s) in {(k, l), (l, k)}:
                C[p - 1, q - 1, r - 1, s - 1] = v
                C[r - 1, s - 1, p - 1, q - 1] = v
    return C


def material_tensor_local(mat) -> np.ndarray:
    """Tensor C_ijkl (3x3x3x3) no sistema local do material."""
    kind = getattr(mat, "elastic_type", "ISO")
    if kind in ("ORTHO", "ORTHOTROPIC"):
        return _symmetrize(_ortho_entries(list(mat.elastic_constants)))
    if kind == "ENGINEERING CONSTANTS":
        return _symmetrize(_ortho_entries(engineering_to_ortho(list(mat.elastic_constants))))
    if kind in ("ANISO", "ANISOTROPIC"):
        return _symmetrize(_aniso_entries(list(mat.elastic_constants)))
    E, nu = float(mat.E), float(mat.nu)
    lam = E * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
    mu = E / (2.0 * (1.0 + nu))
    C = np.zeros((3, 3, 3, 3))
    for i in range(3):
        for j in range(3):
            C[i, i, j, j] += lam
            C[i, j, i, j] += mu
            C[i, j, j, i] += mu
    return C


def rotate_tensor(C: np.ndarray, R: np.ndarray) -> np.ndarray:
    """C_global = R R R R C_local, com R[:, k] = eixo local k em coordenadas globais."""
    return np.einsum("ip,jq,kr,ls,pqrs->ijkl", R, R, R, R, C)


def rect_axes(ab) -> np.ndarray:
    a = np.array(ab[0:3], dtype=float)
    b = np.array(ab[3:6], dtype=float)
    na = np.linalg.norm(a)
    if na <= 0.0:
        raise ValueError("ponto a nulo")
    e1 = a / na
    e2 = b - np.dot(e1, b) * e1
    n2 = np.linalg.norm(e2)
    if n2 <= 1e-12 * max(1.0, np.linalg.norm(b)):
        raise ValueError("pontos a e b colineares")
    e2 = e2 / n2
    e3 = np.cross(e1, e2)
    return np.column_stack([e1, e2, e3])


def cyl_axes(ab, p) -> np.ndarray:
    a = np.array(ab[0:3], dtype=float)
    b = np.array(ab[3:6], dtype=float)
    p = np.asarray(p, dtype=float)
    e3 = b - a
    e3 = e3 / np.linalg.norm(e3)
    e1 = (p - a) - np.dot(p - a, e3) * e3
    n1 = np.linalg.norm(e1)
    if n1 < 1e-10:
        if abs(e3[0]) > 1e-10:
            e1 = np.array([-e3[1] / e3[0], 1.0, 0.0])
        elif abs(e3[1]) > 1e-10:
            e1 = np.array([0.0, -e3[2] / e3[1], 1.0])
        else:
            e1 = np.array([1.0, 0.0, -e3[0] / e3[2]])
        n1 = np.linalg.norm(e1)
    e1 = e1 / n1
    e2 = np.cross(e3, e1)
    return np.column_stack([e1, e2, e3])


def apply_orientation_rotation(ab, axis: int, angle_deg: float):
    """Rotacao adicional de *ORIENTATION (2a linha: eixo local, angulo em graus)."""
    R = rect_axes(ab)
    p = R[:, axis - 1]
    t = np.deg2rad(angle_deg)
    dc, ds = np.cos(t), np.sin(t)
    K = np.array([[0, -p[2], p[1]], [p[2], 0, -p[0]], [-p[1], p[0], 0]])
    M = dc * np.eye(3) + ds * K + (1 - dc) * np.outer(p, p)
    e1 = M @ R[:, 0]
    e2 = M @ R[:, 1]
    return list(e1) + list(e2)
