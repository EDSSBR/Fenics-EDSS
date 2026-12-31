"""O que o FenicsEDSS implementa de um .inp do CalculiX, e restricoes por config.

Dois conceitos separados:

* Capacidade (fixa no codigo): cartao, parametro, campo de saida ou tipo de
  elemento que o solver sabe calcular. Fora disso o job falha ANTES do solve
  com erro explicito ("nao implementado", exit 2), citando carta, parametro e
  linha, nunca com aproximacao silenciosa (decisao D1, 30/12/2026).
* Restricao (vem do arquivo de configuracao do job, via --restrictions):
  politica que limita ainda mais o que e aceito (tipos de elemento, numero de
  passos, cartoes bloqueados). Sem restricoes, vale tudo o que e implementado.
"""

from __future__ import annotations

import json
from typing import Dict, Iterable, List, Optional, Set, Tuple

from fc_profile import FCProfileError, keyword_params, normalize_keyword


class InpNotImplementedError(FCProfileError):
    """Cartao, parametro ou recurso do .inp que o FenicsEDSS nao implementa (exit 2)."""


class InpRestrictedError(FCProfileError):
    """Recurso implementado, mas bloqueado pelas restricoes da configuracao (exit 2)."""


# Tipos de elemento implementados (Lagrange P1/Q1/P2 do DOLFINx).
SOLID_ELEMENTS = {"C3D4", "C3D6", "C3D8", "C3D10", "C3D20", "C3D20R"}
SHELL_ELEMENTS = {"S3", "S4", "S4R", "S6", "S8", "S8R"}
BEAM_ELEMENTS = {"B31", "B32", "B32R"}
STRUCTURAL_ELEMENTS = SHELL_ELEMENTS | BEAM_ELEMENTS
PLANE_ELEMENTS = {"CPS3", "CPS4", "CPS4R", "CPS6", "CPS8", "CPS8R",
                  "CPE3", "CPE4", "CPE4R", "CPE6", "CPE8", "CPE8R"}
CAX_ELEMENTS = {"CAX3", "CAX4", "CAX4R", "CAX6", "CAX8", "CAX8R"}
IMPLEMENTED_ELEMENTS = SOLID_ELEMENTS | STRUCTURAL_ELEMENTS | PLANE_ELEMENTS | CAX_ELEMENTS
SPRING_ELEMENTS = {"SPRINGA", "SPRING1", "SPRING2"}

# Cartoes interpretados pelo solver.
IMPLEMENTED_KEYWORDS = {
    "NODE", "ELEMENT", "NSET", "ELSET", "SURFACE", "INCLUDE", "HEADING",
    "MATERIAL", "ELASTIC", "DENSITY", "CONDUCTIVITY", "HYPERELASTIC", "PLASTIC",
    "SOLID SECTION", "SHELL SECTION", "BEAM SECTION", "NORMAL", "BOUNDARY", "CLOAD", "DLOAD", "DSLOAD", "AMPLITUDE",
    "EQUATION", "SPRING", "RIGID BODY", "MPC", "TIE", "ORIENTATION", "TRANSFORM",
    "CONTACT PAIR", "SURFACE INTERACTION", "SURFACE BEHAVIOR", "CLEARANCE",
    "STEP", "STATIC", "FREQUENCY", "BUCKLE", "HEAT TRANSFER", "END STEP",
    "DYNAMIC", "MODAL DYNAMIC", "STEADY STATE DYNAMICS", "DAMPING", "MODAL DAMPING",
    "INITIAL CONDITIONS",
    "SPECIFIC HEAT", "EXPANSION", "PHYSICAL CONSTANTS", "INITIAL CONDITIONS",
    "CFLUX", "DFLUX", "FILM", "TEMPERATURE",
    "NODE FILE", "EL FILE", "NODE PRINT", "EL PRINT", "OUTPUT",
}

# Cartoes aceitos somente quando a analise nao depende deles (D1, 30/12/2026):
# - EXPANSION: somente em passo puramente mecanico sem fisica termica;
# - PHYSICAL CONSTANTS: somente sem radiacao/conveccao/fluido (nao entra na
#   estatica linear/NLGEOM nem na conducao estacionaria pura).
IGNORED_KEYWORDS = {
    # Fase 6: *EXPANSION e *PHYSICAL CONSTANTS sao lidos; *EXPANSION entra na
    # estatica com *TEMPERATURE. *RADIATE continua recusado.
}

# Lista estrita de parametros permitidos por carta (D1). Qualquer parametro fora
# desta lista e recusado antes do solve citando carta, parametro e linha.
ALLOWED_PARAMS: Dict[str, Set[str]] = {
    "NODE": {"NSET"},
    "ELEMENT": {"TYPE", "ELSET"},
    "NSET": {"NSET", "GENERATE"},
    "ELSET": {"ELSET", "GENERATE"},
    "SURFACE": {"NAME", "TYPE"},
    "INCLUDE": {"INPUT"},
    "HEADING": set(),
    "MATERIAL": {"NAME"},
    "ELASTIC": {"TYPE"},
    "DENSITY": set(),
    "CONDUCTIVITY": {"TYPE"},
    "HYPERELASTIC": {"NEO HOOKE", "NEO-HOOKE", "NEOHOOKE"},
    "PLASTIC": {"HARDENING"},
    "SOLID SECTION": {"ELSET", "MATERIAL", "ORIENTATION", "OFFSET"},
    "SHELL SECTION": {"ELSET", "MATERIAL", "OFFSET", "ORIENTATION"},
    "BEAM SECTION": {"ELSET", "MATERIAL", "SECTION", "OFFSET1", "OFFSET2"},
    "NORMAL": set(),
    "ORIENTATION": {"NAME", "SYSTEM"},
    "TRANSFORM": {"NSET", "TYPE"},
    "BOUNDARY": {"OP", "AMPLITUDE"},
    "CLOAD": {"OP", "AMPLITUDE"},
    "DLOAD": {"OP", "AMPLITUDE"},
    "DSLOAD": {"OP", "AMPLITUDE"},
    "AMPLITUDE": {"NAME", "TIME", "SHIFTX", "SHIFTY"},
    "EQUATION": {"REMOVE", "REMOVE ALL"},
    "SPRING": {"ELSET"},
    "RIGID BODY": {"NSET", "ELSET", "REF NODE", "ROT NODE"},
    "TIE": {"NAME", "POSITION TOLERANCE", "ADJUST"},
    "CONTACT PAIR": {"INTERACTION", "TYPE", "SMALL SLIDING"},
    "SURFACE INTERACTION": {"NAME"},
    "SURFACE BEHAVIOR": {"PRESSURE-OVERCLOSURE"},
    "CLEARANCE": {"MASTER", "SLAVE", "VALUE"},
    "MPC": set(),
    "STEP": {"NLGEOM", "INC"},
    "STATIC": {"NLGEOM", "DIRECT"},
    "FREQUENCY": {"STORAGE", "SOLVER"},
    "BUCKLE": {"SOLVER"},
    "DYNAMIC": {"DIRECT", "ALPHA", "EXPLICIT", "SOLVER"},
    "MODAL DYNAMIC": {"DIRECT", "SOLVER"},
    "STEADY STATE DYNAMICS": {"HARMONIC", "SOLVER"},
    "DAMPING": {"ALPHA", "BETA"},
    "MODAL DAMPING": {"RAYLEIGH", "MODAL"},
    "INITIAL CONDITIONS": {"TYPE"},
    "HEAT TRANSFER": {"STEADY STATE", "DIRECT"},
    "SPECIFIC HEAT": set(),
    "INITIAL CONDITIONS": {"TYPE"},
    "CFLUX": {"OP", "AMPLITUDE"},
    "DFLUX": {"OP", "AMPLITUDE"},
    "FILM": {"OP", "AMPLITUDE", "FILM AMPLITUDE"},
    "TEMPERATURE": {"OP", "AMPLITUDE"},
    "END STEP": set(),
    "NODE FILE": {"GLOBAL", "OUTPUT"},
    "EL FILE": {"GLOBAL", "NSET"},
    "NODE PRINT": {"NSET", "TOTALS", "GLOBAL", "FREQUENCY"},
    "EL PRINT": {"ELSET", "GLOBAL", "FREQUENCY"},
    "OUTPUT": {"FREQUENCY"},
    "EXPANSION": {"ZERO", "TYPE"},
    "PHYSICAL CONSTANTS": {"ABSOLUTE ZERO", "STEFAN BOLTZMANN", "NEWTON GRAVITY"},
}

# Campos de saida implementados por tipo de analise (validados antes do solve).
IMPLEMENTED_OUTPUT_FIELDS = {
    "static": {"U", "S", "E", "RF", "PRINCIPAL", "VON_MISES", "PEEQ"},
    "frequency": {"U", "S", "E", "RF", "PRINCIPAL", "VON_MISES"},
    "buckle": {"U", "S", "E", "RF", "PRINCIPAL", "VON_MISES"},
    "heat": {"NT", "HFL", "RFL"},
    "dynamic": {"U", "V", "S", "E", "RF", "PRINCIPAL", "VON_MISES", "ENER"},
}

# Fase 11d: saidas extras implementadas so na estatica linear de solidos 3D.
F11D_EXTRA_FIELDS = {"CENT", "EVOL", "THE", "ENER", "ELSE"}
F11D_SOLID_3D = {"C3D4", "C3D6", "C3D8", "C3D10", "C3D20", "C3D20R"}


def f11d_extra_unsupported_reason(model, fld, kind):
    """None se o campo extra e gravado; senao o motivo da recusa (D1)."""
    if fld == "CENT" and kind != "el_print":
        return "CENT so existe no *EL PRINT do CCX 2.23"
    if fld == "THE" and kind != "el_file":
        return "THE so e aceito no *EL FILE"
    if fld == "ENER" and kind not in ("el_print", "el_file"):
        return "ENER so e aceito no *EL PRINT e no *EL FILE"
    if fld == "ELSE" and kind != "el_print":
        return "ELSE so e aceito no *EL PRINT"
    types = {el.type.upper() for el in model.elements.values()}
    if not types or not types <= F11D_SOLID_3D:
        return "implementado apenas para solidos 3D ({0})".format(", ".join(sorted(F11D_SOLID_3D)))
    flags = nlgeom_by_step(model)
    if any(flags):
        return "implementado apenas em estatica linear sem NLGEOM"
    if any(getattr(m, "has_plastic", False) for m in model.materials.values()):
        return "nao implementado com *PLASTIC"
    if getattr(model, "contact_pairs", None):
        return "nao implementado com contato"
    if any(getattr(st, "analysis_type", "static") not in ("static", None) for st in model.steps):
        return "implementado apenas em estatica"
    if fld in ("ENER", "ELSE"):
        if len(model.steps) > 1:
            return "ENER/ELSE em varios passos exige a energia acumulada incremento a incremento, nao implementado"
        if len(model.steps) != 1:
            return "ENER/ELSE implementado apenas em um unico passo"
        if getattr(model, "hyperelastic", False):
            return "ENER/ELSE nao implementado com *HYPERELASTIC"
        from fc_constraints import has_linear_constraints
        if has_linear_constraints(model, model.steps[0]):
            return "ENER/ELSE nao implementado com vinculos lineares (*EQUATION, *SPRING, *RIGID BODY, *TIE, *TRANSFORM)"
    return None


# Cartoes conhecidos do CalculiX que ainda nao estao implementados (inclui CFD e
# eletromagnetismo, recusados pela D3).
NOT_IMPLEMENTED_KEYWORDS = {
    "HYPERFOAM", "CREEP", "VISCO", "USER MATERIAL", "DEFORMATION PLASTICITY",
    "CYCLIC HARDENING", "RATE DEPENDENT", "MOHR COULOMB", "MOHR COULOMB HARDENING",
    "DAMAGE INITIATION", "DEPVAR", "CHANGE PLASTIC", "CORRELATION LENGTH",
    "INITIAL STRAIN INCREASE", "SPECIFIC GAS CONSTANT",
    "NLGEOM",
    "COMPLEX FREQUENCY", "COUPLED TEMPERATURE-DISPLACEMENT", "UNCOUPLED TEMPERATURE-DISPLACEMENT",
    "THERMAL-ELECTRICAL", "ELECTROMAGNETICS", "ELECTRICAL CONDUCTIVITY", "MAGNETIC PERMEABILITY",
    "CFD", "FLUID CONSTANTS", "FLUID SECTION", "MASS FLOW", "NETWORK MPC", "VALUES AT INFINITY",
    "SENSITIVITY", "GREEN", "NO ANALYSIS", "MATRIX ASSEMBLE", "CRACK PROPAGATION", "HCF",
    "CONSTRAINT", "DESIGN RESPONSE", "DESIGN VARIABLES", "FEASIBLE DIRECTION",
    "FILTER", "GEOMETRIC CONSTRAINT", "OBJECTIVE", "ROBUST DESIGN",
    "FRICTION", "GAP",
    "CONTACT DAMPING", "GAP CONDUCTANCE", "GAP HEAT GENERATION",
    "CHANGE CONTACT TYPE", "CHANGE FRICTION", "CHANGE SURFACE BEHAVIOR",
    "CONTACT FILE", "CONTACT OUTPUT", "CONTACT PRINT", "SECTION PRINT",
    "NODE OUTPUT", "ELEMENT OUTPUT",
    "COUPLING", "DISTRIBUTING", "DISTRIBUTING COUPLING",
    "KINEMATIC", "CYCLIC SYMMETRY MODEL", "SELECT CYCLIC SYMMETRY MODES",
    "RADIATE",
    "VIEWFACTOR", "BASE MOTION",
    "NODAL THICKNESS",
    "REFINE MESH", "USE REFINED MESH", "INITIAL MESH",
    "MEMBRANE SECTION", "DASHPOT",
    "MASS", "RESTART", "CHANGE MATERIAL", "CHANGE SOLID SECTION", "MODEL CHANGE",
    "SUBMODEL", "PRE-TENSION SECTION", "DISTRIBUTION", "USER ELEMENT", "USER SECTION",
    "BOUNDARYF", "CONTROLS", "TIME POINTS", "SUBSTRUCTURE GENERATE",
    "SUBSTRUCTURE MATRIX OUTPUT", "RETAINED NODAL DOFS", "GEOMETRIC TOLERANCES",
}

