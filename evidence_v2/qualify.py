"""Bind two passing regression logs and distinct development evidence to this freeze."""
import json
from pathlib import Path
import re
import sys

from build import check, OLD, NEW, DEST, sha

def load(p):
    return json.loads(p.read_text())


def qualify(session):
    check()
    file=NEW/(session+".txt")
    raw=file.read_bytes()
    text=raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf8")
    counts=re.findall(r"(?m)^(\d+) passed in ",text)
    if len(counts)!=2 or len(set(counts))!=1 or int(counts[0])<424:
        raise ValueError("both full regression summaries required")
    roots=re.findall(r"development-[0-9a-f]{32}",text)
    if len(set(roots))!=1 or "Development checks passed" not in text:
        raise ValueError("missing development session")
    dev=DEST/OLD.parent/roots[0]
    reference=load(OLD/"42-smoke-N0"/"verification.json")
    results={}
    for key in ("dev-42-smoke-N0","dev-42-C9-N2"):
        trial=dev/key
        rec=load(trial/"result.json")
        report=load(trial/"verification.json")
        if rec["state"]!="verified" or rec["verification_sha256"]!=sha(trial/"verification.json"):
            raise ValueError("development verification missing")
        if report["members"]!=reference["members"] or any(
                a["aggregate"]!=b["aggregate"] for a,b in zip(report["trajectory"]["rounds"],
                                                              reference["trajectory"]["rounds"],strict=True)):
            raise ValueError("development trajectory differs from v1")
        results[key]=rec["verification_sha256"]
    with (DEST/OLD/"qualified.json").open("x") as out:
        json.dump(dict(manifest=sha(DEST/OLD/"manifest.json"),development="passed",counts=counts,
                       session=session,folder=dev.name,reports=results),out,indent=2)
    print("Development qualified. No formal trials launched.")


if __name__=="__main__":
    qualify(sys.argv[1])
