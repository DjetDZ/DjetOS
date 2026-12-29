import datetime as D, os, sys, tempfile; os.environ["HOME"] = tempfile.mkdtemp(); sys.path.insert(0, "files"); import djet_tresor as t
N = D.date(2026, 12, 29); d = lambda j, m, a=2026: D.date(a, m, j)
P = [("EDF\nFacture du 02/12/2026\nN° client 6 001 234\nAbonnement HT 22,10 €\nConsommation HT 98,20 €\nTVA 28,20 €\nMontant total TTC 148,50 €\nMontant prélevé le 17/12/2026", "EDF", d(2, 12), 148.5, d(17, 12), "Énergie"),
 ("Orange\nVotre facture mobile\nDate : 5 décembre 2026\nTotal à payer 19,99 € TTC\nÀ régler avant le 20 décembre 2026", "Orange", d(5, 12), 19.99, d(20, 12), "Téléphone et Internet"),
 ("GARAGE MARTIN SARL\n12 rue des Vosges 90000 Belfort\nFacture n° F-2211 du 14/11/2026\nVidange 89,00\nPlaquettes 145,00\nTotal HT 234,00\nTVA 20% 46,80\nTotal TTC 280,80\nGarantie 2 ans", "GARAGE MARTIN SARL", d(14, 11), 280.8, None, "Voiture et transports"),
 ("Direction générale des Finances publiques\nAvis d'impôt 2026\nMontant à payer : 1 234,00 €\nDate limite de paiement : 15/09/2026", "Impôts", None, 1234.0, d(15, 9), "Impôts"),
 ("Amazon.fr\nFacture\nDate de la commande 28.11.2026\nSous-total : EUR 45,90\nTotal : EUR 45,90\nTotal payé 45,90 €", "Amazon", d(28, 11), 45.9, None, "Achats"),
 ("BULLETIN DE PAIE\nVOESTALPINE\nPériode du 01/11/2026 au 30/11/2026\nSalaire brut 2 310,45\nNet à payer avant impôt 1 822,10\nNet à payer 1 790,33 €", "VOESTALPINE", d(1, 11), 1790.33, None, "Salaire"),
 ("Acme Ltd\nInvoice date: 2026-12-01\nTotal due $1,250.00\nDue date 2026-12-31", "Acme Ltd", d(1, 12), 1250.0, d(31, 12), "Autres"), ("Bonjour, voici la recette des crêpes.", "x", None, None, None, "Autres")]
ko = []
for x, *v in P:
    r = t.lire_papier(x, "x.pdf", N); r = [r["emetteur"], r["date"], r["montant"], r["echeance"], r["categorie"]]
    if v[0] == "x": r[0] = "x"
    if r != v: ko.append((v, r))
assert not ko, "\n" + "\n".join(map(str, ko))
for s, v in {"1 234,56": 1234.56, "1.234,56": 1234.56, "1,234.56": 1234.56, "-12,30": -12.3, "+45.00": 45, "1 000": 1000, "": None}.items(): assert t.montant(s) == v, (s, t.montant(s))
A = "Compte 123\n\nDate;Date de valeur;Libellé;Débit;Crédit\n" + "".join(f"{j}/{m:02}/2026;{j}/{m:02}/2026;{l};{x};{y}\n" for m in (9, 10, 11, 12) for j, l, x, y in (("05", "PRLV SEPA NETFLIX.COM REF 88" + str(m), "13,99" if m < 12 else "15,99", ""), ("03", "PRLV SEPA FREE MOBILE", "19,99", ""), ("28", "VIR VOESTALPINE SALAIRE", "", "1 790,33"), ("12", f"CB CARREFOUR 1{m}/09 CARTE 4417", "82,10", ""), ("20", f"CB CARREFOUR 2{m}", "45,00", "")))
o = t.lire_releve(A.encode("cp1252")); assert len(o) == 20 and o[0] == (d(5, 9), "PRLV SEPA NETFLIX.COM REF 889", -13.99), o[:2]
assert t.importer(o) == 20 and t.importer(o) == 0; b = t.bilan("2026-12"); assert round(b["entrees"], 2) == 1790.33 and round(b["sorties"], 2) == 163.08, b; assert b["categories"][0] == ("Courses", 127.1)
s = t.abonnements(); assert [(x["nom"], x["montant"], x["avant"]) for x in s] == [("Free Mobile", 19.99, None), ("Netflix", 15.99, 13.99)], s
B = 'dateOp,dateVal,label,category,amount\n2026-12-01,2026-12-01,"BOULANGERIE PAUL, BELFORT",x,"-4,50"\n2026-12-02,2026-12-02,Remboursement ami,x,"20,00"\n'; assert t.lire_releve(B.encode()) == [(d(1, 12), "BOULANGERIE PAUL, BELFORT", -4.5), (d(2, 12), "Remboursement ami", 20.0)]
C = b"OFXHEADER:100\n<OFX><STMTTRN><TRNTYPE>DEBIT<DTPOSTED>20261203120000<TRNAMT>-12.00<FITID>1<NAME>CINEMA PATHE\n</STMTTRN><STMTTRN><DTPOSTED>20261204<TRNAMT>+5.5<NAME>X<MEMO>Y</STMTTRN></OFX>"; assert t.lire_releve(C) == [(d(3, 12), "CINEMA PATHE", -12.0), (d(4, 12), "X Y", 5.5)]
try: t.lire_releve(b"bonjour\nrien"); assert 0
except t.Illisible: pass
t.importer(t.lire_releve(C)); i = [x for x in t.bilan("2026-12")["operations"] if "PATHE" in x["libelle"]][0]["id"]; assert t.classer(i, "Loisirs") == 1; t.importer([(d(20, 12), "CB CINEMA PATHE 20/12", -9.0)]); assert [x["categorie"] for x in t.bilan("2026-12")["operations"] if "PATHE" in x["libelle"]] == ["Loisirs", "Loisirs"]
f = os.environ["HOME"] + "/f.pdf"; open(f, "wb").write(b"%PDF-x"); i = t.lire_papier(P[0][0], "f.pdf", N); k = t.ranger(f, i, P[0][0]); assert k and t.ranger(f, i) is None; c = t.cherche_papiers("edf 148")[0]["fichier"]; assert c.endswith("Papiers/2026/Énergie/2026-12-02 EDF 148,50 €.pdf") and os.path.exists(c) and os.path.exists(f), c
print("trésor :", len(P), "papiers et 4 formats de relevé compris")
