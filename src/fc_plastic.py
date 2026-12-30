"""Plasticidade J2 isotropica em pequenas deformacoes (Fase 8), seguindo o CalculiX 2.23.

Formulacao de pequenas deformacoes, retorno radial J2 (von Mises) com tangente
algoritmica consistente (Simo & Taylor) e encruamento isotropico linear por
partes (tabela tensao de escoamento x deformacao plastica equivalente do *PLASTIC).

Suporta:
* Todos os 6 solidos 3D (C3D4, C3D6, C3D8, C3D10, C3D20, C3D20R), usando a regra
  de quadratura do CalculiX para guardar o estado (eps_p, PEEQ) nos pontos de integracao.
* Multiplos materiais no mesmo modelo (celulas com *PLASTIC e celulas apenas elasticas).
* Multiplos passos (*STEP) preservando deslocamento, deformacao plastica e PEEQ entre
  passos (carga, descarga, ciclos).
* Controle incremental igual ao CalculiX: *STATIC, DIRECT (incrementos fixos) ou
  automatico (cutback 0.25, crescimento 1.5, *STEP, INC=N).
* Cargas *CLOAD, *DLOAD (pressao e corpo), *DSLOAD e *BOUNDARY com *AMPLITUDE
  (STEP TIME e TOTAL TIME) e *TRANSFORM.
* Saida de U, S (Cauchy DG0), E (deformacao total DG0), principais, von Mises,
  PEEQ (DG0, media nos pontos de integracao), tensao/deformacao local com *ORIENTATION
  (F4.1), RF e historico incremento a incremento no run_manifest.json.
"""

from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Optional, Tuple

import basix
import basix.ufl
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
    node_print_rf_totals,
    require_serial_fc,
    residual_on_constrained,
    vec_as_array,
)
from fc_nonlinear import (
    CUTBACK,
    GROWTH,
    NEWTON_MAX_IT,
    NEWTON_RTOL,
    _bc_values_at_time,
    _increments,
    _load_vector_at_time,
)
from fc_solver import solve_linear
from inp_parser import materials_by_element_strict
from job_io import normalize_rtol, normalize_solver, write_vtk_function

_I_VOIGT = np.array([1.0, 1.0, 1.0, 0.0, 0.0, 0.0], dtype=np.float64)
_I_OUTER = np.outer(_I_VOIGT, _I_VOIGT)
_I_DEV_VOIGT = np.diag([1.0, 1.0, 1.0, 0.5, 0.5, 0.5]) - (1.0 / 3.0) * _I_OUTER
_SQRT_3_2 = math.sqrt(1.5)


def _quadrature_spec(etype: str) -> Tuple[str, int]:
    """Nome da celula basix e grau de quadratura correspondente ao CalculiX."""
    et = etype.upper()
    if et == "C3D4":
        return "tetrahedron", 1
    if et == "C3D10":
        return "tetrahedron", 2
    if et in ("C3D8", "C3D20R"):
        return "hexahedron", 2
    if et == "C3D20":
        return "hexahedron", 4
    if et == "C3D6":
        return "prism", 2
    raise ValueError("Elemento nao suportado em fc_plastic: {0}".format(etype))


def _voigt_eps_ufl(u_func):
    """Deformacao infinitesimal em Voigt de engenharia [exx, eyy, ezz, 2exy, 2exz, 2eyz]."""
    e = ufl.sym(ufl.grad(u_func))
    return ufl.as_vector([e[0, 0], e[1, 1], e[2, 2], 2.0 * e[0, 1], 2.0 * e[0, 2], 2.0 * e[1, 2]])


def _solve_dgamma_piecewise(q_tr: float, p_n: float, three_mu: float,
                            sy_tab: np.ndarray, ep_tab: np.ndarray) -> Tuple[float, float, float]:
    """Resolve exatamente q_tr - 3*mu*dgamma = sigma_y(p_n + dgamma) para curva linear por partes.

    Retorna (dgamma, sigma_y_new, H_active).
    """
    m = len(sy_tab)
    if m == 1 or p_n >= ep_tab[-1]:
        sy_end = float(sy_tab[-1])
        dg = max(0.0, (q_tr - sy_end) / three_mu)
        return dg, sy_end, 0.0

    k0 = int(np.searchsorted(ep_tab, p_n, side="right")) - 1
    k0 = max(0, min(k0, m - 2))

    for k in range(k0, m - 1):
        ep_k = float(ep_tab[k])
        ep_next = float(ep_tab[k + 1])
        sy_k = float(sy_tab[k])
        sy_next = float(sy_tab[k + 1])
        H_k = (sy_next - sy_k) / (ep_next - ep_k)
        dg = (q_tr - sy_k - H_k * (p_n - ep_k)) / (three_mu + H_k)
        p_new = p_n + dg
        if p_new <= ep_next + 1e-14:
            if dg < 0.0:
                dg = 0.0
                p_new = p_n
            sy_new = sy_k + H_k * (p_new - ep_k)
            return dg, sy_new, H_k

    sy_end = float(sy_tab[-1])
    dg = max(0.0, (q_tr - sy_end) / three_mu)
    return dg, sy_end, 0.0


