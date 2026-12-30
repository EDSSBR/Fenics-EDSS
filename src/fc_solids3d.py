"""Fase 3: solidos 3D quadraticos C3D20 (3x3x3) e C3D20R (2x2x2), hexaedro serendipity de 20 nos.

Geometria: a malha DOLFINx usa o elemento de coordenadas Lagrange P2 do hexaedro
(27 pontos). Os 7 pontos extras (centros de face e centro) recebem a posicao dada
pela interpolacao serendipity de 20 nos do CalculiX, de modo que o mapa geometrico
e exatamente o isoparametrico do C3D20/C3D20R (inclusive arestas curvas).

Deslocamento: elemento serendipity de 20 nos do Basix, convertido para base nodal
(cada DOF e o valor no no), bloqueado em 3 componentes. Os DOFs ficam nos 20 nos
do .inp, entao BOUNDARY/CLOAD/RF localizados por coordenada funcionam como antes.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

import numpy as np

HEX20_TYPES = ("C3D20", "C3D20R")

# No local CCX (base 0) -> indice do ponto no Lagrange P2 do hexaedro (Basix).
CCX20_TO_Q2 = [0, 1, 3, 2, 4, 5, 7, 6, 8, 11, 13, 9, 16, 18, 19, 17, 10, 12, 15, 14]

# Quadratura do CalculiX: C3D20 3x3x3 (27 pontos), C3D20R 2x2x2 (8 pontos).
# No DOLFINx/Basix, hexaedro: grau 2-3 -> 8 pontos; grau 4-5 -> 27 pontos.
HEX20_QUADRATURE_DEGREE = {"C3D20": 4, "C3D20R": 2}

_CACHE: Dict[str, object] = {}


def _serendipity():
    import basix
    if "ser" not in _CACHE:
        _CACHE["ser"] = basix.create_element(basix.ElementFamily.serendipity, basix.CellType.hexahedron, 2)
    return _CACHE["ser"]


def _basix_node_points() -> np.ndarray:
    """Pontos dos 20 nos na ordem de DOF do Basix (8 vertices + 12 arestas)."""
    e = _serendipity()
    pts = [e.x[0][i][0] for i in range(8)]
    pts += [e.x[1][i].mean(axis=0) for i in range(12)]
    return np.asarray(pts, dtype=np.float64)


def nodal_serendipity_scalar():
    """Elemento serendipity hexaedrico quadratico com DOFs nodais (valor no no)."""
    import basix
    from basix.ufl import custom_element

    if "nodal" in _CACHE:
        return _CACHE["nodal"]
    e = _serendipity()
    x = [[np.array(a, dtype=np.float64, copy=True) for a in row] for row in e.x]
    M = [[np.array(a, dtype=np.float64, copy=True) for a in row] for row in e.M]
    for i in range(12):
        x[1][i] = e.x[1][i].mean(axis=0, keepdims=True)
        M[1][i] = np.ones((1, 1, 1, 1), dtype=np.float64)
    ce = custom_element(e.cell_type, [], e.wcoeffs, x, M, 0, e.map_type, e.sobolev_space,
                        False, e.embedded_subdegree, e.embedded_superdegree, e.polyset_type)
    _CACHE["nodal"] = ce
    return ce


def hex20_displacement_element():
    from basix.ufl import blocked_element
    return blocked_element(nodal_serendipity_scalar(), (3,))


def _q2_from_ccx20_matrix() -> np.ndarray:
    """N[q2, ccx] : valores das funcoes de forma nodais serendipity (ordem CCX) nos 27 pontos P2."""
    import basix
    if "N" in _CACHE:
        return _CACHE["N"]
    e = _serendipity()
    q2 = basix.create_element(basix.ElementFamily.P, basix.CellType.hexahedron, 2)
    # Posicoes de referencia dos 20 nos na ordem CCX, no cubo [0,1]^3 do Basix.
    q2_pts = np.asarray(q2.points, dtype=np.float64)
    ccx_pts = np.array([q2_pts[CCX20_TO_Q2[k]] for k in range(20)])
    A = e.tabulate(0, ccx_pts)[0][:, :, 0]          # A[no_ccx, base]
    T = e.tabulate(0, q2.points)[0][:, :, 0]        # T[ponto_q2, base]
    N = T @ np.linalg.inv(A)                       # N[ponto_q2, no_ccx]
    if not np.allclose(N.sum(axis=1), 1.0, atol=1e-12):
        raise RuntimeError("Funcoes de forma serendipity nao somam 1.")
    for k in range(20):
        if not np.isclose(N[CCX20_TO_Q2[k], k], 1.0, atol=1e-12):
            raise RuntimeError("Mapa CCX->P2 inconsistente no no local {0}.".format(k + 1))
    _CACHE["N"] = N
    return N


def build_hex20_mesh(model, etype: str, debug: int = 0):
    """Malha DOLFINx para C3D20/C3D20R. Retorna (domain, node_map)."""
    import basix.ufl
    import ufl
    from mpi4py import MPI
    from dolfinx import mesh

    node_ids = sorted(model.nodes.keys())
    node_map = {nid: i for i, nid in enumerate(node_ids)}
    coords = np.array([[model.nodes[nid].x, model.nodes[nid].y, model.nodes[nid].z]
                       for nid in node_ids], dtype=np.float64)
    N = _q2_from_ccx20_matrix()
    extra = [q for q in range(27) if q not in CCX20_TO_Q2]

    geom_coords: List[np.ndarray] = [c for c in coords]
    cells = []
    used = set()
    # Centros de face P2 compartilhados entre elementos vizinhos: o DOLFINx
    # aborta se dois pontos de geometria distintos coincidem.
    face_center: Dict[Tuple[int, ...], int] = {}
    q2_faces = {20: (0, 1, 2, 3), 21: (0, 1, 4, 5), 22: (0, 2, 4, 6),
                23: (1, 3, 5, 7), 24: (2, 3, 6, 7), 25: (4, 5, 6, 7)}
    for el in model.elements.values():
        if el.type.upper() != etype:
            raise ValueError("Elementos mistos nao suportados ({0} vs {1})".format(el.type, etype))
        if len(el.nodes) != 20:
            raise ValueError("Elemento {0} {1} com {2} nos (esperado 20).".format(el.id, etype, len(el.nodes)))
        try:
            idx = [node_map[n] for n in el.nodes]
        except KeyError as exc:
            raise ValueError("Elemento {0} referencia no inexistente: {1}".format(el.id, exc)) from exc
        used.update(idx)
        xe = coords[idx]                      # ordem CCX local
        allq = N @ xe                         # (27, 3)
        cell = [0] * 27
        for k in range(20):
            cell[CCX20_TO_Q2[k]] = idx[k]
        for q in extra:
            if q in q2_faces:
                key = tuple(sorted(cell[c] for c in q2_faces[q]))
                if key in face_center:
                    cell[q] = face_center[key]
                    continue
                face_center[key] = len(geom_coords)
            cell[q] = len(geom_coords)
            geom_coords.append(allq[q])
        cells.append(cell)

    gcoords = np.asarray(geom_coords, dtype=np.float64)
    # Nos soltos (nao usados por nenhum elemento) nao entram, como no C3D10.
    remap = -np.ones(len(gcoords), dtype=np.int64)
    keep = sorted(used) + list(range(len(coords), len(gcoords)))
    remap[keep] = np.arange(len(keep))
    gcoords = gcoords[keep]
    cells = remap[np.asarray(cells, dtype=np.int64)]

    if debug:
        print("Malha: {0} nos, {1} elementos ({2})".format(len(keep), len(cells), etype))
    coord_element = basix.ufl.element("Lagrange", "hexahedron", 2, shape=(3,))
    domain = mesh.create_mesh(MPI.COMM_WORLD, cells, ufl.Mesh(coord_element), gcoords)
    return domain, node_map


def build_wedge6_mesh(model, debug: int = 0):
    """Malha DOLFINx de prismas lineares C3D6 (ordem CCX = ordem Basix do prisma)."""
    import basix.ufl
    import ufl
    from mpi4py import MPI
    from dolfinx import mesh

    node_ids = sorted(model.nodes.keys())
    node_map = {nid: i for i, nid in enumerate(node_ids)}
    coords = np.array([[model.nodes[nid].x, model.nodes[nid].y, model.nodes[nid].z]
                       for nid in node_ids], dtype=np.float64)
    cells = []
    used = set()
    for el in model.elements.values():
        if el.type.upper() != "C3D6":
            raise ValueError("Elementos mistos nao suportados ({0} vs C3D6)".format(el.type))
        if len(el.nodes) != 6:
            raise ValueError("Elemento {0} C3D6 com {1} nos (esperado 6).".format(el.id, len(el.nodes)))
        try:
            idx = [node_map[n] for n in el.nodes]
        except KeyError as exc:
            raise ValueError("Elemento {0} referencia no inexistente: {1}".format(el.id, exc)) from exc
        used.update(idx)
        cells.append(idx)
    keep = sorted(used)
    remap = -np.ones(len(coords), dtype=np.int64)
    remap[keep] = np.arange(len(keep))
    cells = remap[np.asarray(cells, dtype=np.int64)]
    coord_element = basix.ufl.element("Lagrange", "prism", 1, shape=(3,))
    domain = mesh.create_mesh(MPI.COMM_WORLD, cells, ufl.Mesh(coord_element), coords[keep])
    return domain, node_map


# CalculiX 2.23, manual 6.2.9; gauss.f: gauss3d7 e weight3d7; e_c3d.f: C3D6.
# Coordenadas do CCX (xi, eta, zeta), zeta de -1 a 1.
CCX_C3D6_POINTS = (
    (0.333333333333333, 0.333333333333333, -0.577350269189626),
    (0.333333333333333, 0.333333333333333,  0.577350269189626),
)
CCX_C3D6_WEIGHTS = (0.5, 0.5)


def wedge6_quadrature_metadata():
    """Regra de 2 pontos do C3D6 do CalculiX no prisma de referencia do Basix.

    O prisma do CCX tem zeta em [-1, 1] e volume de referencia 1; o do Basix tem
    z em [0, 1] e volume 0.5. Conversao: z = (zeta + 1) / 2, peso = peso_CCX / 2.
    """
    pts = np.array([[xi, et, (ze + 1.0) / 2.0] for xi, et, ze in CCX_C3D6_POINTS], dtype=np.float64)
    wts = np.array([w / 2.0 for w in CCX_C3D6_WEIGHTS], dtype=np.float64)
    return {"quadrature_rule": "custom", "quadrature_points": pts, "quadrature_weights": wts}
