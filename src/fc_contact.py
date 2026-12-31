"""Contato e vinculo de malhas nao coincidentes (*TIE e *CONTACT PAIR).

Fase 9 do plano Fenics-EDSS (CalculiX 2.23):
1. Extracao de faces de *SURFACE (TYPE=ELEMENT) e nos (TYPE=NODE/ELEMENT) para
   C3D4, C3D10, C3D8, C3D8R, C3D8I, C3D20, C3D20R, C3D6 e C3D15.
2. Projecao ortogonal de pontos em faces triangulares (T3, T6) e quadrilaterais
   (Q4, Q8) com funcoes de forma e normal externa garantida pelo centroide do
   elemento.
3. *TIE linear (POSITION TOLERANCE e ADJUST=YES|NO como no CCX 2.23): ajusta
   coordenadas escravas antes da montagem quando ADJUST=YES e gera equacoes
   lineares u_s = sum_a N_a(xi, eta) u_{m,a} para o condensador fc_constraints.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Set, Tuple

import numpy as np

from fc_profile import FCProfileError


# Numeracao de faces do CalculiX 2.23 (indices locais 0-based no elemento).
# Para elementos quadraticos, os nos de meio de aresta seguem a ordem das
# arestas (c0-c1, c1-c2, ..., c_{k-1}-c0).
ELEMENT_FACES: Dict[str, Dict[str, Tuple[str, Tuple[int, ...]]]] = {
    "C3D4": {
        "S1": ("T3", (0, 1, 2)),
        "S2": ("T3", (0, 3, 1)),
        "S3": ("T3", (1, 3, 2)),
        "S4": ("T3", (2, 3, 0)),
    },
    "C3D10": {
        "S1": ("T6", (0, 1, 2, 4, 5, 6)),
        "S2": ("T6", (0, 3, 1, 7, 8, 4)),
        "S3": ("T6", (1, 3, 2, 8, 9, 5)),
        "S4": ("T6", (2, 3, 0, 9, 7, 6)),
    },
    "C3D8": {
        "S1": ("Q4", (0, 1, 2, 3)),
        "S2": ("Q4", (4, 7, 6, 5)),
        "S3": ("Q4", (0, 4, 5, 1)),
        "S4": ("Q4", (1, 5, 6, 2)),
        "S5": ("Q4", (2, 6, 7, 3)),
        "S6": ("Q4", (3, 7, 4, 0)),
    },
    "C3D20": {
        "S1": ("Q8", (0, 1, 2, 3, 8, 9, 10, 11)),
        "S2": ("Q8", (4, 7, 6, 5, 15, 14, 13, 12)),
        "S3": ("Q8", (0, 4, 5, 1, 16, 12, 17, 8)),
        "S4": ("Q8", (1, 5, 6, 2, 17, 13, 18, 9)),
        "S5": ("Q8", (2, 6, 7, 3, 18, 14, 19, 10)),
        "S6": ("Q8", (3, 7, 4, 0, 19, 15, 16, 11)),
    },
    "C3D6": {
        "S1": ("T3", (0, 1, 2)),
        "S2": ("T3", (3, 5, 4)),
        "S3": ("Q4", (0, 3, 4, 1)),
        "S4": ("Q4", (1, 4, 5, 2)),
        "S5": ("Q4", (2, 5, 3, 0)),
    },
    "C3D15": {
        "S1": ("T6", (0, 1, 2, 6, 7, 8)),
        "S2": ("T6", (3, 5, 4, 11, 10, 9)),
        "S3": ("Q8", (0, 3, 4, 1, 12, 9, 13, 6)),
        "S4": ("Q8", (1, 4, 5, 2, 13, 10, 14, 7)),
        "S5": ("Q8", (2, 5, 3, 0, 14, 11, 12, 8)),
    },
}
ELEMENT_FACES["C3D8R"] = ELEMENT_FACES["C3D8"]
ELEMENT_FACES["C3D8I"] = ELEMENT_FACES["C3D8"]
ELEMENT_FACES["C3D20R"] = ELEMENT_FACES["C3D20"]


def _node_xyz(nd) -> Tuple[float, float, float]:
    if hasattr(nd, "x"):
        return (float(nd.x), float(nd.y), float(nd.z))
    return (float(nd[0]), float(nd[1]), float(nd[2]))


@dataclass
class SurfaceFace:
    elem_id: int
    face_label: str
    face_type: str  # "T3", "T6", "Q4", "Q8"
    nodes: Tuple[int, ...]
    coords: np.ndarray  # (n_nodes, 3)
    elem_centroid: np.ndarray  # (3,)
    bbox_min: np.ndarray  # (3,)
    bbox_max: np.ndarray  # (3,)


def face_shape(face_type: str, xi: float, eta: float) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Retorna (N, dN_dxi, dN_deta) na face de referencia."""
    if face_type == "T3":
        N = np.array([1.0 - xi - eta, xi, eta], dtype=np.float64)
        dxi = np.array([-1.0, 1.0, 0.0], dtype=np.float64)
        deta = np.array([-1.0, 0.0, 1.0], dtype=np.float64)
        return N, dxi, deta

    if face_type == "T6":
        l0 = 1.0 - xi - eta
        l1 = xi
        l2 = eta
        N = np.array([
            l0 * (2.0 * l0 - 1.0),
            l1 * (2.0 * l1 - 1.0),
            l2 * (2.0 * l2 - 1.0),
            4.0 * l0 * l1,
            4.0 * l1 * l2,
            4.0 * l2 * l0,
        ], dtype=np.float64)
        dxi = np.array([
            -(4.0 * l0 - 1.0),
            4.0 * l1 - 1.0,
            0.0,
            4.0 * (l0 - l1),
            4.0 * l2,
            -4.0 * l2,
        ], dtype=np.float64)
        deta = np.array([
            -(4.0 * l0 - 1.0),
            0.0,
            4.0 * l2 - 1.0,
            -4.0 * l1,
            4.0 * l1,
            4.0 * (l0 - l2),
        ], dtype=np.float64)
        return N, dxi, deta

    if face_type == "Q4":
        N = 0.25 * np.array([
            (1.0 - xi) * (1.0 - eta),
            (1.0 + xi) * (1.0 - eta),
            (1.0 + xi) * (1.0 + eta),
            (1.0 - xi) * (1.0 + eta),
        ], dtype=np.float64)
        dxi = 0.25 * np.array([
            -(1.0 - eta),
            (1.0 - eta),
            (1.0 + eta),
            -(1.0 + eta),
        ], dtype=np.float64)
        deta = 0.25 * np.array([
            -(1.0 - xi),
            -(1.0 + xi),
            (1.0 + xi),
            (1.0 - xi),
        ], dtype=np.float64)
        return N, dxi, deta

    if face_type == "Q8":
        omx, opx = 1.0 - xi, 1.0 + xi
        omy, opy = 1.0 - eta, 1.0 + eta
        N = np.array([
            0.25 * omx * omy * (-xi - eta - 1.0),
            0.25 * opx * omy * (xi - eta - 1.0),
            0.25 * opx * opy * (xi + eta - 1.0),
            0.25 * omx * opy * (-xi + eta - 1.0),
            0.5 * (1.0 - xi * xi) * omy,
            0.5 * opx * (1.0 - eta * eta),
            0.5 * (1.0 - xi * xi) * opy,
            0.5 * omx * (1.0 - eta * eta),
        ], dtype=np.float64)
        dxi = np.array([
            0.25 * omy * (2.0 * xi + eta),
            0.25 * omy * (2.0 * xi - eta),
            0.25 * opy * (2.0 * xi + eta),
            0.25 * opy * (2.0 * xi - eta),
            -xi * omy,
            0.5 * (1.0 - eta * eta),
            -xi * opy,
            -0.5 * (1.0 - eta * eta),
        ], dtype=np.float64)
        deta = np.array([
            0.25 * omx * (xi + 2.0 * eta),
            0.25 * opx * (-xi + 2.0 * eta),
            0.25 * opx * (xi + 2.0 * eta),
            0.25 * omx * (-xi + 2.0 * eta),
            -0.5 * (1.0 - xi * xi),
            -opx * eta,
            0.5 * (1.0 - xi * xi),
            -omx * eta,
        ], dtype=np.float64)
        return N, dxi, deta

    raise FCProfileError(f"Tipo de face nao suportado: {face_type}")


