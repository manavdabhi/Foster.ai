"""Foster.ai desktop app, started by the installer's shortcuts (with pythonw.exe).

Opens Foster.ai in its own window (Edge WebView2 through pywebview) instead of
the browser: it shows a loading screen, starts the Foster.ai server in the
background on a free local port, and switches to the app once the AI models
have loaded. Closing the window stops the server. Only one copy runs at a time.
"""
import base64
import ctypes
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request

APP_DIR = os.path.dirname(os.path.abspath(__file__))
API_SCRIPT = os.path.join(APP_DIR, "code", "api", "api.py")
ICON = os.path.join(APP_DIR, "foster.ico")
LOGO = os.path.join(APP_DIR, "code", "web", "logo.png")
LOG_DIR = os.path.join(APP_DIR, "logs")
SERVER_LOG = os.path.join(LOG_DIR, "server.log")
TITLE = "Foster.ai"
APP_ID = "FosterAI.Desktop"  # must match AppUserModelID on the installer's shortcuts
PORTS = range(5000, 5021)
STARTUP_TIMEOUT = 300

user32 = ctypes.windll.user32
server = None


def fix_path():
    """Some installers drop Windows' own folders from PATH; TensorFlow needs System32."""
    win = os.environ.get("SystemRoot", r"C:\Windows")
    have = {p.rstrip("\\").lower() for p in os.environ.get("PATH", "").split(";") if p}
    missing = [d for d in (os.path.join(win, "System32"), win) if d.lower() not in have]
    if missing:
        os.environ["PATH"] = ";".join(missing + [os.environ.get("PATH", "")])


def single_instance():
    """Return True if this is the only copy; otherwise bring the open window forward."""
    ctypes.windll.kernel32.CreateMutexW(None, False, "Local\\FosterAI.Desktop.Mutex")
    if ctypes.windll.kernel32.GetLastError() != 183:  # ERROR_ALREADY_EXISTS
        return True
    hwnd = user32.FindWindowW(None, TITLE)
    if hwnd:
        user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
    return False


def message(text, flags=0x40):
    user32.MessageBoxW(None, text, TITLE, flags)


def port_free(port):
    """Free only if nothing answers on it and it can be bound exclusively. (Windows lets
    127.0.0.1:N be bound while another program listens on 0.0.0.0:N, so a plain bind
    test is not enough.)"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.3)
        if s.connect_ex(("127.0.0.1", port)) == 0:
            return False
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.setsockopt(socket.SOL_SOCKET, getattr(socket, "SO_EXCLUSIVEADDRUSE", socket.SO_REUSEADDR), 1)
            s.bind(("0.0.0.0", port))
            return True
        except OSError:
            return False


def ready(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=1.5) as r:
            return "lstm_model_loaded" in json.loads(r.read().decode("utf-8"))
    except Exception:
        return False


def start_server(port):
    global server
    os.makedirs(LOG_DIR, exist_ok=True)
    env = dict(os.environ, FOSTER_HOST="127.0.0.1", FOSTER_PORT=str(port),
               TF_CPP_MIN_LOG_LEVEL="2", PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
    python = os.path.join(os.path.dirname(sys.executable), "python.exe")
    log = open(SERVER_LOG, "w", encoding="utf-8")
    server = subprocess.Popen([python, API_SCRIPT], cwd=APP_DIR, env=env, stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW)
    return server


def stop_server():
    if server and server.poll() is None:
        server.terminate()
        try:
            server.wait(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()


def log_tail(lines=25):
    try:
        with open(SERVER_LOG, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-lines:])
    except OSError:
        return ""


def logo_data_uri():
    try:
        with open(LOGO, "rb") as f:
            return "data:image/png;base64," + base64.b64encode(f.read()).decode()
    except OSError:
        return ""


def page(body):
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;height:100%;background:#070B12;color:#F1F5F9;font-family:'Segoe UI',system-ui,sans-serif;overflow:hidden}}
body{{display:flex;align-items:center;justify-content:center;
background:radial-gradient(700px 460px at 25% 0%,rgba(16,185,129,.18),transparent 60%),radial-gradient(640px 460px at 100% 100%,rgba(56,189,248,.14),transparent 60%),#070B12}}
.box{{text-align:center;max-width:720px;padding:24px}}
img{{width:120px;height:120px;animation:float 3s ease-in-out infinite}}
h1{{font-size:40px;margin:14px 0 2px;font-weight:700;letter-spacing:-.5px}}
h1 span{{background:linear-gradient(120deg,#34D399,#10B981 45%,#38BDF8);-webkit-background-clip:text;color:transparent}}
.tag{{color:#10B981;font-size:12px;font-weight:700;letter-spacing:.25em;text-transform:uppercase}}
.msg{{color:#94A3B8;margin-top:28px;font-size:15px}}
.bar{{width:260px;height:4px;border-radius:4px;background:rgba(148,163,184,.15);margin:14px auto 0;overflow:hidden}}
.bar i{{display:block;width:40%;height:100%;border-radius:4px;background:linear-gradient(90deg,#10B981,#38BDF8);animation:slide 1.4s ease-in-out infinite}}
pre{{text-align:left;background:#0E1524;border:1px solid #1E293B;border-radius:10px;padding:12px;color:#FDA4AF;font-size:12px;max-height:260px;overflow:auto;white-space:pre-wrap}}
@keyframes float{{0%,100%{{transform:translateY(0)}}50%{{transform:translateY(-8px)}}}}
@keyframes slide{{0%{{transform:translateX(-110%)}}100%{{transform:translateX(260%)}}}}
</style></head><body><div class="box">
<img src="{logo_data_uri()}" alt=""><h1>Foster<span>.ai</span></h1><div class="tag">ASL to text &amp; speech</div>
{body}</div></body></html>"""


