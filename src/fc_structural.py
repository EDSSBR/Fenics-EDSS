"""Driver unificado de cascas e vigas nativas (Fase 10, D4).

Integra fc_shells.py e fc_beams.py com o pipeline do Fenics-EDSS:
- Montagem global esparsa (6 DOFs/nó: ux, uy, uz, rx, ry, rz)
- Condições de contorno (*BOUNDARY DOFs 1..6), cargas (*CLOAD DOFs 1..6, *DLOAD P/P1/P2/GRAV)
- *NORMAL em cascas e orientação de seção em vigas
- Procedimentos: *STATIC (linear), *FREQUENCY (modal) e *BUCKLE (flambagem linear)
- Saídas: VTU nativo (U, UR, tensões topo/base/média em cascas; U, UR, N/V/M em vigas),
  CSV nodal/elementar e manifesto compatível com job_io.
"""

from __future__ import annotations

import csv
import math
import os
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import eigsh, spsolve

from fc_beams import beam_element_forces_and_kg, beam_element_matrices, beam_section_props
from fc_profile import FCProfileError
from fc_shells import shell_element_matrices, shell_element_stresses_and_kg
from inp_capabilities import BEAM_ELEMENTS, SHELL_ELEMENTS, STRUCTURAL_ELEMENTS
from job_io import mark_solver_started


def is_structural_model(model) -> bool:
    types = {el.type.upper() for el in model.elements.values()}
    return bool(types) and all(t in STRUCTURAL_ELEMENTS for t in types)


def _section_maps(model):
    """Mapeia eid -> (ShellSection|BeamSection, Material)."""
    mat_by_name = {k.upper(): v for k, v in model.materials.items()}
    elset_by_name = {k.upper(): v for k, v in model.elsets.items()}
    sh_map: Dict[int, Tuple[object, object]] = {}
    bm_map: Dict[int, Tuple[object, object]] = {}

    for sh in getattr(model, "shell_sections", []):
        mat = mat_by_name.get(sh.material.upper())
        for eid in elset_by_name.get(sh.elset.upper(), []):
            sh_map.setdefault(int(eid), (sh, mat))

    for bm in getattr(model, "beam_sections", []):
        mat = mat_by_name.get(bm.material.upper())
        for eid in elset_by_name.get(bm.elset.upper(), []):
            bm_map.setdefault(int(eid), (bm, mat))

    return sh_map, bm_map


def _normal_lookup(model):
    """Retorna (by_elem_node, by_node) para *NORMAL."""
    by_en: Dict[Tuple[int, int], np.ndarray] = {}
    by_n: Dict[int, np.ndarray] = {}
    for nn in getattr(model, "normals", []):
        vec = np.array([nn.nx, nn.ny, nn.nz], dtype=float)
        nrm = float(np.linalg.norm(vec))
        if nrm > 1e-14:
            vec = vec / nrm
            if nn.elem_id is not None:
                by_en[(int(nn.elem_id), int(nn.node_id))] = vec
            else:
                by_n[int(nn.node_id)] = vec
    return by_en, by_n


def _element_ref_normal(eid: int, enodes: List[int], by_en, by_n) -> Optional[np.ndarray]:
    vecs = []
    for nid in enodes:
        if (eid, nid) in by_en:
            vecs.append(by_en[(eid, nid)])
        elif nid in by_n:
            vecs.append(by_n[nid])
    if not vecs:
        return None
    avg = np.mean(vecs, axis=0)
    nrm = float(np.linalg.norm(avg))
    return avg / nrm if nrm > 1e-14 else None


def _dload_maps(model, step) -> Tuple[Dict[int, Dict[str, float]], Optional[np.ndarray]]:
    """Mapeia eid -> {'P': ..., 'P1': ..., 'P2': ...} e vetor gravidade global (ou None)."""
    elset_by_name = {k.upper(): v for k, v in model.elsets.items()}
    el_loads: Dict[int, Dict[str, float]] = {}
    for dl in getattr(step, "dloads", []):
        face = dl.face.upper()
        val = float(dl.value)
        ref = str(dl.elset).strip()
        if ref.lstrip("-").isdigit():
            eids = [int(ref)]
        else:
            eids = elset_by_name.get(ref.upper(), [])
        for eid in eids:
            d = el_loads.setdefault(int(eid), {})
            d[face] = d.get(face, 0.0) + val

    grav = None
    for bl in getattr(step, "body_loads", []):
        if bl.kind.upper() == "GRAV":
            gvec = float(bl.magnitude) * np.array(bl.direction, dtype=float)
            grav = gvec if grav is None else (grav + gvec)
    return el_loads, grav


