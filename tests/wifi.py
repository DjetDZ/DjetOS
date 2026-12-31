"""le tri des pilotes Wi-Fi ne laisse aucune carte sans pilote"""
import os, sys; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../outils")); import wifi as W
n = lambda k, *v: [f"iwlwifi-{k}-{x}.ucode.zst" for x in v]; T = lambda f, *m: W.trop(f, [dict(x) for x in m]); A = ("iwlwifi-a", "")
assert T(n("a", 66, 72, 77, 89), {A: 100}) == n("a", 66, 72); assert T(n("a", 66, 72, 77, 89), {A: 77}) == n("a", 66); assert T(n("a", 66, 72, 77, 89), {A: 72}) == []
assert T(n("a", 66, 72, 77), {A: 100}, {A: 66}) == []; assert T(n("a", 66, 72, 77), {}) == [] == T(n("a", 66, 72, 77)); assert T(n("a", 66), {A: 100}) == []
f = n("b", 90, 91, 92) + ["iwlwifi-b-c101.ucode.zst", "iwlwifi-b.pnvm.zst"]; assert T(f, {("iwlwifi-b", ""): 100}) == n("b", 90); print("wifi : aucune carte oubliée")
