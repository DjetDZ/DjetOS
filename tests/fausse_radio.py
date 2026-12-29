"""Une radio et un podcast factices pour essayer La scène : python3 fausse_radio.py SON.mp3 PORT"""
import http.server, socketserver, sys, time
B = open(sys.argv[1], "rb").read(); P = int(sys.argv[2])
class S(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path == "/radio":
            self.send_response(200); self.send_header("Content-Type", "audio/mpeg"); self.send_header("icy-metaint", "16000"); self.send_header("icy-name", "Radio Essai"); self.end_headers(); i = 0; n = 0
            try:
                while True:
                    c = b"".join(B[(i + k) % len(B):(i + k) % len(B) + 1] for k in range(16000)); i = (i + 16000) % len(B); t = b"StreamTitle='Artiste %d - Chanson %d';" % (n // 4, n // 4); t += b"\0" * (-len(t) % 16); self.wfile.write(c + bytes([len(t) // 16]) + t); n += 1; n > 6 and time.sleep(.8)
            except OSError: return
        elif self.path == "/feed.xml":
            u = f"http://127.0.0.1:{P}"; self.send_response(200); self.send_header("Content-Type", "application/rss+xml"); self.end_headers(); self.wfile.write(('<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd"><channel><title>Podcast d’essai</title><itunes:author>DjetOS</itunes:author><description>Un &lt;b&gt;faux&lt;/b&gt; podcast</description>' + "".join(f'<item><title>Épisode {i}</title><guid>e{i}</guid><pubDate>{time.strftime("%a, %d %b %Y 08:00:00 +0000", time.gmtime(time.time() - i * 86400))}</pubDate><itunes:duration>{len(B) // 16000}</itunes:duration><enclosure url="{u}/e{i}.mp3" type="audio/mpeg" length="{len(B)}"/><description>Résumé {i}</description></item>' for i in (1, 2, 3)) + "</channel></rss>").encode())
        elif self.path.startswith("/e"):
            a = int((self.headers.get("Range") or "bytes=0-").split("=")[1].split("-")[0] or 0); self.send_response(206 if "Range" in self.headers else 200); self.send_header("Content-Type", "audio/mpeg"); self.send_header("Accept-Ranges", "bytes"); self.send_header("Content-Length", str(len(B) - a)); a < len(B) and "Range" in self.headers and self.send_header("Content-Range", f"bytes {a}-{len(B) - 1}/{len(B)}"); self.end_headers()
            try: self.wfile.write(B[a:])
            except OSError: pass
        else: self.send_error(404)
class T(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; allow_reuse_address = True
T(("127.0.0.1", P), S).serve_forever()
