# 11.8B.2 regression policy correction

The two preserved ordinary Windows session logs end with 25 collection errors, exit 2 (5.24 s and 3.62 s). Both reached pytest. The launcher added -W error, which takes precedence over pytest.ini's four message patterns. AGENTS.md requires pytest -q with zero reported warnings. It does not require overriding the repository filters. A clean report with the project policy does not establish a dependency stack free of deprecations.

## Version audit

Python 3.12.10, pytest 9.1.1, NumPy 2.5.4, Flower 1.40.0, grpcio 1.84.0, Click 8.5.0, Typer 0.20.1, FastAPI 0.138.2, Starlette 1.3.1, HTTPX 0.28.1, AnyIO 4.15.1, uvicorn 0.49.0 and Pydantic 2.14.1. HTTPX2 absent. Read via importlib.metadata. pip check could not read pip/__init__.py in this managed terminal. No global compatibility guarantee.

requirements.txt permits NumPy >=1.26,<3 and pytest >=8,<10. requirements-showcase.txt selects Flower 1.40.0, FastAPI >=0.115,<1 and uvicorn standard >=0.32,<1. The Flower app targets 1.40.0 and allows 1.40.x. Flower requires Typer >=0.13,<0.21, Click >=8,<9, HTTPX >=0.28.1,<1 and Starlette >=1.3.1,<1.4. Installed versions satisfy those bounds. Replacing HTTPX with HTTPX2 would leave Flower's HTTPX requirement unmet. Adding HTTPX2 alone cannot resolve the Click or AnyIO deprecations. No dependencies were changed.

## Policy

An independent always-on import probe found deprecated Click binary and text stream reexports at typer/__init__.py lines 24 and 25, the Starlette HTTPX fallback emitted at fastapi/testclient.py line 1, and the deprecated BlockingPortal alias at starlette/testclient.py line 53. All originate upstream. The formal launcher now uses pytest_118b.ini. It retains discovery and error by default, narrowing the four preexisting exceptions to anchored message, category, module and line. No global environment filters. A dependency move can require renewed review. No research code or test assertion changed.

## Validation

- Original -W error reproduced Starlette collection failure in test_observatory_api.py. The original session logs include Typer failures.
- python -m pytest -q -p no:cacheprovider --basetemp=<fresh> --tb=short reached 100% with errors, then WinError 5 listing the base in pytest_sessionfinish, exit 1. No final summary. Assertion status and warning count unresolved.
- Both collection lists matched exactly at 395 node IDs. Corrected focused batch tests passed 11/11, exit 0. A separate collection probe raised on both an unrelated warning and the same Click message from project scope.
- Managed wrapper verification failed on a Windows .NET pipe. Direct --preflight failed writing the temporary probe at formal118b_plan.py:85, then WinError 5 during cleanup. Use ordinary PowerShell. No formal slots started.
- In the repository, run .\run_formal118b.ps1 -Action verify for preflight, established full regression and corrected strict full regression. Require both summaries with no warnings, no omissions and exit 0. Only then run .\run_formal118b.ps1 -Action execute. It rechecks preflight and the corrected suite before trial 1.

The original manifest and archive remain unchanged. See results/revision11/11_8b/formal_evaluation/regression_policy_v2.json for the old wrapper hash, both previous session hashes, package versions and updated launcher and policy digests. The prior reproduction guide's warning description is superseded here.