# Formas de *HYPERELASTIC implementadas (parametro do cartao, sem espacos/hifens).
HYPERELASTIC_FORMS = {"NEOHOOKE"}

# Tipos de *DLOAD implementados: pressao uniforme nas faces P1..P6 e GRAV/CENTRIF.
DLOAD_PRESSURE_FACES = {"P1", "P2", "P3", "P4", "P5", "P6"}
SHELL_DLOAD_FACES = {"P", "P1", "P2"}
BEAM_DLOAD_FACES = {"P1", "P2"}
DLOAD_BODY_TYPES = {"GRAV", "CENTRIF"}

RESTRICTION_KEYS = ("element_types", "max_steps", "blocked_keywords")


def nlgeom_by_step(model) -> List[bool]:
    """NLGEOM efetivo de cada passo, como o CalculiX 2.23 (medido em 21/11/2026).

    * NLGEOM so vale no *STEP (no *STATIC o ccx avisa e ignora).
    * Uma vez ligado, continua nos passos seguintes que nao dizem nada.
    * *HYPERELASTIC liga NLGEOM no modelo inteiro ("*INFO reading *HYPERELASTIC:
      nonlinear geometric effects are turned on").
    * NLGEOM=NO depois de um passo nao linear: o ccx faz outra coisa (nao e o
      linear do zero); validate_capabilities recusa esse caso.
    """
    on = bool(getattr(model, "hyperelastic", False))
    flags: List[bool] = []
    for step in model.steps:
        p = getattr(step, "nlgeom_param", None)
        if step.analysis_type in ("frequency", "buckle"):
            flags.append(p == "YES")
            continue
        if p == "YES":
            on = True
        flags.append(on)
    return flags


def parse_restrictions(raw: Optional[str]) -> Dict:
    """Le o JSON de --restrictions (ou devolve {}). Erro se chave desconhecida."""
    if not raw:
        return {}
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("restrictions deve ser um objeto JSON")
    unknown = set(data) - set(RESTRICTION_KEYS)
    if unknown:
        raise ValueError("restrictions: chave desconhecida: {0}".format(sorted(unknown)))
    out: Dict = {}
    if data.get("element_types") is not None:
        et = data["element_types"]
        if not isinstance(et, list) or not all(isinstance(x, str) and x.strip() for x in et):
            raise ValueError("restrictions.element_types deve ser lista de tipos (ex.: ['C3D4'])")
        out["element_types"] = [x.strip().upper() for x in et]
    if data.get("max_steps") is not None:
        ms = data["max_steps"]
        if not isinstance(ms, int) or isinstance(ms, bool) or ms < 1:
            raise ValueError("restrictions.max_steps deve ser inteiro >= 1")
        out["max_steps"] = ms
    if data.get("blocked_keywords") is not None:
        bk = data["blocked_keywords"]
        if not isinstance(bk, list) or not all(isinstance(x, str) and x.strip() for x in bk):
            raise ValueError("restrictions.blocked_keywords deve ser lista de cartoes (ex.: ['DLOAD'])")
        out["blocked_keywords"] = [normalize_keyword("*" + x.lstrip("*")) for x in bk]
    return out


def _param_val(header: str, name: str):
    for p in keyword_params(header):
        k, eq, v = p.partition("=")
        if " ".join(k.strip().upper().split()) == name:
            return v.strip() if eq else ""
    return None


def _has_param(header: str, name: str) -> bool:
    return any(p.split("=", 1)[0].strip().upper() == name for p in keyword_params(header))


def _locate_structural_refusal(model, err: str) -> str:
    """Localiza recusas da F10 que nao citam uma carta reconhecida."""
    rec = getattr(model, "fc_record", None)
    kws = list(rec.keywords) if rec else []
    candidates = []
    low = err.lower()
    if "hiper" in low or "hyperelastic" in low:
        candidates.append("HYPERELASTIC")
    if "*elastic" in low:
        candidates.append("ELASTIC")
    if "mistura" in low or "elementos" in low:
        candidates.append("ELEMENT")
    candidates += ["SHELL SECTION", "BEAM SECTION", "ELEMENT"]
    for card in candidates:
        for ln, h in kws:
            if normalize_keyword(h) == card:
                return "L{0}: *{1}, parametro definicao do modelo estrutural: {2} [origem: L{0}: {3}]".format(
                    ln, card, err, h.strip())
    return err


def _locate_refusal(model, err: str) -> str:
    """Completa mensagens de recusa sem numero de linha com a carta de origem."""
    import re
    if re.search(r"\bL\d+\b", err):
        return err
    rec = model.fc_record
    kws = list(rec.keywords) if rec else []
    cards = []
    for k in sorted(IMPLEMENTED_KEYWORDS | NOT_IMPLEMENTED_KEYWORDS, key=len, reverse=True):
        for m in re.finditer(r"\*" + re.escape(k) + r"(?![A-Z0-9])", err.upper()):
            if not any(m.start() < end and m.end() > start for start, end, _ in cards):
                cards.append((m.start(), m.end(), k))
    cards.sort()

    missing = re.search(r"O \.inp nao tem \*(ELEMENT|STEP)", err)
    if missing:
        # A carta ausente e registrada na primeira carta presente no arquivo.
        ln = kws[0][0] if kws else 1
        present = kws[0][1] if kws else "(arquivo vazio)"
        return "L{0}: {1} Carta ausente: *{2}; parametro obrigatorio: presenca da carta. Inicio do deck: {3}".format(
            ln, err, missing.group(1), present)

    if not cards:
        inferred = None
        if "Malha apenas com molas" in err:
            inferred = "SPRING" if any(normalize_keyword(h) == "SPRING" for _, h in kws) else "ELEMENT"
        elif "Malha com tipos de elemento misturados" in err:
            inferred = "ELEMENT"
        if inferred:
            cards.append((0, 0, inferred))
    if not cards:
        return err

    # Intervalos de linhas de cada passo.
    bounds = []
    start = None
    for ln, h in kws:
        k = normalize_keyword(h)
        if k == "STEP":
            start = ln
        elif k == "END STEP" and start is not None:
            bounds.append((start, ln))
            start = None
    if start is not None:
        bounds.append((start, float("inf")))
    pm = re.search(r"[Pp]asso\s+(\d+)", err)
    interval = None
    if pm and 1 <= int(pm.group(1)) <= len(bounds):
        interval = bounds[int(pm.group(1)) - 1]

    locations = []
    for _, _, k in cards:
        matches = [(ln, h) for ln, h in kws if normalize_keyword(h) == k]
        if interval:
            local = [x for x in matches if interval[0] <= x[0] <= interval[1]]
            if local:
                matches = local
        if matches:
            ln, h = matches[0]
            loc = "L{0}: {1}".format(ln, h.strip())
            if loc not in locations:
                locations.append(loc)
    if not locations:
        return err
    return "{0} [origem: {1}]".format(locations[0].split(":", 1)[0], "; ".join(locations)) + " " + err


