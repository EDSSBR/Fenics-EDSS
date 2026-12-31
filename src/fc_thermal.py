"""Fase 6: conducao termica (permanente e transiente) e tensoes termicas na estatica.

Referencia: CalculiX 2.23 (manual secoes *HEAT TRANSFER, *CONDUCTIVITY,
*SPECIFIC HEAT, *CFLUX, *DFLUX, *FILM, *RADIATE, *PHYSICAL CONSTANTS,
*INITIAL CONDITIONS, *TEMPERATURE, *EXPANSION).

Unidades internas (D8): mm-N-t-s:
- temperatura: K ou C (diferencas em K);
- condutividade: mW/(mm*K) = N/(s*K);
- calor especifico: mm^2/(s^2*K);
- densidade: t/mm^3;
- fluxo concentrado (*CFLUX, RFL): mW = N*mm/s;
- fluxo superficial (*DFLUX S1..S6, HFL): mW/mm^2;
- fluxo volumetrico (*DFLUX BF): mW/mm^3;
- coeficiente de filme (*FILM h): mW/(mm^2*K);
- constante de Stefan-Boltzmann: mW/(mm^2*K^4).
"""

from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import numpy as np
import ufl
from dolfinx import default_scalar_type, fem
from dolfinx import mesh as dmesh
from dolfinx.fem.petsc import apply_lifting, assemble_matrix, assemble_vector, set_bc
from petsc4py import PETSc

from fc_profile import FCProfileError
from inp_capabilities import InpNotImplementedError


# Mapeamento de faces (indices dos vertices do elemento, base 0) — CalculiX 2.23.
# Usado por *DFLUX (S1..S6), *FILM (F1..F6) e *RADIATE (R1..R6).
THERMAL_FACES: Dict[str, Dict[int, Tuple[int, ...]]] = {
    "C3D8": {
        1: (0, 1, 2, 3),
        2: (4, 7, 6, 5),
        3: (0, 4, 5, 1),
        4: (1, 5, 6, 2),
        5: (2, 6, 7, 3),
        6: (3, 7, 4, 0),
    },
    "C3D4": {
        1: (0, 1, 2),
        2: (0, 3, 1),
        3: (1, 3, 2),
        4: (2, 3, 0),
    },
    "C3D6": {
        1: (0, 1, 2),
        2: (3, 5, 4),
        3: (0, 1, 4, 3),
        4: (1, 2, 5, 4),
        5: (2, 0, 3, 5),
    },
}
THERMAL_FACES["C3D10"] = THERMAL_FACES["C3D4"]
THERMAL_FACES["C3D20"] = THERMAL_FACES["C3D8"]
THERMAL_FACES["C3D20R"] = THERMAL_FACES["C3D8"]

FACE_QUADRATURE_DEGREE: Dict[str, int] = {
    "C3D4": 2,
    "C3D6": 2,
    "C3D8": 2,
    "C3D10": 2,
    "C3D20": 4,
    "C3D20R": 2,
}


def eval_temp_table_scalar(table: List[Tuple[Optional[float], float]], temp: float, fallback: float) -> float:
    """Interpolacao linear por partes com clamping nas extremidades (igual ao CCX 2.23)."""
    if not table:
        return float(fallback)
    if len(table) == 1:
        return float(table[0][1])
    pts = [(float(t) if t is not None else 0.0, float(v)) for t, v in table]
    pts.sort(key=lambda pair: pair[0])
    if temp <= pts[0][0]:
        return pts[0][1]
    if temp >= pts[-1][0]:
        return pts[-1][1]
    for (t0, v0), (t1, v1) in zip(pts[:-1], pts[1:]):
        if t0 <= temp <= t1:
            if t1 == t0:
                return v0
            w = (temp - t0) / (t1 - t0)
            return v0 + w * (v1 - v0)
    return pts[-1][1]


def eval_temp_table_vec(
    table: List[Tuple[Optional[float], List[float]]],
    temp: float,
    fallback: List[float],
) -> List[float]:
    """Interpolacao linear por partes de lista de constantes (ex.: *ELASTIC, *EXPANSION)."""
    if not table:
        return list(fallback)
    if len(table) == 1:
        return list(table[0][1])
    pts = [(float(t) if t is not None else 0.0, [float(x) for x in vals]) for t, vals in table]
    pts.sort(key=lambda pair: pair[0])
    if temp <= pts[0][0]:
        return list(pts[0][1])
    if temp >= pts[-1][0]:
        return list(pts[-1][1])
    for (t0, v0), (t1, v1) in zip(pts[:-1], pts[1:]):
        if t0 <= temp <= t1:
            if t1 == t0:
                return list(v0)
            w = (temp - t0) / (t1 - t0)
            return [a + w * (b - a) for a, b in zip(v0, v1)]
    return list(pts[-1][1])


def ufl_piecewise_linear(T_expr, table: List[Tuple[Optional[float], float]], fallback: float):
    """Expressao UFL linear por partes em T com clamping (diferenciavel para Newton)."""
    if not table or len(table) == 1:
        val = float(table[0][1]) if table else float(fallback)
        return ufl.as_ufl(val)
    pts = [(float(t) if t is not None else 0.0, float(v)) for t, v in table]
    pts.sort(key=lambda pair: pair[0])
    expr = ufl.as_ufl(pts[-1][1])
    for (t0, v0), (t1, v1) in reversed(list(zip(pts[:-1], pts[1:]))):
        if t1 > t0:
            slope = (v1 - v0) / (t1 - t0)
            seg = v0 + slope * (T_expr - t0)
        else:
            seg = ufl.as_ufl(v0)
        expr = ufl.conditional(ufl.le(T_expr, t1), seg, expr)
    expr = ufl.conditional(ufl.le(T_expr, pts[0][0]), ufl.as_ufl(pts[0][1]), expr)
    return expr


def thermal_function_space(domain, etype: str):
    """Espaco escalar de temperatura (nodal), alinhado aos elementos solidos do CCX."""
    et = etype.upper()
    if et in ("C3D20", "C3D20R"):
        from fc_solids3d import nodal_serendipity_scalar
        return fem.functionspace(domain, nodal_serendipity_scalar())
    degree = 2 if et == "C3D10" else 1
    return fem.functionspace(domain, ("Lagrange", degree))


