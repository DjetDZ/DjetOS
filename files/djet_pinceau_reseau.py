"""Un calcul, puis s'en va : djet_pinceau_reseau.py fond|leger|gomme MODELE DOSSIER. Lit i.bmp (et m.bmp), écrit o.bmp."""
import sys, numpy as np, onnxruntime as O
from PIL import Image
quoi, modele, d = sys.argv[1:4]; o = O.SessionOptions(); o.log_severity_level = 3; o.enable_cpu_mem_arena = False; S = O.InferenceSession(modele, o, providers=["CPUExecutionProvider"]); i = Image.open(d + "/i.bmp").convert("RGB"); E = [x.name for x in S.get_inputs()]
if quoi == "gomme": y = S.run(None, {"image": np.asarray(i).transpose(2, 0, 1)[None], "mask": np.asarray(Image.open(d + "/m.bmp").convert("L"))[None, None]})[0]; Image.fromarray(y[0].transpose(1, 2, 0).astype(np.uint8)).save(d + "/o.bmp")
else:
    n, m, e = (1024, (.5, .5, .5), (1, 1, 1)) if quoi == "fond" else (320, (.485, .456, .406), (.229, .224, .225)); x = np.asarray(i.resize((n, n), Image.LANCZOS), np.float32) / 255; y = S.run(None, {E[0]: ((x - np.array(m, np.float32)) / np.array(e, np.float32)).transpose(2, 0, 1)[None].astype(np.float32)})[0].squeeze(); y = (y - y.min()) / max(1e-6, y.max() - y.min()); Image.fromarray((y * 255).astype(np.uint8)).resize(i.size, Image.BICUBIC).save(d + "/o.bmp")
