# Environment capability matrix

Read-only diagnostic checkpoint for the current workspace. Commands were run from the repository root. Temporary probes created their files in disposable directories and removed them.

| Capability | Exact probe | Observation | Classification |
| --- | --- | --- | --- |
| Operating system and Python | `.venv/Scripts/python.exe -` with `platform`, `sys` and package metadata | Windows 11 build 26300, Python 3.12.10 in the repository virtual environment. NumPy 2.5.4, pytest 9.1.1 and Flower 1.40.0 import. | Available |
| Core dependencies | `Get-Content requirements.txt` and `Get-Content flowerapp/pyproject.toml` | Core requires NumPy and pytest. Flower is declared only in its optional app. Installed versions satisfy the declared ranges. | Available |
| Package installation | `.venv/Scripts/python.exe -m pip --version` | pip is present. External index reachability and permission to install were not established. No installation was attempted. | Unverified |
| Local TCP and UDP | Disposable Python sockets bound to `127.0.0.1` and exchanged one packet | Both passed with ephemeral ports. This does not test campus networking or a specific occupied port. | Available |
| Child processes | `subprocess.run([sys.executable, '-c', 'print(42)'])` | Exit 0 and output `42`. The historical Flower worker launch still failed under Application Control. | General subprocess available, Flower worker restricted in recorded attempts |
| Multiprocessing | `multiprocessing.get_all_start_methods()` | `spawn` is listed. A separate multiprocessing worker was not launched. | Advertised, execution unverified |
| Workspace and temporary storage | `TemporaryDirectory` and a write/read/delete in each location | Both succeeded. Earlier Windows atomic file operations failed in specific paths. | General access available, some historical sharing failures |
| SQLite | Two local connections with a held `BEGIN IMMEDIATE` | The second writer returned `database is locked`, the expected exclusive-write behavior. This probe does not demonstrate crash recovery. | Available |
| Resources | `os.cpu_count()` and `shutil.disk_usage()` | 12 logical CPUs and approximately 26.9 GB free at probe time. Process memory and an execution-time ceiling were not measured. | Partial |
| Git worktree | `git rev-parse HEAD`, `git status --porcelain`, `git remote -v` | Local HEAD `167c1bf9a510ff5797fa7a9542520751be12d92c`, origin points to `Devadharshini698/dual-loop-raft-p2p-fl`. Approximately 237 changed or untracked entries were reported. HEAD alone does not identify the current implementation. | Local Git available, reproducible revision missing |
| GitHub from this shell | `git -c credential.interactive=never -c core.askPass=false ls-remote origin HEAD` | Exit 1, `Could not resolve host: github.com`. Authentication was not reached. | Network or DNS restriction in this environment |
| Linux routes | `wsl --list --quiet`, `docker context show`, `docker info --format '{{.OSType}} {{.ServerVersion}}'` | WSL returned `Wsl/E_ACCESSDENIED`. Docker selected `desktop-linux`, but `docker info` exited 1 because its Linux engine pipe did not exist. | Authorized Linux runtime unavailable here |
| Java and TLC | `Get-Command java`, `Test-Path formal/tla2tools.jar` | A Java executable is on PATH. `java -version` did not return during the probe and was interrupted. The TLC JAR is absent. | Java execution unconfirmed, TLC unavailable |
| Independent hosts | Configuration templates exist for 3, 5 and 7 voters. No host inventory or independent-host raw runs were found. | Independent-machine execution was not demonstrated. | External infrastructure required |

The socket and filesystem probes establish narrow local capabilities. They do not explain away the recorded WinError 4551, WSL denial or Flower worker failures. The raw WSL and Docker results are preserved in `results/experiments/native_validation/environment-probes/`. DNS failure prevents this session from establishing the current remote commit or package-index access.
