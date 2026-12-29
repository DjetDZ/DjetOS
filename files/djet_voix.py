"""Écouter (Vosk) et parler (Piper), sans Internet."""
import ctypes, json, locale, os, subprocess
LIEUX = ["/usr/share/djetos-voix", os.path.expanduser("~/.local/share/djetos-voix")]
VOIX = {"fr": "siwis.onnx", "en": "en.onnx", "es": "es.onnx", "ar": "ar.onnx"} | {c: c + ".onnx" for c in ("de", "it", "pt", "nl", "pl")}   # turc : pas de voix naturelle libre, la voix de secours lit
def lieu(): return next((d for d in LIEUX if os.path.exists(d + "/libvosk.so")), None)
def oreille(c="fr"): return next((f"{d}/{c}" for d in LIEUX if any(os.path.exists(f"{d}/{c}/{x}final.mdl") for x in ("am/", ""))), None)
def bouche(c="fr"): return next((f"{d}/{VOIX[c]}" for d in LIEUX if c in VOIX and os.path.exists(f"{d}/{VOIX[c]}") and any(os.path.isdir(x + "/py") for x in LIEUX)), None)
def manque(c="fr"):
    """les téléchargements qu'il faut encore pour parler et écouter dans cette langue"""
    return ([] if lieu() and oreille() and bouche() else ["voix"]) + ([] if c == "fr" or oreille(c) and (bouche(c) or c not in VOIX) else ["voix-" + c])
class Oreille:
    """moteur partagé ; ecoute() rend un reconnaisseur, guidé par une liste de phrases s'il y en a une"""
    def __init__(self, langue="fr"):
        locale.setlocale(locale.LC_NUMERIC, "C")   # sinon le moteur écrit « 0,98 » en français, ce que JSON refuse
        d = lieu(); l = self.l = ctypes.CDLL(d + "/libvosk.so"); P, S, F, I = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_float, ctypes.c_int
        for n, r, a in (("set_log_level", None, [I]), ("model_new", P, [S]), ("recognizer_new", P, [P, F]), ("recognizer_new_grm", P, [P, F, S]), ("recognizer_set_words", None, [P, I]), ("recognizer_accept_waveform", I, [P, S, I]), ("recognizer_result", S, [P]), ("recognizer_partial_result", S, [P]), ("recognizer_final_result", S, [P]), ("recognizer_free", None, [P])):
            f = getattr(l, "vosk_" + n); f.restype = r; f.argtypes = a
        l.vosk_set_log_level(-1); self.m = l.vosk_model_new(oreille(langue).encode())
        if not self.m: raise RuntimeError("modèle de voix illisible")
    def ecoute(self, phrases=None):
        l, o = self.l, self
        class R:
            def __init__(s): s.p = l.vosk_recognizer_new_grm(o.m, 16000, json.dumps(phrases, ensure_ascii=False).encode()) if phrases else l.vosk_recognizer_new(o.m, 16000); l.vosk_recognizer_set_words(s.p, 1)
            def donne(s, b): return l.vosk_recognizer_accept_waveform(s.p, b, len(b)) > 0
            def _j(s, f): locale.setlocale(locale.LC_NUMERIC, "C"); return json.loads(getattr(l, "vosk_recognizer_" + f)(s.p).decode())
            def texte(s): return s._j("result").get("text", "")
            def partiel(s): return s._j("partial_result").get("partial", "")
            def fin(s): return s._j("final_result")
            def __del__(s): l.vosk_recognizer_free(s.p)
        return R()
def dire(t, langue="fr"):
    """parle avec la voix naturelle, ou la voix de secours ; rend le processus"""
    if bouche(langue): return subprocess.Popen(["djet-dire", "--langue", langue, t], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    return subprocess.Popen(["spd-say", "-w", "-l", langue, t])
