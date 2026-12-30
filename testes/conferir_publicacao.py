"""Confere a publicação sem publicar nada: um comando de mentira fica no lugar da linha de comando da Vercel.

Uso: python testes/conferir_publicacao.py
Sai com código 1 se alguma regra falhar.

1. As fotos e os mapas só saem do pacote do site quando estão no ar, iguais, no segundo projeto. O que é novo ou mudou fica no pacote, e se
   algo falha fica tudo (scripts/imagens.py).
2. O programa do login só fica fora do pacote com a certeza de que o login está desligado (scripts/publicar.sh).
3. O registro da rotina, que qualquer pessoa lê, diz só o resultado, com sucesso e com falha.
"""
import http.server
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import imagens  # noqa: E402

VERCEL = r'''#!/usr/bin/env python3
import os, pathlib, shutil, sys
a, e = sys.argv[1:], os.environ
assert e["VERCEL_TOKEN"] in " ".join(a), "sem o token"
saida = pathlib.Path(".vercel/output")
if a[0] == "pull":
    pathlib.Path(".vercel").mkdir(exist_ok=True)
    pathlib.Path(".vercel/.env.production.local").write_text('AUTH_JWT_SECRET=""\n' if e["LOGIN"] == "no arquivo" else 'OUTRA="1"\n')
elif a[0] == "build":
    shutil.rmtree(saida, ignore_errors=True)
    shutil.copytree(e["MODELO"], saida)
elif a[:2] == ["env", "ls"]:
    if e["LOGIN"] == "sem resposta":
        sys.exit("Error: not authorized")
    print("Environment Variables found for exemplo" if e["LOGIN"] != "nenhuma" else "No Environment Variables found for exemplo", file=sys.stderr)
    print("OUTRA  Encrypted  Production" + ("\nAUTH_JWT_SECRET  Encrypted  Production" if e["LOGIN"] == "ligado" else "") if e["LOGIN"] != "nenhuma" else "")
elif a[0] == "deploy":
    assert {"--prebuilt", "--prod", "--archive=tgz"} <= set(a), a
    das_imagens = e["VERCEL_PROJECT_ID"] == e["PROJETO_IMAGENS"]
    print("Aliased https://novo.exemplo.com.br", file=sys.stderr)
    if e["FALHA"] == ("imagens" if das_imagens else "site"):
        sys.exit("Error: Too many requests - try again in 1 day. Veja novo.exemplo.com.br")
    destino = pathlib.Path(e["NO_AR"] if das_imagens else e["PUBLICADO"])
    shutil.rmtree(destino, ignore_errors=True)
    shutil.copytree(saida / "static" if das_imagens else saida, destino)
    with open(e["ENVIOS"], "a") as f:
        f.write("imagens\n" if das_imagens else "site\n")
else:
    sys.exit(f"comando inesperado: {a}")
'''


