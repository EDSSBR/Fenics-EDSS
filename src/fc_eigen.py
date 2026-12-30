"""Fase 5: analise modal (*FREQUENCY) e flambagem linear (*BUCKLE) com SLEPc.

Semantica de referencia: CalculiX 2.23 (manual sec. 7.64 *FREQUENCY e 7.12 *BUCKLE).
- Matriz de massa consistente M = int(rho * u . v * dx) com a mesma quadratura
  de Gauss da matriz de rigidez (ctx.dx) para C3D4, C3D8, C3D10, C3D20, C3D20R e C3D6.
- *FREQUENCY: K phi = omega^2 M phi (GHEP + shift-invert MUMPS), com deslocamento
  negativo adaptativo para suportar modos de corpo rigido (estruturas livres ou
  parcialmente vinculadas), multiplicidade e faixa [f_min, f_max] em Hz.
  Normalizacao igual ao CCX: massa generalizada unitaria (phi^T M phi = 1).
  Calcula fatores de participacao (X, Y, Z, RX, RY, RZ), massa modal efetiva,
  massa efetiva total e fracoes de massa.
- *BUCKLE: pre-carga estatica linear K_0 u_0 = f, matriz geometrica de tensao inicial
  K_g = int(inner(dot(grad(u), sigma(u_0)), grad(v)) * dx), e problema generalizado
  (-K_g) phi = (1/lambda) K_0 phi (GHEP com K_0 SPD, ST=SHIFT, MUMPS LU);
  modos numerados somente com fatores positivos, em ordem crescente. Fatores
  negativos ficam em negative_buckling_factors, com aviso no log. Normalizacao igual ao CCX: max(|phi_i|) = 1.
- Suporte nativo aos vinculos lineares da Fase 2 (*EQUATION, *RIGID BODY, *SPRING)
  via eliminacao congruente K_red = T^T K T, M_red = T^T M T, B_red = T^T (-K_g) T.
"""

from __future__ import annotations

import json
import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np
from mpi4py import MPI
from scipy import sparse

from fc_profile import FCProfileError
from fc_assembly import log_fc_stage, mem_profile_enabled
from job_io import (
    mark_solver_started,
    write_vtk_function,
)


class BuckleSolverError(FCProfileError):
    # Falha do eigensolver do *BUCKLE, com dados para o manifesto de falha.
    def __init__(self, message, solver_info, negative_buckling_factors=None):
        super().__init__(message)
        self.solver_info = solver_info
        self.negative_buckling_factors = list(negative_buckling_factors or [])


def _csr_to_petsc(mat_csr: sparse.csr_matrix, comm) -> "PETSc.Mat":
    from petsc4py import PETSc

    mat_csr = mat_csr.tocsr()
    mat_csr.sort_indices()
    m, n = mat_csr.shape
    p = PETSc.Mat().createAIJ(
        size=(m, n),
        csr=(
            mat_csr.indptr.astype(np.int32, copy=False),
            mat_csr.indices.astype(np.int32, copy=False),
            mat_csr.data.astype(np.float64, copy=False),
        ),
        comm=comm,
    )
    p.assemble()
    return p


def _petsc_to_csr(mat_p, n_ext: Optional[int] = None) -> sparse.csr_matrix:
    ai, aj, av = mat_p.getValuesCSR()
    n_rows = mat_p.getSize()[0]
    if n_ext is not None and n_ext > n_rows:
        indptr = np.concatenate([ai, np.full(n_ext - n_rows, ai[-1], dtype=ai.dtype)])
        return sparse.csr_matrix((av.copy(), aj.copy(), indptr), shape=(n_ext, n_ext))
    return sparse.csr_matrix((av.copy(), aj.copy(), ai.copy()), shape=(n_rows, n_rows))


def _build_rho_function(ctx, model) -> Tuple[object, Dict[int, float]]:
    """Campo DG0 de densidade por celula (t/mm^3), respeitando D7."""
    from dolfinx import fem

    dens = getattr(model, "density_resolution", None) or {}
    rho_by_el = dens.get("rho_by_element") or {}
    if not rho_by_el:
        from fc_body import resolve_densities
        from inp_parser import effective_steps

        dens = resolve_densities(model, effective_steps(model))
        model.density_resolution = dens
        rho_by_el = dens.get("rho_by_element") or {}

    V0 = fem.functionspace(ctx.domain, ("DG", 0))
    rho_fn = fem.Function(V0)
    arr = rho_fn.x.array
    arr[:] = 0.0
    for eid, cell in ctx.eid_to_cell.items():
        val = rho_by_el.get(int(eid))
        if val is None or float(val) <= 0.0:
            raise FCProfileError(
                "Elemento {0} com densidade invalida ({1}) em passo *FREQUENCY.".format(eid, val)
            )
        arr[cell] = float(val)
    return rho_fn, rho_by_el


def _assemble_mass_petsc(ctx, model):
    import ufl
    from dolfinx import fem
    from dolfinx.fem.petsc import assemble_matrix

    V = ctx.V
    u, v = ufl.TrialFunction(V), ufl.TestFunction(V)
    rho_fn, rho_by_el = _build_rho_function(ctx, model)
    # CCX 2.23 (e_c3d.f): C3D4 usa mint3d=1 (1 ponto no centroide) para K e M.
    if getattr(ctx, "etype", "").upper() == "C3D4":
        m_dx = ufl.dx(domain=ctx.domain, metadata={"quadrature_degree": 1})
    else:
        m_dx = ctx.dx
    m_form = fem.form(rho_fn * ufl.inner(u, v) * m_dx)
    M = assemble_matrix(m_form)
    M.assemble()
    return M, rho_fn, rho_by_el


