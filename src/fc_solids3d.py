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


# C3D15: no local CCX (base 0) -> indice do ponto no Lagrange P2 do prisma (Basix).
# Cantos 1..6 = vertices 0..5; meios de aresta na ordem das arestas do Basix:
# (0,1) (0,2) (0,3) (1,2) (1,4) (2,5) (3,4) (3,5) (4,5)
CCX15_TO_P2 = [0, 1, 2, 3, 4, 5, 6, 9, 7, 12, 14, 13, 8, 10, 11]
# Faces quadrilaterais do prisma (Basix): face -> (cantos, meios de aresta em indices P2)
P2_QUAD_FACES = {
    15: ((0, 1, 3, 4), (6, 8, 10, 12)),
    16: ((0, 2, 3, 5), (7, 8, 11, 13)),
    17: ((1, 2, 4, 5), (9, 10, 11, 14)),
}


def wedge15_displacement_element():
    """Prisma quadratico serendipity de 15 nos (C3D15), DOFs nodais, 3 componentes."""
    import basix
    from basix.ufl import custom_element, blocked_element

    if "w15" in _CACHE:
        return _CACHE["w15"]
    e = basix.create_element(basix.ElementFamily.P, basix.CellType.prism, 2)
    # T (18 x 15): valor dos 18 DOFs P2 em funcao dos 15 DOFs nodais (ordem Basix 0..14).
    T = np.zeros((18, 15))
    for i in range(15):
        T[i, i] = 1.0
    for fc, (corners, mids) in P2_QUAD_FACES.items():
        for c in corners:
            T[fc, c] = -0.25
        for m in mids:
            T[fc, m] = 0.5
    W = T.T @ e.wcoeffs
    x = [[np.array(a, dtype=np.float64, copy=True) for a in row] for row in e.x]
    M = [[np.array(a, dtype=np.float64, copy=True) for a in row] for row in e.M]
    for fi in range(len(x[2])):
        x[2][fi] = np.zeros((0, 3), dtype=np.float64)
        M[2][fi] = np.zeros((0, 1, 0, 1), dtype=np.float64)
    ce = custom_element(e.cell_type, [], W, x, M, 0, e.map_type, e.sobolev_space,
                        False, 1, 2, e.polyset_type)
    _CACHE["w15"] = blocked_element(ce, (3,))
    return _CACHE["w15"]


def build_wedge15_mesh(model, debug: int = 0):
    """Malha DOLFINx para C3D15: geometria P2 do prisma (18 pontos), centros das faces
    quadrilaterais pela interpolacao serendipity de 15 nos, compartilhados entre vizinhos."""
    import basix.ufl
    import ufl
    from mpi4py import MPI
    from dolfinx import mesh

    node_ids = sorted(model.nodes.keys())
    node_map = {nid: i for i, nid in enumerate(node_ids)}
    coords = np.array([[model.nodes[nid].x, model.nodes[nid].y, model.nodes[nid].z]
                       for nid in node_ids], dtype=np.float64)
    geom_coords: List[np.ndarray] = [c for c in coords]
    face_center: Dict[Tuple[int, ...], int] = {}
    cells = []
    used = set()
    for el in model.elements.values():
        if el.type.upper() != "C3D15":
            raise ValueError("Elementos mistos nao suportados ({0} vs C3D15)".format(el.type))
        if len(el.nodes) != 15:
            raise ValueError("Elemento {0} C3D15 com {1} nos (esperado 15).".format(el.id, len(el.nodes)))
        try:
            idx = [node_map[n] for n in el.nodes]
        except KeyError as exc:
            raise ValueError("Elemento {0} referencia no inexistente: {1}".format(el.id, exc)) from exc
        used.update(idx)
        cell = [-1] * 18
        for k in range(15):
            cell[CCX15_TO_P2[k]] = idx[k]
        for fc, (corners, mids) in P2_QUAD_FACES.items():
            key = tuple(sorted(cell[c] for c in corners))
            if key not in face_center:
                val = -0.25 * sum(coords[cell[c]] for c in corners) + 0.5 * sum(coords[cell[m]] for m in mids)
                face_center[key] = len(geom_coords)
                geom_coords.append(np.asarray(val, dtype=np.float64))
            cell[fc] = face_center[key]
        cells.append(cell)
    gcoords = np.asarray(geom_coords, dtype=np.float64)
    keep = sorted(used) + list(range(len(coords), len(gcoords)))
    remap = -np.ones(len(gcoords), dtype=np.int64)
    remap[keep] = np.arange(len(keep))
    gcoords = gcoords[keep]
    cells = remap[np.asarray(cells, dtype=np.int64)]
    coord_element = basix.ufl.element("Lagrange", "prism", 2, shape=(3,))
    domain = mesh.create_mesh(MPI.COMM_WORLD, cells, ufl.Mesh(coord_element), gcoords)
    return domain, node_map
