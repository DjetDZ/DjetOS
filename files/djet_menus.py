"""Clic droit dans les fichiers : le gestionnaire garde une copie personnelle de ses actions, qui ne suit pas les mises à jour.
À l'ouverture de session, les actions apparues depuis y sont ajoutées. Une action enlevée par la personne ne revient pas."""
import json, os, re, sys
SYS = "/etc/xdg/xdg-xfce/Thunar/uca.xml"; ANCIENNES = {"djetos-" + x for x in ("bulle", "nettoyer", "tresor", "telepathie", "tele", "copiste")}
def complete(systeme=SYS, maison=None):
    """rend la liste des actions ajoutées"""
    c = maison or os.path.expanduser("~/.config"); f = c + "/Thunar/uca.xml"; e = c + "/djetos-menus.json"
    A = {re.search(r"<unique-id>(.*?)</unique-id>", b)[1]: b for b in re.findall(r"<action>.*?</action>", open(systeme, encoding="utf8").read(), re.S) if "<unique-id>djetos-" in b}
    if not os.path.exists(f): return []             # pas de copie : le menu du système sert directement
    s = open(f, encoding="utf8").read(); la = set(re.findall(r"<unique-id>(djetos-.*?)</unique-id>", s))
    try: connues = set(json.load(open(e)))
    except (OSError, ValueError): connues = ANCIENNES
    N = [i for i in A if i not in la and i not in connues]
    if N and "</actions>" in s:
        i = s.rindex("</actions>"); s = s[:i] + "".join(f"  {A[n]}\n" for n in N) + s[i:]; open(f + ".neuf", "w", encoding="utf8").write(s); os.chmod(f + ".neuf", 0o600); os.replace(f + ".neuf", f)
    if connues != set(A) | la: json.dump(sorted(set(A) | la | connues), open(e, "w"))
    return N
if __name__ == "__main__": complete()
