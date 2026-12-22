# DryDock Q03 capability release R1 · sealed

This sealed snapshot supersedes the draft on this branch. Gate 3C-A R4 was accepted with findings in preparation scope. Capability-only release R1 recorded PASS on one formal static and synthetic pass with 95 methods and 79 preservation identities. There was no live capability attempt. Read c1b-wal-capability-release-r1/README.md, operator.md and REVIEW.md after recovery. The next decision is independent review of the frozen release. No operational authorization is implied.

- Release manifest 2fcc8e32a7b46702a8c79456db9f4c3335f0ecaf2ac9f38ef6bbc1c8460a5af2
- External post-seal d6c92c29edb1c1253ecbcedf88b3912e48324681d9d301d5bd37d32519214d19
- Input freeze e60beadfee3dfddb242517c074ba7c44f8b07f7d2437fbe802183079874f7de1

Review tool provenance and the live-only admission, native clearance, capacity, timing and independent capture requirements before requesting owner disposition. No Gate 3C-B, diagnostic, production or qualification work is authorized.


This encrypted supplement extends docs/handoff-q03-3ca-r1. Recover that checkpoint first. Use the same separately retained recovery key and its documented Swift decryption procedure in this directory, with a fresh private output directory. Verify the public SHA256SUMS first. Check the decrypted ZIP SHA-256 against 90ecd420228e80ef4f8a5f35d9f3ba75e3673c92e93b935f4cc64d0438206edc. Extract privately and run shasum -a 256 -c SHA256SUMS inside the extraction. Never overlay existing evidence.

The 135 records mirror administrative workspace paths for Gate 3C-A R2 through R4, Assessment 001 and the separate capability release. Recreate the clean historical checkout independently at 37ccbc10780270beb38ca3d45d57a69fd0fbe2d4. Never use this branch as the implementation baseline. Preserve the Decision Test and candidate ecfc0e5004d780156f4c25be1798c59a1641cd08. No cache or checkout, live grant, executable or recovery key included.

Q01, Q02 and Gate 3B accepted. Q03 unqualified, I2 unaccepted, M0 unqualified. C1B-01 and C1B-02 open. Independent release review and separate owner approval remain mandatory before any live activity.
