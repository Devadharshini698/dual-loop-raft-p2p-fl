"""Record development acceptance only after both regressions and the matched pair."""
import re
import sys

from .revision import DEST, INDEX, OLD, check, load, save, sha, verify


def qualify(session):
    check()
    verify()
    path=INDEX/(session+".txt")
    raw=path.read_bytes()
    text=raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf8")
    counts=re.findall(r"(?m)^(\d+) passed in ",text)
    if len(counts)!=2 or len(set(counts))!=1 or int(counts[0])<424:
        raise ValueError("Both full regression summaries required")
    roots=set(re.findall(r"development-[0-9a-f]{32}",text))
    if len(roots)!=1 or "Development checks passed" not in text:
        raise ValueError("Missing paired development results")
    dev=DEST/OLD.parent/roots.pop()
    reference=load(OLD/"42-smoke-N0"/"verification.json")
    reports={}
    for key in ("dev-42-smoke-N0","dev-42-C9-N2"):
        folder=dev/key
        trial=load(folder/"result.json")
        report=load(folder/"verification.json")
        if trial["state"]!="verified" or trial["verification_sha256"]!=sha(folder/"verification.json"):
            raise ValueError("Missing verification")
        if report["members"]!=reference["members"] or any(
                a["aggregate"]!=b["aggregate"] for a,b in zip(report["trajectory"]["rounds"],
                                                              reference["trajectory"]["rounds"],strict=True)):
            raise ValueError("Trajectory differs from v1")
        if any(sha(DEST/p)!=v for p,v in report["raw_hashes"].items()):
            raise ValueError("Trial evidence drift")
        reports[key]=trial["verification_sha256"]
    save(DEST/OLD/"qualified.json",dict(manifest=sha(DEST/OLD/"manifest.json"),development="passed",
         counts=counts,session=session,folder=dev.name,reports=reports))
    print("V2.1 development qualified. Zero formal launches.")


if __name__=="__main__":
    qualify(sys.argv[1])
