"""Cargas de corpo *DLOAD GRAV e CENTRIF, com densidade do material (*DENSITY).

Semantica do CalculiX 2.23 (manual 7.44 e fonte e_c3d.f / bodyadd.f / dloads.f):
- GRAV: forca de corpo por unidade de volume = rho * g * d, com d = direcao
  normalizada. Varias cargas GRAV podem coexistir se a direcao for diferente.
- CENTRIF: forca de corpo = rho * omega^2 * r_perp, onde r_perp e o vetor do
  ponto ao eixo de rotacao, perpendicular ao eixo (ponto p1, direcao normalizada).
- rho e a densidade do material do elemento (*SOLID SECTION -> *MATERIAL).
- Linear: coordenadas originais. (Em NLGEOM o ccx usa a configuracao deformada
  para CENTRIF; aqui GRAV/CENTRIF com NLGEOM sao recusados explicitamente.)

Densidade padrao (decisao do Valdir, 30/12/2026): material sem *DENSITY numa
analise que precisa de densidade usa a densidade da agua em mm-N-t-s,
1.0e-9 t/mm^3, com aviso explicito no log e no manifesto (density_source).
"""

from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np

from fc_profile import FCProfileError


def _materials_by_element(model) -> Dict[int, object]:
    """eid -> Material via *SOLID SECTION (o mapeamento ja foi validado antes)."""
    elsets = {name.upper(): ids for name, ids in model.elsets.items()}
    mats = {name.upper(): mat for name, mat in model.materials.items()}
    out: Dict[int, object] = {}
    for sname, mname in model.solid_sections.items():
        mat = mats.get(mname.upper())
        for eid in elsets.get(sname.upper(), []) or []:
            if mat is not None:
                out[int(eid)] = mat
    return out

WATER_DENSITY_MM_N_T = 1.0e-9  # t/mm^3 (manual ccx 2.23, secao 3: agua 1000 kg/m^3 = 1e-9 Ns^2/mm^4)


def resolve_densities(model, steps, default_density: float = WATER_DENSITY_MM_N_T) -> Dict:
    """Densidade por elemento. Devolve relatorio para o manifesto e avisos."""
    mats = _materials_by_element(model)
    loaded = set()
    needs_all_density = any(getattr(st, "analysis_type", "") in ("frequency", "dynamic", "modal dynamic", "steady state dynamics") for st in steps)
    if needs_all_density:
        loaded.update(int(e) for e in mats.keys())
    for st in steps:
        for bl in getattr(st, "body_loads", []):
            loaded.update(int(e) for e in bl.elements)
        if getattr(st, "analysis_type", "") == "heat" and not getattr(st, "heat_steady", False):
            loaded.update(mats.keys())
    rho: Dict[int, float] = {}
    report: Dict[str, Dict] = {}
    warnings: List[str] = []
    for eid, mat in mats.items():
        if mat.density is not None:
            rho[eid] = float(mat.density)
            report.setdefault(mat.name, {"density": float(mat.density), "density_source": "*DENSITY",
                                         "line": mat.density_line})
        elif eid in loaded:
            rho[eid] = float(default_density)
            report.setdefault(mat.name, {"density": float(default_density), "density_source": "default_agua",
                                         "line": None})
        else:
            report.setdefault(mat.name, {"density": None, "density_source": "nao informada (nao usada)",
                                         "line": None})
    for name, info in report.items():
        if info["density_source"] == "default_agua":
            warnings.append(
                "AVISO: material {0} sem *DENSITY; usada a densidade padrao da agua "
                "density_source=default_agua, density={1:.6g} t/mm^3 (sistema mm-N-t-s).".format(
                    name, info["density"]))
    return {"rho_by_element": rho, "materials": report, "warnings": warnings,
            "default_density": float(default_density), "elements_with_body_load": len(loaded)}