def _build_node_index(model) -> Tuple[List[int], Dict[int, int], np.ndarray]:
    nids = sorted(model.nodes.keys())
    nid_to_idx = {nid: idx for idx, nid in enumerate(nids)}
    coords = np.array([[model.nodes[nid].x, model.nodes[nid].y, model.nodes[nid].z] for nid in nids], dtype=float)
    return nids, nid_to_idx, coords


def _assemble_system(model, step, need_mass: bool = False):
    """Monta K, M (opcional) e F globais (6 DOFs/nó)."""
    nids, nid_to_idx, all_coords = _build_node_index(model)
    n_nodes = len(nids)
    ndof = 6 * n_nodes

    sh_map, bm_map = _section_maps(model)
    by_en, by_n = _normal_lookup(model)
    el_loads, grav = _dload_maps(model, step)

    rows_k: List[int] = []
    cols_k: List[int] = []
    vals_k: List[float] = []
    rows_m: List[int] = []
    cols_m: List[int] = []
    vals_m: List[float] = []
    F = np.zeros(ndof, dtype=float)

    elem_meta = []
    total_mass = 0.0

    for eid in sorted(model.elements.keys()):
        el = model.elements[eid]
        et = el.type.upper()
        enodes = [int(n) for n in el.nodes]
        eidx = [nid_to_idx[n] for n in enodes]
        ecoords = all_coords[eidx]
        dofs = []
        for idx in eidx:
            base = 6 * idx
            dofs.extend([base, base + 1, base + 2, base + 3, base + 4, base + 5])

        if et in SHELL_ELEMENTS:
            if eid not in sh_map:
                raise FCProfileError(f"Elemento de casca {eid} ({et}) sem *SHELL SECTION associada.")
            sh, mat = sh_map[eid]
            E, nu = float(mat.E), float(mat.nu)
            t = float(sh.thickness)
            rho = float(getattr(mat, "density", 0.0) or 0.0)
            ld = el_loads.get(eid, {})
            # P (ou P1) = pressão positiva na direção +normal; P2 = face oposta (-normal)
            pressure = ld.get("P", 0.0) + ld.get("P1", 0.0) - ld.get("P2", 0.0)
            ref_n = _element_ref_normal(eid, enodes, by_en, by_n)
            Ke, Me, Fe, _Q = shell_element_matrices(
                et, ecoords, E, nu, t,
                rho=(rho if (need_mass or grav is not None) else 0.0),
                pressure=pressure, grav=grav, ref_normal=ref_n,
            )
            elem_meta.append(("shell", eid, et, enodes, eidx, dofs, E, nu, t, ref_n, None, None))
            if need_mass and rho > 0.0:
                # soma das massas translacionais em x (DOFs 0, 6, 12, ...)
                total_mass += float(Me[0::6, 0::6].sum())
        elif et in BEAM_ELEMENTS:
            if eid not in bm_map:
                raise FCProfileError(f"Elemento de viga {eid} ({et}) sem *BEAM SECTION associada.")
            bm, mat = bm_map[eid]
            E, nu = float(mat.E), float(mat.nu)
            rho = float(getattr(mat, "density", 0.0) or 0.0)
            props = beam_section_props(bm.section, bm.dims, nu)
            ld = el_loads.get(eid, {})
            p1 = ld.get("P1", 0.0)
            p2 = ld.get("P2", 0.0)
            ref_n = _element_ref_normal(eid, enodes, by_en, by_n)
            nhint = tuple(ref_n) if ref_n is not None else bm.normal
            Ke, Me, Fe, _Q, L_e = beam_element_matrices(
                et, ecoords, E, nu, props,
                rho=(rho if (need_mass or grav is not None) else 0.0),
                p1=p1, p2=p2, grav=grav, normal_hint=nhint,
            )
            elem_meta.append(("beam", eid, et, enodes, eidx, dofs, E, nu, props, nhint, L_e, None))
            if need_mass and rho > 0.0:
                total_mass += rho * props["A"] * L_e
        else:
            raise FCProfileError(f"Elemento {eid} ({et}) não é casca nem viga.")

        nd = len(dofs)
        dofs_arr = np.array(dofs, dtype=np.int32)
        rr = np.repeat(dofs_arr, nd)
        cc = np.tile(dofs_arr, nd)
        rows_k.extend(rr.tolist())
        cols_k.extend(cc.tolist())
        vals_k.extend(Ke.ravel().tolist())
        if need_mass:
            rows_m.extend(rr.tolist())
            cols_m.extend(cc.tolist())
            vals_m.extend(Me.ravel().tolist())
        F[dofs_arr] += Fe

    # Cargas concentradas (*CLOAD, DOFs 1..6)
    for cl in getattr(step, "loads", []):
        if cl.node in nid_to_idx and 1 <= cl.dof <= 6:
            F[6 * nid_to_idx[cl.node] + (cl.dof - 1)] += float(cl.value)

    K = sparse.coo_matrix((vals_k, (rows_k, cols_k)), shape=(ndof, ndof)).tocsc()
    M = sparse.coo_matrix((vals_m, (rows_m, cols_m)), shape=(ndof, ndof)).tocsc() if need_mass else None
    return nids, nid_to_idx, all_coords, K, M, F, elem_meta, total_mass