def _build_free_or_constrained_system(ctx, model, step, K_raw, second_raw, *, allow_unconstrained: bool):
    """Monta matrizes reduzidas (K_red, B_red) e metadados para recuperacao de vetores.

    Retorna dict com:
      constrained: bool
      n_solid: int
      n_ext: int
      n_red: int
      K_p: PETSc.Mat (n_red x n_red)
      B_p: PETSc.Mat (n_red x n_red)
      free: Optional[np.ndarray] (se nao constrained)
      T: Optional[sparse.csr_matrix] (se constrained)
      u_0: Optional[np.ndarray] (se constrained)
      coords_solid: np.ndarray (n_solid//3, 3)
      aux_info: dict (para nos auxiliares / constraints_summary)
    """
    from petsc4py import PETSc
    from fc_constraints import (
        _assemble_springs,
        _build_node_maps,
        _collect_constraint_rows,
        build_transformation,
        has_linear_constraints,
    )
    from run_from_inp import collect_constrained_dofs

    V = ctx.V
    comm = V.mesh.comm
    n_solid = ctx.ndofs

    if has_linear_constraints(model, step):
        n_sol, n_ext, solid_map, aux_nodes, aux_map, rb_auto_nodes, dof_of, coords_of = _build_node_maps(
            ctx, model, step
        )
        K_sol_ext = _petsc_to_csr(K_raw, n_ext=n_ext)
        B_sol_ext = _petsc_to_csr(second_raw, n_ext=n_ext)
        K_sp, spring1_ground, spring2_cross, n_sp = _assemble_springs(model, n_ext, dof_of, coords_of)
        K_ext = (K_sol_ext + K_sp).tocsr()

        eq_rows, rot_nodes_set = _collect_constraint_rows(model, step, rb_auto_nodes, dof_of, coords_of)
        boundary = step.boundary if step.boundary is not None else model.boundary
        dirichlet: Dict[int, float] = {}
        for bc in boundary:
            d = dof_of(bc.node, bc.dof)
            dirichlet[d] = float(bc.value)

        if not allow_unconstrained and not dirichlet and not spring1_ground:
            raise RuntimeError(
                "Recusado: sistema sem DOFs prescritos (*BOUNDARY) nem molas aterradas (SPRING1)."
            )

        equation_info = [
            (int(eq.line), int(eq.terms[0][0]), int(eq.terms[0][1]))
            for eq in getattr(step, "equations", [])
        ]
        T, u_0, ind_dofs = build_transformation(n_ext, eq_rows, dirichlet, equation_info=equation_info)
        n_red = T.shape[1]
        if n_red == 0:
            raise FCProfileError("Todos os graus de liberdade estao restritos; nenhum modo disponivel.")

        K_red_csr = (T.T @ K_ext @ T).tocsr()
        B_red_csr = (T.T @ B_sol_ext @ T).tocsr()
        K_p = _csr_to_petsc(K_red_csr, comm)
        B_p = _csr_to_petsc(B_red_csr, comm)
        return {
            "constrained": True,
            "n_solid": n_sol,
            "n_ext": n_ext,
            "n_red": n_red,
            "K_p": K_p,
            "B_p": B_p,
            "K_ext_csr": K_ext,
            "B_ext_csr": B_sol_ext,
            "K_red_csr": K_red_csr,
            "B_red_csr": B_red_csr,
            "T": T,
            "u_0": u_0,
            "free": None,
            "solid_map": solid_map,
            "aux_nodes": aux_nodes,
            "aux_map": aux_map,
            "dof_of": dof_of,
            "coords_of": coords_of,
            "rot_nodes_set": rot_nodes_set,
            "constraints_summary": {
                "n_equations": len(getattr(step, "equations", []) or []),
                "n_rigid_bodies": len(getattr(model, "rigid_bodies", []) or []),
                "n_springs": n_sp,
                "n_ind_dofs": int(n_red),
            },
        }

    boundary = step.boundary if step.boundary is not None else model.boundary
    bcs, constrained_rows = collect_constrained_dofs(V, model, True, boundary=boundary)
    if not allow_unconstrained and not constrained_rows:
        raise RuntimeError(
            "Recusado: sistema sem DOFs prescritos (*BOUNDARY). "
            "Ha modos de corpo rigido; *BUCKLE exige estrutura vinculada."
        )
    bc_set = {int(d) for bc in bcs for d in bc.dof_indices()[0]}
    free = np.array([i for i in range(n_solid) if i not in bc_set], dtype=np.int32)
    if free.size == 0:
        raise FCProfileError("Todos os graus de liberdade estao restritos; nenhum modo disponivel.")
    iset = PETSc.IS().createGeneral(free)
    K_p = K_raw.createSubMatrix(iset, iset)
    B_p = second_raw.createSubMatrix(iset, iset)
    iset.destroy()
    return {
        "constrained": False,
        "n_solid": n_solid,
        "n_ext": n_solid,
        "n_red": int(free.size),
        "K_p": K_p,
        "B_p": B_p,
        "free": free,
        "T": None,
        "u_0": None,
        "bcs": bcs,
        "constrained_rows": constrained_rows,
        "constraints_summary": None,
    }