def _facet_index(domain):
    top = domain.topology
    tdim = top.dim
    fdim = tdim - 1
    top.create_connectivity(tdim, fdim)
    top.create_connectivity(fdim, tdim)
    top.create_connectivity(fdim, 0)
    nverts = top.index_map(0).size_local + top.index_map(0).num_ghosts
    v2g = np.asarray(dmesh.entities_to_geometry(domain, 0, np.arange(nverts, dtype=np.int32), False)).reshape(-1)
    return top.connectivity(tdim, fdim), top.connectivity(fdim, tdim), top.connectivity(fdim, 0), v2g


def _find_facet(etype: str, eid: int, face_num: int, model, nid_to_geom, eid_to_cell, c2f, f2c, f2v, v2g, card: str) -> int:
    faces = THERMAL_FACES.get(etype)
    if faces is None or face_num not in faces:
        raise InpNotImplementedError(
            "*{0} face {1} nao implementada para {2} (aceitas: 1..{3}).".format(
                card, face_num, etype, max(faces) if faces else 0
            )
        )
    el = model.elements[eid]
    try:
        want = tuple(sorted(nid_to_geom[el.nodes[i]] for i in faces[face_num]))
    except KeyError as exc:
        raise FCProfileError("*{0} elemento {1}: no sem geometria {2}.".format(card, eid, exc)) from exc
    cell = eid_to_cell[eid]
    hit = None
    for f in c2f.links(cell):
        if tuple(sorted(int(v2g[v]) for v in f2v.links(f))) == want:
            hit = int(f)
            break
    if hit is None:
        raise FCProfileError("*{0} elemento {1} face {2}: face nao encontrada na malha.".format(card, eid, face_num))
    if len(f2c.links(hit)) != 1:
        raise InpNotImplementedError(
            "*{0} elemento {1} face {2}: face interna (compartilhada por dois elementos) nao implementada.".format(
                card, eid, face_num
            )
        )
    return hit


def _build_scalar_nodal_map(V, model) -> Dict[int, int]:
    """nid -> dof escalar em V, por coordenada (mesma tolerancia do CoordLookup)."""
    from fc_assembly import CoordLookup
    coords = np.asarray(V.tabulate_dof_coordinates(), dtype=np.float64).reshape(-1, 3)
    lookup = CoordLookup(coords)
    out: Dict[int, int] = {}
    for nid, n in model.nodes.items():
        idx, status, mind = lookup.find((n.x, n.y, n.z))
        if status == "ok":
            out[int(nid)] = int(idx)
    return out


def _eval_amp_at(model, amp_name: Optional[str], t_step: float, t_total: float) -> float:
    if not amp_name:
        return 1.0
    from inp_parser import eval_amplitude
    amp = model.amplitudes.get(amp_name.upper())
    if amp is None:
        return 1.0
    reftime = t_total if amp.time_mode == "TOTAL TIME" else t_step
    return float(eval_amplitude(amp, reftime))


def _cell_average_vector(domain, etype: str, expr, name: str):
    """Media aritmetica de vetor 3D nos pontos de integracao do CCX (DG0)."""
    from run_from_inp import element_dx
    W = fem.functionspace(domain, ("DG", 0, (3,)))
    out = fem.Function(W)
    out.name = name
    w = ufl.TestFunction(W)
    dx = element_dx(domain, etype)
    detj = abs(ufl.JacobianDeterminant(domain))
    num = assemble_vector(fem.form(ufl.inner(expr, w) / detj * dx))
    one = ufl.as_vector((1.0, 1.0, 1.0))
    den = assemble_vector(fem.form(ufl.inner(one, w) / detj * dx))
    num.ghostUpdate(addv=PETSc.InsertMode.ADD, mode=PETSc.ScatterMode.REVERSE)
    den.ghostUpdate(addv=PETSc.InsertMode.ADD, mode=PETSc.ScatterMode.REVERSE)
    n_arr = np.asarray(num.array, dtype=np.float64)
    d_arr = np.asarray(den.array, dtype=np.float64)
    out.x.array[:] = np.where(d_arr != 0.0, n_arr / d_arr, 0.0)
    out.x.scatter_forward()
    num.destroy()
    den.destroy()
    return out


def ccx_element_temperature(domain, etype: str, T):
    """Temperatura que o CCX 2.23 usa por elemento (resultstherm.f e e_c3d.f).

    C3D8/C3D8I: media aritmetica dos 8 nos do elemento (constante no elemento).
    C3D20 (integracao completa): lintemp/lintemp_th, aproximacao trilinear da
        interpolacao quadratica = projecao L2 de T sobre os trilineares do elemento.
    C3D4, C3D6, C3D10, C3D20R: interpolacao pelas funcoes de forma (sem alteracao).
        (linscal10 so vale para C3D10T, lakon(4:6)='10T', fora do escopo.)
    """
    et = etype.upper()
    if et in ("C3D8", "C3D8I"):
        Q = fem.functionspace(domain, ("DG", 0))
        out = fem.Function(Q)
        nc = domain.topology.index_map(domain.topology.dim).size_local
        for c in range(nc):
            out.x.array[Q.dofmap.cell_dofs(c)[0]] = float(np.mean(T.x.array[T.function_space.dofmap.cell_dofs(c)]))
        out.x.scatter_forward()
        return out
    if et == "C3D20":
        Q = fem.functionspace(domain, ("DG", 1))
        g = ufl.TrialFunction(Q)
        w = ufl.TestFunction(Q)
        dxq = ufl.dx(domain=domain, metadata={"quadrature_degree": 4})
        A = assemble_matrix(fem.form(g * w * dxq))
        A.assemble()
        b = assemble_vector(fem.form(T * w * dxq))
        ksp = PETSc.KSP().create(domain.comm)
        ksp.setOperators(A)
        ksp.setType("preonly")
        ksp.getPC().setType("lu")
        out = fem.Function(Q)
        ksp.solve(b, out.x.petsc_vec)
        out.x.scatter_forward()
        ksp.destroy(); A.destroy(); b.destroy()
        return out
    return T