def _clamp_ref(face_type: str, xi: float, eta: float) -> Tuple[float, float]:
    if face_type in ("T3", "T6"):
        # Projecao exata no simplex {xi>=0, eta>=0, xi+eta<=1}
        if xi < 0.0 and eta < 0.0:
            return 0.0, 0.0
        if xi + eta > 1.0:
            s = xi - eta
            if s >= 1.0:
                return 1.0, 0.0
            if s <= -1.0:
                return 0.0, 1.0
            return 0.5 * (1.0 + s), 0.5 * (1.0 - s)
        return max(0.0, xi), max(0.0, eta)
    return max(-1.0, min(1.0, xi)), max(-1.0, min(1.0, eta))


def _outward_normal(
    face_type: str, coords: np.ndarray, xi: float, eta: float, elem_centroid: np.ndarray
) -> np.ndarray:
    N, dxi, deta = face_shape(face_type, xi, eta)
    x_p = N @ coords
    t1 = dxi @ coords
    t2 = deta @ coords
    n = np.cross(t1, t2)
    norm = float(np.linalg.norm(n))
    if norm < 1e-15:
        # Fallback pelos cantos
        t1 = coords[1] - coords[0]
        t2 = coords[2] - coords[0]
        n = np.cross(t1, t2)
        norm = float(np.linalg.norm(n))
    if norm > 0.0:
        n = n / norm
    # Garante normal externa apontando para fora do elemento
    face_center = coords[:3].mean(axis=0) if face_type in ("T3", "T6") else coords[:4].mean(axis=0)
    if float(np.dot(n, face_center - elem_centroid)) < 0.0:
        n = -n
    return n


def project_point_to_face(
    x_s: np.ndarray, face: SurfaceFace
) -> Tuple[float, float, np.ndarray, float, np.ndarray, np.ndarray]:
    """Projeta x_s na face; retorna (xi, eta, x_p, dist, N, normal_externa)."""
    ft = face.face_type
    coords = face.coords

    # Chute inicial no centro da face
    if ft in ("T3", "T6"):
        xi, eta = 1.0 / 3.0, 1.0 / 3.0
    else:
        xi, eta = 0.0, 0.0

    # Gauss-Newton projetado
    for _ in range(25):
        N, dxi, deta = face_shape(ft, xi, eta)
        x_p = N @ coords
        r = x_p - x_s
        t1 = dxi @ coords
        t2 = deta @ coords
        g1 = float(np.dot(r, t1))
        g2 = float(np.dot(r, t2))
        j11 = float(np.dot(t1, t1))
        j12 = float(np.dot(t1, t2))
        j22 = float(np.dot(t2, t2))
        det = j11 * j22 - j12 * j12
        if det <= 1e-24:
            break
        d_xi = -(j22 * g1 - j12 * g2) / det
        d_eta = -(-j12 * g1 + j11 * g2) / det
        nxi, neta = _clamp_ref(ft, xi + d_xi, eta + d_eta)
        if abs(nxi - xi) + abs(neta - eta) < 1e-12:
            xi, eta = nxi, neta
            break
        xi, eta = nxi, neta

    N, _, _ = face_shape(ft, xi, eta)
    best_xi, best_eta = xi, eta
    best_x = N @ coords
    best_d2 = float(np.dot(best_x - x_s, best_x - x_s))

    # Se caiu na fronteira, otimiza 1D em cada aresta para garantir minimo global
    on_boundary = False
    if ft in ("T3", "T6"):
        on_boundary = (xi <= 1e-9 or eta <= 1e-9 or xi + eta >= 1.0 - 1e-9)
        edges = [
            ((0.0, 0.0), (1.0, 0.0)),
            ((1.0, 0.0), (0.0, 1.0)),
            ((0.0, 1.0), (0.0, 0.0)),
        ]
    else:
        on_boundary = (abs(xi) >= 1.0 - 1e-9 or abs(eta) >= 1.0 - 1e-9)
        edges = [
            ((-1.0, -1.0), (1.0, -1.0)),
            ((1.0, -1.0), (1.0, 1.0)),
            ((1.0, 1.0), (-1.0, 1.0)),
            ((-1.0, 1.0), (-1.0, -1.0)),
        ]

    if on_boundary:
        for (x0, y0), (x1, y1) in edges:
            dx_e, dy_e = x1 - x0, y1 - y0
            t = 0.5
            for _ in range(15):
                exi, eeta = x0 + t * dx_e, y0 + t * dy_e
                Ne, dxi_e, deta_e = face_shape(ft, exi, eeta)
                xp_e = Ne @ coords
                tang = (dxi_e * dx_e + deta_e * dy_e) @ coords
                denom = float(np.dot(tang, tang))
                if denom <= 1e-24:
                    break
                dt = -float(np.dot(xp_e - x_s, tang)) / denom
                nt = max(0.0, min(1.0, t + dt))
                if abs(nt - t) < 1e-12:
                    t = nt
                    break
                t = nt
            exi, eeta = x0 + t * dx_e, y0 + t * dy_e
            Ne, _, _ = face_shape(ft, exi, eeta)
            xp_e = Ne @ coords
            d2 = float(np.dot(xp_e - x_s, xp_e - x_s))
            if d2 < best_d2:
                best_d2 = d2
                best_xi, best_eta = exi, eeta
                best_x = xp_e

    best_N, _, _ = face_shape(ft, best_xi, best_eta)
    normal = _outward_normal(ft, coords, best_xi, best_eta, face.elem_centroid)
    return best_xi, best_eta, best_x, math.sqrt(max(0.0, best_d2)), best_N, normal