def validate_capabilities(model) -> None:
    """Recusa (erro explicito, exit 2) o que o FenicsEDSS nao implementa.

    Valida cartas, parametros (whitelist estrita D1), propriedades, passos,
    elementos e campos de saida ANTES do solve. Junta todos os motivos.
    """
    rec = model.fc_record
    errors: List[str] = []
    keys_seen = []
    nl = nlgeom_by_step(model)
    step_idx = -1

    for lineno, header in rec.keywords:
        key = normalize_keyword(header)
        keys_seen.append(key)
        if key == "STEP":
            step_idx += 1
        if key in IMPLEMENTED_KEYWORDS or key in IGNORED_KEYWORDS:
            pass
        elif key in NOT_IMPLEMENTED_KEYWORDS:
            errors.append("L{0}: *{1} nao implementado no FenicsEDSS. Cartao: {2}".format(
                lineno, key, header.strip()))
            continue
        else:
            errors.append("L{0}: cartao nao reconhecido pelo FenicsEDSS: {1}".format(lineno, header.strip()))
            continue

        allowed = ALLOWED_PARAMS.get(key, set())
        raw_params = keyword_params(header)
        if key == "HYPERELASTIC":
            if not raw_params:
                errors.append("L{0}: *HYPERELASTIC sem forma (o CalculiX usa POLYNOMIAL N=1, Mooney-Rivlin) "
                              "nao implementado; so NEO HOOKE. Cartao: {1}".format(lineno, header.strip()))
                continue
            bad_h = [
                p.partition("=")[0].strip()
                for p in raw_params
                if " ".join(p.partition("=")[0].strip().upper().split()).replace(" ", "").replace("-", "")
                not in HYPERELASTIC_FORMS
            ]
            if bad_h:
                errors.append("L{0}: *HYPERELASTIC {1} nao implementado (so NEO HOOKE). Cartao: {2}".format(
                    lineno, ", ".join(bad_h), header.strip()))
            continue
        for p in raw_params:
            pname, eq, pval = p.partition("=")
            pname_u = " ".join(pname.strip().upper().split())
            pval_u = " ".join(pval.strip().upper().split())
            if pname_u not in allowed:
                errors.append(
                    "L{0}: parametro '{1}' de *{2} nao implementado no FenicsEDSS. Cartao: {3}".format(
                        lineno, pname.strip(), key, header.strip()
                    )
                )
                continue
            if key == "ELASTIC" and pname_u == "TYPE" and pval_u not in (
                    "ISO", "ISOTROPIC", "ORTHO", "ORTHOTROPIC", "ENGINEERING CONSTANTS", "ANISO", "ANISOTROPIC"):
                errors.append("L{0}: *ELASTIC, TYPE={1} nao implementado (tipos aceitos: ISO, ORTHO, "
                              "ENGINEERING CONSTANTS, ANISO).".format(lineno, pval.strip()))
            elif key == "ORIENTATION" and pname_u == "SYSTEM" and not (
                    pval_u.startswith("R") or pval_u.startswith("C")):
                errors.append("L{0}: *ORIENTATION, SYSTEM={1} nao implementado (so RECTANGULAR ou CYLINDRICAL).".format(
                    lineno, pval.strip()))
            elif key == "TRANSFORM" and pname_u == "TYPE" and pval_u not in ("R", "C"):
                errors.append("L{0}: *TRANSFORM, TYPE={1} nao implementado (so R ou C).".format(
                    lineno, pval.strip()))
            elif key == "CONDUCTIVITY" and pname_u == "TYPE" and pval_u not in ("ISO", "ISOTROPIC"):
                errors.append("L{0}: *CONDUCTIVITY, TYPE={1} nao implementado (so isotropica).".format(
                    lineno, pval.strip()))
            elif key == "EXPANSION" and pname_u == "TYPE" and pval_u not in ("ISO", "ISOTROPIC", "ORTHO", "ORTHOTROPIC", "ANISO", "ANISOTROPIC"):
                errors.append("L{0}: *EXPANSION, TYPE={1} nao implementado.".format(lineno, pval.strip()))
            elif key in ("BOUNDARY", "CLOAD", "DLOAD", "DSLOAD"):
                if pname_u == "OP" and pval_u not in ("NEW", "MOD"):
                    errors.append("L{0}: *{1}, OP={2} invalido (use NEW ou MOD).".format(
                        lineno, key, pval.strip()))
                elif pname_u == "AMPLITUDE":
                    if not pval.strip():
                        errors.append("L{0}: *{1}, AMPLITUDE sem nome.".format(lineno, key))
                    elif pval.strip().upper() not in model.amplitudes:
                        errors.append("L{0}: *{1} referencia *AMPLITUDE '{2}' nao definida.".format(
                            lineno, key, pval.strip()))
            elif key == "SURFACE" and pname_u == "TYPE" and pval_u not in ("ELEMENT", "NODE"):
                errors.append("L{0}: *SURFACE, TYPE={1} nao implementado (use ELEMENT ou NODE).".format(
                    lineno, pval.strip()))
            elif key == "AMPLITUDE" and pname_u == "TIME" and pval_u not in ("STEP TIME", "TOTAL TIME"):
                errors.append("L{0}: *AMPLITUDE, TIME={1} nao implementado (use STEP TIME ou TOTAL TIME).".format(
                    lineno, pval.strip()))
            elif key == "STEP":
                if pname_u == "NLGEOM" and eq and pval_u not in ("YES", "NO"):
                    errors.append("L{0}: *STEP, NLGEOM={1} invalido (use YES ou NO).".format(
                        lineno, pval.strip()))
                elif pname_u == "INC":
                    try:
                        inc_v = int(pval.strip())
                        if inc_v < 1:
                            raise ValueError
                    except ValueError:
                        errors.append("L{0}: *STEP, INC={1} invalido (esperado inteiro >= 1).".format(
                            lineno, pval.strip()))

            elif key == "NODE FILE" and pname_u == "OUTPUT":
                _pt = {el.type.upper() for el in model.elements.values()}
                if not (_pt and _pt <= PLANE_ELEMENTS and pval_u in ("2D", "3D")):
                    errors.append(
                        "L{0}: parametro '{1}' de *{2} nao implementado no FenicsEDSS. Cartao: {3}".format(
                            lineno, pname.strip(), key, header.strip()))
            elif key == "OUTPUT" and pname_u == "FREQUENCY" and pval.strip() != "1":
                errors.append("L{0}: *OUTPUT, FREQUENCY={1} nao implementado (so FREQUENCY=1 em estatica linear).".format(
                    lineno, pval.strip()))
            elif key in ("EL PRINT", "EL FILE") and pname_u == "GLOBAL" and pval_u not in ("YES", "NO"):
                errors.append("L{0}: *{1}, GLOBAL={2} invalido (use YES ou NO).".format(
                    lineno, key, pval.strip()))
            elif key in ("NODE PRINT", "NODE FILE") and pname_u == "GLOBAL" and pval_u != "YES":
                errors.append("L{0}: *{1}, GLOBAL={2} nao implementado (so sistema global GLOBAL=YES).".format(
                    lineno, key, pval.strip()))
            elif key in ("EL PRINT", "NODE PRINT") and pname_u == "FREQUENCY":
                try:
                    fv = int(pval.strip())
                    if fv < 0:
                        raise ValueError
                except ValueError:
                    errors.append("L{0}: *{1}, FREQUENCY={2} invalido (esperado inteiro >= 0).".format(
                        lineno, key, pval.strip()))
            elif key == "NODE PRINT" and pname_u == "TOTALS" and pval_u not in ("YES", "NO", "ONLY"):
                errors.append("L{0}: *NODE PRINT, TOTALS={1} invalido.".format(lineno, pval.strip()))
            elif key == "FREQUENCY" and pname_u == "STORAGE" and pval_u not in ("YES", "NO"):
                errors.append("L{0}: *FREQUENCY, STORAGE={1} invalido (use YES ou NO).".format(
                    lineno, pval.strip()))
            elif key in ("FREQUENCY", "BUCKLE") and pname_u == "SOLVER":
                if pval_u == "MATRIXSTORAGE":
                    errors.append("L{0}: *{1}, SOLVER=MATRIXSTORAGE nao implementado.".format(lineno, key))

        if key == "HYPERELASTIC" and not raw_params:
            errors.append("L{0}: *HYPERELASTIC sem forma (o CalculiX usa POLYNOMIAL N=1, Mooney-Rivlin) "
                          "nao implementado; so NEO HOOKE. Cartao: {1}".format(lineno, header.strip()))
        if key == "HEAT TRANSFER" and not _has_param(header, "STEADY STATE") and not _has_param(header, "DIRECT"):
            errors.append("L{0}: *HEAT TRANSFER transiente sem DIRECT nao implementado (o CCX ajusta o incremento "
                          "automaticamente); use DIRECT com incremento fixo. Cartao: {1}".format(lineno, header.strip()))
        if key == "INITIAL CONDITIONS":
            ic_t = " ".join((_param_val(header, "TYPE") or "").upper().split())
            # Fase 7: DISPLACEMENT e VELOCITY sao validados adiante (so em dinamica).
            if ic_t not in ("TEMPERATURE", "DISPLACEMENT", "VELOCITY"):
                errors.append("L{0}: *INITIAL CONDITIONS, TYPE={1} nao implementado (TYPE=TEMPERATURE, DISPLACEMENT ou VELOCITY). Cartao: {2}".format(
                    lineno, ic_t or "(ausente)", header.strip()))

    if "PHYSICAL CONSTANTS" in keys_seen and any(
        k in ("RADIATE", "VIEWFACTOR", "CFD", "FLUID SECTION", "FLUID CONSTANTS")
        for k in keys_seen
    ):
        errors.append("*PHYSICAL CONSTANTS em analise que depende de constantes fisicas nao implementado.")

    types = sorted({el.type.upper() for el in model.elements.values()})
    sp_elems = getattr(model, "spring_elements", {}) or {}
    elem_lines = getattr(model, "element_lines", {}) or {}
    if not types and not sp_elems:
        errors.append("O .inp nao tem *ELEMENT.")
    if not types and sp_elems:
        errors.append("Malha apenas com molas (sem elementos solidos C3D4/C3D8/C3D10) ainda nao implementada.")
    for t in types:
        if t not in IMPLEMENTED_ELEMENTS:
            ln = elem_lines.get(t)
            prefix = "L{0}: *ELEMENT, TYPE={1}: ".format(ln, t) if ln else ""
            errors.append("{0}elemento {1} nao implementado no FenicsEDSS (implementados: {2}).".format(
                prefix, t, sorted(IMPLEMENTED_ELEMENTS)))
    if len(types) > 1:
        errors.append("Malha com tipos de elemento misturados nao implementada: {0}.".format(types))

    for mat in model.materials.values():
        if getattr(mat, "elastic_temp_dependent", False):
            # Fase 4: sem campo de temperatura (*TEMPERATURE / *INITIAL CONDITIONS), o CCX 2.23
            # usa as constantes da primeira temperatura da tabela (medido em 30/12/2026).
            # Com campo de temperatura, a interpolacao fica para a Fase 6.
            if _deck_has_temperature_field(model) and getattr(mat, "elastic_type", "ISO") not in ("ISO", "ISOTROPIC"):
                errors.append("L{0}: *ELASTIC, TYPE={1} do material {2} dependente de temperatura com campo de temperatura "
                              "(*TEMPERATURE/*INITIAL CONDITIONS) nao implementado (Fase 6).".format(
                                  mat.elastic_line, getattr(mat, "elastic_type", ""), mat.name))
            elif not _deck_has_temperature_field(model):
                model.phase4_warnings = getattr(model, "phase4_warnings", [])
                w = ("AVISO: *ELASTIC do material {0} (L{1}) dependente de temperatura, sem *TEMPERATURE/"
                     "*INITIAL CONDITIONS; como o CCX 2.23, usando as constantes da primeira temperatura "
                     "da tabela.".format(mat.name, mat.elastic_line))
                if w not in model.phase4_warnings:
                    model.phase4_warnings.append(w)
        if getattr(mat, "density_temp_dependent", False):
            errors.append("L{0}: *DENSITY do material {1} dependente de temperatura ({2} linhas de dados "
                          "ou coluna de temperatura) nao implementado; informe uma densidade constante.".format(
                              mat.density_line, mat.name, mat.density_n_lines))
        if getattr(mat, "density_params", None):
            errors.append("L{0}: parametro de *DENSITY do material {1} nao implementado: {2}".format(
                mat.density_line, mat.name, mat.density_params))
        if getattr(mat, "density_line", 0) and mat.density is None:
            errors.append("L{0}: *DENSITY do material {1} sem linha de dados.".format(mat.density_line, mat.name))
        if getattr(mat, "hyperelastic", False) and getattr(mat, "hyper_n_lines", 0) > 1:
            errors.append("L{0}: *HYPERELASTIC do material {1} com {2} linhas (dependente de temperatura) "
                          "nao implementado.".format(mat.hyper_line, mat.name, mat.hyper_n_lines))
        if getattr(mat, "has_plastic", False):
            pl = mat.plastic_line
            if mat.plastic_hardening != "ISOTROPIC":
                errors.append(
                    "L{0}: *PLASTIC, HARDENING={1} nao implementado (suportado apenas HARDENING=ISOTROPIC).".format(
                        pl, mat.plastic_hardening
                    )
                )
            if mat.plastic_temp_dependent:
                errors.append(
                    "L{0}: *PLASTIC do material {1} dependente de temperatura nao implementado.".format(pl, mat.name)
                )
            if mat.plastic_invalid_reason:
                errors.append(mat.plastic_invalid_reason)
            elif not mat.plastic_table:
                errors.append("L{0}: *PLASTIC do material {1} sem dados (tabela vazia).".format(pl, mat.name))
            else:
                sy0, ep0 = mat.plastic_table[0]
                if abs(ep0) > 1e-12:
                    errors.append(
                        "L{0}: *PLASTIC do material {1} exige deformacao plastica inicial 0.0 (lido {2}).".format(
                            pl, mat.name, ep0
                        )
                    )
                if sy0 <= 0.0:
                    errors.append(
                        "L{0}: *PLASTIC do material {1} exige tensao de escoamento inicial positiva (lido {2}).".format(
                            pl, mat.name, sy0
                        )
                    )
                for idx_p in range(1, len(mat.plastic_table)):
                    sy_prev, ep_prev = mat.plastic_table[idx_p - 1]
                    sy_cur, ep_cur = mat.plastic_table[idx_p]
                    if ep_cur <= ep_prev:
                        errors.append(
                            "L{0}: *PLASTIC do material {1} com deformacao plastica nao crescente "
                            "({2} <= {3}; multiplas curvas de temperatura ou tabela invalida).".format(
                                pl, mat.name, ep_cur, ep_prev
                            )
                        )
                        break
                    if sy_cur < sy_prev:
                        errors.append(
                            "L{0}: *PLASTIC do material {1} com amolecimento (tensao {2} < {3}) nao implementado.".format(
                                pl, mat.name, sy_cur, sy_prev
                            )
                        )
                        break
            if not mat.has_elastic:
                errors.append("L{0}: *PLASTIC exige *ELASTIC no material {1}.".format(pl, mat.name))
            elif getattr(mat, "elastic_type", "ISO") not in ("ISO", "ISOTROPIC"):
                errors.append(
                    "L{0}: *PLASTIC com *ELASTIC, TYPE={1} nao implementado (suportado apenas *ELASTIC isotropico).".format(
                        pl, mat.elastic_type
                    )
                )
            if getattr(mat, "hyperelastic", False):
                errors.append("L{0}: *PLASTIC combinado com *HYPERELASTIC nao implementado.".format(pl))

    on = bool(getattr(model, "hyperelastic", False))
    for n, step in enumerate(model.steps, start=1):
        p = getattr(step, "nlgeom_param", None)
        if p == "NO" and on:
            errors.append("Passo {0}: NLGEOM=NO depois de passo nao linear{1} nao implementado "
                          "(o CalculiX nao volta ao linear do zero).".format(
                              n, " (o *HYPERELASTIC liga NLGEOM)" if model.hyperelastic else ""))
        if p == "YES":
            on = True

    has_plastic = any(getattr(m, "has_plastic", False) for m in model.materials.values())
    if has_plastic:
        for n, (step, is_nl) in enumerate(zip(model.steps, nl), start=1):
            if is_nl:
                errors.append(
                    "Passo {0}: *PLASTIC combinado com NLGEOM nao implementado "
                    "(plasticidade J2 implementada para pequenas deformacoes; remova NLGEOM).".format(n)
                )
            if getattr(step, "equations", None) or getattr(model, "equations", None):
                errors.append("Passo {0}: *EQUATION com *PLASTIC nao implementado.".format(n))
            if getattr(model, "mpcs", None):
                errors.append("Passo {0}: *MPC com *PLASTIC nao implementado.".format(n))
            if getattr(model, "rigid_bodies", None):
                errors.append("Passo {0}: *RIGID BODY com *PLASTIC nao implementado.".format(n))
            if getattr(model, "springs", None):
                errors.append("Passo {0}: *SPRING com *PLASTIC nao implementado.".format(n))

    for n, (step, is_nl) in enumerate(zip(model.steps, nl), start=1):
        if is_nl and step.dloads:
            errors.append("Passo {0}: *DLOAD com NLGEOM nao implementado (no CalculiX a pressao "
                          "acompanha a deformacao, carga seguidora).".format(n))
        if is_nl and getattr(step, "dsloads", None):
            errors.append("Passo {0}: *DSLOAD com NLGEOM nao implementado (no CalculiX a pressao "
                          "acompanha a deformacao, carga seguidora).".format(n))
        if is_nl and getattr(step, "body_loads", None):
            errors.append("Passo {0}: *DLOAD GRAV/CENTRIF com NLGEOM nao implementado (no CalculiX a "
                          "forca centrifuga usa a configuracao deformada).".format(n))
        if is_nl:
            # Fase 8: *AMPLITUDE em *CLOAD/*BOUNDARY agora e aceita sob NLGEOM.
            # Vinculos F2 (*EQUATION, *MPC, *RIGID BODY, *SPRING) continuam recusados sob NLGEOM (D1).
            if getattr(step, "equations", None) or getattr(model, "equations", None):
                errors.append("Passo {0}: *EQUATION com NLGEOM nao implementado.".format(n))
            if getattr(model, "mpcs", None):
                errors.append("Passo {0}: *MPC com NLGEOM nao implementado.".format(n))
            if getattr(model, "rigid_bodies", None):
                errors.append("Passo {0}: *RIGID BODY com NLGEOM nao implementado.".format(n))
            if getattr(model, "springs", None):
                errors.append("Passo {0}: *SPRING com NLGEOM nao implementado.".format(n))
            # *TRANSFORM + *BOUNDARY parcial sob NLGEOM: so aceita quando os 3 DOFs locais (1,2,3) estao prescritos.
            if getattr(model, "transforms", None):
                from fc_constraints import transform_node_map
                tnodes = transform_node_map(model)
                bc_dofs_by_node = {}
                for bc in list(getattr(model, "initial_boundary", [])) + list(step.boundary):
                    if int(bc.node) in tnodes and 1 <= int(bc.dof) <= 3:
                        bc_dofs_by_node.setdefault(int(bc.node), set()).add(int(bc.dof))
                partial_t = sorted(nd for nd, ds in bc_dofs_by_node.items() if ds != {1, 2, 3})
                if partial_t:
                    errors.append(
                        "Passo {0}: *BOUNDARY parcial em no com *TRANSFORM sob NLGEOM nao implementado "
                        "(nos: {1}; prescreva os 3 DOFs locais 1,2,3 ou remova NLGEOM).".format(
                            n, partial_t[:5]
                        )
                    )
        if is_nl and step.analysis_type == "heat":
            errors.append("Passo {0}: NLGEOM em passo termico nao implementado.".format(n))

    kinds = {s.analysis_type for s in model.steps}
    if "heat" in kinds and (kinds - {"heat"}):
        errors.append("Passos mecanicos e termicos no mesmo deck nao implementados (acoplamento).")
    if not model.steps:
        errors.append("O .inp nao tem *STEP (o CalculiX exige ao menos um passo).")

    is_shell_model = bool(types) and all(t in SHELL_ELEMENTS for t in types)
    is_beam_model = bool(types) and all(t in BEAM_ELEMENTS for t in types)
    is_struct_model = is_shell_model or is_beam_model

    for n, step in enumerate(model.steps, start=1):
        for dl in step.dloads:
            if is_shell_model:
                if dl.face not in SHELL_DLOAD_FACES:
                    errors.append("Passo {0}: *DLOAD tipo {1} nao implementado para cascas (use P, P1, P2 ou GRAV).".format(
                        n, dl.face))
            elif is_beam_model:
                if dl.face not in BEAM_DLOAD_FACES:
                    errors.append("Passo {0}: *DLOAD tipo {1} nao implementado para vigas (use P1, P2 ou GRAV).".format(
                        n, dl.face))
            elif dl.face not in DLOAD_PRESSURE_FACES:
                errors.append("Passo {0}: *DLOAD tipo {1} nao implementado (so pressao P1..P6, GRAV e CENTRIF).".format(
                    n, dl.face))
        for ds in getattr(step, "dsloads", []):
            if ds.kind != "P":
                errors.append("L{0}: *DSLOAD tipo '{1}' nao implementado (so pressao P).".format(
                    ds.line, ds.kind))
        if step.analysis_type == "heat" and getattr(step, "body_loads", None):
            errors.append("Passo {0}: *DLOAD GRAV/CENTRIF em passo termico nao implementado.".format(n))
        if step.analysis_type == "heat" and (step.loads or step.dloads or getattr(step, "dsloads", None)):
            errors.append("Passo {0}: carga mecanica em passo termico nao implementada.".format(n))

    # Tetraedros C3D4/C3D10 tem somente as faces S1..S4 (P1..P4 em *DLOAD).
    face_elsets = {name.upper(): ids for name, ids in model.elsets.items()}

    def _tetra_targets(ref):
        txt = str(ref).strip()
        if txt.lstrip("-").isdigit():
            candidates = [int(txt)]
        else:
            candidates = face_elsets.get(txt.upper(), [])
        for e in candidates:
            el = model.elements.get(int(e))
            if el is not None and el.type.upper() in ("C3D4", "C3D10"):
                yield int(e), el.type.upper()

    for sf in getattr(model, "surfaces", {}).values():
        if sf.surf_type != "ELEMENT":
            continue
        for target, flabel in sf.faces:
            fl = flabel.upper()
            if fl in ("S1", "S2", "S3", "S4"):
                continue
            for eid, et in _tetra_targets(target):
                errors.append(
                    "L{0}: *SURFACE '{1}' face '{2}' invalida para o elemento {3} ({4}); "
                    "tetraedros aceitam somente S1..S4.".format(sf.line, sf.name, flabel, eid, et)
                )
                break

    for n, step in enumerate(model.steps, start=1):
        for dl in step.dloads:
            if dl.face in ("P5", "P6"):
                for eid, et in _tetra_targets(dl.elset):
                    errors.append(
                        "Passo {0}: *DLOAD tipo {1} invalido para o elemento {2} ({3}); "
                        "tetraedros aceitam somente P1..P4.".format(n, dl.face, eid, et)
                    )
                    break

    # Fase 6: coerencia das cartas termicas com o tipo de passo (D1).
    for n, step in enumerate(model.steps, start=1):
        is_heat = step.analysis_type == "heat"
        for attr, card in (("cfluxes", "CFLUX"), ("dfluxes", "DFLUX"), ("films", "FILM")):
            for item in getattr(step, attr, []) or []:
                if not is_heat:
                    errors.append("L{0}: *{1} em passo que nao e *HEAT TRANSFER nao implementado.".format(
                        getattr(item, "line", 0), card))
        for item in getattr(step, "temperatures", []) or []:
            if is_heat:
                errors.append("L{0}: *TEMPERATURE em passo *HEAT TRANSFER nao implementado (use *BOUNDARY no dof 11).".format(
                    getattr(item, "line", 0)))
        if is_heat and not step.heat_steady:
            for bc in step.boundary:
                if getattr(bc, "amplitude", None):
                    errors.append("Passo {0}: *BOUNDARY com AMPLITUDE em *HEAT TRANSFER transiente nao implementado.".format(n))
    if any(st.analysis_type == "heat" and not st.heat_steady for st in model.steps):
        for mat in model.materials.values():
            if getattr(mat, "specific_heat", None) is None or float(mat.specific_heat) <= 0.0:
                errors.append("L{0}: material {1} sem *SPECIFIC HEAT valido; exigido em *HEAT TRANSFER transiente.".format(
                    getattr(mat, "specific_heat_line", 0), mat.name))
            if getattr(mat, "density", None) is None:
                errors.append("Material {0} sem *DENSITY; exigido em *HEAT TRANSFER transiente (sem densidade padrao).".format(
                    mat.name))

    # Integracao F8 com F5/F6/F7: recusar combinacoes que ignorariam efeitos silenciosamente.
    thermal_effect = any(
        getattr(m, "has_expansion", False)
        or (getattr(m, "elastic_temp_dependent", False) and len(getattr(m, "elastic_table", []) or []) > 1)
        for m in model.materials.values()
    )
    has_temperature_before = False
    for n, (step, is_nl) in enumerate(zip(model.steps, nl), start=1):
        if getattr(step, "temperature_op_new", False):
            has_temperature_before = False
        if getattr(step, "temperatures", None):
            has_temperature_before = True
        if step.analysis_type == "static" and (is_nl or has_plastic) and thermal_effect and has_temperature_before:
            errors.append(
                "L{0}: passo {1}: *TEMPERATURE com carga termica ou *ELASTIC dependente de temperatura "
                "nao implementado com NLGEOM ou *PLASTIC (use estatica linear).".format(step.line, n)
            )
        if has_plastic and step.analysis_type in ("dynamic", "modal dynamic", "steady state dynamics", "frequency", "buckle"):
            errors.append(
                "L{0}: passo {1}: *PLASTIC em analise {2} nao implementado "
                "(plasticidade J2 implementada apenas para *STATIC).".format(step.line, n, step.analysis_type)
            )

    # Fase 9: validacao de *TIE (superficies existentes e mestra TYPE=ELEMENT).
    surfs_up = {k.upper(): v for k, v in getattr(model, "surfaces", {}).items()}
    for tie in getattr(model, "ties", []) or []:
        s_sf = surfs_up.get(tie.slave_surface.upper())
        m_sf = surfs_up.get(tie.master_surface.upper())
        if s_sf is None:
            errors.append(
                "L{0}: *TIE '{1}' referencia superficie escrava inexistente '{2}'.".format(
                    tie.line, tie.name, tie.slave_surface
                )
            )
        if m_sf is None:
            errors.append(
                "L{0}: *TIE '{1}' referencia superficie mestra inexistente '{2}'.".format(
                    tie.line, tie.name, tie.master_surface
                )
            )
        elif m_sf.surf_type != "ELEMENT":
            errors.append(
                "L{0}: *TIE '{1}' exige superficie mestra TYPE=ELEMENT ('{2}' e TYPE={3}).".format(
                    tie.line, tie.name, tie.master_surface, m_sf.surf_type
                )
            )

    # *STATIC, DIRECT so e aceito em passos incrementais: *CONTACT PAIR (F9) ou NLGEOM/*PLASTIC (F8) (D1).
    _has_contact = bool(getattr(model, "contact_pairs", None) or [])
    _has_plastic = any(getattr(m, "has_plastic", False) for m in model.materials.values())
    for idx, st in enumerate(model.steps):
        _nl = bool(nl[idx]) if idx < len(nl) else False
        if (st.analysis_type == "static" and getattr(st, "static_direct", False)
                and not (_has_contact or _nl or _has_plastic)):
            errors.append(
                "L{0}: *STATIC parametro 'DIRECT' nao implementado para estatica linear "
                "(somente em passos incrementais de contato, NLGEOM ou *PLASTIC).".format(st.line)
            )

    # Fase 9: validacao de *CONTACT PAIR, *SURFACE INTERACTION/BEHAVIOR e *CLEARANCE (D1).
    c_pairs = getattr(model, "contact_pairs", []) or []
    s_inters = {k.upper(): v for k, v in getattr(model, "surface_interactions", {}).items()}
    if c_pairs:
        non_static = [
            (idx + 1, st.analysis_type)
            for idx, st in enumerate(model.steps)
            if st.analysis_type != "static"
        ]
        if non_static:
            errors.append(
                "Passo {0}: *CONTACT PAIR nao implementado para analise '{1}' "
                "(somente *STATIC nesta fase).".format(non_static[0][0], non_static[0][1])
            )
    for cp in c_pairs:
        if cp.pair_type != "NODE TO SURFACE":
            errors.append(
                "L{0}: *CONTACT PAIR TYPE={1} nao implementado no FenicsEDSS "
                "(somente TYPE=NODE TO SURFACE).".format(cp.line, cp.pair_type)
            )
        s_sf = surfs_up.get(cp.slave_surface.upper())
        m_sf = surfs_up.get(cp.master_surface.upper())
        if s_sf is None:
            errors.append(
                "L{0}: *CONTACT PAIR referencia superficie escrava inexistente '{1}'.".format(
                    cp.line, cp.slave_surface
                )
            )
        if m_sf is None:
            errors.append(
                "L{0}: *CONTACT PAIR referencia superficie mestra inexistente '{1}'.".format(
                    cp.line, cp.master_surface
                )
            )
        elif m_sf.surf_type != "ELEMENT":
            errors.append(
                "L{0}: *CONTACT PAIR exige superficie mestra TYPE=ELEMENT ('{1}' e TYPE={2}).".format(
                    cp.line, cp.master_surface, m_sf.surf_type
                )
            )
        si = s_inters.get(cp.interaction.upper())
        if si is None:
            errors.append(
                "L{0}: *CONTACT PAIR referencia *SURFACE INTERACTION inexistente '{1}'.".format(
                    cp.line, cp.interaction
                )
            )
        elif si.behavior is None:
            errors.append(
                "L{0}: *SURFACE INTERACTION '{1}' sem *SURFACE BEHAVIOR.".format(si.line, si.name)
            )
        else:
            po = si.behavior.pressure_overclosure.upper()
            if po not in ("LINEAR", "EXPONENTIAL"):
                errors.append(
                    "L{0}: *SURFACE BEHAVIOR PRESSURE-OVERCLOSURE={1} nao implementado no FenicsEDSS "
                    "(implementados: LINEAR e EXPONENTIAL).".format(si.behavior.line, po)
                )
            elif po == "LINEAR":
                if not si.behavior.values or si.behavior.values[0] <= 0.0:
                    # CCX 2.23 usa K = 50*E com aviso; o padrao e aplicado em fc_contact (com aviso no log).
                    pass
            elif po == "EXPONENTIAL":
                if len(si.behavior.values) < 2 or si.behavior.values[0] <= 0.0 or si.behavior.values[1] <= 0.0:
                    errors.append(
                        "L{0}: *SURFACE BEHAVIOR EXPONENTIAL exige c0 > 0 e p0 > 0.".format(si.behavior.line)
                    )
    pair_keys = {(cp.slave_surface.upper(), cp.master_surface.upper()) for cp in c_pairs}
    for cl_s in getattr(model, "clearances", []) or []:
        if (cl_s.slave_surface.upper(), cl_s.master_surface.upper()) not in pair_keys:
            errors.append(
                "L{0}: *CLEARANCE (SLAVE={1}, MASTER={2}) nao corresponde a nenhum *CONTACT PAIR.".format(
                    cl_s.line, cl_s.slave_surface, cl_s.master_surface
                )
            )

    # Validacao dos campos de saida ANTES do solve (D1).
    if kinds and not ("heat" in kinds and (kinds - {"heat"})):
        akind = "heat" if kinds == {"heat"} else "static"
        if kinds & {"dynamic", "modal dynamic", "steady state dynamics"} and not (kinds - {"dynamic", "modal dynamic", "steady state dynamics", "frequency"}):
            akind = "dynamic"
        allowed_fields = IMPLEMENTED_OUTPUT_FIELDS.get(akind, set())
        kind_label = "termica" if akind == "heat" else "mecanica"
        kind_card = {
            "node_file": "NODE FILE",
            "el_file": "EL FILE",
            "node_print": "NODE PRINT",
            "el_print": "EL PRINT",
        }
        for req in rec.requests:
            cname = kind_card.get(req.kind, req.kind.upper())
            for fld in req.fields:
                if akind == "dynamic" and req.kind == "node_print" and fld == "ENER":
                    # CCX 2.23: "*WARNING reading *NODE PRINT: label not applicable or unknown", nao fatal.
                    model.phase4_warnings = getattr(model, "phase4_warnings", [])
                    w = ("AVISO: L{0}: campo 'ENER' em *NODE PRINT nao se aplica a nos; ignorado, como no "
                         "CCX 2.23 (label not applicable or unknown). ENER e grandeza de elemento."
                         .format(req.line))
                    if w not in model.phase4_warnings:
                        model.phase4_warnings.append(w)
                    continue
                _pt = {el.type.upper() for el in model.elements.values()}
                if fld == "NOE" and _pt and _pt <= PLANE_ELEMENTS:
                    # NOE: tensoes extrapoladas aos nos no .dat/.frd do CCX; nao altera a solucao.
                    # O Fenics-EDSS grava S medio por elemento no VTU.
                    continue
                if fld in F11D_EXTRA_FIELDS and akind == "static":
                    why = f11d_extra_unsupported_reason(model, fld, req.kind)
                    if why is None:
                        continue
                    errors.append("L{0}: campo de saida '{1}' em *{2} nao implementado: {3}.".format(
                        req.line, fld, cname, why))
                    continue
                if fld not in allowed_fields:
                    errors.append(
                        "L{0}: campo de saida '{1}' em *{2} nao implementado para analise {3} "
                        "(suportados: {4}).".format(
                            req.line, fld, cname, kind_label, sorted(allowed_fields)
                        )
                    )

    # Validacao da Fase 5: *FREQUENCY e *BUCKLE (D1)
    for n, (step, is_nl) in enumerate(zip(model.steps, nl), start=1):
        if step.analysis_type == "frequency":
            if is_nl:
                errors.append("L{0}: passo {1}: *FREQUENCY com NLGEOM nao implementado (use analise modal linear).".format(
                    step.frequency_line or step.line, n))
            if getattr(model, "hyperelastic", False):
                errors.append("L{0}: passo {1}: *FREQUENCY com *HYPERELASTIC nao implementado.".format(
                    step.frequency_line or step.line, n))
            if step.frequency_n_modes is None or step.frequency_n_modes < 1:
                errors.append("L{0}: passo {1}: *FREQUENCY exige numero inteiro de modos >= 1 na linha de dados.".format(
                    step.frequency_line or step.line, n))
            if step.frequency_f_min is not None and step.frequency_f_min < 0.0:
                errors.append("L{0}: passo {1}: *FREQUENCY frequencia minima negativa ({2}) invalida.".format(
                    step.frequency_line or step.line, n, step.frequency_f_min))
            if step.frequency_f_max is not None and step.frequency_f_max <= 0.0:
                errors.append("L{0}: passo {1}: *FREQUENCY frequencia maxima ({2}) deve ser > 0.".format(
                    step.frequency_line or step.line, n, step.frequency_f_max))
            if (step.frequency_f_min is not None and step.frequency_f_max is not None
                    and step.frequency_f_min >= step.frequency_f_max):
                errors.append("L{0}: passo {1}: *FREQUENCY faixa invalida (f_min={2} >= f_max={3}).".format(
                    step.frequency_line or step.line, n, step.frequency_f_min, step.frequency_f_max))
            for mat in model.materials.values():
                if mat.density is not None and mat.density <= 0.0:
                    errors.append("L{0}: *DENSITY do material {1} deve ser > 0 para *FREQUENCY (valor={2}).".format(
                        mat.density_line, mat.name, mat.density))
        elif step.analysis_type == "buckle":
            if is_nl:
                errors.append("L{0}: passo {1}: *BUCKLE com NLGEOM nao implementado (flambagem linear).".format(
                    step.buckle_line or step.line, n))
            if getattr(model, "hyperelastic", False):
                errors.append("L{0}: passo {1}: *BUCKLE com *HYPERELASTIC nao implementado.".format(
                    step.buckle_line or step.line, n))
            if step.buckle_n_modes is None or step.buckle_n_modes < 1:
                errors.append("L{0}: passo {1}: *BUCKLE exige numero inteiro de modos >= 1 na linha de dados.".format(
                    step.buckle_line or step.line, n))
            if step.buckle_accuracy is not None and step.buckle_accuracy <= 0.0:
                errors.append("L{0}: passo {1}: *BUCKLE precisao ({2}) deve ser > 0.".format(
                    step.buckle_line or step.line, n, step.buckle_accuracy))

    # Validacao da Fase 2: *EQUATION, *SPRING, *RIGID BODY, *MPC (D1)
    has_nl = any(nl)
    has_heat = "heat" in kinds

    for mpc in getattr(model, "mpcs", []):
        if mpc.kind in ("PLANE", "STRAIGHT", "BEAM"):
            errors.append(
                "L{0}: *MPC tipo '{1}' e nao linear no CalculiX 2.23 (sec. 7.92) e ativa NLGEOM; "
                "nao implementado na estatica linear (previsto para Fase 8).".format(mpc.line, mpc.kind)
            )
        elif mpc.kind == "MEANROT":
            errors.append(
                "L{0}: *MPC tipo 'MEANROT' ainda nao implementado no FenicsEDSS.".format(mpc.line)
            )
        else:
            errors.append(
                "L{0}: *MPC tipo '{1}' (user/nao linear) nao implementado no FenicsEDSS.".format(mpc.line, mpc.kind)
            )

    eqs = getattr(model, "equations", [])
    if eqs:
        if has_nl:
            errors.append("*EQUATION com NLGEOM nao implementado (use estatica linear).")
        if has_heat:
            errors.append("*EQUATION em passo termico nao implementado (apenas estatica linear).")
        for eq in eqs:
            if not eq.terms:
                errors.append("L{0}: *EQUATION sem termos.".format(eq.line))
                continue
            if abs(eq.terms[0][2]) == 0.0:
                errors.append("L{0}: *EQUATION com coeficiente nulo no 1o termo (DOF dependente).".format(eq.line))
            for ntok, dof_v, _ in eq.terms:
                if dof_v not in (1, 2, 3):
                    errors.append("L{0}: *EQUATION DOF {1} nao implementado (apenas translacoes 1, 2, 3).".format(
                        eq.line, dof_v))
                if ntok.lstrip("+-").isdigit():
                    if int(ntok) not in model.nodes:
                        errors.append("L{0}: *EQUATION referencia no inexistente {1}.".format(eq.line, ntok))
                else:
                    if not any(k.upper() == ntok.upper() for k in model.nsets):
                        errors.append("L{0}: *EQUATION referencia NSET inexistente '{1}'.".format(eq.line, ntok))

    springs = getattr(model, "springs", [])
    if sp_elems or springs:
        if has_nl:
            errors.append("*SPRING com NLGEOM nao implementado (use estatica linear).")
        if has_heat:
            errors.append("*SPRING em passo termico nao implementado.")
        elsets_up = {k.upper(): v for k, v in model.elsets.items()}
        covered_sp = set()
        for sp in springs:
            if not sp.elset:
                errors.append("L{0}: *SPRING exige parametro ELSET.".format(sp.line))
                continue
            if sp.elset.upper() not in elsets_up:
                errors.append("L{0}: *SPRING referencia ELSET inexistente '{1}'.".format(sp.line, sp.elset))
                continue
            if sp.temp_dependent:
                errors.append("L{0}: *SPRING dependente de temperatura ({1} linhas ou coluna de temperatura) nao implementado (D10).".format(
                    sp.line, sp.n_lines))
            if sp.stiffness is None:
                errors.append("L{0}: *SPRING sem rigidez linear valida.".format(sp.line))
            elif sp.stiffness < 0.0:
                errors.append("L{0}: *SPRING com rigidez negativa ({1}) nao suportada.".format(sp.line, sp.stiffness))
            eids = elsets_up[sp.elset.upper()]
            sp_types = set()
            for eid in eids:
                if eid not in sp_elems:
                    errors.append("L{0}: *SPRING ELSET='{1}' contem elemento {2} que nao e mola (SPRINGA/1/2).".format(
                        sp.line, sp.elset, eid))
                else:
                    sp_types.add(sp_elems[eid].type.upper())
                    covered_sp.add(eid)
            for st in sp_types:
                if st == "SPRING1":
                    if sp.dof1 not in (1, 2, 3) or sp.dof2 is not None:
                        errors.append("L{0}: *SPRING para SPRING1 exige 1 DOF (1..3) na linha de dados.".format(sp.line))
                elif st == "SPRING2":
                    if sp.dof1 not in (1, 2, 3) or sp.dof2 not in (1, 2, 3):
                        errors.append("L{0}: *SPRING para SPRING2 exige 2 DOFs (1..3) na linha de dados.".format(sp.line))
                elif st == "SPRINGA":
                    if sp.dof1 is not None or sp.dof2 is not None:
                        errors.append("L{0}: *SPRING para SPRINGA nao deve informar DOFs (linha em branco + rigidez real com ponto decimal).".format(sp.line))
        for eid, sel in sp_elems.items():
            if eid not in covered_sp:
                errors.append("Elemento mola {0} ({1}) sem carta *SPRING associada.".format(eid, sel.type))
            for nid in sel.nodes:
                if nid not in model.nodes:
                    errors.append("Elemento mola {0} referencia no inexistente {1}.".format(eid, nid))
            if sel.type.upper() == "SPRINGA" and len(sel.nodes) == 2 and sel.nodes[0] in model.nodes and sel.nodes[1] in model.nodes:
                n1, n2 = model.nodes[sel.nodes[0]], model.nodes[sel.nodes[1]]
                dx, dy, dz = n2.x - n1.x, n2.y - n1.y, n2.z - n1.z
                if dx*dx + dy*dy + dz*dz <= 1e-24:
                    errors.append("Elemento SPRINGA {0} tem comprimento nulo (nos {1} e {2} coincidentes).".format(
                        eid, sel.nodes[0], sel.nodes[1]))

    rbs = getattr(model, "rigid_bodies", [])
    if rbs:
        if has_nl:
            errors.append("*RIGID BODY com NLGEOM nao implementado (rotacoes finitas previstas para Fase 8).")
        if has_heat:
            errors.append("*RIGID BODY em passo termico nao implementado.")
        solid_nodes = {nid for el in model.elements.values() for nid in el.nodes}
        for rb in rbs:
            if bool(rb.nset) == bool(rb.elset):
                errors.append("L{0}: *RIGID BODY exige exatamente um de NSET ou ELSET (mutuamente exclusivos).".format(rb.line))
            if rb.nset and not any(k.upper() == rb.nset.upper() for k in model.nsets):
                errors.append("L{0}: *RIGID BODY referencia NSET inexistente '{1}'.".format(rb.line, rb.nset))
            if rb.elset and not any(k.upper() == rb.elset.upper() for k in model.elsets):
                errors.append("L{0}: *RIGID BODY referencia ELSET inexistente '{1}'.".format(rb.line, rb.elset))
            if rb.ref_node is not None and rb.ref_node not in model.nodes:
                errors.append("L{0}: *RIGID BODY REF NODE={1} nao existe em *NODE.".format(rb.line, rb.ref_node))
            if rb.rot_node is not None:
                if rb.rot_node not in model.nodes:
                    errors.append("L{0}: *RIGID BODY ROT NODE={1} nao existe em *NODE.".format(rb.line, rb.rot_node))
                elif rb.rot_node in solid_nodes:
                    errors.append("L{0}: *RIGID BODY ROT NODE={1} pertence a um elemento solido (proibido pelo CCX 2.23 sec. 7.113).".format(
                        rb.line, rb.rot_node))

    # CCX 2.23 sec. 7.56: o 1o termo de *EQUATION e o DOF dependente.
    # Ele nao pode ter *BOUNDARY nem ser dependente em outra *EQUATION.
    if eqs and not errors:
        from inp_parser import effective_steps

        nsets_up = {k.upper(): v for k, v in model.nsets.items()}
        first_seen = {}
        for eq in eqs:
            tok, dof_v, _ = eq.terms[0]
            nodes = [int(tok)] if tok.lstrip("+-").isdigit() else nsets_up[tok.upper()]
            for nid in nodes:
                dep = (int(nid), int(dof_v))
                if dep in first_seen:
                    errors.append(equation_conflict_message(eq.line, dep[0], dep[1], previous_line=first_seen[dep]))
                else:
                    first_seen[dep] = eq.line

        reported = set()
        for idx, eff in enumerate(effective_steps(model), 1):
            prescribed = {(int(bc.node), int(bc.dof)) for bc in eff.boundary}
            for eq in eff.equations:
                nid, dof_v = int(eq.terms[0][0]), int(eq.terms[0][1])
                dep = (nid, dof_v)
                if dep in prescribed and (eq.line, dep) not in reported:
                    reported.add((eq.line, dep))
                    errors.append(equation_conflict_message(eq.line, nid, dof_v, step_num=idx))

    # Fase 4: orientacoes e transformacoes
    for name, ori in getattr(model, "orientations", {}).items():
        if len(ori["data"]) < 6:
            errors.append("L{0}: *ORIENTATION, NAME={1} com menos de 6 coordenadas.".format(ori["line"], name))
        if ori.get("rotation_on_cylindrical"):
            errors.append("L{0}: *ORIENTATION cilindrica com rotacao adicional nao permitida pelo CCX.".format(ori["line"]))
        if any(ori["data"][:1]) is None:
            pass
    for elset, oname in getattr(model, "section_orientations", {}).items():
        if oname.upper() not in getattr(model, "orientations", {}):
            errors.append("*SOLID SECTION, ELSET={0}, ORIENTATION={1}: orientacao nao definida.".format(elset, oname))
    for tr in getattr(model, "transforms", []):
        if len(tr["data"]) < 6:
            errors.append("L{0}: *TRANSFORM com menos de 6 coordenadas.".format(tr["line"]))
        if not tr["nset"] or not any(k.upper() == tr["nset"].upper() for k in model.nsets):
            errors.append("L{0}: *TRANSFORM referencia NSET inexistente '{1}'.".format(tr["line"], tr["nset"]))
    aniso = [m for m in model.materials.values()
             if getattr(m, "elastic_type", "ISO") not in ("ISO", "ISOTROPIC")]
    if aniso and (getattr(model, "hyperelastic", False) or any(nlgeom_by_step(model))):
        errors.append("*ELASTIC ortotropico/anisotropico com NLGEOM nao implementado (Fase 4 cobre estatica linear).")

    # Pendencia F2: CCX 2.23 trata os 3 DOFs de cada no de um *RIGID BODY como
    # dependentes de MPC. *BOUNDARY nesse no/DOF -> "*ERROR in cascade ... dependent
    # side of a MPC and a SPC"; *EQUATION com esse DOF como 1o termo -> "*ERROR reading
    # *EQUATION ... dependent side of two different MPC's". REF NODE e ROT NODE nao
    # sao dependentes (o CCX aceita *BOUNDARY neles).
    if rbs and not errors:
        from inp_parser import effective_steps

        nsets_up = {k.upper(): v for k, v in model.nsets.items()}
        elsets_up = {k.upper(): v for k, v in model.elsets.items()}
        rb_dep: Dict[Tuple[int, int], int] = {}
        for rb in rbs:
            if rb.nset:
                key = next((k for k in nsets_up if k == rb.nset.upper()), None)
                body = list(nsets_up[key]) if key is not None else []
            elif rb.elset:
                key = next((k for k in elsets_up if k == rb.elset.upper()), None)
                body = []
                for eid in (elsets_up[key] if key is not None else []):
                    el = model.elements.get(eid) or getattr(model, "spring_elements", {}).get(eid)
                    if el is not None:
                        body.extend(el.nodes)
            else:
                body = []
            for nid in body:
                nid = int(nid)
                if nid == rb.ref_node or nid == rb.rot_node:
                    continue
                for d in (1, 2, 3):
                    rb_dep.setdefault((nid, d), rb.line)
        if rb_dep:
            reported = set()
            for idx, eff in enumerate(effective_steps(model), 1):
                for bc in eff.boundary:
                    dep = (int(bc.node), int(bc.dof))
                    if dep in rb_dep and ("b", dep) not in reported:
                        reported.add(("b", dep))
                        errors.append(rigid_body_conflict_message(rb_dep[dep], dep[0], dep[1], "boundary", step_num=idx))
                for eq in eff.equations:
                    dep = (int(eq.terms[0][0]), int(eq.terms[0][1]))
                    if dep in rb_dep and ("e", eq.line, dep) not in reported:
                        reported.add(("e", eq.line, dep))
                        errors.append(rigid_body_conflict_message(rb_dep[dep], dep[0], dep[1], "equation", eq_line=eq.line))


    # Validacao da Fase 7: dinamica (D1)
    DYN = ("dynamic", "modal dynamic", "steady state dynamics")
    freq_storage_seen = False
    for n, (step, is_nl) in enumerate(zip(model.steps, nl), start=1):
        at = step.analysis_type
        if at == "frequency" and getattr(step, "frequency_storage", False):
            freq_storage_seen = True
        if at not in DYN:
            continue
        ln = step.dyn_line or step.line
        card = {"dynamic": "DYNAMIC", "modal dynamic": "MODAL DYNAMIC", "steady state dynamics": "STEADY STATE DYNAMICS"}[at]
        if is_nl or step.nlgeom:
            errors.append("L{0}: passo {1}: *{2} com NLGEOM nao implementado (so dinamica linear).".format(ln, n, card))
        if getattr(model, "hyperelastic", False):
            errors.append("L{0}: passo {1}: *{2} com *HYPERELASTIC nao implementado.".format(ln, n, card))
        pu = [p.strip().upper() for p in step.dyn_params]
        if at == "dynamic":
            if step.dyn_explicit:
                errors.append("L{0}: passo {1}: *DYNAMIC, EXPLICIT nao implementado (so implicito).".format(ln, n))
            if not step.dyn_direct:
                errors.append("L{0}: passo {1}: *DYNAMIC sem DIRECT (incremento automatico) nao implementado; use DIRECT.".format(ln, n))
            if any(p.startswith("RELATIVE") for p in pu):
                errors.append("L{0}: passo {1}: *DYNAMIC, RELATIVE TO ABSOLUTE nao implementado.".format(ln, n))
            if step.dyn_dt is None or step.dyn_period is None or step.dyn_dt <= 0 or step.dyn_period <= 0:
                errors.append("L{0}: passo {1}: *DYNAMIC exige incremento e periodo positivos.".format(ln, n))
            elif step.dyn_dt > step.dyn_period:
                errors.append("L{0}: passo {1}: *DYNAMIC incremento ({2}) maior que o periodo ({3}).".format(ln, n, step.dyn_dt, step.dyn_period))
        elif at == "modal dynamic":
            if any(p.startswith("DIRECT=NO") or p.startswith("DELTMX") or p.startswith("STEADY") for p in pu):
                errors.append("L{0}: passo {1}: *MODAL DYNAMIC com incremento automatico/STEADY STATE nao implementado.".format(ln, n))
            if not freq_storage_seen:
                errors.append("L{0}: passo {1}: *MODAL DYNAMIC exige *FREQUENCY, STORAGE=YES anterior no mesmo deck.".format(ln, n))
            if step.dyn_dt is None or step.dyn_period is None or step.dyn_dt <= 0 or step.dyn_period <= 0:
                errors.append("L{0}: passo {1}: *MODAL DYNAMIC exige incremento e periodo positivos.".format(ln, n))
        else:
            if any(p.startswith("HARMONIC") and not p.endswith("YES") for p in pu):
                errors.append("L{0}: passo {1}: *STEADY STATE DYNAMICS, HARMONIC=NO nao implementado.".format(ln, n))
            if not freq_storage_seen:
                errors.append("L{0}: passo {1}: *STEADY STATE DYNAMICS exige *FREQUENCY, STORAGE=YES anterior no mesmo deck.".format(ln, n))
            dd = step.dyn_data
            if len(dd) < 2 or dd[0] is None or dd[1] is None or dd[0] < 0 or dd[1] <= dd[0]:
                errors.append("L{0}: passo {1}: *STEADY STATE DYNAMICS exige faixa de frequencia valida.".format(ln, n))
        md = step.modal_damping
        if md is not None and at == "dynamic":
            errors.append("L{0}: *MODAL DAMPING so vale em *MODAL DYNAMIC ou *STEADY STATE DYNAMICS.".format(md["line"]))
    if getattr(model, "initial_conditions", None):
        dyn_any = any(s_.analysis_type in DYN for s_ in model.steps)
        for (ict, tgt, dof, val, ln) in model.initial_conditions:
            if ict not in ("DISPLACEMENT", "VELOCITY"):
                errors.append("L{0}: *INITIAL CONDITIONS, TYPE={1} nao implementado (so DISPLACEMENT e VELOCITY).".format(ln, ict or "?"))
            elif not dyn_any:
                errors.append("L{0}: *INITIAL CONDITIONS, TYPE={1} so implementado em dinamica.".format(ln, ict))
            elif dof not in (1, 2, 3):
                errors.append("L{0}: *INITIAL CONDITIONS com DOF {1} invalido.".format(ln, dof))

    # Fase 10: validacoes estritas para cascas e vigas nativas (D1, D4)
    has_shell_el = any(t in SHELL_ELEMENTS for t in types)
    # Fase 10 + Fase 9: vinculos e contato ainda nao implementados para cascas/vigas (D1).
    if has_shell_el or any(t in BEAM_ELEMENTS for t in types):
        for ln_c, header_c in rec.keywords:
            key_c = normalize_keyword(header_c)
            if key_c in ("TIE", "CONTACT PAIR", "CLEARANCE"):
                params_c = [x.strip() for x in keyword_params(header_c)]
                if not params_c:
                    params_c = {"TIE": ["ADJUST=YES (padrao)"], "CONTACT PAIR": ["INTERACTION"], "CLEARANCE": ["VALUE"]}[key_c]
                structural_types_c = sorted({el.type.upper() for el in model.elements.values()} & STRUCTURAL_ELEMENTS)
                errors.append(
                    "L{0}: *{1} com cascas/vigas (*ELEMENT, TYPE={2}) nao implementado no FenicsEDSS "
                    "(somente elementos solidos). Parametro: {3}. Cartao: {4}".format(
                        ln_c, key_c, "/".join(structural_types_c), ", ".join(params_c), header_c.strip()))
    has_beam_el = any(t in BEAM_ELEMENTS for t in types)
    has_solid_el = any(t in SOLID_ELEMENTS for t in types)
    if (has_shell_el or has_beam_el) and has_solid_el:
        errors.append("Mistura de elementos solidos com cascas/vigas nao implementada na Fase 10: {0}.".format(types))
    if has_shell_el and has_beam_el:
        errors.append("Mistura de elementos de casca e viga no mesmo modelo nao implementada na Fase 10: {0}.".format(types))

    for sh in getattr(model, "shell_sections", []):
        if sh.composite:
            errors.append("L{0}: *SHELL SECTION, COMPOSITE nao implementado (apenas casca isotropica camada unica).".format(sh.line))
        if sh.nodal_thickness:
            errors.append("L{0}: *SHELL SECTION, NODAL THICKNESS nao implementado (use espessura uniforme na linha de dados).".format(sh.line))
        if sh.offset != 0.0:
            errors.append("L{0}: *SHELL SECTION com OFFSET={1} nao implementado (so OFFSET=0).".format(sh.line, sh.offset))
        if sh.orientation:
            errors.append("L{0}: *SHELL SECTION, ORIENTATION='{1}' nao implementado na Fase 10.".format(sh.line, sh.orientation))
        if sh.thickness is None or not (sh.thickness > 0.0):
            errors.append("L{0}: *SHELL SECTION exige espessura positiva na linha de dados.".format(sh.line))
        if not sh.elset or sh.elset.upper() not in {k.upper() for k in model.elsets}:
            errors.append("L{0}: *SHELL SECTION referencia ELSET inexistente '{1}'.".format(sh.line, sh.elset))
        if not sh.material or sh.material.upper() not in {k.upper() for k in model.materials}:
            errors.append("L{0}: *SHELL SECTION referencia MATERIAL inexistente '{1}'.".format(sh.line, sh.material))

    for bm in getattr(model, "beam_sections", []):
        if bm.section not in ("RECT", "CIRC", "PIPE"):
            errors.append("L{0}: *BEAM SECTION, SECTION={1} nao implementado (use RECT, CIRC ou PIPE).".format(bm.line, bm.section))
        if bm.offset1 != 0.0 or bm.offset2 != 0.0:
            errors.append("L{0}: *BEAM SECTION com OFFSET1={1}/OFFSET2={2} nao implementado (so OFFSET=0).".format(
                bm.line, bm.offset1, bm.offset2))
        if len(bm.dims) < 2 or not (bm.dims[0] > 0.0 and bm.dims[1] > 0.0):
            errors.append("L{0}: *BEAM SECTION ({1}) exige duas dimensoes positivas na linha de dados.".format(bm.line, bm.section))
        elif bm.section == "PIPE" and bm.dims[1] >= bm.dims[0]:
            errors.append("L{0}: *BEAM SECTION, SECTION=PIPE exige espessura de parede ({1}) < raio externo ({2}).".format(
                bm.line, bm.dims[1], bm.dims[0]))
        if not bm.elset or bm.elset.upper() not in {k.upper() for k in model.elsets}:
            errors.append("L{0}: *BEAM SECTION referencia ELSET inexistente '{1}'.".format(bm.line, bm.elset))
        if not bm.material or bm.material.upper() not in {k.upper() for k in model.materials}:
            errors.append("L{0}: *BEAM SECTION referencia MATERIAL inexistente '{1}'.".format(bm.line, bm.material))

    if is_struct_model:
        if is_shell_model and not getattr(model, "shell_sections", []):
            errors.append("Modelo com elementos de casca ({0}) sem carta *SHELL SECTION.".format(types))
        if is_beam_model and not getattr(model, "beam_sections", []):
            errors.append("Modelo com elementos de viga ({0}) sem carta *BEAM SECTION.".format(types))
        for n, (step, is_nl) in enumerate(zip(model.steps, nl), start=1):
            if is_nl:
                nl_line = next((ln for ln, h in rec.keywords
                                if normalize_keyword(h) == "STEP" and ln == step.line), step.line)
                errors.append("L{0}: *STEP, parametro NLGEOM: Passo {1}: NLGEOM em cascas/vigas nao implementado na Fase 10 (apenas analise linear).".format(
                    nl_line, n))
            if step.analysis_type not in ("static", "frequency", "buckle"):
                errors.append("L{0}: *STEP, parametro procedimento: Passo {1}: procedimento '{2}' em cascas/vigas nao implementado na Fase 10 (use STATIC, FREQUENCY ou BUCKLE).".format(
                    step.line, n, step.analysis_type))
            if step.analysis_type == "frequency" and (
                    getattr(step, "frequency_f_min", None) is not None
                    or getattr(step, "frequency_f_max", None) is not None):
                errors.append("L{0}: *FREQUENCY, parametro faixa de frequencias (f_min/f_max): nao implementado em cascas/vigas nativas.".format(
                    step.frequency_line or step.line))

        if is_shell_model and getattr(model, "normals", None):
            import numpy as _np
            by_en, by_n = {}, {}
            for nn in model.normals:
                v = _np.array([nn.nx, nn.ny, nn.nz], dtype=float)
                nv = float(_np.linalg.norm(v))
                if nv > 1e-14:
                    if nn.elem_id is not None:
                        by_en[(int(nn.elem_id), int(nn.node_id))] = (v / nv, nn.line)
                    else:
                        by_n[int(nn.node_id)] = (v / nv, nn.line)
            for eid, el in model.elements.items():
                et = el.type.upper()
                if et not in SHELL_ELEMENTS:
                    continue
                ids = [int(x) for x in el.nodes]
                supplied = [by_en.get((int(eid), nid), by_n.get(nid)) for nid in ids]
                supplied = [x for x in supplied if x is not None]
                if not supplied or any(nid not in model.nodes for nid in ids):
                    continue
                avg = _np.mean([x[0] for x in supplied], axis=0)
                xyz = [_np.array([model.nodes[nid].x, model.nodes[nid].y, model.nodes[nid].z], dtype=float)
                       for nid in ids]
                if et in ("S4", "S4R", "S8", "S8R"):
                    geom = _np.cross(xyz[2] - xyz[0], xyz[3] - xyz[1])
                else:
                    geom = _np.cross(xyz[1] - xyz[0], xyz[2] - xyz[0])
                if float(_np.linalg.norm(geom)) == 0.0:
                    continue
                if float(_np.dot(geom, avg)) <= 0.0:
                    lines_n = sorted({int(x[1]) for x in supplied})
                    errors.append(
                        "L{0}: *NORMAL, parametro (nx, ny, nz): normal oposta ou perpendicular a normal da conectividade "
                        "do elemento {1} ({2}) nao implementada no Fenics-EDSS; o CCX 2.23 tambem nao calcula este caso "
                        "(Jacobiano nao positivo). Inverta a ordem dos nos em *ELEMENT ou corrija *NORMAL.".format(
                            lines_n[0], eid, et))

        if is_beam_model:
            import numpy as _np
            from inp_parser import effective_steps as _effective_steps
            reported_beam = set()
            for n_step, eff in enumerate(_effective_steps(model), start=1):
                for cl in eff.loads:
                    if float(cl.value) == 0.0:
                        continue
                    nid = int(cl.node)
                    incident = [(int(eid), el) for eid, el in model.elements.items()
                                if nid in [int(x) for x in el.nodes] and el.type.upper() in BEAM_ELEMENTS]
                    if not incident:
                        continue
                    kind = None
                    details = ""
                    if int(cl.dof) in (4, 5, 6):
                        moment = _np.zeros(3)
                        moment[int(cl.dof) - 4] = float(cl.value)
                        # Torcao pura: momento paralelo ao eixo de todas as vigas incidentes.
                        for eid, el in incident:
                            a = model.nodes[int(el.nodes[0])]
                            b = model.nodes[int(el.nodes[-1])]
                            axis = _np.array([b.x-a.x, b.y-a.y, b.z-a.z], dtype=float)
                            la = float(_np.linalg.norm(axis))
                            if la == 0.0:
                                continue
                            axis /= la
                            transverse = moment - float(moment @ axis) * axis
                            if float(_np.linalg.norm(transverse)) > 1e-12 * float(_np.linalg.norm(moment)):
                                kind = "momento de flexao concentrado"
                                details = ("diferenca conhecida (D4) em relacao a viga expandida do CCX, que difere da "
                                           "solucao analitica de Euler-Bernoulli reproduzida pela viga nativa (rot1, rot2)")
                                break
                    # Um unico elemento B31: caso zerocoeff, diferenca de 33% contra o CCX.
                    if kind is None and int(cl.dof) in (1, 2, 3):
                        if len(model.elements) == 1 and incident[0][1].type.upper() == "B31":
                            eid, el = incident[0]
                            a = model.nodes[int(el.nodes[0])]
                            b = model.nodes[int(el.nodes[-1])]
                            axis = _np.array([b.x-a.x, b.y-a.y, b.z-a.z], dtype=float)
                            force = _np.zeros(3)
                            force[int(cl.dof)-1] = float(cl.value)
                            la = float(_np.linalg.norm(axis))
                            if la > 0:
                                axis /= la
                                transverse = force - float(force @ axis)*axis
                                if float(_np.linalg.norm(transverse)) > 1e-12 * float(_np.linalg.norm(force)):
                                    kind = "forca transversal em viga B31 de um unico elemento"
                                    details = ("a viga nativa difere em mais de 5% (D9) da viga expandida do CCX "
                                               "(zerocoeff); refine a malha ou use B32")
                    if kind:
                        key_r = (nid, int(cl.dof), kind)
                        if key_r in reported_beam:
                            continue
                        reported_beam.add(key_r)
                        lines_c = [l for l, h in rec.keywords if normalize_keyword(h) == "CLOAD"]
                        if 1 <= n_step <= len(model.steps):
                            st_line = model.steps[n_step-1].line
                            before = [l for l in lines_c if l >= st_line and (
                                n_step == len(model.steps) or l < model.steps[n_step].line)]
                            # Carga herdada de um passo anterior.
                            if not before:
                                before = [l for l in lines_c if l <= st_line or l < model.steps[n_step-1].line]
                            ln = before[0] if before else (lines_c[0] if lines_c else st_line)
                        if kind == "momento de flexao concentrado":
                            w_m = "AVISO: L{0}: *CLOAD, parametro DOF={1} no no {2}: {3} aceito em vigas nativas: {4}.".format(
                                ln or model.steps[0].line, int(cl.dof), nid, kind, details)
                            model.phase4_warnings = getattr(model, "phase4_warnings", [])
                            if w_m not in model.phase4_warnings:
                                model.phase4_warnings.append(w_m)
                            continue
                        errors.append("L{0}: *CLOAD, parametro DOF={1} no no {2}: {3} nao aceito em vigas nativas: {4}.".format(
                            ln or model.steps[0].line, int(cl.dof), nid, kind, details))
        # Integracao com F6/F8: nao ignorar silenciosamente efeitos ainda nao implementados em cascas/vigas.
        for ln_s, header_s in rec.keywords:
            key_s = normalize_keyword(header_s)
            params_s = [x.strip() for x in header_s.split(",")[1:]]
            if key_s in ("PLASTIC", "TEMPERATURE", "CFLUX", "DFLUX", "FILM"):
                errors.append("L{0}: *{1} em cascas/vigas nao implementado na Fase 10 (apenas analise linear elastica). Cartao: {2}".format(
                    ln_s, key_s, header_s.strip()))
            elif key_s == "INITIAL CONDITIONS":
                errors.append("L{0}: *INITIAL CONDITIONS em cascas/vigas nao implementado na Fase 10. Parametro: {1}".format(
                    ln_s, ", ".join(params_s) if params_s else "TYPE"))
            elif key_s == "EXPANSION" and any(k in ("TEMPERATURE", "INITIAL CONDITIONS") for k in keys_seen):
                errors.append("L{0}: *EXPANSION com temperatura em cascas/vigas nao implementado na Fase 10.".format(ln_s))
        for req_s in rec.requests:
            if "PEEQ" in req_s.fields:
                cname_s = req_s.kind.upper().replace("_", " ")
                errors.append("L{0}: campo 'PEEQ' em *{1} nao implementado para cascas/vigas na Fase 10.".format(
                    req_s.line, cname_s))
        for mat in model.materials.values():
            if getattr(mat, "hyperelastic", False):
                errors.append("*HYPERELASTIC em cascas/vigas nao implementado na Fase 10 (apenas *ELASTIC isotropico).")
            if getattr(mat, "elastic_type", "ISO") not in ("ISO", "ISOTROPIC"):
                errors.append("*ELASTIC, TYPE={0} em cascas/vigas nao implementado na Fase 10 (apenas isotropico).".format(mat.elastic_type))
        if getattr(model, "equations", []) or getattr(model, "rigid_bodies", []) or getattr(model, "spring_elements", {}):
            errors.append("*EQUATION, *RIGID BODY ou *SPRING com cascas/vigas nao implementado na Fase 10.")
        all_bcs = list(model.initial_boundary) + [bc for st in model.steps for bc in st.boundary]
        for bc in all_bcs:
            if bc.dof not in (1, 2, 3, 4, 5, 6):
                errors.append("*BOUNDARY em cascas/vigas aceita apenas DOFs 1..6 (recebido DOF {0} no no {1}).".format(bc.dof, bc.node))
        for st in model.steps:
            for cl in st.loads:
                if cl.dof not in (1, 2, 3, 4, 5, 6):
                    errors.append("*CLOAD em cascas/vigas aceita apenas DOFs 1..6 (recebido DOF {0} no no {1}).".format(cl.dof, cl.node))

    if not errors:
        for bm in getattr(model, "beam_sections", []):
            if bm.section != "PIPE":
                continue
            el_ids = next((v for k, v in model.elsets.items() if k.upper() == bm.elset.upper()), [])
            if any(int(eid) in model.elements and model.elements[int(eid)].type.upper() == "B31" for eid in el_ids):
                w = ("AVISO: L{0}: *BEAM SECTION, SECTION=PIPE, ELSET={1}: o Fenics-EDSS aceita e calcula "
                     "PIPE em B31, mas o CCX so aceita PIPE em B32R; este deck nao roda no CCX.").format(bm.line, bm.elset)
                model.phase4_warnings = getattr(model, "phase4_warnings", [])
                if w not in model.phase4_warnings:
                    model.phase4_warnings.append(w)


    # Fase 11b: elementos 2D de estado plano (CPS/CPE), D1.
    plane_types = sorted(set(types) & PLANE_ELEMENTS)
    if plane_types:
        others = sorted(set(types) - PLANE_ELEMENTS)
        if others:
            ln_m = elem_lines.get(plane_types[0])
            errors.append("L{0}: *ELEMENT, TYPE={1}: mistura de elementos planos 2D com outros tipos nao implementada na Fase 11b: {2}.".format(
                ln_m, plane_types[0], types))
        fams = {t[:3] for t in plane_types}
        if len(fams) > 1:
            errors.append("*ELEMENT: mistura de CPS (tensao plana) e CPE (deformacao plana) nao implementada na Fase 11b: {0}.".format(plane_types))
        for ln_c, header_c in rec.keywords:
            key_c = normalize_keyword(header_c)
            if key_c in ("TIE", "CONTACT PAIR", "CLEARANCE"):
                errors.append("L{0}: *{1} com elementos planos 2D ({2}) nao implementado na Fase 11b (contato e TIE apenas em solidos 3D). Cartao: {3}".format(
                    ln_c, key_c, "/".join(plane_types), header_c.strip()))
            if key_c in ("TEMPERATURE", "EXPANSION", "HEAT TRANSFER", "INITIAL CONDITIONS") and key_c != "INITIAL CONDITIONS":
                errors.append("L{0}: *{1} com elementos planos 2D ({2}) nao implementado na Fase 11b (sem carga termica em 2D). Cartao: {3}".format(
                    ln_c, key_c, "/".join(plane_types), header_c.strip()))
        if getattr(model, "equations", []) or getattr(model, "rigid_bodies", []) or getattr(model, "spring_elements", {}) or getattr(model, "mpcs", []):
            errors.append("*EQUATION, *MPC, *RIGID BODY ou *SPRING com elementos planos 2D nao implementado na Fase 11b.")
        for mat in model.materials.values():
            if getattr(mat, "hyperelastic", False):
                errors.append("*HYPERELASTIC com elementos planos 2D nao implementado na Fase 11b (apenas *ELASTIC isotropico).")
            if getattr(mat, "elastic_type", "ISO") not in ("ISO", "ISOTROPIC"):
                errors.append("*ELASTIC, TYPE={0} com elementos planos 2D nao implementado na Fase 11b (apenas isotropico).".format(mat.elastic_type))
        pass
    else:
        for sname, (off_v, ln_o) in (getattr(model, "solid_section_offset", {}) or {}).items():
            errors.append("L{0}: parametro 'OFFSET' de *SOLID SECTION nao implementado no FenicsEDSS. Cartao: *SOLID SECTION,ELSET={1},OFFSET={2}".format(ln_o, sname, off_v))
    if plane_types:
        for sname, (off_v, ln_o) in (getattr(model, "solid_section_offset", {}) or {}).items():
            try:
                off_f = float(off_v)
            except ValueError:
                off_f = float("nan")
            if off_f != 0.0:
                errors.append("L{0}: *SOLID SECTION, OFFSET={1} nao implementado na Fase 11b (so OFFSET=0).".format(ln_o, off_v))
        for sname, ln_n in (getattr(model, "solid_section_nodal_thickness", {}) or {}).items():
            errors.append("L{0}: *SOLID SECTION, NODAL THICKNESS nao implementado na Fase 11b (espessura uniforme por secao).".format(ln_n))
        sec_elsets = {k.upper() for k in model.solid_sections}
        for sname, tval in (getattr(model, "solid_section_thickness", {}) or {}).items():
            if not (tval > 0.0):
                errors.append("L{0}: *SOLID SECTION, ELSET={1}: espessura {2} nao positiva para elemento plano 2D.".format(
                    model.solid_section_thickness_line.get(sname, 0), sname, tval))
        covered = set()
        elsets_up = {k.upper(): v for k, v in model.elsets.items()}
        for sname in sec_elsets:
            covered.update(int(e) for e in elsets_up.get(sname, []))
        missing_sec = sorted(int(e) for e in model.elements if int(e) not in covered)
        if missing_sec:
            errors.append("Elementos planos 2D sem *SOLID SECTION: {0}{1}.".format(missing_sec[:10], " ..." if len(missing_sec) > 10 else ""))
        for n, (step, is_nl) in enumerate(zip(model.steps, nl), start=1):
            if is_nl:
                errors.append("L{0}: *STEP, parametro NLGEOM: Passo {1}: NLGEOM com elementos planos 2D nao implementado na Fase 11b (apenas analise linear).".format(step.line, n))
            if step.analysis_type != "static":
                errors.append("L{0}: *STEP, parametro procedimento: Passo {1}: procedimento '{2}' com elementos planos 2D nao implementado na Fase 11b (apenas *STATIC linear).".format(
                    step.line, n, step.analysis_type))
            if getattr(step, "dsloads", None):
                errors.append("Passo {0}: *DSLOAD com elementos planos 2D nao implementado na Fase 11b.".format(n))
            for dl in step.dloads:
                if dl.face.upper() not in ("P1", "P2", "P3", "P4"):
                    errors.append("Passo {0}: *DLOAD tipo {1} nao implementado para elementos planos 2D (use P1..P4 nas arestas ou GRAV).".format(n, dl.face))
            for bl in getattr(step, "body_loads", []):
                if bl.kind.upper() != "GRAV":
                    errors.append("Passo {0}: *DLOAD {1} com elementos planos 2D nao implementado na Fase 11b (apenas GRAV).".format(n, bl.kind))
        all_bcs = list(model.initial_boundary) + [bc for st in model.steps for bc in st.boundary]
        for bc in all_bcs:
            if bc.dof not in (1, 2):
                errors.append("*BOUNDARY com elementos planos 2D aceita apenas DOFs 1 e 2 (recebido DOF {0} no no {1}).".format(bc.dof, bc.node))
        for st in model.steps:
            for cl in st.loads:
                if cl.dof not in (1, 2):
                    errors.append("*CLOAD com elementos planos 2D aceita apenas DOFs 1 e 2 (recebido DOF {0} no no {1}).".format(cl.dof, cl.node))
        for nid, nd in model.nodes.items():
            if abs(float(nd.z)) > 0.0:
                errors.append("*NODE {0}: coordenada z={1} nao nula em modelo de elementos planos 2D; a Fase 11b exige o plano z=0.".format(nid, nd.z))
                break

    # Fase 11c: elementos axissimetricos CAX, D1.
    cax_types = sorted(set(types) & CAX_ELEMENTS)
    if cax_types:
        cax_lbl = "/".join(cax_types)
        ln_c0 = elem_lines.get(cax_types[0])
        for ln_c, header_c in rec.keywords:
            key_c = normalize_keyword(header_c)
            if key_c in ("TIE", "CONTACT PAIR", "CLEARANCE"):
                errors.append("L{0}: *{1} com elementos axissimetricos ({2}) nao implementado na Fase 11c. Cartao: {3}".format(
                    ln_c, key_c, cax_lbl, header_c.strip()))
            if key_c in ("TEMPERATURE", "EXPANSION", "HEAT TRANSFER", "COUPLED TEMPERATURE-DISPLACEMENT"):
                errors.append("L{0}: *{1} com elementos axissimetricos ({2}) nao implementado na Fase 11c (sem carga termica em CAX). Cartao: {3}".format(
                    ln_c, key_c, cax_lbl, header_c.strip()))
            if key_c == "INITIAL CONDITIONS" and "TEMPERATURE" in header_c.upper():
                errors.append("L{0}: *INITIAL CONDITIONS, TYPE=TEMPERATURE com elementos axissimetricos ({1}) nao implementado na Fase 11c. Cartao: {2}".format(
                    ln_c, cax_lbl, header_c.strip()))
        if getattr(model, "equations", []) or getattr(model, "rigid_bodies", []) or getattr(model, "spring_elements", {}) or getattr(model, "mpcs", []):
            errors.append("L{0}: *EQUATION, *MPC, *RIGID BODY ou *SPRING com elementos axissimetricos ({1}) nao implementado na Fase 11c.".format(ln_c0, cax_lbl))
        for mat in model.materials.values():
            if getattr(mat, "hyperelastic", False):
                errors.append("*HYPERELASTIC com elementos axissimetricos ({0}) nao implementado na Fase 11c (apenas *ELASTIC isotropico).".format(cax_lbl))
            if getattr(mat, "elastic_type", "ISO") not in ("ISO", "ISOTROPIC"):
                errors.append("*ELASTIC, TYPE={0} com elementos axissimetricos ({1}) nao implementado na Fase 11c (apenas isotropico).".format(mat.elastic_type, cax_lbl))
        for sname, (off_v, ln_o) in (getattr(model, "solid_section_offset", {}) or {}).items():
            errors.append("L{0}: *SOLID SECTION, OFFSET={1} com elementos axissimetricos ({2}) nao implementado na Fase 11c.".format(ln_o, off_v, cax_lbl))
        sec_elsets = {k.upper() for k in model.solid_sections}
        covered = set()
        elsets_up = {k.upper(): v for k, v in model.elsets.items()}
        for sname in sec_elsets:
            covered.update(int(e) for e in elsets_up.get(sname, []))
        missing_sec = sorted(int(e) for e in model.elements if int(e) not in covered and model.elements[e].type.upper() in CAX_ELEMENTS)
        if missing_sec:
            errors.append("Elementos axissimetricos ({0}) sem *SOLID SECTION: {1}{2}.".format(
                cax_lbl, missing_sec[:10], " ..." if len(missing_sec) > 10 else ""))
        for n, (step, is_nl) in enumerate(zip(model.steps, nl), start=1):
            if is_nl:
                errors.append("L{0}: *STEP, parametro NLGEOM: Passo {1}: NLGEOM com elementos axissimetricos ({2}) nao implementado na Fase 11c (apenas analise linear).".format(
                    step.line, n, cax_lbl))
            if step.analysis_type != "static":
                errors.append("L{0}: *STEP, parametro procedimento: Passo {1}: procedimento '{2}' com elementos axissimetricos ({3}) nao implementado na Fase 11c (apenas *STATIC linear).".format(
                    step.line, n, step.analysis_type, cax_lbl))
            if getattr(step, "dsloads", None):
                errors.append("Passo {0}: *DSLOAD com elementos axissimetricos ({1}) nao implementado na Fase 11c.".format(n, cax_lbl))
            for dl in step.dloads:
                if dl.face.upper() not in ("P1", "P2", "P3", "P4"):
                    errors.append("Passo {0}: *DLOAD tipo {1} nao implementado para elementos axissimetricos ({2}) (use P1..P4 nas arestas, GRAV ou CENTRIF).".format(
                        n, dl.face, cax_lbl))
            for bl in getattr(step, "body_loads", []):
                if bl.kind.upper() == "GRAV":
                    if abs(float(bl.direction[2])) > 1e-12:
                        errors.append("Passo {0}: *DLOAD GRAV com componente fora do plano r-z em elementos axissimetricos ({1}) nao implementado na Fase 11c.".format(n, cax_lbl))
                elif bl.kind.upper() == "CENTRIF":
                    ax = bl.direction
                    pt = bl.point
                    if abs(abs(float(ax[1])) - 1.0) > 1e-9 or abs(float(pt[0])) > 1e-12 or abs(float(pt[2])) > 1e-12:
                        errors.append("Passo {0}: *DLOAD CENTRIF com eixo diferente do eixo de simetria y (x=0) em elementos axissimetricos ({1}) nao implementado na Fase 11c.".format(n, cax_lbl))
                else:
                    errors.append("Passo {0}: *DLOAD {1} com elementos axissimetricos ({2}) nao implementado na Fase 11c.".format(n, bl.kind, cax_lbl))
        all_bcs = list(model.initial_boundary) + [bc for st in model.steps for bc in st.boundary]
        for bc in all_bcs:
            if bc.dof not in (1, 2):
                errors.append("*BOUNDARY com elementos axissimetricos ({0}) aceita apenas DOFs 1 e 2 (recebido DOF {1} no no {2}).".format(cax_lbl, bc.dof, bc.node))
        for st in model.steps:
            for cl in st.loads:
                if cl.dof not in (1, 2):
                    errors.append("*CLOAD com elementos axissimetricos ({0}) aceita apenas DOFs 1 e 2 (recebido DOF {1} no no {2}).".format(cax_lbl, cl.dof, cl.node))
        for nid, nd in model.nodes.items():
            if abs(float(nd.z)) > 0.0:
                errors.append("L{0}: *NODE {1}: coordenada z={2} nao nula em modelo axissimetrico; a Fase 11c exige o plano z=0.".format(
                    getattr(model, "node_lines", {}).get(nid, 0) if isinstance(getattr(model, "node_lines", {}), dict) else 0, nid, nd.z))
                break
            if float(nd.x) < 0.0:
                errors.append("*NODE {0}: raio x={1} negativo em modelo axissimetrico (x = r >= 0).".format(nid, nd.x))
                break

    # Fase 11a: *STEP, INC limita o numero de incrementos.
    if not getattr(model, "_fc_profile_f11", False):
        import math as _math
        for n, step in enumerate(model.steps, start=1):
            inc_params = [p for p in step.step_params if p.partition("=")[0].strip().upper() == "INC"]
            if not inc_params:
                continue
            raw_inc = inc_params[-1].partition("=")[2].strip()
            try:
                inc_value = int(raw_inc)
            except ValueError:
                inc_value = 0
            if inc_value < 1 or len(inc_params) > 1:
                errors.append("L{0}: *STEP, parametro INC={1!r} invalido ou repetido; use um inteiro >= 1.".format(
                    step.line, raw_inc))
                continue
            if step.analysis_type in ("dynamic", "modal dynamic"):
                dt, period = step.dyn_dt, step.dyn_period
                if dt is not None and period is not None and dt > 0 and period > 0:
                    needed = int(_math.ceil(period / dt - 1e-10))
                    if needed > inc_value:
                        errors.append(
                            "L{0}: *STEP, parametro INC={1}: passo {2} com *{3} exige {4} incrementos "
                            "(periodo {5:g}, incremento {6:g}).".format(
                                step.line, inc_value, n,
                                "DYNAMIC" if step.analysis_type == "dynamic" else "MODAL DYNAMIC",
                                needed, period, dt))

    # Recusas D1 devem citar a linha e a carta de origem.
    import re
    enriched = []
    for err in errors:
        located = _locate_refusal(model, err)
        if located == err and not re.search(r"\bL\d+\b", err) and any(
                t in STRUCTURAL_ELEMENTS for t in {el.type.upper() for el in model.elements.values()}):
            located = _locate_structural_refusal(model, err)
        enriched.append(located)
    errors[:] = enriched

    if errors:
        raise InpNotImplementedError("O FenicsEDSS recusou o .inp:\n- " + "\n- ".join(errors))


