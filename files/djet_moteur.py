"""Le moteur d'IA local, partagé par le cerveau et le double."""
import http.client, json, os, re, secrets, shutil, signal, socket, subprocess, sys, threading, time, zipfile
from djet_langue import tr, CODE
MOTEUR = "/usr/lib/djetos/ia/llama-server"; LIEUX = [os.path.expanduser("~/.local/share/djetos-ia"), "/usr/share/djetos-ia"]; CONTEXTE = 8192; MAXDOC = 16000
def memoire(): return int(re.search(r"MemTotal:\s*(\d+)", open("/proc/meminfo").read())[1]) / 1048576
def modele():
    c = os.path.expanduser("~/.config/djetos-ia"); pref = open(c).read().strip() if os.path.exists(c) else ""
    for n in ([pref] if pref else []) + ["grand", "petit"]:
        for d in LIEUX:
            if os.path.exists(f"{d}/{n}.gguf"): return f"{d}/{n}.gguf"
def consigne():
    l = {"en": "English", "es": "espagnol", "ar": "arabe"}.get(CODE, "français")
    e = subprocess.run(["djet-guetteur", "--texte"], capture_output=True, text=True).stdout.strip() if shutil.which("djet-guetteur") else ""
    return (f"Tu es l'assistant de DjetOS. Réponds en {l}, en tutoyant, avec des phrases courtes et claires. Réponds directement à la question avec tes connaissances générales, sans introduction. "
            "Si on te demande de corriger ou de traduire un texte, donne seulement le texte corrigé ou traduit. Si tu ne connais pas un fait précis ou récent, dis-le simplement et n'invente rien.\n"
            "À savoir, seulement si on t'en parle : tu fonctionnes sur l'ordinateur de l'utilisateur, sans Internet ; tu sais expliquer, écrire, corriger, traduire et résumer un document qu'on te joint ; tu ne peux pas agir sur l'ordinateur. "
            "DjetOS est un système Linux. Pour réparer une panne, l'utilisateur ouvre « La voix » ; pour installer un logiciel, la « Boutique DjetOS » ; pour copier ses fichiers, « Sauvegarder mes fichiers ». "
            f"Date : {time.strftime('%d/%m/%Y')}." + (f" État de l'ordinateur : {e}" if e else ""))
class Moteur:
    def __init__(self):
        s = socket.socket(); s.bind(("127.0.0.1", 0)); self.port = s.getsockname()[1]; s.close(); self.cle = secrets.token_hex(16); self.c = None
        n = max(1, len(os.sched_getaffinity(0)) // (2 if os.cpu_count() > 3 else 1))   # un fil par cœur réel
        self.p = subprocess.Popen(["nice", "-n", "5", MOTEUR, "-m", modele(), "--host", "127.0.0.1", "--port", str(self.port), "-c", str(CONTEXTE), "-np", "1", "-t", str(n), "--no-ui", "--jinja"], env={**os.environ, "LLAMA_API_KEY": self.cle}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    def pret(self, t=180):
        d = time.time()
        while time.time() - d < t and self.p.poll() is None:
            try:
                c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=2); c.request("GET", "/health"); ok = c.getresponse().status == 200; c.close()
                if ok: return True
            except OSError: pass
            time.sleep(.4)
        return False
    def plan(self, messages, schema):
        """une réponse complète qui respecte le schéma JSON"""
        self.c = c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=600)
        c.request("POST", "/v1/chat/completions", json.dumps({"messages": messages, "max_tokens": 700, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False}, "response_format": {"type": "json_schema", "json_schema": {"name": "plan", "strict": True, "schema": schema}}}), {"Content-Type": "application/json", "Authorization": "Bearer " + self.cle})
        r = c.getresponse(); d = r.read()
        if r.status != 200: raise RuntimeError(d[:300].decode(errors="replace"))
        return json.loads(json.loads(d)["choices"][0]["message"]["content"])
    def demande(self, messages):
        self.c = c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=600)
        c.request("POST", "/v1/chat/completions", json.dumps({"messages": messages, "stream": True, "max_tokens": 900, "temperature": .3, "top_p": .9, "repeat_penalty": 1.05, "chat_template_kwargs": {"enable_thinking": False}}), {"Content-Type": "application/json", "Authorization": "Bearer " + self.cle})
        r = c.getresponse()
        if r.status != 200: raise RuntimeError(r.read(300).decode(errors="replace"))
        for l in r:
            l = l.decode().strip()
            if not l.startswith("data: ") or l == "data: [DONE]": continue
            ch = json.loads(l[6:]).get("choices") or [{}]; t = ch[0].get("delta", {}).get("content")
            if t: yield t
    def coupe(self):
        try: self.c and self.c.sock and self.c.sock.shutdown(socket.SHUT_RDWR)
        except OSError: pass
    def ferme(self):
        if self.p.poll() is None: os.killpg(self.p.pid, signal.SIGTERM)
def document(f):
    b = f.lower()
    if b.endswith(".pdf"): t = subprocess.run(["pdftotext", "-layout", "-q", f, "-"], capture_output=True, text=True, errors="replace").stdout; t = re.sub(r" {3,}", "  ", t)
    elif b.endswith((".docx", ".odt")):
        with zipfile.ZipFile(f) as z: x = z.read("word/document.xml" if b.endswith("docx") else "content.xml").decode("utf-8", "replace")
        import html; t = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"</(?:w:p|text:p|text:h)>", "\n", x)))
    else:
        d = open(f, "rb").read(2_000_000)
        if b"\0" in d[:4000]: raise ValueError
        t = d.decode("utf-8", "replace")
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    if not t: raise ValueError
    return t[:MAXDOC], len(t) > MAXDOC
def raccourci(m):   # garde la consigne et les derniers échanges, dans la limite du modèle
    r, n = [], 0
    for x in reversed(m[1:]):
        n += len(x["content"])
        if n > 20000 and r: break
        r.insert(0, x)
    while r and r[0]["role"] != "user": r.pop(0)
    return [m[0]] + r