LOADING = page('<div class="msg">Loading the AI models&hellip; this takes a few seconds.</div><div class="bar"><i></i></div>')


def error_page(reason):
    from html import escape
    return page(f'<div class="msg" style="color:#FB7185">{escape(reason)}</div>'
                f'<p class="msg" style="margin-top:10px">If this keeps happening, run the Foster.ai installer again to repair it. '
                f'Full log: {escape(SERVER_LOG)}</p><pre>{escape(log_tail())}</pre>')


def boot(window):
    """Runs in the background once the window is up: start the server, then show the app."""
    threading.Thread(target=style_window, args=(window,), daemon=True).start()
    port = next((p for p in PORTS if port_free(p)), None)
    if port is None:
        window.load_html(error_page("Ports 5000-5020 are all in use. Close some programs and open Foster.ai again."))
        return
    start_server(port)
    deadline = time.time() + STARTUP_TIMEOUT
    while time.time() < deadline:
        if server.poll() is not None:
            window.load_html(error_page("Foster.ai stopped while starting."))
            return
        if ready(port):
            window.load_url(f"http://127.0.0.1:{port}/")
            return
        time.sleep(0.5)
    window.load_html(error_page("Foster.ai did not start within 5 minutes."))


def our_window():
    """Handle of this process's visible top-level Foster.ai window, or None."""
    found = []
    pid = os.getpid()

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def check(hwnd, _):
        owner = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(owner))
        if owner.value == pid and user32.IsWindowVisible(ctypes.c_void_p(hwnd)):
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(ctypes.c_void_p(hwnd), buf, 256)
            if buf.value == TITLE:
                found.append(hwnd)
                return False
        return True

    user32.EnumWindows(check, 0)
    return found[0] if found else None


def style_window(window):
    """pywebview has no window icon option on Windows: set the Foster.ai icon and a
    dark title bar directly on the native window."""
    window.events.shown.wait(15)
    hwnd = None
    for _ in range(30):
        hwnd = our_window()
        if hwnd:
            break
        time.sleep(0.1)
    if not hwnd:
        return
    h = ctypes.c_void_p(hwnd)
    user32.LoadImageW.restype = ctypes.c_void_p
    for which, size in ((1, 32), (0, 16)):  # ICON_BIG, ICON_SMALL
        icon = user32.LoadImageW(None, ICON, 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
        if icon:
            user32.SendMessageW(h, 0x80, which, ctypes.c_void_p(icon))  # WM_SETICON
    dark = ctypes.c_int(1)
    try:
        ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 20, ctypes.byref(dark), 4)  # immersive dark mode
        caption = ctypes.c_int(0x00120B07)  # COLORREF 0x00BBGGRR: #070B12
        ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 35, ctypes.byref(caption), 4)  # caption colour (Win 11)
    except Exception:
        pass
    user32.SetForegroundWindow(h)


def main():
    fix_path()
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass
    if not single_instance():
        return
    try:
        import webview
    except Exception as e:
        message(f"Foster.ai could not open its window ({e}).\n\nRun the Foster.ai installer again to repair it.", 0x10)
        return

    window = webview.create_window(TITLE, html=LOADING, width=1380, height=880, min_size=(960, 640),
                                   background_color="#070B12", text_select=True)
    window.events.closed += stop_server
    try:
        webview.start(boot, window, private_mode=False, storage_path=os.path.join(APP_DIR, "webview-data"))
    except Exception as e:
        stop_server()
        message("Foster.ai needs the Microsoft Edge WebView2 Runtime, which was not found.\n\n"
                "Install it from https://go.microsoft.com/fwlink/p/?LinkId=2124703 and open Foster.ai again.\n\n"
                f"Details: {e}", 0x10)
    finally:
        stop_server()


if __name__ == "__main__":
    main()
