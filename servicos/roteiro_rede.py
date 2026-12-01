"""
DIFERENCIAL — Etapa 3: o Planejador Inteligente ganha a REDE.

Na Etapa 2 o planejador (servicos/planejador.py) já usa a Tabela Hash
(cobertura de cada país do roteiro) e a Árvore B (cliente e pacote atual),
recomenda pacotes e calcula o Índice de Roteiro. Este módulo acrescenta o
Grafo:

  a) para o roteiro digitado (o 1º país é a origem), calcula com Dijkstra a
     rota de menor latência de cada trecho;
  b) descobre a ORDEM de visita dos destinos que minimiza a latência total
     (versão pequena do Problema do Caixeiro Viajante, resolvida por força
     bruta sobre uma matriz de latências gerada pelo Dijkstra);
  c) transforma a latência média por trecho em uma nota (0 a 1) que entra no
     Índice de Roteiro com peso de 20%.

Complexidade: k+1 execuções de Dijkstra (k = nº de destinos) para a matriz,
mais k! ordens testadas. Por isso o cálculo é limitado a MAX_DESTINOS.
"""

from itertools import permutations

MAX_DESTINOS = 6
LATENCIA_OTIMA = 60      # ms por trecho que vale nota 1,0
LATENCIA_RUIM = 300      # ms por trecho que vale nota 0,0
PESO_LATENCIA = 0.20     # participação da latência no Índice de Roteiro


def nota_latencia(latencia_media):
    """Nota linear: até 60 ms por trecho = 1,0; 300 ms ou mais = 0,0."""
    if latencia_media <= LATENCIA_OTIMA:
        return 1.0
    if latencia_media >= LATENCIA_RUIM:
        return 0.0
    return round(1 - (latencia_media - LATENCIA_OTIMA) / (LATENCIA_RUIM - LATENCIA_OTIMA), 3)


def combinar_indice(indice_etapa2, nota):
    """Índice com latência = 80% do Índice de Roteiro da Etapa 2 + 20% da nota de latência."""
    return round((1 - PESO_LATENCIA) * indice_etapa2 + PESO_LATENCIA * 100 * nota, 1)


def _custo(ordem, origem, matriz, retornar):
    pontos = [origem, *ordem] + ([origem] if retornar else [])
    total = 0
    for a, b in zip(pontos, pontos[1:]):
        if matriz[a][b] is None:
            return None
        total += matriz[a][b]
    return total


def analisar_roteiro_na_rede(grafo, tabela, roteiro, retornar=False):
    """
    roteiro: códigos na ordem digitada no planejador (ex.: ["BR", "IT", "PT", "ES"]).
             O primeiro é a origem; os demais são os destinos.
    """
    codigos, vistos = [], set()
    for c in roteiro:
        c = str(c).strip().upper()
        if c and c not in vistos:
            vistos.add(c)
            codigos.append(c)

    r = {"erros": [], "avisos": [], "retornar": retornar}

    # Só entram no cálculo países atendidos (Tabela Hash) e presentes na rede (Grafo)
    validos = []
    for c in codigos:
        if tabela.buscar(c) is None:
            r["avisos"].append(f"{c}: fora de área, ignorado no cálculo da rota.")
        elif not grafo.existe_vertice(c):
            r["avisos"].append(f"{c}: atendido, mas sem vértice na rede; ignorado na rota.")
        else:
            validos.append(c)

    if len(validos) < 2:
        r["erros"].append("A rota precisa de uma origem e pelo menos um destino na rede.")
        return r
    if len(validos) - 1 > MAX_DESTINOS:
        r["erros"].append(f"Cálculo de ordem limitado a {MAX_DESTINOS} destinos (k! ordens).")
        return r

    origem, destinos = validos[0], validos[1:]

    # a) Matriz de latências: um Dijkstra completo por ponto do roteiro
    matriz, anteriores = {}, {}
    for p in validos:
        res = grafo.dijkstra(p)
        matriz[p] = {q: res["distancias"][q] for q in validos}
        anteriores[p] = res["anterior"]

    # b) Ordem digitada x melhor ordem (força bruta sobre as permutações)
    custo_digitado = _custo(destinos, origem, matriz, retornar)
    melhor_ordem, melhor_custo, testadas = None, None, 0
    for perm in permutations(destinos):
        testadas += 1
        c = _custo(perm, origem, matriz, retornar)
        if c is not None and (melhor_custo is None or c < melhor_custo):
            melhor_ordem, melhor_custo = list(perm), c
    if melhor_custo is None:
        r["erros"].append("Não existe rota que ligue todos os países do roteiro.")
        return r

    paradas = [origem, *melhor_ordem] + ([origem] if retornar else [])
    trechos, rota_completa = [], [origem]
    for a, b in zip(paradas, paradas[1:]):
        caminho = grafo.reconstruir_caminho(anteriores[a], b)
        trechos.append({"de": a, "para": b, "caminho": caminho, "latencia": matriz[a][b]})
        rota_completa += caminho[1:]

    media = melhor_custo / len(trechos)
    rotulos = {origem: "origem"}
    for i, d in enumerate(melhor_ordem):
        rotulos[d] = f"parada {i + 1}"

    r.update({
        "origem": origem,
        "ordem_digitada": destinos,
        "custo_digitado": custo_digitado,
        "ordem_otimizada": melhor_ordem,
        "custo_otimizado": melhor_custo,
        "economia_ms": (custo_digitado - melhor_custo) if custo_digitado is not None else None,
        "execucoes_dijkstra": len(validos),
        "permutacoes_testadas": testadas,
        "trechos": trechos,
        "rota_completa": rota_completa,
        "latencia_media_trecho": round(media, 1),
        "nota_latencia": nota_latencia(media),
        "rotulos": rotulos,
    })
    return r
