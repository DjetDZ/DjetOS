# le guetteur face à des disques malades (réponses au format smartctl -j)
import re
s = open("files/djet-guetteur").read(); m = re.search(r"def smart\(j\):.*?\n(?=def releve)", s, re.S)[0]; exec(m)
def ata(*t, ok=True): return {"smart_status": {"passed": ok}, "ata_smart_attributes": {"table": [{"id": i, "raw": {"value": v}} for i, v in t]}}
def nv(**k): return {"smart_status": {"passed": True}, "nvme_smart_health_information_log": {"critical_warning": 0, "available_spare": 100, "available_spare_threshold": 10, "percentage_used": 3, "media_errors": 0, **k}}
CAS = [(ata((5, 0), (197, 0)), 0), (ata((5, 12)), 1), (ata((197, 8)), 2), (ata((5, 0)), 0), (ata((5, 0), ok=False), 2), (nv(), 0), (nv(percentage_used=94), 1), (nv(media_errors=2), 2), (nv(critical_warning=4), 2), (nv(available_spare=5), 2)]
for j, n in CAS: assert smart(j)[0] == n, (j, smart(j))
assert smart({}) is None
print("guetteur :", len(CAS) + 1, "cas bons")
