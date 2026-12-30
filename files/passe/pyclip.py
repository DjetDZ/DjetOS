"""Le presse-papiers d'Android et celui du bureau n'en font qu'un : Waydroid cherche un module de ce nom."""
import subprocess
X = ["xclip", "-selection", "clipboard"]
def copy(v): subprocess.run(X, input=v if isinstance(v, bytes) else str(v).encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
def paste(*_, **__):
    r = subprocess.run(X + ["-o", "-t", "UTF8_STRING"], capture_output=True, timeout=5); return r.stdout if r.returncode == 0 else b""
