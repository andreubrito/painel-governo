"""Coletores do Painel de Governo: um módulo por fonte pública.

Cada coletor grava em dados/base/<fonte>/ e devolve um resumo (volume, avisos).
Uma fonte que falha não derruba as outras: quem orquestra é pipeline.py.
"""
