"""Servidor local para conferir o site montado (imita as URLs limpas da Vercel).

Uso: python scripts/servir.py [porta] [pasta]   →   http://localhost:8000
"""
import http.server
import os
import sys
import urllib.parse

RAIZ = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "publico")


class Manipulador(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=RAIZ, **k)

    def send_head(self):
        caminho = self.path.split("?", 1)[0].split("#", 1)[0]
        if caminho.startswith("/api/"):
            self.send_error(404)
            return None
        local = os.path.join(RAIZ, urllib.parse.unquote(caminho).lstrip("/"))
        if caminho != "/" and not os.path.exists(local) and os.path.exists(local + ".html"):
            self.path = caminho + ".html" + (self.path[len(caminho):])
        elif caminho != "/" and not caminho.endswith("/") and os.path.isfile(os.path.join(local, "index.html")):
            self.path = caminho + "/index.html" + (self.path[len(caminho):])   # /congresso abre congresso/index.html, sem desvio
        elif caminho != "/" and not os.path.exists(local):
            self.path, self.falta = "/404.html", True   # a página de aviso vai com o código 404, como na Vercel
        return super().send_head()

    def send_response(self, code, message=None):
        super().send_response(404 if getattr(self, "falta", False) and code == 200 else code, message)
        self.falta = False

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    http.server.ThreadingHTTPServer(("127.0.0.1", porta), Manipulador).serve_forever()
