"""Verify original/SHA256SUMS and exact JSON equality between original/results.json and results/odd_core_rerun.json."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORIG = ROOT / "original"
RERUN = ROOT / "results" / "odd_core_rerun.json"

sums_file = ORIG / "SHA256SUMS"
print("=== original/SHA256SUMS VERIFICATION ===")
all_ok = True
for line in sums_file.read_text(encoding="utf-8").splitlines():
    line = line.strip()
    if not line:
        continue
    expected, name = line.split(None, 1)
    actual = hashlib.sha256((ORIG / name).read_bytes()).hexdigest()
    ok = (actual == expected)
    all_ok = all_ok and ok
    print(f"{name:22s} expected={expected[:16]}... actual={actual[:16]}... MATCH={ok}")

print(f"ALL_SHA256_OK={all_ok}")
if not all_ok:
    raise SystemExit(1)

orig_text = (ORIG / "results.json").read_text(encoding="utf-8").replace("\r\n", "\n").strip()
rerun_text = RERUN.read_text(encoding="utf-8-sig").replace("\r\n", "\n").strip()
orig_json = json.loads(orig_text)
rerun_json = json.loads(rerun_text)
eq_data = (orig_json == rerun_json)
eq_text = (orig_text == rerun_text)
print(f"JSON_DATA_EQUAL={eq_data}")
print(f"NORMALIZED_TEXT_EQUAL={eq_text}")
if not (eq_data and eq_text):
    raise SystemExit(1)
