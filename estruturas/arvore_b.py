# estruturas/arvore_b.py
"""
Árvore B usada no gerenciamento de clientes do GlobalSIM.

Convenção adotada: GRAU MÍNIMO t (definição do Cormen/CLRS).
  - todo nó, exceto a raiz, tem entre t-1 e 2t-1 chaves;
  - a raiz (quando a árvore não está vazia) tem entre 1 e 2t-1 chaves;
  - todo nó interno com k chaves tem exatamente k+1 filhos;
  - todas as folhas ficam na mesma profundidade.
Com t = 3: no mínimo 2 e no máximo 5 chaves por nó (até 6 filhos).

Chave: id do cliente (int). Valor: dicionário com os dados do cliente.
"""


class NoArvoreB:
    """
    Nó da Árvore B.

    chaves[i] e valores[i] andam sempre juntos (a chave e o registro do cliente).
    Em um nó interno, filhos[i] guarda as chaves menores que chaves[i] e
    filhos[i+1] guarda as chaves maiores que chaves[i].
    """

    def __init__(self, folha: bool = True):
        self.chaves: list[int] = []
        self.valores: list[dict] = []
        self.filhos: list["NoArvoreB"] = []
        self.folha = folha

    def __repr__(self) -> str:
        return f"NoArvoreB({self.chaves})"


