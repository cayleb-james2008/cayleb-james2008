#!/usr/bin/env python3
"""copy_guard.py: CI fails if the profile README is rewritten or banned content returns.

The README is frozen by hash. Only Cayleb changes it, and updates EXPECTED_SHA256 when he does.
    python3 scripts/copy_guard.py              run the checks
    python3 scripts/copy_guard.py --print-hash print the README hash
"""
import hashlib
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
EXPECTED_SHA256 = "76c4f6cf85ee6ddb1810e3e2b7f715e37cde50d28a20b8d9c3cd1e3b98db08d6"
# Written with character classes so the names are not plain text in this file.
BANNED = re.compile(
    r"\b(Op[e]n-?B[e]ll|Op[e]n-?K[a]l|K[a]lshi|Op[e]n-?R[o]|prediction[ -]market|trading (bot|terminal|research))\b", re.I
)
COUNTS = re.compile(r"\bv\d+\.\d+\.\d+\b|\b\d[\d,]*\+?\s+(verified\s+)?(tests|checks|commits|contributions)\b", re.I)

readme = (ROOT / "README.md").read_text(encoding="utf-8")
digest = hashlib.sha256(readme.encode("utf-8")).hexdigest()
if "--print-hash" in sys.argv:
    print(digest)
    sys.exit(0)

fail = []
if digest != EXPECTED_SHA256:
    fail.append(f"README.md changed (sha256 {digest}). Only Cayleb changes it.")
for pattern, what in ((BANNED, "banned name or topic"), (COUNTS, "version pin or count")):
    m = pattern.search(readme)
    if m:
        fail.append(f'README.md: {what} "{m.group(0)}" is not allowed.')
if len(readme.splitlines()) > 12:
    fail.append("README.md must stay minimal (12 lines or fewer).")
if "|" in readme.replace("·", ""):
    fail.append("README.md must not contain tables.")
if (ROOT / ".github/workflows/banner.yml").exists() and "schedule:" in (ROOT / ".github/workflows/banner.yml").read_text():
    fail.append("banner.yml must not run on a schedule (it committed to main daily).")

if fail:
    print("copy_guard FAILED:\n- " + "\n- ".join(fail))
    sys.exit(1)
print("copy_guard ok")
