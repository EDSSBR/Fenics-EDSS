"""Deteccao explicita do sistema de unidades do .inp e conversao para mm-N-t.

Decisao do Valdir (30/12/2026, D8): o Fenics-EDSS roda sempre em mm-N-t (ton)-s.
- Sem indicacao explicita de unidades: assume mm-N-t (situacao atual). Nenhuma
  heuristica por magnitude de valores.
- Com indicacao explicita (comentario '**' de unidades, como o bloco
  "About units" do FreeCAD ou "** Unidades: ..." dos decks do projeto, ou o
  texto do *HEADING): identifica o sistema, converte a entrada para mm-N-t,
  roda e gera os resultados em mm-N-t. Aviso no log e no manifesto:
  "Carta recebida em <unidades>; executando em mm-N-t e resultados gerados em mm-N-t."
- Indicacao ambigua, parcial, inconsistente ou de sistema nao suportado:
  erro explicito.

Sistemas convertidos: mm-N-t-s (fator 1) e m-N-kg-s (SI). Outros sistemas
explicitos (ex.: mm-g-s, cm-g-s) sao recusados ate serem implementados.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

from fc_profile import FCProfileError

TARGET = "mm-N-t-s"

# Fatores para mm-N-t-s (valor_mm = valor * fator).
# SI m-N-kg-s: 1 m = 1000 mm; 1 Pa = 1e-6 MPa; 1 kg/m^3 = 1e-12 t/mm^3;
# 1 m/s^2 = 1000 mm/s^2; condutividade 1 W/(m K) = 1 t mm/(s^3 K).
FACTORS: Dict[str, Dict[str, float]] = {
    "mm-N-t-s": {"length": 1.0, "force": 1.0, "stress": 1.0, "density": 1.0,
                 "accel": 1.0, "conductivity": 1.0, "specific_heat": 1.0,
                 "power": 1.0, "heat_flux": 1.0, "body_heat_flux": 1.0,
                 "film_coeff": 1.0, "stefan_boltzmann": 1.0},
    "m-N-kg-s": {"length": 1000.0, "force": 1.0, "stress": 1.0e-6, "density": 1.0e-12,
                 "accel": 1000.0, "conductivity": 1.0, "specific_heat": 1.0e6,
                 "power": 1000.0, "heat_flux": 1.0e-3, "body_heat_flux": 1.0e-6,
                 "film_coeff": 1.0e-3, "stefan_boltzmann": 1.0e-3},
}

_LEN = {"mm": "mm", "millimeter": "mm", "millimeters": "mm", "milimetro": "mm", "milimetros": "mm",
        "m": "m", "meter": "m", "meters": "m", "metro": "m", "metros": "m"}
_FORCE = {"n": "N", "newton": "N", "kn": "kN"}
_MASS = {"t": "t", "ton": "t", "tonne": "t", "tonelada": "t", "kg": "kg", "kilogram": "kg", "g": "g"}
_TIME = {"s": "s", "sec": "s", "second": "s", "seconds": "s", "ms": "ms"}
_PRESSURE = {"mpa": "MPa", "n/mm^2": "MPa", "n/mm2": "MPa", "pa": "Pa", "n/m^2": "Pa", "n/m2": "Pa"}
_SKIP = {"k", "kelvin", "c", "celsius"}

_TRIGGER = re.compile(r"about\s+units|unidade|\bunits?\b|unit\s+system|SI\s*\(", re.IGNORECASE)
_LIST = re.compile(r"(?:unidades|units?(?:\s+system)?|sistema\s+de\s+unidades)\s*[:=]\s*(.+)$", re.IGNORECASE)


class InpUnitsError(FCProfileError):
    """Indicacao de unidades ambigua, parcial, inconsistente ou nao suportada."""


def _norm(tok: str) -> str:
    return tok.strip().strip(".").strip().lower().replace(" ", "")


def _system_from(length, force, mass, time, pressure, where: str) -> str:
    if length is None:
        raise InpUnitsError("Indicacao de unidades parcial em {0}: comprimento nao informado.".format(where))
    if force is None and mass is None:
        raise InpUnitsError("Indicacao de unidades parcial em {0}: forca ou massa nao informada.".format(where))
    if time is not None and time != "s":
        raise InpUnitsError("Unidade de tempo {0!r} em {1} nao suportada (so s).".format(time, where))
    mass_from_force = None
    if force is not None:
        mass_from_force = {("mm", "N"): "t", ("m", "N"): "kg"}.get((length, force))
        if mass_from_force is None and mass is None:
            raise InpUnitsError(
                "Sistema de unidades em {0} nao suportado (comprimento {1}, forca {2}); "
                "suportados: mm-N-t-s e m-N-kg-s.".format(where, length, force))
    if force is not None and mass is not None and mass_from_force != mass:
        raise InpUnitsError("Indicacao de unidades inconsistente em {0}: comprimento {1}, forca {2}, massa {3}.".format(
            where, length, force, mass))
    m = mass if mass is not None else mass_from_force
    if length == "mm" and m == "t":
        system, want_p = "mm-N-t-s", "MPa"
    elif length == "m" and m == "kg":
        system, want_p = "m-N-kg-s", "Pa"
    else:
        raise InpUnitsError(
            "Sistema de unidades em {0} nao suportado (comprimento {1}, forca {2}, massa {3}); "
            "suportados: mm-N-t-s e m-N-kg-s.".format(where, length, force, m))
    if pressure is not None and pressure != want_p:
        raise InpUnitsError("Indicacao de unidades inconsistente em {0}: pressao {1} nao corresponde a {2}.".format(
            where, pressure, system))
    return system


def _parse_list(text: str, where: str) -> str:
    text = re.sub(r"\(.*?\)", " ", text)
    toks = [t for t in re.split(r"[,;\s]+", text) if t.strip()]
    length = force = mass = time = pressure = None
    unknown: List[str] = []
    for t in toks:
        k = _norm(t)
        if not k:
            continue
        if k in ("mm", "millimeter", "millimeters"):
            length = length or "mm"
        elif k in ("m", "meter", "meters"):
            length = length or "m"
        elif k in _FORCE:
            force = force or _FORCE[k]
        elif k in _MASS:
            mass = mass or _MASS[k]
        elif k in ("s", "sec", "second", "seconds"):
            time = time or "s"
        elif k in ("ms",):
            time = time or "ms"
        elif k in _PRESSURE:
            pressure = pressure or _PRESSURE[k]
        elif k in _SKIP:
            continue
        else:
            unknown.append(t)
    if unknown:
        raise InpUnitsError("Indicacao de unidades em {0} com termo nao reconhecido: {1}.".format(where, unknown))
    return _system_from(length, force, mass, time, pressure, where)


def _comment_text(line: str) -> Optional[str]:
    s = line.strip()
    if s.startswith("**"):
        return s[2:].strip()
    return None


def detect_units(path: str) -> Dict:
    """Le o .inp e devolve {'system', 'source', 'indications'}; erro se ambiguo."""
    from inp_parser import expand_includes
    lines, _ = expand_includes(path)
    found: List[Tuple[str, str]] = []
    in_heading = False
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if s.lower().startswith("*heading"):
            in_heading = True
            rest = s.split(",", 1)[1] if "," in s else ""
            if rest and _TRIGGER.search(rest):
                m = _LIST.search(rest)
                if not m:
                    raise InpUnitsError("L{0}: *HEADING menciona unidades sem lista reconhecivel: {1}".format(i + 1, s))
                found.append((_parse_list(m.group(1), "L{0} (*HEADING)".format(i + 1)), "L{0}".format(i + 1)))
            i += 1
            continue
        if s.startswith("*") and not s.startswith("**"):
            in_heading = False
            i += 1
            continue
        text = _comment_text(lines[i])
        if in_heading and text is None and s:
            text = s
        if text is None or not text:
            i += 1
            continue
        where = "L{0}".format(i + 1)
        if re.search(r"see\s+information\s+about\s+units", text, re.IGNORECASE):
            i += 1
            continue
        if re.search(r"about\s+units", text, re.IGNORECASE):
            vals: Dict[str, str] = {}
            j = i + 1
            while j < n and j < i + 30:
                t2 = _comment_text(lines[j])
                if t2 is None:
                    break
                m = re.match(r"(length|mass|timespan|time|force|pressure)\s*:\s*([^\s(]+)", t2, re.IGNORECASE)
                if m:
                    vals[m.group(1).lower()] = m.group(2)
                j += 1
            if "length" not in vals:
                raise InpUnitsError("{0}: bloco 'About units' sem 'Length:'.".format(where))
            length = _LEN.get(_norm(vals["length"]))
            if length is None:
                raise InpUnitsError("{0}: comprimento {1!r} nao reconhecido.".format(where, vals["length"]))
            mass = None
            if "mass" in vals:
                mass = _MASS.get(_norm(vals["mass"]))
                if mass is None:
                    raise InpUnitsError("{0}: massa {1!r} nao reconhecida.".format(where, vals["mass"]))
            force = _FORCE.get(_norm(vals["force"])) if "force" in vals else None
            tk = vals.get("timespan", vals.get("time"))
            time = _TIME.get(_norm(tk)) if tk else None
            press = None
            if "pressure" in vals:
                press = _PRESSURE.get(_norm(vals["pressure"]))
                if press is None:
                    raise InpUnitsError("{0}: pressao {1!r} nao reconhecida.".format(where, vals["pressure"]))
            found.append((_system_from(length, force, mass, time, press, where + " (About units)"), where))
            i = j
            continue
        msi = re.search(r"SI\s*\(\s*(mm|m)\s*\)", text, re.IGNORECASE)
        if msi and not _LIST.search(text):
            found.append(("mm-N-t-s" if msi.group(1).lower() == "mm" else "m-N-kg-s", where))
            i += 1
            continue
        m = _LIST.search(text)
        if m:
            found.append((_parse_list(m.group(1), where), where))
            i += 1
            continue
        if _TRIGGER.search(text):
            raise InpUnitsError(
                "{0}: comentario menciona unidades mas nao foi entendido: {1!r}. "
                "Use '** Unidades: mm, N, MPa, t, s' ou o bloco 'About units' do FreeCAD.".format(where, text))
        i += 1
    systems = sorted({s for s, _ in found})
    if not systems:
        return {"system": TARGET, "source": "sem indicacao; assumido mm-N-t-s", "indications": []}
    if len(systems) > 1:
        raise InpUnitsError("Indicacoes de unidades conflitantes: {0}.".format([(w, s) for s, w in found]))
    return {"system": systems[0], "source": ", ".join(w for _, w in found),
            "indications": [{"line": w, "system": s} for s, w in found]}


def convert_model(model, system: str) -> None:
    """Converte o modelo lido para mm-N-t-s (no proprio objeto)."""
    if system == TARGET:
        return
    f = FACTORS[system]
    L, F, S, R, A = f["length"], f["force"], f["stress"], f["density"], f["accel"]
    for nd in model.nodes.values():
        nd.x *= L
        nd.y *= L
        nd.z *= L
    k_scale = F / L
    for sp in getattr(model, "springs", []):
        if sp.stiffness is not None:
            sp.stiffness *= k_scale
    for mat in model.materials.values():
        if getattr(mat, "has_elastic", False):
            mat.E *= S
        if getattr(mat, "elastic_constants", None):
            kind = getattr(mat, "elastic_type", "ISO")
            if kind == "ENGINEERING CONSTANTS":
                c = list(mat.elastic_constants)
                mat.elastic_constants = [v * S for v in c[:3]] + c[3:6] + [v * S for v in c[6:9]]
            else:
                mat.elastic_constants = [v * S for v in mat.elastic_constants]
        if getattr(mat, "hyper_c10", None) is not None:
            mat.hyper_c10 *= S
            mat.mu = mat.hyper_c10
        if getattr(mat, "hyper_d1", None) not in (None, 0.0):
            mat.hyper_d1 /= S
            mat.lmbda = mat.hyper_d1
        if getattr(mat, "density", None) is not None:
            mat.density *= R
        if getattr(mat, "density_table", None):
            mat.density_table = [(t, v * R) for t, v in mat.density_table]
        if getattr(mat, "k", None):
            mat.k *= f["conductivity"]
        if getattr(mat, "conductivity_table", None):
            mat.conductivity_table = [(t, v * f["conductivity"]) for t, v in mat.conductivity_table]
        if getattr(mat, "specific_heat", None) is not None:
            mat.specific_heat *= f["specific_heat"]
        if getattr(mat, "specific_heat_table", None):
            mat.specific_heat_table = [(t, v * f["specific_heat"]) for t, v in mat.specific_heat_table]
        if getattr(mat, "elastic_table", None):
            kind = getattr(mat, "elastic_type", "ISO")
            new_et = []
            for t, c in mat.elastic_table:
                if kind == "ENGINEERING CONSTANTS":
                    new_et.append((t, [v * S for v in c[:3]] + list(c[3:6]) + [v * S for v in c[6:9]]))
                elif kind in ("ISO", "ISOTROPIC"):
                    new_et.append((t, [c[0] * S] + list(c[1:])))
                else:
                    new_et.append((t, [v * S for v in c]))
            mat.elastic_table = new_et
    seen = set()
    bcs = list(model.initial_boundary) + [b for st in model.steps for b in st.boundary] + list(model.boundary)
    for bc in bcs:
        if id(bc) in seen:
            continue
        seen.add(id(bc))
        if bc.dof in (1, 2, 3):
            bc.value *= L
    for sname_t in list((getattr(model, "solid_section_thickness", {}) or {}).keys()):
        model.solid_section_thickness[sname_t] *= L
    for sh in getattr(model, "shell_sections", []):
        if sh.thickness is not None:
            sh.thickness *= L
    for bm in getattr(model, "beam_sections", []):
        bm.dims = [v * L for v in bm.dims]
    for st in model.steps:
        for cl in st.loads:
            if cl.dof in (4, 5, 6):
                cl.value *= F * L
            else:
                cl.value *= F
        for dl in st.dloads:
            dl.value *= S
        for ds in getattr(st, "dsloads", []):
            ds.value *= S
        for bl in getattr(st, "body_loads", []):
            if bl.kind == "GRAV":
                bl.magnitude *= A
            elif bl.kind == "CENTRIF":
                bl.point = tuple(p * L for p in bl.point)
        for cf in getattr(st, "cfluxes", []):
            cf.value *= f["power"]
        for df in getattr(st, "dfluxes", []):
            df.value *= (f["body_heat_flux"] if df.label.upper() == "BF" else f["heat_flux"])
        for fm in getattr(st, "films", []):
            fm.h *= f["film_coeff"]
    phys = getattr(model, "physical_constants", None)
    if phys and "stefan_boltzmann" in phys:
        phys["stefan_boltzmann"] *= f["stefan_boltzmann"]


def warning_text(system: str) -> str:
    return "Carta recebida em {0}; executando em mm\u2013N\u2013t e resultados gerados em mm\u2013N\u2013t.".format(system)
