"""Servidor local para conferir o site montado (imita a Vercel: URLs limpas, nome de arquivo e cabeçalhos do vercel.json).

Uso: python scripts/servir.py [porta] [pasta]   →   http://localhost:8000
"""
import http.server
import json
import os
import re
import sys
import urllib.parse

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAIZ = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(REPO, "publico")
with open(os.path.join(REPO, "vercel.json"), encoding="utf-8") as f:
    REGRAS = [(re.compile(r["source"]), r["headers"]) for r in json.load(f)["headers"]]


class Manipulador(http.server.SimpleHTTPRequestHandler):
    pedido = "/"   # o endereço como o navegador pediu

    def __init__(self, *a, **k):
        super().__init__(*a, directory=RAIZ, **k)

    def end_headers(self):
        """A Vercel manda em todo arquivo o nome dele, sem o .html que tirou do endereço, e as regras do vercel.json valem por cima."""
        nome = os.path.basename(self.pedido)
        cab = {"Content-Disposition": f'inline; filename="{nome}"' if nome else "inline"}
        for regra, cabecalhos in REGRAS:
            if regra.fullmatch(self.pedido):
                cab.update((c["key"], c["value"]) for c in cabecalhos)
        for chave, valor in cab.items():
            self.send_header(chave, valor)
        super().end_headers()

    def send_head(self):
        caminho = self.path.split("?", 1)[0].split("#", 1)[0]
        self.pedido = urllib.parse.unquote(caminho)
        if caminho == "/api/auth/me":   # aqui não há login: a página ouve o mesmo que ouviria do site sem as variáveis dele
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", "16")
            self.end_headers()
            self.wfile.write(b'{"ligado":false}')
            return None
        if caminho.startswith("/api/"):
            self.send_error(404)
            return None
        local = os.path.join(RAIZ, self.pedido.lstrip("/"))
        if caminho.endswith(".html") and os.path.isfile(local):   # a Vercel desvia o endereço com .html para o limpo
            limpo = caminho[:-5]
            limpo = (limpo[:-6] or "/") if limpo.endswith("/index") else limpo
            self.send_response(308)
            self.send_header("Location", limpo + self.path[len(caminho):])
            self.send_header("Content-Length", "0")
            self.end_headers()
            return None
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
