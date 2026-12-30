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
    tnodes = {}
    if getattr(model, "transforms", None):
        from fc_constraints import transform_node_map
        tnodes = transform_node_map(model)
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
        if int(cl.node) in tnodes and 1 <= int(cl.dof) <= 3:
            # Fase 4: *CLOAD no sistema local do *TRANSFORM, como na estatica.
            if cl.node not in model.nodes:
                raise FCProfileError("L{0}: *CLOAD com *TRANSFORM no no {1}: no sem coordenadas.".format(step.line, cl.node))
            from fc_assembly import global_cloads
            for g in global_cloads(model, [cl]):
                f[dof_of(g.node, g.dof)] += g.value * fac
        else:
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
    extra = {"analysis": "dynamic", "honored": ["U", "V"], "artifacts": [{"path": path, "field": "U,V"}], "u_max": umax,
             "n_increments": ninc, "alpha": alpha, "history": path,
             "rayleigh": [ra, rb] if C is not None else None}
    return uh, extra


def _fsub(time, t, a, b, dd, h1, h2, h3, h4):
    fexp = math.exp(-h1 * t)
    fsin = math.sin(dd * t)
    fcos = math.cos(dd * t)
    h8 = (a + b * time) * fexp / h2
    h9 = -b * fexp / h2
    h10 = -h8 * h1
    h11 = h8 * dd
    h12 = h9 * (-h1 * t - h3 / h2)
    h13 = h9 * (dd * t + h4)
    func = h10 * fsin - h11 * fcos + h12 * fsin - h13 * fcos
    funcp = -h1 * func + dd * (h10 * fcos + h11 * fsin + h12 * fcos + h13 * fsin)
    return func, funcp


def _fcrit(time, t, a, b, h1, h2, h3, h4):
    fexp = math.exp(-h1 * t)
    func = ((a + b * time) * (-t * h2 - h3) - b * (-t * t * h2 - 2.0 * t * h3 - 2.0 * h4)) * fexp
    funcp = ((a + b * time) * t - b * (h3 + t * h2 + t * t)) * fexp
    return func, funcp


def _fsuper(time, t, a, b, h1, h2, h3, h4, h5, h6):
    fexm = math.exp(h1 * t)
    fexp = math.exp(-h2 * t)
    func = (a + b * time) * (fexm * h3 + fexp * h4) - b * (fexm * (t * h3 - h5) + fexp * (t * h4 + h6))
    funcp = (a + b * time) * (fexm - fexp) - b * (fexm * (t - h3) - fexp * (t + h4))
    return func, funcp


