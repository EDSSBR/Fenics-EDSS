"""*DENSITY, *DLOAD GRAV/CENTRIF e unidades explicitas (MDF-13, 30/12/2026).

Referencia: CalculiX 2.23 (ubuntu-calculix:condaforge-2.23), mesmos decks.
Decks: viga 80x10x10 engastada em x=0 (GRAV) e bloco x=20..60 engastado em x=20
(CENTRIF, eixo z pela origem). Valores do ccx 2.23 rodado na Nitro em 30/12/2026;
o criterio e a precisao de impressao do .frd (6 digitos) e do .dat.
"""
from __future__ import annotations

import json
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))

from fc_profile import FCProfileError  # noqa: E402
from inp_capabilities import InpNotImplementedError  # noqa: E402
from inp_parser import parse_inp, effective_steps  # noqa: E402
from inp_units import detect_units, InpUnitsError  # noqa: E402

TETS = [(0, 1, 2, 6), (0, 2, 3, 6), (0, 3, 7, 6), (0, 7, 4, 6), (0, 4, 5, 6), (0, 5, 1, 6)]
TEDGES = [(0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3)]


def _grid(nx, ny, nz, L, W, H, x0=0.0):
    nid, nodes, k = {}, [], 0
    for i in range(nx + 1):
        for j in range(ny + 1):
            for m in range(nz + 1):
                k += 1
                nid[(i, j, m)] = k
                nodes.append((k, x0 + L * i / nx, W * j / ny, H * m / nz))
    hexes, e = [], 0
    for i in range(nx):
        for j in range(ny):
            for m in range(nz):
                e += 1
                n = lambda a, b, c: nid[(a, b, c)]
                hexes.append([n(i, j, m), n(i + 1, j, m), n(i + 1, j + 1, m), n(i, j + 1, m),
                              n(i, j, m + 1), n(i + 1, j, m + 1), n(i + 1, j + 1, m + 1), n(i, j + 1, m + 1)])
    return nodes, hexes


def _mesh(etype, nodes, hexes):
    if etype == "C3D8":
        return nodes, hexes
    nodes = list(nodes)
    pos = {n[0]: n[1:] for n in nodes}
    mid, nxt, els = {}, max(pos) + 1, []
    for h in hexes:
        for t in TETS:
            c = [h[q] for q in t]
            if etype == "C3D4":
                els.append(c)
                continue
            mids = []
            for a, b in TEDGES:
                key = tuple(sorted((c[a], c[b])))
                if key not in mid:
                    pa, pb = pos[key[0]], pos[key[1]]
                    nodes.append((nxt, *[(x + y) / 2 for x, y in zip(pa, pb)]))
                    mid[key] = nxt
                    nxt += 1
                mids.append(mid[key])
            els.append(c + mids)
    return nodes, els


def _deck(path, kind, etype, density=7.85e-9, si=False, units_comment=None, heading=None,
          extra_density="", step_header="*STEP", nlgeom=False):
    if kind == "GRAV":
        nodes, hexes = _grid(8, 2, 2, 80.0, 10.0, 10.0)
        load = "Eall, GRAV, {0}, 0., 0., -1.".format(9.81 if si else 9810.0)
    else:
        nodes, hexes = _grid(4, 2, 2, 40.0, 10.0, 10.0, x0=20.0)
        load = "Eall, CENTRIF, 1.0e6, 0., 0., 0., 0., 0., 1."
    nodes, els = _mesh(etype, nodes, hexes)
    sc = 1e-3 if si else 1.0
    xmin = min(n[1] for n in nodes)
    fixed = [n[0] for n in nodes if abs(n[1] - xmin) < 1e-9]
    L = []
    if units_comment:
        L.append(units_comment)
    if heading:
        L.append(heading)
    L.append("*NODE")
    L += ["{0}, {1:.10g}, {2:.10g}, {3:.10g}".format(n[0], n[1] * sc, n[2] * sc, n[3] * sc) for n in nodes]
    L.append("*ELEMENT, TYPE={0}, ELSET=Eall".format(etype))
    L += ["{0}, {1}".format(e + 1, ", ".join(map(str, c))) for e, c in enumerate(els)]
    L.append("*NSET, NSET=Fixos")
    L += [", ".join(map(str, fixed[k:k + 10])) for k in range(0, len(fixed), 10)]
    L += ["*MATERIAL, NAME=Mat", "*ELASTIC", "{0:.10g}, 0.3".format(2.1e11 if si else 210000.0)]
    if density is not None:
        L += ["*DENSITY", "{0:.10g}".format(density)]
    if extra_density:
        L.append(extra_density)
    L += ["*SOLID SECTION, ELSET=Eall, MATERIAL=Mat", "*BOUNDARY", "Fixos, 1, 3, 0.0",
          step_header + (", NLGEOM" if nlgeom else ""), "*STATIC", "*DLOAD", load,
          "*NODE FILE", "U", "*NODE PRINT, NSET=Fixos, TOTALS=YES", "RF", "*END STEP"]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")
    return path


