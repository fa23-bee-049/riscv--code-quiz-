#!/usr/bin/env python3
"""RISC-V Instruction Set Explorer.

Implements:
1) Parsing/grouping from instr_dict.json
2) Cross-reference with riscv-isa-manual AsciiDoc sources
3) Shared-instruction extension graph output (text + DOT)
"""

from __future__ import annotations

import argparse
import itertools
import json
import re
import sys
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Mapping, Sequence, Set, Tuple


DEFAULT_INSTR_URL = (
    "https://raw.githubusercontent.com/rpsene/riscv-extensions-landscape/main/src/instr_dict.json"
)
DEFAULT_MANUAL_TREE_API = (
    "https://api.github.com/repos/riscv/riscv-isa-manual/git/trees/main?recursive=1"
)
DEFAULT_MANUAL_RAW_BASE = "https://raw.githubusercontent.com/riscv/riscv-isa-manual/main/"
REQUEST_HEADERS = {"User-Agent": "riscv-instruction-set-explorer/1.0"}

SINGLE_LETTER_EXTENSIONS = set("iemafdqcbvhkjpnugs")


def fetch_text(url: str) -> str:
    req = urllib.request.Request(url, headers=REQUEST_HEADERS)
    with urllib.request.urlopen(req, timeout=60) as resp:  # nosec B310
        return resp.read().decode("utf-8")


def fetch_json(url: str) -> dict:
    return json.loads(fetch_text(url))


def load_instr_dict(source: str) -> Dict[str, dict]:
    path = Path(source)
    if path.exists():
        with path.open("r", encoding="utf-8") as f:
            return json.load(f)
    return fetch_json(source)


def extract_extension_tags(instr_entry: Mapping[str, object]) -> List[str]:
    raw = instr_entry.get("extension", [])
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [str(x) for x in raw if str(x).strip()]
    return []


def group_instructions_by_extension(instr_dict: Mapping[str, dict]) -> Dict[str, Set[str]]:
    grouped: Dict[str, Set[str]] = defaultdict(set)
    for mnemonic, entry in instr_dict.items():
        for ext in extract_extension_tags(entry):
            grouped[ext].add(mnemonic)
    return dict(grouped)


def instructions_in_multiple_extensions(instr_dict: Mapping[str, dict]) -> Dict[str, List[str]]:
    result: Dict[str, List[str]] = {}
    for mnemonic, entry in instr_dict.items():
        unique_exts = sorted(set(extract_extension_tags(entry)))
        if len(unique_exts) > 1:
            result[mnemonic] = unique_exts
    return result


def canonicalize_extension(token: str) -> str:
    token = token.strip().strip("`*.,:;()[]{}<>").lower()
    if not token:
        return ""
    if len(token) == 1 and token in SINGLE_LETTER_EXTENSIONS:
        return token.upper()
    return token[0].upper() + token[1:]


def parse_rv_isa_string(rv_token: str) -> Set[str]:
    token = re.sub(r"[^a-z0-9_]", "", rv_token.lower())
    token = re.sub(r"^rv(?:32|64|128)?", "", token)
    if not token:
        return set()

    out: Set[str] = set()
    parts = token.split("_")

    first = parts[0]
    i = 0
    while i < len(first):
        ch = first[i]
        if ch in SINGLE_LETTER_EXTENSIONS:
            out.add(canonicalize_extension(ch))
            i += 1
            continue
        if ch in {"z", "s", "x"}:
            out.add(canonicalize_extension(first[i:]))
            break
        i += 1

    for p in parts[1:]:
        if p:
            out.add(canonicalize_extension(p))
    return out


def normalize_json_extension_tag(tag: str) -> Set[str]:
    token = tag.strip().lower()
    if not token:
        return set()
    if token.startswith("rv"):
        return parse_rv_isa_string(token)

    if "_" in token:
        return {canonicalize_extension(part) for part in token.split("_") if part}
    return {canonicalize_extension(token)}


def extract_manual_extensions_from_text(text: str) -> Set[str]:
    found: Set[str] = set()

    for rv_token in re.findall(r"\bRV(?:32|64|128)?[A-Za-z0-9_]+\b", text):
        found.update(parse_rv_isa_string(rv_token))

    for token in re.findall(r"\b(?:Z[A-Za-z0-9]+|S[A-Za-z0-9]+|X[A-Za-z0-9]+|[IMAFDQCBVHKJPNUG])\b", text):
        canon = canonicalize_extension(token)
        if canon:
            found.add(canon)

    return found


def list_manual_adoc_urls(manual_tree_api: str, manual_raw_base: str) -> List[str]:
    tree_data = fetch_json(manual_tree_api)
    entries = tree_data.get("tree", [])
    urls: List[str] = []
    for item in entries:
        path = item.get("path", "")
        kind = item.get("type", "")
        if kind == "blob" and isinstance(path, str) and path.startswith("src/") and path.endswith(".adoc"):
            urls.append(manual_raw_base + path)
    return sorted(urls)


def load_manual_texts(manual_src: str | None, manual_tree_api: str, manual_raw_base: str) -> Dict[str, str]:
    if manual_src:
        src_path = Path(manual_src)
        if src_path.exists():
            if src_path.is_file() and src_path.name.endswith(".adoc"):
                return {str(src_path): src_path.read_text(encoding="utf-8")}
            if src_path.is_dir():
                base = src_path / "src" if (src_path / "src").exists() else src_path
                texts: Dict[str, str] = {}
                for p in sorted(base.rglob("*.adoc")):
                    texts[str(p)] = p.read_text(encoding="utf-8")
                return texts
        else:
            raise FileNotFoundError(f"Manual source path not found: {manual_src}")

    urls = list_manual_adoc_urls(manual_tree_api=manual_tree_api, manual_raw_base=manual_raw_base)
    return {u: fetch_text(u) for u in urls}