def _modal_advance(dj, zetaj, a, b, time, time0, dtime, cd, cv):
    """Um incremento modal, traducao de dyna.c (ccx 2.23). a + b*t = carga modal."""
    if abs(dj) <= 1e-10:
        tend = time
        tstart = time0
        s = tend * (a * time + tend * ((b * time - a) / 2.0 - b * tend / 3.0)) - tstart * (
            a * time + tstart * ((b * time - a) / 2.0 - b * tstart / 3.0))
        sp = tend * (a + b * tend / 2.0) - tstart * (a + b * tstart / 2.0)
        return s + cd + dtime * cv, sp + cv
    if zetaj < 1.0 - 1e-6:
        ddj = dj * math.sqrt(1.0 - zetaj * zetaj)
        h1 = zetaj * dj
        h2 = h1 * h1 + ddj * ddj
        h3 = h1 * h1 - ddj * ddj
        h4 = 2.0 * h1 * ddj / h2
        h14 = h1 / ddj
        f1 = _fsub(time, dtime, a, b, ddj, h1, h2, h3, h4)
        f0 = _fsub(time, 0.0, a, b, ddj, h1, h2, h3, h4)
        s = f1[0] - f0[0]
        sp = f1[1] - f0[1]
        fexp = math.exp(-h1 * dtime)
        fsin = math.sin(ddj * dtime)
        fcos = math.cos(ddj * dtime)
        q = s / ddj + fexp * (fcos + zetaj / math.sqrt(1.0 - zetaj * zetaj) * fsin) * cd + fexp * fsin * cv / ddj
        qp = sp / ddj + fexp * ((-h1 + ddj * h14) * fcos + (-ddj - h1 * h14) * fsin) * cd + fexp * (
            -h1 * fsin + ddj * fcos) * cv / ddj
        return q, qp
    if zetaj > 1.0 + 1e-6:
        ddj = dj * math.sqrt(zetaj * zetaj - 1.0)
        h1 = ddj - zetaj * dj
        h2 = ddj + zetaj * dj
        h3 = 1.0 / h1
        h4 = 1.0 / h2
        h5 = h3 * h3
        h6 = h4 * h4
        f1 = _fsuper(time, dtime, a, b, h1, h2, h3, h4, h5, h6)
        f0 = _fsuper(time, 0.0, a, b, h1, h2, h3, h4, h5, h6)
        s = f1[0] - f0[0]
        sp = f1[1] - f0[1]
        fexm = math.exp(h1 * dtime)
        fexp = math.exp(-h2 * dtime)
        h14 = zetaj * dj / ddj
        q = s / (2.0 * ddj) + (fexm + fexp) * cd / 2.0 + zetaj * (fexm - fexp) / (2.0 * math.sqrt(zetaj * zetaj - 1.0)) * cd + (fexm - fexp) * cv / (2.0 * ddj)
        qp = sp / (2.0 * ddj) + (h1 * fexm - h2 * fexp) * cd / 2.0 + (h14 * cd + cv / ddj) * (h1 * fexm + h2 * fexp) / 2.0
        return q, qp
    h1 = zetaj * dj
    h2 = 1.0 / h1
    h3 = h2 * h2
    h4 = h2 * h3
    f1 = _fcrit(time, dtime, a, b, h1, h2, h3, h4)
    f0 = _fcrit(time, 0.0, a, b, h1, h2, h3, h4)
    s = f1[0] - f0[0]
    sp = f1[1] - f0[1]
    fexp = math.exp(-h1 * dtime)
    q = s + fexp * ((1.0 + h1 * dtime) * cd + dtime * cv)
    qp = sp + fexp * (-h1 * h1 * dtime * cd + (1.0 - h1 * dtime) * cv)
    return q, qp


def _modal_basis(ctx, model, state):
    from fc_eigen import _solve_slepc_frequency, _build_free_or_constrained_system, _assemble_mass_petsc
    from dolfinx.fem.petsc import assemble_matrix
    fs = state.get("freq_step")
    if fs is None:
        raise FCProfileError("Passo modal sem *FREQUENCY, STORAGE=YES anterior.")
    K_raw = assemble_matrix(ctx.a_form)
    K_raw.assemble()
    M_raw, _a, _b = _assemble_mass_petsc(ctx, model)
    info = _build_free_or_constrained_system(ctx, model, fs, K_raw, M_raw, allow_unconstrained=True)
    n_modes = int(fs.frequency_n_modes or 1)
    pairs, _si = _solve_slepc_frequency(info["K_p"], info["B_p"], ctx.domain.comm, n_modes,
                                        fs.frequency_f_min, fs.frequency_f_max, info["n_red"], debug=0)
    max_lam = max((abs(l) for l, _ in pairs), default=1.0)
    rb_tol = max(1e-6, 1e-10 * max_lam)
    omegas = []
    vecs = []
    for lam, y in pairs:
        lam_c = 0.0 if (lam < 0.0 and abs(lam) <= rb_tol) else lam
        omegas.append(math.sqrt(max(0.0, lam_c)))
        vecs.append(np.asarray(y, dtype=np.float64))
    return omegas, vecs, info["n_red"]


def _zeta_modes(step, model, omegas):
    md = step.modal_damping
    n = len(omegas)
    z = [0.0] * n
    if md is None:
        # O CCX 2.23 so usa *MODAL DAMPING em *MODAL DYNAMIC e *STEADY STATE
        # DYNAMICS; o *DAMPING Rayleigh do material vale apenas no *DYNAMIC direto.
        ray = getattr(model, "rayleigh", None)
        if ray:
            am, bm, ln = ray
            proc = "*STEADY STATE DYNAMICS" if step.analysis_type == "steady state dynamics" else "*MODAL DYNAMIC"
            print("AVISO: L{0}: *DAMPING, ALPHA={1}, BETA={2} do material ignorado em {3}, como no CCX 2.23 "
                  "(nesses procedimentos o amortecimento vem so de *MODAL DAMPING); amortecimento modal nulo."
                  .format(ln, am, bm, proc))
        return z
    if md["rayleigh"]:
        row = md["rows"][0] if md["rows"] else []
        am = row[2] if len(row) > 2 and row[2] is not None else 0.0
        bm = row[3] if len(row) > 3 and row[3] is not None else 0.0
        for j, w in enumerate(omegas):
            z[j] = 0.0 if w <= 1e-10 else (am + bm * w * w) / (2.0 * w)
        return z
    for row in md["rows"]:
        lo = int(row[0]) if row and row[0] is not None else 1
        hi = int(row[1]) if len(row) > 1 and row[1] is not None else lo
        zz = row[2] if len(row) > 2 and row[2] is not None else 0.0
        for m in range(lo, hi + 1):
            if 1 <= m <= n:
                z[m - 1] = zz
    return z


