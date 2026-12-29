"""Start the local demo on Windows x64. No network installation at launch."""

import argparse
import logging
import socket
import subprocess
import threading
import time
import webbrowser
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

import uvicorn

from desk_app import app_for
from engine import LocalChat
from prepare import BASE, MANIFEST, obtain


def check_port(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(("127.0.0.1", port))
        except OSError as exc:
            raise RuntimeError(
                f"Port {port} is in use. Close the earlier demo and try again."
            ) from exc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--assets", type=Path, default=BASE / "assets")
    ap.add_argument("--port", type=int, default=18947)
    ap.add_argument("--model-port", type=int, default=18746)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.port == args.model_port:
        raise ValueError("Choose two different local ports.")
    check_port(args.port)
    check_port(args.model_port)
    print("Checking local models...", flush=True)
    assets = obtain(args.assets)
    model = next(assets / d["path"] for d in MANIFEST if d["path"].endswith(".gguf"))
    args_model = [
        str(assets / "llama" / "llama-server.exe"),
        "-m",
        str(model),
        "--host",
        "127.0.0.1",
        "--port",
        str(args.model_port),
        "--alias",
        "parcel",
        "-c",
        "3072",
        "-t",
        "5",
        "-np",
        "1",
        "-ngl",
        "0",
        "--no-webui",
    ]
    local = build_opener(ProxyHandler({}))
    # The child shares this console so closing the demo window ends both processes.
    proc = subprocess.Popen(args_model, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            if proc.poll() is not None:
                raise RuntimeError("The local language model did not start.")
            try:
                with local.open(f"http://127.0.0.1:{args.model_port}/health", timeout=1) as r:
                    if r.status == 200:
                        break
            except (OSError, URLError):
                time.sleep(0.3)
        else:
            raise TimeoutError("Model startup timed out.")
        print("Loading local speech models...", flush=True)
        app = app_for(assets, args.port, args.model_port)
        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=args.port,
            access_log=False,
            proxy_headers=False,
            log_level="warning",
            log_config=None,
        )
        server = uvicorn.Server(config)
        url = f"http://127.0.0.1:{args.port}/"

        def publish():
            while not server.started and not server.should_exit:
                time.sleep(0.1)
            if not server.started:
                return
            print("Parcel Voice is ready at", url, flush=True)
            print("Press Ctrl+C in this window to stop.", flush=True)
            if not args.no_browser:
                webbrowser.open_new_tab(url)

        if args.self_test:
            if LocalChat(args.model_port).route("When will it arrive?", "4821", "status") != "eta":
                raise RuntimeError("The expected arrival route was not selected.")
            task = threading.Thread(target=server.run, daemon=True)
            task.start()
            try:
                for _ in range(80):
                    if server.started:
                        break
                    if not task.is_alive():
                        raise RuntimeError("App startup failed")
                    time.sleep(0.1)
                with local.open(url, timeout=10) as r:
                    if b"Parcel Voice" not in r.read():
                        raise RuntimeError("Unexpected page")
                print("Self-test passed. The app and local model are responding.", flush=True)
            finally:
                server.should_exit = True
                task.join(8)
        else:
            threading.Thread(target=publish, daemon=True).start()
            server.run()
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=6)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    logging.getLogger("parcel").setLevel(logging.INFO)
    try:
        main()
    except KeyboardInterrupt:
        pass
