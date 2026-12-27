"""List candidate disclosures in changed publication text without printing secrets."""
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAMES = ("ls-files", "--others", "--exclude-standard", "-z")
other = subprocess.check_output(["git", *NAMES], cwd=ROOT).split(b"\0")
changed = subprocess.check_output(
    ["git", "diff", "--name-only", "-z", "bce5a26076c93eb5b1ab252dd92a69e1ba2597a2"], cwd=ROOT
).split(b"\0")
paths = sorted({Path(x.decode()) for x in other + changed if x})
rules = {
    "personal home path": re.compile(rb"(?:C:[/\\]Users[/\\]|/Users/devad/)", re.I),
    "private key header": re.compile(rb"BEGIN (?:RSA|OPENSSH|EC|PRIVATE) KEY", re.I),
    "GitHub token": re.compile(rb"(?:github_pat_|gh[pousr]_[A-Za-z0-9]{15,})", re.I),
    "obvious secret assignment": re.compile(rb"(?:password|api[_-]?key)\s*[:=]\s*[^\s]{8,}", re.I),
}
hits = []
scanned = 0
for path in paths:
    if path.as_posix() in {"manuscript/audit_archives.py", "manuscript/audit_publication_text.py"}:
        continue  # Scanner patterns are examples, not embedded credentials.
    if path.suffix.lower() in {".zip", ".pdf", ".png", ".jpg", ".jpeg"}:
        continue
    data = (ROOT / path).read_bytes()
    scanned += 1
    for label, pattern in rules.items():
        if pattern.search(data):
            hits.append((path.as_posix(), label))
print(f"Scanned {scanned} changed text-like files; {len(hits)} candidate disclosures")
for path, label in hits:
    print(f"REVIEW {path}: {label}")
