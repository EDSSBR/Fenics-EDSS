#!/usr/bin/env python3
"""
Parser minimo de arquivo .inp (CalculiX/Abaqus) para FeniCS-EDSS.

Um unico caminho para qualquer .inp do CalculiX. O que o FenicsEDSS ainda
nao implementa e recusado com erro explicito (inp_capabilities.py); o
perfil FC (--profile fc) e so um conjunto extra de restricoes (fc_profile.py).
Semantica de passos igual a do CalculiX 2.23 (medida em 17/11/2026):
- *CLOAD repetido no mesmo no/dof dentro de um passo soma;
- num passo novo, o valor do no/dof informado substitui o anterior e os
  demais continuam ativos; OP=NEW remove todas as cargas anteriores;
- *BOUNDARY antes do primeiro *STEP vale para todos os passos; dentro de um
  passo, acrescenta/substitui; OP=NEW remove as condicoes anteriores.
"""

import os
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from fc_profile import (
    EXPLICITLY_IGNORED_KEYWORDS,
    EXPLICITLY_IGNORED_PARAMS,
    FCParseRecord,
    FCProfileError,
    IgnoredItem,
    OutputRequest,
    keyword_params,
    normalize_keyword,
    validate_fc_cards,
    parse_report_payload,
    PARSE_NOT_SOLVED_BANNER,
)


@dataclass
class Node:
    id: int
    x: float
    y: float
    z: float


@dataclass
class Element:
    id: int
    type: str
    nodes: List[int]


@dataclass
class Material:
    name: str
    E: float = 0.0
    nu: float = 0.0
    k: float = 0.0  # condutividade térmica
    # Neo-Hooke lido de *HYPERELASTIC (mu, lambda). None = não informado.
    mu: Optional[float] = None
    lmbda: Optional[float] = None
    hyperelastic: bool = False
    # *HYPERELASTIC: forma (parametro do cartao, ex. "NEO HOOKE"), C10 e D1 do CalculiX,
    # numero de linhas de dados (mais de uma = dependente de temperatura) e linha do cartao.
    hyper_model: Optional[str] = None
    hyper_c10: Optional[float] = None
    hyper_d1: Optional[float] = None
    hyper_n_lines: int = 0
    hyper_line: int = 0
    has_elastic: bool = False
    elastic_line: int = 0
    elastic_n_lines: int = 0
    elastic_temp_dependent: bool = False
    # Fase 4: tipo de *ELASTIC (ISO, ORTHO, ORTHOTROPIC, ENGINEERING CONSTANTS,
    # ANISO, ANISOTROPIC), constantes da primeira temperatura e tabela completa
    # [(T ou None, constantes)] quando ha mais de uma temperatura.
    elastic_type: str = "ISO"
    elastic_constants: List[float] = field(default_factory=list)
    elastic_table: List[Tuple[Optional[float], List[float]]] = field(default_factory=list)
    elastic_type_line: int = 0
    has_conductivity: bool = False
    # *DENSITY: valor (None = nao informado), linha do cartao, linhas de dados e
    # se ha dependencia de temperatura (mais de uma linha ou coluna de temperatura).
    density: Optional[float] = None
    density_line: int = 0
    density_n_lines: int = 0
    density_temp_dependent: bool = False
    density_params: Optional[str] = None
    density_table: List[Tuple[Optional[float], float]] = field(default_factory=list)
    # Fase 6: termica e tabelas de temperatura (D10)
    conductivity_line: int = 0
    conductivity_temp_dependent: bool = False
    conductivity_table: List[Tuple[Optional[float], float]] = field(default_factory=list)
    specific_heat: Optional[float] = None
    specific_heat_line: int = 0
    specific_heat_temp_dependent: bool = False
    specific_heat_table: List[Tuple[Optional[float], float]] = field(default_factory=list)
    has_expansion: bool = False
    expansion: Optional[float] = None
    expansion_zero: float = 0.0
    expansion_type: str = "ISO"
    expansion_line: int = 0
    expansion_temp_dependent: bool = False
    expansion_table: List[Tuple[Optional[float], List[float]]] = field(default_factory=list)
    # Fase 8: *PLASTIC (plasticidade J2 isotropica em pequenas deformacoes)
    has_plastic: bool = False
    plastic_hardening: str = "ISOTROPIC"
    plastic_table: List[Tuple[float, float]] = field(default_factory=list)
    plastic_line: int = 0
    plastic_temp_dependent: bool = False
    plastic_invalid_reason: Optional[str] = None


@dataclass
class BoundaryCondition:
    node: int
    dof: int
    value: float
    amplitude: Optional[str] = None


@dataclass
class ConcentratedLoad:
    node: int
    dof: int
    value: float
    amplitude: Optional[str] = None


@dataclass
class SurfaceLoad:
    elset: str
    face: str
    value: float
    amplitude: Optional[str] = None


@dataclass
class TieConstraint:
    """*TIE, NAME=..., POSITION TOLERANCE=..., ADJUST=YES|NO (CCX 2.23, 7.136)."""
    name: str
    slave_surface: str
    master_surface: str
    position_tolerance: Optional[float] = None
    adjust: bool = True
    line: int = 0


@dataclass
class SurfaceBehavior:
    """*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR|EXPONENTIAL|... (CCX 2.23, 7.131)."""
    pressure_overclosure: str
    values: List[float] = field(default_factory=list)
    line: int = 0


@dataclass
class SurfaceInteraction:
    """*SURFACE INTERACTION, NAME=... (CCX 2.23, 7.132)."""
    name: str
    behavior: Optional[SurfaceBehavior] = None
    line: int = 0


@dataclass
class ContactPair:
    """*CONTACT PAIR, INTERACTION=..., TYPE=... (CCX 2.23, 7.25)."""
    interaction: str
    pair_type: str
    slave_surface: str
    master_surface: str
    small_sliding: bool = False
    line: int = 0


@dataclass
class ClearanceSpec:
    """*CLEARANCE, MASTER=..., SLAVE=..., VALUE=... (CCX 2.23, 7.18)."""
    master_surface: str
    slave_surface: str
    value: float
    line: int = 0


@dataclass
class Surface:
    """*SURFACE, NAME=..., TYPE=ELEMENT|NODE (manual CCX 2.23, 7.129)."""
    name: str
    surf_type: str = "ELEMENT"
    faces: List[Tuple[str, str]] = field(default_factory=list)
    nodes: List[str] = field(default_factory=list)
    line: int = 0


@dataclass
class SurfaceDSLoad:
    """*DSLOAD: pressao aplicada a uma *SURFACE (manual CCX 2.23, 7.45)."""
    surface: str
    kind: str
    value: float
    amplitude: Optional[str] = None
    line: int = 0


@dataclass
class Amplitude:
    """*AMPLITUDE, NAME=..., TIME=STEP TIME|TOTAL TIME, SHIFTX, SHIFTY."""
    name: str
    time_mode: str = "STEP TIME"
    points: List[Tuple[float, float]] = field(default_factory=list)
    shiftx: float = 0.0
    shifty: float = 0.0
    line: int = 0


@dataclass
class Equation:
    terms: List[Tuple[str, int, float]] = field(default_factory=list)
    line: int = 0


@dataclass
class EquationRemove:
    target: str
    dof1: int
    dof2: int
    line: int = 0


@dataclass
class SpringSection:
    elset: str
    stiffness: Optional[float] = None
    dof1: Optional[int] = None
    dof2: Optional[int] = None
    nonlinear: bool = False
    orientation: Optional[str] = None
    temp_dependent: bool = False
    n_lines: int = 0
    line: int = 0


@dataclass
class RigidBody:
    nset: Optional[str] = None
    elset: Optional[str] = None
    ref_node: Optional[int] = None
    rot_node: Optional[int] = None
    line: int = 0


@dataclass
class MPC:
    kind: str
    nodes: List[int] = field(default_factory=list)
    line: int = 0


@dataclass
class BodyLoad:
    """*DLOAD GRAV ou CENTRIF (carga de corpo do CalculiX).

    GRAV: magnitude e direcao (normalizada como o ccx). CENTRIF: omega^2, ponto
    no eixo e direcao do eixo (normalizada como o ccx). 'target' e o ELSET ou
    o id do elemento como escrito; 'elements' e a lista expandida.
    """
    target: str
    kind: str
    magnitude: float
    direction: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    point: Tuple[float, float, float] = (0.0, 0.0, 0.0)
    elements: List[int] = field(default_factory=list)
    amplitude: Optional[str] = None
    line: int = 0


@dataclass
class ConcentratedFlux:
    node: int
    dof: int
    value: float
    amplitude: Optional[str] = None
    line: int = 0


@dataclass
class DistributedFlux:
    target: str
    label: str
    value: float
    amplitude: Optional[str] = None
    line: int = 0


@dataclass
class FilmCondition:
    target: str
    label: str
    sink_temp: float
    h: float
    amplitude: Optional[str] = None
    film_amplitude: Optional[str] = None
    line: int = 0


@dataclass
class RadiateCondition:
    target: str
    label: str
    sink_temp: float
    emissivity: float
    amplitude: Optional[str] = None
    rad_amplitude: Optional[str] = None
    line: int = 0


@dataclass
class NodalTemperature:
    node: int
    value: float
    amplitude: Optional[str] = None
    line: int = 0


@dataclass
class ShellSection:
    elset: str
    material: str
    thickness: Optional[float] = None
    offset: float = 0.0
    composite: bool = False
    nodal_thickness: bool = False
    orientation: Optional[str] = None
    line: int = 0


@dataclass
class BeamSection:
    elset: str
    material: str
    section: str = "RECT"
    dims: List[float] = field(default_factory=list)
    normal: Optional[Tuple[float, float, float]] = None
    offset1: float = 0.0
    offset2: float = 0.0
    line: int = 0


@dataclass
class NodeNormal:
    node_id: int
    nx: float
    ny: float
    nz: float
    elem_id: Optional[int] = None
    line: int = 0


def _parse_float(tok: str) -> float:
    return float(tok.strip().replace("d", "e").replace("D", "e"))


@dataclass
class Step:
    loads: List[ConcentratedLoad] = field(default_factory=list)
    dloads: List[SurfaceLoad] = field(default_factory=list)
    dsloads: List[SurfaceDSLoad] = field(default_factory=list)
    body_loads: List[BodyLoad] = field(default_factory=list)
    boundary: List[BoundaryCondition] = field(default_factory=list)
    boundary_op_new: bool = False
    cload_op_new: bool = False
    dload_op_new: bool = False
    dsload_op_new: bool = False
    heat_steady: bool = False
    line: int = 0
    nlgeom: bool = False
    analysis_type: str = "static"
    static_increments: Optional[List[float]] = None
    step_params: List[str] = field(default_factory=list)
    start_time: float = 0.0
    # NLGEOM do *STEP: None (nao informado), "YES" ou "NO". O CalculiX ignora NLGEOM no *STATIC.
    nlgeom_param: Optional[str] = None
    static_direct: bool = False
    equations: List[Equation] = field(default_factory=list)
    equation_removes: List[EquationRemove] = field(default_factory=list)
    equation_remove_all: bool = False
    frequency_n_modes: Optional[int] = None
    frequency_f_min: Optional[float] = None
    frequency_f_max: Optional[float] = None
    frequency_storage: bool = False
    frequency_line: int = 0
    buckle_n_modes: Optional[int] = None
    buckle_accuracy: Optional[float] = None
    buckle_line: int = 0
    # Fase 7: dinamica
    dyn_dt: Optional[float] = None
    dyn_period: Optional[float] = None
    dyn_alpha: float = -0.05
    dyn_direct: bool = False
    dyn_explicit: bool = False
    dyn_params: List[str] = field(default_factory=list)
    dyn_line: int = 0
    dyn_data: List[float] = field(default_factory=list)
    modal_damping: Optional[Dict] = None
    step_loads_only: List[ConcentratedLoad] = field(default_factory=list)
    # Fase 6: cargas e BCs termicas
    cfluxes: List[ConcentratedFlux] = field(default_factory=list)
    dfluxes: List[DistributedFlux] = field(default_factory=list)
    films: List[FilmCondition] = field(default_factory=list)
    radiates: List[RadiateCondition] = field(default_factory=list)
    temperatures: List[NodalTemperature] = field(default_factory=list)
    cflux_op_new: bool = False
    dflux_op_new: bool = False
    film_op_new: bool = False
    radiate_op_new: bool = False
    temperature_op_new: bool = False
    heat_direct: bool = False
    heat_increments: Optional[List[float]] = None
    heat_deltmx: Optional[float] = None
    # Fase 8: controle incremental (NLGEOM / *PLASTIC)
    total_time_start: float = 0.0
    max_inc: int = 100
    step_loads_spec: Optional[List[Tuple[int, int, float, Optional[str], float]]] = None
    step_bcs_spec: Optional[List[Tuple[int, int, float, Optional[str], float]]] = None
    step_dloads_spec: Optional[List[Tuple[int, str, float, Optional[str], float]]] = None
    step_body_spec: Optional[List[Tuple[BodyLoad, Optional[str], float]]] = None


@dataclass
class INPModel:
    nodes: Dict[int, Node] = field(default_factory=dict)
    elements: Dict[int, Element] = field(default_factory=dict)
    materials: Dict[str, Material] = field(default_factory=dict)
    solid_sections: Dict[str, str] = field(default_factory=dict)
    # Fase 11b: espessura, OFFSET e NODAL THICKNESS de *SOLID SECTION (elementos planos)
    solid_section_thickness: Dict[str, float] = field(default_factory=dict)
    solid_section_thickness_line: Dict[str, int] = field(default_factory=dict)
    solid_section_offset: Dict[str, Tuple[str, int]] = field(default_factory=dict)
    solid_section_nodal_thickness: Dict[str, int] = field(default_factory=dict)
    elsets: Dict[str, List[int]] = field(default_factory=dict)
    nsets: Dict[str, List[int]] = field(default_factory=dict)
    boundary: List[BoundaryCondition] = field(default_factory=list)
    steps: List[Step] = field(default_factory=list)
    analysis_type: str = "static"
    nlgeom: bool = False
    hyperelastic: bool = False
    fc_record: Optional[FCParseRecord] = None
    element_nset_from_node_card: Optional[str] = None
    # *BOUNDARY antes do primeiro *STEP (vale para todos os passos).
    initial_boundary: List[BoundaryCondition] = field(default_factory=list)
    surfaces: Dict[str, Surface] = field(default_factory=dict)
    amplitudes: Dict[str, Amplitude] = field(default_factory=dict)
    includes: List[Dict] = field(default_factory=list)
    initial_temperatures: Dict[int, float] = field(default_factory=dict)
    has_initial_temperature: bool = False
    initial_temp_line: int = 0
    physical_constants: Dict[str, float] = field(default_factory=dict)
    element_lines: Dict[str, int] = field(default_factory=dict)
    spring_elements: Dict[int, Element] = field(default_factory=dict)
    springs: List[SpringSection] = field(default_factory=list)
    equations: List[Equation] = field(default_factory=list)
    rigid_bodies: List[RigidBody] = field(default_factory=list)
    mpcs: List[MPC] = field(default_factory=list)
    # Fase 4: *ORIENTATION (nome -> dict), *SOLID SECTION ORIENTATION= (elset -> nome),
    # *TRANSFORM (lista, a ultima vale para cada no).
    orientations: Dict[str, Dict] = field(default_factory=dict)
    section_orientations: Dict[str, str] = field(default_factory=dict)
    transforms: List[Dict] = field(default_factory=list)
    # Fase 7: *INITIAL CONDITIONS (tipo, alvo, dof, valor, linha) e *DAMPING Rayleigh (alpha, beta, linha)
    initial_conditions: List[Tuple[str, str, int, float, int]] = field(default_factory=list)
    rayleigh: Optional[Tuple[float, float, int]] = None
    # Fase 9: *TIE e contato (*CONTACT PAIR, *SURFACE INTERACTION/BEHAVIOR, *CLEARANCE)
    ties: List[TieConstraint] = field(default_factory=list)
    surface_interactions: Dict[str, SurfaceInteraction] = field(default_factory=dict)
    contact_pairs: List[ContactPair] = field(default_factory=list)
    clearances: List[ClearanceSpec] = field(default_factory=list)
    # Fase 10: cascas e vigas nativas
    shell_sections: List[ShellSection] = field(default_factory=list)
    beam_sections: List[BeamSection] = field(default_factory=list)
    normals: List[NodeNormal] = field(default_factory=list)