def build_shared_instruction_edges(instr_dict: Mapping[str, dict]) -> Dict[Tuple[str, str], int]:
    edges: Dict[Tuple[str, str], int] = defaultdict(int)
    for entry in instr_dict.values():
        exts = sorted(set(extract_extension_tags(entry)))
        if len(exts) < 2:
            continue
        for a, b in itertools.combinations(exts, 2):
            edges[(a, b)] += 1
    return dict(edges)


def write_graph_outputs(edges: Mapping[Tuple[str, str], int], output_dir: Path) -> Tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    txt_path = output_dir / "shared_extension_graph.txt"
    dot_path = output_dir / "shared_extension_graph.dot"

    sorted_edges = sorted(edges.items(), key=lambda item: (-item[1], item[0][0], item[0][1]))
    with txt_path.open("w", encoding="utf-8") as f:
        for (a, b), count in sorted_edges:
            f.write(f"{a} -- {b} ({count} shared instructions)\n")

    with dot_path.open("w", encoding="utf-8") as f:
        f.write("graph SharedExtensions {\n")
        for (a, b), count in sorted_edges:
            f.write(f'  "{a}" -- "{b}" [label="{count}"];\n')
        f.write("}\n")

    return txt_path, dot_path


def print_extension_summary(grouped: Mapping[str, Set[str]]) -> None:
    print("== Tier 1: Extension Summary ==")
    for ext in sorted(grouped):
        mnems = sorted(grouped[ext])
        example = mnems[0].upper() if mnems else "N/A"
        print(f"{ext} | {len(mnems)} instructions | e.g. {example}")


def print_multi_extension_instructions(multi_map: Mapping[str, Sequence[str]]) -> None:
    print("\n== Instructions in Multiple Extensions ==")
    if not multi_map:
        print("(none)")
        return
    for mnemonic in sorted(multi_map):
        print(f"{mnemonic.upper()}: {', '.join(multi_map[mnemonic])}")


def print_cross_reference_report(json_exts: Set[str], manual_exts: Set[str]) -> None:
    matched = sorted(json_exts & manual_exts)
    json_only = sorted(json_exts - manual_exts)
    manual_only = sorted(manual_exts - json_exts)

    print("\n== Tier 2: ISA Manual Cross-Reference ==")
    print(
        f"{len(matched)} matched, {len(json_only)} in JSON only, {len(manual_only)} in manual only"
    )
    print("\nExtensions in instr_dict.json but not mentioned in ISA manual:")
    print(", ".join(json_only) if json_only else "(none)")
    print("\nExtensions mentioned in ISA manual but not present in instr_dict.json:")
    print(", ".join(manual_only) if manual_only else "(none)")


def run(args: argparse.Namespace) -> int:
    instr_dict = load_instr_dict(args.instr_source)
    grouped = group_instructions_by_extension(instr_dict)
    multi_map = instructions_in_multiple_extensions(instr_dict)

    print_extension_summary(grouped)
    print_multi_extension_instructions(multi_map)

    json_exts: Set[str] = set()
    for raw_ext in grouped.keys():
        json_exts.update(normalize_json_extension_tag(raw_ext))

    manual_texts = load_manual_texts(
        manual_src=args.manual_source,
        manual_tree_api=args.manual_tree_api,
        manual_raw_base=args.manual_raw_base,
    )
    manual_exts: Set[str] = set()
    for text in manual_texts.values():
        manual_exts.update(extract_manual_extensions_from_text(text))

    print_cross_reference_report(json_exts=json_exts, manual_exts=manual_exts)

    edges = build_shared_instruction_edges(instr_dict)
    txt_graph, dot_graph = write_graph_outputs(edges=edges, output_dir=Path(args.output_dir))
    print("\n== Tier 3: Shared Instruction Graph ==")
    print(f"Graph edges: {len(edges)}")
    print(f"Text graph: {txt_graph}")
    print(f"DOT graph: {dot_graph}")

    return 0


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="RISC-V Instruction Set Explorer")
    parser.add_argument(
        "--instr-source",
        default=DEFAULT_INSTR_URL,
        help="Path or URL to instr_dict.json",
    )
    parser.add_argument(
        "--manual-source",
        default=None,
        help="Local path to riscv-isa-manual repo (or src folder). If omitted, fetches from GitHub.",
    )
    parser.add_argument(
        "--manual-tree-api",
        default=DEFAULT_MANUAL_TREE_API,
        help="GitHub API tree endpoint for riscv-isa-manual",
    )
    parser.add_argument(
        "--manual-raw-base",
        default=DEFAULT_MANUAL_RAW_BASE,
        help="Raw base URL used to fetch AsciiDoc files from the manual repository",
    )
    parser.add_argument(
        "--output-dir",
        default="output",
        help="Directory where graph artifacts are written",
    )
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    try:
        code = run(args)
    except (urllib.error.URLError, urllib.error.HTTPError) as exc:
        print(f"[error] network issue: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    except Exception as exc:
        print(f"[error] {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
    raise SystemExit(code)


if __name__ == "__main__":
    main()