def extract_surface_faces(
    model, surface_name: str, nodes_override: Optional[Dict[int, Tuple[float, float, float]]] = None
) -> List[SurfaceFace]:
    """Extrai todas as faces de uma *SURFACE TYPE=ELEMENT."""
    surfs_up = {k.upper(): v for k, v in model.surfaces.items()}
    sf = surfs_up.get(surface_name.upper())
    if sf is None:
        raise FCProfileError(f"*SURFACE inexistente: '{surface_name}'.")
    if sf.surf_type != "ELEMENT":
        raise FCProfileError(
            f"*SURFACE '{surface_name}' tem TYPE={sf.surf_type} (esperado TYPE=ELEMENT)."
        )
    elsets_up = {k.upper(): v for k, v in model.elsets.items()}
    nmap = nodes_override if nodes_override is not None else model.nodes

    faces: List[SurfaceFace] = []
    for target, flabel in sf.faces:
        fl = flabel.upper()
        if target.upper() in elsets_up:
            eids = elsets_up[target.upper()]
        else:
            try:
                eids = [int(target)]
            except ValueError as exc:
                raise FCProfileError(
                    f"L{sf.line}: *SURFACE '{sf.name}' referencia ELSET/elemento inexistente: '{target}'."
                ) from exc
        for eid in eids:
            el = model.elements.get(int(eid))
            if el is None:
                continue
            fmap = ELEMENT_FACES.get(el.type.upper())
            if fmap is None or fl not in fmap:
                raise FCProfileError(
                    f"L{sf.line}: *SURFACE '{sf.name}' face '{fl}' nao suportada para {el.type}."
                )
            ftype, lidx = fmap[fl]
            fnodes = tuple(int(el.nodes[k]) for k in lidx)
            fcoords = np.array([_node_xyz(nmap[nid]) for nid in fnodes], dtype=np.float64)
            ecentroid = np.mean([_node_xyz(nmap[int(nid)]) for nid in el.nodes], axis=0, dtype=np.float64)
            faces.append(SurfaceFace(
                elem_id=int(eid),
                face_label=fl,
                face_type=ftype,
                nodes=fnodes,
                coords=fcoords,
                elem_centroid=ecentroid,
                bbox_min=fcoords.min(axis=0),
                bbox_max=fcoords.max(axis=0),
            ))
    return faces


def extract_surface_nodes(model, surface_name: str) -> List[int]:
    """Extrai a lista ordenada (sem duplicatas) de nos de uma *SURFACE (NODE ou ELEMENT)."""
    surfs_up = {k.upper(): v for k, v in model.surfaces.items()}
    sf = surfs_up.get(surface_name.upper())
    if sf is None:
        raise FCProfileError(f"*SURFACE inexistente: '{surface_name}'.")
    nsets_up = {k.upper(): v for k, v in model.nsets.items()}

    out: List[int] = []
    seen: Set[int] = set()
    if sf.surf_type == "NODE":
        for tok in sf.nodes:
            if tok.upper() in nsets_up:
                nids = nsets_up[tok.upper()]
            else:
                try:
                    nids = [int(tok)]
                except ValueError as exc:
                    raise FCProfileError(
                        f"L{sf.line}: *SURFACE '{sf.name}' referencia NSET/no inexistente: '{tok}'."
                    ) from exc
            for nid in nids:
                nid_i = int(nid)
                if nid_i not in seen:
                    seen.add(nid_i)
                    out.append(nid_i)
    else:
        for face in extract_surface_faces(model, surface_name):
            for nid in face.nodes:
                if nid not in seen:
                    seen.add(nid)
                    out.append(nid)
    return out


def _avg_master_edge_length(faces: Sequence[SurfaceFace]) -> float:
    """Comprimento medio das arestas das faces mestras (para tolerancia padrao do CCX)."""
    total = 0.0
    count = 0
    for f in faces:
        n_c = 3 if f.face_type in ("T3", "T6") else 4
        for k in range(n_c):
            p0 = f.coords[k]
            p1 = f.coords[(k + 1) % n_c]
            total += float(np.linalg.norm(p1 - p0))
            count += 1
    return total / count if count > 0 else 1.0


def _find_closest_face(
    x_s: np.ndarray, faces: Sequence[SurfaceFace], max_tol: Optional[float] = None
) -> Optional[Tuple[SurfaceFace, float, float, np.ndarray, float, np.ndarray, np.ndarray]]:
    """Encontra a face mestra mais proxima de x_s (com pre-filtro AABB)."""
    best = None
    best_dist = float("inf") if max_tol is None else max_tol * 1.0001 + 1e-12

    # Ordena candidatos pela distancia a AABB para podar cedo
    cands: List[Tuple[float, int]] = []
    for idx, f in enumerate(faces):
        dx = np.maximum(0.0, np.maximum(f.bbox_min - x_s, x_s - f.bbox_max))
        d_bb = float(np.linalg.norm(dx))
        if d_bb <= best_dist:
            cands.append((d_bb, idx))
    cands.sort(key=lambda t: t[0])

    for d_bb, idx in cands:
        if d_bb > best_dist:
            break
        f = faces[idx]
        xi, eta, x_p, dist, N, normal = project_point_to_face(x_s, f)
        if dist < best_dist:
            best_dist = dist
            best = (f, xi, eta, x_p, dist, N, normal)
    return best


@dataclass
class TieBinding:
    tie_name: str
    tie_line: int
    slave_node: int
    master_nodes: Tuple[int, ...]
    weights: np.ndarray
    initial_dist: float
    adjusted: bool


def resolve_tie_bindings(model, adjust: bool = True, debug: bool = False) -> List[TieBinding]:
    """Resolve todos os *TIE do modelo e ajusta coordenadas se ADJUST=YES.

    Deve ser chamada ANTES de StaticContext(model) para que os elementos
    escravos usem as coordenadas ajustadas quando ADJUST=YES (como no CCX 2.23).
    """
    ties = getattr(model, "ties", None) or []
    if not ties:
        model._tie_bindings = []
        return []

    bindings: List[TieBinding] = []
    tied_slaves: Set[int] = set()

    for tie in ties:
        m_faces = extract_surface_faces(model, tie.master_surface)
        if not m_faces:
            raise FCProfileError(
                f"L{tie.line}: *TIE '{tie.name}' com superficie mestra '{tie.master_surface}' vazia."
            )
        s_nodes = extract_surface_nodes(model, tie.slave_surface)
        if tie.position_tolerance is not None and tie.position_tolerance > 0.0:
            tol = float(tie.position_tolerance)
        else:
            # CalculiX 2.23 (create_tietol.f): 2.5% do comprimento medio das arestas mestras
            tol = 0.025 * _avg_master_edge_length(m_faces)

        n_tied = 0
        n_adj = 0
        for s_nid in s_nodes:
            if s_nid in tied_slaves or s_nid not in model.nodes:
                continue
            x_s = np.array(_node_xyz(model.nodes[s_nid]), dtype=np.float64)
            hit = _find_closest_face(x_s, m_faces, max_tol=tol)
            if hit is None:
                continue
            face, _xi, _eta, x_p, dist, N, _normal = hit
            if dist > tol:
                continue
            # Se o no escravo ja pertence a face mestra (malha coincidente), nao vincula a si mesmo
            if s_nid in face.nodes:
                continue
            did_adj = False
            if tie.adjust and adjust and dist > 0.0:
                nd = model.nodes[s_nid]
                if hasattr(nd, "x"):
                    nd.x, nd.y, nd.z = float(x_p[0]), float(x_p[1]), float(x_p[2])
                else:
                    model.nodes[s_nid] = (float(x_p[0]), float(x_p[1]), float(x_p[2]))
                did_adj = True
                n_adj += 1
            tied_slaves.add(s_nid)
            bindings.append(TieBinding(
                tie_name=tie.name,
                tie_line=tie.line,
                slave_node=s_nid,
                master_nodes=face.nodes,
                weights=N.copy(),
                initial_dist=dist,
                adjusted=did_adj,
            ))
            n_tied += 1
        if debug:
            print(
                f"[fc_contact] *TIE '{tie.name}': {n_tied}/{len(s_nodes)} nos vinculados "
                f"(tol={tol:.6g}, adjust={tie.adjust}, ajustados={n_adj})"
            )

    model._tie_bindings = bindings
    return bindings


