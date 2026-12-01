"""
Grafo ponderado da rede internacional GlobalSIM.

Representação: lista de adjacência implementada com dicionários.
    self._adj = {
        "BR": {"PT": 80, "US": 120},
        "PT": {"BR": 80, "ES": 15, "FR": 35},
        ...
    }
Cada vértice é o código de um país atendido (o mesmo código usado como
chave na Tabela Hash). Cada aresta é uma conexão de infraestrutura e o
peso é a latência simulada em milissegundos. O grafo é NÃO direcionado:
uma conexão BR-PT pode ser usada nos dois sentidos com a mesma latência.

O dicionário é usado apenas como peça interna da lista de adjacência;
todas as operações da rede passam pelos métodos desta classe.
"""

import heapq
import json
import os
import time
from collections import deque


class Grafo:
    def __init__(self):
        self._adj = {}
        # Instrumentação: contadores acumulados desde o início da execução.
        self.metricas = {
            "vertices_inseridos": 0,
            "vertices_removidos": 0,
            "arestas_inseridas": 0,
            "arestas_removidas": 0,
            "execucoes_bfs": 0,
            "execucoes_dfs": 0,
            "execucoes_dijkstra": 0,
        }

    # ------------------------------------------------------------------
    # Vértices
    # ------------------------------------------------------------------
    @staticmethod
    def _normalizar(codigo):
        return str(codigo).strip().upper()

    def adicionar_vertice(self, codigo):
        codigo = self._normalizar(codigo)
        if not codigo:
            raise ValueError("Código do país vazio.")
        if codigo not in self._adj:
            self._adj[codigo] = {}
            self.metricas["vertices_inseridos"] += 1
            return True
        return False

    def remover_vertice(self, codigo):
        """Remove o vértice e todas as arestas que chegam nele."""
        codigo = self._normalizar(codigo)
        if codigo not in self._adj:
            return False
        for vizinho in list(self._adj[codigo]):
            del self._adj[vizinho][codigo]
            self.metricas["arestas_removidas"] += 1
        del self._adj[codigo]
        self.metricas["vertices_removidos"] += 1
        return True

    def existe_vertice(self, codigo):
        return self._normalizar(codigo) in self._adj

    def vertices(self):
        return sorted(self._adj)

    # ------------------------------------------------------------------
    # Arestas
    # ------------------------------------------------------------------
    def adicionar_aresta(self, origem, destino, latencia):
        """Cria (ou atualiza) a conexão origem-destino nos dois sentidos."""
        origem, destino = self._normalizar(origem), self._normalizar(destino)
        if origem == destino:
            raise ValueError("Uma conexão precisa ligar dois países diferentes.")
        if origem not in self._adj or destino not in self._adj:
            raise ValueError("Origem e destino precisam ser vértices do grafo.")
        latencia = int(latencia)
        if latencia <= 0:
            raise ValueError("A latência deve ser um inteiro positivo (ms).")
        nova = destino not in self._adj[origem]
        self._adj[origem][destino] = latencia
        self._adj[destino][origem] = latencia
        if nova:
            self.metricas["arestas_inseridas"] += 1
        return nova

    def remover_aresta(self, origem, destino):
        origem, destino = self._normalizar(origem), self._normalizar(destino)
        if origem in self._adj and destino in self._adj[origem]:
            del self._adj[origem][destino]
            del self._adj[destino][origem]
            self.metricas["arestas_removidas"] += 1
            return True
        return False

    def latencia(self, origem, destino):
        origem, destino = self._normalizar(origem), self._normalizar(destino)
        return self._adj.get(origem, {}).get(destino)

    def vizinhos(self, codigo):
        """Lista de (vizinho, latência) em ordem alfabética, para que BFS e
        DFS produzam sempre a mesma ordem de visita (resultado reproduzível)."""
        codigo = self._normalizar(codigo)
        return sorted(self._adj.get(codigo, {}).items())

    def grau(self, codigo):
        return len(self._adj.get(self._normalizar(codigo), {}))

    def arestas(self):
        """Cada conexão aparece uma única vez (origem < destino)."""
        lista = []
        for origem in sorted(self._adj):
            for destino, lat in sorted(self._adj[origem].items()):
                if origem < destino:
                    lista.append({"origem": origem, "destino": destino, "latencia": lat})
        return lista

    def resumo(self):
        n = len(self._adj)
        m = sum(len(v) for v in self._adj.values()) // 2
        max_arestas = n * (n - 1) / 2
        return {
            "vertices": n,
            "arestas": m,
            "grau_medio": round(2 * m / n, 2) if n else 0,
            "densidade": round(m / max_arestas, 3) if max_arestas else 0,
            "isolados": [v for v in sorted(self._adj) if not self._adj[v]],
        }

    @staticmethod
    def reconstruir_caminho(anterior, destino):
        """Volta pelo dicionário de predecessores (pai/anterior) a partir do
        destino até chegar à origem (cujo predecessor é None)."""
        caminho = []
        atual = destino
        while atual is not None:
            caminho.append(atual)
            atual = anterior.get(atual)
        return list(reversed(caminho))

    # ------------------------------------------------------------------
    # Persistência (JSON -> grafo em memória -> JSON)
    # ------------------------------------------------------------------
    def carregar_json(self, caminho, codigos_validos=None):
        """Carrega rede.json para a lista de adjacência.

        codigos_validos: função que recebe um código e diz se o país está
        cadastrado na Tabela Hash. Vértices/arestas de países que não estão
        na Tabela Hash são ignorados e devolvidos como avisos.
        """
        avisos = []
        if not os.path.exists(caminho):
            return ["Arquivo de rede não encontrado; grafo iniciado vazio."]
        with open(caminho, encoding="utf-8") as f:
            dados = json.load(f)

        for codigo in dados.get("vertices", []):
            if codigos_validos and not codigos_validos(codigo):
                avisos.append(f"Vértice {codigo} ignorado: país não está na Tabela Hash.")
                continue
            self.adicionar_vertice(codigo)

        for a in dados.get("arestas", []):
            try:
                self.adicionar_aresta(a["origem"], a["destino"], a["latencia"])
            except (ValueError, KeyError) as erro:
                avisos.append(f"Aresta {a} ignorada: {erro}")
        return avisos

    def salvar_json(self, caminho):
        """Gravação atômica (mesmo padrão do salvar_clientes da Etapa 2):
        escreve num .tmp e só depois substitui o arquivo original."""
        dados = {"vertices": self.vertices(), "arestas": self.arestas()}
        temporario = caminho + ".tmp"
        with open(temporario, "w", encoding="utf-8") as f:
            json.dump(dados, f, ensure_ascii=False, indent=2)
        os.replace(temporario, caminho)

    # ==================================================================
    # MÓDULO 2 — Buscas em largura e profundidade
    # ==================================================================
    def bfs(self, origem):
        """Busca em Largura (fila FIFO).

        Visita a origem, depois todos os vizinhos a 1 salto, depois os de 2
        saltos, e assim por diante. Devolve a ordem de visita, o nível
        (número de saltos) de cada país e o pai na árvore de busca.
        """
        origem = self._normalizar(origem)
        if origem not in self._adj:
            raise ValueError(f"País {origem} não está na rede.")
        inicio = time.perf_counter()
        self.metricas["execucoes_bfs"] += 1

        visitados = {origem}
        nivel = {origem: 0}
        pai = {origem: None}
        ordem = []
        fila = deque([origem])
        arestas_examinadas = 0

        while fila:
            atual = fila.popleft()
            ordem.append(atual)
            for vizinho, _ in self.vizinhos(atual):
                arestas_examinadas += 1
                if vizinho not in visitados:
                    visitados.add(vizinho)
                    nivel[vizinho] = nivel[atual] + 1
                    pai[vizinho] = atual
                    fila.append(vizinho)

        return {
            "algoritmo": "BFS",
            "origem": origem,
            "ordem": ordem,
            "nivel": nivel,
            "pai": pai,
            "nao_alcancados": [v for v in self.vertices() if v not in visitados],
            "arestas_examinadas": arestas_examinadas,
            "tempo_ms": round((time.perf_counter() - inicio) * 1000, 4),
        }

    def dfs(self, origem):
        """Busca em Profundidade (pilha LIFO, versão iterativa).

        Segue um caminho o mais longe possível antes de voltar (backtracking).
        Os vizinhos são empilhados em ordem inversa para que a visita
        aconteça em ordem alfabética, igual à versão recursiva.
        """
        origem = self._normalizar(origem)
        if origem not in self._adj:
            raise ValueError(f"País {origem} não está na rede.")
        inicio = time.perf_counter()
        self.metricas["execucoes_dfs"] += 1

        visitados = set()
        pai = {origem: None}
        profundidade = {origem: 0}
        ordem = []
        pilha = [origem]
        arestas_examinadas = 0
        maior_pilha = 1

        while pilha:
            atual = pilha.pop()
            if atual in visitados:
                continue
            visitados.add(atual)
            ordem.append(atual)
            for vizinho, _ in reversed(self.vizinhos(atual)):
                arestas_examinadas += 1
                if vizinho not in visitados:
                    pai[vizinho] = atual
                    profundidade[vizinho] = profundidade[atual] + 1
                    pilha.append(vizinho)
            maior_pilha = max(maior_pilha, len(pilha))

        return {
            "algoritmo": "DFS",
            "origem": origem,
            "ordem": ordem,
            "nivel": {v: profundidade[v] for v in ordem},
            "pai": {v: pai[v] for v in ordem},
            "nao_alcancados": [v for v in self.vertices() if v not in visitados],
            "arestas_examinadas": arestas_examinadas,
            "maior_pilha": maior_pilha,
            "tempo_ms": round((time.perf_counter() - inicio) * 1000, 4),
        }

    def caminho_menos_saltos(self, origem, destino):
        """Usa a árvore da BFS para obter o caminho com menos conexões
        (sem considerar latência) — útil para comparar com o Dijkstra."""
        resultado = self.bfs(origem)
        destino = self._normalizar(destino)
        if destino not in resultado["pai"]:
            return []
        return self.reconstruir_caminho(resultado["pai"], destino)

    # ==================================================================
    # MÓDULO 3 — Dijkstra (rota de menor latência)
    # ==================================================================
    def dijkstra(self, origem, destino=None):
        """Menor latência acumulada a partir da origem.

        Usa uma fila de prioridade (heap binário do módulo heapq) com pares
        (distância, vértice). Sempre extrai o vértice ainda não fechado com
        a menor distância e tenta "relaxar" as arestas que saem dele:
            se dist[u] + peso(u, v) < dist[v]  ->  dist[v] é atualizada.
        Se destino for informado, para assim que ele é fechado.
        """
        origem = self._normalizar(origem)
        if origem not in self._adj:
            raise ValueError(f"País {origem} não está na rede.")
        if destino is not None:
            destino = self._normalizar(destino)
            if destino not in self._adj:
                raise ValueError(f"País {destino} não está na rede.")

        inicio = time.perf_counter()
        self.metricas["execucoes_dijkstra"] += 1

        dist = {v: float("inf") for v in self._adj}
        anterior = {v: None for v in self._adj}
        dist[origem] = 0
        fechados = set()
        heap = [(0, origem)]
        extracoes = relaxamentos = 0

        while heap:
            d, u = heapq.heappop(heap)
            if u in fechados:
                continue  # entrada antiga no heap, já existe distância melhor
            fechados.add(u)
            extracoes += 1
            if u == destino:
                break
            for v, peso in self.vizinhos(u):
                if v in fechados:
                    continue
                nova = d + peso
                if nova < dist[v]:
                    dist[v] = nova
                    anterior[v] = u
                    relaxamentos += 1
                    heapq.heappush(heap, (nova, v))

        resultado = {
            "algoritmo": "Dijkstra",
            "origem": origem,
            "distancias": {v: (None if dist[v] == float("inf") else dist[v]) for v in dist},
            "anterior": anterior,
            "extracoes": extracoes,
            "relaxamentos": relaxamentos,
            "tempo_ms": round((time.perf_counter() - inicio) * 1000, 4),
        }
        if destino is not None:
            alcancado = dist[destino] != float("inf")
            resultado["destino"] = destino
            resultado["caminho"] = self.reconstruir_caminho(anterior, destino) if alcancado else []
            resultado["latencia_total"] = dist[destino] if alcancado else None
        return resultado
