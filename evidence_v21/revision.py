"""Create-only V2.1 snapshot for independent development qualification."""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
from zipfile import ZipFile

from evidence_v2.build import BASE, OLD, NEW, APP, check, sha

INDEX = BASE/"instrumentation_v21"
DEST = Path("work/ev21")
CLIENT = APP/"client_app.py"


def load(p):
    return json.loads(p.read_text(encoding="utf8"))


def save(p, data):
    with p.open("x", encoding="utf8") as out:
        json.dump(data, out, indent=2)


def inputs():
    paths = [*Path("evidence_v21").glob("*.py"), Path("run_evidence_v21.ps1"),
             Path("tests/integration/test_status_input_v21.py"), INDEX/"failed_c9_audit.json",
             INDEX/"protocol.json", INDEX/"schema.json", NEW/"freeze.json", NEW/"v2_manifest.json",
             NEW/"v2_source.zip", Path("docs/REVISION_11_8B_V21_AMENDMENT.md")]
    return {p.as_posix():sha(p) for p in paths}


def adapt(text):
    before = '''    def _status(self):
        try:
            return json.loads(self.status_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}'''
    if text.count(before)!=1 or text.count("status = self._status()")!=1:
        raise ValueError("Unexpected V2 client")
    after = '''    def _status(self, config=None):
        from . import journal
        from .status_input import read_status
        return read_status(self.status_path, self.node_id, config or {}, journal)'''
    return text.replace(before,after).replace("status = self._status()", "status = self._status(config)")


def materialize():
    snapshot=load(NEW/"v2_manifest.json")
    if sha(NEW/"v2_source.zip")!=snapshot["archive"]:
        raise ValueError("Bad parent archive")
    DEST.mkdir()
    with ZipFile(NEW/"v2_source.zip") as z:
        for name,expected in snapshot["files"].items():
            rel=Path(name)
            if OLD in rel.parents:
                continue
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError(name)
            raw=z.read(name)
            if hashlib.sha256(raw).hexdigest()!=expected:
                raise ValueError(name)
            if rel==CLIENT:
                raw=adapt(raw.decode("utf-8-sig").replace("\r\n","\n")).encode()
            if rel in (NEW/"protocol.json",NEW/"schema.json"):
                raw=(INDEX/rel.name).read_bytes()
            path=DEST/rel
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(raw)
    with (DEST/APP/"status_input.py").open("xb") as out:
        out.write(Path("evidence_v21/status_input.py").read_bytes())


def run(code):
    subprocess.run([sys.executable,"-c","from formal118b_plan import freeze,frozen;"+code],
                   cwd=DEST, check=True)


def freeze():
    materialize()
    run("freeze();frozen()")
    parent=load(NEW/"v2_manifest.json")["files"]
    current=load(DEST/OLD/"manifest.json")["files"]
    changed=sorted(k for k in set(parent)|set(current) if parent.get(k)!=current.get(k))
    allowed={p.as_posix() for p in [CLIENT,APP/"status_input.py",NEW/"schema.json",
                                    NEW/"protocol.json",OLD/"amendment_2.json"]}
    if set(changed)!=allowed:
        raise ValueError(changed)
    for name in ("source.zip","manifest.json"):
        with (INDEX/name).open("xb") as out:
            out.write((DEST/OLD/name).read_bytes())
    save(INDEX/"freeze.json",dict(revision="2.1",inputs=inputs(),changed=changed,
                                  manifest=sha(INDEX/"manifest.json"),archive=sha(INDEX/"source.zip")))


def verify():
    record=load(INDEX/"freeze.json")
    if inputs()!=record["inputs"] or sha(INDEX/"source.zip")!=record["archive"]:
        raise ValueError("V2.1 inputs changed")
    if any(sha(p)!=record["manifest"] for p in (INDEX/"manifest.json",DEST/OLD/"manifest.json")):
        raise ValueError("Manifest drift")
    if any(sha(Path(k))!=v for k,v in load(INDEX/"failed_c9_audit.json")["inputs"].items()):
        raise ValueError("Original evidence drift")
    run("frozen()")


if __name__=="__main__":
    check()
    if sys.argv[1:]==["--freeze"]:
        freeze()
    verify()
    print("V2 and V2.1 frozen inputs and failed C9 evidence verified")