def run_modal_dynamic_step(model, step, output_base, ctx, state, debug=0):
    mark_solver_started()
    sysd = _prepare(ctx, model, step)
    omegas, vecs, n_red_f = _modal_basis(ctx, model, state)
    if n_red_f != sysd["n_red"]:
        raise FCProfileError("L{0}: *MODAL DYNAMIC com apoios diferentes do passo *FREQUENCY nao implementado.".format(step.dyn_line))
    Phi = np.column_stack(vecs) if vecs else np.zeros((sysd["n_red"], 0))
    zeta = _zeta_modes(step, model, omegas)
    loads = step.step_loads_only
    M = sysd["M"]
    u0, v0, hu, hv = _ic_vectors(model, sysd)
    if state.get("modal_end") is not None and not hu and not hv:
        u0, v0 = state["modal_end"]
    cd = Phi.T @ (M @ u0)
    cv = Phi.T @ (M @ v0)
    dt0 = float(step.dyn_dt)
    period = float(step.dyn_period)
    t_total0 = state.get("total", 0.0)
    table = _node_table(ctx, model, sysd)
    header = ["step_time", "total_time"]
    for nid, _d in table:
        header += ["U{0}_{1}".format(c, nid) for c in (1, 2, 3)]
    for nid, _d in table:
        header += ["V{0}_{1}".format(c, nid) for c in (1, 2, 3)]
    rows = []

    def record(ts, u, v):
        vals = ["{0:.10e}".format(ts), "{0:.10e}".format(t_total0 + ts)]
        for arr in _rows_nodes(sysd, table, u):
            vals += ["{0:.10e}".format(x) for x in arr]
        for arr in _rows_nodes(sysd, table, v):
            vals += ["{0:.10e}".format(x) for x in arr]
        rows.append(vals)

    record(0.0, Phi @ cd, Phi @ cv)
    t = 0.0
    p_prev = Phi.T @ _load_at(ctx, model, step, sysd, 0.0, t_total0, loads)
    ninc = 0
    while t < period - 1e-10 * period:
        dt = min(dt0, period - t)
        t_new = t + dt
        p_new = Phi.T @ _load_at(ctx, model, step, sysd, t_new, t_total0 + t_new, loads)
        for l, w in enumerate(omegas):
            bb = (p_new[l] - p_prev[l]) / dt
            aa = p_new[l] - bb * t_new
            cd[l], cv[l] = _modal_advance(w, zeta[l], aa, bb, t_new, t, dt, cd[l], cv[l])
        p_prev = p_new
        t = t_new
        ninc += 1
        record(t, Phi @ cd, Phi @ cv)
    u = Phi @ cd
    v = Phi @ cv
    state["modal_end"] = (u, v)
    state["total"] = t_total0 + period
    path = _write_history(output_base, header, rows)
    _e, u_sol = _expand(sysd, u)
    from dolfinx import fem
    uh = fem.Function(ctx.V)
    uh.x.array[:] = u_sol
    uh.x.scatter_forward()
    uh.name = "displacement"
    from job_io import write_vtk_function
    write_vtk_function(ctx.domain.comm, uh, output_base, debug=debug)
    extra = {"analysis": "modal dynamic", "honored": ["U", "V"], "artifacts": [{"path": path, "field": "U,V"}],
             "u_max": float(np.max(np.abs(u_sol))) if u_sol.size else 0.0, "n_increments": ninc,
             "history": path, "n_modes_used": len(omegas)}
    return uh, extra