def body_force_by_cell(ctx, model, step, rho_by_element) -> Optional[np.ndarray]:
    """Vetor de forca de corpo (n_cells, 3) por celula; None se o passo nao tem GRAV/CENTRIF.

    Para CENTRIF o campo varia no espaco; devolve None e usa apply_body_loads.
    """
    return None


def apply_body_loads(ctx, b, model, step, rho_by_element) -> Dict:
    """Soma ao vetor b as cargas de corpo do passo. Devolve resultantes aplicadas."""
    import ufl
    from dolfinx import fem
    from dolfinx.fem.petsc import assemble_vector
    from petsc4py import PETSc

    zero = {"F": {"Fx": 0.0, "Fy": 0.0, "Fz": 0.0}, "M": {"Mx": 0.0, "My": 0.0, "Mz": 0.0},
            "force_char": 0.0, "moment_char": 0.0, "loads": []}
    loads = list(getattr(step, "body_loads", []) or [])
    if not loads:
        return zero
    domain = ctx.domain
    Q = fem.functionspace(domain, ("DG", 0))
    V = ctx.V
    rho_f = fem.Function(Q)
    ncell = rho_f.x.array.size
    for eid, rho in rho_by_element.items():
        c = ctx.eid_to_cell[eid]
        if c < ncell:
            rho_f.x.array[c] = rho
    x = ufl.SpatialCoordinate(domain)
    v = ctx.v
    form = None
    info = []
    for bl in loads:
        mask = fem.Function(Q)
        for eid in bl.elements:
            c = ctx.eid_to_cell[int(eid)]
            if c < ncell:
                mask.x.array[c] = 1.0
        if bl.kind == "GRAV":
            d = bl.direction
            bf = rho_f * float(bl.magnitude) * ufl.as_vector((float(d[0]), float(d[1]), float(d[2])))
        elif bl.kind == "CENTRIF":
            a = np.asarray(bl.direction, dtype=float)
            p = np.asarray(bl.point, dtype=float)
            proj = np.eye(3) - np.outer(a, a)
            r = ufl.as_vector([sum(float(proj[k, j]) * (x[j] - float(p[j])) for j in range(3)) for k in range(3)])
            bf = rho_f * float(bl.magnitude) * r
        else:
            raise FCProfileError("*DLOAD {0} nao implementado.".format(bl.kind))
        # C3D4: o ccx 2.23 integra com 1 ponto (centroide); a carga centrifuga varia
        # linearmente, entao a regra muda o resultado. C3D8/C3D10 seguem ctx.dx.
        dxb = ufl.dx(domain=domain, metadata={"quadrature_degree": 1}) if ctx.etype == "C3D4" else ctx.dx
        term = mask * ufl.dot(bf, v) * dxb
        form = term if form is None else form + term
        info.append({"target": bl.target, "kind": bl.kind, "magnitude": bl.magnitude,
                     "direction": list(bl.direction), "point": list(bl.point) if bl.kind == "CENTRIF" else None,
                     "n_elements": len(bl.elements)})
    bb = assemble_vector(fem.form(form))
    bb.ghostUpdate(addv=PETSc.InsertMode.ADD, mode=PETSc.ScatterMode.REVERSE)
    nloc = V.dofmap.index_map.size_local
    f = np.asarray(bb.array)[: nloc * 3].reshape(-1, 3)
    X = np.asarray(V.tabulate_dof_coordinates())[:nloc]
    F = f.sum(axis=0)
    M = np.cross(X, f).sum(axis=0)
    b.axpy(1.0, bb)
    bb.destroy()
    return {
        "F": {"Fx": float(F[0]), "Fy": float(F[1]), "Fz": float(F[2])},
        "M": {"Mx": float(M[0]), "My": float(M[1]), "Mz": float(M[2])},
        "force_char": float(np.abs(f).sum()),
        "moment_char": float((np.linalg.norm(X, axis=1)[:, None] * np.abs(f)).sum()),
        "loads": info,
    }
