"""Le clic droit suit les mises à jour, sans rendre ce qui a été enlevé ni toucher aux actions personnelles."""
import os, sys, tempfile, xml.dom.minidom as X
T = tempfile.mkdtemp(); sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/files", "/usr/share/djetos"]; import djet_menus as M
def ok(t, v): print(("OK   " if v else "NON  ") + t); v or sys.exit(1)
a = lambda *I: '<?xml version="1.0" encoding="UTF-8"?>\n<actions>\n' + "".join(f"  <action>\n    <name>{i} é</name>\n    <unique-id>{i}</unique-id>\n  </action>\n" for i in I) + "</actions>\n"
ids = lambda f: [n.firstChild.data for n in X.parse(f).getElementsByTagName("unique-id")]
s = T + "/sys.xml"; f = T + "/Thunar/uca.xml"; open(s, "w").write(a("djetos-bulle", "djetos-tele", "djetos-greffier"))
ok("sans copie personnelle, rien à faire", M.complete(s, T) == [] and not os.path.exists(f))
os.mkdir(T + "/Thunar"); open(f, "w").write(a("17-1", "djetos-bulle")); ok("la nouvelle action arrive, l'ancienne enlevée ne revient pas", M.complete(s, T) == ["djetos-greffier"] and ids(f) == ["17-1", "djetos-bulle", "djetos-greffier"])
ok("une seule fois", M.complete(s, T) == [] and len(ids(f)) == 3); open(f, "w").write(a("17-1")); ok("ce qu'on enlève reste enlevé", M.complete(s, T) == [] and ids(f) == ["17-1"])
open(s, "w").write(a("djetos-bulle", "djetos-neuve")); ok("la suivante arrive aussi", M.complete(s, T) == ["djetos-neuve"] and ids(f) == ["17-1", "djetos-neuve"])
