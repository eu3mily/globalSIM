# servicos/planejador.py
"""
Planejador de Viagem v2 (diferencial da Emily).

Responde: "o pacote deste cliente serve para este roteiro? Se não, qual é o
pacote ideal?". A função recebe as estruturas por parâmetro (tabela_paises e
arvore_clientes): não importa nada de app.py, para evitar import circular e
para testar a lógica isolada.
"""

import re

from servicos.pacotes import buscar_pacote, pacote_cobre, recomendar, recomendar_unico

PERFIS_CONSUMO_GB_DIA = {"leve": 0.3, "moderado": 0.7, "intenso": 1.5}
PESOS_COM_CLIENTE = {"cobertura": 0.5, "compatibilidade": 0.3, "tecnologia": 0.2}
PESOS_SEM_CLIENTE = {"cobertura": 0.7, "tecnologia": 0.3}  # sem cliente não há compatibilidade
PESO_TECNOLOGIA = {"5G": 1.0, "4G": 0.7, "3G": 0.4}


def normalizar_destinos(texto: str) -> list[str]:
    """Separa por vírgula, ponto e vírgula ou espaço; põe em maiúsculas e remove
    repetidos, mantendo a ordem. Assim um código repetido não conta duas vezes."""
    vistos: list[str] = []
    for item in re.split(r"[,;\s]+", texto or ""):
        codigo = item.strip().upper()
        if codigo and codigo not in vistos:
            vistos.append(codigo)
    return vistos


def peso_tecnologia(texto) -> float:
    """'5G' -> 1.0; '4G LTE' -> 0.7 (começa com 4G); '3G' -> 0.4; outro texto -> 0.0."""
    texto = (texto or "").strip().upper()
    for prefixo, peso in PESO_TECNOLOGIA.items():
        if texto.startswith(prefixo):
            return peso
    return 0.0


def analisar_roteiro(tabela_paises, arvore_clientes, roteiro_texto, id_cliente, dias, perfil) -> dict:
    """Análise completa do roteiro. Devolve {"erro": ...} se a entrada não for válida."""
    destinos = normalizar_destinos(roteiro_texto)
    if not destinos:
        return {"erro": "Informe ao menos um país de destino."}
    if dias < 1:
        return {"erro": "A duração da viagem deve ter pelo menos 1 dia."}
    if perfil not in PERFIS_CONSUMO_GB_DIA:
        return {"erro": "Perfil de uso inválido."}

    # 1. Tabela Hash: cobertura, região e tecnologia de cada destino, sem repetidos.
    itens = []
    for codigo in destinos:
        info = tabela_paises.buscar(codigo)
        itens.append({
            "codigo": codigo,
            "coberto": info is not None,
            "nome": info["pais"] if info else "Fora de área",
            "regiao": info["regiao"] if info else None,
            "tecnologia": info["tecnologia"] if info else "—",
        })
    cobertos = [item for item in itens if item["coberto"]]
    fracao_cobertura = len(cobertos) / len(itens)
    regioes = {item["regiao"] for item in cobertos}

    # 2. Árvore B: cliente e pacote atual, com o caminho percorrido pela busca.
    cliente = pacote_atual = busca = None
    aviso_cliente = None
    if id_cliente is not None:
        cliente = arvore_clientes.buscar(id_cliente)
        busca = arvore_clientes.obter_metricas()["ultima_busca"]
        if cliente is None:
            aviso_cliente = f"Cliente {id_cliente} não encontrado na Árvore B. A análise foi feita sem cliente."
        else:
            pacote_atual = buscar_pacote(cliente["pacote"])
            if cliente["status"] != "ativo":
                aviso_cliente = f"Cliente com status {cliente['status']}."
            elif pacote_atual is None:
                aviso_cliente = "Cliente sem pacote associado."

    # 3. Compatibilidade: % dos destinos cobertos que o pacote atual atende.
    compatibilidade = None
    if cliente is not None:
        if cobertos:
            atendidos = sum(1 for item in cobertos if pacote_cobre(pacote_atual, item["regiao"]))
            compatibilidade = atendidos / len(cobertos)
        else:
            compatibilidade = 0.0

    # 4. Recomendação: consumo = dias x perfil; regiões = as dos destinos cobertos.
    consumo_gb = dias * PERFIS_CONSUMO_GB_DIA[perfil]
    recomendacao = recomendar(regioes, dias, consumo_gb) if regioes else None
    pacote_unico = recomendar_unico(regioes, dias, consumo_gb) if regioes else None

    # 5. Índice de Roteiro (0 a 100).
    tecnologia = (sum(peso_tecnologia(i["tecnologia"]) for i in cobertos) / len(cobertos)) if cobertos else 0.0
    componentes = {"cobertura": fracao_cobertura, "tecnologia": tecnologia}
    pesos = PESOS_SEM_CLIENTE
    if compatibilidade is not None:
        componentes["compatibilidade"] = compatibilidade
        pesos = PESOS_COM_CLIENTE
    indice = round(100 * sum(pesos[nome] * componentes[nome] for nome in pesos), 1)

    return {
        "destinos": itens,
        "regioes": sorted(regioes),
        "sem_regioes": not regioes,
        "cobertura_pct": round(fracao_cobertura * 100, 1),
        "compatibilidade_pct": None if compatibilidade is None else round(compatibilidade * 100, 1),
        "tecnologia_pct": round(tecnologia * 100, 1),
        "indice": indice,
        "pesos": pesos,
        "cliente": cliente,
        "cliente_id": id_cliente,
        "pacote_atual": pacote_atual,
        "aviso_cliente": aviso_cliente,
        "busca": busca,
        "dias": dias,
        "perfil": perfil,
        "consumo_gb": round(consumo_gb, 2),
        "recomendacao": recomendacao,
        "pacote_unico": pacote_unico,
    }