def tie_constraint_rows(
    model, dof_of, dirichlet_dofs: Optional[Set[int]] = None
) -> List[List[Tuple[int, float]]]:
    """Gera linhas de equacao linear para *TIE: u_{s,d} - sum_a N_a u_{m_a,d} = 0."""
    ties = getattr(model, "ties", None) or []
    if not ties:
        return []
    bindings = getattr(model, "_tie_bindings", None)
    if bindings is None:
        bindings = resolve_tie_bindings(model, adjust=False, debug=False)

    dset = dirichlet_dofs or set()
    rows: List[List[Tuple[int, float]]] = []
    for b in bindings:
        for d in (1, 2, 3):
            sdof = dof_of(b.slave_node, d)
            if sdof in dset:
                # Como no CCX (gentiedmpc.f): se o DOF escravo ja tem *BOUNDARY,
                # nao gera MPC para nao propagar a restricao aos nos mestres.
                continue
            row: List[Tuple[int, float]] = [(sdof, 1.0)]
            for m_nid, w in zip(b.master_nodes, b.weights):
                wf = float(w)
                if abs(wf) > 1e-12:
                    row.append((dof_of(m_nid, d), -wf))
            rows.append(row)
    return rows


# =============================================================================
# Parte 2: *CONTACT PAIR (NODE TO SURFACE), *SURFACE INTERACTION,
# *SURFACE BEHAVIOR (LINEAR / EXPONENTIAL) e *CLEARANCE
# =============================================================================

_GAUSS_Q4 = (
    (-1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0), 1.0),
    ( 1.0 / math.sqrt(3.0), -1.0 / math.sqrt(3.0), 1.0),
    ( 1.0 / math.sqrt(3.0),  1.0 / math.sqrt(3.0), 1.0),
    (-1.0 / math.sqrt(3.0),  1.0 / math.sqrt(3.0), 1.0),
)
_GAUSS_T3 = (
    (1.0 / 6.0, 1.0 / 6.0, 1.0 / 6.0),
    (2.0 / 3.0, 1.0 / 6.0, 1.0 / 6.0),
    (1.0 / 6.0, 2.0 / 3.0, 1.0 / 6.0),
)


def _face_nodal_areas(face: SurfaceFace) -> np.ndarray:
    """Area tributaria positiva de cada no da face (soma = area exata da face)."""
    ft = face.face_type
    coords = face.coords
    if ft == "T3":
        area = 0.5 * float(np.linalg.norm(np.cross(coords[1] - coords[0], coords[2] - coords[0])))
        return np.full(3, area / 3.0, dtype=np.float64)
    if ft == "Q4":
        areas = np.zeros(4, dtype=np.float64)
        for xi, eta, w in _GAUSS_Q4:
            N, dxi, deta = face_shape("Q4", xi, eta)
            jac = float(np.linalg.norm(np.cross(dxi @ coords, deta @ coords)))
            areas += w * jac * N
        return areas
    if ft == "T6":
        total_area = 0.0
        for xi, eta, w in _GAUSS_T3:
            _, dxi, deta = face_shape("T6", xi, eta)
            total_area += w * float(np.linalg.norm(np.cross(dxi @ coords, deta @ coords)))
        # Pesos positivos (soma = 1): 1/12 nos cantos, 1/4 nos meios de aresta
        return total_area * np.array([1.0/12.0, 1.0/12.0, 1.0/12.0, 0.25, 0.25, 0.25], dtype=np.float64)
    if ft == "Q8":
        total_area = 0.0
        for xi, eta, w in _GAUSS_Q4:
            _, dxi, deta = face_shape("Q8", xi, eta)
            total_area += w * float(np.linalg.norm(np.cross(dxi @ coords, deta @ coords)))
        # Pesos positivos (soma = 1): 1/12 nos cantos, 1/6 nos meios de aresta
        return total_area * np.array(
            [1.0/12.0, 1.0/12.0, 1.0/12.0, 1.0/12.0, 1.0/6.0, 1.0/6.0, 1.0/6.0, 1.0/6.0],
            dtype=np.float64,
        )
    raise FCProfileError(f"Tipo de face nao suportado para area tributaria: {ft}")


def compute_slave_areas(model, slave_surface: str) -> Dict[int, float]:
    """Area tributaria A_s por no escravo (TYPE=ELEMENT ou TYPE=NODE)."""
    surfs_up = {k.upper(): v for k, v in model.surfaces.items()}
    sf = surfs_up.get(slave_surface.upper())
    if sf is None:
        raise FCProfileError(f"*SURFACE escrava inexistente: '{slave_surface}'.")

    areas: Dict[int, float] = {}
    if sf.surf_type == "ELEMENT":
        for face in extract_surface_faces(model, slave_surface):
            fa = _face_nodal_areas(face)
            for nid, a in zip(face.nodes, fa):
                areas[nid] = areas.get(nid, 0.0) + float(a)
        return areas

    # TYPE=NODE: como no CCX, acumula areas das faces externas que contem o no
    s_nodes = extract_surface_nodes(model, slave_surface)
    s_set = set(s_nodes)
    face_count: Dict[Tuple[int, ...], int] = {}
    face_objs: Dict[Tuple[int, ...], SurfaceFace] = {}
    for eid, el in model.elements.items():
        if not any(int(n) in s_set for n in el.nodes):
            continue
        fmap = ELEMENT_FACES.get(el.type.upper())
        if fmap is None:
            continue
        ecentroid = np.mean([_node_xyz(model.nodes[int(nid)]) for nid in el.nodes], axis=0, dtype=np.float64)
        for fl, (ftype, lidx) in fmap.items():
            fnodes = tuple(int(el.nodes[k]) for k in lidx)
            n_c = 3 if ftype in ("T3", "T6") else 4
            key = tuple(sorted(fnodes[:n_c]))
            face_count[key] = face_count.get(key, 0) + 1
            if key not in face_objs and any(n in s_set for n in fnodes):
                fcoords = np.array([_node_xyz(model.nodes[nid]) for nid in fnodes], dtype=np.float64)
                face_objs[key] = SurfaceFace(
                    elem_id=int(eid), face_label=fl, face_type=ftype,
                    nodes=fnodes, coords=fcoords, elem_centroid=ecentroid,
                    bbox_min=fcoords.min(axis=0), bbox_max=fcoords.max(axis=0),
                )
    for key, cnt in face_count.items():
        if cnt == 1 and key in face_objs:
            face = face_objs[key]
            fa = _face_nodal_areas(face)
            for nid, a in zip(face.nodes, fa):
                if nid in s_set:
                    areas[nid] = areas.get(nid, 0.0) + float(a)
    for nid in s_nodes:
        if areas.get(nid, 0.0) <= 0.0:
            areas[nid] = 1.0
    return areas


