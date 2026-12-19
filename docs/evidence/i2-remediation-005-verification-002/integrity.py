import hashlib, os, re, subprocess
from pathlib import Path

V = Path(__file__).resolve().parent
ROOT = V.parents[2]


def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check_manifest(mp: Path, root: Path, txt_map: bool = False) -> int:
    cnt = 0
    for line in mp.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        exp, rel = re.split(r"\s+", line, maxsplit=1)
        target = root / rel
        if not target.exists() and txt_map and rel == "focused_review_test.go":
            target = root / "focused_review_test.go.txt"
        if not target.exists():
            raise RuntimeError(f"missing manifest target {mp}: {target}")
        got = sha256_file(target)
        if got != exp:
            raise RuntimeError(f"manifest hash mismatch {mp} -> {target}: {got} != {exp}")
        cnt += 1
    return cnt


def main():
    os.chdir(ROOT)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    parent = subprocess.check_output(["git", "rev-parse", "HEAD^"], text=True).strip()
    branch = subprocess.check_output(["git", "rev-parse", "--abbrev-ref", "HEAD"], text=True).strip()
    assert branch == "feat/i2-persistent-control-plane", branch
    assert head == "381993d0f6e026738cec5c05a833669e838a8751", head
    assert parent == "5102d99b7a88d806c5bd24af25f88aacdfae3c22", parent

    modified = sorted(subprocess.check_output(["git", "diff", "--name-only", "HEAD"], text=True).splitlines())
    expected_mod = ["internal/storage/ownership.go", "internal/storage/ownership_test.go"]
    assert modified == expected_mod, f"unexpected modified files: {modified}"
    staged = subprocess.check_output(["git", "diff", "--cached", "--name-only"], text=True).splitlines()
    assert not staged, f"unexpected staged files: {staged}"

    diff_sha = hashlib.sha256(subprocess.check_output(["git", "diff", "--binary", "HEAD"])).hexdigest()
    assert diff_sha == sha256_file(V / "candidate.diff"), "working tree diff != frozen candidate.diff"

    # Confirm no Setsid/Setpgid in internal/ so all test subprocesses stay in runner pgid
    for gof in sorted((ROOT / "internal").rglob("*.go")):
        txt = gof.read_text()
        assert "Setsid" not in txt and "Setpgid" not in txt, f"unexpected session/pgid detachment in {gof}"

    print(f"branch={branch}")
    print(f"head={head}")
    print(f"parent={parent}")
    print(f"candidate_diff_sha256={diff_sha}")
    print(f"assignment_sha256={sha256_file(ROOT / 'docs/i2-remediation-005-assignment.md')}")
    print("internal_setsid_setpgid=NONE")

    frozen_cnt = check_manifest(V / "frozen.sha256", V)
    print(f"frozen_entries={frozen_cnt}")

    src_cnt = check_manifest(V / "source.sha256", ROOT)
    print(f"source_entries={src_cnt}")

    # Verify all 21 historical manifests (including Verification 001) + 5 historical frozen manifests
    v1_mp = ROOT / "docs/evidence/i2-remediation-005-verification-001/manifest.sha256"
    assert sha256_file(v1_mp) == "205843023527439a86479bdec4e74c9eba56cbf3111e15ac667c6096e7375588"
    v1_fp = ROOT / "docs/evidence/i2-remediation-005-verification-001/frozen.sha256"
    assert sha256_file(v1_fp) == "89b2cee06f17747aec5304587cd4cd8b0b4b1a029759a4981deff235e4390a91"

    hist_manifests = 0
    hist_entries = 0
    for mp in sorted((ROOT / "docs").rglob("manifest.sha256")):
        if mp.parent == V:
            continue
        hist_manifests += 1
        hist_entries += check_manifest(mp, mp.parent, txt_map=("i2-remediation-001/original-focused" in str(mp)))
    print(f"historical_manifests={hist_manifests} entries={hist_entries}")

    hist_frozen = 0
    hist_frozen_entries = 0
    for fp in sorted((ROOT / "docs").rglob("frozen.sha256")):
        if fp.parent == V:
            continue
        hist_frozen += 1
        hist_frozen_entries += check_manifest(fp, fp.parent)
    print(f"historical_frozen={hist_frozen} entries={hist_frozen_entries}")

    issue1 = {
        "docs/investigations/issue-1/independent-local-pipe.json": "d572ae946ebb60008a89ba1247ef22affc68fd27ae9309302251a7013e022338",
        "docs/investigations/issue-1/local-pipe.json": "1600067f2ab55f67900c8e232f2630f1a9cb963bbc03a1275c321f255eeec3d6",
        "docs/investigations/issue-1/local-pipe.py": "7e488a04b07cc18e8c5e17d563775dd42d861e4a2085d15e3ddfe14ff1a7019f",
        "tools/m0probe/reproduce_backpressure.py": "b7ec91a1ad8523c0705155f58febd61d8df40f45f45347ace035cb7d33d3ba10",
    }
    for rel, exp in issue1.items():
        got = sha256_file(ROOT / rel)
        assert got == exp, f"issue-1 mismatch {rel}: {got} != {exp}"
    print("issue1_files=4 OK")

    nested = ROOT / "docs/evidence/i2-remediation-004-verification-001/docs/evidence/i2-remediation-004-verification-001"
    assert nested.is_dir() and not any(nested.iterdir()), "verification-001 empty nested dir altered"
    print("verification_001_empty_dir=OK")


if __name__ == "__main__":
    main()
