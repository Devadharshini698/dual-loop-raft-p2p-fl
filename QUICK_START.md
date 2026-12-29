# Quick start · software v1.0.0

Use the [official release](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/releases/tag/v1.0.0). Choose the **Dashboard** ZIP for the local presentation, **Experimental Evidence** for the offline research audit or **Dashboard Screenshots** for the 18 captured views. Download SHA256SUMS.txt beside the desired ZIP. The manifest covers these three uploads. GitHub's automatic source archives have separate provenance through the tag.

## Verify a download before opening it

In PowerShell, from the download directory, change the filename for the package you chose.

```powershell
$name = 'Raft_FL_Dashboard_v1.0.0.zip'
$lines = @(Get-Content .\SHA256SUMS.txt | Where-Object { $_.EndsWith("  $name") })
if ($lines.Count -ne 1 -or (Get-FileHash -Algorithm SHA256 -LiteralPath $name).Hash -ne $lines[0].Substring(0,64)) { throw 'Checksum mismatch' }
Expand-Archive -LiteralPath $name -DestinationPath '.\Raft FL 1.0.0'
Set-Location '.\Raft FL 1.0.0'
```

On Linux, with all three files present, run `sha256sum -c SHA256SUMS.txt`. On macOS use `shasum -a 256 -c SHA256SUMS.txt`. Extract each ZIP separately into an empty directory.

## Prebuilt dashboard on Windows

Tested on 64-bit Windows with Python 3.12.10. Python and its packages are external requirements. Node.js is unnecessary for this ZIP. Install packages with network access, then run locally. Run from the directory containing QUICK_START.md, dashboard, src and results. Keep their relative paths intact.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r dashboard/requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\dashboard\START_RESEARCH_DASHBOARD.bat --check
.\dashboard\START_RESEARCH_DASHBOARD.bat
```

Open http://127.0.0.1:8512/ if the browser does not open automatically. To avoid a busy port, use `.\dashboard\START_RESEARCH_DASHBOARD.bat --port 8519` and open http://127.0.0.1:8519/. Keep the service on loopback. Stop it with Ctrl+C in the terminal that launched it.

Start on Research Overview. In Presentation Mode use Right, Left and Escape. Under Failure Analysis compare MR3 and MR4. Under Experimental Results select Model integrity or export filtered records. Live Simulation and AI & Telemetry illustrate behavior. They do not launch the historical native cohort. System Diagnostics identifies the in-process Flower SDK. A fallback warning means that the SDK was unavailable. A compact installation can report zero discoverable repository tests because it excludes the research test tree.

## Build the dashboard from source

Git, Python 3.12 and Node.js 24 with npm are required for this workflow. Windows verification used Node 24.14.1 and npm 11.11.0. Clone the release tag for the full historical tree. The GitHub source downloads omit manuscript drafts and selected historical working records.

```powershell
git clone --branch v1.0.0 --single-branch https://github.com/Devadharshini698/dual-loop-raft-p2p-fl.git
Set-Location dual-loop-raft-p2p-fl
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r dashboard/requirements.txt
npm.cmd ci --prefix dashboard/frontend
npm.cmd run build --prefix dashboard/frontend
.\dashboard\START_RESEARCH_DASHBOARD.bat
```

On an authorized Windows x64 installation, if Vite cannot open an esbuild pipe and reports spawn EPERM, use `.\dashboard\build_dashboard.ps1` in place of the build line after installation. Respect local application policies. If npm ci itself fails, resolve the install error first.

### Linux and macOS

Documented source workflow, untested for this release on these platforms. Use Python 3.12 and Node 24. From a fresh source checkout run the following commands.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r dashboard/requirements.txt
npm ci --prefix dashboard/frontend
npm run build --prefix dashboard/frontend
.venv/bin/python -B dashboard/run_observatory.py --no-browser
```

For the prebuilt package omit both npm commands. Open the loopback URL printed by the launcher. If an installation fails, check the interpreter architecture, dependency availability, internet access and writable temporary space. Reinstall into a fresh virtual environment. If records are missing or checksums differ, obtain a clean download and keep extracted versions separate. Never replace the pinned checksums to silence an error.

## Verify retained research without training

From either the source or prebuilt dashboard root, use the following commands with the dashboard Python environment. Use a trusted checkout with no concurrent writers. Stop on any error.

```powershell
$py = '.\.venv\Scripts\python.exe'
& $py -B tools/verify_publication.py
if ($LASTEXITCODE) { throw 'Evidence check failed' }
& $py -B -m tools.verify_contribution_ids
if ($LASTEXITCODE) { throw 'Identity check failed' }
& $py -B results/revision11/11_8b/final/verify.py
if ($LASTEXITCODE) { throw 'Numerical check failed' }
& $py -B tools/verify_publication.py
if ($LASTEXITCODE) { throw 'Post-check failed' }
```

For the standalone evidence ZIP, use the environment's Python from the folder containing FINAL_REPRODUCIBILITY.md. Run `python -B verify.py` with Python 3.12.10 and NumPy 2.5.4 on Windows. Its internal SHA256SUMS covers 47 files. Do not use optimization flags. ZIP metadata can differ across operating systems even when arrays agree. Use the qualified Windows environment for exact serialized comparisons.

See [release notes](RELEASE_NOTES.md) for study boundaries, [citation metadata](CITATION.cff) for attribution and [the frozen research commit](https://github.com/Devadharshini698/dual-loop-raft-p2p-fl/tree/c145dc28340fb423028d78210137e98c27458565) for historical source. The release includes post-study engineering changes.