def _ssd_grid(fmin, fmax, ndata, bias, eig_hz):
    if ndata < 2:
        ndata = 20
    if bias < 1.0:
        bias = 3.0
    freq = [fmin]
    if abs(fmax - fmin) < 1e-10:
        return [fmin]
    e = sorted(eig_hz)
    nd = 0
    prev = None
    for val in e:
        if prev is not None and abs(val - prev) < 1e-5:
            prev = val
            continue
        prev = val
        if val >= fmin:
            if val <= fmax:
                for j in range(1, ndata):
                    y = -1.0 + 2.0 * j / (ndata - 1)
                    if abs(y) < 1e-10:
                        freq.append((freq[nd] + val) / 2.0)
                    else:
                        freq.append((freq[nd] + val) / 2.0 + (val - freq[nd]) * abs(y) ** (1.0 / bias) * y / (2.0 * abs(y)))
                nd += ndata - 1
            else:
                break
    for j in range(1, ndata):
        y = -1.0 + 2.0 * j / (ndata - 1)
        if abs(y) < 1e-10:
            freq.append((freq[nd] + fmax) / 2.0)
        else:
            freq.append((freq[nd] + fmax) / 2.0 + (fmax - freq[nd]) * abs(y) ** (1.0 / bias) * y / (2.0 * abs(y)))
    nd += ndata
    return freq[:nd + 1] if len(freq) > nd + 1 else freq


def run_steady_state_step(model, step, output_base, ctx, state, debug=0):
    """*STEADY STATE DYNAMICS harmonico por superposicao modal (steadystate.c do ccx 2.23)."""
    mark_solver_started()
    sysd = _prepare(ctx, model, step)
    omegas, vecs, n_red_f = _modal_basis(ctx, model, state)
    if n_red_f != sysd["n_red"]:
        raise FCProfileError("L{0}: *STEADY STATE DYNAMICS com apoios diferentes do passo *FREQUENCY nao implementado.".format(step.dyn_line))
    Phi = np.column_stack(vecs)
    zeta = _zeta_modes(step, model, omegas)
    loads = step.step_loads_only
    dd = step.dyn_data
    fmin, fmax = float(dd[0]), float(dd[1])
    ndata = int(dd[2]) if len(dd) > 2 and dd[2] is not None else 20
    bias = float(dd[3]) if len(dd) > 3 and dd[3] is not None else 3.0
    eig_hz = [w / (2.0 * math.pi) for w in omegas]
    grid = _ssd_grid(fmin, fmax, ndata, bias, eig_hz)
    table = _node_table(ctx, model, sysd)
    header = ["frequency_hz"]
    for nid, _d in table:
        header += ["U{0}_{1}_re".format(c, nid) for c in (1, 2, 3)]
    for nid, _d in table:
        header += ["U{0}_{1}_im".format(c, nid) for c in (1, 2, 3)]
    rows = []
    last = None
    for fhz in grid:
        Om = 2.0 * math.pi * fhz
        # amplitude em funcao da frequencia (ciclos/tempo)
        f = _load_at(ctx, model, step, sysd, fhz, fhz, loads)
        pm = Phi.T @ f
        qr = np.zeros(len(omegas))
        qi = np.zeros(len(omegas))
        for i, w in enumerate(omegas):
            fric = 2.0 * w * zeta[i]
            den = (w * w - Om * Om) ** 2 + fric * fric * Om * Om
            qr[i] = pm[i] * (w * w - Om * Om) / den
            qi[i] = -pm[i] * fric * Om / den
        ur = Phi @ qr
        ui = Phi @ qi
        vals = ["{0:.10e}".format(fhz)]
        for arr in _rows_nodes(sysd, table, ur):
            vals += ["{0:.10e}".format(x) for x in arr]
        for arr in _rows_nodes(sysd, table, ui):
            vals += ["{0:.10e}".format(x) for x in arr]
        rows.append(vals)
        last = ur
    path = output_base + "_ssd_history.csv"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(",".join(header) + chr(10))
        for r_ in rows:
            fh.write(",".join(r_) + chr(10))
    _e, u_sol = _expand(sysd, last)
    from dolfinx import fem
    uh = fem.Function(ctx.V)
    uh.x.array[:] = u_sol
    uh.x.scatter_forward()
    uh.name = "displacement_real"
    from job_io import write_vtk_function
    write_vtk_function(ctx.domain.comm, uh, output_base, debug=debug)
    extra = {"analysis": "steady state dynamics", "honored": ["U"],
             "artifacts": [{"path": path, "field": "U"}],
             "u_max": float(np.max(np.abs(u_sol))) if u_sol.size else 0.0,
             "history": path, "frequencies_hz_ssd": [float(x) for x in grid]}
    return uh, extra
