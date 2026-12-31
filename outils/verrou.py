"""traduit l'écran verrouillé du nouvel affichage (gtklock) : files/verrou/LANGUE.mo"""
import os, struct
K = ("Caps Lock is on", "Login failed", "Password:", "Unlock")
T = {"fr": ("Les majuscules sont bloquées", "Ce n'est pas le bon mot de passe", "Mot de passe :", "Déverrouiller"),
     "es": ("Las mayúsculas están bloqueadas", "La contraseña no es correcta", "Contraseña:", "Desbloquear"),
     "it": ("Il blocco maiuscole è attivo", "La password non è corretta", "Password:", "Sblocca"),
     "pt": ("As maiúsculas estão bloqueadas", "A palavra-passe não está certa", "Palavra-passe:", "Desbloquear"),
     "nl": ("Caps Lock staat aan", "Dat is niet het juiste wachtwoord", "Wachtwoord:", "Ontgrendelen"),
     "pl": ("Caps Lock jest włączony", "To nie jest właściwe hasło", "Hasło:", "Odblokuj"),
     "tr": ("Caps Lock açık", "Parola doğru değil", "Parola:", "Kilidi aç"),
     "ar": ("مفتاح الأحرف الكبيرة مفعّل", "كلمة السر غير صحيحة", "كلمة السر:", "فتح القفل")}
def mo(d):
    d = {"": "Content-Type: text/plain; charset=UTF-8\n", **d}; k = sorted(d); a = [x.encode() for x in k]; b = [d[x].encode() for x in k]; n = len(k); o = 28 + 16 * n; r = [b"", b""]; tete = []
    for L in (a, b):
        for x in L: tete.append((len(x), o)); r[0] += x + b"\0"; o += len(x) + 1
    return struct.pack("<7I", 0x950412de, 0, n, 28, 28 + 8 * n, 0, 28 + 16 * n) + b"".join(struct.pack("<2I", *t) for t in tete) + r[0]
if __name__ == "__main__":
    D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../files/verrou"); os.makedirs(D, exist_ok=True)
    for l, v in T.items(): open(f"{D}/{l}.mo", "wb").write(mo(dict(zip(K, v))))
