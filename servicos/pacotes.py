# servicos/pacotes.py
"""
Pacotes de serviço do GlobalSIM.

O enunciado permite guardar os pacotes em JSON/lista: são só 5 registros e não
constituem uma estrutura principal. Por isso a busca aqui é linear numa lista.

Base criada pelo Membro 2 (carregar/listar/buscar), usada na validação dos
clientes. O Membro 4 acrescenta neste mesmo arquivo pacote_cobre() e
recomendar(), usados na consulta integrada e no Planejador de Viagem.
"""

import json
import os

RAIZ_PROJETO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAMINHO_PACOTES = os.environ.get(
    "GLOBALSIM_PACOTES_JSON",
    os.path.join(RAIZ_PROJETO, "arquivos", "pacotes.json"),
)

_pacotes: list[dict] | None = None  # carregados uma única vez, na primeira utilização


def carregar_pacotes(caminho: str = CAMINHO_PACOTES) -> list[dict]:
    """Lê o pacotes.json (recarrega se chamado de novo) e devolve a lista de pacotes."""
    global _pacotes
    with open(caminho, "r", encoding="utf-8") as arquivo:
        _pacotes = json.load(arquivo)
    return listar_pacotes()


def listar_pacotes() -> list[dict]:
    """Todos os pacotes, ordenados pelo código (ex.: para o <select> da interface)."""
    if _pacotes is None:
        carregar_pacotes()
    return sorted(_pacotes, key=lambda p: p["codigo"])


def buscar_pacote(codigo) -> dict | None:
    """Pacote com esse código, ou None. Aceita o código como int ou texto ("102")."""
    try:
        codigo = int(codigo)
    except (TypeError, ValueError):
        return None
    for pacote in listar_pacotes():
        if pacote["codigo"] == codigo:
            return pacote
    return None