def _compute_participation_and_mass(ctx, M_raw, modes_solid: List[np.ndarray], sys_info: Dict) -> Dict:
    """Fatores de participacao e massa modal efetiva (X, Y, Z, RX, RY, RZ), como o CCX 2.23 (rotacoes em torno da origem global)."""
    V = ctx.V
    n_solid = ctx.ndofs
    n_nodes_dof = n_solid // 3
    coords = V.tabulate_dof_coordinates()[:n_nodes_dof, :3]

    # Matriz de massa solida em CSR (n_solid x n_solid)
    M_sol = _petsc_to_csr(M_raw)

    # Massa total e centro de massa: m_tot = r_x^T M r_x, x_cm = (r_x^T M x_vec) / m_tot
    rx_full = np.zeros(n_solid, dtype=np.float64)
    rx_full[0::3] = 1.0
    m_rx = M_sol @ rx_full
    m_tot = float(rx_full @ m_rx)

    if m_tot > 0.0:
        x_cm = np.array([
            float((coords[:, 0] * m_rx[0::3]).sum()) / m_tot,
            float((coords[:, 1] * m_rx[0::3]).sum()) / m_tot,
            float((coords[:, 2] * m_rx[0::3]).sum()) / m_tot,
        ], dtype=np.float64)
    else:
        x_cm = np.zeros(3, dtype=np.float64)

    # 6 vetores de corpo rigido (X, Y, Z, RX, RY, RZ). As rotacoes sao em torno da
    # ORIGEM GLOBAL, como o effectivemodalmass.f do CalculiX 2.23 (correcao F5, ressalva 2 do Luiz).
    # Rotacao infinitesimal: u = omega x x
    # RX (1,0,0): u = (0, -z, +y)
    # RY (0,1,0): u = (+z, 0, -x)
    # RZ (0,0,1): u = (-y, +x, 0)
    dx = coords[:, 0]
    dy = coords[:, 1]
    dz = coords[:, 2]

    rb_names = ("X", "Y", "Z", "RX", "RY", "RZ")
    R_full = np.zeros((6, n_solid), dtype=np.float64)
    R_full[0, 0::3] = 1.0
    R_full[1, 1::3] = 1.0
    R_full[2, 2::3] = 1.0
    R_full[3, 1::3] = -dz
    R_full[3, 2::3] = dy
    R_full[4, 0::3] = dz
    R_full[4, 2::3] = -dx
    R_full[5, 0::3] = -dy
    R_full[5, 1::3] = dx

    # Mascara de DOFs livres para massa efetiva total (r_free^T M r_free)
    if not sys_info["constrained"]:
        free_mask = np.zeros(n_solid, dtype=bool)
        free_mask[sys_info["free"]] = True
        R_eff = R_full.copy()
        R_eff[:, ~free_mask] = 0.0
    else:
        # Com vinculos, projetar R sobre os DOFs nao-prescritos solidos
        # (nos prescritos por *BOUNDARY tem deslocamento nulo).
        # Para cada modo phi_k (que ja satisfaz BCs e T), phi_k^T M r_j e exato.
        R_eff = R_full.copy()
        # Zera DOFs solidos diretamente prescritos por *BOUNDARY
        T = sys_info["T"]
        row_nnz = np.diff(T.indptr)
        fixed_solid = row_nnz[:n_solid] == 0
        R_eff[:, fixed_solid] = 0.0

    MR = M_sol @ R_full.T  # (n_solid, 6)
    tot_eff = {}
    for j, name in enumerate(rb_names):
        rj = R_eff[j]
        tot_eff[name] = float(rj @ (M_sol @ rj))

    part_list = []
    eff_list = []
    sum_eff = {name: 0.0 for name in rb_names}
    for k, phi in enumerate(modes_solid, start=1):
        pf = {}
        em = {}
        for j, name in enumerate(rb_names):
            g = float(phi @ MR[:, j])
            m_k = g * g
            pf[name] = g
            em[name] = m_k
            sum_eff[name] += m_k
        part_list.append({"mode": k, **pf})
        eff_list.append({"mode": k, **em})

    frac = {}
    for name in rb_names:
        if tot_eff[name] > 1e-30:
            frac[name] = sum_eff[name] / tot_eff[name]
        else:
            frac[name] = 1.0 if sum_eff[name] <= 1e-30 else 0.0

    return {
        "total_mass": m_tot,
        "center_of_mass": [float(x_cm[0]), float(x_cm[1]), float(x_cm[2])],
        "participation_factors": part_list,
        "effective_modal_mass": eff_list,
        "effective_modal_mass_totals": sum_eff,
        "total_effective_mass": tot_eff,
        "mass_fraction": frac,
    }


def _choose_negative_shift(K_p, M_p) -> float:
    """Deslocamento negativo pequeno para tornar K - sigma*M SPD mesmo com modos de corpo rigido."""
    kd = K_p.getDiagonal().getArray(readonly=True)
    md = M_p.getDiagonal().getArray(readonly=True)
    mask = (md > 1e-30) & (kd > 0.0)
    if np.any(mask):
        med = float(np.median(kd[mask] / md[mask]))
        # 1e-7 do quociente mediano de Rayleigh diagonal, limitado em [1e-2, 1e2]
        shift = -max(1e-2, min(1e2, 1e-7 * med))
    else:
        shift = -1.0
    return float(shift)