class ArvoreB:
    """
    Árvore B com inserção por divisão preventiva (top-down, como no CLRS).

    Ao descer para inserir, todo nó cheio (2t-1 chaves) encontrado no caminho é
    dividido ANTES de entrarmos nele. Assim, quando chegamos à folha, ela tem
    espaço garantido, e a inserção termina em uma única descida, sem precisar
    voltar subindo pela árvore.
    """

    def __init__(self, t: int = 3):
        if t < 2:
            raise ValueError("O grau mínimo t deve ser pelo menos 2.")
        self.t = t
        self.max_chaves = 2 * t - 1
        self.raiz = NoArvoreB(folha=True)
        self._tamanho = 0
        # Instrumentação
        self._divisoes = 0          # quantas vezes _dividir_filho foi executado
        self._ultima_busca: dict = {}  # preenchido a cada chamada de buscar()

    def __len__(self) -> int:
        return self._tamanho

    # ---------- Busca ----------

    @staticmethod
    def _posicao(no: NoArvoreB, chave: int) -> int:
        """Primeira posição i com chave <= no.chaves[i] (ou len(no.chaves)).
        Busca linear: com t = 3 o nó tem no máximo 5 chaves."""
        i = 0
        while i < len(no.chaves) and chave > no.chaves[i]:
            i += 1
        return i

    def _localizar(self, chave: int):
        """
        Desce da raiz até a chave.
        Devolve (nó, índice, caminho, comparações); (None, -1, ...) se não achar.

        caminho: lista com as chaves de cada nó visitado, da raiz até onde parou.
        comparações: quantas chaves foram comparadas com a chave procurada.
          Em cada nó, as i chaves menores que ela foram comparadas, mais a
          chave da posição i (se existir), que decide entre "achou" e "descer".
        """
        no = self.raiz
        caminho: list[list[int]] = []
        comparacoes = 0
        while True:
            caminho.append(list(no.chaves))  # cópia: inserções futuras não alteram o histórico
            i = self._posicao(no, chave)
            comparacoes += i + (1 if i < len(no.chaves) else 0)
            if i < len(no.chaves) and no.chaves[i] == chave:
                return no, i, caminho, comparacoes
            if no.folha:
                return None, -1, caminho, comparacoes
            no = no.filhos[i]

    def buscar(self, chave: int) -> dict | None:
        """Devolve o registro do cliente com esse id, ou None se não existir.
        Registra o caminho percorrido em obter_metricas()["ultima_busca"]."""
        chave = int(chave)
        no, i, caminho, comparacoes = self._localizar(chave)
        self._ultima_busca = {
            "chave": chave,
            "encontrado": no is not None,
            "nos_visitados": len(caminho),
            "comparacoes": comparacoes,
            "caminho": caminho,
        }
        return no.valores[i] if no is not None else None

    # ---------- Inserção ----------

    def inserir(self, chave: int, valor: dict) -> bool:
        """Insere o cliente. Devolve False se o id já existe (não sobrescreve)."""
        chave = int(chave)
        # Confere antes de descer: assim um id repetido não provoca divisões.
        if self._localizar(chave)[0] is not None:
            return False

        raiz = self.raiz
        if len(raiz.chaves) == self.max_chaves:
            # Raiz cheia: cria uma nova raiz acima dela e divide a antiga.
            # É o ÚNICO momento em que a árvore ganha altura (cresce pela raiz).
            nova_raiz = NoArvoreB(folha=False)
            nova_raiz.filhos.append(raiz)
            self.raiz = nova_raiz
            self._dividir_filho(nova_raiz, 0)

        self._inserir_nao_cheio(self.raiz, chave, valor)
        self._tamanho += 1
        return True

    def _dividir_filho(self, pai: NoArvoreB, i: int) -> None:
        """
        Divide pai.filhos[i], que está cheio (2t-1 chaves):
          - as t-1 primeiras chaves ficam no nó original (esquerdo);
          - a chave do meio (índice t-1) sobe para o pai, na posição i;
          - as t-1 últimas chaves vão para um nó novo (direito), em pai.filhos[i+1].
        """
        t = self.t
        esquerdo = pai.filhos[i]
        direito = NoArvoreB(folha=esquerdo.folha)

        chave_meio = esquerdo.chaves[t - 1]
        valor_meio = esquerdo.valores[t - 1]

        direito.chaves = esquerdo.chaves[t:]
        direito.valores = esquerdo.valores[t:]
        if not esquerdo.folha:
            direito.filhos = esquerdo.filhos[t:]
            esquerdo.filhos = esquerdo.filhos[:t]
        esquerdo.chaves = esquerdo.chaves[:t - 1]
        esquerdo.valores = esquerdo.valores[:t - 1]

        pai.chaves.insert(i, chave_meio)
        pai.valores.insert(i, valor_meio)
        pai.filhos.insert(i + 1, direito)
        self._divisoes += 1

    def _inserir_nao_cheio(self, no: NoArvoreB, chave: int, valor: dict) -> None:
        """Insere a partir de um nó que tem garantidamente espaço."""
        while not no.folha:
            i = self._posicao(no, chave)
            if len(no.filhos[i].chaves) == self.max_chaves:
                # Divisão preventiva: o filho cheio é dividido antes da descida.
                self._dividir_filho(no, i)
                # A chave que subiu decide para qual das duas metades descer.
                if chave > no.chaves[i]:
                    i += 1
            no = no.filhos[i]

        i = self._posicao(no, chave)
        no.chaves.insert(i, chave)
        no.valores.insert(i, valor)

    # ---------- Alteração ----------

    def atualizar(self, chave: int, valor: dict) -> bool:
        """Troca o registro de um id existente. Devolve False se o id não existe.
        A chave não muda, então a forma da árvore continua a mesma."""
        no, i, _, _ = self._localizar(int(chave))
        if no is None:
            return False
        no.valores[i] = valor
        return True

    # ---------- Listagem ----------

    def listar_em_ordem(self) -> list[dict]:
        """Percurso em ordem: filho 0, chave 0, filho 1, chave 1, ..., último filho.
        Em uma Árvore B isso devolve os registros ordenados por id."""
        registros: list[dict] = []
        self._em_ordem(self.raiz, registros)
        return registros

    def _em_ordem(self, no: NoArvoreB, saida: list[dict]) -> None:
        for i, valor in enumerate(no.valores):
            if not no.folha:
                self._em_ordem(no.filhos[i], saida)
            saida.append(valor)
        if not no.folha:
            self._em_ordem(no.filhos[-1], saida)

    def listar_niveis(self, max_niveis: int = 3) -> list[list[list[int]]]:
        """
        Percurso em largura (nível por nível), para desenhar a árvore.
        Um item por nível; cada nível é a lista de nós; cada nó é a lista de chaves.
        Ex.: [ [[50321]], [[20111, 35020], [70400, 88123]], ... ]
        """
        if self._tamanho == 0:
            return []
        niveis: list[list[list[int]]] = []
        nivel_atual = [self.raiz]
        while nivel_atual and len(niveis) < max_niveis:
            niveis.append([list(no.chaves) for no in nivel_atual])
            nivel_atual = [filho for no in nivel_atual for filho in no.filhos]
        return niveis

    # ---------- Métricas ----------

    def altura(self) -> int:
        """Número de níveis (só a raiz = 1; árvore vazia = 0).
        Como todas as folhas estão na mesma profundidade, basta descer
        sempre pelo primeiro filho até chegar a uma folha."""
        if self._tamanho == 0:
            return 0
        niveis, no = 1, self.raiz
        while not no.folha:
            no = no.filhos[0]
            niveis += 1
        return niveis

    def total_nos(self) -> int:
        """Conta os nós percorrendo a árvore inteira."""
        total, pilha = 0, [self.raiz]
        while pilha:
            no = pilha.pop()
            total += 1
            pilha.extend(no.filhos)
        return total

    def obter_metricas(self) -> dict:
        """Instrumentação exigida para análise da estrutura."""
        return {
            "grau_minimo": self.t,
            "max_chaves": self.max_chaves,
            "elementos": self._tamanho,
            "altura": self.altura(),
            "total_nos": self.total_nos(),
            "divisoes": self._divisoes,
            "ultima_busca": self._ultima_busca,
        }


