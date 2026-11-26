"""
Desenho do grafo em SVG (Módulo 2).

Python calcula as coordenadas e devolve um dict pronto para a macro
desenhar_grafo (templates/_grafo_svg.html). Não usa JavaScript nem internet.
"""

LARGURA_PADRAO = 640
ALTURA_PADRAO = 440

# Posições aproximadas (em pixels) dos 8 países da rede, parecidas com um mapa.
# Países sem posição definida vão para uma faixa embaixo do desenho.
POSICOES = {
    "CA": (110, 70),
    "JP": (560, 90),
    "US": (130, 170),
    "FR": (330, 110),
    "PT": (270, 210),
    "ES": (345, 250),
    "IT": (470, 220),
    "BR": (220, 330),
}


def montar_desenho(grafo, caminho=None, rotulos=None, largura=LARGURA_PADRAO, altura=ALTURA_PADRAO):
    """
    caminho: lista de códigos a destacar (ex.: rota da BFS ou do Dijkstra).
    rotulos: dict codigo -> texto extra (ex.: ordem de visita da DFS).
    Devolve um dict pronto para a macro desenhar_grafo do _grafo_svg.html.
    """
    caminho = caminho or []
    rotulos = rotulos or {}
    vertices = grafo.vertices()

    pos = {}
    desconhecidos = [v for v in vertices if v not in POSICOES]
    for v in vertices:
        if v in POSICOES:
            pos[v] = POSICOES[v]
    for i, v in enumerate(desconhecidos):
        x = 40 + (largura - 80) * (i + 0.5) / len(desconhecidos)
        pos[v] = (round(x, 1), altura - 30)

    pares_destacados = {frozenset(p) for p in zip(caminho, caminho[1:])}

    linhas = []
    for a in grafo.arestas():
        (x1, y1), (x2, y2) = pos[a["origem"]], pos[a["destino"]]
        linhas.append({
            "x1": x1, "y1": y1, "x2": x2, "y2": y2,
            "mx": round((x1 + x2) / 2, 1), "my": round((y1 + y2) / 2, 1),
            "latencia": a["latencia"],
            "destaque": frozenset((a["origem"], a["destino"])) in pares_destacados,
        })

    nos = [{
        "codigo": c, "x": pos[c][0], "y": pos[c][1],
        "destaque": c in caminho,
        "rotulo": rotulos.get(c, ""),
    } for c in vertices]

    return {"largura": largura, "altura": altura, "linhas": linhas, "nos": nos}