def _solve_slepc_frequency(K_p, M_p, comm, n_modes: int, f_min: Optional[float], f_max: Optional[float],
                           n_red: int, debug: int = 0) -> Tuple[List[Tuple[float, np.ndarray]], Dict]:
    """Resolve K y = lambda M y via SLEPc GHEP + shift-invert MUMPS."""
    from petsc4py import PETSc
    from slepc4py import SLEPc

    lam_min = (2.0 * math.pi * f_min) ** 2 if (f_min is not None and f_min > 0.0) else None
    lam_max = (2.0 * math.pi * f_max) ** 2 if (f_max is not None and f_max > 0.0) else None

    use_slice = (lam_min is not None and lam_max is not None)

    def _run_eps(target: float, nev_ask: int, which, interval=None):
        eps = SLEPc.EPS().create(comm)
        eps.setOperators(K_p, M_p)
        eps.setProblemType(SLEPc.EPS.ProblemType.GHEP)
        st = eps.getST()
        st.setType(SLEPc.ST.Type.SINVERT)
        ksp = st.getKSP()
        ksp.setType(PETSc.KSP.Type.PREONLY)
        pc = ksp.getPC()
        pc.setType(PETSc.PC.Type.LU)
        pc.setFactorSolverType("mumps")

        if interval is not None:
            eps.setWhichEigenpairs(SLEPc.EPS.Which.ALL)
            eps.setInterval(interval[0], interval[1])
            # MUMPS Cholesky/inertia para spectrum slicing
            pc.setType(PETSc.PC.Type.CHOLESKY)
            pc.setFactorSolverType("mumps")
            st.setMatStructure(PETSc.Mat.Structure.SAME_NONZERO_PATTERN)
        else:
            eps.setWhichEigenpairs(which)
            eps.setTarget(target)
            nev_clamped = min(nev_ask, n_red)
            ncv = min(n_red, max(2 * nev_clamped + 10, 30))
            if nev_clamped >= n_red:
                # Sistema muito pequeno: LAPACK direto exato via SLEPc
                eps.setType(SLEPc.EPS.Type.LAPACK)
                st.setType(SLEPc.ST.Type.SHIFT)
            else:
                eps.setDimensions(nev=nev_clamped, ncv=ncv)
            eps.setTolerances(tol=1e-10, max_it=1000)

        eps.solve()
        nconv = eps.getConverged()
        its = eps.getIterationNumber()
        pairs = []
        vr = K_p.createVecRight()
        vi = K_p.createVecRight()
        mv = M_p.createVecRight()
        for idx in range(nconv):
            val = eps.getEigenpair(idx, vr, vi)
            lam = float(val.real)
            vec = vr.getArray(readonly=True).copy()
            # Re-normalizacao exata: vec^T M vec = 1.0
            M_p.mult(vr, mv)
            mnorm = float(vr.dot(mv).real)
            if mnorm > 0.0:
                vec /= math.sqrt(mnorm)
            pairs.append((lam, vec))
        vr.destroy(); vi.destroy(); mv.destroy(); eps.destroy()
        pairs.sort(key=lambda p: p[0])
        return pairs, its

    pairs: List[Tuple[float, np.ndarray]] = []
    its_total = 0

    if use_slice:
        # Tenta spectrum slicing exato; se falhar, cai para shift-invert no ponto medio
        try:
            pairs, its_total = _run_eps(0.0, n_modes, SLEPc.EPS.Which.ALL, interval=(lam_min, lam_max))
            pairs = pairs[:n_modes]
        except Exception:
            use_slice = False

    if not use_slice:
        if lam_min is not None:
            # Busca modos acima de f_min usando target levemente abaixo de lam_min
            target = max(lam_min * 0.999, lam_min - 1.0)
            nev_ask = min(n_red, max(n_modes + 8, int(n_modes * 1.5)))
            pairs_all, its_total = _run_eps(target, nev_ask, SLEPc.EPS.Which.TARGET_REAL)
            tol_low = lam_min * (1.0 - 1e-9)
            pairs = [p for p in pairs_all if p[0] >= tol_low]
            if lam_max is not None:
                tol_hi = lam_max * (1.0 + 1e-9)
                pairs = [p for p in pairs if p[0] <= tol_hi]
            pairs = pairs[:n_modes]
        else:
            shift = _choose_negative_shift(K_p, M_p)
            nev_ask = min(n_red, n_modes + 2 if n_red > n_modes + 2 else n_modes)
            pairs_all, its_total = _run_eps(shift, nev_ask, SLEPc.EPS.Which.TARGET_MAGNITUDE)
            pairs = pairs_all
            if lam_max is not None:
                tol_hi = lam_max * (1.0 + 1e-9)
                pairs = [p for p in pairs if p[0] <= tol_hi]
            pairs = pairs[:n_modes]

    if debug:
        print("SLEPc *FREQUENCY: n_red={0} converged={1} its={2}".format(n_red, len(pairs), its_total))

    return pairs, {
        "type": "slepc-krylovschur",
        "problem": "GHEP",
        "st": "sinvert",
        "pc": "lu-mumps",
        "iterations": int(its_total),
        "n_converged": len(pairs),
        "n_requested": int(n_modes),
        "n_free_dofs": int(n_red),
        "ok": True,
    }


