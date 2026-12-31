"""Le studio : filmer l'écran, couper, coller, ajouter sa voix. Les vidéos d'origine ne sont jamais modifiées."""
import json, os, re, signal, subprocess, tempfile, time
from djet_vol import VOL, film
class Erreur(Exception): pass
def sonde(f):
    """durée, taille et présence de son d'une vidéo"""
    try: o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", f], capture_output=True, text=True).stdout or "{}")
    except ValueError: o = {}
    v = next((s for s in o.get("streams", []) if s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic")), None); a = any(s["codec_type"] == "audio" for s in o.get("streams", []))
    try: d = float(o["format"]["duration"])
    except (KeyError, ValueError): d = 0
    if not d or not (v or a): raise Erreur("illisible")
    w, h = (v["width"], v["height"]) if v else (0, 0)
    r = next((x.get("rotation") for x in (v or {}).get("side_data_list", []) if "rotation" in x), 0)
    return dict(duree=d, l=h if abs(r) in (90, 270) else w, h=w if abs(r) in (90, 270) else h, son=a, video=bool(v))
# --- filmer
def fenetre_active():
    """x, y, largeur, hauteur de la fenêtre que l'on clique"""
    t = subprocess.run(["xwininfo"], capture_output=True, text=True).stdout; g = lambda k: int(re.search(k + r":\s*(-?\d+)", t)[1])
    try: return g("Absolute upper-left X"), g("Absolute upper-left Y"), g("Width"), g("Height")
    except TypeError: return None
def ecran():
    m = re.search(r"current (\d+) x (\d+)", subprocess.run(["xrandr"], capture_output=True, text=True).stdout); return (0, 0, int(m[1]), int(m[2])) if m else (0, 0, 1280, 720)
def dans(z, e):
    """la zone, ramenée dans l'écran et à des tailles paires (le codec l'exige)"""
    x, y, l, h = z; X, Y = max(0, x), max(0, y); l, h = min(x + l, e[2]) - X, min(y + h, e[3]) - Y; return (X, Y, l // 2 * 2, h // 2 * 2) if l >= 32 and h >= 32 else None
TUYAU = os.environ.get("XDG_RUNTIME_DIR", "/tmp") + "/djet-studio.image"
def commande(zone, sortie, micro=True, son=True, camera=None, ips=30):
    x, y, l, h = zone; c = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-thread_queue_size", "4" if VOL else "512", *(["-f", "rawvideo", "-use_wallclock_as_timestamps", "1", "-pix_fmt", "bgr0", "-framerate", str(ips), "-video_size", f"{l}x{h}", "-i", TUYAU] if VOL else ["-f", "x11grab", "-framerate", str(ips), "-video_size", f"{l}x{h}", "-i", f"{os.environ.get('DISPLAY', ':0')}+{x},{y}"])]; n = 1; f = []; A = []; v = "0:v"
    if camera: c += ["-thread_queue_size", "512", "-f", "v4l2", "-video_size", "640x480", "-i", camera]; k = max(120, l // 5) // 2 * 2; f.append(f"[{n}:v]crop=ih:ih,scale={k}:{k}[c];[0:v][c]overlay=W-w-24:H-h-24[v]"); v = "[v]"; n += 1
    if micro: c += ["-thread_queue_size", "1024", "-f", "pulse", "-i", "default"]; A.append(n); n += 1
    if son: c += ["-thread_queue_size", "1024", "-f", "pulse", "-i", "@DEFAULT_MONITOR@"]; A.append(n); n += 1
    if len(A) == 2: f.append(f"[{A[0]}:a]aresample=async=1,afftdn=nr=12[m];[{A[1]}:a]aresample=async=1[s];[m][s]amix=inputs=2:normalize=0:duration=longest,alimiter=limit=0.95[a]"); a = "[a]"
    elif A: f.append(f"[{A[0]}:a]aresample=async=1{',afftdn=nr=12' if micro else ''}[a]"); a = "[a]"
    if f: c += ["-filter_complex", ";".join(f)]
    c += ["-map", v] + (["-map", a] if A else [])
    return c + ["-c:v", "libx264", "-preset", "ultrafast", "-crf", "21", "-pix_fmt", "yuv420p", "-g", "60", *(["-c:a", "aac", "-b:a", "160k"] if A else []), sortie]
class Film:
    """un enregistrement en cours. Il s'écrit en mkv : lisible même si le PC s'éteint d'un coup"""
    def __init__(self, zone, sortie, **k):
        self.f = sortie; self.debut = time.time(); self.v = film(zone, k.get("ips", 30), TUYAU) if VOL else None; self.p = subprocess.Popen(commande(zone, sortie, **k), stdin=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True); time.sleep(.7)
        if self.p.poll() is not None: raise Erreur(self.p.stderr.read().decode("utf-8", "replace")[-300:])
    def finir(self):
        try: self.p.stdin.write(b"q"); self.p.stdin.close()
        except OSError: pass
        try: self.p.wait(20)
        except subprocess.TimeoutExpired: os.killpg(self.p.pid, signal.SIGKILL); self.p.wait()
        self.v and self.v.kill()
        o = os.path.splitext(self.f)[0] + ".mp4"   # un mp4 se lit partout
        if subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", self.f, "-c", "copy", "-movflags", "+faststart", o]).returncode == 0 and os.path.getsize(o) > 1000: os.remove(self.f); return o
        return self.f
# --- monter
def decoupe(S, a, b):
    """retire ce qui se trouve entre a et b (en secondes de la vidéo montée)"""
    a, b = min(a, b), max(a, b); r = []; t = 0
    for f, d, e in S:
        n = e - d
        for x, y in ((t, min(a, t + n)), (max(b, t), t + n)):
            if y - x > .04: r.append((f, d + x - t, d + y - t))
        t += n
    return r
def duree(S): return sum(e - d for _, d, e in S)
def ou(S, t):
    """(fichier, position) de l'instant t du montage"""
    for f, d, e in S:
        if t < e - d: return f, d + t
        t -= e - d
    return (S[-1][0], max(S[-1][1], S[-1][2] - .05)) if S else (None, 0)
def police():
    try: return subprocess.run(["fc-match", "-f", "%{file}", "sans:bold"], capture_output=True, text=True).stdout or None
    except OSError: return None
def rendre(S, sortie, voix=(), titre="", mo=None, hauteur=None, muet=False, suivi=lambda f: None, arret=lambda: False):
    """fabrique la vidéo : S = [(fichier, début, fin)], voix = [(fichier, instant)], mo = taille à ne pas dépasser"""
    if not S: raise Erreur("vide")
    I = {f: sonde(f) for f in {x[0] for x in S}}; T = duree(S); p = next((I[f] for f, _, _ in S if I[f]["video"]), dict(l=1280, h=720)); l, h = p["l"], p["h"]
    if hauteur and h > hauteur: l, h = l * hauteur / h, hauteur
    debit = None
    if mo:
        debit = mo * 8e6 * .93 / T - 104e3
        if debit < 90e3: raise Erreur("trop long")
        k = min(1, (debit / (30 * .045) / (l * h)) ** .5)   # moins de points quand la place manque : plus net qu'une image pleine de carrés
        l, h = l * k, h * k
    l, h = max(2, round(l / 2) * 2), max(2, round(h / 2) * 2); c = ["ffmpeg", "-hide_banner", "-v", "error", "-y"]; F = []; n = 0; Q = ""
    for i, (f, d, e) in enumerate(S):
        c += ["-ss", f"{d:.3f}", "-t", f"{e - d:.3f}", "-i", f]
        F.append(f"[{n}:v]scale={l}:{h}:force_original_aspect_ratio=decrease,pad={l}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30,format=yuv420p,setpts=PTS-STARTPTS[v{i}]" if I[f]["video"] else f"color=c=0x0b1030:s={l}x{h}:r=30:d={e - d:.3f},format=yuv420p[v{i}]")
        F.append((f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{e - d:.3f},asetpts=PTS-STARTPTS" if I[f]["son"] and not muet else f"anullsrc=r=48000:cl=stereo,atrim=0:{e - d:.3f}") + f"[a{i}]"); Q += f"[v{i}][a{i}]"; n += 1
    F.append(f"{Q}concat=n={len(S)}:v=1:a=1[v][a]"); v, a = "[v]", "[a]"; tmp = None
    if titre:
        tmp = tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False); tmp.write(titre); tmp.close(); q = police(); z = min(h // 11, int(l * 1.6 / max(8, max(map(len, titre.split("\n"))))))
        F.append(f"[v]drawtext=textfile={tmp.name}:expansion=none:{f'fontfile={q}:' if q else ''}fontsize={z}:fontcolor=white:borderw={max(2, z // 16)}:bordercolor=black@0.7:x=(w-text_w)/2:y=(h-text_h)/2:alpha='if(lt(t,0.4),t/0.4,if(lt(t,2.8),1,max(0,(3.4-t)/0.6)))':enable='lt(t,3.4)'[t]"); v = "[t]"
    V_ = [(f, t) for f, t in voix if t < T]
    if V_:
        for i, (f, t) in enumerate(V_): c += ["-i", f]; F.append(f"[{n}:a]aresample=48000,aformat=channel_layouts=stereo,highpass=f=70,afftdn=nr=10,adelay={int(t * 1000)}:all=1[w{i}]"); n += 1
        F.append("".join(f"[w{i}]" for i in range(len(V_))) + f"amix=inputs={len(V_)}:normalize=0:duration=longest,apad,atrim=0:{T:.3f},asplit=2[x][y]"); F.append("[a][x]sidechaincompress=threshold=0.02:ratio=8:attack=60:release=500[b];[b][y]amix=inputs=2:normalize=0:duration=first,alimiter=limit=0.95[m]"); a = "[m]"   # le son d'origine baisse quand tu parles
    c += ["-filter_complex", ";".join(F), "-map", v, "-map", a, "-t", f"{T:.3f}", "-c:v", "libx264", "-preset", "veryfast"]
    c += ["-b:v", str(int(debit)), "-maxrate", str(int(debit * 1.25)), "-bufsize", str(int(debit * 2))] if debit else ["-crf", "20"]
    part = os.path.splitext(sortie)[0] + ".part.mp4"; c += ["-c:a", "aac", "-b:a", "96k" if mo else "160k", "-movflags", "+faststart", "-progress", "pipe:1", part]
    try:
        with tempfile.TemporaryFile() as err:
            p = subprocess.Popen(c, stdout=subprocess.PIPE, stderr=err, stdin=subprocess.DEVNULL, text=True)
            for x in p.stdout:
                if x.startswith("out_time_us=") and x[12:].strip().isdigit(): suivi(min(1, int(x[12:]) / 1e6 / T))
                if arret(): p.kill()
            p.wait(); err.seek(0); e = err.read().decode("utf-8", "replace")
        if arret(): return None
        if p.returncode: raise Erreur(e[-400:])
        os.replace(part, sortie); return sortie
    finally:
        if tmp: os.remove(tmp.name)
        if os.path.exists(part): os.remove(part)
def image(f, t, cote=640):
    """une image de la vidéo, en octets PNG"""
    return subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(0, t):.3f}", "-i", f, "-frames:v", "1", "-vf", f"scale='min({cote},iw)':-2", "-f", "image2pipe", "-c:v", "png", "-"], capture_output=True).stdout
def enregistrer_voix(f): return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "pulse", "-i", "default", "-ac", "1", "-ar", "48000", f], stdin=subprocess.PIPE, start_new_session=True)