def _constrained_dofs(step, nid_to_idx: Dict[int, int]) -> Dict[int, float]:
    bc_map: Dict[int, float] = {}
    for bc in getattr(step, "boundary", []):
        if bc.node in nid_to_idx and 1 <= bc.dof <= 6:
            gdof = 6 * nid_to_idx[bc.node] + (bc.dof - 1)
            bc_map[gdof] = float(bc.value)
    return bc_map


def _solve_partitioned(K: sparse.csc_matrix, F: np.ndarray, bc_map: Dict[int, float]) -> np.ndarray:
    ndof = K.shape[0]
    u = np.zeros(ndof, dtype=float)
    if not bc_map:
        raise FCProfileError("Modelo estrutural sem condições de contorno (*BOUNDARY) para análise estática.")
    fixed = np.array(sorted(bc_map.keys()), dtype=np.int32)
    u_fixed = np.array([bc_map[d] for d in fixed], dtype=float)
    u[fixed] = u_fixed

    mask = np.ones(ndof, dtype=bool)
    mask[fixed] = False
    free = np.nonzero(mask)[0]
    if len(free) == 0:
        return u

    K_ff = K[free, :][:, free].tocsc()
    rhs = F[free] - K[free, :][:, fixed].dot(u_fixed)
    u_free = spsolve(K_ff, rhs)
    if not np.all(np.isfinite(u_free)):
        raise FCProfileError("Sistema estrutural singular ou mal condicionado (verifique apoios/DOFs de rotação).")
    u[free] = u_free
    return u


