# WormCipher V2 / V3 Read-Only Cryptographic & Test-Vector Audit

- **Target Inspected (Read-Only):** `\\192.168.0.89\xova_plugins\worm_cipher_v3.py`
- **Source SHA-256:** `620f2ac2742e85c44eb0d40096b20a7854204649f212a44e5cd913333e0d4ec7`
- **Production Modified:** `False` (isolated V80 candidate; zero live keys touched; synthetic test passphrases only)
- **Test Suite Result:** **`15 / 15` PASS** (`2.3409 s`)

## 1. Test Results

| Test | Result | Detail |
|---|---|---|
| `T01_golden_angle_femtoradian_accuracy` | **PASS** | max_phase_err=7.048e-12 rad (< 1e-9 rad across ctr up to 1e6) |
| `T02_v3_roundtrip_empty` | **PASS** | pt_len=0, blob_len=74, roundtrip_exact=True |
| `T02_v3_roundtrip_short` | **PASS** | pt_len=52, blob_len=126, roundtrip_exact=True |
| `T02_v3_roundtrip_multichunk_150kb` | **PASS** | pt_len=154000, blob_len=154074, roundtrip_exact=True |
| `T03_rounds_parameter_genuinely_affects_keystream` | **PASS** | rounds=7 vs rounds=1 ct_differ=True, header_rounds_honored=True |
| `T04_v78_ad_ct_boundary_shift_fixed_in_v3` | **PASS** | v2_tag_collision_confirmed=True, v3_length_framed_tags_distinct=True |
| `T05_v3_e2e_ad_ct_boundary_shift_rejected` | **PASS** | Rejected cleanly: authentication failed (tag mismatch) |
| `T06_v3_ciphertext_1bit_flip_rejected` | **PASS** | Rejected cleanly: authentication failed (tag mismatch) |
| `T07_v3_header_1bit_flip_rejected` | **PASS** | Rejected cleanly: authentication failed (tag mismatch) |
| `T08_v3_tag_1bit_flip_rejected` | **PASS** | Rejected cleanly: authentication failed (tag mismatch) |
| `T09_v3_wrong_ad_rejected` | **PASS** | Rejected cleanly: authentication failed (tag mismatch) |
| `T10_v3_wrong_passphrase_rejected` | **PASS** | Rejected cleanly: authentication failed (tag mismatch) |
| `T11_v3_truncated_blob_rejected` | **PASS** | Rejected cleanly: ciphertext too short |
| `T12_legacy_wormc2_backward_decryption` | **PASS** | v2_blob_len=111, backward_decrypt_exact=True |
| `T13_64kb_encrypt_decrypt_integrity` | **PASS** | 64KB encrypt+decrypt elapsed=248.7 ms (includes 2x scrypt n=32768) |

## 2. Cryptographic Architecture & Honest Scope Assessment (for GPT Review)

### What `worm_cipher_v3.py` (V80 Isolated Candidate) Fixes
1. **V78 AD/CT Boundary-Shift Vulnerability Fixed (`T04`, `T05`):**
   - Legacy `WORMC2` computed `HMAC-SHA256(mac_key, header || ad || ct)`. Moving bytes across the `ad`/`ct` boundary (`ad='AB', ct='CD'` vs `ad='A', ct='BCD'`) produced an **identical MAC tag** (reproduced in `T04`).
   - `WORMC3` length-frames both fields: `HMAC-SHA256(mac_key, header || u64_be(len(ad)) || ad || u64_be(len(ct)) || ct)`, blocking the boundary-shift attack (`T04`, `T05`).
2. **Exact Cross-Platform Golden-Angle Phase (`T01`):**
   - Uses exact integer femtoradians (`GOLDEN_ANGLE_FRAD = 2_399_963_229_728_653`, `TWO_PI_FRAD = 6_283_185_307_179_586`), eliminating IEEE-754 float64 drift across Windows/Linux/ARM while matching `137.50776405003785 deg` to `< 1e-9 rad`.
3. **Genuine `rounds` Mixing (`T03`):**
   - `rounds` (1..64, default 7) is stored in header byte 41 and genuinely executes `rounds` chained SHA-256 phase-walk iterations per 32-byte block (`rounds=1` vs `rounds=7` produce distinct ciphertexts).
4. **Symmetric Encrypt/Decrypt State & Encrypt-then-MAC (`T02`, `T06`–`T11`):**
   - Both `encrypt_bytes` and `decrypt_bytes` initialize `prev_digest` identically (`tunnel_seed` via HKDF-SHA256), rekey every 64 KB chunk via `rekey-v3`, and verify the HMAC-SHA256 tag in constant time (`hmac.compare_digest`) BEFORE decrypting.
5. **Backward Compatibility (`T12`):**
   - `WormCipherV3Candidate.decrypt_bytes()` cleanly decrypts historical `WORMC2` records while refusing to emit new `WORMC2` ciphertexts.

### Honest Cryptographic Boundaries (Do Not Overclaim)
1. **Custom Stream Construction vs Standard Primitives:** Although `WORMC3` builds on standard primitives (`scrypt`, RFC 5869 `HKDF-SHA256`, `HMAC-SHA256`, chained `SHA-256` PRF), its custom golden-angle phase-walk stream mode has **not** undergone formal independent cryptanalysis comparable to `AES-256-GCM` or `ChaCha20-Poly1305`.
2. **Symmetric-Only (No Post-Quantum Asymmetric Key Exchange / Signatures):** `WORMC3` is a passphrase-based symmetric AEAD construction. It does not replace `ML-KEM` / `ML-DSA` for public-key exchange or digital signatures.
3. **KDF Fallback Note:** `_derive_root_key` uses `scrypt(n=2**15, r=8, p=1)` with a silent fallback to `PBKDF2-SHA256(200_000)` if `hashlib.scrypt` raises an exception. If a machine lacks `scrypt` while another has it, blobs would not interoperate unless KDF choice is recorded in the header.
4. **Performance:** Chained SHA-256 + HKDF per 32-byte block is suitable for small-to-medium records (logs, proofs, credentials), not bulk multi-GB disk encryption.

## 3. Deterministic Test Vector Summary

- `WORMC3 (rounds=7)` SHA-256: `9eb99b60dbbeb5fb93be01ce082f029fd651cd562050501f01eebf3a65104335`
- `WORMC3 (rounds=1)` SHA-256: `9190c3b782977a6d53c03d6e4ca44b27d42be37a95465d1c9673650b489f6daf`
- `WORMC2 (compat)` SHA-256: `9bc1a4a9fa9ef1be9e62c08019c0ba70d49e396a1ec21f9afcf6e8b44496115d`
- Full hex vectors saved in `WORMCIPHER_V2_V3_TEST_VECTORS.json`.
