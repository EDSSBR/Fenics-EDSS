#!/usr/bin/env python3
"""Classifica a suite oficial do CalculiX 2.23 executando a CLI do Fenics-EDSS.

Exemplos:
  python3 tools/classify_ccx_suite.py --examples --work-dir /caminho/f11 --docker
  python3 tools/classify_ccx_suite.py --tar ccx_2.23.test.tar.bz2 --work-dir /caminho/f11-tar --docker

Classes: APROVADO, RECUSADO, FALHA, ACEITO SILENCIOSO.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

CLASSES = ("APROVADO", "RECUSADO", "FALHA", "ACEITO SILENCIOSO")
NUM = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[EeDd][-+]?\d+)?"
LOCK = threading.Lock()
OUT_OF_SCOPE = {
    "CFD", "FLUID CONSTANTS", "FLUID SECTION", "FLUID SECTIONS", "MASS FLOW",
    "NETWORK MPC", "VALUES AT INFINITY", "ELECTRICAL CONDUCTIVITY",
    "ELECTROMAGNETICS", "MAGNETIC PERMEABILITY", "THERMAL-ELECTRICAL",
}
COMMON_CARDS = {
    "NODE", "ELEMENT", "NSET", "ELSET", "MATERIAL", "ELASTIC", "SOLID SECTION",
    "HEADING", "END STEP", "NODE FILE", "EL FILE", "NODE PRINT", "EL PRINT",
    "STEP",
}


def read_text(path):
    return Path(path).read_text(encoding="latin-1", errors="replace")


def load_json(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return {}


def number(s):
    return float(s.replace("D", "E").replace("d", "e"))


def half_unit(token):
    """Meia unidade do ultimo digito impresso pelo CCX."""
    t = token.strip().upper().replace("D", "E")
    try:
        number(t)
    except ValueError:
        return 0.0
    if "E" in t:
        mant, exp = t.split("E", 1)
        exp = int(exp)
    else:
        mant, exp = t, 0
    decimals = len(mant.split(".", 1)[1]) if "." in mant else 0
    return 0.5 * 10.0 ** (exp - decimals)


def keyword(line):
    return line.strip()[1:].split(",", 1)[0].strip().upper()


def is_keyword(line):
    s = line.strip()
    return s.startswith("*") and not s.startswith("**")


def dependencies(deck):
    """Deck raiz e arquivos externos relativos citados por ele."""
    deck = Path(deck).resolve()
    base = deck.parent
    found = []
    pending = [deck]
    while pending:
        p = pending.pop()
        if p in found:
            continue
        found.append(p)
        if p.suffix.lower() in (".png", ".frd") or p.name.endswith(".ref"):
            continue
        try:
            text = read_text(p)
        except OSError:
            continue
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if not is_keyword(line):
                continue
            key = keyword(line)
            refs = []
            for part in line.split(",")[1:]:
                k, eq, v = part.partition("=")
                if eq and k.strip().upper() in ("INPUT", "FILE", "STIFFNESSFILE", "MASSFILE"):
                    refs.append(v.strip().strip("\"'"))
            if key in ("SUBSTRUCTURE GENERATE", "PRE-TENSION SECTION", "SUBMODEL") or "SUBSTRUCTURE" in line.upper():
                pass
            if key == "USER ELEMENT" or key == "SUBSTRUCTURE":
                for nxt in lines[i + 1:i + 2]:
                    refs.extend(x.strip() for x in nxt.split(","))
            for ref in refs:
                if not ref:
                    continue
                candidates = [base / ref]
                candidates += [base / (ref + ext) for ext in (".inp", ".frd", ".stiff", ".bou", ".eig", ".nam")]
                for q in candidates:
                    if q.is_file():
                        qr = q.resolve()
                        try:
                            qr.relative_to(base)
                        except ValueError:
                            continue
                        if qr not in found:
                            pending.append(qr)
    # Arquivos auxiliares com o mesmo nome (submodelo, subestrutura).
    for ext in (".frd", ".stiff", ".bou", ".eig", ".nam", ".mass"):
        q = deck.with_suffix(ext)
        if q.is_file() and q.resolve() not in found:
            found.append(q.resolve())
    return found


def copy_inputs(deck, dest):
    deck = Path(deck).resolve()
    dest.mkdir(parents=True, exist_ok=True)
    for p in dependencies(deck):
        target = dest / p.relative_to(deck.parent)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, target)
    # Submodelos citam o nome do modelo global na linha de dados.
    text = read_text(deck)
    if re.search(r"^\s*\*SUBMODEL", text, re.I | re.M):
        for line in text.splitlines():
            for tok in line.split(","):
                tok = tok.strip()
                if tok and re.fullmatch(r"[A-Za-z_][\w.-]*", tok):
                    q = deck.parent / (tok + ".frd")
                    if q.is_file():
                        shutil.copy2(q, dest / q.name)
    return dest / deck.name


def scan_deck(deck):
    deck = Path(deck).resolve()
    cards, elements = [], []
    files = dependencies(deck)
    for p in files:
        if p != deck and p.suffix.lower() not in (".inp", ".inc"):
            continue
        lines = read_text(p).splitlines()
        for line in lines:
            if not is_keyword(line):
                continue
            k = keyword(line)
            if k and k not in cards:
                cards.append(k)
            if k == "ELEMENT":
                m = re.search(r",\s*TYPE\s*=\s*([^,]+)", line, re.I)
                if m:
                    e = m.group(1).strip().upper()
                    if e not in elements:
                        elements.append(e)
    return {"cards": cards, "elements": elements}


def parse_dat(path):
    blocks = []
    eigen = []
    step = 1
    current = None
    mode = None
    for raw in read_text(path).splitlines():
        s = raw.strip()
        if not s:
            continue
        compact = re.sub(r"\s+", "", s)
        m = re.fullmatch(r"STEP(\d+)", compact)
        if m:
            step = int(m.group(1))
            current = mode = None
            continue
        low = s.lower()
        if low.startswith("displacements (vx,vy,vz)") or low.startswith("temperatures for set"):
            mt = re.search(r"\btime\s+(" + NUM + r")", s, re.I)
            current = {
                "step": step,
                "field": "U" if low.startswith("displacements") else "NT",
                "time": number(mt.group(1)) if mt else None,
                "time_token": mt.group(1) if mt else None,
                "values": {},
                "source": Path(path).name,
            }
            blocks.append(current)
            mode = None
            continue
        if compact == "EIGENVALUEOUTPUT":
            mode = "frequency"
            current = None
            eigen.append({"step": step, "kind": mode, "values": {}, "source": Path(path).name})
            continue
        if compact == "BUCKLINGFACTOROUTPUT":
            mode = "buckle"
            current = None
            eigen.append({"step": step, "kind": mode, "values": {}, "source": Path(path).name})
            continue
        parts = s.split()
        if parts and re.fullmatch(r"\d+", parts[0]):
            if current is not None:
                n = 3 if current["field"] == "U" else 1
                toks = parts[1:]
                local = False
                # O CCX marca com L os deslocamentos impressos no sistema local do *TRANSFORM.
                if current["field"] == "U" and len(toks) == 4 and toks[-1] == "L":
                    local = True
                    toks = toks[:-1]
                if len(toks) == n and all(re.fullmatch(NUM, t) for t in toks):
                    current["values"][int(parts[0])] = toks
                    if local:
                        current.setdefault("local_nodes", []).append(int(parts[0]))
                else:
                    current = None
            elif mode:
                toks = parts[1:]
                if all(re.fullmatch(NUM, t) for t in toks):
                    if mode == "frequency" and len(toks) >= 3:
                        eigen[-1]["values"][int(parts[0])] = toks[2]
                    elif mode == "buckle" and len(toks) == 1:
                        eigen[-1]["values"][int(parts[0])] = toks[0]
            continue
        if current is not None:
            current = None
        if mode and eigen and eigen[-1]["values"]:
            mode = None
    return blocks, eigen


def parse_frd(path):
    blocks = []
    step = 1
    current = None
    tm = None
    token = None
    with open(path, "r", encoding="latin-1", errors="replace") as f:
        for raw in f:
            line = raw.rstrip("\r\n")
            if line.startswith("    1PSTEP"):
                p = line[len("    1PSTEP"):].split()
                # 1PSTEP: contador de saida, incremento, passo.
                if len(p) >= 3 and p[2].lstrip("-").isdigit():
                    step = int(p[2])
                elif p and p[0].lstrip("-").isdigit():
                    step = int(p[0])
            elif line.startswith("  100C"):
                token = line[12:24].strip()
                try:
                    tm = number(token)
                except ValueError:
                    tm = None
            elif line.startswith(" -4"):
                name = line[5:13].strip()
                current = None
                if name in ("DISP", "NDTEMP"):
                    current = {
                        "step": step, "field": "U" if name == "DISP" else "NT",
                        "time": tm, "time_token": token, "values": {},
                        "source": Path(path).name,
                    }
                    blocks.append(current)
            elif line.startswith(" -3"):
                current = None
            elif current is not None and line.startswith(" -1"):
                try:
                    nid = int(line[3:13])
                except ValueError:
                    # Formato curto.
                    try:
                        nid = int(line[3:8])
                    except ValueError:
                        continue
                    start = 8
                else:
                    start = 13
                n = 3 if current["field"] == "U" else 1
                toks = [line[start + 12 * j:start + 12 * (j + 1)].strip() for j in range(n)]
                if all(re.fullmatch(NUM, t or "") for t in toks):
                    current["values"][nid] = toks
    return [b for b in blocks if b["values"]]


def read_array(a):
    fmt = a.get("format", "ascii")
    if fmt != "ascii":
        raise ValueError("VTU com formato nao suportado pelo classificador: " + fmt)
    return [float(x) for x in (a.text or "").split()]


class SampleList(list):
    def __init__(self):
        super().__init__()
        self.cells = []


def read_vtu_pvd(out, base, field):
    """Le o ultimo estado do PVD principal do passo."""
    pvd = Path(out) / (base + ".pvd")
    if not pvd.is_file():
        return []
    datasets = list(ET.parse(pvd).getroot().iter("DataSet"))
    if not datasets:
        return []
    result = SampleList()

    def visit(p):
        root = ET.parse(p).getroot()
        if root.get("type") == "UnstructuredGrid":
            for piece in root.iter("Piece"):
                pts = piece.find("./Points/DataArray")
                pd = piece.find("PointData")
                if pts is None or pd is None:
                    continue
                arr = next((a for a in pd.findall("DataArray") if a.get("Name") == field), None)
                if arr is None:
                    continue
                xyz = read_array(pts)
                val = read_array(arr)
                nc = int(arr.get("NumberOfComponents", "1"))
                ghosts = next((a for a in pd.findall("DataArray") if a.get("Name") == "vtkGhostType"), None)
                gv = read_array(ghosts) if ghosts is not None else None
                index = {}
                for i in range(len(xyz) // 3):
                    if gv and gv[i]:
                        continue
                    index[i] = len(result)
                    result.append((tuple(xyz[3 * i:3 * i + 3]), val[nc * i:nc * (i + 1)]))
                cells = piece.find("Cells")
                if cells is not None:
                    arrays = {a.get("Name"): a for a in cells.findall("DataArray")}
                    if "connectivity" in arrays and "offsets" in arrays:
                        conn = arrays["connectivity"].text or ""
                        offs = arrays["offsets"].text or ""
                        conn = [int(x) for x in conn.split()]
                        start = 0
                        for end_s in offs.split():
                            end = int(end_s)
                            cell = [index[j] for j in conn[start:end] if j in index]
                            if cell:
                                result.cells.append(cell)
                            start = end
        else:
            for piece in root.iter("Piece"):
                if piece.get("Source"):
                    visit(p.parent / piece.get("Source"))

    visit(pvd.parent / datasets[-1].get("file"))
    return result


def model_nodes(deck, manifest):
    from inp_parser import parse_inp
    model = parse_inp(str(deck))
    units = manifest.get("units_system") or {}
    if units.get("converted"):
        from inp_units import convert_model
        convert_model(model, units["system"])
    return {int(k): (float(v.x), float(v.y), float(v.z)) for k, v in model.nodes.items()}


class NodeMapper:
    def __init__(self, nodes):
        self.nodes = nodes
        self.exact = {}
        for nid, xyz in nodes.items():
            self.exact.setdefault(xyz, []).append(nid)
        self.ids = list(nodes)
        self.tree = None

    def map(self, samples, elements=None):
        mapped = {}
        candidates = []
        for xyz, val in samples:
            ids = self.exact.get(tuple(xyz))
            if ids is None and self.ids:
                import numpy as np
                if self.tree is None:
                    coords = np.array([self.nodes[i] for i in self.ids], dtype=float)
                    self.scale = max(1.0, float(np.max(np.abs(coords))))
                    self.eps = 1e-10 * self.scale
                    self.tree = {}
                    for i, xyz_i in enumerate(coords):
                        key = tuple(np.floor(xyz_i / (4 * self.eps)).astype(np.int64))
                        self.tree.setdefault(key, []).append(i)
                key = tuple(int(v) for v in np.floor(np.asarray(xyz) / (4 * self.eps)).astype(np.int64))
                best = None
                from itertools import product
                for delta in product((-1, 0, 1), repeat=3):
                    kk = tuple(key[j] + delta[j] for j in range(3))
                    for idx in self.tree.get(kk, []):
                        dist = math.dist(xyz, self.nodes[self.ids[idx]])
                        if dist <= self.eps and (best is None or dist < best[0]):
                            best = (dist, idx)
                if best is not None:
                    xyz0 = self.nodes[self.ids[best[1]]]
                    ids = self.exact[xyz0]
            candidates.append(list(ids or []))

        # Nos coincidentes: distingue pela conectividade dos elementos, sem usar os resultados.
        if elements and any(len(c) > 1 for c in candidates):
            elems = [set(e) for e in elements]
            incident = {}
            for ei, e in enumerate(elems):
                for nid in e:
                    incident.setdefault(nid, set()).add(ei)
            resolved = [c[0] if len(c) == 1 else None for c in candidates]
            cells = getattr(samples, "cells", [])
            changed = True
            for _ in range(10):
                if not changed:
                    break
                changed = False
                for cell in cells:
                    unknown = [j for j in cell if resolved[j] is None and len(candidates[j]) > 1]
                    if not unknown:
                        continue
                    known = [resolved[j] for j in cell if resolved[j] is not None]
                    if not known:
                        continue
                    possible = set(incident.get(known[0], set()))
                    for nid in known[1:]:
                        possible &= incident.get(nid, set())
                        if not possible:
                            break
                    for j in unknown:
                        matches = set()
                        for ei in possible:
                            matches.update(nid for nid in candidates[j] if nid in elems[ei])
                        if len(matches) == 1:
                            resolved[j] = next(iter(matches))
                            changed = True
            for j, (_, val) in enumerate(samples):
                ids = [resolved[j]] if resolved[j] is not None else candidates[j]
                for nid in ids:
                    mapped.setdefault(nid, []).append(val)
            return mapped

        for j, (_, val) in enumerate(samples):
            for nid in candidates[j]:
                mapped.setdefault(nid, []).append(val)
        return mapped


def evaluate(pairs, tolerance):
    """pairs: (valor Fenics, token CCX, fator de unidade)."""
    if not pairs:
        raise ValueError("nenhum valor comparavel")
    max_diff = 0.0
    scale = 0.0
    printed = True
    # Meia unidade impressa do maior componente do campo, como nos testes existentes.
    # Evita tratar ruido numerico de componentes ~0 como diferenca relevante.
    largest = max(pairs, key=lambda x: abs(number(x[1]) * x[2]))
    scale_half = half_unit(largest[1]) * abs(largest[2])
    for actual, tok, factor in pairs:
        ref = number(tok) * factor
        if not math.isfinite(actual) or not math.isfinite(ref):
            return {"error": None, "ok": False, "print_precision": False, "n": len(pairs)}
        diff = abs(actual - ref)
        max_diff = max(max_diff, diff)
        scale = max(scale, abs(ref))
        hp = max(half_unit(tok) * abs(factor), scale_half)
        # Considera somente o arredondamento binario de double.
        fp = 32 * sys.float_info.epsilon * max(abs(actual), abs(ref))
        if diff > hp + fp:
            printed = False
    if scale > 0:
        error = max_diff / scale
    else:
        error = 0.0 if max_diff == 0 else None
    ok = printed or (error is not None and error <= tolerance)
    return {
        "error": error, "abs_error": max_diff, "ok": bool(ok),
        "print_precision": bool(printed), "n": len(pairs), "tolerance": tolerance,
    }


def time_matches(value, token):
    if token is None:
        return False
    t = number(token)
    return abs(value - t) <= half_unit(token) + 32 * sys.float_info.epsilon * max(abs(value), abs(t))


def read_history(step_info, out):
    h = step_info.get("history")
    if not h:
        return None
    p = Path(out) / Path(h).name
    if not p.is_file():
        p = Path(h)
    if not p.is_file():
        return None
    with open(p, newline="") as f:
        rows = list(csv.reader(f))
    if not rows:
        return None
    return rows[0], rows[1:]


def final_blocks(blocks):
    if not blocks:
        return []
    last = blocks[-1]
    same = [b for b in blocks if b["time"] == last["time"]]
    return same


def collect_pairs(mapped, refs, factor):
    pairs = []
    ambiguous = 0
    for nid, toks in refs.items():
        if nid not in mapped:
            continue
        candidates = mapped[nid]
        chosen = candidates[0]
        if any(c != chosen for c in candidates[1:]):
            ambiguous += 1
            # Nos coincidentes sem identificacao no VTU: nao escolher o melhor resultado.
            # Usa o candidato mais desfavoravel e registra a ambiguidade.
            def cost(c):
                return max(abs(c[j] - number(toks[j]) * factor) for j in range(len(toks)))
            chosen = max(candidates, key=cost)
        for j, tok in enumerate(toks):
            pairs.append((float(chosen[j]), tok, factor))
    return pairs, ambiguous


def expanded_beam_coordinates(path):
    coords, rounding = {}, {}
    inside = False
    for line in read_text(path).splitlines():
        if line.startswith("    2C"):
            inside = True
            continue
        if inside:
            if line.startswith(" -3"):
                break
            if line.startswith(" -1"):
                try:
                    nid = int(line[3:13])
                    toks = [line[13 + 12*j:25 + 12*j].strip() for j in range(3)]
                    coords[nid] = tuple(number(t) for t in toks)
                    rounding[nid] = math.sqrt(sum(half_unit(t) ** 2 for t in toks))
                except ValueError:
                    continue
    return coords, rounding


def expand_beam_reference(path, model, mapped, merged, selected, rotations=None):
    """Viga nativa x FRD do CCX: o CCX grava os nos da secao expandida.

    Reconstroi o deslocamento da secao com translacao e rotacao nativas. A associacao
    usa somente a geometria, nunca os deslocamentos.
    """
    if not path or any(n in mapped for n in merged):
        return mapped, merged
    types = {el.type.upper() for el in model.elements.values()}
    if not types or not types <= {"B31", "B32", "B32R"}:
        return mapped, merged
    import numpy as np
    coords, rounding = expanded_beam_coordinates(path)
    original = {int(n): np.array([v.x, v.y, v.z], dtype=float) for n, v in model.nodes.items()}
    groups = {}
    for el in model.elements.values():
        a = original[int(el.nodes[0])]
        b = original[int(el.nodes[-1])]
        axis = b-a
        length = float(np.linalg.norm(axis))
        if length == 0:
            continue
        axis /= length
        for nid0 in el.nodes:
            nid = int(nid0)
            if nid not in mapped or nid in groups:
                continue
            candidates = []
            for en, xyz in coords.items():
                if en not in merged:
                    continue
                delta = np.array(xyz)-original[nid]
                along = abs(float(delta @ axis))
                if along <= rounding[en] + 32*sys.float_info.epsilon*max(1.0,length):
                    candidates.append(en)
            if len(candidates) >= 2:
                groups[nid] = candidates

    out_map, out_ref = {}, {}
    for nid, ens in groups.items():
        points = np.array([coords[e] for e in ens], dtype=float)
        center = points.mean(axis=0)
        tol = max(rounding[e] for e in ens) + 32*sys.float_info.epsilon*max(1.0, float(np.linalg.norm(original[nid])))
        if float(np.linalg.norm(center-original[nid])) > tol:
            continue
        translation = np.array(mapped[nid][0], dtype=float)
        if rotations is not None and nid in rotations:
            # Cinematica linear da secao: inclui a torcao, cujo deslocamento medio
            # no eixo e zero. Compara com cada no expandido, sem arredondar a referencia.
            theta = np.array(rotations[nid], dtype=float)
            for en in ens:
                if en in out_ref:
                    continue
                offset = np.array(coords[en], dtype=float) - original[nid]
                predicted = translation + np.cross(theta, offset)
                out_map[en] = [list(map(float, predicted))]
                out_ref[en] = merged[en]
        else:
            avg_ref = np.mean([[number(t) for t in merged[e]] for e in ens], axis=0)
            out_map[nid] = mapped[nid]
            out_ref[nid] = ["%.5E" % float(x) for x in avg_ref]
        for b in selected:
            b.setdefault("expanded_average_nodes", [])
            if nid not in b["expanded_average_nodes"]:
                b["expanded_average_nodes"].append(nid)
    return out_map, out_ref


def compare(deck, out, manifest, refs):
    blocks, eigen, frd = [], [], []
    if refs.get("dat"):
        blocks, eigen = parse_dat(refs["dat"])
    if refs.get("frd"):
        frd = parse_frd(refs["frd"])

    nodes = model_nodes(deck, manifest)
    mapper = NodeMapper(nodes)
    factor = 1.0
    units = manifest.get("units_system") or {}
    if units.get("converted"):
        from inp_units import FACTORS
        factor = FACTORS[units["system"]]["length"]

    elements = [str(e).upper() for e in manifest.get("element_types", [])]
    native = any(re.match(r"^(S\d|B\d|T\dD)", e) for e in elements)
    # Fase 11b: CPS/CPE nativos sao formulacao 2D; o CCX expande para C3D. D9: ate 5%.
    plane = bool(elements) and all(e.startswith(("CPS", "CPE")) for e in elements)
    # Fase 11c: CAX nativo; o CCX expande para um setor C3D de 2 graus. D9: ate 5%.
    plane = plane or (bool(elements) and all(e.startswith("CAX") for e in elements))
    results, missing = [], []

    for info in manifest.get("steps", []):
        st = int(info["step"])
        analysis = str(info.get("analysis", "")).lower()
        if analysis in ("frequency", "buckle"):
            key = "frequency_hz" if analysis == "frequency" else "buckling_factor"
            tol = 0.05 if (native or plane) else (0.005 if analysis == "frequency" else 0.02)
            eb = [e for e in eigen if e["step"] == st and e["kind"] == analysis]
            if not eb:
                missing.append(st)
                continue
            refvals = eb[-1]["values"]
            actual = {int(m["mode"]): m.get(key) for m in info.get("modes", [])}
            modal = []
            worst = None
            ok = True
            printed = True
            for mode, val in actual.items():
                if mode not in refvals or val is None:
                    continue
                r = number(refvals[mode])
                ev = evaluate([(float(val), refvals[mode], 1.0)], tol)
                # Frequencias rigidas proximas de zero: normaliza pelo espectro
                # apenas quando o proprio modo e identificado como corpo rigido.
                mdata = next(m for m in info["modes"] if int(m["mode"]) == mode)
                if analysis == "frequency" and mdata.get("rigid_body") and not ev["ok"]:
                    spectrum = max((abs(number(t)) for t in refvals.values()), default=0.0)
                    if spectrum:
                        err = abs(float(val) - r) / spectrum
                        ev["error"] = err
                        ev["ok"] = err <= tol
                modal.append(ev)
                ok = ok and ev["ok"]
                printed = printed and ev["print_precision"]
            ref_count = len(refvals)
            if not modal:
                missing.append(st)
                continue
            errs = [e["error"] for e in modal]
            error = None if any(e is None for e in errs) else max(errs)
            note = ""
            if len(modal) < min(ref_count, len(actual)):
                ok = False
                note = "modos sem correspondencia"
            if ref_count and len(actual) < ref_count:
                ok = False
                note = "Fenics-EDSS retornou menos modos que o CCX"
            results.append({
                "step": st, "field": "f" if analysis == "frequency" else "lambda",
                "error": error, "ok": bool(ok), "print_precision": bool(printed),
                "tolerance": tol, "n": len(modal), "source": eb[-1]["source"], "note": note,
            })
            continue

        field = "NT" if analysis == "heat" or "therm" in analysis and analysis == "thermal" else "U"
        if analysis in ("heat", "thermal", "heat transfer"):
            field = "NT"
        tol = 0.05 if (native or plane) else 0.01
        # D2: nao ha tolerancia separada para temperatura; exige precisao de impressao.
        if field == "NT" and not native:
            tol = 0.0
        selected = [b for b in blocks if b["step"] == st and b["field"] == field and b["values"]]
        if not selected:
            selected = [b for b in frd if b["step"] == st and b["field"] == field and b["values"]]
        if not selected:
            missing.append(st)
            continue

        pairs = []
        ambiguous = 0
        unmatched_times = []
        fac = factor if field == "U" else 1.0

        if analysis == "steady state dynamics":
            hist = read_history(info, out)
            if hist is None:
                raise ValueError("historico de dinamica harmonica ausente no passo %d" % st)
            header, rows = hist
            cols = {h: i for i, h in enumerate(header)}
            seen = {}
            for b in selected:
                keyt = (b["time"], tuple(sorted(b["values"])))
                part = seen.get(keyt, 0)
                seen[keyt] = part + 1
                suffix = "_re" if part == 0 else "_im"
                row = next((r for r in rows if time_matches(float(r[0]), b["time_token"])), None)
                if row is None:
                    unmatched_times.append(b["time"])
                    continue
                for nid, toks in b["values"].items():
                    names = ["U%d_%d%s" % (j, nid, suffix) for j in (1, 2, 3)]
                    if all(n in cols for n in names):
                        for j, n in enumerate(names):
                            pairs.append((float(row[cols[n]]), toks[j], fac))

        elif analysis in ("dynamic", "modal dynamic"):
            hist = read_history(info, out)
            if hist is not None and field == "U":
                header, rows = hist
                cols = {h: i for i, h in enumerate(header)}
                for b in selected:
                    row = None
                    for tcol in ("total_time", "step_time"):
                        if tcol in cols:
                            row = next((r for r in rows if time_matches(float(r[cols[tcol]]), b["time_token"])), None)
                            if row is not None:
                                break
                    if row is None:
                        unmatched_times.append(b["time"])
                        continue
                    for nid, toks in b["values"].items():
                        names = ["U%d_%d" % (j, nid) for j in (1, 2, 3)]
                        if all(n in cols for n in names):
                            for j, n in enumerate(names):
                                pairs.append((float(row[cols[n]]), toks[j], fac))
            else:
                selected = final_blocks(selected)
        else:
            selected = final_blocks(selected)

        if not pairs and not (analysis in ("dynamic", "modal dynamic") and info.get("history")) and analysis != "steady state dynamics":
            vtkfield = "temperature" if field == "NT" else "displacement"
            from inp_parser import parse_inp
            _model = parse_inp(str(deck))
            structural_csv = Path(out) / (info["output_base"] + "_nodal.csv")
            if field == "U" and structural_csv.is_file():
                # F10 grava cascas e vigas em CSV nodal, identificado pelo numero do no.
                mapped = {}
                with open(structural_csv, newline="") as fcsv:
                    for row_s in csv.DictReader(fcsv):
                        mapped[int(row_s["node_id"])] = [[float(row_s[k]) for k in ("ux", "uy", "uz")]]
            else:
                samples = read_vtu_pvd(out, info["output_base"], vtkfield)
                _elements = [el.nodes for el in _model.elements.values()]
                mapped = mapper.map(samples, _elements)
            for _nid, _val in (info.get("aux_displacements") or {}).items():
                if field == "U":
                    mapped[int(_nid)] = [list(_val)]
            merged = {}
            local_nodes = set()
            for b in final_blocks(selected):
                merged.update(b["values"])
                local_nodes.update(b.get("local_nodes", []))
            if field == "U" and local_nodes:
                import numpy as np
                from fc_constraints import transform_node_map, transform_axes
                tnodes = transform_node_map(_model)
                mapped = dict(mapped)
                for nid in local_nodes:
                    if nid in mapped:
                        if nid not in tnodes:
                            raise ValueError("referencia local sem *TRANSFORM no no %d" % nid)
                        axes = transform_axes(tnodes[nid], nodes[nid])
                        mapped[nid] = [list(axes.T @ np.asarray(v, dtype=float)) for v in mapped[nid]]
            if field == "U" and selected[0]["source"].endswith((".frd", ".frd.ref")):
                rotations = None
                if structural_csv.is_file():
                    with open(structural_csv, newline="") as fcsv:
                        rotations = {int(row["node_id"]): [float(row[k]) for k in ("rx", "ry", "rz")]
                                     for row in csv.DictReader(fcsv)}
                mapped, merged = expand_beam_reference(
                    refs.get("frd"), _model, mapped, merged, selected, rotations)
            pairs, ambiguous = collect_pairs(mapped, merged, fac)

        if not pairs:
            missing.append(st)
            continue
        ev = evaluate(pairs, tol)
        notes = []
        expanded = list(dict.fromkeys(n for b in selected for n in b.get("expanded_average_nodes", [])))
        if expanded:
            notes.append("cinematica da viga comparada com as secoes expandidas do CCX em %d no(s)" % len(expanded))
        if unmatched_times:
            ev["ok"] = False
            notes.append("%d instante(s) do CCX sem correspondente" % len(unmatched_times))
        if ambiguous:
            notes.append("%d no(s) coincidente(s), avaliado(s) pelo pior candidato" % ambiguous)
        if field == "NT" and not ev["print_precision"] and ev["ok"]:
            notes.append("temperatura fora da precisao de impressao")
        ev.update({"step": st, "field": field, "source": selected[0]["source"], "note": "; ".join(notes)})
        results.append(ev)

    return results, missing


def refusal_info(log, status):
    lines = [l.strip() for l in log.splitlines() if l.strip()]
    relevant = [l for l in lines if l.startswith("- ") or "ERRO" in l or re.search(r"\bL\d+\s*:", l)]
    if not relevant:
        relevant = lines[-3:]
    msg = " / ".join(relevant)
    has_line = bool(re.search(r"\bL\d+\b|\blinha\s+\d+", msg, re.I))
    has_card = bool(re.search(r"\*[A-Z][A-Z0-9 -]*", msg, re.I))
    before = status.get("solver_run") is False
    return msg or str(status.get("error", "")), has_line, has_card, before


class Runner:
    def __init__(self, args):
        self.a = args
        self.work = Path(args.work_dir).resolve()

    def log(self, cmd):
        if self.a.command_log:
            with LOCK:
                with open(self.a.command_log, "a") as f:
                    f.write(time.strftime("[%Y-%m-%d %H:%M:%S] $ ") + shlex.join([str(c) for c in cmd]) + "\n")

    def execute(self, cmd, cwd, logpath, image=None, entry=None):
        name = None
        full = [str(c) for c in cmd]
        if self.a.docker or image == self.a.ccx_image:
            name = "f11-" + uuid.uuid4().hex[:12]
            mounts = [str(ROOT), str(self.work)]
            dc = ["docker", "run", "--rm", "--name", name, "-u", "%d:%d" % (os.getuid(), os.getgid())]
            for m in mounts:
                dc += ["-v", m + ":" + m]
            tmp = self.work / "tmp"
            tmp.mkdir(parents=True, exist_ok=True)
            for k, v in {
                "HOME": str(tmp), "TMPDIR": str(tmp), "XDG_CACHE_HOME": str(tmp / ".cache"),
                "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1", "MKL_NUM_THREADS": "1",
                "CCX_NPROC_RESULTS": "1",
            }.items():
                dc += ["-e", k + "=" + v]
            if entry:
                dc += ["--entrypoint", entry]
            full = dc + ["-w", str(cwd), image or self.a.fenics_image] + full
        self.log(full)
        start = time.time()
        timed_out = False
        with open(logpath, "w") as f:
            p = subprocess.Popen(full, cwd=str(cwd), stdout=f, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, start_new_session=True)
            try:
                rc = p.wait(timeout=self.a.timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                if name:
                    kill = ["docker", "rm", "-f", name]
                    self.log(kill)
                    subprocess.run(kill, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                p.wait()
                rc = None
        return rc, round(time.time() - start, 2), timed_out

    def references(self, deck, d):
        refs = {}
        for ext in ("dat", "frd"):
            candidates = [deck.with_name(deck.stem + "." + ext + ".ref")]
            if self.a.reference_dir:
                candidates.append(Path(self.a.reference_dir) / (deck.stem + "." + ext + ".ref"))
            candidates.append(deck.with_name(deck.stem + "." + ext))
            for p in candidates:
                if p.is_file():
                    refs[ext] = str(p)
                    break
        return refs

    def run_ccx(self, deck, d, supplement=False):
        cd = d / ("ccx-supplemental" if supplement else "ccx")
        inp = copy_inputs(deck, cd)
        if supplement:
            # Acrescenta somente pedidos de saida na copia executada pelo CCX.
            lines = read_text(inp).splitlines()
            output = []
            in_step = False
            analysis = "U"
            inserted = False

            def request():
                return ["*NODE FILE", "NT" if analysis == "heat" else "U"]

            for line in lines:
                if is_keyword(line):
                    k = keyword(line)
                    if k == "STEP":
                        in_step = True
                        inserted = False
                        analysis = "U"
                    elif k == "HEAT TRANSFER":
                        analysis = "heat"
                    elif k == "END STEP" and in_step:
                        output.extend(request())
                        in_step = False
                output.append(line)
            inp.write_text(chr(10).join(output) + chr(10), encoding="latin-1")
            cd.joinpath("README.txt").write_text("Copia do deck CCX com saida adicional somente para comparacao." + chr(10))
        if shutil.which("ccx") and not self.a.docker:
            rc, elapsed, timeout = self.execute(["ccx", "-i", inp.stem], cd, d / "ccx.log")
        elif self.a.no_ccx:
            raise RuntimeError("referencia CCX ausente e execucao do CCX desativada")
        else:
            rc, elapsed, timeout = self.execute(
                ["-i", inp.stem], cd, d / "ccx.log", image=self.a.ccx_image, entry="ccx")
        refs = {}
        for ext in ("dat", "frd"):
            p = cd / (inp.stem + "." + ext)
            if p.is_file():
                refs[ext] = str(p)
        if timeout or not refs:
            raise RuntimeError("CCX nao gerou referencia (exit %s%s)" % (rc, ", timeout" if timeout else ""))
        return refs

    def classify(self, job):
        ident, source = job
        deck = Path(source).resolve()
        d = self.work / ident
        marker = d / ".classify_ccx_suite"
        if d.exists():
            if not marker.exists():
                raise RuntimeError("diretorio existente nao pertence ao classificador: %s" % d)
            if not self.a.reuse:
                shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
        marker.write_text("classify_ccx_suite\n")
        rec = {"id": ident, "deck": deck.name, "source": str(deck)}
        out = d / "out"
        try:
            rec.update(scan_deck(deck))
            if self.a.reuse and (d / "execution.json").exists():
                ex = load_json(d / "execution.json")
                inp = d / "input" / deck.name
                rc, elapsed, timeout = ex["exit"], ex["time"], ex.get("timeout", False)
            else:
                if self.a.reuse:
                    # Sem marcador de execucao: permite ler uma execucao previa compativel.
                    raise RuntimeError("--reuse: execucao anterior ausente")
                inp = copy_inputs(deck, d / "input")
                cli = str(ROOT / "src" / "run_from_inp.py")
                exe = "python3" if self.a.docker else sys.executable
                rc, elapsed, timeout = self.execute(
                    [exe, "-B", cli, str(inp), "--output-dir", str(out)], d, d / "cli.log")
                (d / "execution.json").write_text(json.dumps({"exit": rc, "time": elapsed, "timeout": timeout}))
            rec.update({"exit": rc, "time": elapsed})
            log = read_text(d / "cli.log") if (d / "cli.log").exists() else ""
            manifest = load_json(out / "run_manifest.json")
            status = load_json(out / "run_status.json")

            if timeout:
                rec.update({"class": "FALHA", "reason": "timeout de %g s" % self.a.timeout})
            elif rc == 2:
                msg, has_line, has_card, before = refusal_info(log, status)
                if has_line and has_card and before:
                    rec.update({"class": "RECUSADO", "reason": msg})
                else:
                    lack = []
                    if not has_line:
                        lack.append("linha")
                    if not has_card:
                        lack.append("carta")
                    if not before:
                        lack.append("confirmacao de recusa antes do solve")
                    rec.update({"class": "FALHA", "reason": "exit 2 sem " + ", ".join(lack) + ": " + msg})
            elif rc != 0:
                lines = [l.strip() for l in log.splitlines() if l.strip()]
                errs = [l for l in lines if l.startswith("ERRO") or "Error" in l]
                rec.update({"class": "FALHA", "reason": "exit %s: %s" % (rc, " / ".join((errs or lines)[-3:]))})
            else:
                self.classify_success(rec, deck, inp, d, out, manifest, status)
        except Exception as exc:
            rec.update({"class": "FALHA", "reason": "erro no classificador: %s: %s" % (type(exc).__name__, exc)})
        finally:
            if not self.a.keep_output and out.exists():
                for p in out.rglob("*"):
                    if p.is_file() and p.suffix in (".vtu", ".pvtu", ".pvd") and p.stat().st_size >= self.a.remove_above:
                        p.unlink()
        with LOCK:
            print("%s %s exit=%s %ss" % (ident, deck.name, rec.get("exit"), rec.get("time")), flush=True)
        try:
            refpaths = self.references(deck, d)
            rec["_refs_paths"] = refpaths
            dat_report(rec)
        except Exception as exc:
            rec["dat_ref_status"] = "erro ao ler referencia: %s" % exc
        rec.pop("_refs_paths", None)
        return rec

    def classify_success(self, rec, deck, inp, d, out, manifest, status):
        if manifest.get("status") != "ok":
            rec.update({"class": "FALHA", "reason": "exit 0 sem manifesto de sucesso"})
            return
        ignored = list(manifest.get("ignored_cards") or [])
        rec["ignored"] = ignored
        rec["analyses"] = [s.get("analysis") for s in manifest.get("steps", [])]
        analytical = euler_moment_comparisons(deck, out, manifest)
        if analytical is not None:
            classify_euler_moment(rec, *analytical)
            return
        refs = self.references(deck, d)
        generated = False
        if not refs:
            refs = self.run_ccx(deck, d)
            generated = True
        comparisons, missing = compare(inp, out, manifest, refs)
        if missing and not generated and not self.a.no_ccx:
            extra_refs = self.run_ccx(deck, d, supplement=True)
            # Mantem os passos ja verificados pela referencia original.
            other, other_missing = compare(inp, out, manifest, extra_refs)
            comparisons = [c for c in comparisons if c["step"] not in missing]
            comparisons += [c for c in other if c["step"] in missing]
            comparisons.sort(key=lambda c: c["step"])
            missing = [st for st in missing if st in other_missing or not any(c["step"] == st for c in other)]
            rec["supplemental_ccx"] = True
            refs = dict(refs)
            for k, v in extra_refs.items():
                refs["supplemental_" + k] = v
        rec.update({"comparisons": comparisons, "references": {k: Path(v).name for k, v in refs.items()},
                    "reference_generated": generated})
        errors = [c["error"] for c in comparisons if c.get("error") is not None]
        rec["error"] = max(errors) if errors else None

        if ignored:
            desc = "; ".join("L%s *%s: %s (%s)" % (
                i.get("line"), i.get("keyword"), i.get("reason"), i.get("detail")) for i in ignored)
            rec.update({"class": "ACEITO SILENCIOSO", "reason": "exit 0 com carta/parametro ignorado: " + desc})
            return
        bad = [c for c in comparisons if not c["ok"]]
        if bad:
            desc = "; ".join("passo %s %s: erro %s%s" % (
                c["step"], c["field"],
                ("%.4g%%" % (100 * c["error"])) if c.get("error") is not None else "indefinido",
                (" (" + c["note"] + ")") if c.get("note") else "") for c in bad)
            rec.update({"class": "ACEITO SILENCIOSO", "reason": "exit 0, divergente do CCX: " + desc})
            return
        if missing or not comparisons:
            rec.update({"class": "FALHA", "reason": "exit 0, sem comparacao possivel com o CCX no(s) passo(s) " +
                        ", ".join(map(str, missing))})
            return
        fields = ", ".join(dict.fromkeys(c["field"] for c in comparisons))
        if all(c["print_precision"] for c in comparisons):
            reason = "%s na precisao de impressao do CCX" % fields
        else:
            reason = "%s dentro da D9; diferenca acima da precisao de impressao do CCX" % fields
        rec.update({"class": "APROVADO", "reason": reason})


# D4: decks oficiais de momento concentrado, verificados contra Euler-Bernoulli.
# O hash impede aplicar a solucao a outro deck com o mesmo nome.
EULER_MOMENT_DECKS = {
    "rot1": "f14aa9903cb42b662225bd1816d7e4d19bdae0f4769ce44f5c0245dc7391eb7c",
    "rot2": "03d14f31cfdd3cc5113f6a5a5eddf57b70ce80ff4705cbdee38e8a0e513d2ef2",
}


def euler_moment_comparisons(deck, out, manifest):
    """Euler-Bernoulli para rot1 e rot2 (D4); None para os demais decks."""
    deck = Path(deck)
    expected_hash = EULER_MOMENT_DECKS.get(deck.stem)
    if expected_hash is None or hashlib.sha256(deck.read_bytes()).hexdigest() != expected_hash:
        return None

    # u_y = M * xi^2 / (2 E I), com momento puro M no trecho ativo.
    moment, young, width, height = 1.0e-3, 210000.0, 0.03, 0.015
    inertia = width * height ** 3 / 12.0
    nodes = {10: 0.0, 20: 0.2, 30: 0.4, 4: 0.6, 5: 0.8}
    tolerance = 1.0e-6
    factor = 1.0
    units = manifest.get("units_system") or {}
    if units.get("converted"):
        from inp_units import FACTORS
        factor = FACTORS[units["system"]]["length"]

    results, missing = [], []
    steps = {int(info["step"]): info for info in manifest.get("steps", [])}
    if set(steps) - {1, 2}:
        raise ValueError("rot1/rot2: numero inesperado de passos no manifesto")
    for st in (1, 2):
        info = steps.get(st)
        path = Path(out) / (str(info.get("output_base", "")) + "_nodal.csv") if info else None
        if path is None or not path.is_file():
            missing.append(st)
            continue
        with open(path, newline="") as f:
            rows = list(csv.DictReader(f))
        actual = {int(row["node_id"]): [float(row[k]) for k in ("ux", "uy", "uz")] for row in rows}
        if set(actual) != set(nodes) or len(rows) != len(nodes):
            missing.append(st)
            continue
        errors, maxima = [], []
        for nid, x in nodes.items():
            xi = x if st == 1 else max(0.0, x - 0.4)
            exact = [0.0, moment * xi ** 2 / (2.0 * young * inertia) * factor, 0.0]
            values = actual[nid]
            maxima.append(math.sqrt(sum(v * v for v in values)))
            errors.extend(abs(v - e) for v, e in zip(values, exact))
        scale = moment * (0.8 if st == 1 else 0.4) ** 2 / (2.0 * young * inertia) * factor
        error = max(errors) / scale
        if not math.isfinite(error):
            error = float("inf")
        results.append({
            "step": st, "field": "U", "error": error, "ok": error <= tolerance,
            "print_precision": error <= tolerance, "tolerance": tolerance,
            "n": len(errors), "source": "Euler-Bernoulli (D4)",
            "note": "diferenca conhecida (D4); o CCX expande a viga para solido",
            "max_displacement": max(maxima), "max_displacement_exact": scale,
        })
    return results, missing


def classify_euler_moment(rec, comparisons, missing):
    rec.update({
        "comparisons": comparisons,
        "references": {"analytical": "Euler-Bernoulli (D4)"},
        "reference_generated": False,
        "error": max((c["error"] for c in comparisons), default=None),
    })
    ignored = rec.get("ignored") or []
    if ignored:
        desc = "; ".join("L%s *%s: %s (%s)" % (
            i.get("line"), i.get("keyword"), i.get("reason"), i.get("detail")) for i in ignored)
        rec.update({"class": "ACEITO SILENCIOSO", "reason": "exit 0 com carta/parametro ignorado: " + desc})
        return
    bad = [c for c in comparisons if not c["ok"]]
    if bad:
        desc = "; ".join("passo %s U: erro %.4g%%" % (c["step"], 100 * c["error"]) for c in bad)
        rec.update({"class": "ACEITO SILENCIOSO", "reason": "exit 0, divergente de Euler-Bernoulli (D4): " + desc})
        return
    if missing or not comparisons:
        rec.update({"class": "FALHA", "reason": "exit 0, sem comparacao possivel com Euler-Bernoulli (D4) no(s) passo(s) "
                    + ", ".join(map(str, missing))})
        return
    desc = "; ".join("passo %s: max |U| = %.7f (erro %.3g)" % (
        c["step"], c["max_displacement"], c["error"]) for c in comparisons)
    rec.update({"class": "APROVADO",
                "reason": "U conforme Euler-Bernoulli (D4); " + desc + "; diferenca conhecida em relacao ao CCX"})


def dat_report(rec):
    """Erro e descricao da comparacao especificamente com o .dat.ref oficial."""
    refs = rec.get("_refs_paths")
    comps = rec.get("comparisons") or []
    dat = [c for c in comps if str(c.get("source", "")).endswith(".dat.ref")]
    other = [c for c in comps if not str(c.get("source", "")).endswith(".dat.ref")]
    errors = [c["error"] for c in dat if c.get("error") is not None]
    rec["error_dat_ref"] = max(errors) if errors else None
    if rec.get("exit") != 0:
        rec["dat_ref_status"] = "nao comparado (exit %s)" % rec.get("exit")
        return
    source = Path(rec["source"])
    path = source.with_name(source.stem + ".dat.ref")
    if not path.is_file() and refs and refs.get("dat"):
        path = Path(refs["dat"])
    if not path.is_file():
        status = ".dat.ref ausente"
    elif path.stat().st_size == 0 or not read_text(path).strip():
        status = ".dat.ref vazio"
    elif not dat:
        headers = []
        for line in read_text(path).splitlines():
            low = line.strip().lower()
            for prefix, label in (("forces (", "RF"), ("stresses (", "S"), ("strains (", "E"),
                                  ("displacements (", "U"), ("temperatures for set", "NT")):
                if low.startswith(prefix) and label not in headers:
                    headers.append(label)
        status = ".dat.ref sem valores comparaveis"
        if headers:
            status += " (contem %s)" % ", ".join(headers)
    else:
        status = "comparado com %s" % dat[0]["source"]
    if any(c.get("source") == "Euler-Bernoulli (D4)" for c in comps):
        rec["dat_ref_status"] = (".dat.ref nao usado como criterio; " if path.is_file() else ".dat.ref ausente; ") + "outra referencia: Euler-Bernoulli (D4)"
        return
    if other:
        status += "; outra referencia: " + ", ".join(dict.fromkeys(
            ("CCX executado: " if not str(c.get("source", "")).endswith(".ref") else "") + str(c.get("source")) for c in other))
    rec["dat_ref_status"] = status


def example_jobs(repo):
    jobs = []
    cat = repo / "docs" / "05_CATALOGO_EXEMPLOS_CARTAS.csv"
    with open(cat, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            n = r["número"]
            if not n.isdigit() or not 11 <= int(n) <= 87:
                continue
            p = repo / "examples" / r["nome da pasta"] / r["deck de origem"]
            if not p.is_file() and r.get("caminho Nitro (se grande)"):
                p = Path(r["caminho Nitro (se grande)"]) / r["deck de origem"]
            if not p.is_file():
                raise FileNotFoundError("deck do exemplo %s nao encontrado: %s" % (n, p))
            jobs.append((n, p))
    return jobs


def priority(p):
    info = scan_deck(p)
    cards = set(info["cards"])
    if cards & OUT_OF_SCOPE:
        rank = 3
    elif "HEAT TRANSFER" in cards:
        rank = 2
    else:
        rank = 0
    return rank, p.name


def write_results(work, results):
    results = sorted(results, key=lambda r: r["id"])
    counts = {c: sum(r.get("class") == c for r in results) for c in CLASSES}
    (work / "classification.json").write_text(
        json.dumps({"counts": counts, "results": results}, indent=2, ensure_ascii=False))
    with open(work / "classification.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "deck", "elementos", "cartas", "exit", "tempo_s", "classe", "motivo", "erro_relativo",
                    "erro_dat_ref", "comparacao_dat_ref"])
        for r in results:
            main = [c for c in r.get("cards", []) if c not in COMMON_CARDS]
            w.writerow([
                r["id"], r["deck"], " ".join(r.get("elements", [])),
                " ".join("*" + c for c in main), r.get("exit"), r.get("time"),
                r.get("class"), r.get("reason"), "" if r.get("error") is None else "%.8g" % r["error"],
                "" if r.get("error_dat_ref") is None else "%.8g" % r["error_dat_ref"],
                r.get("dat_ref_status", ""),
            ])
    return counts


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("decks", nargs="*", help="arquivos .inp avulsos")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--examples", action="store_true", help="examples/0011 a examples/0087")
    g.add_argument("--tar", help="ccx_2.23.test.tar.bz2")
    g.add_argument("--dir", help="diretorio com decks .inp")
    ap.add_argument("--work-dir", required=True, help="diretorio de trabalho em disco (fora de /tmp)")
    ap.add_argument("--timeout", type=float, default=120.0)
    ap.add_argument("--workers", type=int, default=2, choices=(1, 2))
    ap.add_argument("--docker", action="store_true", help="executa cada CLI em container Docker")
    ap.add_argument("--fenics-image", default="edss/fenicsx:dev")
    ap.add_argument("--ccx-image", default="ubuntu-calculix:condaforge-2.23")
    ap.add_argument("--reference-dir", help="diretorio adicional com referencias .dat.ref/.frd.ref")
    ap.add_argument("--no-ccx", action="store_true", help="nao executa CCX quando falta referencia")
    ap.add_argument("--command-log", help="registra cada comando executado, com data e hora")
    ap.add_argument("--only", nargs="*", help="filtra por id ou nome do deck")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--reuse", action="store_true", help="reclassifica execucoes salvas, sem rodar novamente")
    ap.add_argument("--keep-output", action="store_true")
    ap.add_argument("--remove-above", type=int, default=1024 * 1024,
                    help="remove VTU/PVD maiores ou iguais a este tamanho em bytes")
    a = ap.parse_args(argv)
    work = Path(a.work_dir).resolve()
    work.mkdir(parents=True, exist_ok=True)

    if a.examples:
        jobs = example_jobs(ROOT)
    elif a.tar or a.dir:
        if a.tar:
            dest = work / "_archive"
            if not dest.exists():
                dest.mkdir()
                with tarfile.open(a.tar, "r:*") as tf:
                    for member in tf.getmembers():
                        target = (dest / member.name).resolve()
                        if dest.resolve() not in target.parents and target != dest.resolve():
                            raise RuntimeError("caminho inseguro no tar: " + member.name)
                        if member.issym() or member.islnk():
                            raise RuntimeError("link nao permitido no tar: " + member.name)
                    tf.extractall(dest)
            directory = dest
        else:
            directory = Path(a.dir).resolve()
        paths = list(directory.rglob("*.inp"))
        paths.sort(key=priority)
        jobs = []
        used = set()
        for p in paths:
            ident = p.stem
            if ident in used:
                ident = "__".join(p.relative_to(directory).with_suffix("").parts)
            used.add(ident)
            jobs.append((ident, p))
    else:
        jobs = [(Path(p).stem, Path(p)) for p in a.decks]
    if a.only:
        jobs = [j for j in jobs if j[0] in a.only or j[1].name in a.only]
    if a.limit is not None:
        jobs = jobs[:a.limit]
    if not jobs:
        ap.error("nenhum deck selecionado")

    runner = Runner(a)
    results = []
    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        for r in ex.map(runner.classify, jobs):
            results.append(r)
    counts = write_results(work, results)
    print(json.dumps(counts, ensure_ascii=False))
    return 1 if counts["ACEITO SILENCIOSO"] else 0


if __name__ == "__main__":
    sys.exit(main())
