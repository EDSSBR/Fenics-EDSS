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
