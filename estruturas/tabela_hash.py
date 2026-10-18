# estruturas/tabela_hash.py

class ParChaveValor:
    def __init__(self, chave: str, valor: dict):
        self.chave = chave.upper().strip()
        self.valor = valor

class TabelaHashPaises:
    """
    Tabela Hash com Encadeamento Separado (Separate Chaining).
    Chave: Código ISO de 2 letras (ex: 'BR', 'US', 'IT').
    Valor: Dicionário contendo os dados do país.
    """
    def __init__(self, capacidade_inicial: int = 11):
        self.capacidade = capacidade_inicial
        self.tamanho = 0
        self.colisoes_totais = 0
        # Cria lista de baldes (buckets)
        self.baldes = [[] for _ in range(self.capacidade)]

    def _funcao_hash(self, chave: str) -> int:
        # Função hash polinomial ponderada
        hash_val = 0
        p = 31
        for i, char in enumerate(chave):
            hash_val = (hash_val * p + ord(char)) % self.capacidade
        return hash_val

    def _fator_de_carga(self) -> float:
        return self.tamanho / self.capacidade

    def _redimensionar(self):
        nova_capacidade = self.capacidade * 2 + 1
        antigos_baldes = self.baldes

        self.capacidade = nova_capacidade
        self.baldes = [[] for _ in range(self.capacidade)]
        self.tamanho = 0
        self.colisoes_totais = 0

        for balde in antigos_baldes:
            for par in balde:
                self.inserir(par.chave, par.valor)

    def inserir(self, chave: str, valor: dict) -> bool:
        chave = chave.upper().strip()
        indice = self._funcao_hash(chave)
        balde = self.baldes[indice]

        # Atualização se chave já existe
        for par in balde:
            if par.chave == chave:
                par.valor = valor
                return False

        # Detecção de colisão se o balde já tem elementos
        if len(balde) > 0:
            self.colisoes_totais += 1

        balde.append(ParChaveValor(chave, valor))
        self.tamanho += 1

        if self._fator_de_carga() > 0.75:
            self._redimensionar()
        return True

    def buscar(self, chave: str):
        chave = chave.upper().strip()
        indice = self._funcao_hash(chave)
        balde = self.baldes[indice]

        for par in balde:
            if par.chave == chave:
                return par.valor
        return None

    def remover(self, chave: str) -> bool:
        chave = chave.upper().strip()
        indice = self._funcao_hash(chave)
        balde = self.baldes[indice]

        for i, par in enumerate(balde):
            if par.chave == chave:
                balde.pop(i)
                self.tamanho -= 1
                return True
        return False

    def listar_todos(self) -> list:
        todos = []
        for balde in self.baldes:
            for par in balde:
                todos.append(par.valor)
        return todos

    def obter_metricas(self) -> dict:
        """Instrumentação exigida para análise da estrutura"""
        distribuicao = [len(b) for b in self.baldes]
        maior_balde = max(distribuicao) if distribuicao else 0
        return {
            "capacidade": self.capacidade,
            "elementos": self.tamanho,
            "fator_de_carga": round(self._fator_de_carga(), 3),
            "colisoes_registradas": self.colisoes_totais,
            "maior_cadeia": maior_balde
        }