def _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, T_expr, prop_attr: str, table_attr: str, fallback_by_eid=None):
    """Constroi expressao UFL para propriedade escalar (constante por celula ou T-dependente)."""
    Q = fem.functionspace(domain, ("DG", 0))
    any_td = any(len(getattr(m, table_attr, []) or []) > 1 for m in mats_by_eid.values())
    if not any_td:
        f = fem.Function(Q)
        for eid, mat in mats_by_eid.items():
            if fallback_by_eid is not None and eid in fallback_by_eid:
                val = float(fallback_by_eid[eid])
            else:
                tbl = getattr(mat, table_attr, []) or []
                val = float(tbl[0][1]) if tbl else float(getattr(mat, prop_attr))
            f.x.array[eid_to_cell[eid]] = val
        f.x.scatter_forward()
        return f, False

    # Agrupa celulas por material distinto
    by_mat: Dict[int, Tuple[object, List[int]]] = {}
    for eid, mat in mats_by_eid.items():
        mid = id(mat)
        if mid not in by_mat:
            by_mat[mid] = (mat, [])
        by_mat[mid][1].append(eid)

    expr = None
    for mat, eids in by_mat.values():
        ind = fem.Function(Q)
        ind.x.array[:] = 0.0
        for eid in eids:
            ind.x.array[eid_to_cell[eid]] = 1.0
        ind.x.scatter_forward()
        tbl = getattr(mat, table_attr, []) or []
        fb = float(fallback_by_eid[eids[0]]) if (fallback_by_eid is not None and eids[0] in fallback_by_eid) else float(getattr(mat, prop_attr) or 0.0)
        prop_u = ufl_piecewise_linear(T_expr, tbl, fb)
        term = ind * prop_u
        expr = term if expr is None else expr + term
    return expr, True


