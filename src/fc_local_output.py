"""F4.1: tensoes e deformacoes no sistema local da *ORIENTATION (CalculiX 2.23).

Convencoes conferidas no fonte do CCX 2.23:
* printoutint.f (*EL PRINT): a tensao/deformacao e dada nos pontos de integracao;
  se o elemento tem *ORIENTATION e a saida e local (prlab(6) != 'G'), cada ponto
  e girado com transformatrix(orab, coords_do_ponto) e o nome da orientacao
  (20 caracteres) e escrito no fim da linha. Padrao de *EL PRINT: GLOBAL=NO
  (elprints.f, elemsys='L').
* resultsprint.f / noelfiles.f (*EL FILE): padrao GLOBAL=YES (elemsys='G').
* Rotacao: b_local = a^T b_global a, com a(:,k) = eixo local k em coordenadas
  globais (transformatrix.f). No cilindrico os eixos sao avaliados no proprio
  ponto de integracao.
"""

from __future__ import annotations

import os
from typing import Dict, List, Optional, Tuple

import numpy as np

VOIGT = ((0, 0), (1, 1), (2, 2), (0, 1), (0, 2), (1, 2))


def ccx_quadrature(etype: str) -> Tuple[np.ndarray, np.ndarray, List[int]]:
    """Pontos de integracao do CCX no elemento de referencia do Basix, pesos e
    permutacao que leva a ordem do Basix para a ordem dos pontos do CCX.

    Retorna (pontos_na_ordem_CCX, pesos_na_ordem_CCX, perm) com
    pontos_ccx = pontos_basix[perm] quando a regra e a do Basix.
    """
    import basix

    et = etype.upper()
    g = 1.0 / np.sqrt(3.0)
    if et in ("C3D8", "C3D20R", "C3D8R", "C3D8I"):
        pts, wts = basix.make_quadrature(basix.CellType.hexahedron, 2)
        ccx = []
        for ze in (-g, g):
            for et_ in (-g, g):
                for xi in (-g, g):
                    ccx.append(((xi + 1) / 2, (et_ + 1) / 2, (ze + 1) / 2))
        return _reorder(pts, wts, np.array(ccx))
    if et == "C3D20":
        a = np.sqrt(3.0 / 5.0)
        pts, wts = basix.make_quadrature(basix.CellType.hexahedron, 4)
        ccx = []
        for ze in (-a, 0.0, a):
            for et_ in (-a, 0.0, a):
                for xi in (-a, 0.0, a):
                    ccx.append(((xi + 1) / 2, (et_ + 1) / 2, (ze + 1) / 2))
        return _reorder(pts, wts, np.array(ccx))
    if et == "C3D10":
        pts, wts = basix.make_quadrature(basix.CellType.tetrahedron, 2)
        return pts, wts, list(range(len(pts)))
    if et == "C3D6":
        from fc_solids3d import wedge6_quadrature_metadata
        md = wedge6_quadrature_metadata()
        pts = np.asarray(md["quadrature_points"], dtype=float)
        wts = np.asarray(md["quadrature_weights"], dtype=float)
        return pts, wts, list(range(len(pts)))
    # C3D4: tensao constante; 1 ponto no centroide.
    return np.array([[0.25, 0.25, 0.25]]), np.array([1.0]), [0]


def _reorder(pts, wts, ccx):
    pts = np.asarray(pts, dtype=float)
    perm = []
    for p in ccx:
        d = np.linalg.norm(pts - p[None, :], axis=1)
        j = int(np.argmin(d))
        if d[j] > 1e-9:
            raise RuntimeError("Ponto de integracao do CCX nao encontrado na regra do Basix.")
        perm.append(j)
    if len(set(perm)) != len(pts):
        raise RuntimeError("Correspondencia de pontos de integracao ambigua.")
    return pts[perm], np.asarray(wts, dtype=float)[perm], perm


def orientation_by_cell(ctx, model) -> Dict[int, Tuple[str, dict]]:
    """Indice de celula -> (nome da orientacao, registro), para elementos com *ORIENTATION."""
    sec_or = {k.upper(): v.upper() for k, v in getattr(model, "section_orientations", {}).items()}
    if not sec_or:
        return {}
    elsets_up = {k.upper(): [int(e) for e in v] for k, v in model.elsets.items()}
    out: Dict[int, Tuple[str, dict]] = {}
    oris = getattr(model, "orientations", {})
    for sname, oname in sec_or.items():
        ori = oris.get(oname)
        if ori is None:
            continue
        for eid in elsets_up.get(sname, []):
            if eid in ctx.eid_to_cell:
                out[int(ctx.eid_to_cell[eid])] = (oname, ori)
    return out


def _axes(ori: dict, p: np.ndarray) -> np.ndarray:
    from fc_materials import rect_axes, cyl_axes
    if ori.get("cylindrical"):
        return cyl_axes(ori["data"], p)
    return rect_axes(ori["data"])


def to_local(t: np.ndarray, R: np.ndarray) -> np.ndarray:
    return R.T @ t @ R


def integration_point_fields(ctx, uh, sigma, epsilon):
    """Tensoes, deformacoes e coordenadas nos pontos de integracao do CCX.

    Retorna dict com arrays (ncells, npts, ...) na ordem de pontos do CCX.
    """
    from dolfinx import fem
    import ufl

    domain = ctx.domain
    etype = getattr(ctx, "etype", "C3D4")
    pts, wts, _perm = ccx_quadrature(etype)
    dim = domain.topology.dim
    ncells = int(domain.topology.index_map(dim).size_local)
    cells = np.arange(ncells, dtype=np.int32)
    s = np.asarray(fem.Expression(sigma(uh), pts).eval(domain, cells), dtype=float).reshape(ncells, len(pts), 3, 3)
    e = np.asarray(fem.Expression(epsilon(uh), pts).eval(domain, cells), dtype=float).reshape(ncells, len(pts), 3, 3)
    x = np.asarray(fem.Expression(ufl.SpatialCoordinate(domain), pts).eval(domain, cells), dtype=float).reshape(ncells, len(pts), 3)
    return {"stress": s, "strain": e, "coords": x, "weights": wts, "ncells": ncells, "npts": len(pts)}


