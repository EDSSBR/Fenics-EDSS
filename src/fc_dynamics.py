"""Fase 7: dinamica linear.

Semantica de referencia: CalculiX 2.23.
- *DYNAMIC, DIRECT (implicito): metodo alpha de Hilber-Hughes-Taylor como em
  nonlingeo.c/calcresidual.c/prediction.c/iniparll.c do ccx 2.23:
    beta = (1-alpha)^2/4, gamma = 1/2 - alpha, alpha padrao -0.05.
    Preditor: u~ = u + dt v + dt^2 (1/2 - beta) a ; a~ = 0 ; v~ = v + dt (1-gamma) a
    Residuo: (1+alpha)(f_{n+1} - K u) - alpha (f_n - K u_n) - M a - (1+alpha) C v + alpha C v_n
    Correcao: u += beta dt^2 da ; v += gamma dt da ; a += da
    Matriz efetiva: M + (1+alpha) beta dt^2 K + (1+alpha) gamma dt C, C = aM M + bK K (*DAMPING).
    Aceleracao inicial: M a0 = f0 - K u0 - C v0 (com pequena rigidez beta (dt/10)^2 (1+alpha) K
    somada a M, como o ccx faz no inicio do passo).
- *MODAL DYNAMIC: superposicao modal com integracao exata para carga linear por partes
  (dyna.c, fsub.f, fcrit.f, fsuper.f), amortecimento *MODAL DAMPING Rayleigh ou direto.
- *STEADY STATE DYNAMICS (harmonico): resposta em regime por superposicao modal.
"""
from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import splu

from fc_profile import FCProfileError
from job_io import mark_solver_started


def _system(ctx, model, step):
    """Monta K, M, e operador de reducao/expansao, incluindo vinculos da Fase 2."""
    from dolfinx.fem.petsc import assemble_matrix
    from fc_eigen import _assemble_mass_petsc, _petsc_to_csr
    from fc_constraints import has_linear_constraints, _build_node_maps

    K_raw = assemble_matrix(ctx.a_form)
    K_raw.assemble()
    M_raw, _r, _rb = _assemble_mass_petsc(ctx, model)
    n_solid = ctx.ndofs
    maps = _build_node_maps(ctx, model, step)
    n_sol, n_ext, solid_map, aux_nodes, aux_map, rb_auto_nodes, dof_of, coords_of = maps

    if has_linear_constraints(model, step):
        from fc_eigen import _build_free_or_constrained_system
        info = _build_free_or_constrained_system(ctx, model, step, K_raw, M_raw, allow_unconstrained=True)
        # massa estendida
        M_ext = _petsc_to_csr(M_raw, n_ext=n_ext)
        T = info["T"]
        K = info["K_red_csr"]
        M = (T.T @ M_ext @ T).tocsr()
        sysd = {"constrained": True, "T": T, "u_0": info["u_0"], "K_ext": info["K_ext_csr"],
                "n_red": info["n_red"]}
    else:
        from run_from_inp import collect_constrained_dofs
        boundary = step.boundary if step.boundary is not None else model.boundary
        bcs, rows = collect_constrained_dofs(ctx.V, model, True, boundary=boundary)
        bc_set = {int(d) for bc in bcs for d in bc.dof_indices()[0]}
        free = np.array([i for i in range(n_solid) if i not in bc_set], dtype=np.int64)
        K_s = _petsc_to_csr(K_raw)
        M_s = _petsc_to_csr(M_raw)
        K = K_s[free][:, free].tocsr()
        M = M_s[free][:, free].tocsr()
        sysd = {"constrained": False, "free": free, "K_solid": K_s, "n_red": int(free.size)}
    sysd.update({"K": K.tocsr(), "M": M.tocsr(), "n_solid": n_solid, "n_ext": n_ext,
                 "dof_of": dof_of, "solid_map": solid_map, "aux_nodes": aux_nodes})
    K_raw.destroy()
    M_raw.destroy()
    return sysd