def _solve_thermal_state(
    domain,
    V,
    etype: str,
    model,
    step,
    mats_by_eid,
    eid_to_cell,
    nid_to_geom,
    nid_to_dof,
    t_step: float,
    t_total: float,
    T_init_func,
    solver_used: str,
    rtol: float,
    debug: int = 0,
    transient_dt: Optional[float] = None,
    rho_by_eid: Optional[Dict[int, float]] = None,
    c2f_bundle=None,
    use_amplitudes: bool = False,
):
    """Resolve um incremento termico (estacionario ou um passo Backward Euler transiente)."""
    from fc_solver import solve_linear
    from run_from_inp import element_dx

    dx = element_dx(domain, etype)
    fdim = domain.topology.dim - 1
    deg_face = FACE_QUADRATURE_DEGREE.get(etype, 2)

    # 1. BCs de temperatura (DOF 11)
    bc_vals: Dict[int, float] = {}
    for bc in step.boundary:
        if bc.dof != 11:
            raise FCProfileError(
                "Passo termico com *BOUNDARY no dof {0} (no {1}); so o dof 11 (temperatura) "
                "e implementado na termica.".format(bc.dof, bc.node)
            )
        dof = nid_to_dof.get(int(bc.node))
        if dof is None:
            raise FCProfileError("BOUNDARY referencia no inexistente ou fora da malha: {0}".format(bc.node))
        fac = _eval_amp_at(model, bc.amplitude, t_step, t_total) if use_amplitudes else 1.0
        bc_vals[dof] = float(bc.value) * fac

    bcs = []
    if bc_vals:
        dofs = np.array(sorted(bc_vals), dtype=np.int32)
        T_bc = fem.Function(V)
        T_bc.x.array[dofs] = np.array([bc_vals[int(d)] for d in dofs], dtype=np.float64)
        bcs = [fem.dirichletbc(T_bc, dofs)]

    # 2. CFLUX nodal
    cflux_dofs: Dict[int, float] = {}
    for cf in getattr(step, "cfluxes", []):
        dof = nid_to_dof.get(int(cf.node))
        if dof is None:
            raise FCProfileError("*CFLUX referencia no inexistente: {0}".format(cf.node))
        fac = _eval_amp_at(model, cf.amplitude, t_step, t_total) if use_amplitudes else 1.0
        cflux_dofs[dof] = cflux_dofs.get(dof, 0.0) + float(cf.value) * fac

    # 3. DFLUX (S1..S6 e BF), FILM (F1..F6), RADIATE (R1..R6)
    if c2f_bundle is None:
        c2f_bundle = _facet_index(domain)
    c2f, f2c, f2v, v2g = c2f_bundle

    dflux_face: Dict[int, float] = {}
    dflux_bf_cell: Dict[int, float] = {}
    for df in getattr(step, "dfluxes", []):
        fac = _eval_amp_at(model, df.amplitude, t_step, t_total) if use_amplitudes else 1.0
        val = float(df.value) * fac
        lbl = df.label.upper()
        eid = int(df.target)
        if lbl == "BF":
            cell = eid_to_cell[eid]
            dflux_bf_cell[cell] = dflux_bf_cell.get(cell, 0.0) + val
        elif lbl.startswith("S") and lbl[1:].isdigit():
            fidx = _find_facet(etype, eid, int(lbl[1:]), model, nid_to_geom, eid_to_cell, c2f, f2c, f2v, v2g, "DFLUX")
            dflux_face[fidx] = dflux_face.get(fidx, 0.0) + val
        else:
            raise InpNotImplementedError("*DFLUX tipo '{0}' nao implementado (suportados: S1..S6, BF).".format(df.label))

    film_face: Dict[int, List[Tuple[float, float]]] = {}
    for fm in getattr(step, "films", []):
        fac_t = _eval_amp_at(model, fm.amplitude, t_step, t_total) if use_amplitudes else 1.0
        fac_h = _eval_amp_at(model, fm.film_amplitude, t_step, t_total) if use_amplitudes else 1.0
        lbl = fm.label.upper()
        eid = int(fm.target)
        if lbl.startswith("F") and lbl[1:].isdigit():
            fidx = _find_facet(etype, eid, int(lbl[1:]), model, nid_to_geom, eid_to_cell, c2f, f2c, f2v, v2g, "FILM")
            film_face.setdefault(fidx, []).append((float(fm.sink_temp) * fac_t, float(fm.h) * fac_h))
        else:
            raise InpNotImplementedError("*FILM tipo '{0}' nao implementado (suportados: F1..F6).".format(fm.label))

    rad_face: Dict[int, List[Tuple[float, float]]] = {}
    for rd in getattr(step, "radiates", []):
        fac_t = _eval_amp_at(model, rd.amplitude, t_step, t_total) if use_amplitudes else 1.0
        fac_e = _eval_amp_at(model, rd.rad_amplitude, t_step, t_total) if use_amplitudes else 1.0
        lbl = rd.label.upper()
        eid = int(rd.target)
        if lbl.startswith("R") and lbl[1:].isdigit():
            fidx = _find_facet(etype, eid, int(lbl[1:]), model, nid_to_geom, eid_to_cell, c2f, f2c, f2v, v2g, "RADIATE")
            rad_face.setdefault(fidx, []).append((float(rd.sink_temp) * fac_t, float(rd.emissivity) * fac_e))
        else:
            raise InpNotImplementedError("*RADIATE tipo '{0}' nao implementado (suportados: R1..R6).".format(rd.label))

    # Checa singularidade no estacionario: precisa de BC de temperatura, FILM com h>0 ou RADIATE com eps>0
    has_robin = any(h > 0.0 for lst in film_face.values() for _, h in lst)
    has_rad = any(eps > 0.0 for lst in rad_face.values() for _, eps in lst)
    if transient_dt is None and not bcs and not has_robin and not has_rad:
        raise RuntimeError(
            "Passo termico estacionario sem temperatura prescrita (*BOUNDARY dof 11), "
            "*FILM (h>0) ou *RADIATE (eps>0): problema singular."
        )

    # Constantes fisicas para radiacao
    phys = getattr(model, "physical_constants", {}) or {}
    t_abs_zero = float(phys.get("absolute_zero", 0.0))
    sigma_sb = phys.get("stefan_boltzmann")
    if has_rad and (sigma_sb is None or float(sigma_sb) <= 0.0):
        raise FCProfileError(
            "*RADIATE exige *PHYSICAL CONSTANTS, STEFAN BOLTZMANN=<valor > 0>."
        )

    # Monta MeshTags unificado para facetas com DFLUX/FILM/RADIATE
    all_facets = sorted(set(dflux_face) | set(film_face) | set(rad_face))
    ds = None
    facet_tag: Dict[int, int] = {}
    if all_facets:
        # Agrupa facetas com parametros identicos para reduzir o numero de subdominios UFL
        sig_to_tag: Dict[tuple, int] = {}
        tags_arr = np.zeros(len(all_facets), dtype=np.int32)
        for idx_f, f in enumerate(all_facets):
            sig = (
                round(dflux_face.get(f, 0.0), 15),
                tuple((round(ts, 15), round(h, 15)) for ts, h in film_face.get(f, [])),
                tuple((round(ts, 15), round(e, 15)) for ts, e in rad_face.get(f, [])),
            )
            if sig not in sig_to_tag:
                sig_to_tag[sig] = len(sig_to_tag) + 1
            t_id = sig_to_tag[sig]
            tags_arr[idx_f] = t_id
            facet_tag[f] = t_id
        mt = dmesh.meshtags(domain, fdim, np.array(all_facets, dtype=np.int32), tags_arr)
        ds = ufl.Measure("ds", domain=domain, subdomain_data=mt, metadata={"quadrature_degree": deg_face})
        tag_params: Dict[int, tuple] = {tid: sig for sig, tid in sig_to_tag.items()}
    else:
        tag_params = {}

    # Fluxo volumetrico BF
    q_vol_func = None
    if dflux_bf_cell:
        Q0 = fem.functionspace(domain, ("DG", 0))
        q_vol_func = fem.Function(Q0)
        q_vol_func.x.array[:] = 0.0
        for cell, val in dflux_bf_cell.items():
            q_vol_func.x.array[cell] = val
        q_vol_func.x.scatter_forward()

    # Verifica se o problema e nao linear (k(T), cp(T), rho(T) ou RADIATE)
    k_is_td = any(len(getattr(m, "conductivity_table", []) or []) > 1 for m in mats_by_eid.values())
    cp_is_td = transient_dt is not None and any(len(getattr(m, "specific_heat_table", []) or []) > 1 for m in mats_by_eid.values())
    rho_is_td = transient_dt is not None and any(len(getattr(m, "density_table", []) or []) > 1 for m in mats_by_eid.values())
    is_nonlinear = bool(has_rad or k_is_td or cp_is_td or rho_is_td)

    v = ufl.TestFunction(V)

    if not is_nonlinear:
        # Caminho linear rapido (1 solve)
        u = ufl.TrialFunction(V)
        k_expr, _ = _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, u, "k", "conductivity_table")
        a_expr = k_expr * ufl.inner(ufl.grad(u), ufl.grad(v)) * dx
        L_expr = fem.Constant(domain, default_scalar_type(0.0)) * v * dx

        if transient_dt is not None:
            cp_expr, _ = _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, u, "specific_heat", "specific_heat_table")
            rho_expr, _ = _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, u, "density", "density_table", fallback_by_eid=rho_by_eid)
            cap = rho_expr * cp_expr / fem.Constant(domain, default_scalar_type(float(transient_dt)))
            dx_cap = dx
            if etype.upper() == "C3D4":
                # CCX integra a capacidade do C3D4 com 1 ponto no centroide (rho*cp*V/16 por entrada)
                dx_cap = ufl.dx(domain=domain, metadata={"quadrature_degree": 1})
            a_expr = a_expr + cap * u * v * dx_cap
            L_expr = L_expr + cap * T_init_func * v * dx_cap

        if q_vol_func is not None:
            L_expr = L_expr + q_vol_func * v * dx

        for tid, (q_s, films_t, _rads_t) in tag_params.items():
            if q_s != 0.0:
                L_expr = L_expr + fem.Constant(domain, default_scalar_type(q_s)) * v * ds(tid)
            for ts, h in films_t:
                if h != 0.0:
                    a_expr = a_expr + fem.Constant(domain, default_scalar_type(h)) * u * v * ds(tid)
                    L_expr = L_expr + fem.Constant(domain, default_scalar_type(h * ts)) * v * ds(tid)

        a_form = fem.form(a_expr)
        L_form = fem.form(L_expr)
        A = assemble_matrix(a_form, bcs=bcs)
        A.assemble()
        b = assemble_vector(L_form)
        if cflux_dofs:
            for dof, qval in cflux_dofs.items():
                b.setValue(dof, qval, addv=PETSc.InsertMode.ADD_VALUES)
            b.assemble()
        apply_lifting(b, [a_form], [bcs])
        b.ghostUpdate(addv=PETSc.InsertMode.ADD, mode=PETSc.ScatterMode.REVERSE)
        set_bc(b, bcs)

        uh = fem.Function(V)
        info = solve_linear(A, b, uh, V, solver=solver_used, rtol=rtol, debug=debug, near_nullspace="none")
        try:
            A.destroy()
            b.destroy()
        except Exception:
            pass
        k_final, _ = _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, uh, "k", "conductivity_table")
        return uh, info, k_final

    # Caminho nao linear: Newton-Raphson com Jacobiano analitico UFL
    uh = fem.Function(V)
    if T_init_func is not None:
        uh.x.array[:] = T_init_func.x.array[:]
    else:
        uh.x.array[:] = 0.0
    for dof, val in bc_vals.items():
        uh.x.array[dof] = val
    uh.x.scatter_forward()

    du = ufl.TrialFunction(V)
    # CCX (resultstherm.f -> xstiff -> e_c3d_th.f): k(T) avaliado na temperatura do
    # elemento segundo o mesmo criterio da deformacao termica (C3D8: media dos nos).
    k_temp = ccx_element_temperature(domain, etype, uh) if k_is_td else uh

    def _refresh_k_temp():
        if k_temp is not uh:
            k_temp.x.array[:] = ccx_element_temperature(domain, etype, uh).x.array[:]
            k_temp.x.scatter_forward()

    k_expr, _ = _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, k_temp, "k", "conductivity_table")
    F_expr = k_expr * ufl.inner(ufl.grad(uh), ufl.grad(v)) * dx

    if transient_dt is not None:
        cp_expr, _ = _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, uh, "specific_heat", "specific_heat_table")
        rho_expr, _ = _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, uh, "density", "density_table", fallback_by_eid=rho_by_eid)
        cap = rho_expr * cp_expr / fem.Constant(domain, default_scalar_type(float(transient_dt)))
        dx_cap = dx
        if etype.upper() == "C3D4":
            dx_cap = ufl.dx(domain=domain, metadata={"quadrature_degree": 1})
        F_expr = F_expr + cap * (uh - T_init_func) * v * dx_cap

    if q_vol_func is not None:
        F_expr = F_expr - q_vol_func * v * dx

    for tid, (q_s, films_t, rads_t) in tag_params.items():
        if q_s != 0.0:
            F_expr = F_expr - fem.Constant(domain, default_scalar_type(q_s)) * v * ds(tid)
        for ts, h in films_t:
            if h != 0.0:
                F_expr = F_expr + fem.Constant(domain, default_scalar_type(h)) * (uh - fem.Constant(domain, default_scalar_type(ts))) * v * ds(tid)
        for ts, eps in rads_t:
            if eps != 0.0:
                c_rad = fem.Constant(domain, default_scalar_type(eps * float(sigma_sb)))
                t_abs = uh - fem.Constant(domain, default_scalar_type(t_abs_zero))
                ts_abs = fem.Constant(domain, default_scalar_type(ts - t_abs_zero))
                F_expr = F_expr + c_rad * (t_abs ** 4 - ts_abs ** 4) * v * ds(tid)

    J_expr = ufl.derivative(F_expr, uh, du)
    F_form = fem.form(F_expr)
    J_form = fem.form(J_expr)

    # BCs homogeneas para o incremento dT
    bcs_zero = []
    if bc_vals:
        dofs = np.array(sorted(bc_vals), dtype=np.int32)
        bcs_zero = [fem.dirichletbc(default_scalar_type(0.0), dofs, V)]

    dT = fem.Function(V)
    max_iter = 30
    tol = 1e-10
    last_info = {}
    converged = False
    for it in range(1, max_iter + 1):
        _refresh_k_temp()
        R = assemble_vector(F_form)
        if cflux_dofs:
            for dof, qval in cflux_dofs.items():
                R.setValue(dof, -qval, addv=PETSc.InsertMode.ADD_VALUES)
            R.assemble()
        R.ghostUpdate(addv=PETSc.InsertMode.ADD, mode=PETSc.ScatterMode.REVERSE)
        # Zera resíduo nos DOFs Dirichlet (uh já satisfaz Dirichlet)
        set_bc(R, bcs_zero)
        r_norm = float(R.norm())
        if r_norm < tol and it > 1:
            R.destroy()
            converged = True
            break
        J = assemble_matrix(J_form, bcs=bcs_zero)
        J.assemble()
        R.scale(-1.0)
        dT.x.array[:] = 0.0
        last_info = solve_linear(J, R, dT, V, solver=solver_used, rtol=rtol, debug=0, near_nullspace="none")
        uh.x.array[:] += dT.x.array[:]
        uh.x.scatter_forward()
        step_norm = float(np.linalg.norm(dT.x.array))
        ref_norm = max(1.0, float(np.linalg.norm(uh.x.array)))
        J.destroy()
        R.destroy()
        if step_norm / ref_norm < tol and r_norm < 1e-8:
            converged = True
            break
    if not converged:
        raise RuntimeError("Newton-Raphson termico nao convergiu em {0} iteracoes.".format(max_iter))
    last_info["newton_iters"] = it
    _refresh_k_temp()
    return uh, last_info, k_expr


