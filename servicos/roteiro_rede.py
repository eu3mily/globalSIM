# servicos/roteiro_rede.py
"""
Planejador de Viagem na rede (Etapa 3, Módulo 4): o diferencial passa a usar o Grafo.

Para um roteiro (lista de códigos de países) o serviço:
  1. monta uma matriz de latências com um Dijkstra completo a partir de cada ponto;
  2. testa todas as ordens de visita (força bruta sobre as permutações, uma versão
     pequena do Problema do Caixeiro Viajante) e escolhe a de menor latência total;
  3. reconstrói o caminho real de cada trecho (pode passar por países fora do roteiro);
  4. transforma a latência média por trecho em uma nota e a combina com o Índice de
     Roteiro da Etapa 2.

Recebe as estruturas por parâmetro e não importa nada de app.py (como servicos/planejador.py).
Não altera planejador.py nem pacotes.py: os testes da Etapa 2 continuam valendo.
"""

from itertools import permutations

LATENCIA_OTIMA = 60      # ms por trecho: até aqui a nota é 1,0
LATENCIA_RUIM = 300      # ms por trecho: daqui em diante a nota é 0,0
PESO_LATENCIA = 0.2      # índice com latência = 80% índice da Etapa 2 + 20% nota de latência
MAX_DESTINOS = 6         # destinos além da origem: 6! = 720 ordens no máximo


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
    """Latência total de visitar `ordem` (a partir de `origem`); None se algum trecho não tem rota."""
    pontos = [origem, *ordem] + ([origem] if retornar else [])
    total = 0
    for a, b in zip(pontos, pontos[1:]):
        trecho = matriz[a][b]
        if trecho is None:
            return None
        total += trecho
    return total


def analisar_roteiro_na_rede(grafo, tabela, destinos, retornar=False, indice_etapa2=None):
    """
    destinos: códigos na ordem digitada (sem repetidos). O primeiro é a origem e fica fixo.
    retornar: se True, a viagem volta ao país de origem no fim.
    indice_etapa2: Índice de Roteiro da Etapa 2, para combinar com a latência (opcional).
    """
    r = {
        "erros": [], "avisos": [], "ignorados": [], "retornar": retornar,
        "origem": None, "ordem_digitada": [], "custo_digitado": None,
        "melhor_ordem": [], "melhor_custo": None, "economia": 0,
        "testadas": 0, "dijkstras": 0, "trechos": [], "rota_completa": [], "rotulos": {},
        "latencia_media": None, "nota_latencia": None, "indice_com_latencia": None,
    }

    validos = [c for c in destinos if grafo.existe_vertice(c)]
    r["ignorados"] = [c for c in destinos if not grafo.existe_vertice(c)]
    if r["ignorados"]:
        r["avisos"].append(f"Fora da rede (ignorados): {', '.join(r['ignorados'])}.")
    if not validos:
        r["erros"].append("Nenhum país do roteiro está na rede.")
        return r
    origem, restantes = validos[0], validos[1:]
    r["origem"] = origem
    if not restantes:
        r["avisos"].append("Só há um país da rede no roteiro: não há trechos para calcular.")
        r["ordem_digitada"] = r["melhor_ordem"] = list(validos)
        return r
    if len(restantes) > MAX_DESTINOS:
        r["erros"].append(f"A melhor ordem é testada por força bruta: use no máximo {MAX_DESTINOS + 1} países "
                          f"na rede (a origem e mais {MAX_DESTINOS}).")
        return r

    # a) Matriz de latências: um Dijkstra completo por ponto do roteiro.
    matriz, anteriores = {}, {}
    for p in validos:
        res = grafo.dijkstra(p)
        matriz[p] = {q: res["distancias"][q] for q in validos}
        anteriores[p] = res["anterior"]
    r["dijkstras"] = len(validos)

    # b) Ordem digitada x melhor ordem (força bruta sobre as permutações).
    r["ordem_digitada"] = list(validos)
    r["custo_digitado"] = _custo(restantes, origem, matriz, retornar)
    melhor_ordem, melhor_custo, testadas = None, None, 0
    for perm in permutations(restantes):
        testadas += 1
        c = _custo(perm, origem, matriz, retornar)
        if c is not None and (melhor_custo is None or c < melhor_custo):
            melhor_ordem, melhor_custo = list(perm), c
    r["testadas"] = testadas
    if melhor_custo is None:
        r["erros"].append("Não existe rota que ligue todos os países do roteiro.")
        return r
    r["melhor_ordem"] = [origem, *melhor_ordem]
    r["melhor_custo"] = melhor_custo
    if r["custo_digitado"] is not None:
        r["economia"] = r["custo_digitado"] - melhor_custo

    # c) Trechos reais da melhor ordem: o caminho de cada trecho pode ter intermediários.
    pontos = r["melhor_ordem"] + ([origem] if retornar else [])
    rota = [origem]
    for a, b in zip(pontos, pontos[1:]):
        caminho = grafo.reconstruir_caminho(anteriores[a], b)
        r["trechos"].append({
            "de": a, "para": b, "latencia": matriz[a][b], "caminho": caminho,
            "nomes": [(tabela.buscar(c) or {}).get("pais", c) for c in caminho],
        })
        rota.extend(caminho[1:])
    r["rota_completa"] = rota
    r["rotulos"] = {c: f"{i + 1}º" for i, c in enumerate(r["melhor_ordem"])}

    # d) Latência no Índice de Roteiro.
    r["latencia_media"] = round(melhor_custo / len(r["trechos"]), 1)
    r["nota_latencia"] = nota_latencia(r["latencia_media"])
    if indice_etapa2 is not None:
        r["indice_com_latencia"] = combinar_indice(indice_etapa2, r["nota_latencia"])
    return r