def _expand(sysd, q):
    """Vetor reduzido -> (vetor estendido, vetor solido)."""
    if sysd["constrained"]:
        ext = sysd["T"] @ q + sysd["u_0"]
        return np.asarray(ext), np.asarray(ext[:sysd["n_solid"]])
    sol = np.zeros(sysd["n_solid"])
    sol[sysd["free"]] = q
    return sol, sol


def _reduce_vec(sysd, f_ext):
    if sysd["constrained"]:
        return np.asarray(sysd["T"].T @ f_ext).ravel()
    return f_ext[:sysd["n_solid"]][sysd["free"]]


def _base_load(ctx, model, step):
    """Vetor de carga (sem amplitude) no sistema estendido, e lista de cargas com amplitude."""
    from dolfinx.fem.petsc import assemble_vector
    from fc_assembly import apply_cloads

    n_solid, n_ext = sysd_n = ctx.ndofs, None
    b = assemble_vector(ctx.L_compiled)
    solid_map = ctx._f7_maps[2]
    solid_loads = [cl for cl in step.loads if cl.node in solid_map]

    class _SV:
        pass
    sv = _SV()
    sv.loads = [type(cl)(cl.node, cl.dof, cl.value) for cl in solid_loads]
    apply_cloads(ctx.V, b, model, sv, True)
    if getattr(step, "body_loads", None):
        from fc_body import apply_body_loads
        dens = getattr(model, "density_resolution", None) or {}
        apply_body_loads(ctx, b, model, step, dens.get("rho_by_element", {}))
    if step.dloads:
        from fc_pressure import apply_pressure_loads
        apply_pressure_loads(ctx, b, model, step)
    f_solid = np.array(b.getArray(readonly=True), dtype=np.float64)
    b.destroy()
    return f_solid


def _check_supported_loads(step):
    for grp in (step.loads, step.dloads, getattr(step, "body_loads", []) or [], step.dsloads or []):
        for ld in grp:
            pass
    if step.dsloads:
        raise FCProfileError("L{0}: *DSLOAD em passo dinamico nao implementado.".format(step.line))


def _amp_factor(model, name, t_step, t_total):
    if not name:
        return 1.0
    from inp_parser import eval_amplitude
    amps = {k.upper(): v for k, v in model.amplitudes.items()}
    amp = amps.get(name.upper())
    if amp is None:
        raise FCProfileError("*AMPLITUDE '{0}' referenciada mas nao definida.".format(name))
    t = t_total if amp.time_mode == "TOTAL TIME" else t_step
    val = eval_amplitude(amp, t)
    return val  # SHIFTX/SHIFTY tratados abaixo


def _load_at(ctx, model, step, sysd, t_step, t_total, loads):
    """Carga no sistema reduzido no instante dado."""
    n_ext = sysd["n_ext"]
    n_solid = sysd["n_solid"]
    dof_of = sysd["dof_of"]
    f = np.zeros(n_ext)
    # cargas distribuidas e de corpo: sem amplitude variavel (aplicadas integralmente)
    base = ctx._f7_base.get(id(step))
    if base is None:
        st2 = _clone_step_without_cloads(step)
        base = _base_load(ctx, model, st2)
        ctx._f7_base[id(step)] = base
    f[:n_solid] += base
    for cl in loads:
        fac = _amp_factor(model, cl.amplitude, t_step, t_total)
        if cl.amplitude:
            amp = {k.upper(): v for k, v in model.amplitudes.items()}[cl.amplitude.upper()]
            tt = t_total if amp.time_mode == "TOTAL TIME" else t_step
            fac = _amp_shift(amp, tt, fac)
        try:
            d = dof_of(cl.node, cl.dof)
        except FCProfileError:
            raise FCProfileError("*CLOAD no no {0} nao mapeado em passo dinamico.".format(cl.node))
        f[d] += cl.value * fac
    return _reduce_vec(sysd, f)


def _amp_shift(amp, t, val):
    # tempload.f: valor = a(t - shiftx) + shifty ; implementacao: se shift, reavalia
    if amp.shiftx or amp.shifty:
        from inp_parser import eval_amplitude
        return eval_amplitude(amp, t - amp.shiftx) + amp.shifty
    return val


def _clone_step_without_cloads(step):
    import copy
    st = copy.copy(step)
    st.loads = []
    return st