def eval_pressure_overclosure(behavior, h: float) -> Tuple[float, float]:
    """Avalia (p, dp/dh) para overclosure h (h > 0 = penetracao)."""
    po = behavior.pressure_overclosure.upper()
    vals = behavior.values
    if po == "LINEAR":
        K = float(vals[0])
        if h > 0.0:
            return K * h, K
        return 0.0, 0.0
    if po == "EXPONENTIAL":
        c0 = float(vals[0])
        p0 = float(vals[1])
        beta = math.log(100.0) / c0
        arg = beta * h
        if arg < -40.0:
            return 0.0, 0.0
        if arg > 40.0:
            # Linearizacao suave acima de arg=40 para evitar overflow em passos de tentativa
            e40 = math.exp(40.0)
            p = p0 * e40 * (1.0 + (arg - 40.0))
            return p, p0 * e40 * beta
        p = p0 * math.exp(arg)
        return p, beta * p
    raise FCProfileError(f"PRESSURE-OVERCLOSURE={po} nao suportado.")


def _eval_amplitude(model, amp_name: Optional[str], t_step: float, t_total_before: float, period: float) -> float:
    """Avalia *AMPLITUDE em t_step; sem amplitude, rampa linear t_step / period."""
    if not amp_name:
        return t_step / period if period > 0.0 else 1.0
    amps_up = {k.upper(): v for k, v in getattr(model, "amplitudes", {}).items()}
    amp = amps_up.get(amp_name.upper())
    if amp is None:
        raise FCProfileError(f"*AMPLITUDE inexistente: '{amp_name}'.")
    t_eval = t_step if amp.time_mode == "STEP TIME" else (t_total_before + t_step)
    pts = amp.points
    if t_eval <= pts[0][0]:
        return float(pts[0][1])
    if t_eval >= pts[-1][0]:
        return float(pts[-1][1])
    for k in range(len(pts) - 1):
        t0, v0 = pts[k]
        t1, v1 = pts[k + 1]
        if t0 <= t_eval <= t1:
            if t1 <= t0:
                return float(v1)
            frac = (t_eval - t0) / (t1 - t0)
            return float(v0 + frac * (v1 - v0))
    return float(pts[-1][1])


def _assemble_step_loads_at_time(
    ctx, model, step, n_ext: int, n_solid: int, solid_map, dof_of, rot_nodes_set,
    t_step: float, t_total_before: float, period: float
) -> Tuple[np.ndarray, Dict[str, float]]:
    """Monta vetor de forcas externas f_ext no instante t_step do passo."""
    from dolfinx.fem.petsc import assemble_vector
    from fc_assembly import apply_cloads
    from inp_parser import SurfaceLoad

    b_sol = assemble_vector(ctx.L_compiled)
    b_sol.set(0.0)

    class _StepView:
        pass

    # CLOADs escalados pela amplitude ou rampa linear
    scaled_solid_cloads = []
    scaled_aux_cloads = []
    for cl in step.loads:
        fac = _eval_amplitude(model, getattr(cl, "amplitude", None), t_step, t_total_before, period)
        scl = type(cl)(cl.node, cl.dof, cl.value * fac)
        if cl.node in solid_map:
            scaled_solid_cloads.append(scl)
        else:
            scaled_aux_cloads.append(scl)

    sv = _StepView()
    sv.loads = scaled_solid_cloads
    applied = apply_cloads(ctx.V, b_sol, model, sv, True)

    if getattr(step, "body_loads", None):
        from fc_body import apply_body_loads
        dens = getattr(model, "density_resolution", None) or {}
        sv_b = _StepView()
        sv_b.body_loads = []
        for bl in step.body_loads:
            fac = _eval_amplitude(model, getattr(bl, "amplitude", None), t_step, t_total_before, period)
            sv_b.body_loads.append(type(bl)(
                bl.target, bl.kind, bl.magnitude * fac, bl.direction, bl.point, bl.elements, None, bl.line
            ))
        b_app = apply_body_loads(ctx, b_sol, model, sv_b, dens.get("rho_by_element", {}))
        for k in ("Fx", "Fy", "Fz"):
            applied[k] += b_app["F"][k]

    if step.dloads:
        from fc_pressure import apply_pressure_loads
        sv_p = _StepView()
        sv_p.dloads = []
        for dl in step.dloads:
            fac = _eval_amplitude(model, getattr(dl, "amplitude", None), t_step, t_total_before, period)
            sv_p.dloads.append(SurfaceLoad(dl.elset, dl.face, dl.value * fac))
        p_app = apply_pressure_loads(ctx, b_sol, model, sv_p)
        for k in ("Fx", "Fy", "Fz"):
            applied[k] += p_app["F"][k]

    f_ext = np.zeros(n_ext, dtype=np.float64)
    f_ext[:n_solid] = b_sol.getArray(readonly=True)
    b_sol.destroy()

    for cl in scaled_aux_cloads:
        d = dof_of(cl.node, cl.dof)
        f_ext[d] += cl.value
        if cl.node not in rot_nodes_set:
            applied["F" + "xyz"[cl.dof - 1]] += cl.value

    return f_ext, applied


