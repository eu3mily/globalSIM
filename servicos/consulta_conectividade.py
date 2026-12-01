"""
Consulta final integrada (Etapa 3, Módulo 3):
    1. Pesquisar o cliente na Árvore B.
    2. Verificar na Tabela Hash se o destino é atendido.
    3. Identificar o pacote associado ao cliente.
    4. Localizar origem e destino no Grafo.
    5. Calcular a rota de menor latência com Dijkstra.
    6. Apresentar o resultado ao usuário.

Amplia a consulta integrada da Etapa 2 (Árvore B x Tabela Hash) com o Grafo.
Não conhece Flask: recebe as estruturas por parâmetro e devolve um dicionário
que o template apenas exibe.
"""

from servicos.pacotes import buscar_pacote, pacote_cobre


def consultar_conectividade(arvore, tabela, grafo, id_digitado, origem, destino):
    origem = str(origem or "").strip().upper()
    destino = str(destino or "").strip().upper()
    r = {"etapas": [], "avisos": [], "ok": False, "cliente": None, "busca": None,
         "pacote": None, "pacote_cobre": None, "pais_destino": None, "rota": None}

    def etapa(estrutura, operacao, resultado, ok=True):
        """Registra um passo da consulta (aparece no 'passo a passo' da tela)."""
        r["etapas"].append({"n": len(r["etapas"]) + 1, "estrutura": estrutura,
                            "operacao": operacao, "resultado": resultado, "ok": ok})
        return ok

    # 1. Árvore B -------------------------------------------------------
    texto = str(id_digitado or "").strip()
    if not (texto.isdigit() and 10000 <= int(texto) <= 99999):
        etapa("Árvore B", f"buscar({texto or '?'})",
              "ID inválido: informe 5 dígitos (10000 a 99999)", False)
        return r
    id_cliente = int(texto)
    cliente = arvore.buscar(id_cliente)
    busca = arvore.obter_metricas()["ultima_busca"]
    r["busca"] = busca
    descricao = (f"{cliente['nome']} — {busca['nos_visitados']} nós visitados, "
                 f"{busca['comparacoes']} comparações") if cliente else \
                f"não encontrado ({busca['nos_visitados']} nós visitados)"
    if not etapa("Árvore B", f"buscar({id_cliente})", descricao, cliente is not None):
        return r
    r["cliente"] = cliente
    if cliente.get("status") != "ativo":
        r["avisos"].append(f"Cliente com status {cliente.get('status')}.")

    # 2. Tabela Hash ----------------------------------------------------
    pais = tabela.buscar(destino) if destino else None
    if not etapa("Tabela Hash", f'buscar("{destino}")',
                 f"{pais['pais']} — cobertura disponível, {pais['tecnologia']}"
                 if pais else "país sem cobertura cadastrada", pais is not None):
        return r
    r["pais_destino"] = pais

    # 3. Pacote do cliente (lista de pacotes, permitida pelo enunciado) --
    pacote = buscar_pacote(cliente.get("pacote"))
    if not etapa("Pacotes", f"buscar_pacote({cliente.get('pacote')})",
                 pacote["nome"] if pacote else "cliente sem pacote associado", pacote is not None):
        return r
    r["pacote"] = pacote
    r["pacote_cobre"] = pacote_cobre(pacote, pais["regiao"])
    if not r["pacote_cobre"]:
        r["avisos"].append(f"O pacote {pacote['nome']} não cobre a região {pais['regiao']}.")

    # 4. Grafo: origem e destino são vértices? -------------------------
    faltando = [c or "?" for c in (origem, destino) if not c or not grafo.existe_vertice(c)]
    if not etapa("Grafo", f"existe_vertice({origem}) e existe_vertice({destino})",
                 "origem e destino estão na rede" if not faltando
                 else f"fora da rede: {', '.join(faltando)}", not faltando):
        return r

    # 5. Dijkstra -------------------------------------------------------
    dij = grafo.dijkstra(origem, destino)
    if not etapa("Grafo — Dijkstra", f"dijkstra({origem}, {destino})",
                 f"{' → '.join(dij['caminho'])} ({dij['latencia_total']} ms)"
                 if dij["caminho"] else "não existe rota entre os dois países",
                 bool(dij["caminho"])):
        return r

    nomes = []
    for codigo in dij["caminho"]:
        info = tabela.buscar(codigo)
        nomes.append(info["pais"] if info else codigo)
    r["rota"] = {
        "codigos": dij["caminho"],
        "nomes": nomes,
        "latencia_total": dij["latencia_total"],
        "trechos": [{"de": a, "para": b, "latencia": grafo.latencia(a, b)}
                    for a, b in zip(dij["caminho"], dij["caminho"][1:])],
        "extracoes": dij["extracoes"],
        "relaxamentos": dij["relaxamentos"],
        "tempo_ms": dij["tempo_ms"],
        "menos_saltos": grafo.caminho_menos_saltos(origem, destino),
    }

    # 6. Resultado ------------------------------------------------------
    etapa("Resultado", "montar resposta", "consulta concluída")
    r["ok"] = True
    return r
