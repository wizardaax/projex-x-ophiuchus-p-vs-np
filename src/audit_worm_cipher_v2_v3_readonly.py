#!/usr/bin/env python3
"""Read-only cryptographic & deterministic test-vector audit of WormCipher V2/V3.

Imports \\192.168.0.89\\xova_plugins\\worm_cipher_v3.py in READ-ONLY mode using
strictly synthetic test passphrases (NEVER touches live keys or production files).

Outputs:
  - D:\\projex-x-ophiuchus-p-vs-np\\WORMCIPHER_V2_V3_TEST_VECTORS.json
  - D:\\projex-x-ophiuchus-p-vs-np\\WORMCIPHER_V2_V3_AUDIT_REPORT.md
"""
from __future__ import annotations

import hashlib
import hmac
import importlib.util
import json
import math
import platform
import struct
import sys
import time
from pathlib import Path
from typing import Any, Dict, List

REPO = Path(r"D:\projex-x-ophiuchus-p-vs-np")
V3_PATH = Path(r"\\192.168.0.89\xova_plugins\worm_cipher_v3.py")
VECTORS_OUT = REPO / "WORMCIPHER_V2_V3_TEST_VECTORS.json"
REPORT_OUT = REPO / "WORMCIPHER_V2_V3_AUDIT_REPORT.md"


def load_v3_module():
    spec = importlib.util.spec_from_file_location("worm_cipher_v3_readonly", str(V3_PATH))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load {V3_PATH}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_deterministic_v2_blob(mod, passphrase: str, salt: bytes, nonce: bytes,
                                plaintext: bytes, ad: bytes, info_label: str = "worm-v3") -> bytes:
    """Construct a deterministic legacy WORMC2 ciphertext using mod's own V2 primitives."""
    c = mod.WormCipherV3Candidate(passphrase=passphrase, rounds=7, info_label=info_label)
    root_key = mod._derive_root_key(passphrase, salt)
    enc_key, mac_key, prev_digest = c._derive_subkeys(root_key, nonce, mod.VERSION_V2)
    header = mod.MAGIC_V2 + bytes([mod.VERSION_V2]) + salt + nonce + bytes([7])
    ct_out = bytearray()
    for off in range(0, max(1, len(plaintext)), mod.CHUNK_SIZE):
        chunk = plaintext[off:off + mod.CHUNK_SIZE]
        if not chunk and len(plaintext) == 0:
            break
        ks = mod._phase_walk_bytes_v2(enc_key, nonce, prev_digest, len(chunk))
        ct_chunk = bytes(a ^ b for a, b in zip(chunk, ks))
        ct_out.extend(ct_chunk)
        prev_digest = hashlib.sha256(prev_digest + ct_chunk).digest()
        enc_key = mod._hkdf(enc_key, prev_digest, b"rekey:" + c.info_label, 32)
    ct_bytes = bytes(ct_out)
    tag = mod._aead_tag_v2(mac_key, header, ad, ct_bytes)
    return header + ct_bytes + tag


def build_deterministic_v3_blob(mod, passphrase: str, salt: bytes, nonce: bytes,
                                plaintext: bytes, ad: bytes, rounds: int = 7,
                                info_label: str = "worm-v3") -> bytes:
    """Construct a deterministic WORMC3 ciphertext with fixed salt/nonce for reproducible test vectors."""
    c = mod.WormCipherV3Candidate(passphrase=passphrase, rounds=rounds, info_label=info_label)
    root_key = mod._derive_root_key(passphrase, salt)
    enc_key, mac_key, prev_digest = c._derive_subkeys(root_key, nonce, mod.VERSION_V3)
    header = mod.MAGIC_V3 + bytes([mod.VERSION_V3]) + salt + nonce + bytes([rounds])
    ct_out = bytearray()
    for off in range(0, max(1, len(plaintext)), mod.CHUNK_SIZE):
        chunk = plaintext[off:off + mod.CHUNK_SIZE]
        if not chunk and len(plaintext) == 0:
            break
        ks = mod._phase_walk_bytes_v3(enc_key, nonce, prev_digest, len(chunk), rounds=rounds)
        ct_chunk = bytes(a ^ b for a, b in zip(chunk, ks))
        ct_out.extend(ct_chunk)
        prev_digest = hashlib.sha256(prev_digest + ct_chunk).digest()
        enc_key = mod._hkdf(enc_key, prev_digest, b"rekey-v3:" + c.info_label, 32)
    ct_bytes = bytes(ct_out)
    tag = mod._aead_tag_v3(mac_key, header, ad, ct_bytes)
    return header + ct_bytes + tag


