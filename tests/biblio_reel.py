"""La bibliothèque avec le vrai Internet : liste Gutenberg, un livre, une petite encyclopédie"""
import os, sys, tempfile
if __name__ == "__main__":
    os.environ["HOME"] = tempfile.mkdtemp(); sys.path.insert(0, "files"); import djet_biblio as B
    B.prend_liste(); r = B.gratuits("verne"); print(len(r), "livres de Verne,", sum(len(v) for k, v in B._L.items() if k == "fr"), "en français"); assert len(r) > 20 and not B.gratuits("albert camus")
    l = B.Epub(B.prend_livre(r[0][0], r[0][1])); print(l.titre, l.auteur, len(l.pages)); assert "Verne" in l.auteur and l.pages and l.couverture()
    for c in B.CODES: n = len(B.catalogue_zim(c)); print("encyclopédies", c, n); assert n > 1
    C = B.catalogue_zim("fr"); assert any(x[0] == "wikipedia_fr_all" for x in C); E = B.Encyclopedie(B.prend_zim(min((x for x in C if x[0].startswith("wikipedia")), key=lambda x: x[3])[4])); R = E.cherche("énergie"); print(E.titre, R[:3]); assert R and E.page(R[0][1])[1] == "text/html" and E.accueil() and E.page(E.hasard())
    print("bibliothèque : vraies sources justes")
