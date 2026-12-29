"""Materialize one isolated v2 tree from the immutable local v1 archive."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

BASE=Path("results/revision11/11_8b")
OLD=BASE/"formal_evaluation"
NEW=BASE/"instrumentation_v2"
DEST=Path("work/ev2")
APP=Path("flowerapp/dual_loop_flower")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inputs():
    files=[*Path("evidence_v2").glob("*.py"),*Path("src").rglob("*.json"),
           Path("flowerapp/LICENSE"),Path("pytest.ini"),Path("pytest_118b.ini"),
           Path("tests/integration/test_evidence_v2.py"),Path("run_evidence_v2.ps1"),
           Path("docs/REVISION_11_8B_PROTOCOL_AMENDMENT_V2.md"),NEW/"schema.json",NEW/"protocol.json"]
    return {f.as_posix():sha(f) for f in files}


def materialize():
    old=json.loads((OLD/"manifest.json").read_text())
    if old["archive"]!=sha(OLD/"source.zip"):
        raise ValueError("wrong v1 snapshot")
    DEST.mkdir()
    with ZipFile(OLD/"source.zip") as z:
        for name,digest in old["files"].items():
            if OLD in Path(name).parents:
                continue
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError(name)
            path=DEST/name
            path.parent.mkdir(parents=True,exist_ok=True)
            data=z.read(name)
            if hashlib.sha256(data).hexdigest()!=digest:
                raise ValueError(name)
            path.write_bytes(data)
    for name in inputs():
        path=Path(name)
        if path.parent==Path("evidence_v2"):
            if path.name=="build.py":
                continue
            path=(APP if path.stem in {"server_app","client_app","native_delivery","recovery_study","journal"}
                  else Path("."))/path.name
        target=DEST/path
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(Path(name).read_bytes())


def freeze():
    materialize()
    plan=DEST/"formal118b_plan.py"
    code=plan.read_text(encoding="utf-8-sig").replace('    files.extend(Path(".").glob',
         '    files.extend(Path("src").rglob("*.json"))\n'
         '    files.extend([Path("flowerapp/LICENSE"),ROOT.parent/"instrumentation_v2/protocol.json",'
         'ROOT.parent/"instrumentation_v2/schema.json"])\n    files.extend(Path(".").glob')
    plan.write_text(code,encoding="utf8")
    subprocess.run([sys.executable,"-c","from formal118b_plan import freeze,frozen;freeze();frozen()"],
                   cwd=DEST,check=True)
    files=[OLD/"source.zip",OLD/"manifest.json",OLD/"progress.jsonl",OLD/"42-C9-N2/result.json"]
    files.extend(OLD.glob("42-*/result.json"))
    files.extend(OLD.glob("42-*/verification.json"))
    data=dict(version=2,inputs=inputs(),v1={str(p):sha(p) for p in files},
              v2_manifest=sha(DEST/OLD/"manifest.json"),v2_archive=sha(DEST/OLD/"source.zip"))
    with (NEW/"freeze.json").open("x") as out:
        json.dump(data,out,indent=2)


def check():
    record=json.loads((NEW/"freeze.json").read_text())
    if record["inputs"]!=inputs() or any(sha(Path(k))!=v for k,v in record["v1"].items()):
        raise ValueError("source or original cohort drift")
    if sha(DEST/OLD/"manifest.json")!=record["v2_manifest"]:
        raise ValueError("v2 manifest changed")
    subprocess.run([sys.executable,"-c","from formal118b_plan import frozen;frozen()"],cwd=DEST,check=True)


if __name__=="__main__":
    if sys.argv[1:]==["--freeze"]:
        freeze()
    check()
    print("v1 and v2 freeze checked")
