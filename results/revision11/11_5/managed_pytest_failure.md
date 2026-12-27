# Managed-terminal pytest failure (preserved)

Environment: Windows managed Codex terminal, project `.venv` Python 3.12.10 / pytest 9.1.1. Attempted full required suite with a fresh disposable pytest-only `--basetemp` at `C:\Users\devad\AppData\Local\Temp\revision11_5_managed_b86074d927a74da89319a1e91a5b40b6` and `-q -p no:cacheprovider --tb=short`.

Outcome: process exit code **1**. Multiple tests emitted setup-error markers while creating `tmp_path` fixtures. Session teardown itself raised `PermissionError: [WinError 5] Access is denied` for that directory. The run aborted **without a final pytest summary**. No progress marks from this attempt are counted as completed test passes. This failure occurred during test-environment filesystem setup; no assertion failure was established from it. Earlier 11.3/11.4 managed-terminal failures are preserved in their respective evidence directories.

The required next check is the same full suite in ordinary authorized PowerShell using the existing project interpreter and a new writable pytest-only basetemp. The 11.5 research benchmark must not be rerun for this environment issue.

An additional **single previously blocked test** was attempted with `--basetemp` under the writable repository tree:

```powershell
& '..\..\.venv\Scripts\python.exe' -m pytest tests/integration/test_data_leakage.py::test_native_client_partitions_are_deterministic_disjoint_and_non_iid -q -p no:cacheprovider --basetemp="$dir" --tb=short
```

The disposable path was `results/revision11/11_5/pytest_temp_35f4ef4bf33f40c1b71c8b2ab206be23`. This attempt also returned **exit 1**, one setup `E`, and session-finish `PermissionError: [WinError 5] Access is denied` when pytest tried to list that directory. It likewise produced **no final pytest summary**. This confirms the managed-terminal issue is not limited to `%TEMP%`; no further managed pytest runs will be attempted. The disposable directory is intentionally excluded from publication evidence.

A managed-terminal cleanup attempt verified that the resolved directory was inside the repository and then tried `Remove-Item -LiteralPath <exact disposable directory> -Recurse -Force`; Windows denied that operation too. The directory remains an inaccessible untracked temporary fixture and is not an experimental artifact. It must be excluded from any staging command.