def radial_return_j2(
    eps: np.ndarray,
    eps_p_n: np.ndarray,
    p_n: np.ndarray,
    K_arr: np.ndarray,
    mu_arr: np.ndarray,
    mat_id_arr: np.ndarray,
    plastic_tables: Dict[int, Tuple[np.ndarray, np.ndarray]],
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Retorno radial J2 com tangente algoritmica consistente em todos os pontos de integracao.

    Parametros:
      eps: (N, 6) deformacao total em Voigt de engenharia [exx, eyy, ezz, 2exy, 2exz, 2eyz]
      eps_p_n: (N, 6) deformacao plastica convergida (engenharia)
      p_n: (N,) PEEQ convergida
      K_arr: (N,) modulo de compressibilidade K = E / (3*(1-2*nu))
      mu_arr: (N,) modulo de cisalhamento G = E / (2*(1+nu))
      mat_id_arr: (N,) indice inteiro do material por ponto (-1 se apenas elastico)
      plastic_tables: {mat_id: (sy_tab, ep_tab)}

    Retorna:
      sigma: (N, 6) tensao de Cauchy em Voigt [sxx, syy, szz, sxy, sxz, syz]
      C_alg: (N, 6, 6) tangente algoritmica consistente d(sigma)/d(eps_eng)
      eps_p_new: (N, 6) deformacao plastica atualizada (engenharia)
      p_new: (N,) PEEQ atualizada
    """
    eps_e = eps - eps_p_n
    tr_e = eps_e[:, 0] + eps_e[:, 1] + eps_e[:, 2]
    e_vol = tr_e / 3.0

    e_dev = np.empty_like(eps_e)
    e_dev[:, 0] = eps_e[:, 0] - e_vol
    e_dev[:, 1] = eps_e[:, 1] - e_vol
    e_dev[:, 2] = eps_e[:, 2] - e_vol
    e_dev[:, 3] = 0.5 * eps_e[:, 3]
    e_dev[:, 4] = 0.5 * eps_e[:, 4]
    e_dev[:, 5] = 0.5 * eps_e[:, 5]

    two_mu = 2.0 * mu_arr
    s_tr = two_mu[:, None] * e_dev
    p_hyd = K_arr * tr_e

    sigma = s_tr.copy()
    sigma[:, 0] += p_hyd
    sigma[:, 1] += p_hyd
    sigma[:, 2] += p_hyd

    C_alg = (
        K_arr[:, None, None] * _I_OUTER[None, :, :]
        + two_mu[:, None, None] * _I_DEV_VOIGT[None, :, :]
    )
    eps_p_new = eps_p_n.copy()
    p_new = p_n.copy()

    if not plastic_tables:
        return sigma, C_alg, eps_p_new, p_new

    s_norm_sq = (
        s_tr[:, 0] ** 2
        + s_tr[:, 1] ** 2
        + s_tr[:, 2] ** 2
        + 2.0 * (s_tr[:, 3] ** 2 + s_tr[:, 4] ** 2 + s_tr[:, 5] ** 2)
    )
    s_norm = np.sqrt(s_norm_sq)
    q_tr = _SQRT_3_2 * s_norm

    for mid, (sy_tab, ep_tab) in plastic_tables.items():
        idxs = np.nonzero(mat_id_arr == mid)[0]
        if idxs.size == 0:
            continue
        p_sub = p_n[idxs]
        if len(sy_tab) == 1:
            sy_curr = np.full(idxs.size, sy_tab[0], dtype=np.float64)
        else:
            sy_curr = np.interp(p_sub, ep_tab, sy_tab)
        yield_mask = q_tr[idxs] > sy_curr * (1.0 + 1e-13)
        if not np.any(yield_mask):
            continue
        y_idxs = idxs[yield_mask]
        for k in y_idxs:
            q_k = float(q_tr[k])
            sn_k = float(s_norm[k])
            if sn_k <= 1e-30:
                continue
            mu_k = float(mu_arr[k])
            K_k = float(K_arr[k])
            three_mu = 3.0 * mu_k
            dg, _sy_new, H_k = _solve_dgamma_piecewise(q_k, float(p_n[k]), three_mu, sy_tab, ep_tab)
            if dg <= 0.0:
                continue
            beta = 1.0 - three_mu * dg / q_k
            s_k = s_tr[k]
            s_upd = beta * s_k
            sigma[k, 0] = s_upd[0] + p_hyd[k]
            sigma[k, 1] = s_upd[1] + p_hyd[k]
            sigma[k, 2] = s_upd[2] + p_hyd[k]
            sigma[k, 3] = s_upd[3]
            sigma[k, 4] = s_upd[4]
            sigma[k, 5] = s_upd[5]

            fac = 1.5 * dg / q_k
            eps_p_new[k, 0] = eps_p_n[k, 0] + fac * s_k[0]
            eps_p_new[k, 1] = eps_p_n[k, 1] + fac * s_k[1]
            eps_p_new[k, 2] = eps_p_n[k, 2] + fac * s_k[2]
            eps_p_new[k, 3] = eps_p_n[k, 3] + 2.0 * fac * s_k[3]
            eps_p_new[k, 4] = eps_p_n[k, 4] + 2.0 * fac * s_k[4]
            eps_p_new[k, 5] = eps_p_n[k, 5] + 2.0 * fac * s_k[5]
            p_new[k] = p_n[k] + dg

            n_hat = s_k / sn_k
            gamma_bar = (three_mu / (three_mu + H_k)) - (three_mu * dg / q_k)
            C_alg[k] = (
                K_k * _I_OUTER
                + (2.0 * mu_k * beta) * _I_DEV_VOIGT
                - (2.0 * mu_k * gamma_bar) * np.outer(n_hat, n_hat)
            )

    return sigma, C_alg, eps_p_new, p_new


class PlasticForms:
    """Formas UFL e espacos de quadratura para plasticidade J2 em pequenas deformacoes."""

    def __init__(self, ctx, model):
        domain = ctx.domain
        V = ctx.V
        cell_name, qdeg = _quadrature_spec(ctx.etype)
        self.cell_name = cell_name
        self.qdeg = qdeg
        self.ncells = domain.topology.index_map(domain.topology.dim).size_local
        self.cells = np.arange(self.ncells, dtype=np.int32)

        Qe_s = basix.ufl.quadrature_element(cell_name, value_shape=(6,), scheme="default", degree=qdeg)
        Qe_C = basix.ufl.quadrature_element(cell_name, value_shape=(6, 6), scheme="default", degree=qdeg)
        self.Q_s = fem.functionspace(domain, Qe_s)
        self.Q_C = fem.functionspace(domain, Qe_C)

        ip_pts = self.Q_s.element.interpolation_points
        self.q_points = ip_pts() if callable(ip_pts) else ip_pts
        self.nq = int(self.q_points.shape[0])
        self.n_pts = self.ncells * self.nq

        self.u = fem.Function(V)
        self.sigma_q = fem.Function(self.Q_s)
        self.C_q = fem.Function(self.Q_C)

        self.eps_expr = fem.Expression(_voigt_eps_ufl(self.u), self.q_points)

        dx_q = ufl.dx(domain=domain, metadata={"quadrature_degree": qdeg, "quadrature_scheme": "default"})
        v = ufl.TestFunction(V)
        du = ufl.TrialFunction(V)
        eps_v = _voigt_eps_ufl(v)
        eps_du = _voigt_eps_ufl(du)

        self.res_form = fem.form(ufl.dot(self.sigma_q, eps_v) * dx_q)
        self.jac_form = fem.form(ufl.dot(ufl.dot(self.C_q, eps_du), eps_v) * dx_q)

        mats = materials_by_element_strict(model, "mechanical")
        self.K_arr = np.zeros(self.n_pts, dtype=np.float64)
        self.mu_arr = np.zeros(self.n_pts, dtype=np.float64)
        self.mat_id_arr = np.full(self.n_pts, -1, dtype=np.int32)
        self.plastic_tables: Dict[int, Tuple[np.ndarray, np.ndarray]] = {}
        self.kinds: Dict[str, Any] = {}

        mat_name_to_id: Dict[str, int] = {}
        for eid, mat in mats.items():
            c = ctx.eid_to_cell[eid]
            E = float(mat.E)
            nu = float(mat.nu)
            K = E / (3.0 * (1.0 - 2.0 * nu))
            mu = E / (2.0 * (1.0 + nu))
            sl = slice(c * self.nq, (c + 1) * self.nq)
            self.K_arr[sl] = K
            self.mu_arr[sl] = mu
            if mat.has_plastic:
                if mat.name not in mat_name_to_id:
                    mid = len(mat_name_to_id)
                    mat_name_to_id[mat.name] = mid
                    sy_tab = np.array([row[0] for row in mat.plastic_table], dtype=np.float64)
                    ep_tab = np.array([row[1] for row in mat.plastic_table], dtype=np.float64)
                    self.plastic_tables[mid] = (sy_tab, ep_tab)
                    self.kinds[mat.name] = {
                        "law": "J2 isotropic plasticity (small strain)",
                        "E": E,
                        "nu": nu,
                        "hardening": mat.plastic_hardening,
                        "yield_points": len(mat.plastic_table),
                        "sigma_y0": float(sy_tab[0]),
                    }
                self.mat_id_arr[sl] = mat_name_to_id[mat.name]
            else:
                self.kinds[mat.name] = {"law": "linear elastic (isotropic)", "E": E, "nu": nu}

    def eval_strain(self) -> np.ndarray:
        """Avalia eps(u) em Voigt de engenharia em todos os pontos de quadratura: shape (n_pts, 6)."""
        raw = self.eps_expr.eval(self.u.function_space.mesh, self.cells)
        return np.asarray(raw, dtype=np.float64).reshape(self.n_pts, 6)


def _step_external_load_vector(ctx, model, step):
    """Vetor de carga externa total de um passo (CLOAD + DLOAD + DSLOAD + BODY LOADS)."""
    b = assemble_vector(ctx.L_compiled)
    applied = {"Fx": 0.0, "Fy": 0.0, "Fz": 0.0}
    if step is None:
        arr = vec_as_array(b)
        b.destroy()
        return arr, applied

    applied = apply_cloads(ctx.V, b, model, step, True)

    if step.dloads or getattr(step, "dsloads", None):
        from fc_pressure import apply_pressure_loads
        p_app = apply_pressure_loads(ctx, b, model, step)
        for k in ("Fx", "Fy", "Fz"):
            applied[k] += float(p_app.get(k, 0.0))

    if getattr(step, "body_loads", None):
        from fc_body import apply_body_loads
        b_app = apply_body_loads(ctx, b, model, step)
        for k in ("Fx", "Fy", "Fz"):
            applied[k] += float(b_app.get(k, 0.0))

    arr = vec_as_array(b)
    b.destroy()
    return arr, applied


def _plastic_load_vector_at_time(ctx, model, step, t_step: float, period: float,
                                 amps_up: Dict[str, Any], f0: np.ndarray, f1: np.ndarray) -> np.ndarray:
    """Vetor de carga externa no tempo t_step do passo."""
    has_surf_or_body = bool(
        (step is not None)
        and (step.dloads or getattr(step, "dsloads", None) or getattr(step, "body_loads", None))
    )
    if not has_surf_or_body:
        return _load_vector_at_time(ctx, model, step, t_step, period, amps_up, f0, f1)

    tau = t_step / period if period > 0.0 else 1.0
    return f0 + tau * (f1 - f0)


def _voigt6_to_tensor3x3(v6: np.ndarray, is_strain: bool = False) -> np.ndarray:
    """Converte array (ncells, 6) em Voigt para (ncells, 3, 3) simetrico."""
    n = v6.shape[0]
    out = np.zeros((n, 3, 3), dtype=np.float64)
    out[:, 0, 0] = v6[:, 0]
    out[:, 1, 1] = v6[:, 1]
    out[:, 2, 2] = v6[:, 2]
    s = 0.5 if is_strain else 1.0
    out[:, 0, 1] = out[:, 1, 0] = s * v6[:, 3]
    out[:, 0, 2] = out[:, 2, 0] = s * v6[:, 4]
    out[:, 1, 2] = out[:, 2, 1] = s * v6[:, 5]
    return out


def run_plastic_step(model, step, output_base, ctx, state, solver="lu", rtol=1e-10,
                     auto_lu_max_dofs=None, debug=0):
    """Um passo estatico com *PLASTIC (pequenas deformacoes, retorno radial J2)."""
    from run_from_inp import _check_fc_force_balance, resolve_solver_choice

    require_serial_fc(MPI.COMM_WORLD, True)
    solver = normalize_solver(solver)
    rtol = normalize_rtol(rtol, solver)

    if state.get("plastic_forms") is None:
        state["plastic_forms"] = PlasticForms(ctx, model)
        pf0 = state["plastic_forms"]
        state["eps_p"] = np.zeros((pf0.n_pts, 6), dtype=np.float64)
        state["peeq"] = np.zeros(pf0.n_pts, dtype=np.float64)
    pf: PlasticForms = state["plastic_forms"]
    eps_p_conv: np.ndarray = state["eps_p"]
    peeq_conv: np.ndarray = state["peeq"]

    V, u = ctx.V, pf.u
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

    f1, applied = _step_external_load_vector(ctx, model, step)
    f0, _ = _step_external_load_vector(ctx, model, state.get("loads_step"))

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

    last_sigma = np.zeros((pf.n_pts, 6), dtype=np.float64)
    last_eps = np.zeros((pf.n_pts, 6), dtype=np.float64)

    # Matriz elastica pre-calculada para preditor elastico suave no inicio de cada incremento
    C_el_arr = (
        pf.K_arr[:, None, None] * _I_OUTER[None, :, :]
        + (2.0 * pf.mu_arr)[:, None, None] * _I_DEV_VOIGT[None, :, :]
    )

    def newton(t_target: float):
        nonlocal last_info, last_sigma, last_eps
        g_t = _bc_values_at_time(
            model, step, bc_dofs, bc_dof_to_node_comp,
            t_target, period, amps_up, g0, g1, tnodes
        )
        f = _plastic_load_vector_at_time(ctx, model, step, t_target, period, amps_up, f0, f1)
        fnorm = float(np.max(np.abs(f))) if f.size else 0.0

        # Preditor elastico: move os nos internos junto com g_t antes do 1o retorno radial
        # (evita distorcao artificial de contorno em elementos P2 como C3D10 e C3D20).
        dg_bc = g_t - u_conv[bc_dofs]
        if np.any(np.abs(dg_bc) > 0.0) or fnorm > 0.0:
            eps0 = pf.eval_strain()
            sig0, _, _, _ = radial_return_j2(
                eps0, eps_p_conv, peeq_conv,
                pf.K_arr, pf.mu_arr, pf.mat_id_arr, pf.plastic_tables
            )
            pf.sigma_q.x.array[:] = sig0.reshape(-1)
            pf.sigma_q.x.scatter_forward()
            rv0 = assemble_vector(pf.res_form)
            rint0 = vec_as_array(rv0)
            rv0.destroy()
            pf.C_q.x.array[:] = C_el_arr.reshape(-1)
            pf.C_q.x.scatter_forward()
            A_el = assemble_matrix(pf.jac_form)
            A_el.assemble()
            # Resolve A_el * du = (f - rint0) com du[bc_dofs] = dg_bc via lifting
            du_bc_vec = A_el.createVecRight()
            du_bc_vec.set(0.0)
            du_bc_vec.array[bc_dofs] = dg_bc
            rhs = A_el.createVecLeft()
            A_el.mult(du_bc_vec, rhs)
            rhs.array[:] = (f - rint0) - rhs.array[:]
            rhs.array[bc_dofs] = dg_bc
            A_el.destroy()
            du_bc_vec.destroy()
            A_el_bc = assemble_matrix(pf.jac_form, bcs=bcs)
            A_el_bc.assemble()
            du.x.array[:] = 0.0
            try:
                solve_linear(A_el_bc, rhs, du, V, solver=solver_used, rtol=rtol, debug=0)
                u.x.array[:] = u_conv + du.x.array
            except Exception:
                u.x.array[:] = u_conv
            A_el_bc.destroy()
            rhs.destroy()
        u.x.array[bc_dofs] = g_t
        u.x.scatter_forward()

        eps_p_trial = eps_p_conv
        peeq_trial = peeq_conv

        for it in range(NEWTON_MAX_IT + 1):
            eps_arr = pf.eval_strain()
            sig_arr, C_arr, eps_p_trial, peeq_trial = radial_return_j2(
                eps_arr, eps_p_conv, peeq_conv,
                pf.K_arr, pf.mu_arr, pf.mat_id_arr, pf.plastic_tables
            )
            pf.sigma_q.x.array[:] = sig_arr.reshape(-1)
            pf.sigma_q.x.scatter_forward()
            pf.C_q.x.array[:] = C_arr.reshape(-1)
            pf.C_q.x.scatter_forward()

            rv = assemble_vector(pf.res_form)
            rint = vec_as_array(rv)
            rv.destroy()
            if not np.all(np.isfinite(rint)):
                return False, it, "residuo nao finito", None, None, None
            r = rint - f
            r[bc_dofs] = 0.0
            scale = max(fnorm, float(np.max(np.abs(rint))), 1e-300)
            rmax = float(np.max(np.abs(r)))
            if debug:
                print("  Plastic Newton it={0} |R|max={1:.3e} escala={2:.3e}".format(it, rmax, scale), flush=True)
            if rmax <= NEWTON_RTOL * scale:
                last_sigma = sig_arr
                last_eps = eps_arr
                return True, it, None, rint, eps_p_trial, peeq_trial
            if it == NEWTON_MAX_IT:
                return False, it, "Newton nao convergiu em {0} iteracoes (|R|max={1:.3e})".format(it, rmax), None, None, None

            A = assemble_matrix(pf.jac_form, bcs=bcs)
            A.assemble()
            b = A.createVecLeft()
            b.array[:] = -r
            du.x.array[:] = 0.0
            try:
                last_info = solve_linear(A, b, du, V, solver=solver_used, rtol=rtol, debug=0)
            except Exception as exc:
                A.destroy()
                b.destroy()
                return False, it, "solver linear falhou: {0}".format(exc), None, None, None
            A.destroy()
            b.destroy()
            u.x.array[:] += du.x.array
            u.x.array[bc_dofs] = g_t
            u.x.scatter_forward()
        return False, NEWTON_MAX_IT, "fim do loop", None, None, None

    while t < period * (1.0 - 1e-12):
        if n_conv >= max_inc:
            raise RuntimeError(
                "PLASTIC: numero maximo de incrementos (*STEP, INC={0}) atingido em t={1:.6g}/{2:.6g}.".format(
                    max_inc, t, period
                )
            )
        dt = min(dt, period - t)
        t_target = min(t + dt, period)
        ok, its, why, rint, ep_new, p_new = newton(t_target)
        if ok:
            t = t_target
            n_conv += 1
            u_conv = u.x.array.copy()
            eps_p_conv[:] = ep_new
            peeq_conv[:] = p_new
            u_max_inc = float(np.max(np.linalg.norm(u_conv.reshape(-1, 3), axis=1))) if u_conv.size else 0.0
            peeq_max_inc = float(np.max(peeq_conv)) if peeq_conv.size else 0.0
            rf_tot = {"RFx": 0.0, "RFy": 0.0, "RFz": 0.0}
            if rint is not None:
                for _n, comp, d in rows:
                    rf_tot["RF" + "xyz"[comp]] += float(rint[d])
            sig_cells_inc = last_sigma.reshape(pf.ncells, pf.nq, 6).mean(axis=1)
            history.append({
                "increment_number": n_conv,
                "time": t,
                "total_time": t_total_start + t,
                "increment": dt,
                "newton_iterations": its,
                "u_max": u_max_inc,
                "peeq_max": peeq_max_inc,
                "RF_totals": rf_tot,
                "sxx_mean_cell0": float(sig_cells_inc[0, 0]) if pf.ncells else 0.0,
                "sxy_mean_cell0": float(sig_cells_inc[0, 3]) if pf.ncells else 0.0,
            })
            if debug:
                print(
                    "Incremento plastico ok t={0:.6g} dt={1:.6g} its={2} peeq_max={3:.6g}".format(
                        t, dt, its, peeq_max_inc
                    ),
                    flush=True,
                )
            if not direct:
                easy = easy + 1 if its <= 4 else 0
                if easy >= 2:
                    dt = min(dt * GROWTH, dtmax)
        else:
            u.x.array[:] = u_conv
            u.x.scatter_forward()
            history.append({"time": t + dt, "total_time": t_total_start + t + dt, "increment": dt, "failed": why})
            if direct:
                raise RuntimeError("PLASTIC com *STATIC, DIRECT: incremento {0} falhou ({1}).".format(dt, why))
            dt *= CUTBACK
            easy = 0
            if dt < dtmin:
                raise RuntimeError(
                    "PLASTIC: incremento abaixo do minimo do *STATIC ({0:.3g} < {1:.3g}) em t={2:.6g}; "
                    "ultimo motivo: {3}. Nao e sucesso.".format(dt, dtmin, t, why)
                )

    uh = fem.Function(V)
    uh.name = "displacement"
    uh.x.array[:] = u.x.array
    uh.x.scatter_forward()
    state["u"] = uh
    state["loads_step"] = step
    write_vtk_function(ctx.domain.comm, uh, output_base, debug=debug)

    from fc_fields import (
        interpolate_cell_scalar,
        interpolate_cell_vector,
        principals_algebraic,
        write_functions_vtk,
    )

    sig_avg6 = last_sigma.reshape(pf.ncells, pf.nq, 6).mean(axis=1)
    eps_avg6 = last_eps.reshape(pf.ncells, pf.nq, 6).mean(axis=1)
    peeq_avg = peeq_conv.reshape(pf.ncells, pf.nq).mean(axis=1)

    sigma_cells = _voigt6_to_tensor3x3(sig_avg6, is_strain=False)
    strain_cells = _voigt6_to_tensor3x3(eps_avg6, is_strain=True)

    W_t = fem.functionspace(ctx.domain, ("DG", 0, (3, 3)))
    cauchy_f = fem.Function(W_t)
    cauchy_f.name = "cauchy_stress"
    cauchy_f.x.array[:] = sigma_cells.reshape(-1)
    cauchy_f.x.scatter_forward()

    strain_f = fem.Function(W_t)
    strain_f.name = "strain"
    strain_f.x.array[:] = strain_cells.reshape(-1)
    strain_f.x.scatter_forward()

    principals, vm = principals_algebraic(sigma_cells)
    prin_f = interpolate_cell_vector(ctx.domain, principals, "principal_stress")
    vm_f = interpolate_cell_scalar(ctx.domain, vm, "von_mises")
    peeq_f = interpolate_cell_scalar(ctx.domain, peeq_avg, "peeq")

    cell_location = "cell-DG0-average-of-integration-points-{0}".format(ctx.etype)
    cell_funcs = [cauchy_f, strain_f, prin_f, vm_f, peeq_f]

    local_info = None
    from fc_local_output import (
        local_fields,
        model_for_output_step,
        orientation_by_cell,
        print_system_is_local,
        weighted_cell_average,
        write_elprint_dat,
    )
    orient = orientation_by_cell(ctx, model)
    if orient:
        sig_ip = _voigt6_to_tensor3x3(last_sigma, is_strain=False).reshape(pf.ncells, pf.nq, 3, 3)
        eps_ip = _voigt6_to_tensor3x3(last_eps, is_strain=True).reshape(pf.ncells, pf.nq, 3, 3)
        ip = {
            "ncells": pf.ncells,
            "nq": pf.nq,
            "weights": np.ones(pf.nq, dtype=np.float64) / pf.nq,
            "sigma": sig_ip,
            "strain": eps_ip,
            "eid_to_cell": dict(ctx.eid_to_cell),
        }
        s_loc, e_loc = local_fields(ip, orient)
        s_avg = weighted_cell_average(s_loc, ip["weights"])
        e_avg = weighted_cell_average(e_loc, ip["weights"])
        loc_s_f = fem.Function(W_t)
        loc_s_f.name = "cauchy_stress_local"
        loc_e_f = fem.Function(W_t)
        loc_e_f.name = "strain_local"
        loc_s_f.x.array[:] = s_avg.reshape(-1)
        loc_e_f.x.array[:] = e_avg.reshape(-1)
        loc_s_f.x.scatter_forward()
        loc_e_f.x.scatter_forward()
        cell_funcs = [cauchy_f, loc_s_f, strain_f, loc_e_f, prin_f, vm_f, peeq_f]
        out_model = model_for_output_step(model, getattr(ctx, "output_step_index", None))
        dat_path = None
        if print_system_is_local(out_model):
            dat_path = output_base + "_elprint_local.dat"
            write_elprint_dat(dat_path, ip, s_loc, e_loc, out_model, local=True)
        local_info = {
            "orientation_cells": len(orient),
            "elprint_local_dat": dat_path,
        }

    cell_pvd = write_functions_vtk(ctx.domain.comm, cell_funcs, output_base + "_fields")

    # RF no estado final (mesma convencao do CalculiX e do fc_nonlinear.py)
    rv = assemble_vector(pf.res_form)
    f_final = _plastic_load_vector_at_time(ctx, model, step, period, period, amps_up, f0, f1)
    fext = rv.duplicate()
    fext.array[:] = f_final
    locator = component_dof_locator(V, model)
    coords = {
        nid: (float(model.nodes[nid].x), float(model.nodes[nid].y), float(model.nodes[nid].z))
        for nid in {n for n, _c, _d in rows}
    }
    rx = residual_on_constrained(rv, fext, rows, coords)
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
        nd = model.nodes[cl.node]
        x, y, zc = float(nd.x), float(nd.y), float(nd.z)
        fx, fy, fz = [cl.value if cl.dof == k else 0.0 for k in (1, 2, 3)]
        m = (y * fz - zc * fy, zc * fx - x * fz, x * fy - y * fx)
        for key, val in zip(("Mx", "My", "Mz"), m):
            mom_f[key] += val
        force_char += abs(fx) + abs(fy) + abs(fz)
        moment_char += sum(abs(val) for val in m)
    for ent in rx["entries"]:
        x, y, zc = coords[ent["inp_node"]]
        val, comp = ent["R"], ent["component"]
        force_char += abs(val)
        moment_char += abs(y * (val if comp == 2 else 0.0) - zc * (val if comp == 1 else 0.0)) + abs(
            zc * (val if comp == 0 else 0.0) - x * (val if comp == 2 else 0.0)
        ) + abs(x * (val if comp == 1 else 0.0) - y * (val if comp == 0 else 0.0))
    mom_sum = {k: rx["moment_R_origin"][k] + mom_f[k] - ext_cm[k] for k in ("Mx", "My", "Mz")}
    react_path = output_base + "_reactions.json"
    payload = {
        "totals": totals,
        "applied_totals": applied,
        "sum_R_plus_F": sum_rf,
        "loads_on_constrained_dofs": ext_c,
        "node_print_totals": np_totals,
        "rf_definition": "CalculiX: RF = forca interna nos DOFs prescritos (*PLASTIC pequenas deformacoes)",
        "moment_R_origin": rx["moment_R_origin"],
        "moment_F_origin": mom_f,
        "moment_R_plus_F_origin": mom_sum,
        "moment_configuration": "referencia (pequenas deformacoes)",
        "n_constrained_dofs": rx["n_constrained_dofs"],
        "residual_free_dofs_max_abs": rx["residual_free_dofs_max_abs"],
        "force_char": force_char,
        "moment_char": moment_char,
        "entries": rx["entries"],
    }
    with open(react_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
        handle.write(chr(10))

    rv.destroy()
    fext.destroy()

    u_arr = uh.x.array.reshape(-1, 3)
    u_max = float(np.max(np.linalg.norm(u_arr, axis=1))) if u_arr.size else 0.0
    peeq_max = float(np.max(peeq_conv)) if peeq_conv.size else 0.0
    peeq_cell_max = float(np.max(peeq_avg)) if peeq_avg.size else 0.0
    yielded_gps = int(np.count_nonzero(peeq_conv > 0.0))

    solver_info = dict(last_info or {})
    if auto_info:
        solver_info["auto"] = auto_info
    solver_info["plastic"] = {
        "method": "Newton-Raphson, retorno radial J2 + tangente algoritmica consistente (pequenas deformacoes)",
        "period": period,
        "initial_increment": _increments(step)[0],
        "min_increment": dtmin,
        "max_increment": dtmax,
        "direct": direct,
        "max_inc": max_inc,
        "newton_rtol": NEWTON_RTOL,
        "newton_max_it": NEWTON_MAX_IT,
        "increments": history,
        "materials": pf.kinds,
        "peeq_max": peeq_max,
        "peeq_cell_max": peeq_cell_max,
        "yielded_integration_points": yielded_gps,
        "total_integration_points": int(pf.n_pts),
    }

    artifacts = [
        {"path": output_base + ".pvd", "field": "U", "location": "nodal-CG{0}".format(ctx.degree),
         "space": "Lagrange-P{0}".format(ctx.degree)},
        {"path": cell_pvd, "field": "S,E,PRINCIPAL,VON_MISES,PEEQ" + (",S_LOCAL,E_LOCAL" if local_info else ""),
         "location": cell_location,
         "stress": "Cauchy (J2 small strain)", "strain": "infinitesimal (small strain)",
         "tensor_order": "row-major XX,XY,XZ,YX,YY,YZ,ZX,ZY,ZZ"},
        {"path": rf_pvd, "field": "RF", "location": "nodal-constrained-dofs-only"},
        {"path": react_path, "field": "RF_totals", "location": "json"},
    ]
    if local_info and local_info.get("elprint_local_dat"):
        artifacts.append({"path": local_info["elprint_local_dat"], "field": "S,E (elprint)", "location": "integration-points"})

    extra = {
        "honored": ["U", "S", "E", "PRINCIPAL", "VON_MISES", "PEEQ", "RF"],
        "artifacts": artifacts,
        "reactions": payload,
        "applied": applied,
        "stress_cells": sigma_cells,
        "strain_cells": strain_cells,
        "principals": principals,
        "von_mises": vm,
        "peeq_cells": peeq_avg,
        "peeq_max": peeq_max,
        "solver_info": solver_info,
        "analysis": "static-plastic",
        "u_max": u_max,
        "increments": history,
    }
    if local_info:
        extra["local_output"] = local_info
    _check_fc_force_balance(extra)
    return uh, extra
