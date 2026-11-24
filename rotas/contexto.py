"""
Acesso às estruturas globais do app.py a partir dos Blueprints.

O app.py recria tabela_paises, arvore_clientes e grafo_rede nas funções
carregar_*() (inclusive nos testes). Por isso os Blueprints não guardam uma
referência fixa: pedem as estruturas ATUAIS a cada requisição, por meio de
funções que o app.py registra em app.config.
"""

from flask import current_app


def estruturas():
    """Devolve {"tabela": ..., "arvore": ..., "grafo": ...} atuais."""
    return current_app.config["OBTER_ESTRUTURAS"]()


def salvar_rede():
    current_app.config["SALVAR_REDE"]()