def _run(tmp_path, deck):
    pytest.importorskip("dolfinx")
    from run_from_inp import run_from_inp
    out = tmp_path / ("out_" + deck.stem)
    run_from_inp(str(deck), output_dir=str(out), solver="lu")
    man = json.loads((out / "run_manifest.json").read_text(encoding="utf-8"))
    reac = json.loads(next(out.glob("*_reactions.json")).read_text(encoding="utf-8"))
    return man, reac


# |U|max do ccx 2.23 (frd) e soma das RF do conjunto Fixos (.dat)
CCX = {
    ("GRAV", "C3D8"): (1.574741e-04, 0.5775637),
    ("GRAV", "C3D4"): (8.219029e-05, 0.5775637),
    ("GRAV", "C3D10"): (2.233116e-04, 0.6032332),
    ("CENTRIF", "C3D8"): (5.621330e-03, None),
    ("CENTRIF", "C3D4"): (3.371223e-03, None),
    ("CENTRIF", "C3D10"): (7.655340e-03, None),
}
CCX_AGUA = {"C3D8": 2.006037e-05, "C3D4": 1.047006e-05, "C3D10": 2.844724e-05}


def _close_print(a, b, digits_ref):
    ulp = 10.0 ** -digits_ref
    return abs(a - b) <= ulp


@pytest.mark.parametrize("kind", ["GRAV", "CENTRIF"])
@pytest.mark.parametrize("etype", ["C3D8", "C3D4", "C3D10"])
def test_grav_centrif_igual_ccx(tmp_path, kind, etype):
    man, reac = _run(tmp_path, _deck(tmp_path / "d.inp", kind, etype))
    umax, rfz = CCX[(kind, etype)]
    assert abs(man["steps"][0]["u_max"] - umax) <= 5e-6 * umax + 5e-11
    if rfz is not None:
        assert abs(reac["totals"]["RFz"] - rfz) <= 1e-6
    # equilibrio: soma das RF + carga de corpo aplicada - parcela nos DOFs prescritos = 0
    for k in ("Fx", "Fy", "Fz"):
        assert abs(reac["sum_R_plus_F"][k]) <= 1e-8
    assert man["density"]["materials"]["Mat"]["density_source"] == "*DENSITY"


def test_grav_peso_total(tmp_path):
    man, reac = _run(tmp_path, _deck(tmp_path / "d.inp", "GRAV", "C3D8"))
    peso = 7.85e-9 * (80.0 * 10.0 * 10.0) * 9810.0
    assert abs(-reac["applied_totals"]["Fz"] - peso) <= 1e-12


@pytest.mark.parametrize("etype", ["C3D8", "C3D4", "C3D10"])
def test_sem_density_usa_agua_com_aviso(tmp_path, etype):
    man, reac = _run(tmp_path, _deck(tmp_path / "d.inp", "GRAV", etype, density=None))
    umax = CCX_AGUA[etype]
    assert abs(man["steps"][0]["u_max"] - umax) <= 5e-6 * umax + 5e-11
    info = man["density"]["materials"]["Mat"]
    assert info["density_source"] == "default_agua"
    assert info["density"] == 1.0e-9
    assert any("default_agua" in w and "1e-09" in w for w in man["warnings"])