def local_fields(ip: dict, orient: Dict[int, Tuple[str, dict]]):
    """Gira cada ponto de integracao para o sistema local do seu elemento."""
    s_loc = ip["stress"].copy()
    e_loc = ip["strain"].copy()
    for c, (_name, ori) in orient.items():
        for j in range(ip["npts"]):
            R = _axes(ori, ip["coords"][c, j])
            s_loc[c, j] = to_local(ip["stress"][c, j], R)
            e_loc[c, j] = to_local(ip["strain"][c, j], R)
    return s_loc, e_loc


def weighted_cell_average(vals: np.ndarray, wts: np.ndarray) -> np.ndarray:
    w = np.asarray(wts, dtype=float)
    return np.tensordot(vals, w, axes=([1], [0])) / w.sum()


def model_for_output_step(model, step_index: Optional[int] = None):
    """Pedidos de saida ativos ate o passo atual; um passo sem pedido herda o anterior."""
    steps = list(getattr(model, "steps", []) or [])
    rec = getattr(model, "fc_record", None)
    if step_index is None or len(steps) <= 1 or rec is None:
        return model
    from types import SimpleNamespace
    end = steps[step_index + 1].line if step_index + 1 < len(steps) else float("inf")
    active = {}
    for idx, st in enumerate(steps[:step_index + 1]):
        lo = st.line if idx > 0 else 0
        hi = steps[idx + 1].line if idx + 1 < len(steps) else end
        for kind in ("el_print", "el_file"):
            current = [r for r in rec.requests if r.kind == kind and lo <= r.line < hi]
            if current:
                active[kind] = current
    return SimpleNamespace(fc_record=SimpleNamespace(
        requests=active.get("el_print", []) + active.get("el_file", [])))


def print_system_is_local(model, step_index: Optional[int] = None) -> Tuple[bool, str]:
    """Sistema da saida equivalente ao .dat, como o CCX.

    *EL PRINT: GLOBAL=NO por padrao (local). *EL FILE: GLOBAL=YES por padrao (global).
    Se houver *EL PRINT, ele define o .dat; senao vale o *EL FILE; sem nenhum dos
    dois, usa-se o padrao do *EL PRINT (local).
    """
    rec = getattr(model, "fc_record", None)
    reqs = list(getattr(rec, "requests", []) or []) if rec is not None else []
    prints = [r for r in reqs if r.kind == "el_print"]
    files = [r for r in reqs if r.kind == "el_file"]
    if prints:
        g = (getattr(prints[-1], "global_system", None) or "NO").upper()
        return g != "YES", "*EL PRINT, GLOBAL={0}".format(g)
    if files:
        g = (getattr(files[-1], "global_system", None) or "YES").upper()
        return g == "NO", "*EL FILE, GLOBAL={0}".format(g)
    return True, "sem *EL PRINT/*EL FILE (padrao do *EL PRINT: GLOBAL=NO)"


def _voigt(t: np.ndarray) -> List[float]:
    return [float(t[i, j]) for i, j in VOIGT]


def write_elprint_dat(path: str, model, ip: dict, s_loc, e_loc, orient, local: bool, system_note: str) -> str:
    """Grava o equivalente ao *EL PRINT do .dat: S e E nos pontos de integracao."""
    eid_to_cell = {int(eid): int(c) for eid, c in ip["eid_to_cell"].items()}
    want_s, want_e = _requested_fields(model)
    lines = []
    lines.append("Fenics-EDSS: equivalente ao *EL PRINT do CalculiX (.dat), pontos de integracao do CCX")
    lines.append("sistema: {0} ({1})".format("local da *ORIENTATION" if local else "global", system_note))
    for label, glob_v, loc_v, want in (("stresses", ip["stress"], s_loc, want_s),
                                       ("strains", ip["strain"], e_loc, want_e)):
        if not want:
            continue
        comps = "sxx,syy,szz,sxy,sxz,syz" if label == "stresses" else "exx,eyy,ezz,exy,exz,eyz"
        lines.append("")
        lines.append(" {0} (elem, integ.pnt.,{1})".format(label, comps))
        lines.append("")
        for eid in sorted(eid_to_cell):
            c = eid_to_cell[eid]
            has_or = c in orient
            for j in range(ip["npts"]):
                t = loc_v[c, j] if (local and has_or) else glob_v[c, j]
                suffix = (" " + orient[c][0][:20]) if (local and has_or) else ""
                v = _voigt(t)
                lines.append("{0:10d} {1:3d} ".format(eid, j + 1) + " ".join("{0:13.6E}".format(x) for x in v) + suffix)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(chr(10).join(lines) + chr(10))
    return path


def model_eid_to_cell(model, ip):
    return ip["eid_to_cell"]


def _requested_fields(model) -> Tuple[bool, bool]:
    rec = getattr(model, "fc_record", None)
    reqs = list(getattr(rec, "requests", []) or []) if rec is not None else []
    el = [r for r in reqs if r.kind in ("el_print", "el_file")]
    if not el:
        return True, True
    fields = {f.upper() for r in el for f in r.fields}
    s = "S" in fields
    e = "E" in fields or "ME" in fields
    if not s and not e:
        return True, True
    return s, e
