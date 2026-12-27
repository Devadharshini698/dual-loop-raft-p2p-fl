"""Offline disclosure scan for the named sanitized evidence archives."""
import re
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
changed = subprocess.check_output(
    ["git", "diff", "--name-only", "-z", "bce5a26076c93eb5b1ab252dd92a69e1ba2597a2"], cwd=ROOT
).split(b"\0")
untracked = subprocess.check_output(
    ["git", "ls-files", "--others", "--exclude-standard", "-z"], cwd=ROOT
).split(b"\0")
ARCHIVES = sorted({ROOT / Path(x.decode()) for x in changed + untracked if x.endswith(b".zip")})
PATTERNS = [
    re.compile(x, re.I) for x in (
        rb"C:[/\\]Users[/\\]", rb"BEGIN (?:RSA|OPENSSH|EC|PRIVATE) KEY",
        rb"github_pat_[A-Za-z0-9_]{10,}", rb"gh[pousr]_[A-Za-z0-9]{15,}",
        rb"(?:password|api[_-]?key)\s*[:=]\s*[^\s]{8,}",
    )
]
for archive in ARCHIVES:
    hits, members, bytes_read = [], 0, 0
    with zipfile.ZipFile(archive) as z:
        bad_crc = z.testzip()
        for info in z.infolist():
            if info.is_dir():
                continue
            members += 1
            if any(p.search(info.filename.encode()) for p in PATTERNS):
                hits.append((info.filename, "filename"))
            with z.open(info) as f:
                tail = b""
                while chunk := f.read(1024 * 1024):
                    bytes_read += len(chunk)
                    sample = tail + chunk
                    if any(p.search(sample) for p in PATTERNS):
                        hits.append((info.filename, "content"))
                        break
                    tail = sample[-256:]
    print(f"{archive.relative_to(ROOT)}: {members} members, "
          f"{bytes_read} bytes scanned, CRC={'OK' if bad_crc is None else bad_crc}, "
          f"candidate hits={len(hits)}")
    for path, kind in hits[:10]:
        print(f"  REVIEW {kind}: {path}")