def _node_table(ctx, model, sysd):
    table = []
    solid_map = sysd["solid_map"]
    for nid in sorted(model.nodes):
        try:
            d = sysd["dof_of"](nid, 1)
        except FCProfileError:
            continue
        table.append((nid, d))
    return table


def _ic_vectors(model, sysd):
    n_red = sysd["n_red"]
    u0 = np.zeros(n_red)
    v0 = np.zeros(n_red)
    ics = getattr(model, "initial_conditions", []) or []
    if not ics:
        return u0, v0, False, False
    # so aceitamos IC se a reducao for identidade nos DOFs (sem vinculos) -- verificado abaixo
    has_u = has_v = False
    nsets = {k.upper(): v for k, v in model.nsets.items()}
    for (ict, tgt, dof, val, ln) in ics:
        if tgt.lstrip("+-").isdigit():
            nodes = [int(tgt)]
        elif tgt.upper() in nsets:
            nodes = list(nsets[tgt.upper()])
        else:
            raise FCProfileError("L{0}: *INITIAL CONDITIONS referencia no/NSET inexistente '{1}'.".format(ln, tgt))
        for nid in nodes:
            d = sysd["dof_of"](nid, dof)
            if sysd["constrained"] and abs(val) == 0.0:
                continue
            if sysd["constrained"]:
                raise FCProfileError(
                    "L{0}: *INITIAL CONDITIONS com vinculos lineares (*EQUATION/*SPRING/*RIGID BODY) nao implementado.".format(ln))
            free = sysd["free"]
            pos = np.searchsorted(free, d)
            if pos >= free.size or free[pos] != d:
                if abs(val) > 0:
                    raise FCProfileError("L{0}: *INITIAL CONDITIONS nao nula em DOF prescrito (no {1}, dof {2}).".format(ln, nid, dof))
                continue
            if ict == "DISPLACEMENT":
                u0[pos] = val
                has_u = True
            else:
                v0[pos] = val
                has_v = True
    return u0, v0, has_u, has_v


def _check_bc_zero(step, model):
    boundary = step.boundary if step.boundary is not None else model.boundary
    for bc in boundary:
        if abs(float(bc.value)) > 0.0 or bc.amplitude:
            raise FCProfileError(
                "*BOUNDARY nao nulo ou com AMPLITUDE (no {0}, dof {1}) em passo dinamico nao implementado.".format(bc.node, bc.dof))


def _write_history(output_base, header, rows):
    path = output_base + "_dyn_history.csv"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(",".join(header) + chr(10))
        for r in rows:
            fh.write(",".join(r) + chr(10))
    return path


def _prepare(ctx, model, step):
    from fc_constraints import _build_node_maps
    ctx._f7_maps = _build_node_maps(ctx, model, step)
    if not hasattr(ctx, "_f7_base"):
        ctx._f7_base = {}
    _check_supported_loads(step)
    _check_bc_zero(step, model)
    return _system(ctx, model, step)


def _damping(model, sysd):
    ray = getattr(model, "rayleigh", None)
    if not ray:
        return None, 0.0, 0.0
    a, b, _ln = ray
    C = (a * sysd["M"] + b * sysd["K"]).tocsr()
    return C, a, b


def _rows_nodes(sysd, table, q):
    ext, _sol = _expand(sysd, q)
    return [ext[d:d + 3] for _nid, d in table]