def rigid_body_conflict_message(rb_line: int, node: int, dof: int, kind: str, step_num=None, eq_line=None) -> str:
    if kind == "boundary":
        where = " no passo {0}".format(step_num) if step_num is not None else ""
        return ("L{0}: *RIGID BODY: o no {1}, DOF {2} pertence ao corpo rigido (DOF dependente de MPC) e tambem "
                "esta prescrito por *BOUNDARY{3}. O CalculiX 2.23 recusa este caso "
                "(\"dependent side of a MPC and a SPC\").".format(rb_line, node, dof, where))
    return ("L{0}: *EQUATION no {1}, DOF {2}: o DOF dependente (1o termo) pertence ao *RIGID BODY de L{3}. "
            "O CalculiX 2.23 recusa este caso (\"dependent side of two different MPC's\").".format(
                eq_line, node, dof, rb_line))


def equation_conflict_message(line: int, node: int, dof: int, previous_line=None, step_num=None) -> str:
    prefix = "L{0}: *EQUATION no {1}, DOF {2}".format(line, node, dof)
    if previous_line is not None:
        return (prefix + " e dependente (1o termo) de mais de uma *EQUATION; "
                "a anterior esta em L{0}. O CalculiX 2.23 (sec. 7.56) recusa este caso.".format(previous_line))
    where = " no passo {0}".format(step_num) if step_num is not None else ""
    return (prefix + " e dependente (1o termo) da equacao e tambem esta prescrito por *BOUNDARY{0}. "
            "O CalculiX 2.23 (sec. 7.56) nao admite um DOF dependente e prescrito ao mesmo tempo.".format(where))


