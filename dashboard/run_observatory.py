"""Launch the isolated Raft Research Observatory."""

from __future__ import annotations

import argparse
import json
import socket
import threading
from hashlib import sha256
from urllib.request import ProxyHandler, build_opener
import webbrowser
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def verified(url):
    from server.overview import COMMIT
    try:
        with build_opener(ProxyHandler({})).open(url + "/api/dashboard-info", timeout=2) as response:
            data = json.load(response)
        return data == dict(release="12.5", commit=COMMIT,
                            build=sha256((ROOT / "frontend/dist/index.html").read_bytes()).hexdigest())
    except (OSError, ValueError):
        return False


def open_when_ready(url):
    for _ in range(30):
        if verified(url):
            if not webbrowser.open(url):
                print("Open manually:", url)
            return
        threading.Event().wait(.5)
    print("Could not verify startup. Check the terminal before opening", url)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8512)
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--check", action="store_true", help="Only verify installation and port")
    args = parser.parse_args()
    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        raise SystemExit("Build the UI first: npm ci --prefix dashboard/frontend && npm run build --prefix dashboard/frontend")
    try:
        import uvicorn
    except ImportError as error:
        raise SystemExit("Install the adapter: pip install -r dashboard/requirements.txt") from error
    from server.app import app, flower_runtime_status

    flower = flower_runtime_status()
    browser_host = "127.0.0.1" if args.host in {"0.0.0.0", "::"} else args.host
    url = f"http://{browser_host}:{args.port}"
    with socket.socket() as probe:
        probe.settimeout(2)
        busy = probe.connect_ex((browser_host, args.port)) == 0
    if busy:
        if not verified(url):
            raise SystemExit(f"Port {args.port} belongs to another application or build. Nothing was stopped.")
        print("Reusing verified dashboard", url)
        if not args.no_browser and not args.check:
            webbrowser.open(url)
        return
    if args.check:
        print("Dashboard imports and built page ready. No active listener at", url)
        return
    if not args.no_browser:
        threading.Thread(target=open_when_ready, args=(url,), daemon=True).start()
    print(f"Raft Research Observatory at {url}")
    if flower["fallback"]:
        print(f"WARNING: {flower['message']}")
    else:
        print(f"Flower SDK {flower['version']} active with in-process FedAvg")
    uvicorn.run(app, host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