def run_dynamic_step(model, step, output_base, ctx, state, debug=0):
    """*DYNAMIC, DIRECT implicito (HHT) linear."""
    mark_solver_started()
    sysd = _prepare(ctx, model, step)
    K, M = sysd["K"], sysd["M"]
    C, ra, rb = _damping(model, sysd)
    alpha = float(step.dyn_alpha)
    beta = (1.0 - alpha) ** 2 / 4.0
    gamma = 0.5 - alpha
    dt0 = float(step.dyn_dt)
    period = float(step.dyn_period)
    loads = step.loads

    if state.get("u") is None:
        u, v, _hu, _hv = _ic_vectors(model, sysd)
        # aceleracao inicial (inicio da analise)
        f0 = _load_at(ctx, model, step, sysd, 0.0, state.get("total", 0.0), loads)
        rhs = f0 - K @ u
        if C is not None:
            rhs = rhs - C @ v
        scal = beta * (dt0 / 10.0) ** 2 * (1.0 + alpha)
        a = splu((M + scal * K).tocsc()).solve(rhs)
        t_step = 0.0
    else:
        u, v, a = state["u"], state["v"], state["a"]
        if len(u) != sysd["n_red"]:
            raise FCProfileError("Passo dinamico com mudanca de vinculos/apoios em relacao ao passo anterior nao implementado.")
        t_step = 0.0
    t_total0 = state.get("total", 0.0)

    table = _node_table(ctx, model, sysd)
    header = ["step_time", "total_time"]
    for nid, _d in table:
        header += ["U{0}_{1}".format(c, nid) for c in (1, 2, 3)]
    for nid, _d in table:
        header += ["V{0}_{1}".format(c, nid) for c in (1, 2, 3)]
    rows = []

    def record(ts, tt, u, v):
        vals = ["{0:.10e}".format(ts), "{0:.10e}".format(tt)]
        for arr in _rows_nodes(sysd, table, u):
            vals += ["{0:.10e}".format(x) for x in arr]
        for arr in _rows_nodes(sysd, table, v):
            vals += ["{0:.10e}".format(x) for x in arr]
        rows.append(vals)

    record(0.0, t_total0, u, v)
    lu = None
    t = 0.0
    ninc = 0
    tol = 1e-10 * period
    while t < period - tol:
        dt = min(dt0, period - t)
        t_new = t + dt
        f_prev = _load_at(ctx, model, step, sysd, t, t_total0 + t, loads)
        f_new = _load_at(ctx, model, step, sysd, t_new, t_total0 + t_new, loads)
        # preditor
        u_p = u + dt * v + dt * dt * (0.5 - beta) * a
        v_p = v + dt * (1.0 - gamma) * a
        a_p = np.zeros_like(a)
        if lu is None or abs(dt - dt_lu) > 0:
            A = M + (1.0 + alpha) * beta * dt * dt * K
            if C is not None:
                A = A + (1.0 + alpha) * gamma * dt * C
            lu = splu(A.tocsc())
            dt_lu = dt
        Ku_prev = K @ u
        rhs = (1.0 + alpha) * (f_new - K @ u_p) - alpha * (f_prev - Ku_prev) - M @ a_p
        if C is not None:
            rhs = rhs - (1.0 + alpha) * (C @ v_p) + alpha * (C @ v)
        for _it in range(3):
            da = lu.solve(rhs)
            u_p = u_p + beta * dt * dt * da
            v_p = v_p + gamma * dt * da
            a_p = a_p + da
            rhs = (1.0 + alpha) * (f_new - K @ u_p) - alpha * (f_prev - Ku_prev) - M @ a_p
            if C is not None:
                rhs = rhs - (1.0 + alpha) * (C @ v_p) + alpha * (C @ v)
            if np.linalg.norm(da) <= 1e-13 * max(1e-300, np.linalg.norm(a_p)):
                break
        u, v, a = u_p, v_p, a_p
        t = t_new
        ninc += 1
        record(t, t_total0 + t, u, v)

    state["u"], state["v"], state["a"] = u, v, a
    state["total"] = t_total0 + period
    path = _write_history(output_base, header, rows)
    _sol, u_sol = _expand(sysd, u)
    from dolfinx import fem
    uh = fem.Function(ctx.V)
    uh.x.array[:] = u_sol
    uh.x.scatter_forward()
    uh.name = "displacement"
    from job_io import write_vtk_function
    write_vtk_function(ctx.domain.comm, uh, output_base, debug=debug)
    umax = float(np.max(np.abs(u_sol))) if u_sol.size else 0.0
    extra = {"analysis": "dynamic", "honored": ["U"], "artifacts": [{"path": path, "field": "U,V"}], "u_max": umax,
             "n_increments": ninc, "alpha": alpha, "history": path,
             "rayleigh": [ra, rb] if C is not None else None}
    return uh, extra
