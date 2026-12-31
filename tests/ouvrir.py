"""Dans le système DjetOS : chaque sorte de fichier s'ouvre avec le logiciel attendu, et non avec un outil qui sait seulement la lire."""
import sys
from gi.repository import Gio
A = {"application/vnd.debian.binary-package": "djet-paquet", "application/vnd.appimage": "djet-paquet", "application/x-djetos-affiche": "pinceau", "text/plain": "mousepad", "text/markdown": "mousepad", "application/json": "mousepad", "image/jpeg": "ristretto", "image/png": "ristretto", "image/webp": "ristretto", "video/mp4": "vlc", "video/x-matroska": "vlc", "audio/mpeg": "djet-scene", "application/x-keepass2": "djet-clef", "application/pdf": "atril", "inode/directory": "thunar", "application/zip": "FileRoller", "text/html": "Epiphany", "application/epub+zip": "djet-bibliotheque", "x-scheme-handler/https": "Epiphany"}
if "legere" not in sys.argv: A |= {"application/vnd.oasis.opendocument.text": "libreoffice-writer", "application/vnd.openxmlformats-officedocument.wordprocessingml.document": "libreoffice-writer", "text/csv": "libreoffice-calc", "x-scheme-handler/mailto": "Evolution"}
M = [f"{t} : {i}" for t, v in A.items() for i in [(lambda a: a and a.get_id())(Gio.AppInfo.get_default_for_type(t, False))] if v not in (i or "")]
print("\n".join(M) or "ouvrir : chaque fichier va au bon logiciel"); sys.exit(bool(M))
