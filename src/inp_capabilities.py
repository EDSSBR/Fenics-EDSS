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
from typing import Dict, Iterable, List, Optional, Set

from fc_profile import FCProfileError, keyword_params, normalize_keyword


class InpNotImplementedError(FCProfileError):
    """Cartao, parametro ou recurso do .inp que o FenicsEDSS nao implementa (exit 2)."""


class InpRestrictedError(FCProfileError):
    """Recurso implementado, mas bloqueado pelas restricoes da configuracao (exit 2)."""


# Tipos de elemento implementados (Lagrange P1/Q1/P2 do DOLFINx).
IMPLEMENTED_ELEMENTS = {"C3D4", "C3D8", "C3D10"}

# Cartoes interpretados pelo solver.
IMPLEMENTED_KEYWORDS = {
    "NODE", "ELEMENT", "NSET", "ELSET", "SURFACE", "INCLUDE", "HEADING",
    "MATERIAL", "ELASTIC", "DENSITY", "CONDUCTIVITY", "HYPERELASTIC",
    "SOLID SECTION", "BOUNDARY", "CLOAD", "DLOAD", "DSLOAD", "AMPLITUDE",
    "STEP", "STATIC", "HEAT TRANSFER", "END STEP",
    "NODE FILE", "EL FILE", "NODE PRINT", "EL PRINT", "OUTPUT",
}

# Cartoes aceitos somente quando a analise nao depende deles (D1, 30/12/2026):
# - EXPANSION: somente em passo puramente mecanico sem fisica termica;
# - PHYSICAL CONSTANTS: somente sem radiacao/conveccao/fluido (nao entra na
#   estatica linear/NLGEOM nem na conducao estacionaria pura).
IGNORED_KEYWORDS = {
    "PHYSICAL CONSTANTS": "constantes fisicas nao entram em estatica mecanica nem em conducao estacionaria pura",
    "EXPANSION": "sem fisica termica no deck, a dilatacao nao entra na formulacao",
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
    "SOLID SECTION": {"ELSET", "MATERIAL"},
    "BOUNDARY": {"OP", "AMPLITUDE"},
    "CLOAD": {"OP", "AMPLITUDE"},
    "DLOAD": {"OP", "AMPLITUDE"},
    "DSLOAD": {"OP", "AMPLITUDE"},
    "AMPLITUDE": {"NAME", "TIME", "SHIFTX", "SHIFTY"},
    "STEP": {"NLGEOM", "INC"},
    "STATIC": {"NLGEOM"},
    "HEAT TRANSFER": {"STEADY STATE"},
    "END STEP": set(),
    "NODE FILE": set(),
    "EL FILE": set(),
    "NODE PRINT": {"NSET", "TOTALS"},
    "EL PRINT": {"ELSET", "GLOBAL"},
    "OUTPUT": {"FREQUENCY"},
    "EXPANSION": {"ZERO", "TYPE"},
    "PHYSICAL CONSTANTS": {"ABSOLUTE ZERO", "STEFAN BOLTZMANN", "NEWTON GRAVITY"},
}

# Campos de saida implementados por tipo de analise (validados antes do solve).
IMPLEMENTED_OUTPUT_FIELDS = {
    "static": {"U", "S", "E", "RF", "PRINCIPAL", "VON_MISES"},
    "heat": {"NT"},
}