def run_contact_static_step(
    model,
    step,
    output_base: str,
    ctx,
    prev_state: Optional[Dict] = None,
    solver: str = "lu",
    rtol: float = 1e-10,
    auto_lu_max_dofs: int = 0,
    debug: int = 0,
):
    """Resolve passo *STATIC com *CONTACT PAIR (NODE TO SURFACE) por Newton ativo incremental."""
    import csv
    import json
    from scipy import sparse
    from dolfinx import fem
    from dolfinx.fem.petsc import assemble_matrix
    from fc_constraints import (
        _build_node_maps,
        _assemble_springs,
        _collect_constraint_rows,
        _solve_reduced_petsc,
        build_transformation,
        transform_node_map,
        transform_axes,
    )
    from run_from_inp import _write_fc_linear_fields

    V = ctx.V
    n_solid, n_ext, solid_map, _aux_nodes, aux_map, rb_auto_nodes, dof_of, coords_of = _build_node_maps(ctx, model, step)

    # 1. Monta K_ext (elastica + molas) uma unica vez
    A_sol = assemble_matrix(ctx.a_form)
    A_sol.assemble()
    ai, aj, av = A_sol.getValuesCSR()
    if n_ext > n_solid:
        indptr_ext = np.empty(n_ext + 1, dtype=ai.dtype)
        indptr_ext[: n_solid + 1] = ai
        indptr_ext[n_solid + 1 :] = ai[-1]
    else:
        indptr_ext = ai
    K_solid_ext = sparse.csr_matrix((av.copy(), aj.copy(), indptr_ext), shape=(n_ext, n_ext))
    A_sol.destroy()

    K_sp, spring1_ground, _spring2, _n_sp = _assemble_springs(model, n_ext, dof_of, coords_of)
    K_ext = (K_solid_ext + K_sp).tocsr()

    # 2. Prepara restricoes lineares (*EQUATION, *RIGID BODY, *TIE)
    eq_rows_base, rot_nodes_set = _collect_constraint_rows(model, step, rb_auto_nodes, dof_of, coords_of)
    equation_info = [
        (int(eq.line), int(eq.terms[0][0]), int(eq.terms[0][1]))
        for eq in getattr(step, "equations", [])
    ]

    # 3. Prepara pares de contato (faces mestras, nos escravos, areas, folgas *CLEARANCE)
    interactions_up = {k.upper(): v for k, v in model.surface_interactions.items()}
    clearance_map: Dict[Tuple[str, str], float] = {}
    for cl_spec in getattr(model, "clearances", []) or []:
        clearance_map[(cl_spec.slave_surface.upper(), cl_spec.master_surface.upper())] = float(cl_spec.value)

    pair_data = []
    # CCX 2.23 (contactpairs.f): SMALL SLIDING congela os elementos de contato dentro do
    # incremento; o conjunto ativo e determinado no inicio de cada incremento.
    freeze_small = any(bool(getattr(cp, "small_sliding", False)) for cp in model.contact_pairs)
    frozen_active: Optional[List[bool]] = None
    for cp in model.contact_pairs:
        inter = interactions_up[cp.interaction.upper()]
        beh = inter.behavior
        if beh.pressure_overclosure.upper() == "LINEAR" and (not beh.values or float(beh.values[0]) <= 0.0):
            # CCX 2.23 (surfacebehaviors.f): K ausente ou <= 0 -> K = 50 * E do primeiro material, com aviso.
            first_mat = next(iter(model.materials.values()), None)
            E_ref = float(getattr(first_mat, "E", 0.0) or 0.0) if first_mat is not None else 0.0
            if E_ref <= 0.0:
                raise FCProfileError(
                    "L{0}: *SURFACE BEHAVIOR LINEAR sem K e sem modulo de Young E > 0 para o padrao do CCX "
                    "(K = 50*E).".format(int(beh.line))
                )
            import copy
            beh = copy.copy(beh)
            beh.values = [50.0 * E_ref] + list(beh.values[1:] if beh.values else [])
            w = ("AVISO: L{0}: *SURFACE BEHAVIOR LINEAR sem rigidez K > 0; usado o padrao do CCX 2.23 "
                 "K = 50*E = {1:.6g} (E = {2:.6g} do material '{3}').".format(
                     int(beh.line), 50.0 * E_ref, E_ref, first_mat.name))
            print(w)
            model.phase4_warnings = getattr(model, "phase4_warnings", [])
            if w not in model.phase4_warnings:
                model.phase4_warnings.append(w)
        m_faces = extract_surface_faces(model, cp.master_surface)
        s_nodes = extract_surface_nodes(model, cp.slave_surface)
        s_areas = compute_slave_areas(model, cp.slave_surface)
        cl_val = clearance_map.get((cp.slave_surface.upper(), cp.master_surface.upper()), 0.0)
        # Projecao inicial de cada no escravo na superficie mestra
        slave_entries = []
        for s_nid in s_nodes:
            if s_nid not in solid_map:
                continue
            x_s = np.array(_node_xyz(model.nodes[s_nid]), dtype=np.float64)
            hit = _find_closest_face(x_s, m_faces, max_tol=None)
            if hit is None:
                continue
            face, xi, eta, x_p, dist, N, normal = hit
            if s_nid in face.nodes:
                continue
            # Gap inicial com sinal: positivo = separado, negativo = penetracao inicial
            g0_geom = float(np.dot(x_s - x_p, normal))
            # Se *CLEARANCE foi especificado, substitui/desloca a folga inicial como no CCX
            if (cp.slave_surface.upper(), cp.master_surface.upper()) in clearance_map:
                g0 = cl_val
            else:
                g0 = g0_geom
            # Vetor de restricao w (u_rel_n = w^T u)
            w_dofs: List[int] = [dof_of(s_nid, 1), dof_of(s_nid, 2), dof_of(s_nid, 3)]
            w_vals: List[float] = [float(normal[0]), float(normal[1]), float(normal[2])]
            for m_nid, weight in zip(face.nodes, N):
                wf = float(weight)
                if abs(wf) > 1e-12:
                    w_dofs.extend([dof_of(m_nid, 1), dof_of(m_nid, 2), dof_of(m_nid, 3)])
                    w_vals.extend([-wf * float(normal[0]), -wf * float(normal[1]), -wf * float(normal[2])])
            slave_entries.append({
                "slave_node": s_nid,
                "area": float(s_areas.get(s_nid, 1.0)),
                "g0": g0,
                "w_dofs": np.array(w_dofs, dtype=np.int32),
                "w_vals": np.array(w_vals, dtype=np.float64),
                "master_nodes": face.nodes,
            })
        pair_data.append({
            "pair": cp,
            "behavior": beh,
            "slaves": slave_entries,
        })

    # 4. Incrementos de tempo (*STATIC)
    inc_cfg = step.static_increments or [1.0, 1.0]
    dt0 = float(inc_cfg[0]) if len(inc_cfg) >= 1 and inc_cfg[0] > 0 else 1.0
    period = float(inc_cfg[1]) if len(inc_cfg) >= 2 and inc_cfg[1] > 0 else 1.0
    dt_min = float(inc_cfg[2]) if len(inc_cfg) >= 3 and inc_cfg[2] > 0 else min(1e-5 * period, dt0 * 1e-3)
    dt_max = float(inc_cfg[3]) if len(inc_cfg) >= 4 and inc_cfg[3] > 0 else period
    t_total_before = float(getattr(step, "start_time", 0.0) or 0.0)
    direct = bool(getattr(step, "static_direct", False))

    boundary = step.boundary if step.boundary is not None else model.boundary
    tnodes = transform_node_map(model) if getattr(model, "transforms", None) else {}

    def _build_T_at_time(t_step: float):
        dirichlet: Dict[int, float] = {}
        local_rows: List[List[Tuple[int, float]]] = []
        local_rhs: List[float] = []
        solid_constrained_rows: List[Tuple[int, int, int]] = []
        for bc in boundary:
            fac = _eval_amplitude(model, getattr(bc, "amplitude", None), t_step, t_total_before, period)
            bval = float(bc.value) * fac
            if int(bc.node) in tnodes and 1 <= int(bc.dof) <= 3:
                R = transform_axes(tnodes[int(bc.node)], coords_of(int(bc.node)))
                e = R[:, int(bc.dof) - 1]
                local_rows.append([(dof_of(bc.node, k + 1), float(e[k])) for k in range(3) if abs(e[k]) > 1e-15])
                local_rhs.append(bval)
                continue
            d = dof_of(bc.node, bc.dof)
            dirichlet[d] = bval
            if d < n_solid:
                solid_constrained_rows.append((int(bc.node), int(bc.dof - 1), int(d)))
        if not dirichlet and not spring1_ground and not local_rows:
            raise RuntimeError(
                "Recusado: sistema sem DOFs prescritos (*BOUNDARY) nem molas aterradas (SPRING1)."
            )
        all_rows = list(eq_rows_base) + local_rows
        all_rhs = [0.0] * len(eq_rows_base) + local_rhs
        T_mat, u0_vec, ind_dofs = build_transformation(
            n_ext, all_rows, dirichlet, equation_info=equation_info, eq_rhs=all_rhs
        )
        return T_mat, u0_vec, ind_dofs, dirichlet, solid_constrained_rows

    def _gaps(u_vec: np.ndarray) -> List[float]:
        hs = []
        for pd in pair_data:
            for se in pd["slaves"]:
                hs.append(-(se["g0"] + float(np.dot(se["w_vals"], u_vec[se["w_dofs"]]))))
        return hs

    def _assemble_contact(u_vec: np.ndarray, touch_active: bool = False):
        f_c = np.zeros(n_ext, dtype=np.float64)
        rows_k: List[int] = []
        cols_k: List[int] = []
        vals_k: List[float] = []
        active_sig: List[bool] = []
        node_records = []
        total_fn = 0.0
        max_p = 0.0
        max_h = 0.0
        n_active = 0

        k_sl = 0
        for pd in pair_data:
            beh = pd["behavior"]
            pname = f"{pd['pair'].slave_surface}->{pd['pair'].master_surface}"
            for se in pd["slaves"]:
                wd = se["w_dofs"]
                wv = se["w_vals"]
                g = se["g0"] + float(np.dot(wv, u_vec[wd]))
                h = -g
                p, dp_dh = eval_pressure_overclosure(beh, h)
                if frozen_active is not None and not frozen_active[k_sl]:
                    # SMALL SLIDING: no inativo no inicio do incremento nao gera contato neste incremento.
                    p, dp_dh = 0.0, 0.0
                k_sl += 1
                frozen_off = frozen_active is not None and not frozen_active[k_sl - 1]
                if touch_active and not frozen_off and beh.pressure_overclosure.upper() == "LINEAR" and h >= -1e-12 and dp_dh == 0.0:
                    dp_dh = float(beh.values[0])
                is_act = (p > 0.0 or dp_dh > 0.0)
                active_sig.append(h > 0.0)
                fn = se["area"] * p
                if is_act:
                    n_active += 1
                    total_fn += fn
                    if p > max_p:
                        max_p = p
                    if h > max_h:
                        max_h = h
                    f_c[wd] -= fn * wv
                    k_eff = se["area"] * dp_dh
                    if k_eff > 0.0:
                        nd_w = len(wd)
                        for a in range(nd_w):
                            va = k_eff * wv[a]
                            da = int(wd[a])
                            for b in range(nd_w):
                                rows_k.append(da)
                                cols_k.append(int(wd[b]))
                                vals_k.append(va * wv[b])
                node_records.append({
                    "pair": pname,
                    "slave_node": se["slave_node"],
                    "area": se["area"],
                    "gap": g,
                    "overclosure": h,
                    "cpress": p,
                    "fn": fn,
                    "active": bool(h > 0.0),
                })
        K_c = sparse.coo_matrix((vals_k, (rows_k, cols_k)), shape=(n_ext, n_ext)).tocsr()
        return f_c, K_c, tuple(active_sig), node_records, n_active, total_fn, max_p, max_h

    # Estado inicial (herda do passo anterior se houver)
    u_cur = np.zeros(n_ext, dtype=np.float64)
    if prev_state and prev_state.get("u_ext") is not None and len(prev_state["u_ext"]) == n_ext:
        u_cur = prev_state["u_ext"].copy()

    solver_used = 'lu' if (solver == 'auto' and n_ext < (auto_lu_max_dofs or 30000)) else ('cg-gamg' if solver == 'auto' else solver)
    inc_history = []
    t_cur = 0.0
    dt = min(dt0, period)
    inc_num = 0
    last_solver_info = {}
    last_node_records = []
    last_f_ext = np.zeros(n_ext, dtype=np.float64)
    last_f_c = np.zeros(n_ext, dtype=np.float64)
    last_applied = {"Fx": 0.0, "Fy": 0.0, "Fz": 0.0}
    last_dirichlet: Dict[int, float] = {}
    last_solid_bc_rows: List[Tuple[int, int, int]] = []

    while t_cur < period - 1e-12 * period:
        dt = min(dt, period - t_cur, dt_max)
        t_try = t_cur + dt
        if abs(t_try - period) < 1e-12 * period:
            t_try = period

        T_mat, u0_vec, ind_dofs, dirichlet, solid_bc_rows = _build_T_at_time(t_try)
        f_ext, applied = _assemble_step_loads_at_time(
            ctx, model, step, n_ext, n_solid, solid_map, dof_of, rot_nodes_set,
            t_try, t_total_before, period
        )
        # Chute inicial u_ind a partir do incremento anterior
        u_ind = u_cur[ind_dofs].copy() if len(ind_dofs) > 0 else np.zeros(0, dtype=np.float64)
        u_trial = T_mat @ u_ind + u0_vec

        f_red_norm = float(np.linalg.norm(T_mat.T @ f_ext)) if len(ind_dofs) > 0 else 0.0
        tol_res = max(1e-8 * f_red_norm, 1e-9)

        converged = False
        prev_sig = None
        newton_iters = 0
        if freeze_small:
            # Conjunto ativo congelado: nos escravos com penetracao h > 0 no estado convergido
            # do incremento anterior (inicio deste incremento), como no CCX.
            frozen_active = [hh > 0.0 for hh in _gaps(u_cur)]
        for it in range(1, 51):
            newton_iters = it
            f_c, K_c, sig, node_recs, n_act, tot_fn, max_p, max_h = _assemble_contact(u_trial, touch_active=(it == 1))
            r_ext = f_ext - (K_ext @ u_trial) - f_c
            r_red = T_mat.T @ r_ext
            r_norm = float(np.linalg.norm(r_red))
            # Residuo em equilibrio com o conjunto ativo avaliado neste proprio u_trial:
            # o estado e consistente por construcao. Exigir sig == prev_sig fazia o Newton
            # oscilar quando h ~ 0 (nos apenas se tocando, h = +/-0 por arredondamento).
            if r_norm <= tol_res:
                converged = True
                break

            K_red = (T_mat.T @ (K_ext + K_c) @ T_mat).tocsr()
            du_ind, s_info = _solve_reduced_petsc(K_red, r_red, solver_used, rtol, debug=0)
            last_solver_info = s_info

            # Busca de linha simples (backtracking) para EXPONENTIAL ou mudanca de conjunto ativo
            alpha = 1.0
            best_u_ind = u_ind + du_ind
            best_u = T_mat @ best_u_ind + u0_vec
            f_c_n, _, sig_n, _, _, _, _, _ = _assemble_contact(best_u)
            r_n = float(np.linalg.norm(T_mat.T @ (f_ext - (K_ext @ best_u) - f_c_n)))
            if r_n > 2.0 * r_norm and it > 2:
                for step_a in (0.5, 0.25, 0.1):
                    cand_ind = u_ind + step_a * du_ind
                    cand_u = T_mat @ cand_ind + u0_vec
                    fc_c, _, _, _, _, _, _, _ = _assemble_contact(cand_u)
                    rc = float(np.linalg.norm(T_mat.T @ (f_ext - (K_ext @ cand_u) - fc_c)))
                    if rc < r_n:
                        r_n = rc
                        alpha = step_a
                        best_u_ind = cand_ind
                        best_u = cand_u

            u_ind = best_u_ind
            u_trial = best_u
            prev_sig = sig

            if r_n <= tol_res:
                f_c, K_c, sig, node_recs, n_act, tot_fn, max_p, max_h = _assemble_contact(u_trial)
                converged = True
                break

        if not converged and direct:
            # *STATIC, DIRECT: incremento fixo; o CCX nao corta o incremento. Falha explicita.
            _msg = (
                "L{0}: *STATIC, DIRECT: contato nao convergiu no incremento fixo dt={1:.6g} em t={2:.6g} "
                "apos 50 iteracoes. Com DIRECT o incremento nao pode ser cortado; reduza o incremento "
                "inicial no *STATIC ou use *STATIC sem DIRECT. Nao e sucesso.".format(
                    int(getattr(step, "line", 0) or 0), dt, t_try)
            )
            import os
            from job_io import write_run_manifest
            write_run_manifest(os.path.dirname(os.path.abspath(output_base)), {
                "status": "failed",
                "solver_run": True,
                "analysis": "static contact",
                "output_base": os.path.basename(output_base),
                "error": _msg,
                "error_class": "FCProfileError",
                "direct": True,
                "increments_converged": inc_num,
                "artifacts": [],
            })
            raise FCProfileError(_msg)
        if not converged:
            if dt * 0.5 >= dt_min:
                dt *= 0.5
                if debug:
                    print(f"[fc_contact] cutback dt -> {dt:.6g} em t={t_try:.6g}")
                continue
            raise FCProfileError(
                f"Contato nao convergiu em t={t_try:.6g} apos 50 iteracoes (dt_min={dt_min:.6g})."
            )

        inc_num += 1
        t_cur = t_try
        if any(p.partition("=")[0].strip().upper() == "INC" for p in getattr(step, "step_params", [])):
            if inc_num >= int(step.max_inc) and t_cur < period - 1e-12 * period:
                raise FCProfileError(
                    "L{0}: *STEP, parametro INC={1}: contato atingiu o numero maximo de incrementos em t={2:.6g}. "
                    "Nao e sucesso.".format(int(getattr(step, "line", 0) or 0), int(step.max_inc), t_cur))
        u_cur = u_trial
        last_node_records = node_recs
        last_f_ext = f_ext
        last_f_c = f_c
        last_applied = applied
        last_dirichlet = dirichlet
        last_solid_bc_rows = solid_bc_rows

        # Reacoes nos nos prescritos neste incremento
        rf_all = (K_ext @ u_cur) + f_c - f_ext
        rx = ry = rz = 0.0
        for d_idx in dirichlet:
            if d_idx < n_solid:
                comp = d_idx % 3
                if comp == 0:
                    rx += float(rf_all[d_idx])
                elif comp == 1:
                    ry += float(rf_all[d_idx])
                else:
                    rz += float(rf_all[d_idx])
        inc_history.append({
            "increment": inc_num,
            "time": t_cur,
            "newton_iters": newton_iters,
            "n_active": n_act,
            "total_contact_force": tot_fn,
            "max_cpress": max_p,
            "max_overclosure": max_h,
            "applied_F": {"Fx": applied["Fx"], "Fy": applied["Fy"], "Fz": applied["Fz"]},
            "reactions": {"Rx": rx, "Ry": ry, "Rz": rz},
        })
        if debug:
            print(
                f"[fc_contact] inc {inc_num} t={t_cur:.6g}: iters={newton_iters}, "
                f"active={n_act}, Fn={tot_fn:.6g}, max_CPRESS={max_p:.6g}, "
                f"R=({rx:.4g}, {ry:.4g}, {rz:.4g})"
            )

    # 5. Preenche Function uh e escreve campos padrao + artefatos de contato
    uh = fem.Function(V, name="U")
    uh.x.array[:n_solid] = u_cur[:n_solid]
    uh.x.scatter_forward()
    # VTU de U (como run_linear_static_step / fc_nonlinear): sem isto a CLI falha no manifesto.
    from job_io import write_vtk_function
    uh.name = "displacement"
    write_vtk_function(ctx.domain.comm, uh, output_base, debug=debug)

    # Monta b_ext_eff = f_ext - f_c como PETSc Vec para _write_fc_linear_fields
    # Assim K_solid * u - b_ext_eff = K_solid * u + f_c - f_ext = RF exato.
    from dolfinx.fem.petsc import assemble_vector
    b_ext = assemble_vector(ctx.L_compiled)
    b_ext.set(0.0)
    b_ext.getArray()[:] = last_f_ext[:n_solid] - last_f_c[:n_solid]

    extra = _write_fc_linear_fields(
        ctx.domain, uh, ctx.v, ctx.sigma, ctx.epsilon, b_ext, ctx.a_form,
        model, output_base, debug,
        constrained_rows=last_solid_bc_rows,
        applied=last_applied,
        ctx=ctx,
    )
    b_ext.destroy()

    # Escreve artefatos de contato (<output_base>_contact.json e .csv)
    cjson_path = f"{output_base}_contact.json"
    ccsv_path = f"{output_base}_contact.csv"
    contact_summary = {
        "n_pairs": len(pair_data),
        "n_increments": inc_num,
        "increments": inc_history,
        "final_nodes": last_node_records,
    }
    with open(cjson_path, "w", encoding="utf-8") as f:
        json.dump(contact_summary, f, indent=2)
    with open(ccsv_path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["pair", "slave_node", "area", "gap", "overclosure", "cpress", "fn", "active"])
        for nr in last_node_records:
            w.writerow([
                nr["pair"], nr["slave_node"], f"{nr['area']:.10g}",
                f"{nr['gap']:.10g}", f"{nr['overclosure']:.10g}",
                f"{nr['cpress']:.10g}", f"{nr['fn']:.10g}", int(nr["active"]),
            ])

    extra["analysis"] = "static"
    extra["contact"] = contact_summary
    extra["solver"] = last_solver_info
    extra.setdefault("artifacts", []).extend([
        {"path": cjson_path, "field": "CONTACT", "location": "json",
         "note": "historico por incremento e estado final dos nos escravos (gap, overclosure, CPRESS, Fn)"},
        {"path": ccsv_path, "field": "CONTACT", "location": "csv",
         "note": "estado final dos nos escravos (gap, overclosure, CPRESS, Fn, active)"},
    ])

    if prev_state is not None:
        prev_state["u"] = uh
        prev_state["u_ext"] = u_cur.copy()

    return uh, extra
