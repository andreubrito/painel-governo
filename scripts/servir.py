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
            return self.nao_achei()
        return super().send_head()

    def nao_achei(self):
        """Como a Vercel: a página 404.html, com o estado 404. Com estado 200, o recorte que não existe pareceria um JSON inválido."""
        pagina = open(os.path.join(RAIZ, "404.html"), "rb")
        self.send_response(404)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(os.fstat(pagina.fileno()).st_size))
        self.end_headers()
        return pagina

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    http.server.ThreadingHTTPServer(("127.0.0.1", porta), Manipulador).serve_forever()
