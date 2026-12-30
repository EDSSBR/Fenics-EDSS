#!/usr/bin/env python3
"""
Contrato de entrada/saída por job do FeniCS-EDSS.

O FemEDSS-app isola cada job em
``uploads/<CNPJ>/<id do usuário>/<id do job>/{input,output}``.
Este módulo interpreta a linha de comando e garante que os arquivos
``.pvd`` / ``.pvtu`` / ``.vtu`` fiquem somente no diretório pedido,
com referências relativas válidas dentro dessa pasta.
"""

import hashlib
import json
import os
import re
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Compatível com chamadas antigas que não passam diretório de saída.
DEFAULT_OUTPUT_DIR = "/app/output"

USAGE = (
    "Uso: python3 run_from_inp.py arquivo.inp "
    "[--output-dir DIR | -output DIR] [--profile fc] "
    "[--units mm-N-MPa-t-s] [--solver lu|cg-gamg|auto] [--auto-lu-max-dofs N] "
    "[--rtol 1e-10] [--restrictions JSON] [--parse-only] [-debug=1]\n"
    "  arquivo.inp            caminho do .inp deste job\n"
    "  --output-dir, -output  diretorio de saida deste job "
    f"(padrao: {DEFAULT_OUTPUT_DIR})\n"
    "  --profile fc           restricoes do perfil FC (C3D4, um passo, sem DLOAD)\n"
    "  --units                sistema de unidades do deck (obrigatorio com --profile fc)\n"
    "  --solver               lu (padrao), cg-gamg (CG + PETSc GAMG) ou auto; "
    "sem fallback\n"
    "  --auto-lu-max-dofs N   com --solver auto: n_dofs < N usa lu, senao cg-gamg\n"
    "  --restrictions JSON    restricoes da configuracao: element_types, max_steps, blocked_keywords\n"
    "  --rtol                 tolerancia relativa do KSP (so cg-gamg, "
    "obrigatorio <= 1e-10; padrao 1e-10)\n"
    "  --parse-only           valida o parse e para; NAO executa o solver\n"
    "  -debug=1               imprime diagnostico"
)

_FILE_ATTR = re.compile(
    r'(\b(?:file|Source)\s*=\s*")([^"]*)(")',
    re.IGNORECASE,
)


class RunArgs:
    """Argumentos da CLI. Desempacota como (inp, output_dir, debug) para testes antigos."""

    def __init__(
        self,
        inp_file: Optional[str],
        output_dir: Optional[str],
        debug: int,
        profile: Optional[str] = None,
        units: Optional[str] = None,
        parse_only: bool = False,
        solver: str = "lu",
        rtol: float = 1e-10,
        restrictions: Optional[Dict[str, Any]] = None,
        auto_lu_max_dofs: Optional[int] = None,
    ):
        self.inp_file = inp_file
        self.output_dir = output_dir
        self.debug = debug
        self.profile = profile
        self.units = units
        self.parse_only = parse_only
        self.solver = solver
        self.rtol = rtol
        self.restrictions = restrictions or {}
        self.auto_lu_max_dofs = auto_lu_max_dofs

    def __iter__(self):
        yield self.inp_file
        yield self.output_dir
        yield self.debug

    def __getitem__(self, index):
        return (self.inp_file, self.output_dir, self.debug)[index]



SOLVER_AUTO = "auto"


def normalize_solver(name: Optional[str]) -> str:
    raw = (name or "lu").strip().lower()
    if raw in ("", "direct", "preonly-lu"):
        raw = "lu"
    if raw not in ("lu", "cg-gamg", SOLVER_AUTO):
        raise ValueError("solver desconhecido: {0} (use lu, cg-gamg ou auto)".format(name))
    return raw


def normalize_rtol(rtol, solver: str) -> float:
    if rtol is None:
        val = 1e-10
    else:
        try:
            val = float(rtol)
        except (TypeError, ValueError) as exc:
            raise ValueError("rtol invalido: {0}".format(rtol)) from exc
    if val != val or val in (float("inf"), float("-inf")) or val <= 0:
        raise ValueError("rtol deve ser positivo e finito (recebido {0})".format(rtol))
    if solver in ("cg-gamg", SOLVER_AUTO) and val > 1e-10:
        raise ValueError("CG+GAMG exige rtol <= 1e-10 (recebido {0:g})".format(val))
    return val