def run_heat_step(
    model,
    step,
    output_base: str,
    debug: int = 0,
    solver: str = "lu",
    rtol: float = 1e-10,
    auto_lu_max_dofs=None,
    prev_temp_by_nid: Optional[Dict[int, float]] = None,
):
    """Executa um passo *HEAT TRANSFER (estacionario ou transiente) com NT, HFL e RFL."""
    from fc_assembly import inp_element_to_cell, inp_node_to_geom
    from inp_parser import materials_by_element_strict
    from job_io import normalize_rtol, normalize_solver, write_vtk_function
    from fc_fields import write_functions_vtk
    from run_from_inp import build_mesh_dispatch as build_mesh_from_inp, element_dx, resolve_solver_choice

    solver = normalize_solver(solver)
    rtol = normalize_rtol(rtol, solver)

    domain, _node_map = build_mesh_from_inp(model, debug=debug)
    domain.topology.create_connectivity(0, domain.topology.dim)
    domain.topology.create_connectivity(domain.topology.dim, 0)
    nid_to_geom = inp_node_to_geom(domain, model)
    eid_to_cell = inp_element_to_cell(domain, model, nid_to_geom)
    etype = next(iter(model.elements.values())).type.upper()
    V = thermal_function_space(domain, etype)
    nid_to_dof = _build_scalar_nodal_map(V, model)

    mats_by_eid = materials_by_element_strict(model, "conductivity")
    if not step.heat_steady:
        # Exige *SPECIFIC HEAT em todos os materiais usados
        for eid, mat in mats_by_eid.items():
            if getattr(mat, "specific_heat", None) is None or float(mat.specific_heat) <= 0.0:
                raise FCProfileError(
                    "Material {0} sem *SPECIFIC HEAT valido para *HEAT TRANSFER transiente.".format(mat.name)
                )

    ndofs = int(V.dofmap.index_map.size_global)
    solver_used, auto_info = resolve_solver_choice(solver, ndofs, auto_lu_max_dofs)

    # Temperatura inicial (de *INITIAL CONDITIONS ou passo anterior)
    T_init = fem.Function(V)
    T_init.x.array[:] = 0.0
    init_map = prev_temp_by_nid if prev_temp_by_nid is not None else (getattr(model, "initial_temperatures", {}) or {})
    for nid, val in init_map.items():
        dof = nid_to_dof.get(int(nid))
        if dof is not None:
            T_init.x.array[dof] = float(val)
    T_init.x.scatter_forward()

    c2f_bundle = _facet_index(domain)
    inc = list(getattr(step, "heat_increments", None) or getattr(step, "static_increments", None) or [])
    t_period = float(inc[1]) if len(inc) >= 2 and inc[1] > 0.0 else 1.0
    dt_init = float(inc[0]) if len(inc) >= 1 and inc[0] > 0.0 else t_period
    t_start = float(getattr(step, "start_time", 0.0))

    time_history = []
    if step.heat_steady:
        uh, info, k_expr = _solve_thermal_state(
            domain, V, etype, model, step, mats_by_eid, eid_to_cell, nid_to_geom, nid_to_dof,
            t_step=t_period, t_total=t_start + t_period, T_init_func=T_init,
            solver_used=solver_used, rtol=rtol, debug=debug,
            transient_dt=None, c2f_bundle=c2f_bundle, use_amplitudes=False,
        )
        T_prev_final = T_init
        last_dt = None
    else:
        dens = getattr(model, "density_resolution", None) or {}
        rho_by_eid = dens.get("rho_by_element", {})
        T_old = fem.Function(V)
        T_old.x.array[:] = T_init.x.array[:]
        # CCX aplica as temperaturas prescritas (*BOUNDARY dof 11) antes do primeiro
        # incremento; a temperatura anterior desses nos e o valor prescrito, nao a inicial.
        for bc in step.boundary:
            if bc.dof == 11 and int(bc.node) in nid_to_dof:
                T_old.x.array[nid_to_dof[int(bc.node)]] = float(bc.value)
        T_old.x.scatter_forward()
        t_cur = 0.0
        dt = min(dt_init, t_period)
        n_inc = 0
        uh = T_old
        info = {}
        k_expr = None
        last_dt = dt
        while t_cur < t_period - 1e-12 * max(1.0, t_period):
            dt_step = min(dt, t_period - t_cur)
            t_next = t_cur + dt_step
            uh, info, k_expr = _solve_thermal_state(
                domain, V, etype, model, step, mats_by_eid, eid_to_cell, nid_to_geom, nid_to_dof,
                t_step=t_next, t_total=t_start + t_next, T_init_func=T_old,
                solver_used=solver_used, rtol=rtol, debug=0,
                transient_dt=dt_step, rho_by_eid=rho_by_eid, c2f_bundle=c2f_bundle,
                use_amplitudes=True,
            )
            T_prev_final = fem.Function(V)
            T_prev_final.x.array[:] = T_old.x.array[:]
            T_old.x.array[:] = uh.x.array[:]
            T_old.x.scatter_forward()
            t_cur = t_next
            last_dt = dt_step
            n_inc += 1
            time_history.append({
                "time": float(t_start + t_cur),
                "step_time": float(t_cur),
                "t_min": float(uh.x.array.min()),
                "t_max": float(uh.x.array.max()),
            })
        info["transient_increments"] = n_inc

    if auto_info:
        info["auto"] = auto_info

    uh.name = "temperature"
    write_vtk_function(domain.comm, uh, output_base, debug=debug)

    # HFL = -k * grad(T) por celula (DG0, media nos pontos de integracao do CCX)
    hfl_expr = -k_expr * ufl.grad(uh)
    hfl_func = _cell_average_vector(domain, etype, hfl_expr, "heat_flux")
    cell_pvd = write_functions_vtk(domain.comm, [hfl_func], output_base + "_cell")

    # RFL nodal: fluxo interno equivalente f_int = int(k grad(T).grad(v) dx) (+ termo transiente)
    v = ufl.TestFunction(V)
    dx = element_dx(domain, etype)
    rfl_form_expr = k_expr * ufl.inner(ufl.grad(uh), ufl.grad(v)) * dx
    if not step.heat_steady and last_dt is not None:
        dens = getattr(model, "density_resolution", None) or {}
        rho_by_eid = dens.get("rho_by_element", {})
        cp_expr, _ = _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, uh, "specific_heat", "specific_heat_table")
        rho_expr, _ = _build_temp_prop_ufl(domain, eid_to_cell, mats_by_eid, uh, "density", "density_table", fallback_by_eid=rho_by_eid)
        rfl_form_expr = rfl_form_expr + (rho_expr * cp_expr / fem.Constant(domain, default_scalar_type(float(last_dt)))) * (uh - T_prev_final) * v * dx
    rfl_vec = assemble_vector(fem.form(rfl_form_expr))
    rfl_vec.ghostUpdate(addv=PETSc.InsertMode.ADD, mode=PETSc.ScatterMode.REVERSE)
    rfl_func = fem.Function(V)
    rfl_func.name = "reaction_heat_flux"
    rfl_func.x.array[:] = np.asarray(rfl_vec.array, dtype=np.float64)[: rfl_func.x.array.size]
    rfl_func.x.scatter_forward()
    rfl_vec.destroy()
    rfl_pvd = write_vtk_function(domain.comm, rfl_func, output_base + "_rfl", debug=debug)

    tmin = float(uh.x.array.min())
    tmax = float(uh.x.array.max())
    hfl_arr = hfl_func.x.array.reshape(-1, 3)
    hfl_max = float(np.max(np.linalg.norm(hfl_arr, axis=1))) if hfl_arr.size else 0.0
    temp_by_nid = {nid: float(uh.x.array[dof]) for nid, dof in nid_to_dof.items()}
    rfl_by_nid = {nid: float(rfl_func.x.array[dof]) for nid, dof in nid_to_dof.items()}

    if debug:
        print(f"Temperatura: min={tmin:.6g}, max={tmax:.6g}, HFL_max={hfl_max:.6g}")

    degree_label = "Serendipity-20" if etype in ("C3D20", "C3D20R") else "Lagrange-P{0}".format(2 if etype == "C3D10" else 1)
    extra = {
        "honored": ["NT", "HFL", "RFL"],
        "artifacts": [
            {"path": output_base + ".pvd", "field": "NT", "location": "nodal", "space": degree_label},
            {"path": cell_pvd, "field": "HFL", "location": "cell-DG0", "space": "DG0-vector"},
            {"path": rfl_pvd, "field": "RFL", "location": "nodal", "space": degree_label},
        ],
        "reactions": None,
        "solver_info": info,
        "analysis": "heat",
        "t_min": tmin,
        "t_max": tmax,
        "hfl_max": hfl_max,
        "temp_by_nid": temp_by_nid,
        "rfl_by_nid": rfl_by_nid,
        "hfl_cells": hfl_arr.tolist(),
    }
    if time_history:
        extra["time_history"] = time_history
    return uh, extra


