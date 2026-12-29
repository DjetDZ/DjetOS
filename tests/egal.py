#!/usr/bin/python3
"""L'égal : quand cliquer sans appuyer, la grille à chiffres et les mots compris."""
import importlib.machinery, importlib.util, os, sys, types
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, R + "/files")
import djet_egal as E
S = E.Sejour(1.0); assert S.pas(10, 10, 0) == 0 and S.pas(10, 10, 9) == 0, "un pointeur jamais bougé ne clique pas"
S.pas(200, 200, 10); a = S.pas(203, 198, 10.5); assert .4 < a < .6, a   # un petit tremblement ne remet pas à zéro
assert S.pas(202, 200, 11.01) == 2; assert S.pas(202, 200, 14) == 0, "un seul clic par arrêt"
S.pas(400, 200, 15); assert S.pas(500, 200, 15.9) == 0 and S.pas(500, 200, 16.5) < 1, "en mouvement, pas de clic"
r = (0, 0, 900, 900); assert E.case(r, 1) == (0, 0, 300, 300) and E.case(r, 6) == (600, 300, 300, 300) and E.case(E.case(r, 5), 9) == (500, 500, 100, 100)
l = importlib.machinery.SourceFileLoader("egal", R + "/files/djet-egal"); m = types.ModuleType("egal"); m.__file__ = l.path; exec(compile(l.get_data(l.path), l.path, "exec"), m.__dict__)
assert m.mots("cinq trois euh clique") == ["5", "3", "clic"] and m.mots("nine open", "en") == ["9", "double"] and m.mots("uno menú terminado", "es") == ["1", "droit", "fin"]
for D in m.MOTS.values(): assert sorted(D[0].values()) == list("123456789") and set(D[1].values()) == {"clic", "double", "droit", "retour", "fin"}
print("L'égal : tout est bon")
