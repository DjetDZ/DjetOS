"""Le moteur de L'interprète, dans son propre processus : une ligne JSON reçue, une ligne rendue. Il s'arrête quand on ne lui parle plus.
Il fait tourner Bergamot dans JavaScriptCore, déjà là pour le navigateur : aucun logiciel en plus."""
import ctypes as C, gzip, json, os, signal, sys
ICI = os.path.dirname(os.path.abspath(__file__)) + "/interprete/"; P = C.c_void_p
class Moteur:
    def __init__(s):
        L = C.CDLL("libjavascriptcoregtk-4.1.so.0"); s.G = C.CDLL("libgobject-2.0.so.0"); s.GL = C.CDLL("libglib-2.0.so.0"); s.G.g_object_unref.argtypes = [P]; s.GL.g_free.argtypes = [P]
        def f(n, r, *a): x = getattr(L, "jsc_" + n); x.restype = r; x.argtypes = a; return x
        s.evalue = f("context_evaluate", P, P, C.c_char_p, C.c_ssize_t); s.exc = f("context_get_exception", P, P); s.exct = f("exception_to_string", P, P); s.vtxt = f("value_to_string", P, P); s.tab = f("value_new_typed_array", P, P, C.c_int, C.c_size_t); s.adr = f("value_typed_array_get_data", P, P, P); s.pose = f("context_set_value", None, P, C.c_char_p, P); s.c = f("context_new", P)()
        s.octets("octets", gzip.open(ICI + "bergamot.wasm.gz").read()); s.js(open(ICI + "moteur.js").read()); s.js(gzip.open(ICI + "bergamot.js.gz").read().decode())
        if s.js("String(pret)") != "true": raise RuntimeError(s.js("journal.join(' ')"))
    def txt(s, p): t = C.string_at(p).decode(); s.GL.g_free(p); return t
    def js(s, code):
        b = code.encode(); v = s.evalue(s.c, b, len(b)); e = s.exc(s.c)
        if e: raise RuntimeError(s.txt(s.exct(e)))
        t = s.txt(s.vtxt(v)); s.G.g_object_unref(v); return t
    def octets(s, nom, b): a = s.tab(s.c, 5, len(b)); C.memmove(s.adr(a, None), b, len(b)); s.pose(s.c, nom.encode(), a); s.G.g_object_unref(a)      # 5 : Uint8Array
    def repond(s, q):
        if "charge" in q:
            for i, f in enumerate(q["fichiers"]): s.octets(f"f{i}", open(f, "rb").read())
            s.js(f"charge({json.dumps(q['charge'])}, f0, f1, [{', '.join(f'f{i}' for i in range(2, len(q['fichiers'])))}]); " + " ".join(f"f{i} = null;" for i in range(len(q["fichiers"]))) + " 1"); return True
        if "oublie" in q: s.js(f"oublie({json.dumps(q['oublie'])}); 1"); return True
        return json.loads(s.js(f"traduit({json.dumps(q['cle'])}, {json.dumps(q['textes'])}, {json.dumps(bool(q.get('html')))})"))
def principal():
    sortie = os.fdopen(os.dup(1), "w", encoding="utf8"); os.dup2(2, 1); os.nice(5); signal.signal(signal.SIGINT, signal.SIG_IGN); m = None
    for l in sys.stdin:
        try: m = m or Moteur(); r = {"r": m.repond(json.loads(l))}
        except Exception as e: r = {"erreur": str(e)[:300]}
        sortie.write(json.dumps(r) + "\n"); sortie.flush()
        if "erreur" in r: sys.exit(3)                # après une erreur, sa mémoire n'est plus sûre
if __name__ == "__main__": principal()