def _write_mode_vtks(domain, V, modes_solid: List[np.ndarray], output_base: str, debug: int = 0) -> List[str]:
    """Grava VTU/PVD de cada modo ({output_base}_mode_001.pvd...) e {output_base}.pvd (modo 1)."""
    from dolfinx import fem
    from fc_fields import write_functions_vtk

    artifacts: List[str] = []
    mode_fns = []
    for k, arr in enumerate(modes_solid, start=1):
        fn = fem.Function(V)
        fn.x.array[:] = arr
        fn.name = "displacement"
        mode_base = "{0}_mode_{1:03d}".format(output_base, k)
        pvd = write_vtk_function(domain.comm, fn, mode_base, debug=debug)
        artifacts.append({"path": pvd, "field": "U", "mode": k})
        if k == 1:
            pvd_main = write_vtk_function(domain.comm, fn, output_base, debug=debug)
            artifacts.append({"path": pvd_main, "field": "U"})
        fn_multi = fem.Function(V)
        fn_multi.x.array[:] = arr
        fn_multi.name = "mode_{0:03d}".format(k)
        mode_fns.append(fn_multi)

    if mode_fns:
        pvd_all = write_functions_vtk(domain.comm, mode_fns, output_base + "_modes")
        artifacts.append({"path": pvd_all, "field": "U_modes"})
    return artifacts


def run_frequency_step(model, step, output_base: str, ctx, debug: int = 0):
    """Executa um passo *FREQUENCY (analise modal linear) compatível com CCX 2.23."""
    from dolfinx.fem.petsc import assemble_matrix

    mark_solver_started()
    stages = ctx.stages if ctx.stages is not None else ([] if mem_profile_enabled() else None)
    t0 = ctx.t0
    domain, V = ctx.domain, ctx.V

    n_modes = int(getattr(step, "frequency_n_modes", None) or 1)
    f_min = getattr(step, "frequency_f_min", None)
    f_max = getattr(step, "frequency_f_max", None)

    K_raw = assemble_matrix(ctx.a_form)
    K_raw.assemble()
    M_raw, _rho_fn, _rho_by_el = _assemble_mass_petsc(ctx, model)
    log_fc_stage("freq_assemble_KM", t0, stages)

    sys_info = _build_free_or_constrained_system(
        ctx, model, step, K_raw, M_raw, allow_unconstrained=True
    )
    log_fc_stage("freq_reduce", t0, stages)

    pairs, solver_info = _solve_slepc_frequency(
        sys_info["K_p"], sys_info["B_p"], domain.comm, n_modes, f_min, f_max,
        sys_info["n_red"], debug=debug,
    )
    log_fc_stage("freq_solve", t0, stages)

    modes_solid: List[np.ndarray] = []
    modes_info: List[Dict] = []
    freqs_hz: List[float] = []

    # Escala de referencia para detectar modos de corpo rigido (lambda ~ 0)
    max_lam = max((abs(lam) for lam, _ in pairs), default=1.0)
    rb_tol = max(1e-6, 1e-10 * max_lam)

    for k, (lam, y) in enumerate(pairs, start=1):
        lam_clean = 0.0 if (lam < 0.0 and abs(lam) <= rb_tol) else lam
        omega = math.sqrt(max(0.0, lam_clean))
        freq = omega / (2.0 * math.pi)
        if sys_info["constrained"]:
            u_ext = sys_info["T"] @ y
            u_sol = np.asarray(u_ext[:sys_info["n_solid"]], dtype=np.float64)
        else:
            u_sol = np.zeros(sys_info["n_solid"], dtype=np.float64)
            u_sol[sys_info["free"]] = y
        modes_solid.append(u_sol)
        freqs_hz.append(freq)
        u_max_k = float(np.max(np.linalg.norm(u_sol.reshape(-1, 3), axis=1))) if u_sol.size else 0.0
        modes_info.append({
            "mode": k,
            "eigenvalue": float(lam_clean),
            "omega_rad_s": float(omega),
            "frequency_hz": float(freq),
            "rigid_body": bool(abs(lam_clean) <= rb_tol),
            "u_max": u_max_k,
        })

    mass_stats = _compute_participation_and_mass(ctx, M_raw, modes_solid, sys_info)
    artifacts = _write_mode_vtks(domain, V, modes_solid, output_base, debug=debug)
    log_fc_stage("freq_post", t0, stages)

    try:
        sys_info["K_p"].destroy()
        sys_info["B_p"].destroy()
        K_raw.destroy()
        M_raw.destroy()
    except Exception:
        pass

    extra = {
        "analysis": "frequency",
        "honored": ["U"],
        "artifacts": artifacts,
        "solver_info": solver_info,
        "modes": modes_info,
        "frequencies_hz": freqs_hz,
        "u_max": modes_info[0]["u_max"] if modes_info else 0.0,
        "total_mass": mass_stats["total_mass"],
        "center_of_mass": mass_stats["center_of_mass"],
        "participation_factors": mass_stats["participation_factors"],
        "effective_modal_mass": mass_stats["effective_modal_mass"],
        "effective_modal_mass_totals": mass_stats["effective_modal_mass_totals"],
        "total_effective_mass": mass_stats["total_effective_mass"],
        "mass_fraction": mass_stats["mass_fraction"],
        "constraints_summary": sys_info["constraints_summary"],
    }
    return modes_solid, extra


