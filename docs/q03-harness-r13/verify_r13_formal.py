#!/usr/bin/env python3
"""Frozen reviewable formal verification and sealing driver for Q03 Harness Revision 013."""
import ast
import hashlib
import json
import py_compile
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path("/Users/adam/dev/cross/DryDock")
R9 = REPO / "docs/q03-harness-r9"
R10 = REPO / "docs/q03-harness-r10"
R11 = REPO / "docs/q03-harness-r11"
R12 = REPO / "docs/q03-harness-r12"
R13 = REPO / "docs/q03-harness-r13"
POST_SEAL = REPO / "docs/q03-harness-r13-post-seal.log"
SCRATCH = Path("/Users/adam/.gemini/antigravity/brain/8fc5e25d-9a86-4bd7-b76e-029470337ce2/scratch")

sys.path.insert(0, str(R13))
import verify_traceability as vt  # noqa: E402


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda: f.read(65536), b""):
            h.update(c)
    return h.hexdigest()


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def now_utc() -> str:
    return datetime.now(timezone.utc).isoformat()


def list_triples(tests_dir: Path, glob_pat: str = "test_*.py"):
    out = []
    for pf in sorted(tests_dir.glob(glob_pat)):
        tree = ast.parse(pf.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if isinstance(item, ast.FunctionDef) and item.name.startswith("test_"):
                        out.append((pf.name, node.name, item.name))
    return out


def main() -> int:
    assert not list(R13.rglob("__pycache__")), "unexpected __pycache__ in R13"

    gen_outputs = {
        "frozen.sha256",
        "formal-freeze.json",
        "formal-verification.log",
        "formal-summary.json",
        "historical-comparisons.json",
        "compile-inheritance.json",
    }
    source_files = sorted(
        str(p.relative_to(R13))
        for p in R13.rglob("*")
        if p.is_file() and p.name not in gen_outputs
    )
    freeze_rec = {
        "frozen_utc": now_utc(),
        "python_executable": sys.executable,
        "python_version": sys.version.strip(),
        "baseline_head": "37ccbc10780270beb38ca3d45d57a69fd0fbe2d4",
        "implementation_candidate": "ecfc0e5004d780156f4c25be1798c59a1641cd08",
        "frozen_source_count": len(source_files),
        "frozen_sources": {rel: sha256_file(R13 / rel) for rel in source_files},
        "formal_commands": [
            "FV-01: py_compile all R13 .py files into temporary directory",
            "FV-02: /opt/homebrew/bin/python3 -B -m unittest discover -s docs/q03-harness-r13/tests -v",
            "FV-03: verify_traceability.py AST + unittest-log execution check on all 234 assertion-level entries",
            "FV-04: byte-for-byte compile-only inheritance check against R9, R11, R12 & R8 Compile-Only Attempt 002",
            "FV-05: complete individual historical preservation check (R1..R12, C1-A..C1-A3, recon, REC-01, Attempts 001-002, 4 Issue #1 files, 29 manifests, 57 q02-review candidate pins, 23 source pins, 36 admin pins)",
        ],
        "stop_conditions": [
            "Stop immediately on first formal FAIL or INCONCLUSIVE.",
            "No formal retry, edit, or replacement command after freeze.",
        ],
    }
    (R13 / "formal-freeze.json").write_text(json.dumps(freeze_rec, indent=2) + "\n")

    fv_results = {}
    verdict = "PASS"
    stop_reason = None

    # FV-01: Static syntax check
    py_files = sorted(R13.rglob("*.py"))
    compile_errors = []
    with tempfile.TemporaryDirectory() as td:
        for i, pf in enumerate(py_files):
            try:
                py_compile.compile(str(pf), cfile=str(Path(td) / f"m{i}.pyc"), doraise=True)
            except py_compile.PyCompileError as exc:
                compile_errors.append(f"{pf}: {exc}")
    fv_results["FV-01_py_compile"] = {"ok": not compile_errors, "files_checked": len(py_files), "errors": compile_errors}
    if compile_errors:
        verdict = "FAIL"
        stop_reason = f"FV-01 py_compile failed: {compile_errors}"

    # FV-02: Full test suite (206 methods)
    ut_combined = ""
    if verdict == "PASS":
        ut = subprocess.run(
            ["/opt/homebrew/bin/python3", "-B", "-m", "unittest", "discover", "-s", "docs/q03-harness-r13/tests", "-v"],
            cwd=REPO,
            capture_output=True,
            text=True,
        )
        ut_combined = (
            "CMD: /opt/homebrew/bin/python3 -B -m unittest discover -s docs/q03-harness-r13/tests -v\n"
            f"EXIT: {ut.returncode}\nSTDOUT:\n{ut.stdout}\nSTDERR:\n{ut.stderr}\n"
        )
        (R13 / "formal-verification.log").write_text(ut_combined)
        fv_results["FV-02_full_test_suite"] = {"ok": ut.returncode == 0, "exit": ut.returncode}
        if ut.returncode != 0:
            verdict = "FAIL"
            stop_reason = f"FV-02 tests exited {ut.returncode}"

    # FV-03: Independent AST + execution-record assertion-level traceability verification
    if verdict == "PASS":
        req_orig = set()
        for rev, tdir, pat in (
            ("R9", R9 / "tests", "test_*.py"),
            ("C1-A3", REPO / "docs/q03-gate-c1a3/tests", "test_*.py"),
            ("R10", R10 / "tests", "test_r10_*.py"),
            ("R11", R11 / "tests", "test_r11_*.py"),
        ):
            for fn, cls, m in list_triples(tdir, pat):
                req_orig.add((rev, fn, cls, m))
        tr_matrix = json.loads((R13 / "assertion-traceability.json").read_text(encoding="utf-8"))
        tr_res = vt.verify_traceability_matrix(
            tr_matrix,
            r12_tests_dir=R13 / "tests",
            required_originals=req_orig,
            unittest_log_text=ut_combined,
        )
        fv_results["FV-03_assertion_level_traceability"] = tr_res
        if not tr_res["ok"]:
            verdict = "FAIL"
            stop_reason = f"FV-03 traceability verification failed: {tr_res['errors'][:3]}"

    # FV-04: Compile-only inheritance byte-for-byte comparison
    if verdict == "PASS":
        inherited_pins = [
            ("overlay.go.txt", "9b1dd1b2669f5b96f6661d1b2885860b768ffdbf35e8fe2315baa46bf5481c81"),
            ("hooks_uninstrumented.go.txt", "b4ff2f564f0486086877f2661dcbbe3bb72aeeb5c88068ff5af02d3c13392d75"),
            ("hooks_instrumented.go.txt", "52ddffd159e87fd6e8076bfbacd28e5f2a93027ae78521e8ed0f58ff8ccee109"),
            ("open.go.patch", "ce2e55034d368fd8668e9562f7ea140788e38cb4b77cc75862e061216ea98ceb"),
            ("source.sha256", sha256_file(R9 / "source.sha256")),
            ("candidate.sha256", sha256_file(R9 / "candidate.sha256")),
            ("cases.json", sha256_file(R9 / "cases.json")),
            ("matrix.json", sha256_file(R9 / "matrix.json")),
        ]
        inh_records = []
        for rel, want in inherited_pins:
            r9_sha = sha256_file(R9 / rel)
            r12_sha = sha256_file(R12 / rel)
            r13_sha = sha256_file(R13 / rel)
            inh_records.append({
                "file": rel,
                "expected_approved_sha256": want,
                "r9_sha256": r9_sha,
                "r12_sha256": r12_sha,
                "r13_sha256": r13_sha,
                "match": (r13_sha == want and r13_sha == r9_sha and r13_sha == r12_sha),
            })
        c1a3_ad_sha = sha256_file(REPO / "docs/q03-gate-c1a3/zz_q03_measure_test.go.txt")
        inh_records.append({
            "file": "docs/q03-gate-c1a3/zz_q03_measure_test.go.txt",
            "expected_approved_sha256": "6cced777ceaed302e976c7f80e725fb6c7e493f4788c5a0731fb8f601b0f398b",
            "r9_sha256": "separate_external_adapter",
            "r12_sha256": "separate_external_adapter",
            "r13_sha256": c1a3_ad_sha,
            "match": (c1a3_ad_sha == "6cced777ceaed302e976c7f80e725fb6c7e493f4788c5a0731fb8f601b0f398b"),
        })
        inh_mismatches = [r for r in inh_records if not r["match"]]
        (R13 / "compile-inheritance.json").write_text(json.dumps({
            "verified_utc": now_utc(),
            "r8_compile_checkpoint_002_manifest_sha256": sha256_file(SCRATCH / "q03-r8-compile-checkpoint-002/manifest.sha256"),
            "r8_compile_checkpoint_002_post_seal_sha256": sha256_file(SCRATCH / "q03-r8-compile-checkpoint-002-post-seal.log"),
            "go_sources_modified": False,
            "mismatches": len(inh_mismatches),
            "records": inh_records,
        }, indent=2) + "\n")
        fv_results["FV-04_compile_inheritance"] = {"ok": len(inh_mismatches) == 0, "checked": len(inh_records), "mismatches": len(inh_mismatches)}
        if inh_mismatches:
            verdict = "FAIL"
            stop_reason = f"FV-04 compile-only inheritance mismatches: {len(inh_mismatches)}"

    # FV-05: Complete historical preservation across R1..R12 + all prior packages
    if verdict == "PASS":
        records = []

        def add_rec(cat, target, expected, source, observed):
            records.append({
                "category": cat,
                "target": target,
                "expected_sha256": expected,
                "authoritative_source": source,
                "observed_sha256": observed,
                "match": (expected == observed),
            })

        owner_pins = [
            ("frozen_manifest", "docs/q03-harness-r1/frozen.sha256", "6c194d1621f7af3938e6ce78418e502807e42bc03e2aaf5d708801be92c0baaf", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r2/frozen.sha256", "6c14b5c95ad9a14730e33ecbfd1ac520e6f0e0b64c320d50d6c9deaad58bba42", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r3/frozen.sha256", "ef887994fb318a7f63b4238cc56fcbe19002f062b4bafd2e77a078550461f47a", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r4/frozen.sha256", "83affb2b01882423ba19cc8ddf87268d53ed912ba0244416e3fa7bda037a747c", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r5/frozen.sha256", "7e45d66bbfd001c14f994d35eea66977873db8c6be463e806f4d7e28f5783334", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r6/frozen.sha256", "4164be3112d2a43dc72c332b6a34c62c7ad8a427a22319f6f40ec9c5cc6ee1c9", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r7/frozen.sha256", "3f3770c940218d61e699ec71148925a30ebce2af6793df6816f74d240af68b2e", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r8/frozen.sha256", "96ffc0249f91ab07707d5aa3584f5530bea50412d4ef5af557857a3dd6e4c8ed", "owner_approved_baseline"),
            ("post_seal", "docs/q03-harness-r8-post-seal.log", "d4a463b4cc5a2cad08cdcf4237c7ee3d8127bac346d59451e80e95338f6645fe", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r9/frozen.sha256", "e44fc80ef00946cbb43e77f3523f1b2fd50465499b1970604d47608104424f53", "owner_approved_baseline"),
            ("post_seal", "docs/q03-harness-r9-post-seal.log", "733c74cc13763e8e014e4fa7825b7120b7cb676e94f6a858fed737a0cf1e8342", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r10/frozen.sha256", "f3e8c5f72921dfe7d482466a82994bad2f730e371648347bed433149f1e62de6", "owner_approved_baseline"),
            ("post_seal", "docs/q03-harness-r10-post-seal.log", "f3a885560ed90c7488d8e95324586b2b87e444122663e0a74ad1c5bd05f1626a", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r11/frozen.sha256", "5a690b7887e5ca80f3ae562f442973a59d5f02f6042376fb07c2710b01251687", "owner_approved_baseline"),
            ("post_seal", "docs/q03-harness-r11-post-seal.log", "2a6ef217a5031d09ce151bb3657d4e6c23f33ee87c931d1bedf612f9cf43a3f5", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-harness-r12/frozen.sha256", "b0c206f06fba7c76f2eb150e806c0e6d6cda9c8ff17a8b6cee82d58e2931cc54", "stopped_r12_owner_preserved"),
            ("post_seal", "docs/q03-harness-r12-post-seal.log", "25d51aef1e00bae8aaea19d93554937f09017dffa9b11c86b48c6e482894db13", "stopped_r12_owner_preserved"),
            ("frozen_manifest", "docs/q03-gate-c1a/frozen.sha256", "59b932e8f38c7caa721b3d7dc731571c9ae8c03900b6e2b3e063cb9851c42946", "owner_approved_baseline"),
            ("post_seal", "docs/q03-gate-c1a-post-seal.log", "2e426e6544f88fe046573f2fd2a9da2822260bf419dd3819d9e47e388a5a3e11", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-gate-c1a2/frozen.sha256", "b56e1ea251a63de8c5aa338383a1593492561f213d51170cf26bdf805c9e8776", "owner_approved_baseline"),
            ("post_seal", "docs/q03-gate-c1a2-post-seal.log", "45155700bbefd67c4e3eeaa32835f3bf3ddf641fa11de92a5864444f8fe231cb", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-gate-c1a3/frozen.sha256", "4eb9e7b88c9fde58ecf4f2ea0fd798f23928920734e62be5ec0c4c5d6f123316", "owner_approved_baseline"),
            ("post_seal", "docs/q03-gate-c1a3-post-seal.log", "99819dde0cc1b632ae2d477b83fe86deaa51b79e72f5084fb38f7d70b26beed0", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-gate-c1a3-reconciliation/frozen.sha256", "e88088df5011a4d8227086920c25dd131eace1f8cf8fc4a6f64c123b3d14f22e", "owner_approved_baseline"),
            ("post_seal", "docs/q03-gate-c1a3-reconciliation-post-seal.log", "a2363edde1219457fe05016de5a06e9d40ca52fe0dd061374decb6c14fba51ae", "owner_approved_baseline"),
            ("frozen_manifest", "docs/q03-gate-c1a3-reconciliation-supplement/frozen.sha256", "d3970f632c94c16fc56c0ec12cb1009513f5d248a626b7757e91a4352853f98a", "owner_approved_baseline"),
            ("post_seal", "docs/q03-gate-c1a3-reconciliation-supplement-post-seal.log", "8a19e817f06f6b8c45a62495ef2de68168e187d8b8c044ed0e9f1bd7b5006052", "owner_approved_baseline"),
        ]
        for cat, rel, exp, src in owner_pins:
            add_rec(cat, rel, exp, src, sha256_file(REPO / rel))

        cp_pins = [
            ("compile_checkpoint", str(SCRATCH / "q03-r8-compile-checkpoint-001/manifest.sha256"), "1cd9f14fae4738639888ea81b80f327c2faa0e6ac1f19b2c54be6c887c97fcac", "owner_approved_baseline"),
            ("compile_checkpoint_post_seal", str(SCRATCH / "q03-r8-compile-checkpoint-001-post-seal.log"), "a3e25df02ca423124b056e47f353a96b5676582b089978005fe19074b2a329a9", "owner_approved_baseline"),
            ("compile_checkpoint", str(SCRATCH / "q03-r8-compile-checkpoint-002/manifest.sha256"), "3b8d101931cdd5b63d4748118978328ead6b368042fd4e50e1dc465c960bc449", "owner_approved_baseline"),
            ("compile_checkpoint_post_seal", str(SCRATCH / "q03-r8-compile-checkpoint-002-post-seal.log"), "5eeb7ab54c0f0f67fd5858189d26597817bca4725771b7b0aa33dee611dec861", "owner_approved_baseline"),
        ]
        for cat, absp, exp, src in cp_pins:
            add_rec(cat, absp, exp, src, sha256_file(Path(absp)))

        for pkg in (
            "docs/q03-harness-r1", "docs/q03-harness-r2", "docs/q03-harness-r3",
            "docs/q03-harness-r4", "docs/q03-harness-r5", "docs/q03-harness-r6",
            "docs/q03-harness-r7", "docs/q03-harness-r8", "docs/q03-harness-r9",
            "docs/q03-harness-r10", "docs/q03-harness-r11", "docs/q03-harness-r12",
            "docs/q03-gate-c1a", "docs/q03-gate-c1a2", "docs/q03-gate-c1a3",
            "docs/q03-gate-c1a3-reconciliation", "docs/q03-gate-c1a3-reconciliation-supplement",
        ):
            pdir = REPO / pkg
            for line in (pdir / "frozen.sha256").read_text().splitlines():
                if not line.strip():
                    continue
                dig, rel = line.split("  ", 1)
                add_rec(f"{pkg}_entry", f"{pkg}/{rel}", dig, f"{pkg}/frozen.sha256", sha256_file(pdir / rel))

        pres_raw = subprocess.check_output(
            ["git", "show", "37ccbc10780270beb38ca3d45d57a69fd0fbe2d4:docs/q02-macos-harness-r2/preserve.sha256"],
            cwd=REPO,
        )
        add_rec("git_object", "37ccbc10:docs/q02-macos-harness-r2/preserve.sha256", "d4e8791bb0d48318e34a347e74e442d44123e6ced62e5f50ff0909b0a1bcc2e3", "owner_approved_baseline", sha256_bytes(pres_raw))

        hist_manifests = []
        for line in pres_raw.decode().splitlines():
            if not line.strip():
                continue
            dig, rel = line.split("  ", 1)
            add_rec("preserve_entry", rel, dig, "37ccbc10:docs/q02-macos-harness-r2/preserve.sha256", sha256_file(REPO / rel))
            if rel.endswith(".sha256") and not rel.endswith("candidate.sha256"):
                hist_manifests.append(rel)

        q02_cand_count = 0
        for line in (REPO / "docs/q02-macos-review/candidate.sha256").read_text().splitlines():
            if not line.strip():
                continue
            dig, rel = line.split("  ", 1)
            obs = sha256_bytes(subprocess.check_output(["git", "show", f"ecfc0e5004d780156f4c25be1798c59a1641cd08:{rel}"], cwd=REPO))
            add_rec("q02_review_candidate_ecfc0e5", rel, dig, "docs/q02-macos-review/candidate.sha256", obs)
            q02_cand_count += 1

        hist_entry_count = 0
        for mf_rel in hist_manifests:
            mf_path = REPO / mf_rel
            mf_dir = mf_path.parent
            for line in mf_path.read_text().splitlines():
                if not line.strip():
                    continue
                dig, rel = line.split("  ", 1)
                target = mf_dir / rel
                mapped = False
                if not target.exists() and mf_rel == "docs/evidence/i2-remediation-001/original-focused/manifest.sha256" and rel == "focused_review_test.go":
                    target = mf_dir / "focused_review_test.go.txt"
                    mapped = True
                if not target.exists():
                    alt = REPO / rel
                    if alt.exists():
                        target = alt
                obs = sha256_file(target) if target.exists() else "MISSING"
                add_rec("historical_manifest_entry" + ("_mapped" if mapped else ""), f"{mf_rel}::{rel}", dig, mf_rel, obs)
                hist_entry_count += 1

        src_count = 0
        for line in (R13 / "source.sha256").read_text().splitlines():
            if not line.strip():
                continue
            dig, rel = line.split("  ", 1)
            obs = sha256_bytes(subprocess.check_output(["git", "show", f"ecfc0e5004d780156f4c25be1798c59a1641cd08:{rel}"], cwd=REPO))
            add_rec("source_pin_ecfc0e5", rel, dig, "docs/q03-harness-r13/source.sha256", obs)
            src_count += 1

        cand_count = 0
        for line in (R13 / "candidate.sha256").read_text().splitlines():
            if not line.strip():
                continue
            dig, rel = line.split("  ", 1)
            obs = sha256_bytes(subprocess.check_output(["git", "show", f"37ccbc10780270beb38ca3d45d57a69fd0fbe2d4:{rel}"], cwd=REPO))
            add_rec("admin_pin_37ccbc10", rel, dig, "docs/q03-harness-r13/candidate.sha256", obs)
            cand_count += 1

        mismatches = [r for r in records if not r["match"]]
        (R13 / "historical-comparisons.json").write_text(json.dumps({
            "generated_utc": now_utc(),
            "total_comparisons": len(records),
            "matches": len(records) - len(mismatches),
            "mismatches": len(mismatches),
            "counts": {
                "historical_manifests": len(hist_manifests),
                "historical_manifest_entries": hist_entry_count,
                "q02_review_candidate_ecfc0e5": q02_cand_count,
                "source_pins": src_count,
                "admin_pins": cand_count,
            },
            "mismatch_details": mismatches,
            "comparisons": records,
        }, indent=2) + "\n")
        fv_results["FV-05_historical_preservation"] = {
            "ok": len(mismatches) == 0,
            "total": len(records),
            "mismatches": len(mismatches),
        }
        if mismatches:
            verdict = "FAIL"
            stop_reason = f"FV-05 historical mismatches: {len(mismatches)}"

    (R13 / "formal-summary.json").write_text(json.dumps({
        "completed_utc": now_utc(),
        "verdict": verdict,
        "stop_reason": stop_reason,
        "frozen_source_count": len(freeze_rec["frozen_sources"]),
        "checks": fv_results,
    }, indent=2) + "\n")

    for rel, want in freeze_rec["frozen_sources"].items():
        got = sha256_file(R13 / rel)
        assert got == want, f"Frozen source drift on {rel}: {got} != {want}"

    assert not list(R13.rglob("__pycache__")), "unexpected __pycache__ after verification"
    assert subprocess.check_output(["git", "diff", "--stat"], cwd=REPO, text=True) == ""
    assert subprocess.check_output(["git", "diff", "--cached", "--stat"], cwd=REPO, text=True) == ""

    all_files = sorted(p for p in R13.rglob("*") if p.is_file() and p.name != "frozen.sha256")
    mf = R13 / "frozen.sha256"
    mf.write_text("\n".join(f"{sha256_file(p)}  {p.relative_to(R13)}" for p in all_files) + "\n")
    mf_sha = sha256_file(mf)

    chk = subprocess.run(["shasum", "-a", "256", "-c", "frozen.sha256"], cwd=R13, capture_output=True, text=True)
    assert chk.returncode == 0, chk.stderr

    POST_SEAL.write_text(
        f"POST_SEAL_UTC: {now_utc()}\n"
        f"PACKAGE: docs/q03-harness-r13/\n"
        f"FORMAL_VERDICT: {verdict}\n"
        f"ENTRIES: {len(all_files)}\n"
        f"FROZEN_MANIFEST_SHA256: {mf_sha}\n"
        f"FROZEN_SOURCES_VERIFIED: {len(freeze_rec['frozen_sources'])}/{len(freeze_rec['frozen_sources'])}\n"
        f"GIT_HEAD: 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4\n"
        f"TRACKED_TREE_CLEAN: True\n"
        f"SHASUM_CHECK_EXIT: {chk.returncode}\n"
        f"SHASUM_CHECK_OUTPUT:\n{chk.stdout}"
    )
    post_sha = sha256_file(POST_SEAL)

    print(f"R13_FORMAL_VERDICT={verdict}")
    print(f"R13_FROZEN_SOURCES={len(freeze_rec['frozen_sources'])}")
    print(f"R13_ENTRIES={len(all_files)}")
    print(f"R13_MANIFEST_SHA256={mf_sha}")
    print(f"R13_POST_SEAL_SHA256={post_sha}")
    print(f"FV_SUMMARY={json.dumps(fv_results)}")
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