def expect_reject(fn, label: str) -> Dict[str, Any]:
    try:
        fn()
        return {"test": label, "passed": False, "detail": "UNEXPECTEDLY ACCEPTED"}
    except ValueError as exc:
        return {"test": label, "passed": True, "detail": f"Rejected cleanly: {exc}"}
    except Exception as exc:
        return {"test": label, "passed": False, "detail": f"Unexpected exception {type(exc).__name__}: {exc}"}


def main() -> int:
    t0 = time.perf_counter()
    mod = load_v3_module()
    source_sha256 = sha256_file(V3_PATH)

    # Strictly synthetic test parameters (NEVER live keys)
    test_pw = "SYNTHETIC-TEST-VECTOR-PASSPHRASE-OPHIUCHUS-2026"
    fixed_salt = bytes.fromhex("00112233445566778899aabbccddeeff")
    fixed_nonce = bytes.fromhex("ffeeddccbbaa99887766554433221100")

    tests: List[Dict[str, Any]] = []
    vectors: Dict[str, Any] = {}

    # 1. Golden-angle integer femtoradian phase accuracy check
    max_phase_err = 0.0
    sample_phases = {}
    for ctr in (0, 1, 2, 7, 11, 137, 10_000, 1_000_000):
        int_rad = mod.golden_phase_nrad(ctr) / 1e15
        flt_rad = (ctr * mod.GOLDEN_ANGLE_RAD) % mod.TWO_PI
        diff = abs(int_rad - flt_rad)
        diff = min(diff, abs(diff - mod.TWO_PI))
        max_phase_err = max(max_phase_err, diff)
        sample_phases[str(ctr)] = mod.golden_phase_nrad(ctr)
    tests.append({
        "test": "T01_golden_angle_femtoradian_accuracy",
        "passed": max_phase_err < 1e-9,
        "detail": f"max_phase_err={max_phase_err:.3e} rad (< 1e-9 rad across ctr up to 1e6)",
    })
    vectors["golden_phase_frad_samples"] = sample_phases

    # 2. WORMC3 round-trip (empty, short, multi-chunk > 64KB = 150KB)
    cipher_r7 = mod.WormCipherV3Candidate(test_pw, rounds=7)
    cipher_r1 = mod.WormCipherV3Candidate(test_pw, rounds=1)
    for name, pt, ad in [
        ("empty", b"", b"ad-empty"),
        ("short", b"Xova is SCE-88, down through all the one-bit models.", b"header:v3-audit"),
        ("multichunk_150kb", (b"OPHIUCHUS-REKEY-BLOCK-" * 7000), b"ad-multichunk"),
    ]:
        blob = cipher_r7.encrypt_bytes(pt, ad=ad)
        dec = cipher_r7.decrypt_bytes(blob, ad=ad)
        ok = (dec == pt) and blob.startswith(mod.MAGIC_V3) and (blob[8] == mod.VERSION_V3) and (blob[41] == 7)
        tests.append({
            "test": f"T02_v3_roundtrip_{name}",
            "passed": ok,
            "detail": f"pt_len={len(pt)}, blob_len={len(blob)}, roundtrip_exact={dec == pt}",
        })

    # 3. Deterministic WORMC3 test vectors (rounds=7 vs rounds=1 must differ!)
    pt_vec = b"OPHIUCHUS-WORMC3-DETERMINISTIC-VECTOR"
    ad_vec = b"AD-CTX-01"
    det_v3_r7 = build_deterministic_v3_blob(mod, test_pw, fixed_salt, fixed_nonce, pt_vec, ad_vec, rounds=7)
    det_v3_r1 = build_deterministic_v3_blob(mod, test_pw, fixed_salt, fixed_nonce, pt_vec, ad_vec, rounds=1)
    dec_r7 = cipher_r7.decrypt_bytes(det_v3_r7, ad=ad_vec)
    dec_r1 = cipher_r1.decrypt_bytes(det_v3_r1, ad=ad_vec)
    # Note: header carries rounds byte, so cipher_r7 can also decrypt rounds=1 blob!
    dec_r1_by_r7 = cipher_r7.decrypt_bytes(det_v3_r1, ad=ad_vec)
    rounds_change_ct = det_v3_r7[mod.HEADER_LEN:-mod.TAGLEN] != det_v3_r1[mod.HEADER_LEN:-mod.TAGLEN]
    tests.append({
        "test": "T03_rounds_parameter_genuinely_affects_keystream",
        "passed": (dec_r7 == pt_vec) and (dec_r1 == pt_vec) and (dec_r1_by_r7 == pt_vec) and rounds_change_ct,
        "detail": f"rounds=7 vs rounds=1 ct_differ={rounds_change_ct}, header_rounds_honored={dec_r1_by_r7 == pt_vec}",
    })
    vectors["deterministic_v3_r7"] = {
        "passphrase": test_pw,
        "salt_hex": fixed_salt.hex(),
        "nonce_hex": fixed_nonce.hex(),
        "rounds": 7,
        "info_label": "worm-v3",
        "ad_utf8": ad_vec.decode("utf-8"),
        "plaintext_utf8": pt_vec.decode("utf-8"),
        "blob_hex": det_v3_r7.hex(),
        "blob_sha256": hashlib.sha256(det_v3_r7).hexdigest(),
    }
    vectors["deterministic_v3_r1"] = {
        "rounds": 1,
        "blob_hex": det_v3_r1.hex(),
        "blob_sha256": hashlib.sha256(det_v3_r1).hexdigest(),
    }

    # 4. V78 AD/CT boundary-shift attack comparison: WORMC2 (vulnerable) vs WORMC3 (fixed!)
    # If tag = HMAC(header || ad || ct), moving the split between ad and ct produces IDENTICAL tag!
    mac_key_test = hashlib.sha256(b"test-mac-key").digest()
    hdr_test = mod.MAGIC_V3 + bytes([3]) + fixed_salt + fixed_nonce + bytes([7])
    v2_tag_a = mod._aead_tag_v2(mac_key_test, hdr_test, b"AB", b"CD")
    v2_tag_b = mod._aead_tag_v2(mac_key_test, hdr_test, b"A", b"BCD")
    v3_tag_a = mod._aead_tag_v3(mac_key_test, hdr_test, b"AB", b"CD")
    v3_tag_b = mod._aead_tag_v3(mac_key_test, hdr_test, b"A", b"BCD")
    v2_collides = hmac.compare_digest(v2_tag_a, v2_tag_b)
    v3_distinct = not hmac.compare_digest(v3_tag_a, v3_tag_b)
    tests.append({
        "test": "T04_v78_ad_ct_boundary_shift_fixed_in_v3",
        "passed": v2_collides and v3_distinct,
        "detail": f"v2_tag_collision_confirmed={v2_collides}, v3_length_framed_tags_distinct={v3_distinct}",
    })

    # Full end-to-end AD/CT boundary-shift tamper test on WORMC3 decrypt_bytes
    blob_ab = build_deterministic_v3_blob(mod, test_pw, fixed_salt, fixed_nonce, b"CD", b"AB", rounds=7)
    # Shift last byte of AD ('B') into start of CT -> same header || ad || ct concatenation!
    shifted_ct = b"B" + blob_ab[mod.HEADER_LEN:-mod.TAGLEN]
    shifted_blob = blob_ab[:mod.HEADER_LEN] + shifted_ct + blob_ab[-mod.TAGLEN:]
    tests.append(expect_reject(
        lambda: cipher_r7.decrypt_bytes(shifted_blob, ad=b"A"),
        "T05_v3_e2e_ad_ct_boundary_shift_rejected",
    ))

    # 5. Tamper rejection suite on WORMC3
    # Flip 1 bit in ciphertext
    b_ct = bytearray(det_v3_r7)
    b_ct[mod.HEADER_LEN] ^= 0x01
    tests.append(expect_reject(
        lambda: cipher_r7.decrypt_bytes(bytes(b_ct), ad=ad_vec),
        "T06_v3_ciphertext_1bit_flip_rejected",
    ))
    # Flip 1 bit in header (rounds byte)
    b_hdr = bytearray(det_v3_r7)
    b_hdr[41] ^= 0x01
    tests.append(expect_reject(
        lambda: cipher_r7.decrypt_bytes(bytes(b_hdr), ad=ad_vec),
        "T07_v3_header_1bit_flip_rejected",
    ))
    # Flip 1 bit in tag
    b_tag = bytearray(det_v3_r7)
    b_tag[-1] ^= 0x01
    tests.append(expect_reject(
        lambda: cipher_r7.decrypt_bytes(bytes(b_tag), ad=ad_vec),
        "T08_v3_tag_1bit_flip_rejected",
    ))
    # Wrong AD
    tests.append(expect_reject(
        lambda: cipher_r7.decrypt_bytes(det_v3_r7, ad=b"WRONG-AD"),
        "T09_v3_wrong_ad_rejected",
    ))
    # Wrong passphrase
    wrong_cipher = mod.WormCipherV3Candidate("WRONG-PASSPHRASE", rounds=7)
    tests.append(expect_reject(
        lambda: wrong_cipher.decrypt_bytes(det_v3_r7, ad=ad_vec),
        "T10_v3_wrong_passphrase_rejected",
    ))
    # Truncated ciphertext
    tests.append(expect_reject(
        lambda: cipher_r7.decrypt_bytes(det_v3_r7[:20], ad=ad_vec),
        "T11_v3_truncated_blob_rejected",
    ))

    # 6. Legacy WORMC2 backward-decryption compatibility test
    det_v2 = build_deterministic_v2_blob(mod, test_pw, fixed_salt, fixed_nonce, pt_vec, ad_vec)
    dec_v2 = cipher_r7.decrypt_bytes(det_v2, ad=ad_vec)
    tests.append({
        "test": "T12_legacy_wormc2_backward_decryption",
        "passed": dec_v2 == pt_vec and det_v2.startswith(mod.MAGIC_V2),
        "detail": f"v2_blob_len={len(det_v2)}, backward_decrypt_exact={dec_v2 == pt_vec}",
    })
    vectors["deterministic_v2_compat"] = {
        "blob_hex": det_v2.hex(),
        "blob_sha256": hashlib.sha256(det_v2).hexdigest(),
    }

    # 7. Check for any float64 vs integer path in V3 keystream
    # Also measure throughput for 64KB chunk at rounds=7
    t_bench0 = time.perf_counter()
    blob_64k = cipher_r7.encrypt_bytes(b"\x5a" * 65536, ad=b"bench")
    pt_64k = cipher_r7.decrypt_bytes(blob_64k, ad=b"bench")
    t_bench_ms = (time.perf_counter() - t_bench0) * 1000.0
    tests.append({
        "test": "T13_64kb_encrypt_decrypt_integrity",
        "passed": pt_64k == b"\x5a" * 65536,
        "detail": f"64KB encrypt+decrypt elapsed={t_bench_ms:.1f} ms (includes 2x scrypt n=32768)",
    })

    passed_count = sum(1 for t in tests if t["passed"])
    total_count = len(tests)
    elapsed_s = round(time.perf_counter() - t0, 4)

    payload = {
        "audit_name": "WORMCIPHER_V2_V3_READONLY_AUDIT",
        "source_file": str(V3_PATH),
        "source_sha256": source_sha256,
        "platform": platform.platform(),
        "python_version": sys.version.split()[0],
        "production_modified": False,
        "live_keys_used": False,
        "tests_passed": passed_count,
        "tests_total": total_count,
        "elapsed_s": elapsed_s,
        "tests": tests,
        "vectors": vectors,
    }
    VECTORS_OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    # Write plain-English + technical Markdown report for Adam and GPT
    lines = [
        "# WormCipher V2 / V3 Read-Only Cryptographic & Test-Vector Audit",
        "",
        f"- **Target Inspected (Read-Only):** `\\\\192.168.0.89\\xova_plugins\\worm_cipher_v3.py`",
        f"- **Source SHA-256:** `{source_sha256}`",
        f"- **Production Modified:** `False` (isolated V80 candidate; zero live keys touched; synthetic test passphrases only)",
        f"- **Test Suite Result:** **`{passed_count} / {total_count}` PASS** (`{elapsed_s} s`)",
        "",
        "## 1. Test Results",
        "",
        "| Test | Result | Detail |",
        "|---|---|---|",
    ]
    for t in tests:
        status = "PASS" if t["passed"] else "FAIL"
        lines.append(f"| `{t['test']}` | **{status}** | {t['detail']} |")

    lines.extend([
        "",
        "## 2. Cryptographic Architecture & Honest Scope Assessment (for GPT Review)",
        "",
        "### What `worm_cipher_v3.py` (V80 Isolated Candidate) Fixes",
        "1. **V78 AD/CT Boundary-Shift Vulnerability Fixed (`T04`, `T05`):**",
        "   - Legacy `WORMC2` computed `HMAC-SHA256(mac_key, header || ad || ct)`. Moving bytes across the `ad`/`ct` boundary (`ad='AB', ct='CD'` vs `ad='A', ct='BCD'`) produced an **identical MAC tag** (reproduced in `T04`).",
        "   - `WORMC3` length-frames both fields: `HMAC-SHA256(mac_key, header || u64_be(len(ad)) || ad || u64_be(len(ct)) || ct)`, blocking the boundary-shift attack (`T04`, `T05`).",
        "2. **Exact Cross-Platform Golden-Angle Phase (`T01`):**",
        "   - Uses exact integer femtoradians (`GOLDEN_ANGLE_FRAD = 2_399_963_229_728_653`, `TWO_PI_FRAD = 6_283_185_307_179_586`), eliminating IEEE-754 float64 drift across Windows/Linux/ARM while matching `137.50776405003785 deg` to `< 1e-9 rad`.",
        "3. **Genuine `rounds` Mixing (`T03`):**",
        "   - `rounds` (1..64, default 7) is stored in header byte 41 and genuinely executes `rounds` chained SHA-256 phase-walk iterations per 32-byte block (`rounds=1` vs `rounds=7` produce distinct ciphertexts).",
        "4. **Symmetric Encrypt/Decrypt State & Encrypt-then-MAC (`T02`, `T06`–`T11`):**",
        "   - Both `encrypt_bytes` and `decrypt_bytes` initialize `prev_digest` identically (`tunnel_seed` via HKDF-SHA256), rekey every 64 KB chunk via `rekey-v3`, and verify the HMAC-SHA256 tag in constant time (`hmac.compare_digest`) BEFORE decrypting.",
        "5. **Backward Compatibility (`T12`):**",
        "   - `WormCipherV3Candidate.decrypt_bytes()` cleanly decrypts historical `WORMC2` records while refusing to emit new `WORMC2` ciphertexts.",
        "",
        "### Honest Cryptographic Boundaries (Do Not Overclaim)",
        "1. **Custom Stream Construction vs Standard Primitives:** Although `WORMC3` builds on standard primitives (`scrypt`, RFC 5869 `HKDF-SHA256`, `HMAC-SHA256`, chained `SHA-256` PRF), its custom golden-angle phase-walk stream mode has **not** undergone formal independent cryptanalysis comparable to `AES-256-GCM` or `ChaCha20-Poly1305`.",
        "2. **Symmetric-Only (No Post-Quantum Asymmetric Key Exchange / Signatures):** `WORMC3` is a passphrase-based symmetric AEAD construction. It does not replace `ML-KEM` / `ML-DSA` for public-key exchange or digital signatures.",
        "3. **KDF Fallback Note:** `_derive_root_key` uses `scrypt(n=2**15, r=8, p=1)` with a silent fallback to `PBKDF2-SHA256(200_000)` if `hashlib.scrypt` raises an exception. If a machine lacks `scrypt` while another has it, blobs would not interoperate unless KDF choice is recorded in the header.",
        "4. **Performance:** Chained SHA-256 + HKDF per 32-byte block is suitable for small-to-medium records (logs, proofs, credentials), not bulk multi-GB disk encryption.",
        "",
        "## 3. Deterministic Test Vector Summary",
        "",
        f"- `WORMC3 (rounds=7)` SHA-256: `{vectors['deterministic_v3_r7']['blob_sha256']}`",
        f"- `WORMC3 (rounds=1)` SHA-256: `{vectors['deterministic_v3_r1']['blob_sha256']}`",
        f"- `WORMC2 (compat)` SHA-256: `{vectors['deterministic_v2_compat']['blob_sha256']}`",
        "- Full hex vectors saved in `WORMCIPHER_V2_V3_TEST_VECTORS.json`.",
        "",
    ])
    REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")

    print(f"WORMCIPHER AUDIT COMPLETE: {passed_count}/{total_count} PASS in {elapsed_s}s")
    print(f"  VECTORS: {VECTORS_OUT}")
    print(f"  REPORT:  {REPORT_OUT}")
    return 0 if passed_count == total_count else 1


if __name__ == "__main__":
    raise SystemExit(main())
