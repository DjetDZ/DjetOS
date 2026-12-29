"""La bouée : codes, et filtre qui protège la souris et le clavier de la personne aidée"""
import struct, sys; sys.path.insert(0, "files")
import djet_bouee as B
for _ in range(200): c = B.nouveau(); assert len(c) == 10 and c[0] != "0" and B.lire_code(B.joli(c)) == c
assert B.lire_code(" 48.29-13 07 75") == "4829130775" and B.lire_code("٤٨٢٩١٣٠٧٧٥") == "4829130775" and not B.lire_code("482913077") and not B.lire_code("0829130775")
assert "\u202e" not in B.propre("Banque\u202e\n", 40)
A = b"RFB 003.008\n\1\1"; touche = lambda k, bas=1: struct.pack(">BBHI", 4, bas, 0, k); souris = lambda x, y, b=0: struct.pack(">BBHH", 5, b, x, y); image = struct.pack(">BBHHHH", 3, 1, 0, 0, 9, 9); enc = struct.pack(">BBHii", 2, 0, 2, 7, 16); colle = struct.pack(">BxxxI", 6, 3) + b"abc"
f = B.Filtre(); assert f.passe(A + enc + image) == A + enc + image
assert f.passe(touche(97) + souris(5, 5, 1) + image + colle) == image                      # sans accord, seules les demandes d'image passent
f.donne(True); assert f.passe(touche(97) + souris(5, 6, 1) + colle + image) == touche(97) + souris(5, 6, 1) + image   # le presse-papiers jamais
assert f.donne(False) == touche(97, 0) + souris(5, 6)                                       # reprise : tout est relâché
assert f.passe(touche(98) + souris(7, 7)) == b""
g = B.Filtre(); tout = b"".join(g.passe(bytes([x])) for x in A + enc + touche(97) + image); assert tout == A + enc + image   # octet par octet
for mauvais in (b"\xfa\0\0\0", b"\xff\0" + bytes(10), struct.pack(">BxxxI", 6, 1 << 30)):
    h = B.Filtre(); h.passe(A)
    try: h.passe(mauvais); assert 0, mauvais
    except B.Triche: pass
for debut in (b"RFB 003.003\n", b"RFB 003.008\n\2"):
    try: B.Filtre().passe(debut); assert 0, debut
    except B.Triche: pass
print("bouée : codes et filtre justes")
