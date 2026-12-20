#!/usr/bin/env python3
"""Q03 Harness Revision 012 Independent Assertion-Level Traceability Verifier (R11-05).

Verifies:
  1. Every entry carries complete non-empty file, class, method, obligation, scenario/assertion ID,
     justification, and strength evidence (rejects class-only or generic consolidated entries).
  2. Every referenced (r12_file, r12_class, r12_method) exists in the actual AST of R12 tests.
  3. Zero duplicate (original_revision, original_file, original_class, original_method) mappings.
  4. Complete coverage of all required original test methods (166 R9, 30 C1-A3, 18 R10, 14 R11).
  5. When unittest_log_text is supplied, every referenced R12 method actually executed and passed.
"""
import ast
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

REQUIRED_FIELDS = (
    "original_revision",
    "original_file",
    "original_class",
    "original_method",
    "behavioral_obligation",
    "r12_file",
    "r12_class",
    "r12_method",
    "scenario_or_assertion_id",
    "adaptation_justification",
    "strength_evidence",
)

UNITTEST_HEADER_RE = re.compile(r"^(test_\S+)\s+\(([^.\s]+)\.([^.\s]+)\.([^)\s]+)\)(.*)$")


def index_test_ast(tests_dir: Path) -> Set[Tuple[str, str, str]]:
    """Return set of (filename, class_name, method_name) actually defined in tests_dir."""
    found: Set[Tuple[str, str, str]] = set()
    for pf in sorted(tests_dir.glob("test_*.py")):
        tree = ast.parse(pf.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                        found.add((pf.name, node.name, item.name))
    return found


def parse_executed_ok_methods(unittest_log_text: str) -> Set[Tuple[str, str, str]]:
    """Return set of (module_file, class_name, method_name) recorded as passing ('ok') in unittest -v output.

    Supports all three standard unittest -v output layouts:
      1. Single-line: `test_foo (mod.Cls.test_foo) ... ok`
      2. Multi-line docstring: `test_foo (mod.Cls.test_foo)\\nDocstring ... ok`
      3. Interleaved stderr: `test_foo (mod.Cls.test_foo) ... <stderr line>\\nok`
    """
    ok_set: Set[Tuple[str, str, str]] = set()
    lines = unittest_log_text.splitlines()
    i = 0
    while i < len(lines):
        m = UNITTEST_HEADER_RE.match(lines[i].strip())
        if m:
            mod, cls, meth, tail = m.group(2), m.group(3), m.group(4), m.group(5).rstrip()
            if tail.endswith("... ok"):
                ok_set.add((f"{mod}.py", cls, meth))
            elif tail.endswith("... FAIL") or tail.endswith("... ERROR") or "... skipped" in tail:
                pass
            else:
                j = i + 1
                while j < len(lines):
                    nxt = lines[j].strip()
                    if UNITTEST_HEADER_RE.match(nxt) or nxt.startswith("------"):
                        break
                    if nxt == "ok" or nxt.endswith("... ok"):
                        ok_set.add((f"{mod}.py", cls, meth))
                        i = j
                        break
                    if nxt in ("FAIL", "ERROR") or nxt.endswith("... FAIL") or nxt.endswith("... ERROR") or "... skipped" in nxt:
                        i = j
                        break
                    j += 1
        i += 1
    return ok_set


def verify_traceability_matrix(
    matrix: Dict[str, Any],
    *,
    r12_tests_dir: Path,
    required_originals: Optional[Set[Tuple[str, str, str, str]]] = None,
    unittest_log_text: Optional[str] = None,
) -> Dict[str, Any]:
    errors: List[str] = []
    entries = matrix.get("entries")
    if not isinstance(entries, list) or not entries:
        return {"ok": False, "errors": ["R11-05 traceability matrix missing non-empty entries list"]}

    ast_methods = index_test_ast(r12_tests_dir)
    executed_ok = parse_executed_ok_methods(unittest_log_text) if unittest_log_text is not None else None

    seen_originals: Set[Tuple[str, str, str, str]] = set()
    for idx, e in enumerate(entries):
        if not isinstance(e, dict):
            errors.append(f"R11-05 entry {idx} is not an object")
            continue
        for k in REQUIRED_FIELDS:
            v = e.get(k)
            if not isinstance(v, str) or not v.strip():
                errors.append(f"R11-05 entry {idx} missing/empty required field {k!r}")
        if any(not isinstance(e.get(k), str) or not e.get(k, "").strip() for k in ("r12_file", "r12_class", "r12_method")):
            continue
        # Reject generic consolidated strings containing '+' or spaces in method/class fields
        for k in ("r12_file", "r12_class", "r12_method"):
            if " " in e[k] or "+" in e[k]:
                errors.append(f"R11-05 entry {idx} uses generic/consolidated reference in {k}: {e[k]!r}")

        orig_key = (e.get("original_revision", ""), e.get("original_file", ""), e.get("original_class", ""), e.get("original_method", ""))
        if orig_key in seen_originals:
            errors.append(f"R11-05 duplicate original mapping: {orig_key}")
        seen_originals.add(orig_key)

        target_key = (e["r12_file"], e["r12_class"], e["r12_method"])
        if target_key not in ast_methods:
            errors.append(f"R11-05 entry {idx} references nonexistent R12 test method: {target_key}")
        elif executed_ok is not None and target_key not in executed_ok:
            errors.append(f"R11-05 entry {idx} references unexecuted R12 test method: {target_key}")

    if required_originals is not None:
        missing = sorted(required_originals - seen_originals)
        if missing:
            errors.append(f"R11-05 missing {len(missing)} required original test obligations (first 5): {missing[:5]}")

    return {
        "ok": not errors,
        "entries_checked": len(entries),
        "ast_methods_found": len(ast_methods),
        "executed_ok_count": len(executed_ok) if executed_ok is not None else None,
        "errors": errors,
    }