# ---------------------------------------------------------------------------
# Tensoes termicas na estatica (*STATIC + *TEMPERATURE + *EXPANSION)
# ---------------------------------------------------------------------------

def step_has_thermal_load(model, step) -> bool:
    """True se o passo estatico tem campo de temperatura ativo (*TEMPERATURE)."""
    return bool(getattr(step, "temperatures", None))


def build_static_thermal_fields(ctx, model, step):
    """Monta deformacao termica UFL (eps_th * I) e, se necessario, material T-dependente.

    Formula do CCX 2.23 (secao 7.57 *EXPANSION):
      eps_th(T) = alpha(T) * (T - T_zero) - alpha(T_init) * (T_init - T_zero)
    Quando alpha e constante, reduz exatamente a alpha * (T - T_init).
    """
    from inp_parser import materials_by_element_strict

    domain = ctx.domain
    etype = ctx.etype
    V_s = thermal_function_space(domain, etype)
    nid_to_dof = _build_scalar_nodal_map(V_s, model)

    init_map = getattr(model, "initial_temperatures", {}) or {}
    step_map = {int(nt.node): float(nt.value) for nt in getattr(step, "temperatures", [])}

    T_init = fem.Function(V_s)
    T_curr = fem.Function(V_s)
    T_init.x.array[:] = 0.0
    T_curr.x.array[:] = 0.0
    for nid, dof in nid_to_dof.items():
        ti = float(init_map.get(nid, 0.0))
        tc = float(step_map.get(nid, ti))
        T_init.x.array[dof] = ti
        T_curr.x.array[dof] = tc
    T_init.x.scatter_forward()
    T_curr.x.scatter_forward()
    # CCX 2.23 (e_c3d.f): temperatura da deformacao termica por elemento
    # (C3D8: media dos nos; C3D20: lintemp; demais, inclusive C3D10: interpolada).
    T_init = ccx_element_temperature(domain, etype, T_init)
    T_curr = ccx_element_temperature(domain, etype, T_curr)

    mats = materials_by_element_strict(model, "mechanical")
    Q = fem.functionspace(domain, ("DG", 0))

    # Verifica se algum material usado tem *ELASTIC dependente de temperatura (2+ linhas)
    any_elastic_td = any(len(getattr(m, "elastic_table", []) or []) > 1 for m in mats.values())

    # Constroi eps_th UFL por material (via indicador DG0)
    by_mat: Dict[int, Tuple[object, List[int]]] = {}
    for eid, mat in mats.items():
        mid = id(mat)
        if mid not in by_mat:
            by_mat[mid] = (mat, [])
        by_mat[mid][1].append(eid)

    eps_th_scalar = None
    for mat, eids in by_mat.values():
        if not getattr(mat, "has_expansion", False):
            continue
        ind = fem.Function(Q)
        ind.x.array[:] = 0.0
        for eid in eids:
            ind.x.array[ctx.eid_to_cell[eid]] = 1.0
        ind.x.scatter_forward()

        t_zero = float(getattr(mat, "expansion_zero", 0.0))
        tbl_raw = getattr(mat, "expansion_table", []) or []
        tbl_scalar = [(t, vals[0]) for t, vals in tbl_raw if vals]
        alpha_fb = float(getattr(mat, "expansion", 0.0) or 0.0)
        if len(tbl_scalar) <= 1:
            alpha_val = tbl_scalar[0][1] if tbl_scalar else alpha_fb
            e_mat = fem.Constant(domain, default_scalar_type(alpha_val)) * (T_curr - T_init)
        else:
            a_curr = ufl_piecewise_linear(T_curr, tbl_scalar, alpha_fb)
            a_init = ufl_piecewise_linear(T_init, tbl_scalar, alpha_fb)
            tz_c = fem.Constant(domain, default_scalar_type(t_zero))
            e_mat = a_curr * (T_curr - tz_c) - a_init * (T_init - tz_c)
        term = ind * e_mat
        eps_th_scalar = term if eps_th_scalar is None else eps_th_scalar + term

    eps_th_tensor = (eps_th_scalar * ufl.Identity(3)) if eps_th_scalar is not None else None
    return {
        "T_curr": T_curr,
        "T_init": T_init,
        "eps_th_tensor": eps_th_tensor,
        "any_elastic_td": any_elastic_td,
    }