def _is_keyword_line(raw: str) -> bool:
    s = raw.strip()
    return s.startswith("*") and not s.startswith("**")


def _param_val(header: str, name: str) -> Optional[str]:
    """Valor de um parametro NAME=VAL no cabecalho de cartao, ou None."""
    target = name.strip().upper()
    for p in keyword_params(header):
        k, eq, v = p.partition("=")
        if eq and k.strip().upper() == target:
            return v.strip()
    return None


def eval_amplitude(amp: Amplitude, t: float) -> float:
    """Interpolacao linear por partes com saturacao nas pontas (tempload.f do CCX 2.23)."""
    pts = amp.points
    if not pts:
        raise FCProfileError("L{0}: *AMPLITUDE '{1}' sem pontos.".format(amp.line, amp.name))
    if t <= pts[0][0]:
        return pts[0][1]
    if t >= pts[-1][0]:
        return pts[-1][1]
    for (t0, a0), (t1, a1) in zip(pts, pts[1:]):
        if t <= t1:
            if t1 == t0:
                return a1
            return a0 + (a1 - a0) * (t - t0) / (t1 - t0)
    return pts[-1][1]


def expand_includes(path: str, _stack: Optional[List[str]] = None) -> Tuple[List[str], List[Dict]]:
    """Expande *INCLUDE, INPUT=<arq> recursivamente.

    Caminhos relativos sao resolvidos, em todos os niveis, a partir do diretorio
    do deck raiz (correspondente ao cwd do CalculiX 2.23).
    """
    abs_path = os.path.abspath(path)
    stack = list(_stack) if _stack else []
    if abs_path in stack:
        raise FCProfileError("*INCLUDE circular detectado: {0}".format(abs_path))
    stack.append(abs_path)
    base_dir = os.path.dirname(stack[0])
    with open(abs_path, "r", errors="replace") as f:
        raw_lines = f.readlines()
    out_lines: List[str] = []
    includes: List[Dict] = []
    for idx, raw in enumerate(raw_lines):
        lineno = idx + 1
        s = raw.strip()
        if s.startswith("*") and not s.startswith("**") and normalize_keyword(s) == "INCLUDE":
            out_lines.append(raw)
            inc_val = _param_val(s, "INPUT")
            if not inc_val:
                raise FCProfileError("L{0}: *INCLUDE sem parametro INPUT=. Cartao: {1}".format(lineno, s))
            inc_clean = inc_val.strip().strip('"').strip("'")
            inc_path = inc_clean if os.path.isabs(inc_clean) else os.path.normpath(os.path.join(base_dir, inc_clean))
            if not os.path.isfile(inc_path):
                raise FCProfileError(
                    "L{0}: *INCLUDE arquivo nao encontrado: '{1}' (resolvido: {2}). "
                    "Incluido por {3}; caminhos relativos partem do diretorio do deck raiz: {4}.".format(
                        lineno, inc_clean, inc_path, abs_path, base_dir
                    )
                )
            includes.append({"input": inc_clean, "path": inc_path, "from_file": abs_path, "line": lineno})
            sub_lines, sub_incs = expand_includes(inc_path, stack)
            out_lines.extend(sub_lines)
            includes.extend(sub_incs)
        else:
            out_lines.append(raw)
    return out_lines, includes



def _resolve_set_aliases(sets, aliases):
    """Expande referencias a outros sets (ex.: ELSET Eall -> Evolumes)."""
    pending = {k: list(v) for k, v in aliases.items()}
    for _ in range(16):
        progressed = False
        for name, refs in list(pending.items()):
            still = []
            for ref in refs:
                hit = None
                for key in sets:
                    if key.upper() == ref.upper():
                        hit = key
                        break
                if hit is not None and (hit.upper() != name.upper()):
                    sets.setdefault(name, []).extend(sets.get(hit, []))
                    progressed = True
                else:
                    still.append(ref)
            pending[name] = still
        if not progressed:
            break


# Numero de nos por tipo de elemento (para ler linhas de continuacao).
NODES_PER_ELEMENT = {
    "C3D4": 4, "C3D6": 6, "C3D8": 8, "C3D8R": 8, "C3D8I": 8,
    "C3D10": 10, "C3D10T": 10, "C3D15": 15, "C3D20": 20, "C3D20R": 20,
    "S3": 3, "S4": 4, "S4R": 4, "S6": 6, "S8": 8, "S8R": 8,
    "B31": 2, "B32": 3, "B32R": 3,
    "CPS3": 3, "CPE3": 3, "CPS4": 4, "CPE4": 4, "CPS4R": 4, "CPE4R": 4,
    "CPS6": 6, "CPE6": 6, "CPS8": 8, "CPE8": 8, "CPS8R": 8, "CPE8R": 8,
    "CAX3": 3, "CAX4": 4, "CAX4R": 4, "CAX6": 6, "CAX8": 8, "CAX8R": 8,
}


def _op_new(line: str) -> bool:
    m = re.search(r"\bOP\s*=\s*(\w+)", line, flags=re.IGNORECASE)
    if not m:
        return False
    op = m.group(1).upper()
    if op not in ("NEW", "MOD"):
        raise FCProfileError("Parametro OP={0} invalido em: {1}".format(m.group(1), line.strip()))
    return op == "NEW"


def _set_targets(model, target: str, lineno: int, card: str) -> List[int]:
    """No (numero) ou nome de NSET -> lista de nos. NSET inexistente e erro."""
    if target.lstrip("+-").isdigit():
        return [int(target)]
    for nset_name, nodes in model.nsets.items():
        if nset_name.upper() == target.upper():
            return list(nodes)
    raise FCProfileError(
        "L{0}: *{1} referencia NSET inexistente: {2!r}".format(lineno, card, target)
    )


def _lookup_set(sets, ref: str, owner: str, lineno: int, card: str) -> List[int]:
    """Conteudo de um set ja definido, referenciado por nome dentro de outro set."""
    for key, vals in sets.items():
        if key.upper() == ref.upper():
            if key.upper() == owner.upper():
                raise FCProfileError("L{0}: *{1} {2} referencia a si mesmo".format(lineno, card, owner))
            return list(vals)
    raise FCProfileError(
        "L{0}: *{1} {2} referencia {3!r}, que nao e numero nem {1} definido antes".format(
            lineno, card, owner, ref
        )
    )


def _read_set_block(lines, i, generate):
    """Le os dados de *NSET/*ELSET. Devolve (ids, aliases, i)."""
    ids: List[int] = []
    aliases: List[str] = []
    while i < len(lines) and not _is_keyword_line(lines[i]):
        raw = lines[i].strip()
        if not raw or raw.startswith("**"):
            i += 1
            continue
        parts = [p.strip() for p in raw.split(",") if p.strip()]
        if generate:
            try:
                nums = [int(p) for p in parts]
            except ValueError as exc:
                raise FCProfileError(
                    "L{0}: GENERATE espera inicio, fim[, passo]: {1}".format(i + 1, raw)
                ) from exc
            if len(nums) not in (2, 3) or (len(nums) == 3 and nums[2] <= 0):
                raise FCProfileError(
                    "L{0}: GENERATE espera inicio, fim[, passo]: {1}".format(i + 1, raw)
                )
            step = nums[2] if len(nums) == 3 else 1
            ids.extend(range(nums[0], nums[1] + 1, step))
        else:
            for tok in parts:
                try:
                    ids.append(int(tok))
                except ValueError:
                    aliases.append(tok)
        i += 1
    return ids, aliases, i


def _unit(vec, lineno: int, what: str) -> Tuple[float, float, float]:
    import math
    n = math.sqrt(sum(v * v for v in vec))
    if not n > 0.0:
        raise FCProfileError("L{0}: *DLOAD {1} com vetor nulo.".format(lineno, what))
    return tuple(v / n for v in vec)


def _parse_body_load(parts, kind: str, lineno: int, raw: str) -> "BodyLoad":
    """Le 'elset, GRAV, g, dx, dy, dz' ou 'elset, CENTRIF, w2, px, py, pz, ax, ay, az'."""
    need = 4 if kind == "GRAV" else 7
    vals = list(parts[2:])
    while vals and vals[-1] == "":
        vals.pop()
    if len(vals) != need:
        raise FCProfileError(
            "L{0}: *DLOAD {1} espera {2} valores ({3}). Linha: {4}".format(
                lineno, kind, need,
                "magnitude, dx, dy, dz" if kind == "GRAV" else "omega^2, ponto x,y,z, eixo x,y,z", raw))
    try:
        nums = [float(v) for v in vals]
    except ValueError as exc:
        raise FCProfileError("L{0}: *DLOAD {1} com valor invalido: {2}".format(lineno, kind, raw)) from exc
    if kind == "GRAV":
        return BodyLoad(parts[0], "GRAV", nums[0], _unit(nums[1:4], lineno, "GRAV"), line=lineno)
    return BodyLoad(parts[0], "CENTRIF", nums[0], _unit(nums[4:7], lineno, "CENTRIF"),
                    tuple(nums[1:4]), line=lineno)


