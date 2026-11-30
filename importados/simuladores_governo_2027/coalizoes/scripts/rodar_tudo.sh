#!/bin/bash
# Refaz o simulador de coalizões do zero. Requer Python 3 com pandas, numpy, scipy e pyarrow, e acesso à internet.
# As etapas de download são incrementais: só baixam o que falta (e o ano corrente).
set -e
cd "$(dirname "$0")"
python3 01_baixar_camara.py 2001          # Dados Abertos da Câmara (≈1,2 GB)
python3 02_baixar_senado.py 1991          # API do Senado
python3 03_baixar_tse_eleitos.py          # eleitos em 2026 (TSE)
python3 05_baixar_camara_legado.py 1991 2022   # serviço legado da Câmara (lento: ≈1 h)
python3 06_baixar_wiki_gabinetes.py       # listas de gabinete
python3 08_baixar_orcamento_siop.py 2000  # orçamento (SIOP)
python3 13_governadores_eleitos.py
python3 04_processar_camara.py
python3 16_processar_camara_legado.py
python3 07_processar_senado.py
python3 09_gabinetes_bruto.py             # requer dados/bruto/presidencia/ministerios-lula.txt (pdftotext do PDF oficial)
python3 10_gabinetes.py
python3 11_orcamento.py
python3 12_composicao_2027.py
python3 14_modelo_camara.py
python3 15_modelo_senado.py
python3 14b_efeito_e_choques.py
python3 17_panorama.py
python3 18_exportar_dados_site.py
python3 19_montar_site.py --nav ../site/nav_site.html
python3 20_comissoes.py                   # página "Comissões e blocos": usa dados/bruto/comissoes/ (ver README) e as taxas do simulador
python3 21_montar_comissoes.py
echo "Pronto: saida/Simulador_de_Coalizoes_2027.html, saida/Comissoes_e_Blocos_2027.html e saida/site/"