# Cartoes conhecidos do CalculiX que ainda nao estao implementados (inclui CFD e
# eletromagnetismo, recusados pela D3).
NOT_IMPLEMENTED_KEYWORDS = {
    "HYPERFOAM", "PLASTIC", "CREEP", "VISCO", "USER MATERIAL", "DEFORMATION PLASTICITY",
    "CYCLIC HARDENING", "RATE DEPENDENT", "MOHR COULOMB", "MOHR COULOMB HARDENING",
    "DAMAGE INITIATION", "DEPVAR", "CHANGE PLASTIC", "CORRELATION LENGTH",
    "INITIAL STRAIN INCREASE", "SPECIFIC GAS CONSTANT", "DAMPING", "MODAL DAMPING",
    "NLGEOM", "FREQUENCY", "BUCKLE", "DYNAMIC", "MODAL DYNAMIC", "STEADY STATE DYNAMICS",
    "COMPLEX FREQUENCY", "COUPLED TEMPERATURE-DISPLACEMENT", "UNCOUPLED TEMPERATURE-DISPLACEMENT",
    "THERMAL-ELECTRICAL", "ELECTROMAGNETICS", "ELECTRICAL CONDUCTIVITY", "MAGNETIC PERMEABILITY",
    "CFD", "FLUID CONSTANTS", "FLUID SECTION", "MASS FLOW", "NETWORK MPC", "VALUES AT INFINITY",
    "SENSITIVITY", "GREEN", "NO ANALYSIS", "MATRIX ASSEMBLE", "CRACK PROPAGATION", "HCF",
    "CONSTRAINT", "DESIGN RESPONSE", "DESIGN VARIABLES", "FEASIBLE DIRECTION",
    "FILTER", "GEOMETRIC CONSTRAINT", "OBJECTIVE", "ROBUST DESIGN",
    "CONTACT PAIR", "SURFACE INTERACTION", "SURFACE BEHAVIOR", "FRICTION", "GAP", "TIE",
    "CLEARANCE", "CONTACT DAMPING", "GAP CONDUCTANCE", "GAP HEAT GENERATION",
    "CHANGE CONTACT TYPE", "CHANGE FRICTION", "CHANGE SURFACE BEHAVIOR",
    "CONTACT FILE", "CONTACT OUTPUT", "CONTACT PRINT", "SECTION PRINT",
    "NODE OUTPUT", "ELEMENT OUTPUT",
    "EQUATION", "MPC", "RIGID BODY", "COUPLING", "DISTRIBUTING", "DISTRIBUTING COUPLING",
    "KINEMATIC", "CYCLIC SYMMETRY MODEL", "SELECT CYCLIC SYMMETRY MODES",
    "TEMPERATURE", "INITIAL CONDITIONS", "CFLUX", "DFLUX", "FILM", "RADIATE",
    "VIEWFACTOR", "SPECIFIC HEAT", "BASE MOTION",
    "ORIENTATION", "TRANSFORM", "NORMAL", "NODAL THICKNESS",
    "REFINE MESH", "USE REFINED MESH", "INITIAL MESH",
    "SHELL SECTION", "BEAM SECTION", "MEMBRANE SECTION", "SPRING", "DASHPOT",
    "MASS", "RESTART", "CHANGE MATERIAL", "CHANGE SOLID SECTION", "MODEL CHANGE",
    "SUBMODEL", "PRE-TENSION SECTION", "DISTRIBUTION", "USER ELEMENT", "USER SECTION",
    "BOUNDARYF", "CONTROLS", "TIME POINTS", "SUBSTRUCTURE GENERATE",
    "SUBSTRUCTURE MATRIX OUTPUT", "RETAINED NODAL DOFS", "GEOMETRIC TOLERANCES",
}

# Formas de *HYPERELASTIC implementadas (parametro do cartao, sem espacos/hifens).
HYPERELASTIC_FORMS = {"NEOHOOKE"}

# Tipos de *DLOAD implementados: pressao uniforme nas faces P1..P6 e GRAV/CENTRIF.
DLOAD_PRESSURE_FACES = {"P1", "P2", "P3", "P4", "P5", "P6"}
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


