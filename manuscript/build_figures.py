"""Draw manuscript vector figures from frozen artifacts; no experiment execution."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from statistics import median

from reportlab.lib.colors import HexColor
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(exist_ok=True)
BLUE, ORANGE, GREEN, GREY = map(HexColor, ("#185a83", "#de7b27", "#39785d", "#5c6670"))


def base(name: str, title: str):
    c = canvas.Canvas(str(OUT / f"{name}.pdf"), pagesize=(600, 260), invariant=1)
    c.setTitle(title)
    c.setAuthor("Devadharshini S")
    c.setFillColor(BLUE)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(24, 235, title)
    c.setStrokeColor(HexColor("#cbd5df"))
    c.line(24, 225, 576, 225)
    return c


def box(c, x, y, w, h, title, detail="", color=BLUE):
    c.setStrokeColor(color)
    c.setLineWidth(1.3)
    c.roundRect(x, y, w, h, 6, fill=0)
    c.setFillColor(color)
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(x + w / 2, y + h * .61, title)
    if detail:
        c.setFillColor(GREY)
        c.setFont("Helvetica", 7)
        c.drawCentredString(x + w / 2, y + h * .29, detail)


def arrow(c, x1, y, x2):
    c.setStrokeColor(GREY)
    c.line(x1, y, x2, y)
    c.line(x2 - 5, y + 3, x2, y)
    c.line(x2 - 5, y - 3, x2, y)


def footer(c, text):
    c.setFillColor(GREY)
    c.setFont("Helvetica", 7)
    c.drawString(24, 15, text)
    c.save()


def chain(name, title, items, note):
    c = base(name, title)
    n = len(items)
    w = 520 / n - 11
    for i, (label, detail) in enumerate(items):
        x = 27 + i * 520 / n
        box(c, x, 103, w, 68, label, detail, [BLUE, ORANGE, GREEN][i % 3])
        if i < n - 1:
            arrow(c, x + w + 2, 137, x + 520 / n - 3)
    footer(c, note)


def link(c, x1, y1, x2, y2, label=""):
    c.setStrokeColor(GREY)
    c.line(x1, y1, x2, y2)
    if label:
        c.setFillColor(GREY)
        c.setFont("Helvetica", 6.5)
        c.drawCentredString((x1 + x2) / 2, (y1 + y2) / 2 + 4, label)


c = base("01-architecture", "Research architecture (conceptual)")
for x, y, title, detail in [
    (28, 145, "Raft peers", "votes + quorum"), (145, 145, "Telemetry", "protocol only"),
    (262, 145, "Fast loop", "local head"), (379, 145, "Planner", "bounded advice"),
    (496, 145, "Raft timer", "ordinary election"), (145, 48, "Witnesses", "corroboration"),
    (262, 48, "Slow loop", "shared encoder"), (438, 48, "Flower recovery", "separate checkpoint")]:
    box(c, x, y, 88 if x != 438 else 132, 55, title, detail)
for x in (116, 233, 350, 467):
    arrow(c, x, 172, x + 28)
link(c, 189, 145, 189, 103, "probe")
link(c, 233, 75, 379, 145, "evidence")
link(c, 306, 145, 306, 103, "reports")
link(c, 320, 103, 320, 145, "committed install")
link(c, 540, 145, 504, 103, "round authority")
footer(c, "Flower checkpoint recovery is separate from failure-classifier encoder sharing.")

c = base("02-learning", "Fast feedback and slow sharing (conceptual)")
for x, title, detail in [(25, "Observe", "live telemetry"), (132, "Label later", "protocol evidence"),
                         (239, "Train", "encoder + head"), (346, "Infer", "probabilities"),
                         (453, "Gate", "abstain or advise")]:
    box(c, x, 145, 96, 55, title, detail)
for x in (121, 228, 335, 442):
    arrow(c, x, 172, x + 11)
for x, title, detail in [(132, "Peer reports", "learned encoders"), (274, "Aggregate", "eligible peers"),
                         (416, "Raft commit", "version + install")]:
    box(c, x, 49, 120, 52, title, detail, GREEN)
arrow(c, 252, 75, 274)
arrow(c, 394, 75, 416)
link(c, 281, 145, 190, 101, "share")
link(c, 476, 101, 307, 145, "install shared encoder; keep head")
link(c, 500, 200, 73, 200, "next observations feed back")
footer(c, "Final recovery windows had no fresh label-count increase; sharing occurred in pretraining.")

c = base("03-witness", "Witness decision branches (conceptual)")
box(c, 25, 115, 106, 58, "Silence", "suspect leader")
box(c, 169, 115, 116, 58, "Probe", "fresh correlated replies")
arrow(c, 131, 144, 169)
for y, title, detail, color in [(164, "Alive evidence", "retain leader", GREEN),
                                (94, "Crash evidence", "bounded timing advice", ORANGE),
                                (24, "Ambiguous", "standard Raft fallback", GREY)]:
    box(c, 365, y, 180, 46, title, detail, color)
    link(c, 285, 144, 365, y + 23)
footer(c, "A silent or unreachable witness does not by itself prove a crash.")

c = base("04-safety", "Advisory boundary (conceptual)")
box(c, 36, 147, 150, 54, "Classifier", "probabilities + uncertainty")
box(c, 224, 147, 150, 54, "Planner", "bounded timeout suggestion", ORANGE)
box(c, 412, 147, 150, 54, "Election timer", "or standard fallback")
arrow(c, 186, 174, 224)
arrow(c, 374, 174, 412)
c.setDash(4, 3)
link(c, 27, 124, 573, 124)
c.setDash()
box(c, 117, 47, 365, 51, "Unchanged Raft core", "one vote/term; majority; log matching; committed prefix", GREEN)
link(c, 487, 147, 487, 98, "timer expiry starts normal election")
footer(c, "ML cannot grant votes, change terms or commit without a majority.")

c = base("05-checkpoint", "Separate Raft--Flower checkpoint path (conceptual)")
for x, title, detail in [(20, "Stage payloads", "shared local disk"), (132, "Manifest", "ids + digests"),
                         (244, "Raft quorum", "commit authority"), (356, "FedAvg", "idempotent receipt"),
                         (468, "Checkpoint", "atomic local write")]:
    box(c, x, 140, 102, 56, title, detail)
for x in (122, 234, 346, 458):
    arrow(c, x, 168, x + 10)
box(c, 146, 43, 302, 52, "After process crash: explicit resubmission", "reconcile manifest + payloads; verify model digest", GREEN)
link(c, 519, 140, 448, 95, "restart")
link(c, 146, 69, 70, 140, "retry is deduplicated")
footer(c, "Coordinator-host or disk loss is outside the measured recovery guarantee.")
chain("06-design", "Frozen experimental design",
      [("30 seeds", "18000--18029"), ("5 conditions", "fault schedule"),
       ("4 treatments", "same Raft core"), ("600 trials", "virtual clock")],
      "Development seed 9250 was excluded; native 40-trial evidence is separate.")

with (ROOT / "results/final10/trials.csv").open(newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
assert len(rows) == 600
labels = ["standard", "witness", "local", "dual"]


def bars(name, title, values, ymax, unit, note, colors=None):
    c = base(name, title)
    colors = colors or [BLUE, ORANGE, GREEN, GREY]
    for i, (label, value) in enumerate(values):
        y = 190 - i * 42
        c.setFillColor(GREY)
        c.setFont("Helvetica", 9)
        c.drawString(28, y + 5, label)
        c.setFillColor(colors[i % len(colors)])
        c.rect(155, y, 330 * float(value) / ymax, 17, fill=1, stroke=0)
        c.setFillColor(BLUE)
        c.setFont("Helvetica-Bold", 9)
        display = f"{int(value):,}" if unit in {"events", "trials", "states"} else f"{float(value):.3f}"
        c.drawString(493, y + 5, f"{display} {unit}")
    footer(c, note)


handover = []
for arm in labels:
    v = sum(int(r["handovers"]) for r in rows if r["arm"] == arm and r["case"] in {"delay", "asymmetric"})
    handover.append((arm, v))
bars("07-handovers", "Live-leader handovers: delay + asymmetric loss", handover,
     5, "events", "30 matched seeds per condition; full isolation is excluded from unnecessary-handover interpretation.")
successor = [(arm, median(float(r["leader_successor_ms"]) for r in rows
                           if r["arm"] == arm and r["case"] == "crash")) for arm in labels]
bars("08-crash", "Crash-to-successor latency", successor, 230, "virtual ms",
     "n=30 per treatment; virtual-clock time, not physical network latency.")

clf = json.loads((ROOT / "results/final10/classifier-summary.json").read_text(encoding="utf-8"))
local, dual = (next(x for x in clf if x["arm"] == name) for name in ("local", "dual"))
bars("09-classifier", "Held-out macro-F1", [("local", local["macro_f1"]),
     ("dual", dual["macro_f1"])], 0.6, "", "439 correlated gaps from one held-out five-peer population; not 30 classifier replications.")
c = base("10-confusion", "Held-out confusion matrices (n=439 each)")
for j, model in enumerate((local, dual)):
    c.setFont("Helvetica-Bold", 10)
    c.setFillColor(BLUE)
    c.drawString(45 + 278 * j, 197, model["arm"].upper())
    c.setFont("Helvetica", 8)
    c.drawString(45 + 278 * j, 178, "Predicted: link | crash | healthy/slow")
    for i, row in enumerate(model["matrix"]):
        c.drawString(45 + 278 * j, 151 - 27 * i,
                     f"True {['link', 'crash', 'healthy/slow'][i]}: " +
                     " | ".join(f"{v:3}" for v in row[:3]))
footer(c, "Abstention column is zero for raw predictions; each model calls 60 true links crashes.")
bars("10b-calibration", "Held-out calibration and selective risk",
     [("local ECE", local["ece"]), ("dual ECE", dual["ece"]),
      ("local risk @ 0.60", next(x["risk"] for x in local["risk_curve"] if x["threshold"] == 0.6)),
      ("dual risk @ 0.60", next(x["risk"] for x in dual["risk_curve"] if x["threshold"] == 0.6))],
     1.0, "", "439 held-out gaps; ECE and error among retained predictions. Coverage at 0.60: local .654, dual .658.")
with (ROOT / "results/experiments/native_validation/native-matched-9.8e/audited-trials.csv").open(newline="", encoding="utf-8") as f:
    native_rows = list(csv.DictReader(f))
assert len(native_rows) == 40
bars("11-native", "Native single-host validation",
     [("verified", sum(r["status"] == "verified" for r in native_rows)),
      ("pre-fault failed", sum(r["status"] == "failed" for r in native_rows))],
     40, "trials", "40 attempted real-process trials; 18 original false negatives corrected in separate posthoc records.",
     [GREEN, ORANGE])
formal = json.loads((ROOT / "results/formal9_10/python-bounded.json").read_text(encoding="utf-8"))["result"]
bars("12-formal", "Bounded abstract-state exploration",
     [("depth 0-5", sum(formal["layers"][:6])), ("depth 6", formal["layers"][6]),
      ("depth 7", formal["layers"][7])], 65000, "states",
     "103,000 states through depth 7; no failed invariant within bounds. TLC was not executed.")
