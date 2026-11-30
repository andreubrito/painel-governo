# Testa a versão do site (saida/site) com a folha de estilo real do site: o mesmo roteiro de teste_pagina.py, com --site.
import os, subprocess, sys
sys.exit(subprocess.call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "teste_pagina.py"), "--site"]))