def _solve_buckle_preload(ctx, model, step, solver: str, rtol: float, debug: int):
    """Resolve a pre-carga estatica linear K_0 u_0 = f para o passo *BUCKLE."""
    from dolfinx import fem
    from dolfinx.fem.petsc import assemble_matrix, assemble_vector, apply_lifting, set_bc
    from petsc4py import PETSc
    from fc_constraints import (
        _assemble_springs,
        _build_node_maps,
        _collect_constraint_rows,
        _solve_reduced_petsc,
        build_transformation,
        has_linear_constraints,
    )
    from fc_solver import solve_linear
    from run_from_inp import apply_cloads, collect_constrained_dofs

    V = ctx.V
    uh = fem.Function(V)

    if has_linear_constraints(model, step):
        n_sol, n_ext, solid_map, aux_nodes, aux_map, rb_auto_nodes, dof_of, coords_of = _build_node_maps(
            ctx, model, step
        )
        A_sol = assemble_matrix(ctx.a_form, bcs=[])
        A_sol.assemble()
        K_sol_ext = _petsc_to_csr(A_sol, n_ext=n_ext)
        A_sol.destroy()
        K_sp, spring1_ground, _s2, _nsp = _assemble_springs(model, n_ext, dof_of, coords_of)
        K_ext = (K_sol_ext + K_sp).tocsr()

        b_sol = assemble_vector(ctx.L_compiled)
        solid_loads = [cl for cl in step.loads if cl.node in solid_map]
        aux_loads = [cl for cl in step.loads if cl.node not in solid_map]

        class _StepView:
            pass
        sv = _StepView()
        sv.loads = solid_loads
        apply_cloads(V, b_sol, model, sv, True)

        if getattr(step, "body_loads", None):
            from fc_body import apply_body_loads
            dens = getattr(model, "density_resolution", None) or {}
            apply_body_loads(ctx, b_sol, model, step, dens.get("rho_by_element", {}))
        if step.dloads:
            from fc_pressure import apply_pressure_loads
            apply_pressure_loads(ctx, b_sol, model, step)

        f_ext = np.zeros(n_ext, dtype=np.float64)
        f_ext[:n_sol] = b_sol.getArray(readonly=True)
        b_sol.destroy()
        for cl in aux_loads:
            f_ext[dof_of(cl.node, cl.dof)] += cl.value

        eq_rows, _rot = _collect_constraint_rows(model, step, rb_auto_nodes, dof_of, coords_of)
        boundary = step.boundary if step.boundary is not None else model.boundary
        dirichlet = {dof_of(bc.node, bc.dof): float(bc.value) for bc in boundary}
        if not dirichlet and not spring1_ground:
            raise RuntimeError("Recusado: *BUCKLE sem *BOUNDARY nem mola aterrada.")
        equation_info = [
            (int(eq.line), int(eq.terms[0][0]), int(eq.terms[0][1]))
            for eq in getattr(step, "equations", [])
        ]
        T, u_0, _ind = build_transformation(n_ext, eq_rows, dirichlet, equation_info=equation_info)
        K_red = (T.T @ K_ext @ T).tocsr()
        f_red = T.T @ (f_ext - K_ext @ u_0)
        u_ind, sinfo = _solve_reduced_petsc(K_red, f_red, "lu", rtol, debug)
        u_ext = u_0 + T @ u_ind
        uh.x.array[:] = u_ext[:n_sol]
        return uh, sinfo

    boundary = step.boundary if step.boundary is not None else model.boundary
    bcs, constrained_rows = collect_constrained_dofs(V, model, True, boundary=boundary)
    if not constrained_rows:
        raise RuntimeError(
            "Recusado: *BUCKLE sem DOFs prescritos (*BOUNDARY)."
        )
    A = assemble_matrix(ctx.a_form, bcs=bcs)
    A.assemble()
    b = assemble_vector(ctx.L_compiled)
    apply_cloads(V, b, model, step, True)
    if getattr(step, "body_loads", None):
        from fc_body import apply_body_loads
        dens = getattr(model, "density_resolution", None) or {}
        apply_body_loads(ctx, b, model, step, dens.get("rho_by_element", {}))
    if step.dloads:
        from fc_pressure import apply_pressure_loads
        apply_pressure_loads(ctx, b, model, step)

    apply_lifting(b, [ctx.a_form], [bcs])
    b.ghostUpdate(addv=PETSc.InsertMode.ADD, mode=PETSc.ScatterMode.REVERSE)
    set_bc(b, bcs)
    sinfo = solve_linear(A, b, uh, V, solver="lu", rtol=rtol, debug=debug)
    try:
        A.destroy()
        b.destroy()
    except Exception:
        pass
    return uh, sinfo


def _buckle_failure(message, solver_label, used_ghiep, attempts, n_modes, n_red, preload_info,
                    negative=None, iterations=None):
    info = {
        "type": "slepc-krylovschur",
        "problem": solver_label,
        "fallback_used": bool(used_ghiep),
        "solver_attempts": attempts,
        "st": "sinvert" if used_ghiep else "shift",
        "pc": "lu-mumps",
        "n_converged": 0,
        "n_requested": int(n_modes),
        "n_free_dofs": int(n_red),
        "preload_solver": preload_info,
        "ok": False,
    }
    if iterations is not None:
        info["iterations"] = int(iterations)
    return BuckleSolverError(message, info, negative)