def test_density_dependente_de_temperatura_recusada(tmp_path):
    deck = _deck(tmp_path / "d.inp", "GRAV", "C3D8", extra_density="7.8e-9, 100.")
    with pytest.raises(InpNotImplementedError, match="DENSITY.*temperatura"):
        _run(tmp_path, deck)
    deck = _deck(tmp_path / "e.inp", "GRAV", "C3D8", extra_density="7.8e-9\n7.7e-9, 200.")
    with pytest.raises(InpNotImplementedError, match="DENSITY.*temperatura"):
        _run(tmp_path, deck)


def test_parser_density(tmp_path):
    deck = _deck(tmp_path / "d.inp", "GRAV", "C3D8")
    model = parse_inp(str(deck))
    assert model.materials["Mat"].density == 7.85e-9
    steps = effective_steps(model)
    assert steps[0].body_loads[0].kind == "GRAV"
    assert steps[0].body_loads[0].direction == (0.0, 0.0, -1.0)
    assert len(steps[0].body_loads[0].elements) == 32


def test_body_nlgeom_recusado(tmp_path):
    deck = _deck(tmp_path / "d.inp", "GRAV", "C3D8", nlgeom=True)
    with pytest.raises(InpNotImplementedError, match="GRAV/CENTRIF com NLGEOM"):
        _run(tmp_path, deck)


@pytest.mark.parametrize("kind", ["GRAV", "CENTRIF"])
@pytest.mark.parametrize("etype", ["C3D8", "C3D4", "C3D10"])
def test_deck_si_convertido_igual_mm(tmp_path, kind, etype):
    man, reac = _run(tmp_path, _deck(tmp_path / "si.inp", kind, etype, density=7850.0, si=True,
                                     units_comment="** Unidades: m, N, kg, s"))
    umax, _ = CCX[(kind, etype)]
    assert abs(man["steps"][0]["u_max"] - umax) <= 5e-6 * umax + 5e-11
    assert man["units_system"]["system"] == "m-N-kg-s"
    assert man["units_system"]["converted"] is True
    assert ("Carta recebida em m-N-kg-s; executando em mm\u2013N\u2013t e resultados gerados em mm\u2013N\u2013t."
            in man["warnings"])


def test_heading_si(tmp_path):
    deck = _deck(tmp_path / "h.inp", "GRAV", "C3D8", density=7850.0, si=True,
                 heading="*HEADING\nViga, unidades: m, N, kg, s")
    assert detect_units(str(deck))["system"] == "m-N-kg-s"


def test_sem_indicacao_assume_mm(tmp_path):
    deck = _deck(tmp_path / "d.inp", "GRAV", "C3D8")
    info = detect_units(str(deck))
    assert info["system"] == "mm-N-t-s" and info["source"].startswith("sem indicacao")


@pytest.mark.parametrize("comment", [
    "** Unidades: mm, N",            # parcial: sem tempo? comprimento e forca bastam -> mm-N-t
    "** Units: mm",                  # parcial
    "** Unidades: mm, N, kg, s",     # inconsistente
    "** Unidades: cm, N, kg, s",     # sistema nao suportado
    "** all units in mm",            # menciona unidades sem lista
])
def test_indicacao_ambigua_ou_parcial_recusada(tmp_path, comment):
    deck = _deck(tmp_path / "a.inp", "GRAV", "C3D8", units_comment=comment)
    if comment == "** Unidades: mm, N":
        assert detect_units(str(deck))["system"] == "mm-N-t-s"
        return
    with pytest.raises(InpUnitsError):
        detect_units(str(deck))


def test_indicacoes_conflitantes_recusadas(tmp_path):
    deck = _deck(tmp_path / "c.inp", "GRAV", "C3D8", units_comment="** Unidades: mm, N, t, s")
    deck.write_text(deck.read_text() + "** Unidades: m, N, kg, s\n", encoding="utf-8")
    with pytest.raises(InpUnitsError, match="conflitantes"):
        detect_units(str(deck))
