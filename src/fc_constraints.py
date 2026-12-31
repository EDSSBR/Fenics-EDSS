"""Vinculos lineares (*EQUATION, *RIGID BODY) e molas lineares (*SPRING) no DOLFINx.

Abordagem: eliminacao exata via matriz de transformacao esparsa T (condensacao
de DOFs dependentes e prescritos: u_ext = T u_ind + u_0).

Por que eliminacao via T (em vez de multiplicadores de Lagrange):
1. Preserva simetria e positividade definida (SPD): K_red = T^T K_ext T e SPD e
   menor que K_ext, funcionando tanto com LU direto quanto com CG+GAMG (KSPCG).
   Multiplicadores de Lagrange geram sistema indefinido em ponto de sela.
2. Mesma semantica do CalculiX 2.23 (mpc.f / remastruct.f), que elimina o DOF
   dependente da matriz de rigidez.
3. Suporta nativamente nos auxiliares fora da malha solida (extremidades livres
   de SPRINGA/SPRING2, REF NODE e ROT NODE de *RIGID BODY, nos dummy de
   *EQUATION nao homogenea) via espaco estendido N_ext = N_solid + 3 * N_aux.
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np
from scipy import sparse

from fc_assembly import CoordLookup, apply_cloads, log_fc_stage
from fc_profile import FCProfileError


def has_linear_constraints(model, step) -> bool:
    """True se o modelo/passo usa *EQUATION, *SPRING ou *RIGID BODY."""
    if getattr(model, "spring_elements", None):
        return True
    if getattr(model, "rigid_bodies", None):
        return True
    if getattr(model, "ties", None):
        return True
    if getattr(step, "equations", None) or getattr(model, "equations", None):
        return True
    if getattr(model, "transforms", None):
        tnodes = transform_node_map(model)
        boundary = step.boundary if step.boundary is not None else model.boundary
        if any(int(bc.node) in tnodes for bc in boundary):
            return True
    return False


def transform_node_map(model) -> Dict[int, Dict]:
    """no -> *TRANSFORM efetivo (a ultima transformacao vale, como no CCX)."""
    out: Dict[int, Dict] = {}
    nsets_up = {k.upper(): v for k, v in model.nsets.items()}
    for tr in getattr(model, "transforms", []) or []:
        for nid in nsets_up.get(tr["nset"].upper(), []):
            out[int(nid)] = tr
    return out


def transform_axes(tr, xyz) -> np.ndarray:
    from fc_materials import rect_axes, cyl_axes
    if tr.get("cylindrical"):
        return cyl_axes(tr["data"], xyz)
    return rect_axes(tr["data"])


def build_transformation(
    n_ext: int,
    eq_rows: List[List[Tuple[int, float]]],
    dirichlet: Dict[int, float],
    tol: float = 1e-12,
    equation_info: Optional[List[Tuple[int, int, int]]] = None,
    eq_rhs: Optional[List[float]] = None,
) -> Tuple[sparse.csr_matrix, np.ndarray, List[int]]:
    """Eliminacao algebrica exata de restricoes lineares + Dirichlet."""
    expr: Dict[int, Tuple[Dict[int, float], float]] = {}
    dependents: Dict[int, Set[int]] = {}

    for d, val in dirichlet.items():
        expr[int(d)] = ({}, float(val))

    # As primeiras len(equation_info) linhas vem de *EQUATION do usuario.
    # As seguintes sao geradas por *RIGID BODY, que mantem seu tratamento anterior.
    seen_equations: Dict[int, int] = {}
    n_user = len(equation_info) if equation_info is not None else 0

    for row_idx, row_terms in enumerate(eq_rows):
        if not row_terms:
            continue
        pref_dof = int(row_terms[0][0])
        strict = row_idx < n_user
        if strict:
            from inp_capabilities import equation_conflict_message
            line_no, nid, dof_v = equation_info[row_idx]
            if pref_dof in dirichlet:
                raise FCProfileError(equation_conflict_message(line_no, nid, dof_v))
            if pref_dof in seen_equations:
                raise FCProfileError(equation_conflict_message(
                    line_no, nid, dof_v, previous_line=seen_equations[pref_dof]))
            seen_equations[pref_dof] = line_no
        row: Dict[int, float] = {}
        rhs = float(eq_rhs[row_idx]) if eq_rhs is not None and row_idx < len(eq_rhs) else 0.0
        for j, c in row_terms:
            j = int(j)
            c = float(c)
            if j in expr:
                cmap, c0 = expr[j]
                rhs -= c * c0
                for k, ck in cmap.items():
                    row[k] = row.get(k, 0.0) + c * ck
            else:
                row[j] = row.get(j, 0.0) + c

        if row:
            max_c = max(abs(v) for v in row.values())
            if max_c > 0.0:
                row = {k: v for k, v in row.items() if abs(v) > tol * max_c}
            else:
                row = {}

        if not row:
            if abs(rhs) > 1e-9:
                raise FCProfileError(
                    "Restricoes lineares incompativeis (*EQUATION/*RIGID BODY/*BOUNDARY): "
                    "0 = {0:.6e}.".format(rhs)
                )
            continue

        max_c = max(abs(v) for v in row.values())
        if strict:
            line_no, nid, dof_v = equation_info[row_idx]
            if pref_dof not in row or row[pref_dof] == 0.0:
                raise FCProfileError(
                    "L{0}: *EQUATION no {1}, DOF {2}: o DOF dependente (1o termo) nao pode ser "
                    "eliminado apos substituir as demais restricoes; nenhum outro pivo sera usado.".format(
                        line_no, nid, dof_v))
            piv = pref_dof
        elif pref_dof in row and abs(row[pref_dof]) >= 1e-6 * max_c:
            piv = pref_dof
        else:
            piv = max(row.items(), key=lambda kv: abs(kv[1]))[0]

        cp = row[piv]
        new_cmap: Dict[int, float] = {}
        for k, ck in row.items():
            if k != piv:
                new_cmap[k] = -ck / cp
        new_c0 = rhs / cp

        # Retro-substitui 'piv' em todas as expressoes existentes que dependem dele.
        affected = list(dependents.pop(piv, set()))
        for d in affected:
            dcmap, dc0 = expr[d]
            w = dcmap.pop(piv, 0.0)
            if w == 0.0:
                continue
            dc0 += w * new_c0
            for k, ck in new_cmap.items():
                nv = dcmap.get(k, 0.0) + w * ck
                if abs(nv) <= 1e-15:
                    dcmap.pop(k, None)
                    if k in dependents:
                        dependents[k].discard(d)
                else:
                    dcmap[k] = nv
                    dependents.setdefault(k, set()).add(d)
            expr[d] = (dcmap, dc0)

        expr[piv] = (new_cmap, new_c0)
        for k in new_cmap:
            dependents.setdefault(k, set()).add(piv)

    ind_dofs = [d for d in range(n_ext) if d not in expr]
    ind_pos = {d: idx for idx, d in enumerate(ind_dofs)}
    n_ind = len(ind_dofs)

    rows_t: List[int] = []
    cols_t: List[int] = []
    vals_t: List[float] = []
    u_0 = np.zeros(n_ext, dtype=np.float64)

    for idx, d in enumerate(ind_dofs):
        rows_t.append(d)
        cols_t.append(idx)
        vals_t.append(1.0)

    for d, (cmap, c0) in expr.items():
        u_0[d] = c0
        for k, ck in cmap.items():
            rows_t.append(d)
            cols_t.append(ind_pos[k])
            vals_t.append(ck)

    T = sparse.coo_matrix((vals_t, (rows_t, cols_t)), shape=(n_ext, n_ind), dtype=np.float64).tocsr()
    return T, u_0, ind_dofs


def _build_node_maps(ctx, model, step):
    """Mapeia nos solidos (INP -> ponto DOLFINx) e aloca nos auxiliares.

    Usa mapeamento topologico exato celula-a-celula (geom_dofmap <-> V.dofmap)
    para suportar nos coincidentes em interfaces *EQUATION/*TIE sem ambiguidade.
    """
    V = ctx.V
    domain = ctx.domain
    dof_coords = V.tabulate_dof_coordinates()
    geom_coords = np.asarray(domain.geometry.x)
    bs = int(V.dofmap.index_map_bs)
    n_solid = int(V.dofmap.index_map.size_local * bs)

    # Mapeamento geom_idx -> INP nid via ctx.nid_to_geom
    geom_to_nid: Dict[int, int] = {int(gi): int(nid) for nid, gi in ctx.nid_to_geom.items()}
    gdmap = domain.geometry.dofmaps[0] if hasattr(domain.geometry, "dofmaps") else domain.geometry.dofmap
    ncells = int(domain.topology.index_map(domain.topology.dim).size_local)
    solid_map: Dict[int, int] = {}
    for c in range(ncells):
        g_nodes = gdmap.links(c) if hasattr(gdmap, "links") else gdmap[c]
        v_nodes = V.dofmap.cell_dofs(c)
        gx = geom_coords[g_nodes, :3]
        vx = dof_coords[v_nodes, :3]
        # Dentro de uma mesma celula nao degenerada, todos os nos sao distintos
        for k, gi in enumerate(g_nodes):
            nid = geom_to_nid.get(int(gi))
            if nid is None or nid in solid_map:
                continue
            dists = np.linalg.norm(vx - gx[k], axis=1)
            j = int(np.argmin(dists))
            if float(dists[j]) > 1e-5:
                raise FCProfileError("No solido {0} sem correspondencia de DOF na celula {1}.".format(nid, c))
            solid_map[nid] = int(v_nodes[j])

    needed_nodes: Set[int] = set()
    for sel in getattr(model, "spring_elements", {}).values():
        needed_nodes.update(sel.nodes)
    for eq in getattr(step, "equations", []):
        for ntok, _, _ in eq.terms:
            if ntok.lstrip("+-").isdigit():
                needed_nodes.add(int(ntok))
    for rb in getattr(model, "rigid_bodies", []):
        if rb.ref_node is not None:
            needed_nodes.add(rb.ref_node)
        if rb.rot_node is not None:
            needed_nodes.add(rb.rot_node)
    for cl in step.loads:
        if cl.node in model.nodes:
            needed_nodes.add(cl.node)
    boundary = step.boundary if step.boundary is not None else model.boundary
    for bc in boundary:
        if bc.node in model.nodes:
            needed_nodes.add(bc.node)

    aux_nodes: List[int] = sorted(n for n in needed_nodes if n not in solid_map)
    aux_coords: Dict[int, Tuple[float, float, float]] = {
        nid: (model.nodes[nid].x, model.nodes[nid].y, model.nodes[nid].z) for nid in aux_nodes
    }

    next_auto = -1
    rb_auto_nodes: List[Tuple[int, int]] = []
    for rb in getattr(model, "rigid_bodies", []):
        ref_id = rb.ref_node
        if ref_id is None:
            ref_id = next_auto
            next_auto -= 1
            aux_nodes.append(ref_id)
            aux_coords[ref_id] = (0.0, 0.0, 0.0)
        rot_id = rb.rot_node
        if rot_id is None:
            rot_id = next_auto
            next_auto -= 1
            aux_nodes.append(rot_id)
            aux_coords[rot_id] = (0.0, 0.0, 0.0)
        rb_auto_nodes.append((ref_id, rot_id))

    aux_map: Dict[int, int] = {nid: n_solid + 3 * idx for idx, nid in enumerate(aux_nodes)}
    n_ext = n_solid + 3 * len(aux_nodes)

    def dof_of(nid: int, dof123: int) -> int:
        if nid in solid_map:
            return bs * solid_map[nid] + (dof123 - 1)
        if nid in aux_map:
            return aux_map[nid] + (dof123 - 1)
        raise FCProfileError("No {0} nao mapeado no sistema estendido.".format(nid))

    def coords_of(nid: int) -> Tuple[float, float, float]:
        if nid in model.nodes:
            nd = model.nodes[nid]
            return (nd.x, nd.y, nd.z)
        return aux_coords[nid]

    return n_solid, n_ext, solid_map, aux_nodes, aux_map, rb_auto_nodes, dof_of, coords_of


def _assemble_springs(model, n_ext: int, dof_of, coords_of):
    """Monta matriz de rigidez esparsa das molas lineares (SPRING1, SPRING2, SPRINGA)."""
    sp_elems = getattr(model, "spring_elements", {}) or {}
    springs = getattr(model, "springs", []) or []
    if not sp_elems:
        return sparse.csr_matrix((n_ext, n_ext), dtype=np.float64), [], [], 0

    elsets_up = {k.upper(): v for k, v in model.elsets.items()}
    rows: List[int] = []
    cols: List[int] = []
    vals: List[float] = []
    spring1_ground: List[Tuple[int, int, int, float]] = []
    spring2_cross: List[Tuple[int, int, int, int, float]] = []
    n_assembled = 0

    for sp in springs:
        k = float(sp.stiffness)
        for eid in elsets_up[sp.elset.upper()]:
            sel = sp_elems[eid]
            st = sel.type.upper()
            n_assembled += 1
            if st == "SPRING1":
                nid = sel.nodes[0]
                d = dof_of(nid, sp.dof1)
                rows.append(d); cols.append(d); vals.append(k)
                spring1_ground.append((nid, sp.dof1, d, k))
            elif st == "SPRING2":
                n1, n2 = sel.nodes[0], sel.nodes[1]
                d1 = dof_of(n1, sp.dof1)
                d2 = dof_of(n2, sp.dof2)
                rows.extend([d1, d1, d2, d2])
                cols.extend([d1, d2, d1, d2])
                vals.extend([k, -k, -k, k])
                if sp.dof1 != sp.dof2:
                    spring2_cross.append((sp.dof1, d1, sp.dof2, d2, k))
            elif st == "SPRINGA":
                n1, n2 = sel.nodes[0], sel.nodes[1]
                x1 = np.array(coords_of(n1), dtype=np.float64)
                x2 = np.array(coords_of(n2), dtype=np.float64)
                vec = x2 - x1
                L = float(np.linalg.norm(vec))
                if L <= 1e-12:
                    raise FCProfileError("SPRINGA elemento {0} com comprimento nulo.".format(eid))
                e = vec / L
                g = np.concatenate([-e, e])
                dofs = [dof_of(n1, 1), dof_of(n1, 2), dof_of(n1, 3),
                        dof_of(n2, 1), dof_of(n2, 2), dof_of(n2, 3)]
                for a in range(6):
                    for b in range(6):
                        v = k * g[a] * g[b]
                        if abs(v) > 0.0:
                            rows.append(dofs[a]); cols.append(dofs[b]); vals.append(v)

    K_sp = sparse.coo_matrix((vals, (rows, cols)), shape=(n_ext, n_ext), dtype=np.float64).tocsr()
    return K_sp, spring1_ground, spring2_cross, n_assembled


def _rigid_body_dependent_dofs(model, rb_auto_nodes) -> Dict[Tuple[int, int], int]:
    """(no, dof 1..3) -> linha do *RIGID BODY, para os nos dependentes de cada corpo.

    REF NODE e ROT NODE (informados ou automaticos) nao sao dependentes.
    """
    elsets_up = {k.upper(): v for k, v in model.elsets.items()}
    nsets_up = {k.upper(): v for k, v in model.nsets.items()}
    out: Dict[Tuple[int, int], int] = {}
    for rb, (ref_id, rot_id) in zip(getattr(model, "rigid_bodies", []), rb_auto_nodes):
        if rb.nset:
            body = list(nsets_up[rb.nset.upper()])
        else:
            body = []
            for eid in elsets_up[rb.elset.upper()]:
                el = model.elements.get(eid) or getattr(model, "spring_elements", {}).get(eid)
                if el:
                    body.extend(el.nodes)
        for nid in body:
            nid = int(nid)
            if nid == ref_id or nid == rot_id:
                continue
            for d in (1, 2, 3):
                out.setdefault((nid, d), int(rb.line))
    return out


def _collect_constraint_rows(model, step, rb_auto_nodes, dof_of, coords_of, dirichlet_dofs=None):
    """Monta todas as linhas de restricao linear de *EQUATION, *RIGID BODY e *TIE."""
    eq_rows: List[List[Tuple[int, float]]] = []

    eq_transforms = transform_node_map(model) if getattr(model, "transforms", None) else {}
    for eq in getattr(step, "equations", []):
        row = []
        for term_index, (ntok, dof_v, coef_v) in enumerate(eq.terms):
            nid = int(ntok)
            dof_v = int(dof_v)
            if nid in eq_transforms and dof_v in (1, 2, 3):
                # CCX 2.23 sec. 7.135: *TRANSFORM tambem define o sistema local das MPC (*EQUATION).
                axes = transform_axes(eq_transforms[nid], coords_of(nid))
                axis = axes[:, dof_v - 1]
                order = sorted(range(3), key=lambda k: -abs(float(axis[k])))
                for k in order:
                    if float(axis[k]) != 0.0 and abs(float(axis[k])) > 1e-15:
                        row.append((dof_of(nid, k + 1), float(coef_v) * float(axis[k])))
            else:
                row.append((dof_of(nid, dof_v), float(coef_v)))
        eq_rows.append(row)

    elsets_up = {k.upper(): v for k, v in model.elsets.items()}
    nsets_up = {k.upper(): v for k, v in model.nsets.items()}
    rot_nodes_set: Set[int] = set()
    for rb, (ref_id, rot_id) in zip(getattr(model, "rigid_bodies", []), rb_auto_nodes):
        rot_nodes_set.add(rot_id)
        if rb.nset:
            body_nodes = list(dict.fromkeys(nsets_up[rb.nset.upper()]))
        else:
            body_nodes_s: List[int] = []
            seen: Set[int] = set()
            for eid in elsets_up[rb.elset.upper()]:
                el = model.elements.get(eid) or model.spring_elements.get(eid)
                if el:
                    for nid in el.nodes:
                        if nid not in seen:
                            seen.add(nid)
                            body_nodes_s.append(nid)
            body_nodes = body_nodes_s

        xref = np.array(coords_of(ref_id), dtype=np.float64)
        u_ref = [dof_of(ref_id, 1), dof_of(ref_id, 2), dof_of(ref_id, 3)]
        th = [dof_of(rot_id, 1), dof_of(rot_id, 2), dof_of(rot_id, 3)]

        for p in body_nodes:
            if p == ref_id or p == rot_id:
                continue
            xp = np.array(coords_of(p), dtype=np.float64)
            rx, ry, rz = float(xp[0] - xref[0]), float(xp[1] - xref[1]), float(xp[2] - xref[2])
            eq_rows.append([(dof_of(p, 1), 1.0), (u_ref[0], -1.0), (th[1], -rz), (th[2], ry)])
            eq_rows.append([(dof_of(p, 2), 1.0), (u_ref[1], -1.0), (th[0], rz), (th[2], -rx)])
            eq_rows.append([(dof_of(p, 3), 1.0), (u_ref[2], -1.0), (th[0], -ry), (th[1], rx)])

    if getattr(model, "ties", None):
        from fc_contact import tie_constraint_rows
        dset = set(dirichlet_dofs) if dirichlet_dofs is not None else set()
        if dirichlet_dofs is None:
            bcs = step.boundary if step.boundary is not None else model.boundary
            for bc in bcs:
                try:
                    dset.add(dof_of(int(bc.node), int(bc.dof)))
                except Exception:
                    pass
        eq_rows.extend(tie_constraint_rows(model, dof_of, dirichlet_dofs=dset))

    return eq_rows, rot_nodes_set


def _solve_reduced_petsc(K_red: sparse.csr_matrix, f_red: np.ndarray, solver_used: str, rtol: float, debug: int):
    """Resolve K_red u_ind = f_red via PETSc KSP (LU ou CG+GAMG)."""
    from petsc4py import PETSc
    from job_io import mark_solver_started

    n_ind = K_red.shape[0]
    mark_solver_started()
    if n_ind == 0:
        return np.zeros(0, dtype=np.float64), {
            "type": solver_used, "iterations": 0, "converged_reason": 4,
            "converged_reason_name": "TRIVIAL_ZERO_IND_DOFS",
            "true_residual_rel": 0.0, "ok": True, "n_ind_dofs": 0,
        }

    A_p = PETSc.Mat().createAIJ(
        size=(n_ind, n_ind),
        csr=(
            K_red.indptr.astype(PETSc.IntType),
            K_red.indices.astype(PETSc.IntType),
            K_red.data.astype(np.float64),
        ),
        comm=PETSc.COMM_SELF,
    )
    A_p.assemble()
    b_p = PETSc.Vec().createWithArray(np.ascontiguousarray(f_red, dtype=np.float64), comm=PETSc.COMM_SELF)
    x_p = b_p.duplicate()
    x_p.set(0.0)

    ksp = PETSc.KSP().create(PETSc.COMM_SELF)
    ksp.setOperators(A_p)
    if solver_used == "lu":
        ksp.setType("preonly")
        pc = ksp.getPC()
        pc.setType("lu")
        try:
            pc.setFactorSolverType("mumps")
        except Exception:
            pass
    else:
        ksp.setType("cg")
        pc = ksp.getPC()
        pc.setType("gamg")
        ksp.setTolerances(rtol=float(rtol), atol=1e-14, max_it=5000)

    ksp.solve(b_p, x_p)
    reason = int(ksp.getConvergedReason())
    its = int(ksp.getIterationNumber())
    u_ind = x_p.getArray(readonly=True).copy()

    res_vec = K_red @ u_ind - f_red
    rnorm = float(np.linalg.norm(res_vec))
    bnorm = float(np.linalg.norm(f_red))
    rel_res = rnorm / bnorm if bnorm > 0.0 else rnorm

    A_p.destroy(); b_p.destroy(); x_p.destroy(); ksp.destroy()

    if reason <= 0:
        raise RuntimeError(
            "Solver PETSc no sistema reduzido (Fase 2) nao convergiu: reason={0}, its={1}, rel_res={2:.3e}".format(
                reason, its, rel_res
            )
        )
    if debug:
        print("Constraint solver ({0}): n_ind={1} its={2} rel_res={3:.3e}".format(
            solver_used, n_ind, its, rel_res
        ))
    return u_ind, {
        "type": solver_used,
        "pc": "lu" if solver_used == "lu" else "gamg",
        "ksp": "preonly" if solver_used == "lu" else "cg",
        "rtol": None if solver_used == "lu" else float(rtol),
        "iterations": its,
        "converged_reason": reason,
        "residual_norm": rnorm,
        "rhs_norm": bnorm,
        "true_residual_rel": rel_res,
        "ok": True,
        "n_ind_dofs": n_ind,
    }


def solve_static_with_constraints(
    ctx, model, step, solver_used: str, rtol: float, debug: int,
    output_base: str, stages, t0: float, write_fields_fn, write_vtk_fn, auto_info=None,
):
    """Resolve passo estatico linear com *EQUATION, *SPRING e/ou *RIGID BODY."""
    from dolfinx import fem
    from dolfinx.fem.petsc import assemble_matrix, assemble_vector

    V = ctx.V
    domain = ctx.domain

    n_solid, n_ext, solid_map, aux_nodes, aux_map, rb_auto_nodes, dof_of, coords_of = _build_node_maps(ctx, model, step)
    log_fc_stage("constraints_node_maps", t0, stages)

    A_sol = assemble_matrix(ctx.a_form, bcs=[])
    A_sol.assemble()
    ai, aj, av = A_sol.getValuesCSR()
    if n_ext > n_solid:
        indptr_ext = np.concatenate([ai, np.full(n_ext - n_solid, ai[-1], dtype=ai.dtype)])
    else:
        indptr_ext = ai
    K_solid_ext = sparse.csr_matrix((av.copy(), aj.copy(), indptr_ext), shape=(n_ext, n_ext))
    A_sol.destroy()

    K_sp, spring1_ground, spring2_cross, n_sp = _assemble_springs(model, n_ext, dof_of, coords_of)
    K_ext = (K_solid_ext + K_sp).tocsr()
    log_fc_stage("constraints_assemble_K", t0, stages)

    b_sol = assemble_vector(ctx.L_compiled)
    solid_loads = [cl for cl in step.loads if cl.node in solid_map]
    aux_loads = [cl for cl in step.loads if cl.node not in solid_map]

    class _StepView:
        pass
    sv = _StepView()
    sv.loads = solid_loads
    applied = apply_cloads(V, b_sol, model, sv, True)

    if getattr(step, "body_loads", None):
        from fc_body import apply_body_loads
        dens = getattr(model, "density_resolution", None) or {}
        b_applied = apply_body_loads(ctx, b_sol, model, step, dens.get("rho_by_element", {}))
        for key in ("Fx", "Fy", "Fz"):
            applied[key] += b_applied["F"][key]
        applied["body"] = b_applied

    if step.dloads:
        from fc_pressure import apply_pressure_loads
        p_applied = apply_pressure_loads(ctx, b_sol, model, step)
        for key in ("Fx", "Fy", "Fz"):
            applied[key] += p_applied["F"][key]
        applied["pressure"] = p_applied

    f_ext = np.zeros(n_ext, dtype=np.float64)
    f_ext[:n_solid] = b_sol.getArray(readonly=True)
    b_sol_copy = b_sol.copy()
    b_sol.destroy()

    eq_rows, rot_nodes_set = _collect_constraint_rows(model, step, rb_auto_nodes, dof_of, coords_of)

    for cl in aux_loads:
        d = dof_of(cl.node, cl.dof)
        f_ext[d] += cl.value
        if cl.node not in rot_nodes_set:
            applied["F" + "xyz"[cl.dof - 1]] += cl.value

    boundary = step.boundary if step.boundary is not None else model.boundary
    dirichlet: Dict[int, float] = {}
    solid_constrained_rows: List[Tuple[int, int, int]] = []
    tnodes = transform_node_map(model) if getattr(model, "transforms", None) else {}
    local_rows: List[List[Tuple[int, float]]] = []
    local_rhs: List[float] = []
    for bc in boundary:
        if int(bc.node) in tnodes and 1 <= int(bc.dof) <= 3:
            # Fase 4: *BOUNDARY em no com *TRANSFORM: o DOF e local.
            R = transform_axes(tnodes[int(bc.node)], coords_of(int(bc.node)))
            e = R[:, int(bc.dof) - 1]
            local_rows.append([(dof_of(bc.node, k + 1), float(e[k])) for k in range(3) if abs(e[k]) > 1e-15])
            local_rhs.append(float(bc.value))
            continue
        d = dof_of(bc.node, bc.dof)
        dirichlet[d] = float(bc.value)
        if d < n_solid:
            solid_constrained_rows.append((int(bc.node), int(bc.dof - 1), int(d)))

    if not dirichlet and not spring1_ground and not local_rows:
        raise RuntimeError(
            "Recusado: sistema sem DOFs prescritos (*BOUNDARY) nem molas aterradas (SPRING1). "
            "Ha modos de corpo rigido."
        )

    equation_info = [
        (int(eq.line), int(eq.terms[0][0]), int(eq.terms[0][1]))
        for eq in getattr(step, "equations", [])
    ]
    # Pendencia F2 (defesa em profundidade; o validador ja recusa antes do solve):
    # DOF de no de *RIGID BODY e dependente de MPC; *BOUNDARY nele ou *EQUATION
    # com ele como 1o termo sao recusados pelo CCX 2.23 (exit 201).
    if getattr(model, "rigid_bodies", None):
        from inp_capabilities import rigid_body_conflict_message
        rb_dep = _rigid_body_dependent_dofs(model, rb_auto_nodes)
        for bc in boundary:
            key = (int(bc.node), int(bc.dof))
            if key in rb_dep:
                raise FCProfileError(rigid_body_conflict_message(rb_dep[key], key[0], key[1], "boundary"))
        for eq in getattr(step, "equations", []):
            key = (int(eq.terms[0][0]), int(eq.terms[0][1]))
            if key in rb_dep:
                raise FCProfileError(rigid_body_conflict_message(rb_dep[key], key[0], key[1], "equation", eq_line=int(eq.line)))
    rhs_rows = None
    if local_rows:
        # linhas locais entram como restricoes do usuario? Nao: tratadas como SPC
        # locais; anexadas depois das equacoes com rhs proprio.
        n_eq = len(eq_rows)
        eq_rows = list(eq_rows) + local_rows
        rhs_rows = [0.0] * n_eq + local_rhs
    # Nos auxiliares: no CCX, DOFs que nao aparecem em restricoes, molas ou cargas
    # sao inativos. Sem remove-los, a matriz fica singular (opt2).
    if aux_nodes:
        used_dofs = {int(d) for row in eq_rows for d, coef in row if float(coef) != 0.0}
        preserve = set()
        for sel in getattr(model, "spring_elements", {}).values():
            preserve.update(int(n) for n in sel.nodes)
        for rb in getattr(model, "rigid_bodies", []) or []:
            if rb.ref_node is not None:
                preserve.add(int(rb.ref_node))
            if rb.rot_node is not None:
                preserve.add(int(rb.rot_node))
        candidates = []
        for nid in aux_nodes:
            if nid < 0 or nid in preserve:
                continue
            for k in range(3):
                d = aux_map[nid] + k
                if d not in used_dofs and d not in dirichlet and float(f_ext[d]) == 0.0:
                    candidates.append(d)
        if candidates:
            Kc = abs(K_ext).tocsc()
            Kr = abs(K_ext).tocsr()
            for d in candidates:
                if Kc.getcol(d).nnz == 0 or float(Kc.getcol(d).sum()) == 0.0:
                    if float(Kr.getrow(d).sum()) == 0.0:
                        dirichlet[d] = 0.0

    T, u_0, ind_dofs = build_transformation(n_ext, eq_rows, dirichlet, equation_info=equation_info, eq_rhs=rhs_rows)
    K_red = (T.T @ K_ext @ T).tocsr()
    f_red = T.T @ (f_ext - K_ext @ u_0)
    log_fc_stage("constraints_eliminate", t0, stages)

    u_ind, solver_info = _solve_reduced_petsc(K_red, f_red, solver_used, rtol, debug)
    if auto_info:
        solver_info["auto"] = auto_info
    u_ext = T @ u_ind + u_0
    log_fc_stage("constraints_solve", t0, stages)

    uh = fem.Function(V)
    uh.x.array[:n_solid] = u_ext[:n_solid]
    uh.x.scatter_forward()
    uh.name = "displacement"

    r_ext = K_ext @ u_ext - f_ext
    # 7a. Verifica equilibrio exato no subespaco admissivel: T^T (K_ext u_ext - f_ext) == 0
    red_res = float(np.linalg.norm(T.T @ r_ext)) if len(ind_dofs) else 0.0
    red_scale = max(1e-6, float(np.linalg.norm(f_red)))
    if red_res > max(1e-6, 1e-4 * red_scale):
        raise RuntimeError("Residual reduzido T^T r_ext fora de tolerancia: {0:.3e}".format(red_res))

    # 7b. Equilibrio global de forcas (somando todos os DOFs translacionais):
    #     forca interna de vinculos homogeneos cancela exatamente; sobram reacoes externas + molas aterradas.
    rf_tot = np.zeros(3, dtype=np.float64)
    aux_displacements: Dict[int, List[float]] = {}
    aux_reactions: Dict[int, List[float]] = {}
    for nid in aux_nodes:
        d0 = aux_map[nid]
        aux_displacements[int(nid)] = [float(u_ext[d0]), float(u_ext[d0 + 1]), float(u_ext[d0 + 2])]
        rvec = [float(r_ext[d0 + c]) for c in range(3)]
        aux_reactions[int(nid)] = rvec
        if nid not in rot_nodes_set:
            rf_tot += np.array(rvec)

    for d in range(n_solid):
        rf_tot[d % 3] += float(r_ext[d])

    spring1_rf = np.zeros(3, dtype=np.float64)
    for nid, dof123, d, k_val in spring1_ground:
        spring1_rf[dof123 - 1] -= k_val * float(u_ext[d])
    for dof1, d1, dof2, d2, k_val in spring2_cross:
        f_sp = k_val * float(u_ext[d1] - u_ext[d2])
        spring1_rf[dof1 - 1] -= f_sp
        spring1_rf[dof2 - 1] += f_sp
    rf_total_with_springs = rf_tot + spring1_rf

    applied_F = np.array([applied["Fx"], applied["Fy"], applied["Fz"]], dtype=np.float64)
    sum_rf = rf_total_with_springs + applied_F
    scale_f = max(1e-6, float(np.linalg.norm(applied_F)), float(np.linalg.norm(rf_total_with_springs)))
    if float(np.linalg.norm(sum_rf)) > max(1e-6, 1e-4 * scale_f):
        raise RuntimeError(
            "Equilibrio global de forca (Fase 2) nao fechou: R+F={0}, escala={1:.3e}".format(
                sum_rf.tolist(), scale_f
            )
        )

    write_vtk_fn(domain.comm, uh, output_base, debug=debug)
    fields = write_fields_fn(
        domain, uh, ctx.v, ctx.sigma, ctx.epsilon, b_sol_copy, ctx.a_form, model, output_base, debug,
        constrained_rows=solid_constrained_rows, applied=applied, loads=solid_loads, ctx=ctx,
    )
    b_sol_copy.destroy()

    fields["solver_info"] = solver_info
    fields["reactions"]["totals"] = {
        "RFx": float(rf_total_with_springs[0]),
        "RFy": float(rf_total_with_springs[1]),
        "RFz": float(rf_total_with_springs[2]),
    }
    fields["reactions"]["sum_R_plus_F"] = {
        "Fx": float(sum_rf[0]),
        "Fy": float(sum_rf[1]),
        "Fz": float(sum_rf[2]),
    }
    fields["reactions"]["spring1_ground"] = {
        "RFx": float(spring1_rf[0]),
        "RFy": float(spring1_rf[1]),
        "RFz": float(spring1_rf[2]),
    }
    fields["aux_displacements"] = {str(k): v for k, v in aux_displacements.items() if k > 0}
    fields["aux_reactions"] = {str(k): v for k, v in aux_reactions.items() if k > 0}
    fields["constraints_summary"] = {
        "method": "transformation_elimination_T",
        "n_solid_dofs": n_solid,
        "n_ext_dofs": n_ext,
        "n_ind_dofs": len(ind_dofs),
        "n_equations": len(eq_rows),
        "n_springs": n_sp,
        "n_rigid_bodies": len(getattr(model, "rigid_bodies", [])),
    }

    u_solid_max = float(np.max(np.linalg.norm(u_ext[:n_solid].reshape(-1, 3), axis=1))) if n_solid else 0.0
    u_aux_max = 0.0
    for nid, uvec in aux_displacements.items():
        if nid > 0 and nid not in rot_nodes_set:
            u_aux_max = max(u_aux_max, float(np.linalg.norm(uvec)))
    fields["u_max"] = max(u_solid_max, u_aux_max)
    fields["u_solid_max"] = u_solid_max
    fields["analysis"] = "static"
    return uh, fields
