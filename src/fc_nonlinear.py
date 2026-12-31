"""Estatica com NLGEOM (Fases 0-4 + Fase 8), seguindo o CalculiX 2.23.

Formulacao Lagrangiana total, Newton-Raphson com incrementos de carga do *STATIC
(fixos com DIRECT ou automaticos com cutback/crescimento) e suporte a *AMPLITUDE
(TIME=STEP TIME e TIME=TOTAL TIME), *TRANSFORM, *ORIENTATION e todos os 6 solidos
3D (C3D4, C3D6, C3D8, C3D10, C3D20, C3D20R).

Materiais por celula (via *SOLID SECTION):
* *HYPERELASTIC, NEO HOOKE (C10, D1), forma do CalculiX:
      W = C10 (I1_bar - 3) + (1/D1) (J - 1)^2,   I1_bar = J^(-2/3) tr(C)
* *ELASTIC (isotropico, ortotropico, engineering constants ou anisotropico, com
  ou sem *ORIENTATION) com NLGEOM: St. Venant-Kirchhoff (S = C : E_GL, E_GL de
  Green-Lagrange), como o CalculiX faz para *ELASTIC com NLGEOM.

Cargas *CLOAD sao forcas nodais de direcao fixa (nao seguidoras), como no CalculiX.
Sem *AMPLITUDE, cargas e deslocamentos prescritos variam linearmente no passo (rampa
do valor do passo anterior ao do passo atual). Com *AMPLITUDE, variam conforme a
tabela da *AMPLITUDE no tempo de passo ou tempo total.
Tensao de saida: Cauchy (sigma = P F^T / J), media nos pontos de integracao do CCX.
Com *ORIENTATION, tambem grava tensao e deformacao no sistema local (F4.1).
RF: forca interna nos DOFs prescritos (definicao do CalculiX); equilibrio de
momento na configuracao deformada.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import ufl
from dolfinx import fem
from dolfinx.fem.petsc import assemble_matrix, assemble_vector, set_bc
from mpi4py import MPI

from fc_assembly import (
    apply_cloads,
    collect_constrained_dofs,
    component_dof_locator,
    global_cloads,
    require_serial_fc,
    residual_on_constrained,
    vec_as_array,
)
from fc_solver import solve_linear
from inp_parser import (
    ConcentratedLoad,
    Step,
    eval_amplitude,
    materials_by_element_strict,
)
from job_io import normalize_rtol, normalize_solver, write_vtk_function

# Tolerancias numericas do Newton (consistencia do proprio solver, nao criterio de aceite).
NEWTON_RTOL = 1e-10
NEWTON_MAX_IT = 20
CUTBACK = 0.25
GROWTH = 1.5

_VOIGT_IDX = ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))


def nl_dx(ctx):
    from run_from_inp import element_dx
    return element_dx(ctx.domain, ctx.etype)


def _voigt_tensor_ufl(E):
    return ufl.as_vector([E[0, 0], E[1, 1], E[2, 2], 2.0 * E[0, 1], 2.0 * E[0, 2], 2.0 * E[1, 2]])


def _C4_to_voigt6(C4: np.ndarray) -> np.ndarray:
    M = np.zeros((6, 6), dtype=np.float64)
    for a, (i, j) in enumerate(_VOIGT_IDX):
        for b, (k, l) in enumerate(_VOIGT_IDX):
            M[a, b] = C4[i, j, k, l]
    return M


class NonlinearForms:
    """Formas (residuo, jacobiano, tensoes) montadas uma vez por modelo."""

    def __init__(self, ctx, model):
        domain = ctx.domain
        V = ctx.V
        mats = materials_by_element_strict(model, "mechanical")
        Q = fem.functionspace(domain, ("DG", 0))
        lam, mu, c10, k1 = (fem.Function(Q) for _ in range(4))
        n = lam.x.array.size
        kinds = {}

        has_aniso = any(
            (not mat.hyperelastic) and getattr(mat, "elastic_type", "ISO") not in ("ISO", "ISOTROPIC")
            for mat in mats.values()
        )
        C6_func = None
        if has_aniso:
            from fc_materials import material_tensor_local, rotate_tensor, rect_axes, cyl_axes
            from fc_local_output import orientation_by_cell
            orient = orientation_by_cell(ctx, model)
            W6 = fem.functionspace(domain, ("DG", 0, (6, 6)))
            C6_func = fem.Function(W6)
            geom_x = domain.geometry.x
            dofmap_g = domain.geometry.dofmap
            for eid, mat in mats.items():
                c = ctx.eid_to_cell[eid]
                if mat.hyperelastic:
                    c10.x.array[c] = mat.hyper_c10
                    k1.x.array[c] = 1.0 / mat.hyper_d1
                    kinds[mat.name] = {"law": "Neo-Hooke (CalculiX)", "C10": mat.hyper_c10, "D1": mat.hyper_d1}
                else:
                    C_loc = material_tensor_local(mat)
                    if c in orient:
                        _oname, ori = orient[c]
                        if ori["system"] == "CYLINDRICAL":
                            c_pts = geom_x[dofmap_g[c]]
                            R = cyl_axes(ori["ab"], c_pts.mean(axis=0))
                        else:
                            R = rect_axes(ori["ab"])
                        C_glob = rotate_tensor(C_loc, R)
                    else:
                        C_glob = C_loc
                    C6_func.x.array[36 * c:36 * c + 36] = _C4_to_voigt6(C_glob).reshape(36)
                    kinds[mat.name] = {
                        "law": "St. Venant-Kirchhoff (*ELASTIC {0} com NLGEOM)".format(
                            getattr(mat, "elastic_type", "ISO")
                        )
                    }
            C6_func.x.scatter_forward()
        else:
            for eid, mat in mats.items():
                c = ctx.eid_to_cell[eid]
                if c >= n:
                    raise RuntimeError("Indice de celula fora do espaco DG0 (serial esperado).")
                if mat.hyperelastic:
                    c10.x.array[c] = mat.hyper_c10
                    k1.x.array[c] = 1.0 / mat.hyper_d1
                    kinds[mat.name] = {"law": "Neo-Hooke (CalculiX)", "C10": mat.hyper_c10, "D1": mat.hyper_d1}
                else:
                    E, nu = mat.E, mat.nu
                    lam.x.array[c] = E * nu / ((1.0 + nu) * (1.0 - 2.0 * nu))
                    mu.x.array[c] = E / (2.0 * (1.0 + nu))
                    kinds[mat.name] = {"law": "St. Venant-Kirchhoff (*ELASTIC com NLGEOM)", "E": E, "nu": nu}

        self.materials = kinds
        self.u = fem.Function(V)
        self.u.name = "displacement"
        v = ufl.TestFunction(V)
        du = ufl.TrialFunction(V)
        I = ufl.Identity(3)
        F = ufl.variable(I + ufl.grad(self.u))
        C = F.T * F
        J = ufl.det(F)
        Egl = 0.5 * (C - I)
        if C6_func is not None:
            ev = _voigt_tensor_ufl(Egl)
            psi_el = 0.5 * ufl.dot(ev, C6_func * ev)
        else:
            psi_el = 0.5 * lam * ufl.tr(Egl) ** 2 + mu * ufl.inner(Egl, Egl)
        psi = psi_el + c10 * (J ** (-2.0 / 3.0) * ufl.tr(C) - 3.0) + k1 * (J - 1.0) ** 2
        P = ufl.diff(psi, F)
        dx = nl_dx(ctx)
        res = ufl.inner(P, ufl.grad(v)) * dx
        self.res_form = fem.form(res)
        self.jac_form = fem.form(ufl.derivative(res, self.u, du))
        self.cauchy = (P * F.T) / J
        self.green = Egl
        self.ctx = ctx


def _eval_spec_value(base_or_target: float, amp_name: Optional[str], prev_val: float,
                     t_step: float, period: float, t_total_start: float, amps_up: Dict[str, Any]) -> float:
    if amp_name:
        amp = amps_up[amp_name.upper()]
        reftime = (t_total_start + t_step) if amp.time_mode == "TOTAL TIME" else t_step
        return base_or_target * eval_amplitude(amp, reftime)
    tau = t_step / period if period > 0.0 else 1.0
    return prev_val + tau * (base_or_target - prev_val)


def _load_vector_at_time(ctx, model, step, t_step: float, period: float,
                         amps_up: Dict[str, Any], f0: Optional[np.ndarray], f1: Optional[np.ndarray]):
    spec = getattr(step, "step_loads_spec", None)
    if spec is None:
        tau = t_step / period if period > 0.0 else 1.0
        return f0 + tau * (f1 - f0)
    t_total_start = float(getattr(step, "total_time_start", 0.0))
    cloads = []
    for nid, dof, val, amp_n, prev_v in spec:
        v = _eval_spec_value(val, amp_n, prev_v, t_step, period, t_total_start, amps_up)
        if v != 0.0:
            cloads.append(ConcentratedLoad(nid, dof, v))
    tmp_step = Step(loads=cloads)
    b = assemble_vector(ctx.L_compiled)
    apply_cloads(ctx.V, b, model, tmp_step, True)
    arr = vec_as_array(b)
    b.destroy()
    return arr


def _bc_values_at_time(model, step, bc_dofs: np.ndarray, bc_dof_to_node_comp: Dict[int, Tuple[int, int]],
                       t_step: float, period: float, amps_up: Dict[str, Any],
                       g0: np.ndarray, g1: np.ndarray, tnodes: Dict[int, Dict]) -> np.ndarray:
    spec = getattr(step, "step_bcs_spec", None)
    if spec is None:
        tau = t_step / period if period > 0.0 else 1.0
        return g0 + tau * (g1 - g0)
    t_total_start = float(getattr(step, "total_time_start", 0.0))
    vals_by_nd: Dict[Tuple[int, int], float] = {}
    for nid, dof, val, amp_n, prev_v in spec:
        vals_by_nd[(int(nid), int(dof))] = _eval_spec_value(
            val, amp_n, prev_v, t_step, period, t_total_start, amps_up
        )
    if tnodes:
        from fc_constraints import transform_axes
        transformed_nodes = {nid for (nid, _d) in vals_by_nd if nid in tnodes}
        for nid in transformed_nodes:
            nd = model.nodes[nid]
            R = transform_axes(tnodes[nid], (nd.x, nd.y, nd.z))
            gloc = np.array([vals_by_nd.get((nid, 1), 0.0),
                             vals_by_nd.get((nid, 2), 0.0),
                             vals_by_nd.get((nid, 3), 0.0)], dtype=np.float64)
            gglob = R @ gloc
            for k in range(3):
                vals_by_nd[(nid, k + 1)] = float(gglob[k])
    out = np.empty_like(g1)
    for idx, d in enumerate(bc_dofs):
        nid, comp = bc_dof_to_node_comp[int(d)]
        out[idx] = vals_by_nd.get((nid, comp + 1), float(g1[idx]))
    return out


def _load_vector(ctx, model, step):
    b = assemble_vector(ctx.L_compiled)
    applied = apply_cloads(ctx.V, b, model, step, True) if step is not None else {"Fx": 0.0, "Fy": 0.0, "Fz": 0.0}
    arr = vec_as_array(b)
    b.destroy()
    return arr, applied


def _increments(step):
    inc = list(step.static_increments or [])
    period = inc[1] if len(inc) > 1 and inc[1] > 0 else 1.0
    dt0 = inc[0] if len(inc) > 0 and inc[0] > 0 else period
    dtmin = inc[2] if len(inc) > 2 and inc[2] > 0 else min(dt0, 1e-5 * period)
    dtmax = inc[3] if len(inc) > 3 and inc[3] > 0 else period
    return min(dt0, period), period, dtmin, dtmax


def run_nlgeom_step(model, step, output_base, ctx, state, solver="lu", rtol=1e-10,
                    auto_lu_max_dofs=None, debug=0):
    """Um passo com NLGEOM. state guarda u e as cargas do passo anterior entre passos."""
    from run_from_inp import _cell_average_tensor, _check_fc_force_balance, resolve_solver_choice

    require_serial_fc(MPI.COMM_WORLD, True)
    solver = normalize_solver(solver)
    rtol = normalize_rtol(rtol, solver)
    if state.get("forms") is None:
        state["forms"] = NonlinearForms(ctx, model)
    nf = state["forms"]
    V, u = ctx.V, nf.u
    if state.get("u") is not None:
        u.x.array[:] = state["u"].x.array
    u.x.scatter_forward()
    solver_used, auto_info = resolve_solver_choice(solver, ctx.ndofs, auto_lu_max_dofs)

    amps_up = {name.upper(): amp for name, amp in getattr(model, "amplitudes", {}).items()}
    tnodes = {}
    if getattr(model, "transforms", None):
        from fc_constraints import transform_node_map
        tnodes = transform_node_map(model)

    boundary = step.boundary if step.boundary is not None else model.boundary
    bcs, rows = collect_constrained_dofs(V, model, True, boundary=boundary)
    if not rows:
        raise RuntimeError("Recusado: sistema sem DOFs prescritos (*BOUNDARY).")
    bc_dof_to_node_comp = {int(d): (int(n), int(c)) for n, c, d in rows}
    bc_dofs = np.array(sorted(bc_dof_to_node_comp.keys()), dtype=np.int64)
    z = assemble_vector(ctx.L_compiled)
    z.set(0.0)
    set_bc(z, bcs)
    g1 = vec_as_array(z)[bc_dofs]
    z.destroy()
    g0 = u.x.array[bc_dofs].copy()

    f1, applied = _load_vector(ctx, model, step)
    f0, _ = _load_vector(ctx, model, state.get("loads_step"))

    dt, period, dtmin, dtmax = _increments(step)
    direct = bool(getattr(step, "static_direct", False))
    max_inc = int(getattr(step, "max_inc", 100) or 100)
    t_total_start = float(getattr(step, "total_time_start", 0.0))
    t = 0.0
    n_conv = 0
    u_conv = u.x.array.copy()
    history: List[Dict[str, Any]] = []
    easy = 0
    last_info = None
    du = fem.Function(V)

    def newton(t_target: float):
        nonlocal last_info
        g_t = _bc_values_at_time(model, step, bc_dofs, bc_dof_to_node_comp,
                                 t_target, period, amps_up, g0, g1, tnodes)
        u.x.array[bc_dofs] = g_t
        u.x.scatter_forward()
        f = _load_vector_at_time(ctx, model, step, t_target, period, amps_up, f0, f1)
        fnorm = float(np.max(np.abs(f))) if f.size else 0.0
        initial_scale = [0.0]
        for it in range(NEWTON_MAX_IT + 1):
            rv = assemble_vector(nf.res_form)
            rint = vec_as_array(rv)
            rv.destroy()
            if not np.all(np.isfinite(rint)):
                return False, it, "residuo nao finito (J <= 0?)", None
            r = rint - f
            r[bc_dofs] = 0.0
            scale = max(fnorm, float(np.max(np.abs(rint))), 1e-300)
            rmax = float(np.max(np.abs(r)))
            if it == 0:
                initial_scale[0] = scale
            if debug:
                print("  Newton it={0} |R|max={1:.3e} escala={2:.3e}".format(it, rmax, scale), flush=True)
            if rmax <= NEWTON_RTOL * scale:
                return True, it, None, rint
            A = assemble_matrix(nf.jac_form, bcs=bcs)
            A.assemble()
            # Rotacao de corpo rigido: r e forcas internas tendem a zero juntos.
            # Limite pelo arredondamento de ponto flutuante da forca, sem mudar
            # o criterio relativo quando ele ja e satisfeito.
            if it > 0 and rmax <= NEWTON_RTOL * max(initial_scale[0], fnorm):
                from scipy import sparse
                ai, aj, av = A.getValuesCSR()
                AM = sparse.csr_matrix((np.abs(av), aj, ai), shape=A.getSize())
                coords_d = np.asarray(V.tabulate_dof_coordinates())
                bs_d = int(V.dofmap.index_map_bs)
                ua = np.asarray(u.x.array)
                n_d = len(ua) // bs_d
                magnitude = np.abs(ua[:n_d * bs_d]).reshape(n_d, bs_d) + np.abs(coords_d[:n_d, :bs_d])
                bound = AM @ (magnitude.ravel() * np.finfo(float).eps)
                roundoff = float(np.max(bound)) if bound.size else 0.0
                if np.isfinite(roundoff) and rmax <= roundoff:
                    A.destroy()
                    return True, it, None, rint
            if it == NEWTON_MAX_IT:
                A.destroy()
                return False, it, "Newton nao convergiu em {0} iteracoes (|R|max={1:.3e})".format(it, rmax), None
            b = A.createVecLeft()
            b.array[:] = -r
            du.x.array[:] = 0.0
            try:
                last_info = solve_linear(A, b, du, V, solver=solver_used, rtol=rtol, debug=0)
            except Exception as exc:
                A.destroy(); b.destroy()
                return False, it, "solver linear falhou: {0}".format(exc), None
            A.destroy(); b.destroy()
            u.x.array[:] += du.x.array
            u.x.scatter_forward()
        return False, NEWTON_MAX_IT, "Newton nao convergiu", None

    while t < period * (1.0 - 1e-12):
        if n_conv >= max_inc:
            raise RuntimeError(
                "NLGEOM: numero maximo de incrementos (*STEP, INC={0}) atingido em t={1:.6g}/{2:.6g}.".format(
                    max_inc, t, period
                )
            )
        dt = min(dt, period - t)
        t_target = min(t + dt, period)
        ok, its, why, rint = newton(t_target)
        if ok:
            t = t_target
            n_conv += 1
            u_conv = u.x.array.copy()
            u_max_inc = float(np.max(np.linalg.norm(u_conv.reshape(-1, 3), axis=1))) if u_conv.size else 0.0
            rf_tot = {"RFx": 0.0, "RFy": 0.0, "RFz": 0.0}
            if rint is not None:
                for _n, comp, d in rows:
                    rf_tot["RF" + "xyz"[comp]] += float(rint[d])
            history.append({
                "increment_number": n_conv,
                "time": t,
                "total_time": t_total_start + t,
                "increment": dt,
                "newton_iterations": its,
                "u_max": u_max_inc,
                "RF_totals": rf_tot,
            })
            if debug:
                print("Incremento ok t={0:.6g} dt={1:.6g} its={2}".format(t, dt, its), flush=True)
            if not direct:
                easy = easy + 1 if its <= 4 else 0
                if easy >= 2:
                    dt = min(dt * GROWTH, dtmax)
        else:
            u.x.array[:] = u_conv
            u.x.scatter_forward()
            history.append({"time": t + dt, "total_time": t_total_start + t + dt, "increment": dt, "failed": why})
            if direct:
                raise RuntimeError("NLGEOM com *STATIC, DIRECT: incremento {0} falhou ({1}).".format(dt, why))
            dt *= CUTBACK
            easy = 0
            if dt < dtmin:
                raise RuntimeError(
                    "NLGEOM: incremento abaixo do minimo do *STATIC ({0:.3g} < {1:.3g}) em t={2:.6g}; "
                    "ultimo motivo: {3}. Nao e sucesso.".format(dt, dtmin, t, why))

    # ---- saida ----
    uh = fem.Function(V)
    uh.name = "displacement"
    uh.x.array[:] = u.x.array
    uh.x.scatter_forward()
    state["u"] = uh
    state["loads_step"] = step
    write_vtk_function(ctx.domain.comm, uh, output_base, debug=debug)

    from fc_fields import (interpolate_cell_scalar, interpolate_cell_tensor, interpolate_cell_vector,
                           principals_algebraic, tensor_array_from_function, write_functions_vtk)
    if ctx.etype == "C3D4":
        cauchy_f = interpolate_cell_tensor(ctx.domain, nf.cauchy, "cauchy_stress")
        strain_f = interpolate_cell_tensor(ctx.domain, nf.green, "strain")
        cell_location = "cell-DG0-constant-C3D4-P1"
    else:
        cauchy_f = _cell_average_tensor(ctx, nf.cauchy, "cauchy_stress")
        strain_f = _cell_average_tensor(ctx, nf.green, "strain")
        cell_location = "cell-DG0-average-of-integration-points-{0}".format(ctx.etype)
    sigma_cells = tensor_array_from_function(cauchy_f)
    principals, vm = principals_algebraic(sigma_cells)
    prin_f = interpolate_cell_vector(ctx.domain, principals, "principal_stress")
    vm_f = interpolate_cell_scalar(ctx.domain, vm, "von_mises")

    # F4.1: saida local quando ha *ORIENTATION
    local_info = None
    cell_funcs = [cauchy_f, strain_f, prin_f, vm_f]
    from fc_local_output import (
        integration_point_fields, local_fields, orientation_by_cell,
        model_for_output_step, print_system_is_local, weighted_cell_average, write_elprint_dat,
    )
    orient = orientation_by_cell(ctx, model)
    if orient:
        ip = integration_point_fields(ctx, uh, lambda _u: nf.cauchy, lambda _u: nf.green)
        ip["eid_to_cell"] = dict(ctx.eid_to_cell)
        s_loc, e_loc = local_fields(ip, orient)
        s_avg = weighted_cell_average(s_loc, ip["weights"])
        e_avg = weighted_cell_average(e_loc, ip["weights"])
        loc_s_f = fem.Function(cauchy_f.function_space)
        loc_s_f.name = "cauchy_stress_local"
        loc_e_f = fem.Function(strain_f.function_space)
        loc_e_f.name = "strain_local"
        for c in range(ip["ncells"]):
            loc_s_f.x.array[9 * c:9 * c + 9] = s_avg[c].reshape(9)
            loc_e_f.x.array[9 * c:9 * c + 9] = e_avg[c].reshape(9)
        loc_s_f.x.scatter_forward()
        loc_e_f.x.scatter_forward()
        cell_funcs = [cauchy_f, loc_s_f, strain_f, loc_e_f, prin_f, vm_f]
        out_model = model_for_output_step(model, getattr(ctx, "output_step_index", None))
        local, note = print_system_is_local(out_model)
        dat_path = write_elprint_dat(output_base + "_elprint.dat", out_model, ip, s_loc, e_loc,
                                     orient, local, note)
        local_info = {"dat": dat_path, "local": local, "note": note}

    cell_pvd = write_functions_vtk(ctx.domain.comm, cell_funcs, output_base + "_cell")

    # Forca interna (RF = f_int nos prescritos) e equilibrio na configuracao deformada.
    rv = assemble_vector(nf.res_form)
    fext = assemble_vector(ctx.L_compiled)
    fext.array[:] = f1
    locator = component_dof_locator(V)

    def deformed(nid):
        node = model.nodes[nid]
        parent, _p, _v = locator.locate(node, 0)
        blk = int(parent[0]) // 3
        d = uh.x.array[3 * blk:3 * blk + 3]
        return (node.x + float(d[0]), node.y + float(d[1]), node.z + float(d[2]))

    coords = {nid: deformed(nid) for nid in {n for n, _c, _d in rows}}
    rx = residual_on_constrained(rv, fext, rows, coords)
    from fc_assembly import node_print_rf_totals
    np_totals = node_print_rf_totals(V, model, vec_as_array(rv), locator=locator)
    rf = fem.Function(V)
    rf.name = "reaction_force"
    rf.x.array[:] = rx["rf_constrained"][:rf.x.array.size]
    rf_pvd = write_functions_vtk(ctx.domain.comm, [rf], output_base + "_RF")

    totals, ext_c, ext_cm = rx["totals"], rx["ext_on_constrained"], rx["moment_ext_on_constrained_origin"]
    sum_rf = {k: totals["R" + k] + applied[k] - ext_c[k] for k in ("Fx", "Fy", "Fz")}
    mom_f = {"Mx": 0.0, "My": 0.0, "Mz": 0.0}
    force_char = moment_char = 0.0
    for cl in global_cloads(model, step.loads):
        if cl.node not in model.nodes:
            continue
        x, y, zc = deformed(cl.node)
        fx, fy, fz = [cl.value if cl.dof == k else 0.0 for k in (1, 2, 3)]
        m = (y * fz - zc * fy, zc * fx - x * fz, x * fy - y * fx)
        for key, val in zip(("Mx", "My", "Mz"), m):
            mom_f[key] += val
        force_char += abs(fx) + abs(fy) + abs(fz)
        moment_char += sum(abs(val) for val in m)
    for ent in rx["entries"]:
        x, y, zc = coords[ent["inp_node"]]
        val, comp = ent["R"], ent["component"]
        fx, fy, fz = [val if comp == k else 0.0 for k in (0, 1, 2)]
        force_char += abs(val)
        moment_char += abs(y * fz - zc * fy) + abs(zc * fx - x * fz) + abs(x * fy - y * fx)
    mom_sum = {k: rx["moment_R_origin"][k] + mom_f[k] - ext_cm[k] for k in ("Mx", "My", "Mz")}
    react_path = output_base + "_reactions.json"
    payload = {
        "totals": totals,
        "applied_totals": applied,
        "sum_R_plus_F": sum_rf,
        "loads_on_constrained_dofs": ext_c,
        "node_print_totals": np_totals,
        "rf_definition": "CalculiX: RF = forca interna nos DOFs prescritos (NLGEOM: configuracao deformada)",
        "moment_R_origin": rx["moment_R_origin"],
        "moment_F_origin": mom_f,
        "moment_R_plus_F_origin": mom_sum,
        "moment_configuration": "deformada (x = X + u)",
        "n_constrained_dofs": rx["n_constrained_dofs"],
        "residual_free_dofs_max_abs": rx["residual_free_dofs_max_abs"],
        "force_char": force_char,
        "moment_char": moment_char,
        "entries": rx["entries"],
    }
    with open(react_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write("\n")
    rv.destroy()
    fext.destroy()

    solver_info = dict(last_info or {})
    if auto_info:
        solver_info["auto"] = auto_info
    solver_info["nlgeom"] = {
        "method": "Newton-Raphson, Lagrangiano total",
        "period": period, "initial_increment": _increments(step)[0], "min_increment": dtmin,
        "max_increment": dtmax, "direct": direct, "max_inc": max_inc,
        "newton_rtol": NEWTON_RTOL, "newton_max_it": NEWTON_MAX_IT,
        "increments": history,
        "materials": nf.materials,
    }
    artifacts = [
        {"path": output_base + ".pvd", "field": "U", "location": "nodal-CG{0}".format(ctx.degree),
         "space": "Lagrange-P{0}".format(ctx.degree)},
        {"path": cell_pvd, "field": "S,E,PRINCIPAL,VON_MISES" + (",S_LOCAL,E_LOCAL" if local_info else ""),
         "location": cell_location,
         "stress": "Cauchy (NLGEOM)", "strain": "Green-Lagrange (NLGEOM)",
         "tensor_order": "row-major XX,XY,XZ,YX,YY,YZ,ZX,ZY,ZZ"},
        {"path": rf_pvd, "field": "RF", "location": "nodal-constrained-dofs-only"},
        {"path": react_path, "field": "RF_totals", "location": "json"},
    ]
    if local_info:
        artifacts.append({"path": local_info["dat"], "field": "S,E (elprint)", "location": "integration-points"})
    extra = {
        "honored": ["U", "S", "E", "PRINCIPAL", "VON_MISES", "RF"],
        "artifacts": artifacts,
        "reactions": payload,
        "applied": applied,
        "stress_cells": sigma_cells,
        "principals": principals,
        "von_mises": vm,
        "solver_info": solver_info,
        "analysis": "static-nlgeom",
        "u_max": float(np.max(np.linalg.norm(uh.x.array.reshape(-1, 3), axis=1))) if uh.x.array.size else 0.0,
    }
    if local_info:
        extra["local_output"] = local_info
    _check_fc_force_balance(extra)
    return uh, extra