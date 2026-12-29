# Reproducing 11.8B.2

Use ordinary Windows PowerShell from the existing work/github-publication directory. Keep this frozen checkout in place. Close unrelated local Flower runs. Do not edit source, re-freeze or delete partial slots.

    $py='..\..\.venv\Scripts\python.exe'
    & $py run_revision11_8b_batch.py --plan
    & .\run_formal118b.ps1 -Action execute
    Write-Host "Exit $LASTEXITCODE"

The wrapper uses the project flower_native_temp for TEMP, TMP and TMPDIR. It checks imports, executables, temporary access, frozen inputs and ports, then runs full pytest with a unique base and warnings as errors. It starts the sequential batch only on success. Python 3.12.10, Flower 1.40.0, grpcio 1.84.0, NumPy 2.5.4 and pytest 9.1.1 are required. Managed preflight failed writing the probe at formal118b_plan.py line 85 with Errno 13 and WinError 5 on cleanup. Leave security controls intact.

Second window in the same directory, read-only

    & ..\..\.venv\Scripts\python.exe -B run_revision11_8b_batch.py --monitor

After the active runner exits

    & .\run_formal118b.ps1 -Action summary
    & .\run_formal118b.ps1 -Action resume

Resume only between trials after a fully verified prefix. A stale running event may reflect a killed runner. Check child PIDs and logs first. A directory without a result is interrupted when the lock is free. An incomplete or failed slot blocks resume. Preserve evidence for review. No automatic replacement. Summary writes a fresh timestamped directory. Compare checksums at that instant, since progress and session logs grow. Keep raw logs and SQLite sidecars on this host. Never present the empty initial summary as experimental results.