def _has_param(header: str, name: str) -> bool:
    return any(p.split("=", 1)[0].strip().upper() == name for p in keyword_params(header))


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
            if key == "ELASTIC" and pname_u == "TYPE" and pval_u not in ("ISO", "ISOTROPIC"):
                errors.append("L{0}: *ELASTIC, TYPE={1} nao implementado (so isotropico).".format(
                    lineno, pval.strip()))
            elif key == "CONDUCTIVITY" and pname_u == "TYPE" and pval_u not in ("ISO", "ISOTROPIC"):
                errors.append("L{0}: *CONDUCTIVITY, TYPE={1} nao implementado (so isotropica).".format(
                    lineno, pval.strip()))
            elif key == "EXPANSION" and pname_u == "TYPE" and pval_u not in ("ISO", "ISOTROPIC"):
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
                    else:
                        if 0 <= step_idx < len(nl) and nl[step_idx]:
                            errors.append("L{0}: *STEP, INC={1} com NLGEOM nao implementado (so aceito em estatica linear).".format(
                                lineno, pval.strip()))
            elif key == "OUTPUT" and pname_u == "FREQUENCY" and pval.strip() != "1":
                errors.append("L{0}: *OUTPUT, FREQUENCY={1} nao implementado (so FREQUENCY=1 em estatica linear).".format(
                    lineno, pval.strip()))
            elif key == "EL PRINT" and pname_u == "GLOBAL" and pval_u != "YES":
                errors.append("L{0}: *EL PRINT, GLOBAL={1} nao implementado (so sistema global GLOBAL=YES).".format(
                    lineno, pval.strip()))
            elif key == "NODE PRINT" and pname_u == "TOTALS" and pval_u not in ("YES", "NO", "ONLY"):
                errors.append("L{0}: *NODE PRINT, TOTALS={1} invalido.".format(lineno, pval.strip()))

        if key == "HYPERELASTIC" and not raw_params:
            errors.append("L{0}: *HYPERELASTIC sem forma (o CalculiX usa POLYNOMIAL N=1, Mooney-Rivlin) "
                          "nao implementado; so NEO HOOKE. Cartao: {1}".format(lineno, header.strip()))
        if key == "HEAT TRANSFER" and not _has_param(header, "STEADY STATE"):
            errors.append(
                "L{0}: *HEAT TRANSFER transiente nao implementado (use STEADY STATE). Cartao: {1}".format(
                    lineno, header.strip()))

    if "EXPANSION" in keys_seen and any(
        k in ("TEMPERATURE", "INITIAL CONDITIONS", "HEAT TRANSFER", "DFLUX", "CFLUX",
              "FILM", "RADIATE", "UNCOUPLED TEMPERATURE-DISPLACEMENT", "COUPLED TEMPERATURE-DISPLACEMENT")
        for k in keys_seen
    ):
        errors.append("*EXPANSION com fisica termica no mesmo deck: acoplamento termo-mecanico nao implementado.")

    if "PHYSICAL CONSTANTS" in keys_seen and any(
        k in ("RADIATE", "FILM", "VIEWFACTOR", "CFD", "FLUID SECTION", "FLUID CONSTANTS")
        for k in keys_seen
    ):
        errors.append("*PHYSICAL CONSTANTS em analise que depende de constantes fisicas nao implementado.")

    types = sorted({el.type.upper() for el in model.elements.values()})
    elem_lines = getattr(model, "element_lines", {}) or {}
    if not types:
        errors.append("O .inp nao tem *ELEMENT.")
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
            errors.append("L{0}: *ELASTIC do material {1} dependente de temperatura ({2} linhas de dados "
                          "ou coluna de temperatura) nao implementado; informe propriedades constantes (D10).".format(
                              mat.elastic_line, mat.name, mat.elastic_n_lines))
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

    on = bool(getattr(model, "hyperelastic", False))
    for n, step in enumerate(model.steps, start=1):
        p = getattr(step, "nlgeom_param", None)
        if p == "NO" and on:
            errors.append("Passo {0}: NLGEOM=NO depois de passo nao linear{1} nao implementado "
                          "(o CalculiX nao volta ao linear do zero).".format(
                              n, " (o *HYPERELASTIC liga NLGEOM)" if model.hyperelastic else ""))
        if p == "YES":
            on = True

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
        if is_nl and (
            any(cl.amplitude for cl in step.loads)
            or any(bc.amplitude for bc in step.boundary)
        ):
            errors.append("Passo {0}: *AMPLITUDE com NLGEOM nao implementado (use estatica linear).".format(n))
        if is_nl and step.analysis_type == "heat":
            errors.append("Passo {0}: NLGEOM em passo termico nao implementado.".format(n))

    kinds = {s.analysis_type for s in model.steps}
    if len(kinds) > 1:
        errors.append("Passos mecanicos e termicos no mesmo deck nao implementados (acoplamento).")
    if not model.steps:
        errors.append("O .inp nao tem *STEP (o CalculiX exige ao menos um passo).")

    for n, step in enumerate(model.steps, start=1):
        for dl in step.dloads:
            if dl.face not in DLOAD_PRESSURE_FACES:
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

    # Validacao dos campos de saida ANTES do solve (D1).
    if len(kinds) == 1:
        akind = next(iter(kinds))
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
                if fld not in allowed_fields:
                    errors.append(
                        "L{0}: campo de saida '{1}' em *{2} nao implementado para analise {3} "
                        "(suportados: {4}).".format(
                            req.line, fld, cname, kind_label, sorted(allowed_fields)
                        )
                    )

    if errors:
        raise InpNotImplementedError("O FenicsEDSS recusou o .inp:\n- " + "\n- ".join(errors))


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
