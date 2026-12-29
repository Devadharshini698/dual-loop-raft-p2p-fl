# Research dashboard

[Project](../README.md) · [Presentation guide](DEMONSTRATION.md) · [Recorded native evidence](../results/revision11/11_8b/final/FINAL_RESULTS.csv)

Run the following from the **repository root**. Keep this directory beside `src/` and `results/`. The server resolves the repository relative to its own location. It uses the included records and needs no private run directory, worker cluster or external database. Package installation needs network access. After installation and build, the demonstration runs locally.

## Windows PowerShell

Use 64-bit Python 3.12 and Node.js 24 with npm.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r dashboard/requirements.txt
npm.cmd ci --prefix dashboard/frontend
npm.cmd run build --prefix dashboard/frontend
.\dashboard\START_RESEARCH_DASHBOARD.bat
```

If Vite reports `spawn EPERM` on an x64 Windows installation that permits local tools, use `.\dashboard\build_dashboard.ps1` in place of the build line. This compiles JSX directly with the locked esbuild executable and runs Vite without the child-process pipe. Respect local application policies. For an existing environment, set `RAFT_DASHBOARD_PYTHON` to the full path of its Python executable. To check the build without opening a browser use `.\dashboard\START_RESEARCH_DASHBOARD.bat --check`.

## Linux or macOS

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r dashboard/requirements.txt
npm ci --prefix dashboard/frontend
npm run build --prefix dashboard/frontend
.venv/bin/python -B dashboard/run_observatory.py --no-browser
```

## What to look for

Open [Research Overview](http://127.0.0.1:8512/#overview). Keep the server on loopback. Use `--port 8519` if 8512 is occupied and adjust the browser address accordingly. Stop the server with Ctrl+C.

- **Presentation Mode** walks through architecture, witness queries, an election, leader return, relay delivery and duplicate handling. The arrows and event clocks in these walkthroughs are illustrative.
- **Recorded failure analysis** compares a lost reply in MR3 with insufficient leadership agreement in MR4. The explorer, checkpoint comparisons and receipt counts use the [published records](../docs/README.md). A missing or altered required record is an error. Keep original file bytes intact.
- **AI & Telemetry** separates an illustrative alarm score, scripted percentages and saved simulator studies. The formal native trials used standard Raft. The diagnostics panel reports the local SDK state. A fallback warning means Flower is unavailable for the in-process demo.

## Independent checks

Run the following with the virtual environment active, after building the UI. The last check requires the running dashboard. For an alternate port set `DASHBOARD_PORT` in the test shell.

```sh
python -B tools/verify_publication.py
python -m pip install -r dashboard/checks/requirements.txt
python -B dashboard/checks/run_focused.py
node dashboard/checks/test_refinements.mjs
node dashboard/checks/test_tour.mjs
node dashboard/checks/test_walkthrough.mjs
node dashboard/checks/test_formal.mjs
```

The dashboard checks are separate from the research suite. The original [Observatory](../run_observatory.py) remains available on 8501 with its historical UI. The two builds are independent.
