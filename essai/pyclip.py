import subprocess
def copy(v): subprocess.run(["xclip", "-selection", "clipboard"], input=v if isinstance(v, bytes) else str(v).encode(), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
def paste(*a, **k): return subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, timeout=5).stdout