class Quieto(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def main():
    erros = []

    def confere(certo, o_que, visto=""):
        print(("ok     " if certo else "FALHA  ") + o_que + ("" if certo else f": {visto}"))
        if not certo:
            erros.append(o_que)

    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        modelo, no_ar, publicado, envios, bin_, casa = (t / x for x in ("modelo", "no_ar", "publicado", "envios", "bin", "casa"))
        for p in (modelo / "static/recortes/fotos/pref", modelo / "static/recortes/carta/8", modelo / "functions/api/auth", modelo / "functions/api/admin", no_ar, bin_, casa):
            p.mkdir(parents=True)
        for i in range(20):
            (modelo / f"static/recortes/fotos/pref/{i}.avif").write_bytes(os.urandom(300))
            (modelo / f"static/recortes/carta/8/{i}.json").write_text(f'{{"q":{i}}}')
        (modelo / "static/recortes/capa.json").write_text("{}")
        (modelo / "functions/api/auth/x.js").write_text("login")
        (modelo / "functions/api/admin/x.js").write_text("admin")
        (modelo / "config.json").write_text('{"version":3}')
        (bin_ / "vercel").write_text(VERCEL)
        (bin_ / "vercel").chmod(0o755)
        (casa / "scripts").symlink_to(RAIZ / "scripts")
        servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), lambda *a: Quieto(*a, directory=str(no_ar)))
        threading.Thread(target=servidor.serve_forever, daemon=True).start()

        def publica(login="desligado", falha=""):
            envios.write_text("")
            shutil.rmtree(publicado, ignore_errors=True)
            r = subprocess.run(["bash", "scripts/publicar.sh"], cwd=casa, capture_output=True, text=True, env={
                **os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "VERCEL_TOKEN": "de-mentira", "VERCEL_ORG_ID": "x", "VERCEL_PROJECT_ID": "site",
                "PROJETO_IMAGENS": imagens.PROJETO, "PAINEL_IMAGENS": f"http://127.0.0.1:{servidor.server_port}", "MODELO": str(modelo), "NO_AR": str(no_ar),
                "PUBLICADO": str(publicado), "ENVIOS": str(envios), "LOGIN": login, "FALHA": falha})
            rec = publicado / "static/recortes"
            return {"codigo": r.returncode, "registro": r.stdout + r.stderr, "envios": envios.read_text().split(), "login": (publicado / "functions/api/auth").exists(), "admin": (publicado / "functions/api/admin/x.js").exists(),
                    "no_pacote": sorted(f.relative_to(rec).as_posix() for f in rec.rglob("*") if f.is_file()) if rec.exists() else None}

        r = publica()
        confere(r["codigo"] == 0 and r["envios"] == ["imagens", "site"] and r["no_pacote"] == ["capa.json"], "na primeira vez, as imagens vão ao segundo projeto e saem do pacote do site", r)
        confere(not r["login"] and r["admin"], "com o login desligado, o programa dele fica fora do pacote, e o da página admin vai", r)
        confere("publicado" in r["registro"] and "exemplo.com" not in r["registro"] and "de-mentira" not in r["registro"], "o registro diz que publicou, sem endereço e sem o token", r)
        (modelo / "static/recortes/fotos/pref/3.avif").write_bytes(b"prefeito novo")
        (modelo / "static/recortes/fotos/pref/99.avif").write_bytes(b"cidade nova")
        r = publica(login="nenhuma")
        confere(r["envios"] == ["site"] and r["no_pacote"] == ["capa.json", "fotos/pref/3.avif", "fotos/pref/99.avif"], "a foto que mudou e a nova vão no pacote do site, sem publicar as outras de novo", r)
        confere(not r["login"], "sem variável nenhuma no projeto, o programa do login também fica fora", r)
        (modelo / "static/recortes/carta/8/grande.json").write_bytes(os.urandom(imagens.LIMITE + 1))
        r = publica(login="ligado")
        confere(r["envios"] == ["imagens", "site"] and r["no_pacote"] == ["capa.json"], "quando muda muito, o segundo projeto é publicado de novo", r)
        confere(r["login"], "com o login ligado, o programa dele vai no pacote", r)
        r = publica(login="sem resposta")
        confere(r["codigo"] == 0 and r["login"], "sem a lista de variáveis, o programa do login vai no pacote", r)
        confere(publica(login="no arquivo")["login"], "variável do login só no arquivo baixado da Vercel: o programa vai")
        tudo = sorted(f.relative_to(modelo / "static/recortes").as_posix() for f in (modelo / "static/recortes").rglob("*") if f.is_file())
        (no_ar / "recortes/fotos/pref/7.avif").write_bytes(b"outra coisa")
        for f in (no_ar / "recortes").rglob("*"):   # a amostra é sorteada: aqui, qualquer uma que saia está trocada
            if f.is_file():
                f.write_bytes(b"outra coisa")
        r = publica()
        confere(r["codigo"] == 0 and r["envios"] == ["site"] and r["no_pacote"] == tudo and "::warning::" in r["registro"], "se o que está no ar não é o que a lista diz, tudo fica no pacote, com aviso", {**r, "no_pacote": len(r["no_pacote"] or [])})
        shutil.rmtree(no_ar)
        no_ar.mkdir()
        r = publica(falha="imagens")
        confere(r["codigo"] == 0 and r["envios"] == ["site"] and r["no_pacote"] == tudo and "::warning::" in r["registro"], "se o segundo projeto não pode ser publicado, tudo fica no pacote, com aviso", {**r, "no_pacote": len(r["no_pacote"] or [])})
        r = publica(falha="site")
        confere(r["codigo"] == 1 and "Too many requests" in r["registro"] and "exemplo.com" not in r["registro"] and "de-mentira" not in r["registro"], "se a publicação do site falha, o registro traz a mensagem, sem os endereços, e a rotina falha", r)
        servidor.shutdown()

    ler = lambda f: (RAIZ / ".github/workflows" / f).read_text(encoding="utf-8")
    guarda = re.findall(r"path: \|\n((?: +dados/\S+\n)+) +key: painel-dados-", ler("rotina.yml") + ler("imagens.yml"))
    confere(len(guarda) == 3 and len({tuple(g.split()) for g in guarda}) == 1, "as duas rotinas leem o mesmo dado guardado", guarda)
    versoes = set(re.findall(r"vercel@[\d.]+", ler("rotina.yml") + ler("imagens.yml")))
    confere(len(versoes) == 1, "a mesma versão da linha de comando da Vercel nos dois fluxos", versoes)
    print(f"\n{len(erros)} falhas" if erros else "\npublicação conferida")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