def parse_run_args(argv: Sequence[str]) -> RunArgs:
    """Interpreta a CLI.

    Retorna RunArgs desempacotavel como ``(inp, output_dir, debug)``.
    ``output_dir`` e ``None`` quando a opcao nao foi informada.
    """
    debug = 0
    output_dir: Optional[str] = None
    inp_file: Optional[str] = None
    profile: Optional[str] = None
    units: Optional[str] = None
    parse_only = False
    solver: Optional[str] = None
    rtol_raw: Optional[str] = None
    restrictions_raw: Optional[str] = None
    auto_raw: Optional[str] = None
    args: List[str] = list(argv)
    i = 0
    while i < len(args):
        arg = args[i]
        if arg.startswith("-debug="):
            debug = _parse_debug(arg.split("=", 1)[1])
        elif arg == "-debug":
            i += 1
            if i >= len(args):
                raise ValueError("faltou o valor de -debug")
            debug = _parse_debug(args[i])
        elif arg in ("--output-dir", "-output", "--output", "-o"):
            i += 1
            if i >= len(args):
                raise ValueError(f"faltou o diretorio depois de {arg}")
            output_dir = args[i]
        elif arg.startswith("--output-dir="):
            output_dir = arg.split("=", 1)[1]
        elif arg.startswith("-output="):
            output_dir = arg.split("=", 1)[1]
        elif arg.startswith("--output="):
            output_dir = arg.split("=", 1)[1]
        elif arg in ("--profile",):
            i += 1
            if i >= len(args):
                raise ValueError("faltou o valor de --profile")
            profile = args[i]
        elif arg.startswith("--profile="):
            profile = arg.split("=", 1)[1]
        elif arg in ("--units",):
            i += 1
            if i >= len(args):
                raise ValueError("faltou o valor de --units")
            units = args[i]
        elif arg.startswith("--units="):
            units = arg.split("=", 1)[1]
        elif arg in ("--parse-only",):
            parse_only = True
        elif arg in ("--solver",):
            i += 1
            if i >= len(args):
                raise ValueError("faltou o valor de --solver")
            solver = args[i]
        elif arg.startswith("--solver="):
            solver = arg.split("=", 1)[1]
        elif arg in ("--rtol",):
            i += 1
            if i >= len(args):
                raise ValueError("faltou o valor de --rtol")
            rtol_raw = args[i]
        elif arg.startswith("--rtol="):
            rtol_raw = arg.split("=", 1)[1]
        elif arg in ("--restrictions", "--auto-lu-max-dofs"):
            i += 1
            if i >= len(args):
                raise ValueError("faltou o valor de {0}".format(arg))
            if arg == "--restrictions":
                restrictions_raw = args[i]
            else:
                auto_raw = args[i]
        elif arg.startswith("--restrictions="):
            restrictions_raw = arg.split("=", 1)[1]
        elif arg.startswith("--auto-lu-max-dofs="):
            auto_raw = arg.split("=", 1)[1]
        elif arg.startswith("-"):
            raise ValueError(f"opcao desconhecida: {arg}")
        else:
            if inp_file is not None:
                raise ValueError("informe apenas um arquivo .inp")
            inp_file = arg
        i += 1
    if output_dir is not None and not str(output_dir).strip():
        raise ValueError("diretorio de saida vazio")
    if profile is not None:
        profile = str(profile).strip().lower()
        if profile not in ("fc",):
            raise ValueError("perfil desconhecido: {0} (use fc)".format(profile))
    solver_norm = normalize_solver(solver)
    rtol_norm = normalize_rtol(rtol_raw, solver_norm)
    from inp_capabilities import parse_restrictions
    restrictions = parse_restrictions(restrictions_raw)
    auto_lu_max_dofs = None
    if auto_raw is not None:
        try:
            auto_lu_max_dofs = int(auto_raw)
        except ValueError as exc:
            raise ValueError("--auto-lu-max-dofs deve ser inteiro: {0}".format(auto_raw)) from exc
        if auto_lu_max_dofs < 1:
            raise ValueError("--auto-lu-max-dofs deve ser >= 1")
        if solver_norm != SOLVER_AUTO:
            raise ValueError("--auto-lu-max-dofs so vale com --solver auto")
    if solver_norm == SOLVER_AUTO and auto_lu_max_dofs is None:
        raise ValueError("--solver auto exige --auto-lu-max-dofs (limite definido na configuracao)")
    return RunArgs(
        inp_file, output_dir, debug, profile=profile, units=units,
        parse_only=parse_only, solver=solver_norm, rtol=rtol_norm,
        restrictions=restrictions, auto_lu_max_dofs=auto_lu_max_dofs,
    )