def run_buckle_step(model, step, output_base: str, ctx, solver: str = "lu",
                    rtol: float = 1e-10, debug: int = 0):
    """Executa um passo *BUCKLE (flambagem linear) compativel com CCX 2.23."""
    import ufl
    from dolfinx import fem
    from dolfinx.fem.petsc import assemble_matrix
    from petsc4py import PETSc
    from slepc4py import SLEPc

    mark_solver_started()
    stages = ctx.stages if ctx.stages is not None else ([] if mem_profile_enabled() else None)
    t0 = ctx.t0
    domain, V = ctx.domain, ctx.V
    u, v = ufl.TrialFunction(V), ufl.TestFunction(V)

    n_modes = int(getattr(step, "buckle_n_modes", None) or 1)
    acc = getattr(step, "buckle_accuracy", None)
    tol = min(1e-10, float(acc) * 1e-4) if (acc is not None and acc > 0.0) else 1e-10

    # 1) Pre-carga estatica linear
    uh_pre, preload_info = _solve_buckle_preload(ctx, model, step, solver=solver, rtol=rtol, debug=debug)
    preload_u_max = float(np.max(np.linalg.norm(uh_pre.x.array.reshape(-1, 3), axis=1))) if uh_pre.x.array.size else 0.0
    if preload_u_max <= 1e-30:
        raise FCProfileError("Passo *BUCKLE com deslocamento de pre-carga nulo; nao ha tensao inicial para flambagem.")
    log_fc_stage("buckle_preload", t0, stages)

    # 2) Matriz de rigidez elastica K_0 e matriz geometrica -K_g
    sigma0 = ctx.sigma(uh_pre)
    kg_form = fem.form(ufl.inner(ufl.dot(ufl.grad(u), sigma0), ufl.grad(v)) * ctx.dx)
    K_raw = assemble_matrix(ctx.a_form)
    K_raw.assemble()
    B_raw = assemble_matrix(kg_form)
    B_raw.assemble()
    B_raw.scale(-1.0)
    log_fc_stage("buckle_assemble_KKg", t0, stages)

    sys_info = _build_free_or_constrained_system(
        ctx, model, step, K_raw, B_raw, allow_unconstrained=False
    )
    n_red = sys_info["n_red"]

    # 3) Problema generalizado SPD: (-K_g) y = mu K_0 y, com mu = 1 / lambda.
    # K_0 e SPD -> GHEP puro; maiores |mu| = menores |lambda| (identico ao arpackbu.c do CCX).
    eps = SLEPc.EPS().create(domain.comm)
    eps.setOperators(sys_info["B_p"], sys_info["K_p"])
    eps.setProblemType(SLEPc.EPS.ProblemType.GHEP)
    eps.setWhichEigenpairs(SLEPc.EPS.Which.LARGEST_MAGNITUDE)
    st = eps.getST()
    st.setType(SLEPc.ST.Type.SHIFT)
    ksp = st.getKSP()
    ksp.setType(PETSc.KSP.Type.PREONLY)
    pc = ksp.getPC()
    pc.setType(PETSc.PC.Type.LU)
    pc.setFactorSolverType("mumps")

    nev_clamped = min(n_modes, n_red)
    ncv = min(n_red, max(2 * nev_clamped + 12, 32))
    if nev_clamped >= n_red:
        eps.setType(SLEPc.EPS.Type.LAPACK)
    else:
        eps.setDimensions(nev=nev_clamped, ncv=ncv)
    eps.setTolerances(tol=tol, max_it=1000)
    # Tentativas do eigensolver (no maximo 4). A troca e o resultado de cada uma vao para o log
    # e para o manifesto (solver_info.problem = solver efetivamente usado).
    attempts: List[Dict] = []

    def _ghiep(target: float):
        e = SLEPc.EPS().create(domain.comm)
        e.setOperators(sys_info["K_p"], sys_info["B_p"])
        e.setProblemType(SLEPc.EPS.ProblemType.GHIEP)
        e.setWhichEigenpairs(SLEPc.EPS.Which.TARGET_MAGNITUDE)
        e.setTarget(target)
        st_ = e.getST()
        st_.setType(SLEPc.ST.Type.SINVERT)
        ksp_ = st_.getKSP()
        ksp_.setType(PETSc.KSP.Type.PREONLY)
        pc_ = ksp_.getPC()
        pc_.setType(PETSc.PC.Type.LU)
        pc_.setFactorSolverType("mumps")
        if nev_clamped >= n_red:
            e.setType(SLEPc.EPS.Type.LAPACK)
        else:
            e.setDimensions(nev=nev_clamped, ncv=ncv)
        e.setTolerances(tol=tol, max_it=1000)
        return e

    def _try(e, label: str, ghiep: bool):
        rec = {"solver": label, "ghiep": ghiep}
        try:
            e.solve()
            rec["n_converged"] = int(e.getConverged())
            rec["reason"] = int(e.getConvergedReason())
        except Exception as exc:  # ex.: K_0 semi-definida (modo de ampulheta) -> fatoracao falha
            rec["n_converged"] = 0
            rec["error"] = "{0}: {1}".format(type(exc).__name__, exc)
        attempts.append(rec)
        return rec

    used_ghiep = False
    solver_label = "GHEP-buckle"
    rec = _try(eps, "GHEP-buckle (ST=SHIFT, mu=1/lambda)", False)
    if rec["n_converged"] < 1:
        try:
            eps.destroy()
        except Exception:
            pass
        print("[F5 *BUCKLE] GHEP nao convergiu ({0}); fallback para GHIEP+SINVERT.".format(
            rec.get("error", "convergiu {0}, razao {1}".format(rec["n_converged"], rec.get("reason")))))
        for tgt, label in [(0.0, "GHIEP-buckle (ST=SINVERT, alvo 0)")]:
            used_ghiep = True
            eps = _ghiep(tgt)
            rec = _try(eps, label, True)
            solver_label = label
            print("[F5 *BUCKLE] tentativa {0}: convergiu {1}{2}".format(
                label, rec["n_converged"],
                ", erro " + rec["error"] if "error" in rec else ", razao {0}".format(rec.get("reason"))))
            if rec["n_converged"] >= 1:
                break
    if rec["n_converged"] < 1:
        try:
            eps.destroy()
        except Exception:
            pass
        detail = "; ".join("{0}: {1}".format(a_["solver"], a_.get("error", "convergiu {0}, razao {1}".format(
            a_["n_converged"], a_.get("reason")))) for a_ in attempts)
        raise _buckle_failure(
            "Passo *BUCKLE: nenhum fator de flambagem convergiu em {0} tentativa(s) do eigensolver [{1}]. "
            "Resultado recusado (D1); nenhum fator seria gravado.".format(len(attempts), detail),
            solver_label, used_ghiep, attempts, n_modes, n_red, preload_info)
    nconv = eps.getConverged()
    its = eps.getIterationNumber()
    log_fc_stage("buckle_solve", t0, stages)

    raw_pairs = []
    vr = sys_info["K_p"].createVecRight()
    vi = sys_info["K_p"].createVecRight()
    for idx in range(nconv):
        val = float(eps.getEigenpair(idx, vr, vi).real)
        if used_ghiep:
            lam = val
        else:
            if abs(val) <= 1e-30:
                continue
            lam = 1.0 / val
        vec = vr.getArray(readonly=True).copy()
        raw_pairs.append((lam, vec))
    vr.destroy(); vi.destroy(); eps.destroy()

    # Somente fatores positivos (carga no sentido aplicado) sao modos numerados.
    # Fatores negativos correspondem a carga invertida e ficam em campo separado.
    positive = sorted((p for p in raw_pairs if p[0] > 0.0 and math.isfinite(p[0])),
                      key=lambda p: p[0])[:n_modes]
    negative_all = sorted((float(p[0]) for p in raw_pairs if p[0] < 0.0 and math.isfinite(p[0])),
                          reverse=True)
    # O SLEPc pode convergir pares extras. Registra os negativos relevantes:
    # aqueles ate o maior fator positivo selecionado (em modulo), ou todos se
    # nao houver fatores positivos suficientes.
    if len(positive) == n_modes:
        negative_factors = [lam for lam in negative_all if -lam <= positive[-1][0]]
    else:
        negative_factors = negative_all
    buckle_warnings = []
    if negative_factors:
        warning = (
            "AVISO [F5 *BUCKLE]: fatores de flambagem negativos {0} (carga invertida) "
            "gravados em negative_buckling_factors; somente os fatores positivos sao numerados como modos."
            .format(json.dumps(negative_factors))
        )
        print(warning)
        buckle_warnings.append(warning)
    if not positive:
        raise _buckle_failure(
            "Passo *BUCKLE: nenhum fator de flambagem positivo convergiu. "
            "Fatores negativos encontrados: {0}. Resultado recusado (D1).".format(json.dumps(negative_factors)),
            solver_label, used_ghiep, attempts, n_modes, n_red, preload_info,
            negative=negative_factors, iterations=its)
    if len(positive) < min(n_modes, n_red) and negative_factors:
        warning = (
            "AVISO [F5 *BUCKLE]: somente {0} fator(es) positivo(s) convergido(s) de {1} modo(s) pedido(s)."
            .format(len(positive), n_modes)
        )
        print(warning)
        buckle_warnings.append(warning)
    raw_pairs = positive

    modes_solid: List[np.ndarray] = []
    modes_info: List[Dict] = []
    factors: List[float] = []

    for k, (lam, y) in enumerate(raw_pairs, start=1):
        if sys_info["constrained"]:
            u_ext = sys_info["T"] @ y
            u_sol = np.asarray(u_ext[:sys_info["n_solid"]], dtype=np.float64)
        else:
            u_sol = np.zeros(sys_info["n_solid"], dtype=np.float64)
            u_sol[sys_info["free"]] = y
        # Normalizacao CCX: max(|u_i|) = 1.0
        max_comp = float(np.max(np.abs(u_sol))) if u_sol.size else 0.0
        if max_comp > 0.0:
            u_sol = u_sol / max_comp
        modes_solid.append(u_sol)
        factors.append(float(lam))
        u_max_k = float(np.max(np.linalg.norm(u_sol.reshape(-1, 3), axis=1))) if u_sol.size else 0.0
        modes_info.append({
            "mode": k,
            "buckling_factor": float(lam),
            "u_max": u_max_k,
        })

    artifacts = _write_mode_vtks(domain, V, modes_solid, output_base, debug=debug)
    log_fc_stage("buckle_post", t0, stages)

    try:
        sys_info["K_p"].destroy()
        sys_info["B_p"].destroy()
        K_raw.destroy()
        B_raw.destroy()
    except Exception:
        pass

    solver_info = {
        "type": "slepc-krylovschur",
        "problem": solver_label,
        "fallback_used": bool(used_ghiep),
        "solver_attempts": attempts,
        "st": "sinvert" if used_ghiep else "shift",
        "pc": "lu-mumps",
        "iterations": int(its),
        "n_converged": len(modes_info),
        "n_requested": int(n_modes),
        "n_free_dofs": int(n_red),
        "preload_solver": preload_info,
        "ok": True,
    }
    extra = {
        "analysis": "buckle",
        "honored": ["U"],
        "artifacts": artifacts,
        "solver_info": solver_info,
        "modes": modes_info,
        "buckling_factors": factors,
        "negative_buckling_factors": negative_factors,
        "buckle_warnings": buckle_warnings,
        "preload_u_max": preload_u_max,
        "u_max": modes_info[0]["u_max"] if modes_info else 0.0,
        "constraints_summary": sys_info["constraints_summary"],
    }
    return modes_solid, extra
