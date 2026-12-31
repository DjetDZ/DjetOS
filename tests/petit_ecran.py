"""chaque fenêtre de DjetOS tient sur l'écran.  petit_ecran.py LARGEUR HAUTEUR, dans une image, avec un écran déjà ouvert sur DISPLAY"""
import glob, os, re, signal, subprocess as S, sys, time
if __name__ == "__main__":
    LW, LH = int(sys.argv[1]), int(sys.argv[2]) - 44; H = "/tmp/petit-ecran"; os.makedirs(H, exist_ok=True); E = {**os.environ, "HOME": H, "LANG": "fr_FR.UTF-8", "XDG_RUNTIME_DIR": H}; o = lambda *c: S.run(c, capture_output=True, text=True, env=E).stdout; trop = []; n = 0
    for t in sorted({re.search(r"^Exec=/usr/local/bin/(\S+)", open(f).read(), re.M)[1] for f in glob.glob("/usr/share/applications/djet-*.desktop") if "Exec=/usr/local/bin/djet" in open(f).read()}):
        p = S.Popen(["dbus-run-session", "--", t], env=E, stdout=S.DEVNULL, stderr=S.DEVNULL, start_new_session=True); z = None; d = time.time()
        while time.time() - d < 10:
            for w in o("xdotool", "search", "--onlyvisible", "--name", ".").split():
                m = re.search(r"Geometry: (\d+)x(\d+)", o("xdotool", "getwindowgeometry", w))
                if m and int(m[1]) > 200: z = int(m[1]), int(m[2])
            if z and time.time() - d > 2.5: break
            time.sleep(.3)
        try: os.killpg(p.pid, signal.SIGKILL)
        except OSError: pass
        n += bool(z)
        if z and (z[0] > LW or z[1] > LH): trop.append((t, *z))
    print(n, "fenêtres ouvertes ; trop grandes :", trop or "aucune"); sys.exit(bool(trop) or n < 40)