# ---------- Comparação de graus ----------

def comparar_graus(registros: list[dict], graus=(2, 3, 5, 10)) -> list[dict]:
    """
    Monta uma Árvore B para cada grau mínimo t, sempre com os MESMOS registros
    e na MESMA ordem de inserção, e mede o efeito do grau sobre a estrutura.

    registros: dicionários de clientes com a chave "id".
    Devolve uma linha por grau:
      {"t", "altura", "divisoes", "nos", "media_nos_visitados", "media_comparacoes"}

    As médias vêm de buscar TODOS os ids em cada árvore: nós visitados mostra
    o custo de descer a árvore (cresce com a altura); comparações mostra o custo
    dentro dos nós (cresce com o número de chaves por nó). Árvores com t maior
    ficam mais baixas, mas comparam mais chaves em cada nó.
    """
    resultado = []
    for t in graus:
        arvore = ArvoreB(t)
        for registro in registros:
            arvore.inserir(registro["id"], registro)

        total_nos_visitados = 0
        total_comparacoes = 0
        for registro in registros:
            arvore.buscar(registro["id"])
            total_nos_visitados += arvore._ultima_busca["nos_visitados"]
            total_comparacoes += arvore._ultima_busca["comparacoes"]

        quantidade = len(registros)
        metricas = arvore.obter_metricas()
        resultado.append({
            "t": t,
            "altura": metricas["altura"],
            "divisoes": metricas["divisoes"],
            "nos": metricas["total_nos"],
            "media_nos_visitados": round(total_nos_visitados / quantidade, 2) if quantidade else 0,
            "media_comparacoes": round(total_comparacoes / quantidade, 2) if quantidade else 0,
        })
    return resultado


# ---------- Comparação de graus ----------

def comparar_graus(registros: list[dict], graus=(2, 3, 5, 10)) -> list[dict]:
    """
    Monta uma Árvore B para cada grau mínimo t, com os MESMOS registros e na
    MESMA ordem de inserção, e mede o efeito de t sobre a estrutura.

    Para cada t devolve:
      t, max_chaves, altura, divisoes, nos,
      media_nos_visitados -> média de nós visitados ao buscar cada id;
      media_comparacoes   -> média de chaves comparadas nessas buscas.

    A ordem dos registros importa (ids inseridos já ordenados geram mais
    divisões). Para uma comparação representativa, passe os registros na
    ordem em que foram carregados, e não a saída de listar_em_ordem().
    """
    chaves = [int(registro["id"]) for registro in registros]
    resultado = []
    for t in graus:
        arvore = ArvoreB(t)
        for chave, registro in zip(chaves, registros):
            arvore.inserir(chave, registro)

        total_visitados = total_comparacoes = 0
        for chave in chaves:
            arvore.buscar(chave)
            busca = arvore.obter_metricas()["ultima_busca"]
            total_visitados += busca["nos_visitados"]
            total_comparacoes += busca["comparacoes"]

        n = len(chaves) or 1
        resultado.append({
            "t": t,
            "max_chaves": arvore.max_chaves,
            "altura": arvore.altura(),
            "divisoes": arvore._divisoes,
            "nos": arvore.total_nos(),
            "media_nos_visitados": round(total_visitados / n, 2),
            "media_comparacoes": round(total_comparacoes / n, 2),
        })
    return resultado