# ---------------------------------------------------------------------------
# Fase 6: preparacao da carga termica na estatica
# ---------------------------------------------------------------------------

def _thermal_strain_scalar_expr(mat, T_curr, T_init, comp=0):
    """Deformacao termica (componente comp) do CCX 2.23 sec. 7.57:
    eps_th(T) = alpha(T) * (T - T_zero) - alpha(T_init) * (T_init - T_zero)."""
    t_zero = float(getattr(mat, "expansion_zero", 0.0))
    tbl_raw = getattr(mat, "expansion_table", []) or []
    tbl = [(t, vals[comp]) for t, vals in tbl_raw if len(vals) > comp]
    fb = float(tbl[0][1]) if tbl else float(getattr(mat, "expansion", 0.0) or 0.0)
    if len(tbl) <= 1:
        a = tbl[0][1] if tbl else fb
        return fem.Constant(T_curr.function_space.mesh, default_scalar_type(a)) * (T_curr - T_init)
    a_curr = ufl_piecewise_linear(T_curr, tbl, fb)
    a_init = ufl_piecewise_linear(T_init, tbl, fb)
    tz = fem.Constant(T_curr.function_space.mesh, default_scalar_type(t_zero))
    return a_curr * (T_curr - tz) - a_init * (T_init - tz)


