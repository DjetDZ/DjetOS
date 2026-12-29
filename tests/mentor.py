import datetime as D, os, sys, tempfile; os.environ["HOME"] = tempfile.mkdtemp(); sys.path.insert(0, "files"); import djet_mentor as M, djet_lieux as X; M.F = "files/mentor.json"; X.F = "files/villes.gz"
L = M.donnees()["lecons"]
for l in L:
    for g in ("fr", "en", "es", "ar"):
        assert all(l[k].get(g) for k in ("titre", "texte", "indice")), (l["id"], g); s = l["solution"]; r = M.essayer(s[g] if isinstance(s, dict) else s, l["verifs"], g); assert r["reussi"], (l["id"], g, r)
    r = M.essayer(l["depart"], l["verifs"]); assert not r.get("reussi"), l["id"]
e = lambda c: M.essayer(c, [["vrai", "True"]]); assert (e("x = 1\nprint(y)")["erreur"], e("x = 1\nprint(y)")["ligne"]) == ("NameError", 2) and e("if 1\n  x")["erreur"] == "SyntaxError" and e("if 1:\nx=2")["erreur"] == "IndentationError" and e("while True: pass")["erreur"] == "Timeout" and e("a = 'x' * 10**9")["erreur"] == "MemoryError" and e("import sys; sys.exit()")["erreur"] == "SystemExit", e("a = 'x' * 10**9")
j = D.date(2026, 12, 1); p, n = M.ajouter("Histoire", M.lire_cartes("Marignan ; 1515\n- Prise de la Bastille : 14 juillet 1789\nrien\nchat = cat"), j); assert n == 3; C = M.a_revoir(p, jour=j); assert len(C) == 3
M.note(C[0]["id"], True, j); M.note(C[1]["id"], False, j); assert len(M.a_revoir(p, jour=j)) == 1 and len(M.a_revoir(p, jour=j + D.timedelta(1))) == 3
d = j
for k in range(5): d += D.timedelta(max(1, M.JOURS[k + 1])); M.note(C[0]["id"], True, d)
assert C[0]["id"] not in [c["id"] for c in M.a_revoir(p, jour=d + D.timedelta(80))] and M.paquets(d)[0]["sues"] == 1; M.ajouter("Histoire", [("Marignan", "1515 !")]); assert M.paquets()[0]["n"] == 3 and M.paquets()[0]["sues"] == 1
for k in (3, 2, 1): M.note(C[1]["id"], True, D.date(2027, 5, 10) - D.timedelta(k))
assert M.serie(D.date(2027, 5, 10)) == 3 and M.serie(D.date(2027, 5, 12)) == 0
assert M.juste("l'eté", "Été") and M.juste("cat", "the cat / the kitten") and M.juste("KITTEN", "the cat / the kitten") and not M.juste("", "x") and not M.juste("1516", "1515") and M.juste("went gone", "went, gone")
c = dict(M.capitales()); assert c["Algérie"] == "Alger" and c["Suisse"] == "Berne" and c["Chine"] == "Pékin" and len(c) == 62, len(c); assert dict(M.tables())["7 × 8"] == "56" and dict(M.verbes())["go (aller)"] == "went, gone"
class Faux:
    def plan(self, m, s): return {"cartes": [{"q": "Quand ?", "r": "en 1789"}, {"q": "Qui ?", "r": "Napoléon Bonaparte"}, {"q": "Où ?", "r": "à Paris"}]}
t = "La Révolution française commence en 1789 avec la prise de la Bastille, une prison située à Paris, le 14 juillet."; assert M.fabriquer(Faux(), t) == [("Quand ?", "en 1789"), ("Où ?", "à Paris")], M.fabriquer(Faux(), t)
M.retirer(p); assert M.paquets() == []; print("mentor :", len(L), "leçons en quatre langues, cartes et rappels justes")