def _write_vtu_structural(
    vtu_path: str, coords: np.ndarray, elem_meta, point_data: Dict[str, np.ndarray],
    cell_data: Dict[str, np.ndarray],
) -> None:
    """Grava VTU XML ASCII padrão para malhas de cascas e vigas (compatível com ParaView/FemEDSS)."""
    vtk_types = {
        "S3": 5, "S4": 9, "S4R": 9, "S6": 22, "S8": 23, "S8R": 23,
        "B31": 3, "B32": 21, "B32R": 21,
    }
    n_pts = coords.shape[0]
    n_cells = len(elem_meta)
    conn: List[int] = []
    offsets: List[int] = []
    types: List[int] = []
    acc = 0
    for meta in elem_meta:
        et = meta[2]
        eidx = list(meta[4])
        # Ordem VTK para B32/B32R (VTK_QUADRATIC_EDGE=21): extremos primeiro, meio por último!
        # No CCX: [0=inicio, 1=meio, 2=fim] -> VTK: [0, 2, 1]
        if et in ("B32", "B32R") and len(eidx) == 3:
            eidx = [eidx[0], eidx[2], eidx[1]]
        conn.extend(eidx)
        acc += len(eidx)
        offsets.append(acc)
        types.append(vtk_types[et])

    def _fmt_arr(arr: np.ndarray) -> str:
        flat = np.asarray(arr, dtype=float).ravel()
        return " ".join(f"{v:.12g}" for v in flat)

    lines = [
        '<?xml version="1.0"?>',
        '<VTKFile type="UnstructuredGrid" version="0.1" byte_order="LittleEndian">',
        '  <UnstructuredGrid>',
        f'    <Piece NumberOfPoints="{n_pts}" NumberOfCells="{n_cells}">',
        '      <Points>',
        '        <DataArray type="Float64" NumberOfComponents="3" format="ascii">',
        '          ' + _fmt_arr(coords),
        '        </DataArray>',
        '      </Points>',
        '      <Cells>',
        '        <DataArray type="Int32" Name="connectivity" format="ascii">',
        '          ' + " ".join(str(i) for i in conn),
        '        </DataArray>',
        '        <DataArray type="Int32" Name="offsets" format="ascii">',
        '          ' + " ".join(str(i) for i in offsets),
        '        </DataArray>',
        '        <DataArray type="UInt8" Name="types" format="ascii">',
        '          ' + " ".join(str(i) for i in types),
        '        </DataArray>',
        '      </Cells>',
    ]
    if point_data:
        lines.append('      <PointData>')
        for name, arr in point_data.items():
            nc = arr.shape[1] if arr.ndim > 1 else 1
            lines.append(f'        <DataArray type="Float64" Name="{name}" NumberOfComponents="{nc}" format="ascii">')
            lines.append('          ' + _fmt_arr(arr))
            lines.append('        </DataArray>')
        lines.append('      </PointData>')
    if cell_data:
        lines.append('      <CellData>')
        for name, arr in cell_data.items():
            nc = arr.shape[1] if arr.ndim > 1 else 1
            lines.append(f'        <DataArray type="Float64" Name="{name}" NumberOfComponents="{nc}" format="ascii">')
            lines.append('          ' + _fmt_arr(arr))
            lines.append('        </DataArray>')
        lines.append('      </CellData>')
    lines.extend([
        '    </Piece>',
        '  </UnstructuredGrid>',
        '</VTKFile>',
    ])
    with open(vtu_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def run_structural_static_step(model, step, output_base: str, debug: int = 0):
    """Resolve passo *STATIC linear para cascas ou vigas nativas."""
    mark_solver_started()
    nids, nid_to_idx, coords, K, _M, F, elem_meta, _ = _assemble_system(model, step, need_mass=False)
    bc_map = _constrained_dofs(step, nid_to_idx)
    u = _solve_partitioned(K, F, bc_map)

    # Reações: R = K u - F (somente nos DOFs prescritos)
    R_full = K.dot(u) - F
    R_bc = np.zeros_like(R_full)
    for gdof in bc_map:
        R_bc[gdof] = R_full[gdof]

    u_mat = u.reshape((-1, 6))
    U_trans = u_mat[:, :3]
    UR_rot = u_mat[:, 3:6]
    RF_trans = R_bc.reshape((-1, 6))[:, :3]
    RM_rot = R_bc.reshape((-1, 6))[:, 3:6]
    F_app = F.reshape((-1, 6))[:, :3]

    u_mag = np.linalg.norm(U_trans, axis=1)
    u_max = float(np.max(u_mag)) if len(u_mag) else 0.0

    # Pós-processamento elementar
    kind = elem_meta[0][0]
    cell_data: Dict[str, np.ndarray] = {}
    elem_rows = []
    if kind == "shell":
        s_top, s_bot, s_mid = [], [], []
        vm_top, vm_bot, vm_mid = [], [], []
        for meta in elem_meta:
            _, eid, et, _, _, dofs, E, nu, t, ref_n, _, _ = meta
            ecoords = coords[meta[4]]
            res = shell_element_stresses_and_kg(et, ecoords, u[dofs], E, nu, t, ref_normal=ref_n, need_kg=False)
            s_top.append(res["S_top"])
            s_bot.append(res["S_bot"])
            s_mid.append(res["S_mid"])
            vm_top.append(res["VM_top"][0])
            vm_bot.append(res["VM_bot"][0])
            vm_mid.append(res["VM_mid"][0])
            elem_rows.append((eid, res["VM_top"][0], res["VM_bot"][0], res["S_top"], res["S_bot"]))
        cell_data["S_top"] = np.array(s_top)
        cell_data["S_bot"] = np.array(s_bot)
        cell_data["S_mid"] = np.array(s_mid)
        cell_data["von_Mises_top"] = np.array(vm_top)
        cell_data["von_Mises_bot"] = np.array(vm_bot)
        cell_data["von_Mises"] = np.maximum(np.array(vm_top), np.array(vm_bot))
    else:
        N_l, V1_l, V2_l, Mx_l, M1_l, M2_l = [], [], [], [], [], []
        for meta in elem_meta:
            _, eid, et, _, _, dofs, E, nu, props, nhint, _, _ = meta
            ecoords = coords[meta[4]]
            res = beam_element_forces_and_kg(et, ecoords, u[dofs], E, nu, props, normal_hint=nhint, need_kg=False)
            N_l.append(res["N"][0])
            V1_l.append(res["V1"][0])
            V2_l.append(res["V2"][0])
            Mx_l.append(res["Mx"][0])
            M1_l.append(res["M1"][0])
            M2_l.append(res["M2"][0])
            elem_rows.append((eid, res["N"][0], res["V1"][0], res["V2"][0], res["Mx"][0], res["M1"][0], res["M2"][0]))
        cell_data["N"] = np.array(N_l)
        cell_data["V1"] = np.array(V1_l)
        cell_data["V2"] = np.array(V2_l)
        cell_data["Mx"] = np.array(Mx_l)
        cell_data["M1"] = np.array(M1_l)
        cell_data["M2"] = np.array(M2_l)

    vtu_path = f"{output_base}_structural.vtu"
    _write_vtu_structural(
        vtu_path, coords, elem_meta,
        point_data={"U": U_trans, "UR": UR_rot, "RF": RF_trans, "RM": RM_rot},
        cell_data=cell_data,
    )

    nodal_csv = f"{output_base}_nodal.csv"
    with open(nodal_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["node_id", "ux", "uy", "uz", "rx", "ry", "rz", "rfx", "rfy", "rfz", "rmx", "rmy", "rmz"])
        for i, nid in enumerate(nids):
            w.writerow([
                nid,
                U_trans[i, 0], U_trans[i, 1], U_trans[i, 2],
                UR_rot[i, 0], UR_rot[i, 1], UR_rot[i, 2],
                RF_trans[i, 0], RF_trans[i, 1], RF_trans[i, 2],
                RM_rot[i, 0], RM_rot[i, 1], RM_rot[i, 2],
            ])

    elem_csv = f"{output_base}_elements.csv"
    with open(elem_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if kind == "shell":
            w.writerow(["elem_id", "vm_top", "vm_bot", "sxx_top", "syy_top", "szz_top", "sxy_top", "syz_top", "sxz_top",
                        "sxx_bot", "syy_bot", "szz_bot", "sxy_bot", "syz_bot", "sxz_bot"])
            for eid, vt, vb, st, sb in elem_rows:
                w.writerow([eid, vt, vb, *st.tolist(), *sb.tolist()])
        else:
            w.writerow(["elem_id", "N", "V1", "V2", "Mx", "M1", "M2"])
            for row in elem_rows:
                w.writerow(list(row))

    extra = {
        "analysis": "static",
        "u_max": u_max,
        "honored": ["U", "S", "E", "RF", "PRINCIPAL", "VON_MISES"],
        "reactions": {
            "totals": RF_trans.sum(axis=0).tolist(),
            "applied_totals": F_app.sum(axis=0).tolist(),
            "moment_totals": RM_rot.sum(axis=0).tolist(),
        },
        "solver_info": {
            "solver": "lu-structural-native",
            "formulation": "Reissner-Mindlin-MITC/DSG/SRI" if kind == "shell" else "Timoshenko-3D",
            "ndofs": int(K.shape[0]),
        },
        "artifacts": [
            {"kind": "vtu", "path": vtu_path, "field": "U,UR,S_top,S_bot" if kind == "shell" else "U,UR,N,V,M"},
            {"kind": "csv", "path": nodal_csv, "field": "U,UR,RF,RM"},
            {"kind": "csv", "path": elem_csv, "field": "S_top,S_bot" if kind == "shell" else "N,V1,V2,Mx,M1,M2"},
        ],
    }
    return {"u": u, "nids": nids, "nid_to_idx": nid_to_idx, "coords": coords, "elem_meta": elem_meta}, extra


def run_structural_frequency_step(model, step, output_base: str, debug: int = 0):
    """Resolve passo *FREQUENCY para cascas ou vigas nativas."""
    mark_solver_started()
    nids, nid_to_idx, coords, K, M, _F, elem_meta, total_mass = _assemble_system(model, step, need_mass=True)
    bc_map = _constrained_dofs(step, nid_to_idx)
    ndof = K.shape[0]
    fixed = sorted(bc_map.keys())
    mask = np.ones(ndof, dtype=bool)
    mask[fixed] = False
    free = np.nonzero(mask)[0]

    n_modes = int(getattr(step, "frequency_n_modes", None) or 5)
    k_req = min(n_modes, max(1, len(free) - 2))
    K_ff = 0.5 * (K[free, :][:, free] + K[free, :][:, free].T).tocsc()
    M_ff = 0.5 * (M[free, :][:, free] + M[free, :][:, free].T).tocsc()

    if len(free) <= 120:
        from scipy.linalg import eigh
        vals, vecs = eigh(K_ff.toarray(), M_ff.toarray())
        vals = vals[:n_modes]
        vecs = vecs[:, :n_modes]
    else:
        vals, vecs = eigsh(K_ff, k=k_req, M=M_ff, sigma=0.0, which="LM")
        order = np.argsort(vals)
        vals = vals[order]
        vecs = vecs[:, order]

    freqs_hz = [math.sqrt(max(0.0, float(ev))) / (2.0 * math.pi) for ev in vals]
    modes_info = []
    point_data = {}
    for m_idx, f_hz in enumerate(freqs_hz):
        phi = np.zeros(ndof, dtype=float)
        phi[free] = vecs[:, m_idx]
        u_m = phi.reshape((-1, 6))[:, :3]
        mx = float(np.max(np.linalg.norm(u_m, axis=1)))
        if mx > 0.0:
            u_m = u_m / mx
        point_data[f"mode_{m_idx + 1}_U"] = u_m
        modes_info.append({"mode": m_idx + 1, "frequency_hz": f_hz, "omega_rad_s": 2.0 * math.pi * f_hz})

    vtu_path = f"{output_base}_modes.vtu"
    _write_vtu_structural(vtu_path, coords, elem_meta, point_data=point_data, cell_data={})

    extra = {
        "analysis": "frequency",
        "honored": ["U"],
        "modes": modes_info,
        "frequencies_hz": freqs_hz,
        "total_mass": float(total_mass),
        "solver_info": {"solver": "eigh/eigsh-structural-native", "ndofs": int(len(free))},
        "artifacts": [{"kind": "vtu", "path": vtu_path, "field": "modes"}],
    }
    return {"frequencies_hz": freqs_hz, "modes": modes_info}, extra


def run_structural_buckle_step(model, step, output_base: str, debug: int = 0):
    """Resolve passo *BUCKLE (flambagem linear) para cascas ou vigas nativas."""
    mark_solver_started()
    nids, nid_to_idx, coords, K, _M, F, elem_meta, _ = _assemble_system(model, step, need_mass=False)
    bc_map = _constrained_dofs(step, nid_to_idx)
    u0 = _solve_partitioned(K, F, bc_map)
    u0_max = float(np.max(np.linalg.norm(u0.reshape((-1, 6))[:, :3], axis=1)))

    # Montar Kg a partir do estado pré-flambagem u0
    ndof = K.shape[0]
    rows_g: List[int] = []
    cols_g: List[int] = []
    vals_g: List[float] = []
    for meta in elem_meta:
        kind = meta[0]
        et = meta[2]
        eidx = meta[4]
        dofs = meta[5]
        ecoords = coords[eidx]
        if kind == "shell":
            res = shell_element_stresses_and_kg(et, ecoords, u0[dofs], meta[6], meta[7], meta[8], ref_normal=meta[9], need_kg=True)
        else:
            res = beam_element_forces_and_kg(et, ecoords, u0[dofs], meta[6], meta[7], meta[8], normal_hint=meta[9], need_kg=True)
        Kg_e = res["Kg"]
        nd = len(dofs)
        dofs_arr = np.array(dofs, dtype=np.int32)
        rows_g.extend(np.repeat(dofs_arr, nd).tolist())
        cols_g.extend(np.tile(dofs_arr, nd).tolist())
        vals_g.extend(Kg_e.ravel().tolist())

    Kg = sparse.coo_matrix((vals_g, (rows_g, cols_g)), shape=(ndof, ndof)).tocsc()
    fixed = sorted(bc_map.keys())
    mask = np.ones(ndof, dtype=bool)
    mask[fixed] = False
    free = np.nonzero(mask)[0]

    K_ff = 0.5 * (K[free, :][:, free] + K[free, :][:, free].T).tocsc()
    Kg_ff = 0.5 * (Kg[free, :][:, free] + Kg[free, :][:, free].T).tocsc()

    # Problema generalizado: (K + lambda Kg) phi = 0  <=>  (-Kg) phi = (1/lambda) K phi
    n_modes = int(getattr(step, "buckle_n_modes", 4) or 4)
    A_neg_kg = (-Kg_ff).tocsc()
    if len(free) <= 120:
        from scipy.linalg import eigh
        mu_vals, vecs = eigh(A_neg_kg.toarray(), K_ff.toarray())
        # mu = 1/lambda -> maiores mu positivos dão menores lambda positivos
        pos_idx = [i for i, m in enumerate(mu_vals) if m > 1e-12]
        neg_idx = [i for i, m in enumerate(mu_vals) if m < -1e-12]
        pos_idx.sort(key=lambda i: 1.0 / mu_vals[i])
        neg_idx.sort(key=lambda i: abs(1.0 / mu_vals[i]))
        pos_factors = [float(1.0 / mu_vals[i]) for i in pos_idx[:n_modes]]
        neg_factors = [float(1.0 / mu_vals[i]) for i in neg_idx[:n_modes]]
        chosen = pos_idx[:n_modes]
    else:
        k_req = min(max(n_modes * 2, 6), len(free) - 2)
        mu_vals, vecs = eigsh(A_neg_kg, k=k_req, M=K_ff, which="LA")
        pos_idx = [i for i, m in enumerate(mu_vals) if m > 1e-12]
        neg_idx = [i for i, m in enumerate(mu_vals) if m < -1e-12]
        pos_idx.sort(key=lambda i: 1.0 / mu_vals[i])
        neg_idx.sort(key=lambda i: abs(1.0 / mu_vals[i]))
        pos_factors = [float(1.0 / mu_vals[i]) for i in pos_idx[:n_modes]]
        neg_factors = [float(1.0 / mu_vals[i]) for i in neg_idx[:n_modes]]
        chosen = pos_idx[:n_modes]

    if not pos_factors:
        raise FCProfileError("Flambagem estrutural: nenhum fator de carga positivo encontrado.")

    point_data = {}
    for m_idx, ci in enumerate(chosen):
        phi = np.zeros(ndof, dtype=float)
        phi[free] = vecs[:, ci]
        u_m = phi.reshape((-1, 6))[:, :3]
        mx = float(np.max(np.linalg.norm(u_m, axis=1)))
        if mx > 0.0:
            u_m = u_m / mx
        point_data[f"buckle_{m_idx + 1}_U"] = u_m

    vtu_path = f"{output_base}_buckle.vtu"
    _write_vtu_structural(vtu_path, coords, elem_meta, point_data=point_data, cell_data={})

    extra = {
        "analysis": "buckle",
        "honored": ["U"],
        "buckling_factors": pos_factors,
        "negative_buckling_factors": neg_factors,
        "preload_u_max": u0_max,
        "solver_info": {"solver": "eigh/eigsh-buckle-structural-native", "ndofs": int(len(free))},
        "artifacts": [{"kind": "vtu", "path": vtu_path, "field": "buckle_modes"}],
    }
    return {"buckling_factors": pos_factors, "negative_buckling_factors": neg_factors}, extra