def prepare_static_thermal(ctx, model, step):
    """Define ctx.thermal = {"sigma_th": ...} para o passo estatico com *TEMPERATURE.

    sigma_th = C : eps_th. Sem *TEMPERATURE no passo, ctx.thermal = None.
    Tambem atualiza E, nu (ou C) quando *ELASTIC depende da temperatura (D10),
    avaliados nos pontos de integracao com a mesma temperatura da expansao termica.
    """
    from inp_parser import materials_by_element_strict
    from fc_materials import material_tensor_local, rotate_tensor, rect_axes

    ctx.thermal = None
    if not getattr(step, "temperatures", None):
        return
    base = build_static_thermal_fields(ctx, model, step)
    domain = ctx.domain
    T_curr, T_init = base["T_curr"], base["T_init"]
    mats = materials_by_element_strict(model, "mechanical")
    Q = fem.functionspace(domain, ("DG", 0))

    sec_or = {k.upper(): v.upper() for k, v in getattr(model, "section_orientations", {}).items()}
    elsets_up = {k.upper(): [int(e) for e in v] for k, v in model.elsets.items()}
    orient_by_eid = {}
    for sname, oname in sec_or.items():
        for eid in elsets_up.get(sname, []):
            orient_by_eid[eid] = oname

    def indicator(eids):
        ind = fem.Function(Q)
        ind.x.array[:] = 0.0
        for eid in eids:
            ind.x.array[ctx.eid_to_cell[eid]] = 1.0
        ind.x.scatter_forward()
        return ind

    # --- ELASTIC dependente de temperatura com campo de temperatura ---
    td = [(eid, m) for eid, m in mats.items()
          if getattr(m, "elastic_temp_dependent", False) and len(getattr(m, "elastic_table", []) or []) > 1]
    if td:
        if not ctx.is_aniso:
            # E e nu nos pontos de integracao, com a mesma T usada na expansao termica.
            td_groups = {}
            for eid, m in td:
                td_groups.setdefault(id(m), (m, []))[1].append(eid)
            E_u = ctx.E
            nu_u = ctx.nu
            for m, eids in td_groups.values():
                ind = indicator(eids)
                E_t = ufl_piecewise_linear(T_curr, [(t, vals[0]) for t, vals in m.elastic_table], float(m.E))
                nu_t = ufl_piecewise_linear(T_curr, [(t, vals[1]) for t, vals in m.elastic_table], float(m.nu))
                E_u = E_u + ind * (E_t - ctx.E)
                nu_u = nu_u + ind * (nu_t - ctx.nu)
            mu = E_u / (2.0 * (1.0 + nu_u))
            lmbda = E_u * nu_u / ((1.0 + nu_u) * (1.0 - 2.0 * nu_u))

            def sigma_t(u):
                return lmbda * ufl.nabla_div(u) * ufl.Identity(len(u)) + 2.0 * mu * ctx.epsilon(u)

            def sigma_from_strain_t(eps):
                return lmbda * ufl.tr(eps) * ufl.Identity(3) + 2.0 * mu * eps

            ctx.sigma = sigma_t
            ctx.sigma_from_strain = sigma_from_strain_t
            ctx.a_form = fem.form(ufl.inner(sigma_t(ufl.TrialFunction(ctx.V)), ctx.epsilon(ctx.v)) * ctx.dx)
        else:
            raise InpNotImplementedError(
                "*ELASTIC ortotropico/anisotropico dependente de temperatura com *TEMPERATURE nao implementado.")

    # --- deformacao termica ---
    eps_th = None
    groups = {}
    for eid, m in mats.items():
        if getattr(m, "has_expansion", False):
            groups.setdefault(id(m), (m, []))[1].append(eid)
    x = ufl.SpatialCoordinate(domain)
    for m, eids in groups.values():
        etype_x = getattr(m, "expansion_type", "ISO").upper()
        ind = indicator(eids)
        if etype_x in ("ISO", "ISOTROPIC"):
            e = _thermal_strain_scalar_expr(m, T_curr, T_init, 0)
            term = ind * e * ufl.Identity(3)
        else:
            ncomp = 6 if etype_x in ("ANISO", "ANISOTROPIC") else 3
            comps = [_thermal_strain_scalar_expr(m, T_curr, T_init, c) for c in range(ncomp)]
            if ncomp == 3:
                El = [[comps[0], 0, 0], [0, comps[1], 0], [0, 0, comps[2]]]
            else:
                # ANISO: alpha11, alpha22, alpha33, alpha12, alpha13, alpha23
                El = [[comps[0], comps[3], comps[4]], [comps[3], comps[1], comps[5]], [comps[4], comps[5], comps[2]]]
            # orientacoes: separa elementos por orientacao
            by_or = {}
            for eid in eids:
                by_or.setdefault(orient_by_eid.get(eid), []).append(eid)
            term = None
            for oname, oeids in by_or.items():
                ori = getattr(model, "orientations", {}).get(oname) if oname else None
                if ori is None:
                    Eg = El
                elif ori.get("cylindrical"):
                    a = ori["data"]
                    ax = [a[3] - a[0], a[4] - a[1], a[5] - a[2]]
                    nax = sum(v * v for v in ax) ** 0.5
                    e3 = [v / nax for v in ax]
                    d = [x[k] - a[k] for k in range(3)]
                    proj = sum(d[k] * e3[k] for k in range(3))
                    r = [d[k] - proj * e3[k] for k in range(3)]
                    nr = ufl.sqrt(sum(r[k] * r[k] for k in range(3)))
                    e1 = [r[k] / nr for k in range(3)]
                    e2 = [e3[(k + 1) % 3] * e1[(k + 2) % 3] - e3[(k + 2) % 3] * e1[(k + 1) % 3] for k in range(3)]
                    Rm = [[e1[i], e2[i], e3[i]] for i in range(3)]
                    Eg = [[sum(Rm[i][p] * Rm[j][q] * El[p][q] for p in range(3) for q in range(3))
                           for j in range(3)] for i in range(3)]
                else:
                    Rn = rect_axes(ori["data"])
                    Eg = [[sum(float(Rn[i, p]) * float(Rn[j, q]) * El[p][q] for p in range(3) for q in range(3))
                           for j in range(3)] for i in range(3)]
                t_or = indicator(oeids) * ufl.as_tensor(Eg)
                term = t_or if term is None else term + t_or
        eps_th = term if eps_th is None else eps_th + term

    sigma_th = ctx.sigma_from_strain(eps_th) if eps_th is not None else None
    ctx.thermal = {"sigma_th": sigma_th, "eps_th": eps_th, "T_curr": T_curr}

