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
        """Desce da raiz até a chave. Devolve (nó, índice) ou (None, -1)."""
        no = self.raiz
        while True:
            i = self._posicao(no, chave)
            if i < len(no.chaves) and no.chaves[i] == chave:
                return no, i
            if no.folha:
                return None, -1
            no = no.filhos[i]

    def buscar(self, chave: int) -> dict | None:
        """Devolve o registro do cliente com esse id, ou None se não existir."""
        no, i = self._localizar(int(chave))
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
        no, i = self._localizar(int(chave))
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
