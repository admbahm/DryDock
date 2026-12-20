# Gate C1-A3 Reconciliation Administrative Evidence Supplement (`REC-01`)

- **Supplement Package:** `docs/q03-gate-c1a3-reconciliation-supplement/`
- **Preserved Original Packages (verified byte-for-byte unchanged):**
  - `docs/q03-gate-c1a3/frozen.sha256`: `4eb9e7b88c9fde58ecf4f2ea0fd798f23928920734e62be5ec0c4c5d6f123316`
  - `docs/q03-gate-c1a3-reconciliation/frozen.sha256`: `e88088df5011a4d8227086920c25dd131eace1f8cf8fc4a6f64c123b3d14f22e`
- **Previous Extraction Omission (`REC-01`):** The original reconciliation extractor queried `tool_calls[].arguments` instead of `tool_calls[].args`, leaving `arguments: null` in the original recovered JSON files. This supplement recovers exact `tool_calls[].args.CommandLine` selected explicitly by `name == 'run_command'` for all four unsuccessful invocations and their corresponding subsequent invocations.
- **Static AST Parse Confirmation (no recovered commands executed):**
  - `inv1_unit_test_fail`: fail L1448/L1449 (exit `1`, cmd SHA-256 `5d581a810076129a7cc8ef062439f6af08c181917b3e60acbdd36af5a6d14ae6`), next L1452/L1453 (exit `0`, cmd SHA-256 `5d581a810076129a7cc8ef062439f6af08c181917b3e60acbdd36af5a6d14ae6`)
  - `inv2_phase_a_hist_fail`: fail L1459/L1462 (exit `1`, cmd SHA-256 `77c6c2f0a98357414cf67f396af0d2110622df2403e0f044725dcf10942797a2`), next L1463/L1464 (exit `0`, cmd SHA-256 `a4e14df6a256281e4f7040c6701e1fc76ddc5465314a5441008c7fe1911cf6c4`)
  - `inv3_phase_c_syntax_fail`: fail L1469/L1472 (exit `1`, cmd SHA-256 `aec455a8218c7815c6ee84303db24da66de3ea541dbb9e80e170b6f7a6d9e330`), next L1473/L1474 (exit `0`, cmd SHA-256 `132e76750a3d8931d6fa4fb237c5ef73daa6c62747d5659dac383ae066bf82d5`)
    - Static `ast.parse` failed cmd: `{'extracted': True, 'syntax_valid': False, 'error_type': 'SyntaxError', 'lineno': 240, 'offset': 48, 'msg': 'unexpected character after line continuation character', 'text': '    print(f"EXECUTABLE_SHA256={build_prov.get(\\"executable_sha256\\")}")\n'}`
    - Static `ast.parse` subsequent cmd: `{'extracted': True, 'syntax_valid': True, 'error': None}`
  - `inv4_seal_syntax_fail`: fail L1483/L1486 (exit `1`, cmd SHA-256 `4d655c032ecc736b9a4c889744cdb6f24d6944b37cf0f8b4788637573f8769de`), next L1487/L1488 (exit `0`, cmd SHA-256 `573f1fa67f23a5283d69f47d2393a8dfeb1a853be16a364bed4c6f2950c04b76`)
    - Static `ast.parse` failed cmd: `{'extracted': True, 'syntax_valid': False, 'error_type': 'SyntaxError', 'lineno': 64, 'offset': 51, 'msg': 'unexpected character after line continuation character', 'text': 'print(f"FIXTURE_SIZES_SHA256={sha256_file(C1A3 / \\"measurement/fixture-sizes.json\\")}")\n'}`
    - Static `ast.parse` subsequent cmd: `{'extracted': True, 'syntax_valid': True, 'error': None}`