def parse_inp(path: str, debug: int = 0, profile: Optional[str] = None) -> INPModel:
    """Le um arquivo .inp e retorna um INPModel."""
    model = INPModel()
    current_material = None
    current_interaction = None
    current_step = None
    fc_record = FCParseRecord()
    model.fc_record = fc_record
    elset_aliases = {}
    nset_aliases = {}
    profile_fc = (profile or "").strip().lower() == "fc"


    lines, model.includes = expand_includes(path)

    i = 0
    while i < len(lines):
        line = lines[i].strip()
        if not line or line.startswith("**"):
            i += 1
            continue

        if not line.startswith("*"):
            i += 1
            continue

        key = normalize_keyword(line)
        lineno = i + 1
        fc_record.keywords.append((lineno, line))
        upper = line.upper()

        if key == "NODE":
            nset_m = re.search(r"NSET\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            nset_name = nset_m.group(1) if nset_m else None
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                parts = [p.strip() for p in lines[i].split(",")]
                _node_text = lines[i].strip()
                if _node_text and not _node_text.startswith("**"):
                    # Fase 11b: no CalculiX, coordenadas omitidas valem zero (inclusive a linha so com o id).
                    if not parts[0]:
                        raise FCProfileError("L{0}: *NODE sem numero do no ({1}).".format(i + 1, _node_text))
                    nid = int(parts[0])
                    xyz = []
                    for p_ in (parts[1:4] + ["", "", ""])[:3]:
                        xyz.append(float(p_) if p_ else 0.0)
                    model.nodes[nid] = Node(nid, xyz[0], xyz[1], xyz[2])
                    if nset_name:
                        model.nsets.setdefault(nset_name, []).append(nid)
                elif False:
                    nid = int(parts[0])
                    model.nodes[nid] = Node(nid, float(parts[1]), float(parts[2]), float(parts[3]))
                i += 1
            continue

        if key == "ELEMENT":
            match = re.search(r"TYPE\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            if match:
                etype = match.group(1).upper()
            else:
                raise FCProfileError(
                    "L{0}: *ELEMENT sem TYPE (o CalculiX exige TYPE; sem default C3D8).".format(lineno)
                )
            elset_m = re.search(r"ELSET\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            elset_name = elset_m.group(1) if elset_m else None
            model.element_lines.setdefault(etype, lineno)
            if etype in ("SPRINGA", "SPRING1", "SPRING2"):
                expected_sp = 1 if etype == "SPRING1" else 2
                i += 1
                e_ids = []
                while i < len(lines) and not _is_keyword_line(lines[i]):
                    raw = lines[i].strip()
                    if raw and not raw.startswith("**"):
                        toks = [p.strip() for p in raw.split(",") if p.strip()]
                        if len(toks) >= 1 + expected_sp:
                            try:
                                eid = int(toks[0])
                                enodes = [int(t) for t in toks[1:1 + expected_sp]]
                                model.spring_elements[eid] = Element(id=eid, type=etype, nodes=enodes)
                                e_ids.append(eid)
                            except ValueError:
                                pass
                    i += 1
                if elset_name and e_ids:
                    model.elsets.setdefault(elset_name, []).extend(e_ids)
                continue
            # Fase 3: C3D20/C3D20R lidos com os 20 nos (continuacoes incluidas).
            supported_elem = etype in ("C3D4", "C3D6", "C3D8", "C3D10", "C3D20", "C3D20R", "S3", "S4", "S4R", "S6", "S8", "S8R", "B31", "B32", "B32R",
            "CPS3", "CPS4", "CPS4R", "CPS6", "CPS8", "CPS8R", "CPE3", "CPE4", "CPE4R", "CPE6", "CPE8", "CPE8R",
            "CAX3", "CAX4", "CAX4R", "CAX6", "CAX8", "CAX8R")
            npe = NODES_PER_ELEMENT.get(etype)
            i += 1
            if not supported_elem:
                # Elemento nao suportado (ex.: C3D20R): registra o tipo sem exigir
                # contagem de nos, para validate_capabilities recusar com "nao implementado".
                stub_id = None
                while i < len(lines) and not _is_keyword_line(lines[i]):
                    raw = lines[i].strip()
                    if raw and not raw.startswith("**") and stub_id is None:
                        toks = [p.strip() for p in raw.split(",") if p.strip()]
                        if toks and toks[0].lstrip("-").isdigit():
                            stub_id = int(toks[0])
                    i += 1
                eid = stub_id if stub_id is not None else -(len(model.elements) + 1)
                model.elements[eid] = Element(eid, etype, [])
                if elset_name:
                    model.elsets.setdefault(elset_name, []).append(eid)
                continue
            pending: List[int] = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    pending.extend(int(p) for p in raw.split(",") if p.strip())
                    if npe is None or len(pending) >= npe + 1:
                        if npe is not None and len(pending) != npe + 1:
                            raise FCProfileError(
                                "L{0}: *ELEMENT: elemento {1} {2} com {3} nos (esperado {4}).".format(
                                    i + 1, pending[0], etype, len(pending) - 1, npe
                                )
                            )
                        if len(pending) >= 2:
                            eid = pending[0]
                            model.elements[eid] = Element(eid, etype, pending[1:])
                            if elset_name:
                                model.elsets.setdefault(elset_name, []).append(eid)
                        pending = []
                i += 1
            if pending:
                raise FCProfileError(
                    "L{0}: elemento {1} {2} incompleto ({3} nos).".format(
                        lineno, pending[0], etype, len(pending) - 1
                    )
                )
            continue

        if key == "MATERIAL":
            match = re.search(r"NAME\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            if match:
                current_material = match.group(1)
                model.materials[current_material] = Material(name=current_material)
            i += 1
            continue

        if key == "ELASTIC" and current_material:
            mat = model.materials[current_material]
            mat.elastic_line = lineno
            etype = (_param_val(line, "TYPE") or "ISO").upper()
            etype = " ".join(etype.split())
            mat.elastic_type = etype
            mat.elastic_type_line = lineno
            i += 1
            rows = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s_ = lines[i].strip()
                if s_ and not s_.startswith("**"):
                    rows.append((i + 1, s_))
                i += 1
            mat.elastic_n_lines += len(rows)
            vals: List[float] = []
            bad = None
            for ln, d in rows:
                for x in d.split(","):
                    x = x.strip()
                    if not x:
                        continue
                    try:
                        vals.append(float(x))
                    except ValueError:
                        bad = (ln, d)
            if bad is not None:
                raise FCProfileError("L{0}: *ELASTIC com valor invalido: {1}".format(bad[0], bad[1]))
            if etype in ("ISO", "ISOTROPIC"):
                if rows:
                    ln, d = rows[0]
                    parts = [x.strip() for x in d.split(",")]
                    if len(parts) >= 2:
                        mat.E = float(parts[0])
                        mat.nu = float(parts[1])
                        mat.has_elastic = True
                    if len([x for x in parts[2:] if x]) > 0:
                        mat.elastic_temp_dependent = True
                if len(rows) > 1:
                    mat.elastic_temp_dependent = True
                # Fase 6 (D10): guarda a tabela E, nu, T para interpolar com campo de temperatura.
                iso_rows = []
                for ln_, d_ in rows:
                    ps = [x.strip() for x in d_.split(",") if x.strip()]
                    if len(ps) >= 2:
                        iso_rows.append((float(ps[2]) if len(ps) >= 3 else None, [float(ps[0]), float(ps[1])]))
                mat.elastic_table = iso_rows
                continue
            # Ortotropico / constantes de engenharia / anisotropico (Fase 4).
            nconst = 21 if etype in ("ANISO", "ANISOTROPIC") else 9
            table = []
            k = 0
            while k < len(vals):
                consts = vals[k:k + nconst]
                if len(consts) < nconst:
                    raise FCProfileError(
                        "L{0}: *ELASTIC, TYPE={1} incompleto: esperadas {2} constantes, lidas {3}.".format(
                            lineno, etype, nconst, len(consts)))
                k += nconst
                temp = None
                # temperatura opcional: se o proximo valor inicia novo conjunto so se
                # restarem mais que nconst valores; um unico valor restante e a temperatura.
                if k < len(vals) and (len(vals) - k) <= 1:
                    temp = vals[k]
                    k += 1
                elif k < len(vals) and (len(vals) - k) > nconst:
                    temp = vals[k]
                    k += 1
                table.append((temp, consts))
            if not table:
                raise FCProfileError("L{0}: *ELASTIC, TYPE={1} sem dados.".format(lineno, etype))
            mat.elastic_table = table
            mat.elastic_constants = list(table[0][1])
            mat.has_elastic = True
            if len(table) > 1 or table[0][0] is not None:
                mat.elastic_temp_dependent = True
            continue

        if key == "PLASTIC" and current_material:
            mat = model.materials[current_material]
            mat.has_plastic = True
            mat.plastic_line = lineno
            hard = (_param_val(line, "HARDENING") or "ISOTROPIC").strip().upper()
            mat.plastic_hardening = " ".join(hard.split())
            i += 1
            rows = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s_ = lines[i].strip()
                if s_ and not s_.startswith("**"):
                    rows.append((i + 1, s_))
                i += 1
            table = []
            for ln, d in rows:
                parts = [x.strip() for x in d.split(",") if x.strip()]
                if len(parts) >= 3:
                    mat.plastic_temp_dependent = True
                if len(parts) < 2:
                    mat.plastic_invalid_reason = (
                        "L{0}: *PLASTIC com menos de 2 valores (esperado tensao_escoamento, deformacao_plastica): {1}".format(ln, d)
                    )
                    continue
                try:
                    sy = float(parts[0])
                    ep = float(parts[1])
                except ValueError:
                    mat.plastic_invalid_reason = "L{0}: *PLASTIC com valor invalido: {1}".format(ln, d)
                    continue
                table.append((sy, ep))
            mat.plastic_table = table
            continue

        if key == "HYPERELASTIC" and current_material:
            mat = model.materials[current_material]
            mat.hyperelastic = True
            model.hyperelastic = True
            mat.hyper_line = lineno
            forms = [p.strip().upper() for p in keyword_params(line)]
            mat.hyper_model = " ".join(forms) if forms else ""
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                data = lines[i].strip()
                if data and not data.startswith("**"):
                    parts = [p.strip() for p in data.split(",") if p.strip()]
                    mat.hyper_n_lines += 1
                    if mat.hyper_n_lines == 1:
                        try:
                            vals = [float(p) for p in parts]
                        except ValueError as exc:
                            raise FCProfileError(
                                "L{0}: *HYPERELASTIC com valor invalido: {1}".format(i + 1, data)) from exc
                        if vals:
                            mat.mu = vals[0]
                            mat.hyper_c10 = vals[0]
                        if len(vals) >= 2:
                            mat.lmbda = vals[1]
                            mat.hyper_d1 = vals[1]
                i += 1
            continue

        if key == "DENSITY" and current_material:
            mat = model.materials[current_material]
            mat.density_line = lineno
            params = keyword_params(line)
            if params:
                mat.density_params = ", ".join(params)
            i += 1
            rows = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                d = lines[i].strip()
                if d and not d.startswith("**"):
                    rows.append((i + 1, d))
                i += 1
            mat.density_n_lines += len(rows)
            for ln, d in rows:
                parts = [x.strip() for x in d.split(",") if x.strip()]
                if not parts:
                    continue
                try:
                    val = float(parts[0])
                    t_val = float(parts[1]) if len(parts) >= 2 else None
                except ValueError as exc:
                    raise FCProfileError("L{0}: *DENSITY com valor invalido: {1}".format(ln, d)) from exc
                if mat.density is None:
                    mat.density = val
                mat.density_table.append((t_val, val))
                if t_val is not None:
                    mat.density_temp_dependent = True
            if len(rows) > 1:
                mat.density_temp_dependent = True
            continue

        if key == "CONDUCTIVITY" and current_material:
            mat = model.materials[current_material]
            mat.conductivity_line = lineno
            i += 1
            rows_k = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s = lines[i].strip()
                if s and not s.startswith("**"):
                    rows_k.append((i + 1, s))
                i += 1
            for ln, s in rows_k:
                parts = [p.strip() for p in s.split(",") if p.strip()]
                if not parts:
                    continue
                try:
                    kv = float(parts[0])
                    tv = float(parts[1]) if len(parts) >= 2 else None
                except ValueError as exc:
                    raise FCProfileError("L{0}: *CONDUCTIVITY invalida: {1}".format(ln, s)) from exc
                if not mat.has_conductivity:
                    mat.k = kv
                    mat.has_conductivity = True
                mat.conductivity_table.append((tv, kv))
                if tv is not None:
                    mat.conductivity_temp_dependent = True
            if len(rows_k) > 1:
                mat.conductivity_temp_dependent = True
            continue

        if key == "SPECIFIC HEAT" and current_material:
            mat = model.materials[current_material]
            mat.specific_heat_line = lineno
            i += 1
            rows_cp = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s = lines[i].strip()
                if s and not s.startswith("**"):
                    rows_cp.append((i + 1, s))
                i += 1
            for ln, s in rows_cp:
                parts = [p.strip() for p in s.split(",") if p.strip()]
                if not parts:
                    continue
                try:
                    cpv = float(parts[0])
                    tv = float(parts[1]) if len(parts) >= 2 else None
                except ValueError as exc:
                    raise FCProfileError("L{0}: *SPECIFIC HEAT invalido: {1}".format(ln, s)) from exc
                if mat.specific_heat is None:
                    mat.specific_heat = cpv
                mat.specific_heat_table.append((tv, cpv))
                if tv is not None:
                    mat.specific_heat_temp_dependent = True
            if len(rows_cp) > 1:
                mat.specific_heat_temp_dependent = True
            continue

        if key == "EXPANSION" and current_material:
            mat = model.materials[current_material]
            mat.expansion_line = lineno
            mat.expansion_type = (_param_val(line, "TYPE") or "ISO").upper()
            zero_raw = _param_val(line, "ZERO")
            if zero_raw is not None:
                try:
                    mat.expansion_zero = float(zero_raw)
                except ValueError as exc:
                    raise FCProfileError("L{0}: *EXPANSION, ZERO invalido: {1}".format(lineno, zero_raw)) from exc
            i += 1
            rows_exp = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s = lines[i].strip()
                if s and not s.startswith("**"):
                    rows_exp.append((i + 1, s))
                i += 1
            for ln, s in rows_exp:
                parts = [p.strip() for p in s.split(",") if p.strip()]
                if not parts:
                    continue
                try:
                    vals = [float(x) for x in parts]
                except ValueError as exc:
                    raise FCProfileError("L{0}: *EXPANSION invalido: {1}".format(ln, s)) from exc
                if mat.expansion_type in ("ISO", "ISOTROPIC"):
                    av = vals[0]
                    tv = vals[1] if len(vals) >= 2 else None
                    if not mat.has_expansion:
                        mat.expansion = av
                        mat.has_expansion = True
                    mat.expansion_table.append((tv, [av]))
                    if tv is not None:
                        mat.expansion_temp_dependent = True
                else:
                    if not mat.has_expansion:
                        mat.expansion = vals[0]
                        mat.has_expansion = True
                    mat.expansion_table.append((None, vals))
            if len(rows_exp) > 1:
                mat.expansion_temp_dependent = True
            continue

        if key == "PHYSICAL CONSTANTS":
            az = _param_val(line, "ABSOLUTE ZERO")
            sb = _param_val(line, "STEFAN BOLTZMANN")
            if az is not None:
                try:
                    model.physical_constants["absolute_zero"] = float(az)
                except ValueError as exc:
                    raise FCProfileError("L{0}: *PHYSICAL CONSTANTS, ABSOLUTE ZERO invalido: {1}".format(lineno, az)) from exc
            if sb is not None:
                try:
                    model.physical_constants["stefan_boltzmann"] = float(sb)
                except ValueError as exc:
                    raise FCProfileError("L{0}: *PHYSICAL CONSTANTS, STEFAN BOLTZMANN invalido: {1}".format(lineno, sb)) from exc
            i += 1
            continue

        if key == "INITIAL CONDITIONS" and (_param_val(line, "TYPE") or "").upper() == "TEMPERATURE":
            # Fase 6: temperatura inicial. Os demais tipos (DISPLACEMENT, VELOCITY)
            # seguem para o tratamento da Fase 7, mais abaixo.
            ic_type = "TEMPERATURE"
            i += 1
            if ic_type == "TEMPERATURE":
                model.has_initial_temperature = True
                model.initial_temp_line = lineno
                while i < len(lines) and not _is_keyword_line(lines[i]):
                    raw = lines[i].strip()
                    if raw and not raw.startswith("**"):
                        parts = [p.strip() for p in raw.split(",") if p.strip()]
                        if len(parts) >= 2:
                            try:
                                tval = float(parts[1])
                            except ValueError as exc:
                                raise FCProfileError("L{0}: *INITIAL CONDITIONS invalido: {1}".format(i + 1, raw)) from exc
                            for nid in _set_targets(model, parts[0], i + 1, "INITIAL CONDITIONS"):
                                model.initial_temperatures[nid] = tval
                    i += 1
            continue

        if key in ("ORIENTATION", "TRANSFORM"):
            i += 1
            data: List[str] = []
            data_lines: List[int] = []
            extra: List[str] = []
            first = True
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s_ = lines[i].strip()
                if s_ and not s_.startswith("**"):
                    if first:
                        data.extend([x.strip() for x in s_.split(",")])
                        data_lines.append(i + 1)
                        first = False
                    else:
                        extra.extend([x.strip() for x in s_.split(",")])
                i += 1
            try:
                nums = [float(x) for x in data if x]
            except ValueError:
                raise FCProfileError(
                    "L{0}: *{1} com definicao por *DISTRIBUTION ('{2}') nao implementado no FenicsEDSS.".format(
                        lineno, key, ", ".join(data)))
            rec = {"line": lineno, "data": nums, "extra": extra, "header": line.strip()}
            if key == "ORIENTATION":
                name = _param_val(line, "NAME") or ""
                system = (_param_val(line, "SYSTEM") or "RECTANGULAR").upper()
                rec.update({"name": name, "cylindrical": system.startswith("C")})
                if extra:
                    try:
                        axis = int(float(extra[0]))
                        angle = float(extra[1])
                    except (ValueError, IndexError):
                        raise FCProfileError("L{0}: *ORIENTATION com 2a linha invalida.".format(lineno))
                    if not rec["cylindrical"]:
                        from fc_materials import apply_orientation_rotation
                        rec["data"] = apply_orientation_rotation(nums, axis, angle)
                    else:
                        rec["rotation_on_cylindrical"] = True
                model.orientations[name.upper()] = rec
            else:
                nset = _param_val(line, "NSET") or ""
                typ = (_param_val(line, "TYPE") or "R").upper()
                rec.update({"nset": nset, "cylindrical": typ.startswith("C")})
                model.transforms.append(rec)
            continue

        if key == "SOLID SECTION":
            match_elset = re.search(r"ELSET\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            match_mat = re.search(r"MATERIAL\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            if match_elset and match_mat:
                model.solid_sections[match_elset.group(1)] = match_mat.group(1)
                ori_ss = _param_val(line, "ORIENTATION")
                if ori_ss:
                    model.section_orientations[match_elset.group(1)] = ori_ss
                # Fase 11b: espessura de elementos planos (2o campo da linha de dados; padrao 1).
                j = i + 1
                while j < len(lines) and (not lines[j].strip() or lines[j].strip().startswith("**")):
                    j += 1
                if j < len(lines) and not _is_keyword_line(lines[j]):
                    tok = lines[j].split(",")[0].strip()
                    if tok:
                        try:
                            model.solid_section_thickness[match_elset.group(1)] = _parse_float(tok)
                            model.solid_section_thickness_line[match_elset.group(1)] = lineno
                        except ValueError:
                            pass
                off_ss = _param_val(line, "OFFSET")
                if off_ss is not None:
                    model.solid_section_offset[match_elset.group(1)] = (off_ss, lineno)
                if "NODAL THICKNESS" in upper:
                    model.solid_section_nodal_thickness[match_elset.group(1)] = lineno
            i += 1
            continue

        if key == "SHELL SECTION":
            elset_s = _param_val(line, "ELSET") or ""
            mat_s = _param_val(line, "MATERIAL") or ""
            ori_s = _param_val(line, "ORIENTATION")
            off_raw = _param_val(line, "OFFSET")
            off_v = 0.0
            if off_raw is not None:
                try:
                    off_v = _parse_float(off_raw)
                except ValueError:
                    off_v = float("nan")
            is_comp = "COMPOSITE" in upper
            is_nt = "NODAL THICKNESS" in upper
            sec = ShellSection(
                elset=elset_s,
                material=mat_s,
                thickness=None,
                offset=off_v,
                composite=is_comp,
                nodal_thickness=is_nt,
                orientation=ori_s,
                line=lineno,
            )
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**") and sec.thickness is None:
                    parts = [p.strip() for p in raw.split(",") if p.strip()]
                    if parts:
                        try:
                            sec.thickness = _parse_float(parts[0])
                        except ValueError:
                            pass
                i += 1
            model.shell_sections.append(sec)
            continue

        if key == "BEAM SECTION":
            elset_b = _param_val(line, "ELSET") or ""
            mat_b = _param_val(line, "MATERIAL") or ""
            sect_b = (_param_val(line, "SECTION") or "RECT").upper()
            off1_raw = _param_val(line, "OFFSET1")
            off2_raw = _param_val(line, "OFFSET2")
            off1_v = 0.0
            off2_v = 0.0
            if off1_raw is not None:
                try:
                    off1_v = _parse_float(off1_raw)
                except ValueError:
                    off1_v = float("nan")
            if off2_raw is not None:
                try:
                    off2_v = _parse_float(off2_raw)
                except ValueError:
                    off2_v = float("nan")
            bsec = BeamSection(
                elset=elset_b,
                material=mat_b,
                section=sect_b,
                dims=[],
                normal=None,
                offset1=off1_v,
                offset2=off2_v,
                line=lineno,
            )
            i += 1
            data_row = 0
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",") if p.strip()]
                    if data_row == 0:
                        try:
                            bsec.dims = [_parse_float(p) for p in parts]
                        except ValueError:
                            bsec.dims = []
                    elif data_row == 1 and len(parts) >= 3:
                        try:
                            bsec.normal = (_parse_float(parts[0]), _parse_float(parts[1]), _parse_float(parts[2]))
                        except ValueError:
                            bsec.normal = None
                    data_row += 1
                i += 1
            model.beam_sections.append(bsec)
            continue

        if key == "NORMAL":
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",") if p.strip()]
                    try:
                        if len(parts) >= 5:
                            model.normals.append(NodeNormal(
                                elem_id=int(parts[0]), node_id=int(parts[1]),
                                nx=_parse_float(parts[2]), ny=_parse_float(parts[3]), nz=_parse_float(parts[4]),
                                line=i + 1,
                            ))
                        elif len(parts) == 4:
                            model.normals.append(NodeNormal(
                                elem_id=None, node_id=int(parts[0]),
                                nx=_parse_float(parts[1]), ny=_parse_float(parts[2]), nz=_parse_float(parts[3]),
                                line=i + 1,
                            ))
                    except ValueError:
                        pass
                i += 1
            continue

        if key == "NSET":
            match = re.search(r"NSET\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            if match:
                nset_name = match.group(1)
                model.nsets.setdefault(nset_name, [])
                ids, al, i = _read_set_block(lines, i + 1, "GENERATE" in upper)
                model.nsets[nset_name].extend(ids)
                for ref in al:
                    model.nsets[nset_name].extend(_lookup_set(model.nsets, ref, nset_name, lineno, "NSET"))
                continue
            i += 1
            continue

        if key == "ELSET":
            match = re.search(r"ELSET\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            if match:
                elset_name = match.group(1)
                model.elsets.setdefault(elset_name, [])
                ids, al, i = _read_set_block(lines, i + 1, "GENERATE" in upper)
                model.elsets[elset_name].extend(ids)
                for ref in al:
                    model.elsets[elset_name].extend(_lookup_set(model.elsets, ref, elset_name, lineno, "ELSET"))
                continue
            i += 1
            continue

        if key == "INCLUDE":
            # O conteudo ja foi expandido por expand_includes(); so avanca o cabecalho.
            i += 1
            continue

        if key not in ("SURFACE BEHAVIOR", "FRICTION", "CONTACT DAMPING", "GAP CONDUCTANCE", "GAP HEAT GENERATION"):
            current_interaction = None

        if key == "SURFACE INTERACTION":
            if current_step is not None:
                raise FCProfileError(
                    "L{0}: *SURFACE INTERACTION deve ser declarado antes de *STEP.".format(lineno)
                )
            iname = _param_val(line, "NAME")
            if not iname:
                raise FCProfileError("L{0}: *SURFACE INTERACTION sem parametro NAME=.".format(lineno))
            si = SurfaceInteraction(name=iname, line=lineno)
            model.surface_interactions[iname.upper()] = si
            current_interaction = si
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                i += 1
            continue

        if key == "SURFACE BEHAVIOR":
            if current_interaction is None:
                raise FCProfileError(
                    "L{0}: *SURFACE BEHAVIOR deve seguir imediatamente um *SURFACE INTERACTION.".format(lineno)
                )
            po = (_param_val(line, "PRESSURE-OVERCLOSURE") or "HARD").strip().upper()
            i += 1
            vals: List[float] = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    for tok in raw.split(","):
                        tok = tok.strip()
                        if tok:
                            try:
                                vals.append(float(tok))
                            except ValueError as exc:
                                raise FCProfileError(
                                    "L{0}: *SURFACE BEHAVIOR valor invalido: '{1}'.".format(i + 1, tok)
                                ) from exc
                i += 1
            current_interaction.behavior = SurfaceBehavior(
                pressure_overclosure=po, values=vals, line=lineno
            )
            continue

        if key == "CONTACT PAIR":
            if current_step is not None:
                raise FCProfileError(
                    "L{0}: *CONTACT PAIR deve ser declarado antes de *STEP.".format(lineno)
                )
            iname = _param_val(line, "INTERACTION")
            if not iname:
                raise FCProfileError("L{0}: *CONTACT PAIR sem parametro INTERACTION=.".format(lineno))
            ptype = (_param_val(line, "TYPE") or "NODE TO SURFACE").strip().upper()
            ptype = " ".join(ptype.split())
            small_sl = any(
                " ".join(p.split("=", 1)[0].strip().upper().split()) == "SMALL SLIDING"
                for p in keyword_params(line)
            )
            i += 1
            n_cp = 0
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",") if p.strip()]
                    if len(parts) < 2:
                        raise FCProfileError(
                            "L{0}: *CONTACT PAIR espera 'superficie_escrava, superficie_mestra'. Linha: {1}".format(
                                i + 1, raw
                            )
                        )
                    model.contact_pairs.append(ContactPair(
                        interaction=iname,
                        pair_type=ptype,
                        slave_surface=parts[0],
                        master_surface=parts[1],
                        small_sliding=small_sl,
                        line=lineno,
                    ))
                    n_cp += 1
                i += 1
            if n_cp == 0:
                raise FCProfileError("L{0}: *CONTACT PAIR sem par de superficies.".format(lineno))
            continue

        if key == "CLEARANCE":
            m_s = _param_val(line, "MASTER")
            s_s = _param_val(line, "SLAVE")
            v_s = _param_val(line, "VALUE")
            if not m_s or not s_s or v_s is None:
                raise FCProfileError(
                    "L{0}: *CLEARANCE exige MASTER=, SLAVE= e VALUE=. Cartao: {1}".format(lineno, line)
                )
            try:
                v_f = float(v_s)
            except ValueError as exc:
                raise FCProfileError(
                    "L{0}: *CLEARANCE VALUE invalido: {1}".format(lineno, line)
                ) from exc
            model.clearances.append(ClearanceSpec(
                master_surface=m_s, slave_surface=s_s, value=v_f, line=lineno
            ))
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                i += 1
            continue

        if key == "TIE":
            if current_step is not None:
                raise FCProfileError(
                    "L{0}: *TIE deve ser declarado antes de *STEP (nivel de modelo).".format(lineno)
                )
            tname = _param_val(line, "NAME")
            if not tname:
                raise FCProfileError("L{0}: *TIE sem parametro NAME=. Cartao: {1}".format(lineno, line))
            tol_s = _param_val(line, "POSITION TOLERANCE")
            pos_tol = None
            if tol_s is not None:
                try:
                    pos_tol = float(tol_s)
                except ValueError as exc:
                    raise FCProfileError(
                        "L{0}: *TIE POSITION TOLERANCE invalido: {1}".format(lineno, line)
                    ) from exc
            adj_s = _param_val(line, "ADJUST")
            adjust = True
            if adj_s is not None:
                adj_u = adj_s.strip().upper()
                if adj_u == "YES":
                    adjust = True
                elif adj_u == "NO":
                    adjust = False
                else:
                    raise FCProfileError(
                        "L{0}: *TIE ADJUST={1} invalido (use YES ou NO).".format(lineno, adj_s)
                    )
            i += 1
            n_pairs = 0
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",") if p.strip()]
                    if len(parts) < 2:
                        raise FCProfileError(
                            "L{0}: *TIE espera 'superficie_escrava, superficie_mestra'. Linha: {1}".format(
                                i + 1, raw
                            )
                        )
                    model.ties.append(TieConstraint(
                        name=tname,
                        slave_surface=parts[0],
                        master_surface=parts[1],
                        position_tolerance=pos_tol,
                        adjust=adjust,
                        line=lineno,
                    ))
                    n_pairs += 1
                i += 1
            if n_pairs == 0:
                raise FCProfileError("L{0}: *TIE '{1}' sem par de superficies.".format(lineno, tname))
            continue

        if key == "SURFACE":
            sname = _param_val(line, "NAME")
            if not sname:
                raise FCProfileError("L{0}: *SURFACE sem parametro NAME=. Cartao: {1}".format(lineno, line))
            stype = (_param_val(line, "TYPE") or "ELEMENT").strip().upper()
            if stype not in ("ELEMENT", "NODE"):
                raise FCProfileError(
                    "L{0}: *SURFACE TYPE={1} nao suportado (use ELEMENT ou NODE).".format(lineno, stype)
                )
            skey = sname.upper()
            if skey in model.surfaces:
                surf = model.surfaces[skey]
                if surf.surf_type != stype:
                    raise FCProfileError(
                        "L{0}: *SURFACE '{1}' mistura TYPE={2} e TYPE={3}.".format(
                            lineno, sname, surf.surf_type, stype
                        )
                    )
            else:
                surf = Surface(name=sname, surf_type=stype, line=lineno)
                model.surfaces[skey] = surf
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",") if p.strip()]
                    if stype == "ELEMENT":
                        if len(parts) < 2:
                            raise FCProfileError(
                                "L{0}: *SURFACE (TYPE=ELEMENT) espera 'elemento|ELSET, Sx'. Linha: {1}".format(
                                    i + 1, raw
                                )
                            )
                        surf.faces.append((parts[0], parts[1].upper()))
                    else:
                        surf.nodes.append(parts[0])
                i += 1
            continue

        if key == "AMPLITUDE":
            aname = _param_val(line, "NAME")
            if not aname:
                raise FCProfileError("L{0}: *AMPLITUDE sem parametro NAME=. Cartao: {1}".format(lineno, line))
            tmode = (_param_val(line, "TIME") or "STEP TIME").strip().upper()
            tmode = " ".join(tmode.split())
            defin = _param_val(line, "DEFINITION")
            if defin is not None and defin.strip().upper() != "TABULAR":
                raise FCProfileError(
                    "L{0}: *AMPLITUDE '{1}', DEFINITION={2} nao suportado (nao implementado no FenicsEDSS; "
                    "so a forma tabular padrao). Cartao: {3}".format(lineno, aname, defin.strip().upper(), line.strip())
                )
            sx_s = _param_val(line, "SHIFTX")
            sy_s = _param_val(line, "SHIFTY")
            try:
                sx = float(sx_s) if sx_s is not None else 0.0
                sy = float(sy_s) if sy_s is not None else 0.0
            except ValueError as exc:
                raise FCProfileError("L{0}: *AMPLITUDE SHIFTX/SHIFTY invalido: {1}".format(lineno, line)) from exc
            i += 1
            nums: List[float] = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    toks = [p.strip() for p in raw.split(",") if p.strip()]
                    try:
                        nums.extend(float(x) for x in toks)
                    except ValueError as exc:
                        raise FCProfileError("L{0}: *AMPLITUDE com valor invalido: {1}".format(i + 1, raw)) from exc
                i += 1
            if not nums or len(nums) % 2 != 0:
                raise FCProfileError(
                    "L{0}: *AMPLITUDE '{1}' deve informar pares (tempo, amplitude).".format(lineno, aname)
                )
            pts = [(nums[k] + sx, nums[k + 1] + sy) for k in range(0, len(nums), 2)]
            for k in range(1, len(pts)):
                if pts[k][0] < pts[k - 1][0]:
                    raise FCProfileError(
                        "L{0}: *AMPLITUDE '{1}' com tempos fora de ordem ({2} < {3}).".format(
                            lineno, aname, pts[k][0], pts[k - 1][0]
                        )
                    )
            model.amplitudes[aname.upper()] = Amplitude(aname, tmode, pts, sx, sy, lineno)
            continue

        if key == "DSLOAD":
            if current_step is None:
                raise FCProfileError(
                    "L{0}: *DSLOAD fora de *STEP (o CalculiX exige cargas dentro do passo).".format(lineno)
                )
            if _op_new(line):
                current_step.dsload_op_new = True
            amp_name = _param_val(line, "AMPLITUDE")
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                parts = [p.strip() for p in raw.split(",")]
                if len(parts) >= 3 and not raw.startswith("**"):
                    sname = parts[0]
                    kind = parts[1].upper()
                    try:
                        value = float(parts[2])
                    except ValueError as exc:
                        raise FCProfileError(
                            "L{0}: *DSLOAD com valor invalido: {1}".format(i + 1, raw)
                        ) from exc
                    current_step.dsloads.append(SurfaceDSLoad(sname, kind, value, amplitude=amp_name, line=i + 1))
                i += 1
            continue

        if key == "DLOAD":
            if current_step is None:
                raise FCProfileError(
                    "L{0}: *DLOAD fora de *STEP (o CalculiX exige cargas dentro do passo).".format(lineno)
                )
            if _op_new(line):
                current_step.dload_op_new = True
            amp_name = _param_val(line, "AMPLITUDE")
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                parts = [p.strip() for p in raw.split(",")]
                if len(parts) >= 3 and not raw.startswith("**"):
                    elset = parts[0]
                    face = parts[1].upper()
                    if face in ("GRAV", "CENTRIF"):
                        bl = _parse_body_load(parts, face, i + 1, raw)
                        bl.amplitude = amp_name
                        current_step.body_loads.append(bl)
                        i += 1
                        continue
                    try:
                        value = float(parts[2])
                    except ValueError as exc:
                        raise FCProfileError(
                            "L{0}: *DLOAD com valor invalido: {1}".format(i + 1, lines[i].strip())
                        ) from exc
                    current_step.dloads.append(SurfaceLoad(elset, face, value, amplitude=amp_name))
                i += 1
            continue

        if key == "NLGEOM":
            model.nlgeom = True
            i += 1
            continue

        if key == "BOUNDARY":
            if current_step is None:
                for prm in keyword_params(line):
                    if prm.partition("=")[0].strip().upper() == "AMPLITUDE":
                        raise FCProfileError(
                            "L{0}: *BOUNDARY parametro {1} fora de *STEP nao implementado; "
                            "use AMPLITUDE= somente dentro de *STEP. Cartao: {2}".format(lineno, prm, line)
                        )
            bc_target_list = current_step.boundary if current_step is not None else model.initial_boundary
            if current_step is not None and _op_new(line):
                current_step.boundary_op_new = True
            bc_amp = _param_val(line, "AMPLITUDE")
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw_parts = [p.strip() for p in lines[i].split(",")]
                while raw_parts and raw_parts[-1] == "":
                    raw_parts.pop()
                parts = raw_parts
                if len(parts) >= 2 and not lines[i].strip().startswith("**"):
                    target = parts[0]
                    if len(parts) == 3 and parts[2] != "":
                        third = parts[2]
                        looks_value = ("." in third) or ("e" in third.lower()) or (
                            third.lstrip("+-").isdigit() and int(third) not in range(1, 7)
                        )
                        if looks_value:
                            raise FCProfileError(
                                "L{0}: *BOUNDARY com 3 colunas e ambiguo. "
                                "CalculiX usa no, dof_ini, dof_fim[, valor]. "
                                "Use 2 colunas (valor 0) ou 4 colunas (no, ini, fim, valor). "
                                "Linha: {1}".format(i + 1, lines[i].strip())
                            )
                    try:
                        dof_start = int(parts[1])
                        if len(parts) >= 3 and parts[2] != "":
                            dof_end = int(parts[2])
                        else:
                            dof_end = dof_start
                        value = float(parts[3]) if len(parts) > 3 and parts[3] else 0.0
                    except ValueError as exc:
                        raise FCProfileError(
                            "L{0}: *BOUNDARY invalido no perfil FC ({1}). "
                            "Formato: no, dof_ini[, dof_fim[, valor]]. Linha: {2}".format(
                                i + 1, exc, lines[i].strip()
                            )
                        ) from exc
                    nodes_to_apply = _set_targets(model, target, i + 1, "BOUNDARY")
                    for nid in nodes_to_apply:
                        for dof in range(dof_start, dof_end + 1):
                            bc = BoundaryCondition(nid, dof, value, amplitude=bc_amp)
                            model.boundary.append(bc)
                            bc_target_list.append(bc)
                i += 1
            continue

        if key == "EQUATION":
            pnames = [p.split("=", 1)[0].strip().upper() for p in keyword_params(line)]
            if "REMOVE ALL" in pnames:
                if current_step is None:
                    raise FCProfileError("L{0}: *EQUATION, REMOVE ALL so pode ser usado dentro de *STEP.".format(lineno))
                current_step.equation_remove_all = True
                i += 1
                continue
            if "REMOVE" in pnames:
                if current_step is None:
                    raise FCProfileError("L{0}: *EQUATION, REMOVE so pode ser usado dentro de *STEP.".format(lineno))
                i += 1
                while i < len(lines) and not _is_keyword_line(lines[i]):
                    raw = lines[i].strip()
                    if raw and not raw.startswith("**"):
                        parts = [p.strip() for p in raw.split(",") if p.strip()]
                        if len(parts) >= 2:
                            d1 = int(parts[1])
                            d2 = int(parts[2]) if len(parts) >= 3 else d1
                            current_step.equation_removes.append(
                                EquationRemove(target=parts[0], dof1=d1, dof2=d2, line=i + 1)
                            )
                    i += 1
                continue
            if current_step is not None:
                raise FCProfileError("L{0}: *EQUATION (definicao) deve ficar antes de *STEP (use REMOVE/REMOVE ALL dentro do passo).".format(lineno))
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if not raw or raw.startswith("**"):
                    i += 1
                    continue
                eq_line = i + 1
                try:
                    n_terms = int(raw.split(",")[0].strip())
                except ValueError:
                    raise FCProfileError("L{0}: *EQUATION esperava numero de termos, recebido: '{1}'.".format(eq_line, raw))
                if n_terms < 1:
                    raise FCProfileError("L{0}: *EQUATION com numero de termos invalido: {1}.".format(eq_line, n_terms))
                i += 1
                toks: List[str] = []
                while i < len(lines) and not _is_keyword_line(lines[i]) and len(toks) < 3 * n_terms:
                    r2 = lines[i].strip()
                    if r2 and not r2.startswith("**"):
                        toks.extend([p.strip() for p in r2.split(",") if p.strip()])
                    i += 1
                if len(toks) < 3 * n_terms:
                    raise FCProfileError("L{0}: *EQUATION incompleta (esperados {1} termos = {2} valores, lidos {3}).".format(
                        eq_line, n_terms, 3 * n_terms, len(toks)))
                terms: List[Tuple[str, int, float]] = []
                for t_idx in range(n_terms):
                    node_tok = toks[3 * t_idx]
                    dof_v = int(toks[3 * t_idx + 1])
                    coef_v = float(toks[3 * t_idx + 2])
                    terms.append((node_tok, dof_v, coef_v))
                model.equations.append(Equation(terms=terms, line=eq_line))
            continue

        if key == "SPRING":
            elset_sp = _param_val(line, "ELSET") or ""
            pnames = [p.split("=", 1)[0].strip().upper() for p in keyword_params(line)]
            is_nl_sp = "NONLINEAR" in pnames
            ori_sp = _param_val(line, "ORIENTATION")
            sp_sec = SpringSection(
                elset=elset_sp, nonlinear=is_nl_sp, orientation=ori_sp, line=lineno
            )
            data_lines = []
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    data_lines.append((i + 1, raw))
                i += 1
            if data_lines:
                first_toks = [t.strip() for t in data_lines[0][1].split(",") if t.strip()]
                def _is_pure_int(tok: str) -> bool:
                    return ("." not in tok) and ("e" not in tok.lower()) and tok.lstrip("+-").isdigit()
                idx_k = 0
                if first_toks and len(first_toks) <= 2 and all(_is_pure_int(t) for t in first_toks):
                    sp_sec.dof1 = int(first_toks[0])
                    if len(first_toks) == 2:
                        sp_sec.dof2 = int(first_toks[1])
                    idx_k = 1
                k_lines = data_lines[idx_k:]
                sp_sec.n_lines = len(k_lines)
                if k_lines:
                    ktoks = [t.strip() for t in k_lines[0][1].split(",") if t.strip()]
                    if ktoks:
                        try:
                            sp_sec.stiffness = float(ktoks[0])
                        except ValueError:
                            sp_sec.stiffness = None
                    if len(k_lines) > 1 or len(ktoks) >= 3:
                        sp_sec.temp_dependent = True
            model.springs.append(sp_sec)
            continue

        if key == "RIGID BODY":
            rb_nset = _param_val(line, "NSET")
            rb_elset = _param_val(line, "ELSET")
            ref_raw = _param_val(line, "REF NODE")
            rot_raw = _param_val(line, "ROT NODE")
            ref_id = int(ref_raw) if ref_raw is not None else None
            rot_id = int(rot_raw) if rot_raw is not None else None
            model.rigid_bodies.append(RigidBody(
                nset=rb_nset, elset=rb_elset, ref_node=ref_id, rot_node=rot_id, line=lineno
            ))
            i += 1
            continue

        if key == "MPC":
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if not raw or raw.startswith("**"):
                    i += 1
                    continue
                mpc_line = i + 1
                parts = [p.strip() for p in raw.split(",") if p.strip()]
                kind_m = parts[0].upper()
                nodes_m: List[int] = []
                for tok in parts[1:]:
                    try:
                        v = int(tok)
                        if v != 0:
                            nodes_m.append(v)
                    except ValueError:
                        pass
                i += 1
                while i < len(lines) and not _is_keyword_line(lines[i]):
                    r2 = lines[i].strip()
                    if not r2 or r2.startswith("**"):
                        i += 1
                        continue
                    p2 = [p.strip() for p in r2.split(",") if p.strip()]
                    if p2 and not p2[0].lstrip("+-").isdigit():
                        break
                    for tok in p2:
                        try:
                            v = int(tok)
                            if v != 0:
                                nodes_m.append(v)
                        except ValueError:
                            pass
                    i += 1
                model.mpcs.append(MPC(kind=kind_m, nodes=nodes_m, line=mpc_line))
            continue

        if key == "STEP":
            current_step = Step()
            current_step.line = lineno
            current_step.step_params = keyword_params(line)
            current_step.start_time = 0.0
            for param in current_step.step_params:
                pname, _eq, pval = param.partition("=")
                if pname.strip().upper() == "NLGEOM":
                    pval = pval.strip().upper()
                    current_step.nlgeom_param = "NO" if pval == "NO" else "YES"
                    if current_step.nlgeom_param == "YES":
                        current_step.nlgeom = True
                        model.nlgeom = True
                elif pname.strip().upper() == "INC":
                    try:
                        iv = int(pval.strip())
                        if iv >= 1:
                            current_step.max_inc = iv
                    except ValueError:
                        pass
            for param in current_step.step_params:
                pname = param.split("=", 1)[0].strip().upper()
                # Fora do perfil FC, INC e o limite maximo de incrementos e e verificado
                # antes ou durante a solucao (Fase 11a).
                if (key, pname) in EXPLICITLY_IGNORED_PARAMS and profile_fc:
                    fc_record.ignored.append(
                        IgnoredItem(
                            "STEP",
                            "parametro INC ignorado (perfil FC: um incremento, tempo inicial 0, sem heranca)",
                            lineno,
                            param,
                        )
                    )
            model.steps.append(current_step)
            fc_record.step_params = list(current_step.step_params)
            i += 1
            continue

        if key == "END STEP":
            current_step = None
            i += 1
            continue

        if key == "STATIC":
            static_params = [p.split("=", 1)[0].strip().upper() for p in keyword_params(line)]
            if "NLGEOM" in static_params:
                # Medido no ccx 2.23 (21/11/2026): "*WARNING reading *STATIC: parameter not
                # recognized: NLGEOM" -- o CalculiX ignora; NLGEOM so vale no *STEP.
                fc_record.ignored.append(IgnoredItem(
                    "STATIC",
                    "NLGEOM no *STATIC e ignorado pelo CalculiX (parametro so de *STEP); "
                    "o FenicsEDSS segue o CalculiX",
                    lineno, line.strip()))
            if current_step and "DIRECT" in static_params:
                current_step.static_direct = True
            model.analysis_type = "static"
            if current_step:
                current_step.analysis_type = "static"
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                data = lines[i].strip()
                if data and not data.startswith("**"):
                    try:
                        inc = [float(x.strip()) for x in data.split(",") if x.strip()]
                    except ValueError:
                        inc = None
                    if inc:
                        if current_step is not None:
                            current_step.static_increments = inc
                        fc_record.static_increments = inc
                    i += 1
                    break
                i += 1
            continue

        if key == "HEAT TRANSFER":
            model.analysis_type = "heat"
            ht_params = [p.split("=", 1)[0].strip().upper() for p in keyword_params(line)]
            if current_step:
                current_step.analysis_type = "heat"
                current_step.heat_steady = "STEADY" in upper.replace(" ", "")
                current_step.heat_direct = "DIRECT" in ht_params
                dm = _param_val(line, "DELTMX")
                if dm is not None:
                    try:
                        current_step.heat_deltmx = float(dm)
                    except ValueError as exc:
                        raise FCProfileError("L{0}: *HEAT TRANSFER, DELTMX invalido: {1}".format(lineno, dm)) from exc
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                data = lines[i].strip()
                if data and not data.startswith("**"):
                    try:
                        inc = [float(x.strip()) for x in data.split(",") if x.strip()]
                    except ValueError:
                        inc = None
                    if inc and current_step is not None:
                        current_step.heat_increments = inc
                        current_step.static_increments = inc
                    i += 1
                    break
                i += 1
            continue

        if key == "CFLUX":
            if current_step is None:
                raise FCProfileError("L{0}: *CFLUX fora de *STEP.".format(lineno))
            if _op_new(line):
                current_step.cflux_op_new = True
            cf_amp = _param_val(line, "AMPLITUDE")
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",")]
                    if len(parts) >= 3:
                        try:
                            dof = int(parts[1])
                            val = float(parts[2])
                        except ValueError as exc:
                            raise FCProfileError("L{0}: *CFLUX invalido: {1}".format(i + 1, raw)) from exc
                        if dof not in (0, 11):
                            raise FCProfileError("L{0}: *CFLUX dof={1} invalido (use 0 ou 11).".format(i + 1, dof))
                        for nid in _set_targets(model, parts[0], i + 1, "CFLUX"):
                            current_step.cfluxes.append(ConcentratedFlux(nid, dof, val, amplitude=cf_amp, line=i + 1))
                i += 1
            continue

        if key == "DFLUX":
            if current_step is None:
                raise FCProfileError("L{0}: *DFLUX fora de *STEP.".format(lineno))
            if _op_new(line):
                current_step.dflux_op_new = True
            df_amp = _param_val(line, "AMPLITUDE")
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",")]
                    if len(parts) >= 3:
                        try:
                            val = float(parts[2])
                        except ValueError as exc:
                            raise FCProfileError("L{0}: *DFLUX invalido: {1}".format(i + 1, raw)) from exc
                        current_step.dfluxes.append(DistributedFlux(parts[0], parts[1].upper(), val, amplitude=df_amp, line=i + 1))
                i += 1
            continue

        if key == "FILM":
            if current_step is None:
                raise FCProfileError("L{0}: *FILM fora de *STEP.".format(lineno))
            if _op_new(line):
                current_step.film_op_new = True
            fm_amp = _param_val(line, "AMPLITUDE")
            fm_hamp = _param_val(line, "FILM AMPLITUDE")
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",")]
                    if len(parts) >= 4:
                        try:
                            tsink = float(parts[2])
                            hval = float(parts[3])
                        except ValueError as exc:
                            raise FCProfileError("L{0}: *FILM invalido: {1}".format(i + 1, raw)) from exc
                        current_step.films.append(FilmCondition(parts[0], parts[1].upper(), tsink, hval, amplitude=fm_amp, film_amplitude=fm_hamp, line=i + 1))
                i += 1
            continue

        if key == "RADIATE":
            if current_step is None:
                raise FCProfileError("L{0}: *RADIATE fora de *STEP.".format(lineno))
            if _op_new(line):
                current_step.radiate_op_new = True
            rd_amp = _param_val(line, "AMPLITUDE")
            rd_eamp = _param_val(line, "RADIATION AMPLITUDE")
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",")]
                    if len(parts) >= 4:
                        try:
                            tsink = float(parts[2])
                            eps = float(parts[3])
                        except ValueError as exc:
                            raise FCProfileError("L{0}: *RADIATE invalido: {1}".format(i + 1, raw)) from exc
                        current_step.radiates.append(RadiateCondition(parts[0], parts[1].upper(), tsink, eps, amplitude=rd_amp, rad_amplitude=rd_eamp, line=i + 1))
                i += 1
            continue

        if key == "TEMPERATURE":
            if current_step is None:
                raise FCProfileError("L{0}: *TEMPERATURE fora de *STEP.".format(lineno))
            if _op_new(line):
                current_step.temperature_op_new = True
            t_amp = _param_val(line, "AMPLITUDE")
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                raw = lines[i].strip()
                if raw and not raw.startswith("**"):
                    parts = [p.strip() for p in raw.split(",") if p.strip()]
                    if len(parts) >= 2:
                        try:
                            tval = float(parts[1])
                        except ValueError as exc:
                            raise FCProfileError("L{0}: *TEMPERATURE invalido: {1}".format(i + 1, raw)) from exc
                        for nid in _set_targets(model, parts[0], i + 1, "TEMPERATURE"):
                            current_step.temperatures.append(NodalTemperature(nid, tval, amplitude=t_amp, line=i + 1))
                i += 1
            continue


        if key in ("DYNAMIC", "MODAL DYNAMIC", "STEADY STATE DYNAMICS"):
            if current_step is None:
                raise FCProfileError(
                    "L{0}: *{1} fora de *STEP (o CalculiX exige procedimentos dentro de *STEP).".format(lineno, key)
                )
            current_step.analysis_type = {"DYNAMIC": "dynamic", "MODAL DYNAMIC": "modal dynamic",
                                          "STEADY STATE DYNAMICS": "steady state dynamics"}[key]
            current_step.dyn_line = lineno
            current_step.dyn_params = keyword_params(line)
            if key == "DYNAMIC":
                current_step.dyn_alpha = -0.05
                for prm in current_step.dyn_params:
                    pn, _e, pv = prm.partition("=")
                    pn = pn.strip().upper()
                    if pn == "ALPHA":
                        try:
                            a = float(pv)
                        except ValueError:
                            raise FCProfileError("L{0}: *DYNAMIC, ALPHA={1} invalido.".format(lineno, pv))
                        current_step.dyn_alpha = min(0.0, max(-1.0 / 3.0, a))
                    elif pn == "DIRECT" and pv.strip().upper() != "NO":
                        current_step.dyn_direct = True
                    elif pn == "EXPLICIT":
                        current_step.dyn_explicit = True
            i += 1
            while i < len(lines):
                s_ = lines[i].strip()
                if not s_ or s_.startswith("**"):
                    i += 1
                    continue
                if _is_keyword_line(s_):
                    break
                vals = []
                for p_ in s_.split(","):
                    p_ = p_.strip()
                    if not p_:
                        vals.append(None)
                        continue
                    try:
                        vals.append(float(p_.replace("D", "E").replace("d", "e")))
                    except ValueError:
                        raise FCProfileError("L{0}: valor invalido em *{1}: {2!r}.".format(i + 1, key, p_))
                current_step.dyn_data = vals
                if key != "STEADY STATE DYNAMICS":
                    current_step.dyn_dt = vals[0] if len(vals) >= 1 else None
                    current_step.dyn_period = vals[1] if len(vals) >= 2 else None
                i += 1
                break
            continue

        if key == "MODAL DAMPING":
            if current_step is None:
                raise FCProfileError("L{0}: *MODAL DAMPING fora de *STEP.".format(lineno))
            params_u = [p.strip().upper() for p in keyword_params(line)]
            md = {"rayleigh": any(p == "RAYLEIGH" for p in params_u), "rows": [], "line": lineno,
                  "params": params_u}
            i += 1
            while i < len(lines):
                s_ = lines[i].strip()
                if not s_ or s_.startswith("**"):
                    i += 1
                    continue
                if _is_keyword_line(s_):
                    break
                vals = []
                for p_ in s_.split(","):
                    p_ = p_.strip()
                    try:
                        vals.append(float(p_.replace("D", "E").replace("d", "e")) if p_ else None)
                    except ValueError:
                        raise FCProfileError("L{0}: valor invalido em *MODAL DAMPING: {1!r}.".format(i + 1, p_))
                md["rows"].append(vals)
                i += 1
                if md["rayleigh"]:
                    break
            current_step.modal_damping = md
            continue

        if key == "DAMPING":
            prms = {}
            for prm in keyword_params(line):
                pn, _e, pv = prm.partition("=")
                prms[pn.strip().upper()] = pv.strip()
            if "ALPHA" in prms or "BETA" in prms:
                try:
                    model.rayleigh = (float(prms.get("ALPHA") or 0.0), float(prms.get("BETA") or 0.0), lineno)
                except ValueError:
                    raise FCProfileError("L{0}: *DAMPING com ALPHA/BETA invalido.".format(lineno))
            i += 1
            continue

        if key == "INITIAL CONDITIONS":
            ic_type = (_param_val(line, "TYPE") or "").strip().upper()
            ic_start = len(model.initial_conditions)
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s_ = lines[i].strip()
                if s_ and not s_.startswith("**"):
                    parts = [p.strip() for p in s_.split(",")]
                    if ic_type not in ("DISPLACEMENT", "VELOCITY"):
                        # Tipos nao suportados (ex.: TEMPERATURE: no, temperatura) sao
                        # registrados para a recusa explicita do validador (D1).
                        model.initial_conditions.append((ic_type, parts[0], 0, 0.0, i + 1))
                        i += 1
                        continue
                    try:
                        dof = int(parts[1]) if len(parts) > 1 and parts[1] else 0
                        val = float(parts[2].replace("D", "E")) if len(parts) > 2 and parts[2] else 0.0
                    except ValueError:
                        raise FCProfileError("L{0}: *INITIAL CONDITIONS com dados invalidos: {1}".format(i + 1, s_))
                    model.initial_conditions.append((ic_type, parts[0], dof, val, i + 1))
                i += 1
            if ic_type not in ("DISPLACEMENT", "VELOCITY") and len(model.initial_conditions) == ic_start:
                model.initial_conditions.append((ic_type, "", 0, 0.0, lineno))
            continue

        if key == "FREQUENCY":
            if current_step is None:
                raise FCProfileError(
                    "L{0}: *FREQUENCY fora de *STEP (o CalculiX exige procedimentos dentro de *STEP).".format(lineno)
                )
            current_step.analysis_type = "frequency"
            current_step.frequency_line = lineno
            st_val = _param_val(line, "STORAGE")
            current_step.frequency_storage = (st_val is not None and st_val.strip().upper() == "YES")
            i += 1
            while i < len(lines):
                s = lines[i].strip()
                if not s or s.startswith("**"):
                    i += 1
                    continue
                if _is_keyword_line(s):
                    break
                parts = [p.strip() for p in s.split(",")]
                if parts and parts[0]:
                    try:
                        current_step.frequency_n_modes = int(float(parts[0]))
                    except ValueError:
                        raise FCProfileError(
                            "L{0}: numero de modos invalido em *FREQUENCY: {1!r}.".format(i + 1, parts[0])
                        )
                if len(parts) >= 2 and parts[1]:
                    try:
                        current_step.frequency_f_min = float(parts[1])
                    except ValueError:
                        raise FCProfileError(
                            "L{0}: frequencia minima invalida em *FREQUENCY: {1!r}.".format(i + 1, parts[1])
                        )
                if len(parts) >= 3 and parts[2]:
                    try:
                        current_step.frequency_f_max = float(parts[2])
                    except ValueError:
                        raise FCProfileError(
                            "L{0}: frequencia maxima invalida em *FREQUENCY: {1!r}.".format(i + 1, parts[2])
                        )
                if any(p for p in parts[3:]):
                    raise FCProfileError(
                        "L{0}: *FREQUENCY, 4o campo (escala seletiva de massa, tmin) ou campo adicional "
                        "nao implementado no FenicsEDSS. Parametro: 4o campo = {1!r}. Carta: *FREQUENCY "
                        "(L{2}).".format(i + 1, ",".join(parts[3:]), lineno)
                    )
                i += 1
                break
            continue

        if key == "BUCKLE":
            if current_step is None:
                raise FCProfileError(
                    "L{0}: *BUCKLE fora de *STEP (o CalculiX exige procedimentos dentro de *STEP).".format(lineno)
                )
            current_step.analysis_type = "buckle"
            current_step.buckle_line = lineno
            i += 1
            while i < len(lines):
                s = lines[i].strip()
                if not s or s.startswith("**"):
                    i += 1
                    continue
                if _is_keyword_line(s):
                    break
                parts = [p.strip() for p in s.split(",")]
                if parts and parts[0]:
                    try:
                        current_step.buckle_n_modes = int(float(parts[0]))
                    except ValueError:
                        raise FCProfileError(
                            "L{0}: numero de modos invalido em *BUCKLE: {1!r}.".format(i + 1, parts[0])
                        )
                if len(parts) >= 2 and parts[1]:
                    try:
                        current_step.buckle_accuracy = float(parts[1])
                    except ValueError:
                        raise FCProfileError(
                            "L{0}: precisao invalida em *BUCKLE: {1!r}.".format(i + 1, parts[1])
                        )
                i += 1
                break
            continue

        if key == "CLOAD":
            if current_step is None:
                raise FCProfileError(
                    "L{0}: *CLOAD fora de *STEP (o CalculiX exige cargas dentro do passo).".format(lineno)
                )
            if _op_new(line):
                current_step.cload_op_new = True
            cl_amp = _param_val(line, "AMPLITUDE")
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                parts = [p.strip() for p in lines[i].split(",")]
                if len(parts) >= 3 and not lines[i].strip().startswith("**"):
                    try:
                        dof = int(parts[1])
                        value = float(parts[2])
                    except ValueError as exc:
                        raise FCProfileError(
                            "L{0}: *CLOAD invalido (no|NSET, dof, valor): {1}".format(i + 1, lines[i].strip())
                        ) from exc
                    for node in _set_targets(model, parts[0], i + 1, "CLOAD"):
                        current_step.loads.append(ConcentratedLoad(node, dof, value, amplitude=cl_amp))
                i += 1
            continue

        if key == "NODE FILE":
            req_line = lineno
            i += 1
            fields = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s = lines[i].strip()
                if s and not s.startswith("**"):
                    fields.extend([x.strip().upper() for x in s.split(",") if x.strip()])
                i += 1
            fc_record.requests.append(OutputRequest("node_file", fields, line=req_line))
            continue

        if key == "EL FILE":
            req_line = lineno
            i += 1
            fields = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s = lines[i].strip()
                if s and not s.startswith("**"):
                    fields.extend([x.strip().upper() for x in s.split(",") if x.strip()])
                i += 1
            fc_record.requests.append(OutputRequest("el_file", fields, line=req_line,
                                                   global_system=_param_val(line, "GLOBAL")))
            continue

        if key == "NODE PRINT":
            req_line = lineno
            nset_m = re.search(r"NSET\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            nset_name = nset_m.group(1) if nset_m else None
            totals = "TOTALS" in upper and "ONLY" in upper
            i += 1
            fields = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s = lines[i].strip()
                if s and not s.startswith("**"):
                    fields.extend([x.strip().upper() for x in s.split(",") if x.strip()])
                i += 1
            fc_record.requests.append(
                OutputRequest("node_print", fields, nset=nset_name, totals_only=totals, line=req_line)
            )
            continue

        if key == "EL PRINT":
            req_line = lineno
            elset_m = re.search(r"ELSET\s*=\s*(\w+)", line, flags=re.IGNORECASE)
            elset_name = elset_m.group(1) if elset_m else None
            i += 1
            fields = []
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s = lines[i].strip()
                if s and not s.startswith("**"):
                    fields.extend([x.strip().upper() for x in s.split(",") if x.strip()])
                i += 1
            fc_record.requests.append(
                OutputRequest("el_print", fields, elset=elset_name, line=req_line,
                              global_system=_param_val(line, "GLOBAL"))
            )
            continue

        if key == "OUTPUT":
            # Parametros sao validados em validate_fc_cards: so FREQUENCY=1
            # e honrado. Reconhecer o cartao nao implica saida honrada.
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                s = lines[i].strip()
                if s and not s.startswith("**") and profile_fc:
                    raise FCProfileError(
                        "L{0}: dados sob *OUTPUT nao sao honrados no perfil FC: {1}".format(
                            i + 1, s
                        )
                    )
                i += 1
            continue

        if key in EXPLICITLY_IGNORED_KEYWORDS and key != "DENSITY":
            if key == "EXPANSION":
                reason = (
                    "EXPANSION ignorado somente no perfil estritamente mecanico, "
                    "sem temperatura: o coeficiente nao entra na formulacao. "
                    "Cartao termico concomitante e rejeitado."
                )
            elif key == "DENSITY":
                reason = (
                    "DENSITY ignorado no perfil FC de estatica linear: a massa "
                    "nao entra na formulacao (sem gravitacao, inercia ou "
                    "carga de corpo). O valor e registrado como metadado, "
                    "nao e usado no solve."
                )
            else:
                reason = (
                    "metadado ignorado explicitamente (nao altera a estatica "
                    "mecanica do perfil FC)"
                )
            fc_record.ignored.append(
                IgnoredItem(
                    key,
                    reason,
                    lineno,
                    line,
                )
            )
            i += 1
            while i < len(lines) and not _is_keyword_line(lines[i]):
                i += 1
            continue

        # Keyword nao despachada: avanca o cartao e os dados (sem interpretar).
        i += 1
        while i < len(lines) and not _is_keyword_line(lines[i]):
            i += 1
        continue

    _resolve_set_aliases(model.elsets, elset_aliases)
    _resolve_set_aliases(model.nsets, nset_aliases)

    if profile_fc:
        types = {el.type for el in model.elements.values()}
        validate_fc_cards(fc_record, types, len(model.steps))

    return model


def select_analysis(model: INPModel, step: Step) -> str:
    """Escolhe o solver do step: ``heat``, ``hyper`` ou ``linear``."""
    if step.analysis_type == "heat" or model.analysis_type == "heat":
        return "heat"
    if step.nlgeom or model.nlgeom or model.hyperelastic:
        return "hyper"
    return "linear"


def _material_by_element(model: INPModel) -> Dict[int, Material]:
    """Mapa eid -> material. Primeiro elset com *SOLID SECTION vence.

    Cache no modelo: `elem_id in list` por elemento era O(N²) e travava
    malhas grandes (elsets sao listas).
    """
    cached = getattr(model, "_material_by_eid", None)
    if cached is not None:
        return cached
    mapping: Dict[int, Material] = {}
    section_by_elset = {sname.upper(): mname for sname, mname in model.solid_sections.items()}
    for sh in getattr(model, "shell_sections", []):
        if sh.elset and sh.material:
            section_by_elset.setdefault(sh.elset.upper(), sh.material)
    for bm in getattr(model, "beam_sections", []):
        if bm.elset and bm.material:
            section_by_elset.setdefault(bm.elset.upper(), bm.material)
    mat_by_name = {name.upper(): mat for name, mat in model.materials.items()}
    for elset_name, elem_ids in model.elsets.items():
        mat_name = section_by_elset.get(elset_name.upper())
        if not mat_name:
            continue
        mat = mat_by_name.get(mat_name.upper())
        if mat is None:
            continue
        for eid in elem_ids:
            if eid not in mapping:
                mapping[int(eid)] = mat
    model._material_by_eid = mapping
    return mapping


def get_material_for_element(model: INPModel, elem_id: int) -> Optional[Material]:
    """Retorna o material do elemento via elset/solid section.

    Se o elemento não estiver em nenhum elset com material, devolve o
    primeiro material do modelo (ou ``None`` se não houver materiais).
    """
    mapping = _material_by_element(model)
    if elem_id in mapping:
        return mapping[elem_id]
    if model.materials:
        return next(iter(model.materials.values()))
    return None


def materials_by_element_strict(model: INPModel, need: str) -> Dict[int, Material]:
    """eid -> Material via *SOLID SECTION, sem fallback. ``need``: 'elastic' ou 'conductivity'.

    Erros (como o CalculiX): secao com ELSET ou MATERIAL inexistente, elemento
    sem secao, elemento em duas secoes, material sem a propriedade pedida.
    """
    errors: List[str] = []
    elsets = {name.upper(): ids for name, ids in model.elsets.items()}
    mats = {name.upper(): mat for name, mat in model.materials.items()}
    mapping: Dict[int, Material] = {}
    for sname, mname in model.solid_sections.items():
        ids = elsets.get(sname.upper())
        mat = mats.get(mname.upper())
        if ids is None:
            errors.append("*SOLID SECTION com ELSET inexistente: {0}".format(sname))
            continue
        if mat is None:
            errors.append("*SOLID SECTION {0} com MATERIAL inexistente: {1}".format(sname, mname))
            continue
        for eid in ids:
            eid = int(eid)
            prev = mapping.get(eid)
            if prev is not None and prev is not mat:
                errors.append("Elemento {0} em duas *SOLID SECTION ({1} e {2})".format(eid, prev.name, mat.name))
                if len(errors) > 20:
                    break
            mapping[eid] = mat
    missing = [eid for eid in model.elements if eid not in mapping]
    if missing:
        errors.append("{0} elemento(s) sem *SOLID SECTION (ex.: {1}); sem material padrao".format(
            len(missing), missing[:5]))
    used = {id(m): m for m in mapping.values()}.values()
    for mat in used:
        if need == "mechanical" and mat.hyperelastic:
            if mat.has_elastic:
                errors.append("Material {0} com *ELASTIC e *HYPERELASTIC ao mesmo tempo: nao implementado".format(
                    mat.name))
            elif mat.hyper_c10 is None or mat.hyper_d1 is None:
                errors.append("Material {0}: *HYPERELASTIC, NEO HOOKE exige C10 e D1".format(mat.name))
            elif not (mat.hyper_c10 > 0):
                errors.append("Material {0}: C10={1} invalido (> 0)".format(mat.name, mat.hyper_c10))
            elif not (mat.hyper_d1 > 0):
                errors.append("Material {0}: D1={1} (incompressivel) nao implementado; use D1 > 0".format(
                    mat.name, mat.hyper_d1))
        elif need in ("elastic", "mechanical"):
            if not mat.has_elastic:
                errors.append("Material {0} sem *ELASTIC".format(mat.name))
            elif getattr(mat, "elastic_type", "ISO") not in ("ISO", "ISOTROPIC"):
                if len(getattr(mat, "elastic_constants", [])) not in (9, 21):
                    errors.append("Material {0} com *ELASTIC, TYPE={1} invalido".format(mat.name, mat.elastic_type))
            elif not (mat.E > 0) or not (-1.0 < mat.nu < 0.5):
                errors.append("Material {0} com *ELASTIC invalido (E={1}, nu={2})".format(mat.name, mat.E, mat.nu))
        elif need == "conductivity":
            if not mat.has_conductivity:
                errors.append("Material {0} sem *CONDUCTIVITY".format(mat.name))
            elif not (mat.k > 0):
                errors.append("Material {0} com *CONDUCTIVITY invalida ({1})".format(mat.name, mat.k))
    if errors:
        raise FCProfileError("Materiais/secoes invalidos:\n- " + "\n- ".join(errors[:25]))
    return mapping


def effective_steps(model: INPModel) -> List[Step]:
    """Estado de cargas e condicoes de contorno ativo em cada passo (semantica CalculiX).

    Medido no ccx 2.23 (17/11/2026): dentro de um passo, *CLOAD repetido no mesmo
    no/dof soma; num passo novo, o no/dof informado substitui o valor anterior e os
    outros continuam; OP=NEW zera as cargas anteriores. *BOUNDARY: ultimo valor
    vence; OP=NEW remove as condicoes anteriores (inclusive as do modelo).
    *DLOAD segue a regra do *CLOAD por (elemento, face), medido no ccx 2.23 em
    21/11/2026: a mesma face repetida no passo soma (inclusive via ELSET e via id
    do elemento); num passo novo a face informada substitui e as outras continuam;
    OP=NEW zera. O estado efetivo guarda um SurfaceLoad por elemento (elset = id).
    """
    elsets_up = {name.upper(): ids for name, ids in model.elsets.items()}

    def _dload_elements(ref: str) -> List[int]:
        txt = ref.strip()
        if txt.lstrip("-").isdigit():
            eid = int(txt)
            if eid not in model.elements:
                raise FCProfileError("*DLOAD referencia elemento inexistente: {0}".format(eid))
            return [eid]
        ids = elsets_up.get(txt.upper())
        if ids is None:
            raise FCProfileError("*DLOAD referencia ELSET inexistente: {0}".format(ref))
        return [int(e) for e in ids]

    amps_up = {name.upper(): amp for name, amp in model.amplitudes.items()}
    eq_state: List[Equation] = []
    for eq in getattr(model, "equations", []):
        if not eq.terms:
            continue
        t0_node, t0_dof, t0_coef = eq.terms[0]
        if t0_node.lstrip("+-").isdigit():
            eq_state.append(Equation(terms=list(eq.terms), line=eq.line))
        else:
            ns_key = next((k for k in model.nsets if k.upper() == t0_node.upper()), None)
            if ns_key is None:
                raise FCProfileError("L{0}: *EQUATION referencia NSET inexistente '{1}'.".format(eq.line, t0_node))
            for nid in model.nsets[ns_key]:
                eq_state.append(Equation(terms=[(str(nid), t0_dof, t0_coef)] + list(eq.terms[1:]), line=eq.line))
    surfs_up = {name.upper(): sf for name, sf in model.surfaces.items()}

    def _amp_eval(amp_name: Optional[str], step_period: float, total_time: float) -> Tuple[float, Optional[str]]:
        if not amp_name:
            return 1.0, None
        amp = amps_up.get(amp_name.upper())
        if amp is None:
            raise FCProfileError("*AMPLITUDE '{0}' referenciada mas nao definida no .inp.".format(amp_name))
        reftime = total_time if amp.time_mode == "TOTAL TIME" else step_period
        val = eval_amplitude(amp, reftime)
        return val, (amp.name if amp.time_mode == "TOTAL TIME" else None)

    def _dsload_to_face_loads(ds: SurfaceDSLoad) -> List[Tuple[int, str, float, Optional[str]]]:
        sf = surfs_up.get(ds.surface.upper())
        if sf is None:
            raise FCProfileError("L{0}: *DSLOAD referencia *SURFACE inexistente: '{1}'.".format(ds.line, ds.surface))
        if sf.surf_type != "ELEMENT":
            raise FCProfileError(
                "L{0}: *DSLOAD exige *SURFACE TYPE=ELEMENT (superficie '{1}' e TYPE={2}).".format(
                    ds.line, ds.surface, sf.surf_type
                )
            )
        out_f: List[Tuple[int, str, float, Optional[str]]] = []
        for target, flabel in sf.faces:
            fl = flabel.upper()
            if not (fl.startswith("S") and fl[1:].isdigit() and int(fl[1:]) in range(1, 7)):
                raise FCProfileError(
                    "L{0}: *SURFACE '{1}' com face '{2}' nao suportada para *DSLOAD (esperado S1..S6).".format(
                        sf.line, sf.name, flabel
                    )
                )
            pface = "P" + fl[1:]
            for eid in _dload_elements(target):
                out_f.append((eid, pface, ds.value, ds.amplitude))
        return out_f

    out: List[Step] = []
    # Cada estado guarda (valor_ref_ou_efetivo, amp_total_time_ou_None).
    bc_state: Dict[Tuple[int, int], Tuple[float, Optional[str]]] = {}
    for bc in model.initial_boundary:
        bc_state[(bc.node, bc.dof)] = (bc.value, bc.amplitude)
    cl_state: Dict[Tuple[int, int], Tuple[float, Optional[str]]] = {}
    dl_state: Dict[Tuple[int, str], Tuple[float, Optional[str]]] = {}
    body_state: List[Tuple[BodyLoad, Optional[str]]] = []
    cf_state: Dict[int, Tuple[float, Optional[str]]] = {}
    df_state: Dict[Tuple[int, str], Tuple[float, Optional[str]]] = {}
    fm_state: Dict[Tuple[int, str], Tuple[float, float, Optional[str], Optional[str]]] = {}
    rd_state: Dict[Tuple[int, str], Tuple[float, float, Optional[str], Optional[str]]] = {}
    temp_state: Dict[int, Tuple[float, Optional[str]]] = {}
    prev_bc_eff: Dict[Tuple[int, int], float] = {k: v for k, (v, _a) in bc_state.items()}
    prev_cl_eff: Dict[Tuple[int, int], float] = {}
    prev_dl_eff: Dict[Tuple[int, str], float] = {}
    total_time = 0.0

    def _expand_surface_face_target(target: str, label: str, prefix: str, card: str, ln: int) -> List[Tuple[int, str]]:
        lbl = label.upper()
        if lbl == prefix:
            sf = surfs_up.get(target.upper())
            if sf is None:
                raise FCProfileError("L{0}: *{1} referencia *SURFACE inexistente: '{2}'.".format(ln, card, target))
            if sf.surf_type != "ELEMENT":
                raise FCProfileError("L{0}: *{1} exige *SURFACE TYPE=ELEMENT.".format(ln, card))
            res_sf = []
            for stgt, flabel in sf.faces:
                fl = flabel.upper()
                if not (fl.startswith("S") and fl[1:].isdigit()):
                    raise FCProfileError("L{0}: *SURFACE '{1}' face '{2}' invalida.".format(sf.line, sf.name, flabel))
                for eid in _dload_elements(stgt):
                    res_sf.append((eid, prefix + fl[1:]))
            return res_sf
        return [(eid, lbl) for eid in _dload_elements(target)]
    for step in model.steps:
        inc = list(step.static_increments or [])
        period = inc[1] if len(inc) >= 2 and inc[1] > 0 else 1.0
        step_t_start = total_time
        total_time += period
        # Especificacoes por passo preservando *AMPLITUDE (STEP TIME e TOTAL TIME) para NLGEOM/*PLASTIC.
        cur_bc_amp: Dict[Tuple[int, int], Tuple[float, Optional[str]]] = {}
        cur_cl_terms: Dict[Tuple[int, int], List[Tuple[float, Optional[str]]]] = {}
        cur_dl_terms: Dict[Tuple[int, str], List[Tuple[float, Optional[str]]]] = {}

        if step.boundary_op_new:
            bc_state = {}
        for bc in step.boundary:
            fac, keep_amp = _amp_eval(bc.amplitude, period, total_time)
            bc_state[(bc.node, bc.dof)] = (bc.value if keep_amp else bc.value * fac, keep_amp)
            cur_bc_amp[(bc.node, bc.dof)] = (bc.value, bc.amplitude)

        if step.cload_op_new:
            cl_state = {}
        this_cl: Dict[Tuple[int, int], Tuple[float, Optional[str]]] = {}
        for cl in step.loads:
            key = (cl.node, cl.dof)
            cur_cl_terms.setdefault(key, []).append((cl.value, cl.amplitude))
            fac, keep_amp = _amp_eval(cl.amplitude, period, total_time)
            prev_v, prev_a = this_cl.get(key, (0.0, None))
            if keep_amp and (prev_v == 0.0 or prev_a == keep_amp):
                this_cl[key] = (prev_v + cl.value, keep_amp)
            else:
                # Se mistura amplitudes diferentes no mesmo no/dof dentro do passo, soma valores efetivos.
                eff_prev = prev_v * _amp_eval(prev_a, period, total_time)[0] if prev_a else prev_v
                this_cl[key] = (eff_prev + cl.value * fac, None)
        cl_state.update(this_cl)

        if step.dload_op_new or step.dsload_op_new:
            dl_state = {}
            body_state = []
        # Cargas de corpo: por (alvo como escrito, tipo, direcao/eixo), como bodyadd.f
        # do ccx 2.23: primeira definicao no passo substitui, repeticao no mesmo passo soma.
        touched = set()
        for bl in step.body_loads:
            ids = _dload_elements(bl.target)
            fac, keep_amp = _amp_eval(bl.amplitude, period, total_time)
            hit = None
            for k, (old, _oa) in enumerate(body_state):
                if old.target.upper() != bl.target.upper() or old.kind != bl.kind:
                    continue
                if bl.kind == "GRAV" and abs(sum(x * y for x, y in zip(old.direction, bl.direction)) - 1.0) > 1e-10:
                    continue
                if bl.kind == "CENTRIF" and not _same_axis(old, bl):
                    continue
                hit = k
                break
            if hit is None:
                nb = BodyLoad(bl.target, bl.kind, bl.magnitude if keep_amp else bl.magnitude * fac,
                              bl.direction, bl.point, ids, bl.amplitude, bl.line)
                body_state.append((nb, keep_amp))
                touched.add(id(nb))
            elif id(body_state[hit][0]) in touched:
                old_b, old_a = body_state[hit]
                if keep_amp and old_a == keep_amp:
                    old_b.magnitude += bl.magnitude
                else:
                    eff_old = old_b.magnitude * _amp_eval(old_a, period, total_time)[0] if old_a else old_b.magnitude
                    old_b.magnitude = eff_old + bl.magnitude * fac
                    body_state[hit] = (old_b, None)
            else:
                nb = BodyLoad(bl.target, bl.kind, bl.magnitude if keep_amp else bl.magnitude * fac,
                              bl.direction, bl.point, ids, bl.amplitude, bl.line)
                body_state[hit] = (nb, keep_amp)
                touched.add(id(nb))

        this_dl: Dict[Tuple[int, str], Tuple[float, Optional[str]]] = {}
        for dl in step.dloads:
            fac, keep_amp = _amp_eval(dl.amplitude, period, total_time)
            for eid in _dload_elements(dl.elset):
                key = (eid, dl.face)
                cur_dl_terms.setdefault(key, []).append((dl.value, dl.amplitude))
                prev_v, prev_a = this_dl.get(key, (0.0, None))
                if keep_amp and (prev_v == 0.0 or prev_a == keep_amp):
                    this_dl[key] = (prev_v + dl.value, keep_amp)
                else:
                    eff_prev = prev_v * _amp_eval(prev_a, period, total_time)[0] if prev_a else prev_v
                    this_dl[key] = (eff_prev + dl.value * fac, None)
        for ds in step.dsloads:
            for eid, pface, val, amp_n in _dsload_to_face_loads(ds):
                fac, keep_amp = _amp_eval(amp_n, period, total_time)
                key = (eid, pface)
                cur_dl_terms.setdefault(key, []).append((val, amp_n))
                prev_v, prev_a = this_dl.get(key, (0.0, None))
                if keep_amp and (prev_v == 0.0 or prev_a == keep_amp):
                    this_dl[key] = (prev_v + val, keep_amp)
                else:
                    eff_prev = prev_v * _amp_eval(prev_a, period, total_time)[0] if prev_a else prev_v
                    this_dl[key] = (eff_prev + val * fac, None)
        dl_state.update(this_dl)

        dyn_keep = step.analysis_type in ("dynamic", "modal dynamic", "steady state dynamics")
        if dyn_keep:
            # Fase 7: em dinamica a amplitude varia no tempo/frequencia; guarda nome e valor base.
            eff_loads = [
                ConcentratedLoad(n, d, v, amplitude=a)
                for (n, d), (v, a) in cl_state.items()
            ]
        else:
          eff_loads = [
            ConcentratedLoad(n, d, v * _amp_eval(a, period, total_time)[0] if a else v)
            for (n, d), (v, a) in cl_state.items()
          ]
        eff_dloads = [
            SurfaceLoad(str(e), f, v * _amp_eval(a, period, total_time)[0] if a else v)
            for (e, f), (v, a) in sorted(dl_state.items())
        ]
        eff_bcs = [
            BoundaryCondition(n, d, v * _amp_eval(a, period, total_time)[0] if a else v)
            for (n, d), (v, a) in bc_state.items()
        ]
        eff_body = [
            BodyLoad(bl.target, bl.kind, bl.magnitude * _amp_eval(a, period, total_time)[0] if a else bl.magnitude,
                     bl.direction, bl.point, list(bl.elements), bl.amplitude, bl.line)
            for bl, a in body_state
        ]
        eff = Step(
            loads=eff_loads,
            dloads=eff_dloads,
            boundary=eff_bcs,
            nlgeom=step.nlgeom,
            analysis_type=step.analysis_type,
            static_increments=step.static_increments,
            step_params=list(step.step_params),
            nlgeom_param=step.nlgeom_param,
            static_direct=step.static_direct,
            start_time=step.start_time,
            heat_steady=step.heat_steady,
            line=step.line,
            frequency_n_modes=step.frequency_n_modes,
            frequency_f_min=step.frequency_f_min,
            frequency_f_max=step.frequency_f_max,
            frequency_storage=step.frequency_storage,
            frequency_line=step.frequency_line,
            buckle_n_modes=step.buckle_n_modes,
            buckle_accuracy=step.buckle_accuracy,
            buckle_line=step.buckle_line,
            dyn_dt=step.dyn_dt,
            dyn_period=step.dyn_period,
            dyn_alpha=step.dyn_alpha,
            dyn_direct=step.dyn_direct,
            dyn_explicit=step.dyn_explicit,
            dyn_params=list(step.dyn_params),
            dyn_line=step.dyn_line,
            dyn_data=list(step.dyn_data),
            modal_damping=step.modal_damping,
            step_loads_only=list(step.loads),
        )
        if getattr(step, "equation_remove_all", False):
            eq_state = []
        for rem in getattr(step, "equation_removes", []):
            rem_nodes: Set[int] = set()
            if rem.target.lstrip("+-").isdigit():
                rem_nodes.add(int(rem.target))
            else:
                ns_key = next((k for k in model.nsets if k.upper() == rem.target.upper()), None)
                if ns_key is not None:
                    rem_nodes.update(model.nsets[ns_key])
            eq_state = [
                e for e in eq_state
                if not (int(e.terms[0][0]) in rem_nodes and rem.dof1 <= e.terms[0][1] <= rem.dof2)
            ]
        is_trans_heat = (step.analysis_type == "heat" and not step.heat_steady)
        eff.start_time = total_time - period
        eff.heat_direct = step.heat_direct
        eff.heat_increments = list(step.heat_increments) if step.heat_increments else None
        eff.heat_deltmx = step.heat_deltmx

        # CFLUX
        if step.cflux_op_new:
            cf_state = {}
        this_cf: Dict[int, Tuple[float, Optional[str]]] = {}
        for cf in step.cfluxes:
            if is_trans_heat:
                pv, pa = this_cf.get(cf.node, (0.0, None))
                this_cf[cf.node] = (pv + cf.value, cf.amplitude or pa)
            else:
                fac, keep_amp = _amp_eval(cf.amplitude, period, total_time)
                pv, pa = this_cf.get(cf.node, (0.0, None))
                if keep_amp and (pv == 0.0 or pa == keep_amp):
                    this_cf[cf.node] = (pv + cf.value, keep_amp)
                else:
                    ep = pv * _amp_eval(pa, period, total_time)[0] if pa else pv
                    this_cf[cf.node] = (ep + cf.value * fac, None)
        cf_state.update(this_cf)
        eff.cfluxes = [
            ConcentratedFlux(n, 11, v if is_trans_heat else (v * _amp_eval(a, period, total_time)[0] if a else v),
                             amplitude=(a if is_trans_heat else None))
            for n, (v, a) in sorted(cf_state.items())
        ]

        # DFLUX
        if step.dflux_op_new:
            df_state = {}
        this_df: Dict[Tuple[int, str], Tuple[float, Optional[str]]] = {}
        for df in step.dfluxes:
            pairs = _expand_surface_face_target(df.target, df.label, "S", "DFLUX", df.line)
            for eid, lbl in pairs:
                key = (eid, lbl)
                if is_trans_heat:
                    pv, pa = this_df.get(key, (0.0, None))
                    this_df[key] = (pv + df.value, df.amplitude or pa)
                else:
                    fac, keep_amp = _amp_eval(df.amplitude, period, total_time)
                    pv, pa = this_df.get(key, (0.0, None))
                    if keep_amp and (pv == 0.0 or pa == keep_amp):
                        this_df[key] = (pv + df.value, keep_amp)
                    else:
                        ep = pv * _amp_eval(pa, period, total_time)[0] if pa else pv
                        this_df[key] = (ep + df.value * fac, None)
        df_state.update(this_df)
        eff.dfluxes = [
            DistributedFlux(str(e), l, v if is_trans_heat else (v * _amp_eval(a, period, total_time)[0] if a else v),
                            amplitude=(a if is_trans_heat else None))
            for (e, l), (v, a) in sorted(df_state.items())
        ]

        # FILM
        if step.film_op_new:
            fm_state = {}
        for fm in step.films:
            for eid, lbl in _expand_surface_face_target(fm.target, fm.label, "F", "FILM", fm.line):
                if is_trans_heat:
                    fm_state[(eid, lbl)] = (fm.sink_temp, fm.h, fm.amplitude, fm.film_amplitude)
                else:
                    ft, kt = _amp_eval(fm.amplitude, period, total_time)
                    fh, kh = _amp_eval(fm.film_amplitude, period, total_time)
                    fm_state[(eid, lbl)] = (fm.sink_temp if kt else fm.sink_temp * ft,
                                            fm.h if kh else fm.h * fh, kt, kh)
        eff.films = [
            FilmCondition(
                str(e), l,
                ts if is_trans_heat else (ts * _amp_eval(at, period, total_time)[0] if at else ts),
                hv if is_trans_heat else (hv * _amp_eval(ah, period, total_time)[0] if ah else hv),
                amplitude=(at if is_trans_heat else None),
                film_amplitude=(ah if is_trans_heat else None),
            )
            for (e, l), (ts, hv, at, ah) in sorted(fm_state.items())
        ]

        # RADIATE
        if step.radiate_op_new:
            rd_state = {}
        for rd in step.radiates:
            for eid, lbl in _expand_surface_face_target(rd.target, rd.label, "R", "RADIATE", rd.line):
                if is_trans_heat:
                    rd_state[(eid, lbl)] = (rd.sink_temp, rd.emissivity, rd.amplitude, rd.rad_amplitude)
                else:
                    ft, kt = _amp_eval(rd.amplitude, period, total_time)
                    fe, ke = _amp_eval(rd.rad_amplitude, period, total_time)
                    rd_state[(eid, lbl)] = (rd.sink_temp if kt else rd.sink_temp * ft,
                                            rd.emissivity if ke else rd.emissivity * fe, kt, ke)
        eff.radiates = [
            RadiateCondition(
                str(e), l,
                ts if is_trans_heat else (ts * _amp_eval(at, period, total_time)[0] if at else ts),
                ev if is_trans_heat else (ev * _amp_eval(ae, period, total_time)[0] if ae else ev),
                amplitude=(at if is_trans_heat else None),
                rad_amplitude=(ae if is_trans_heat else None),
            )
            for (e, l), (ts, ev, at, ae) in sorted(rd_state.items())
        ]

        # TEMPERATURE (para estatica termo-mecanica)
        if step.temperature_op_new:
            temp_state = {}
        for nt in step.temperatures:
            fac, keep_amp = _amp_eval(nt.amplitude, period, total_time)
            temp_state[nt.node] = (nt.value if keep_amp else nt.value * fac, keep_amp)
        eff.temperatures = [
            NodalTemperature(n, v * _amp_eval(a, period, total_time)[0] if a else v)
            for n, (v, a) in sorted(temp_state.items())
        ]

        # Para passos transientes, preserva amplitude nos BCs tambem
        if is_trans_heat:
            bc_raw: Dict[Tuple[int, int], Tuple[float, Optional[str]]] = {}
            for bc in model.initial_boundary:
                bc_raw[(bc.node, bc.dof)] = (bc.value, bc.amplitude)
            if step.boundary_op_new:
                bc_raw = {}
            for bc in step.boundary:
                bc_raw[(bc.node, bc.dof)] = (bc.value, bc.amplitude)
            eff.boundary = [BoundaryCondition(n, d, v, amplitude=a) for (n, d), (v, a) in bc_raw.items()]

        eff.body_loads = eff_body
        eff.equations = list(eq_state)
        eff.total_time_start = step_t_start
        eff.max_inc = int(getattr(step, "max_inc", 100) or 100)

        # Montar especificacoes incrementais (base_ou_target, amp_name_ou_None, prev_eff)
        eff_bc_map = {(b.node, b.dof): b.value for b in eff_bcs}
        bcs_spec = []
        for (n, d), (v, a) in bc_state.items():
            pv = prev_bc_eff.get((n, d), 0.0)
            if (n, d) in cur_bc_amp and cur_bc_amp[(n, d)][1]:
                bcs_spec.append((n, d, cur_bc_amp[(n, d)][0], cur_bc_amp[(n, d)][1], pv))
            elif a:
                bcs_spec.append((n, d, v, a, pv))
            else:
                bcs_spec.append((n, d, eff_bc_map[(n, d)], None, pv))
        eff.step_bcs_spec = bcs_spec
        prev_bc_eff = dict(eff_bc_map)

        eff_cl_map = {(c.node, c.dof): c.value for c in eff_loads}
        loads_spec = []
        for (n, d), (v, a) in cl_state.items():
            pv = prev_cl_eff.get((n, d), 0.0)
            if (n, d) in cur_cl_terms and any(ta for _tv, ta in cur_cl_terms[(n, d)]):
                # Carga com AMPLITUDE neste passo: cada termo soma base*amp(t) (ou rampa se termo sem amp)
                for idx_t, (tv, ta) in enumerate(cur_cl_terms[(n, d)]):
                    loads_spec.append((n, d, tv, ta, pv if (ta is None and idx_t == 0) else 0.0))
            elif a:
                loads_spec.append((n, d, v, a, pv))
            else:
                loads_spec.append((n, d, eff_cl_map[(n, d)], None, pv))
        # Cargas que existiam no passo anterior e foram zeradas por OP=NEW: rampa ate 0
        for (n, d), pv in prev_cl_eff.items():
            if (n, d) not in cl_state and abs(pv) > 0.0:
                loads_spec.append((n, d, 0.0, None, pv))
        eff.step_loads_spec = loads_spec
        prev_cl_eff = dict(eff_cl_map)

        eff_dl_map = {(int(d.elset), d.face): d.value for d in eff_dloads}
        dloads_spec = []
        for (e, f), (v, a) in sorted(dl_state.items()):
            pv = prev_dl_eff.get((e, f), 0.0)
            if (e, f) in cur_dl_terms and any(ta for _tv, ta in cur_dl_terms[(e, f)]):
                for idx_t, (tv, ta) in enumerate(cur_dl_terms[(e, f)]):
                    dloads_spec.append((e, f, tv, ta, pv if (ta is None and idx_t == 0) else 0.0))
            elif a:
                dloads_spec.append((e, f, v, a, pv))
            else:
                dloads_spec.append((e, f, eff_dl_map[(e, f)], None, pv))
        for (e, f), pv in prev_dl_eff.items():
            if (e, f) not in dl_state and abs(pv) > 0.0:
                dloads_spec.append((e, f, 0.0, None, pv))
        eff.step_dloads_spec = dloads_spec
        prev_dl_eff = dict(eff_dl_map)

        out.append(eff)
    return out


def _same_axis(a: "BodyLoad", b: "BodyLoad") -> bool:
    """Mesmo eixo de rotacao, criterio do ccx 2.23 (bodyadd.f): direcoes paralelas
    (produto escalar = 1) e reta passando pelos dois pontos paralela ao eixo."""
    import math
    if abs(sum(x * y for x, y in zip(a.direction, b.direction)) - 1.0) > 1e-10:
        return False
    d = [x - y for x, y in zip(a.point, b.point)]
    n = math.sqrt(sum(v * v for v in d))
    if n > 1e-10:
        d = [v / n for v in d]
        if abs(sum(x * y for x, y in zip(d, b.direction)) - 1.0) > 1e-10:
            return False
    return True


def _effective_body(state) -> List["BodyLoad"]:
    return [BodyLoad(bl.target, bl.kind, bl.magnitude, bl.direction, bl.point, list(bl.elements), bl.line)
            for bl in state]


def summary(model: INPModel) -> str:
    """Retorna um resumo do modelo lido."""
    lines = [
        f"Nós: {len(model.nodes)}",
        f"Elementos: {len(model.elements)}",
        f"Materiais: {list(model.materials.keys())}",
        f"Seções sólidas: {model.solid_sections}",
        f"Element sets: {list(model.elsets.keys())}",
        f"Node sets: {list(model.nsets.keys())}",
        f"Condições de contorno: {len(model.boundary)}",
        f"Steps: {len(model.steps)}",
        f"Tipo de análise: {model.analysis_type}",
        f"NLGEOM: {model.nlgeom}",
        f"Hiperelástico: {model.hyperelastic}",
    ]
    for i, step in enumerate(model.steps):
        lines.append(f"  Step {i+1}: {len(step.loads)} cargas, {len(step.dloads)} dloads, nlgeom={step.nlgeom}")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    args = [a for a in sys.argv[1:] if a]
    profile = None
    if "--profile" in args:
        ix = args.index("--profile")
        if ix + 1 >= len(args):
            print("faltou o valor de --profile")
            sys.exit(2)
        profile = args[ix + 1]
        del args[ix:ix + 2]
    if args and args[0].startswith("--profile="):
        profile = args[0].split("=", 1)[1]
        args = args[1:]
    if len(args) < 1:
        print("Uso: python3 inp_parser.py arquivo.inp [--profile fc]")
        sys.exit(1)
    try:
        model = parse_inp(args[0], profile=profile)
    except FCProfileError as exc:
        print("ERRO FC: {0}".format(exc))
        sys.exit(2)
    print(summary(model))
    if (profile or "").strip().lower() == "fc":
        print(PARSE_NOT_SOLVED_BANNER)
        rec = model.fc_record
        if rec:
            print("Keywords:", len(rec.keywords))
            print("Ignorados explicitos:", [(i.keyword, i.reason) for i in rec.ignored])
            print("Pedidos de saida:", [(r.kind, r.fields, r.nset) for r in rec.requests])
    elif model.fc_record:
        rec = model.fc_record
        print("Keywords:", len(rec.keywords))
        print("Ignorados explicitos:", [(i.keyword, i.reason) for i in rec.ignored])
        print("Pedidos de saida:", [(r.kind, r.fields, r.nset) for r in rec.requests])
