"""Foster.ai launcher used by the Windows installer's shortcuts.

Starts the Foster.ai server with the bundled Python, waits until the AI models
have loaded, then opens the app in the default browser. Closing this window
stops Foster.ai. Uses only the standard library.
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import webbrowser

APP_DIR = os.path.dirname(os.path.abspath(__file__))
API_SCRIPT = os.path.join(APP_DIR, "code", "api", "api.py")
PORTS = range(5000, 5011)
STARTUP_TIMEOUT = 300  # seconds; the first start on a slow PC can take a while


def fix_path():
    """Some installers drop Windows' own folders from PATH; TensorFlow needs System32."""
    win = os.environ.get("SystemRoot", r"C:\Windows")
    have = {p.rstrip("\\").lower() for p in os.environ.get("PATH", "").split(";") if p}
    missing = [d for d in (os.path.join(win, "System32"), win) if d.lower() not in have]
    if missing:
        os.environ["PATH"] = ";".join(missing + [os.environ.get("PATH", "")])


def set_title(text):
    try:
        import ctypes
        ctypes.windll.kernel32.SetConsoleTitleW(text)
    except Exception:
        pass


def foster_running(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=1.5) as r:
            data = json.loads(r.read().decode("utf-8"))
            return data.get("status") == "online" and "lstm_model_loaded" in data
    except Exception:
        return False


def port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def pause_and_exit(code):
    print()
    input("Press Enter to close this window...")
    sys.exit(code)


def main():
    fix_path()
    set_title("Foster.ai - close this window to stop")
    print("=" * 60)
    print("  Foster.ai  |  ASL to text & speech")
    print("=" * 60)

    # Already running? Just open it.
    for port in PORTS:
        if foster_running(port):
            print(f"Foster.ai is already running. Opening http://127.0.0.1:{port}")
            webbrowser.open(f"http://127.0.0.1:{port}")
            time.sleep(2)
            return

    port = next((p for p in PORTS if port_free(p)), None)
    if port is None:
        print("Ports 5000-5010 are all in use. Close some programs and try again.")
        pause_and_exit(1)

    env = dict(os.environ, FOSTER_HOST="127.0.0.1", FOSTER_PORT=str(port),
               TF_CPP_MIN_LOG_LEVEL="2", PYTHONUNBUFFERED="1")
    print("Starting Foster.ai and loading the AI models (this can take up to a minute)...")
    print("Keep this window open while you use Foster.ai. Close it to stop.\n")
    server = subprocess.Popen([sys.executable, API_SCRIPT], cwd=APP_DIR, env=env)

    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + STARTUP_TIMEOUT
    while time.time() < deadline:
        if server.poll() is not None:
            print("\nFoster.ai stopped while starting. The error is shown above.")
            print("If it mentions a missing module, run the Foster.ai installer again to repair it.")
            pause_and_exit(1)
        if foster_running(port):
            print(f"\nFoster.ai is ready: {url}")
            webbrowser.open(url)
            break
        time.sleep(1)
    else:
        print(f"\nFoster.ai did not answer within {STARTUP_TIMEOUT} seconds. Check the messages above.")
        server.terminate()
        pause_and_exit(1)

    try:
        server.wait()
    except KeyboardInterrupt:
        server.terminate()


if __name__ == "__main__":
    main()