def apply_restrictions(model, restrictions: Dict) -> None:
    """Aplica as restricoes da configuracao do job. Erro explicito se violadas."""
    if not restrictions:
        return
    errors: List[str] = []
    allowed = restrictions.get("element_types")
    if allowed:
        types = sorted({el.type.upper() for el in model.elements.values()})
        bad = [t for t in types if t not in allowed]
        if bad:
            errors.append("tipos de elemento {0} nao permitidos pela configuracao (permitidos: {1})".format(
                bad, allowed))
    max_steps = restrictions.get("max_steps")
    if max_steps is not None and len(model.steps) > max_steps:
        errors.append("{0} passos; a configuracao permite no maximo {1}".format(len(model.steps), max_steps))
    blocked = set(restrictions.get("blocked_keywords") or [])
    if blocked:
        for lineno, header in model.fc_record.keywords:
            key = normalize_keyword(header)
            if key in blocked:
                errors.append("L{0}: *{1} bloqueado pela configuracao".format(lineno, key))
    if errors:
        raise InpRestrictedError("Restricoes da configuracao violadas:\n- " + "\n- ".join(errors))


def ignored_items(model) -> List[Dict]:
    """Cartoes ignorados com motivo (vai para o manifesto)."""
    out = []
    for lineno, header in model.fc_record.keywords:
        key = normalize_keyword(header)
        if key in IGNORED_KEYWORDS:
            out.append({"keyword": key, "reason": IGNORED_KEYWORDS[key], "line": lineno, "detail": header.strip()})
    return out


def _deck_has_temperature_field(model) -> bool:
    rec = getattr(model, "fc_record", None)
    if rec is None:
        return False
    for _ln, header in rec.keywords:
        k = normalize_keyword(header)
        if k in ("TEMPERATURE", "INITIAL CONDITIONS"):
            return True
    return False
