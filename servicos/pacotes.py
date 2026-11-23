# servicos/pacotes.py
"""
Pacotes de serviço do GlobalSIM.

O enunciado permite guardar os pacotes em JSON/lista: são só 5 registros e não
constituem uma estrutura principal. Por isso a busca aqui é linear numa lista.

Base criada pelo Membro 2 (carregar/listar/buscar), usada na validação dos
clientes. A Emily acrescentou pacote_cobre(), recomendar() e recomendar_unico(),
usados na consulta integrada e no Planejador de Viagem.
"""

import json
import os
from itertools import combinations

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


# ---------- Cobertura e recomendação (Emily) ----------

def pacote_cobre(pacote: dict | None, regiao: str) -> bool:
    """True se o pacote atende a região: "*" (global) ou a região está na lista."""
    if pacote is None:
        return False
    regioes = pacote.get("regioes", [])
    return "*" in regioes or regiao in regioes


def _combinacao_serve(combinacao: tuple, regioes: set[str], dias: int, gb: float) -> bool:
    """Regras de validade: cobre todas as regiões, cada pacote dura pelo menos
    'dias' e a soma dos dados atinge 'gb'."""
    if not all(any(pacote_cobre(p, regiao) for p in combinacao) for regiao in regioes):
        return False
    if not all(p["validade_dias"] >= dias for p in combinacao):
        return False
    return sum(p["dados_gb"] for p in combinacao) >= gb


def _melhor_combinacao(regioes: set[str], dias: int, gb: float, tamanho_max: int) -> dict | None:
    """Força bruta sobre todas as combinações não vazias de até 'tamanho_max' pacotes.
    Com 5 pacotes há 2^5 - 1 = 31 combinações não vazias. Escolhe o menor preço
    total; em caso de empate, a combinação com menos pacotes."""
    pacotes = listar_pacotes()
    melhor = None
    for quantidade in range(1, min(tamanho_max, len(pacotes)) + 1):
        for combinacao in combinations(pacotes, quantidade):
            if not _combinacao_serve(combinacao, regioes, dias, gb):
                continue
            preco = round(sum(p["preco"] for p in combinacao), 2)
            chave = (preco, len(combinacao))
            if melhor is None or chave < melhor["_chave"]:
                melhor = {
                    "pacotes": list(combinacao),
                    "preco_total": preco,
                    "dados_total": sum(p["dados_gb"] for p in combinacao),
                    "_chave": chave,
                }
    if melhor is not None:
        del melhor["_chave"]
    return melhor


def recomendar(regioes: set[str], dias: int, gb: float) -> dict | None:
    """Melhor combinação de pacotes (um ou mais) para o roteiro. None se nada serve."""
    if not regioes:
        return None
    return _melhor_combinacao(set(regioes), dias, gb, tamanho_max=len(listar_pacotes()))


def recomendar_unico(regioes: set[str], dias: int, gb: float) -> dict | None:
    """Melhor pacote único para o roteiro: é o que pode ser aplicado ao cliente."""
    if not regioes:
        return None
    return _melhor_combinacao(set(regioes), dias, gb, tamanho_max=1)