def resolve_output_dir(output_dir: Optional[str]) -> str:
    """Aplica o diretório padrão quando a opção não foi passada."""
    if output_dir is None or not str(output_dir).strip():
        return DEFAULT_OUTPUT_DIR
    return str(output_dir)


def prepare_output_dir(output_dir: str) -> str:
    """Cria somente o diretório de saída do job. Não apaga nem lista outras pastas."""
    path = os.path.abspath(resolve_output_dir(output_dir))
    os.makedirs(path, exist_ok=True)
    return path


def step_output_base(output_dir: str, inp_path: str, step_num: int) -> str:
    """Caminho sem extensão de ``{nome}_{step}`` dentro do diretório do job."""
    directory = prepare_output_dir(output_dir)
    base_name = os.path.splitext(os.path.basename(inp_path))[0] or "resultado"
    # O VTKFile do dolfinx troca a extensao a partir do ultimo ponto do nome; um ponto
    # no nome do job (ex.: cp_0.5) truncava o .vtu/.pvtu (cp_0.vtu) e fazia NT, HFL e
    # RFL se sobrescreverem. Pontos do nome viram '_'.
    sanitized = base_name.replace(".", "_")
    if sanitized != base_name and step_num == 1:
        print(f"AVISO: nome do job sanitizado para os arquivos de saida: {base_name} -> {sanitized}. "
              "Nomes diferentes podem gerar os mesmos arquivos na mesma pasta.", flush=True)
    base_name = sanitized
    return os.path.join(directory, f"{base_name}_{step_num}")


def _parse_debug(raw: str) -> int:
    try:
        return int(raw)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"valor de debug inválido: {raw}") from exc


def _is_within(root: str, path: str) -> bool:
    root_real = os.path.realpath(root)
    path_real = os.path.realpath(path)
    return path_real == root_real or path_real.startswith(root_real + os.sep)


def _relative_ref(ref: str, out_dir: str, xml_dir: str) -> str:
    """Converte uma referência VTK para um caminho relativo ao XML, dentro de out_dir."""
    ref = ref.strip().replace("\\", "/")
    if not ref or "://" in ref:
        return ref
    basename = os.path.basename(ref)
    sibling = os.path.join(out_dir, basename)
    if basename and os.path.isfile(sibling) and _is_within(out_dir, sibling):
        return os.path.relpath(sibling, xml_dir).replace("\\", "/")
    if not os.path.isabs(ref):
        joined = os.path.normpath(os.path.join(xml_dir, ref))
        if _is_within(out_dir, joined):
            return ref
    return basename or ref


def _rewrite_xml_refs(path: str, out_dir: str) -> None:
    with open(path, encoding="utf-8", errors="replace") as handle:
        original = handle.read()

    xml_dir = os.path.dirname(os.path.abspath(path))

    def repl(match: re.Match) -> str:
        return f"{match.group(1)}{_relative_ref(match.group(2), out_dir, xml_dir)}{match.group(3)}"

    updated = _FILE_ATTR.sub(repl, original)
    if updated != original:
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(updated)


def ensure_relative_vtk_links(pvd_path: str) -> None:
    """Ajusta ``file``/``Source`` do .pvd e dos .pvtu irmãos para caminhos relativos.

    Só abre o .pvd indicado e os .pvtu que ele cita, e somente se esses
    arquivos estiverem dentro do mesmo diretório. Não há varredura nem
    limpeza de outras pastas.
    """
    if not pvd_path or not os.path.isfile(pvd_path):
        return
    pvd_path = os.path.abspath(pvd_path)
    out_dir = os.path.dirname(pvd_path)
    _rewrite_xml_refs(pvd_path, out_dir)

    with open(pvd_path, encoding="utf-8", errors="replace") as handle:
        text = handle.read()
    for ref in re.findall(r'\bfile\s*=\s*"([^"]+)"', text, flags=re.IGNORECASE):
        candidate = os.path.normpath(os.path.join(out_dir, ref))
        if (
            candidate.lower().endswith(".pvtu")
            and os.path.isfile(candidate)
            and _is_within(out_dir, candidate)
        ):
            _rewrite_xml_refs(candidate, out_dir)


