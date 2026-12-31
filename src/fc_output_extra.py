"""Fase 11d: saidas adicionais do CalculiX 2.23 em estatica linear de solidos 3D.

Campos implementados (definicoes conferidas no fonte do CCX 2.23):
* CENT (*EL PRINT): "centrifugal force(element,omega square)" (printoutelem.f):
  omega^2 da carga *DLOAD CENTRIF que atua no elemento; 0 se nao houver.
* EVOL (*EL PRINT/*EL FILE): volume do elemento (printoutelem.f, soma de weight*xsj).
* ENER (*EL PRINT): densidade de energia interna nos pontos de integracao
  (resultsmech.f): soma_k 1/2 (sigma_k + sigma_ini) : (eps_mec_k - eps_mec_ini),
  com eps_mec = eps_total - eps_termica. Em estatica linear de um passo, ini = 0.
* ELSE (*EL PRINT): energia interna do elemento = integral de ENER no volume.
* THE (*EL FILE): deformacao termica (eps_total - eps_mecanica) nos pontos de
  integracao do CCX.

So e chamado quando um desses campos e pedido; os arquivos ja existentes nao mudam.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

import numpy as np

VOIGT = ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))
EXTRA_FIELDS = {"CENT", "EVOL", "ENER", "ELSE", "THE"}


def requested_extra(model, step_index: Optional[int] = None) -> Dict[str, list]:
    """Pedidos ativos de EL PRINT/EL FILE no passo, por campo extra."""
    from fc_local_output import model_for_output_step

    out_model = model_for_output_step(model, step_index)
    rec = getattr(out_model, "fc_record", None)
    out: Dict[str, list] = {}
    for r in (getattr(rec, "requests", []) or []):
        if r.kind not in ("el_print", "el_file"):
            continue
        for f in r.fields:
            fu = f.upper()
            if fu in EXTRA_FIELDS:
                out.setdefault(fu, []).append(r)
    return out


def _selected_eids(model, reqs) -> List[int]:
    eids = set()
    allev = False
    for r in reqs:
        name = getattr(r, "elset", None)
        if not name:
            allev = True
            break
        match = None
        for k, v in (getattr(model, "elsets", {}) or {}).items():
            if k.upper() == name.upper():
                match = v
                break
        if match is None:
            try:
                match = [int(name)]
            except ValueError:
                match = []
        eids.update(int(e) for e in match)
    if allev:
        return sorted(int(e) for e in model.elements)
    return sorted(e for e in eids if e in model.elements)


def _centrif_omega2(step, eid: int) -> float:
    for bl in getattr(step, "body_loads", []) or []:
        if bl.kind == "CENTRIF" and eid in set(int(e) for e in bl.elements):
            return float(bl.magnitude)
    return 0.0


def _ip_eval(ctx, expr, pts):
    from dolfinx import fem

    domain = ctx.domain
    ncells = int(domain.topology.index_map(domain.topology.dim).size_local)
    cells = np.arange(ncells, dtype=np.int32)
    vals = np.asarray(fem.Expression(expr, pts).eval(domain, cells), dtype=float)
    return vals.reshape(ncells, len(pts), -1)


def write_extra_outputs(ctx, uh, model, step, output_base: str) -> Tuple[Optional[str], List[str]]:
    """Grava {output_base}_extra_output.dat com os campos extras pedidos."""
    import ufl
    from dolfinx import fem
    from fc_local_output import ccx_quadrature

    req = requested_extra(model, getattr(ctx, "output_step_index", None))
    if not req:
        return None, []
    domain = ctx.domain
    etype = getattr(ctx, "etype", "C3D4")
    pts, wts, _ = ccx_quadrature(etype)
    pts = np.asarray(pts, dtype=float)
    wts = np.asarray(wts, dtype=float)
    eid_to_cell = {int(e): int(c) for e, c in ctx.eid_to_cell.items()}
    lines = ["Fenics-EDSS: equivalente ao .dat do CalculiX 2.23 (Fase 11d), pontos de integracao do CCX"]
    done: List[str] = []

    detj = None
    if req.keys() & {"EVOL", "ELSE"}:
        J = ufl.Jacobian(domain)
        detj = np.abs(_ip_eval(ctx, ufl.det(J), pts)[:, :, 0])

    if "CENT" in req:
        lines += ["", " centrifugal force (element, omega square)", ""]
        for eid in _selected_eids(model, req["CENT"]):
            lines.append("{0:10d} {1:13.6E}".format(eid, _centrif_omega2(step, eid)))
        done.append("CENT")

    if "EVOL" in req:
        lines += ["", " volume (element, volume)", ""]
        for eid in _selected_eids(model, req["EVOL"]):
            c = eid_to_cell[eid]
            lines.append("{0:10d} {1:13.6E}".format(eid, float(np.sum(wts * detj[c]))))
        done.append("EVOL")

    if req.keys() & {"ENER", "ELSE", "THE"}:
        s = _ip_eval(ctx, ctx.sigma(uh), pts).reshape(-1, len(pts), 3, 3)
        e = _ip_eval(ctx, ctx.epsilon(uh), pts).reshape(-1, len(pts), 3, 3)
        eth = np.zeros_like(e)
        th = getattr(ctx, "thermal", None)
        if th is not None and th.get("eps_th") is not None:
            eth = _ip_eval(ctx, th["eps_th"], pts).reshape(-1, len(pts), 3, 3)
            s = s - _ip_eval(ctx, th["sigma_th"], pts).reshape(-1, len(pts), 3, 3)
        emech = e - eth
        ener = 0.5 * np.einsum("cjkl,cjkl->cj", s, emech)
        if "ENER" in req:
            lines += ["", " internal energy density (elem, integ.pnt.,energy)", ""]
            for eid in _selected_eids(model, req["ENER"]):
                c = eid_to_cell[eid]
                for j in range(len(pts)):
                    lines.append("{0:10d} {1:3d} {2:13.6E}".format(eid, j + 1, float(ener[c, j])))
            done.append("ENER")
        if "ELSE" in req:
            lines += ["", " internal energy (element, energy)", ""]
            for eid in _selected_eids(model, req["ELSE"]):
                c = eid_to_cell[eid]
                lines.append("{0:10d} {1:13.6E}".format(eid, float(np.sum(wts * detj[c] * ener[c]))))
            done.append("ELSE")
        if "THE" in req:
            lines += ["", " thermal strains (elem, integ.pnt.,exx,eyy,ezz,gxy,gxz,gyz)", ""]
            for eid in _selected_eids(model, req["THE"]):
                c = eid_to_cell[eid]
                for j in range(len(pts)):
                    t = eth[c, j]
                    v = [t[0, 0], t[1, 1], t[2, 2], 2 * t[0, 1], 2 * t[0, 2], 2 * t[1, 2]]
                    lines.append("{0:10d} {1:3d} ".format(eid, j + 1) + " ".join("{0:13.6E}".format(float(x)) for x in v))
            done.append("THE")

    path = output_base + "_extra_output.dat"
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(chr(10).join(lines) + chr(10))
    return path, done