def write_vtk_function(comm, function, output_base: str, debug: int = 0) -> str:
    """Grava ``{output_base}.pvd`` e os .vtu/.pvtu ao lado, com links relativos."""
    out_dir = os.path.dirname(os.path.abspath(output_base))
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    pvd_path = f"{output_base}.pvd"
    try:
        from dolfinx.io import VTKFile

        with VTKFile(comm, pvd_path, "w") as vtk:
            vtk.write_function(function)
        ensure_relative_vtk_links(pvd_path)
        if debug:
            print(f"PVD: {pvd_path}")
    except Exception as exc:
        raise RuntimeError("Falha ao gravar VTK {0}: {1}".format(pvd_path, exc)) from exc
    if not os.path.isfile(pvd_path):
        raise RuntimeError("Falha ao gravar VTK: arquivo ausente {0}".format(pvd_path))
    return pvd_path


def file_sha256(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


_SOLVER_TRACKING: Dict[str, Any] = {"started": False, "output_dir": None, "status": None}


def reset_solver_tracking(output_dir=None, status=None) -> None:
    _SOLVER_TRACKING.update(started=False, output_dir=output_dir, status=status)


def mark_solver_started() -> None:
    """Registra que a execucao entrou no solver numerico."""
    if _SOLVER_TRACKING["started"]:
        return
    _SOLVER_TRACKING["started"] = True
    out = _SOLVER_TRACKING["output_dir"]
    status = _SOLVER_TRACKING["status"]
    if out is not None and status is not None:
        current = dict(status)
        current["solver_run"] = True
        write_run_status(out, current)


def solver_was_started() -> bool:
    return bool(_SOLVER_TRACKING["started"])


def write_run_status(output_dir: str, payload: Dict[str, Any]) -> str:
    """Grava run_status.json. Sucesso so quando status=ok e run_id casa com o manifesto."""
    directory = os.path.abspath(output_dir)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "run_status.json")
    payload = dict(payload)
    payload["written_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return path


def write_run_manifest(output_dir: str, payload: Dict[str, Any]) -> str:
    """Grava run_manifest.json. Sucesso so conta artefatos listados neste run."""
    directory = os.path.abspath(output_dir)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "run_manifest.json")
    artifacts = []
    for raw in payload.get("artifacts", []):
        item = dict(raw)
        fpath = item.get("path")
        if fpath and os.path.isfile(fpath):
            item["sha256"] = file_sha256(fpath)
            item["bytes"] = os.path.getsize(fpath)
            item["mtime"] = os.path.getmtime(fpath)
        artifacts.append(item)
    payload = dict(payload)
    payload["artifacts"] = artifacts
    payload["written_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, ensure_ascii=False)
        handle.write("\n")
    return path


def verify_run_artifacts(manifest_path: str, required_names: Sequence[str]) -> None:
    """Nao aceita lixo velho: so arquivos deste manifesto, com hash conferido."""
    with open(manifest_path, encoding="utf-8") as handle:
        payload = json.load(handle)
    by_name = {os.path.basename(a.get("path", "")): a for a in payload.get("artifacts", [])}
    missing = []
    stale = []
    for name in required_names:
        item = by_name.get(name)
        if not item:
            missing.append(name)
            continue
        path = item.get("path")
        expected = item.get("sha256")
        if not path or not os.path.isfile(path) or not expected:
            missing.append(name)
            continue
        if file_sha256(path) != expected:
            stale.append(name)
    if missing or stale:
        raise RuntimeError(
            "Artefatos desta run ausentes ou nao conferem com o manifesto "
            "(lixo velho nao conta como sucesso). ausentes={0} divergentes={1}".format(
                missing, stale
            )
        )
