# testes/teste_arvore_b.py
"""
Testes da Árvore B (unittest, biblioteca padrão — nada a instalar).

Rodar a partir da raiz do projeto:
    python -m unittest discover -s testes -p "teste_*.py" -v
ou:
    python testes/teste_arvore_b.py
"""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from estruturas import ArvoreB, comparar_graus  # noqa: E402

SEED = 2026
QTD_CLIENTES = 1000
GRAUS = (2, 3, 5, 10)


def gerar_clientes(quantidade=QTD_CLIENTES, seed=SEED):
    """Mesmo formato combinado para o clientes.json: ids aleatórios de 5 dígitos."""
    ids = random.Random(seed).sample(range(10000, 99999), quantidade)
    return [{"id": i, "nome": f"Cliente {i}", "email": f"cliente{i}@email.com",
             "esim": f"ESIM-{i}", "pacote": 102, "status": "ativo"} for i in ids]


def montar_arvore(clientes, t=3):
    arvore = ArvoreB(t)
    for cliente in clientes:
        arvore.inserir(cliente["id"], cliente)
    return arvore


def validar_estrutura(teste, arvore):
    """
    Confere todas as propriedades de uma Árvore B percorrendo cada nó:
      - nó não-raiz entre t-1 e 2t-1 chaves; raiz entre 1 e 2t-1;
      - chaves ordenadas dentro do nó e dentro do intervalo herdado do pai;
      - nó interno com k chaves tem k+1 filhos; folha não tem filhos;
      - chaves e valores alinhados;
      - todas as folhas na mesma profundidade.
    """
    t = arvore.t
    profundidades_folhas = set()

    def visitar(no, profundidade, minimo, maximo, eh_raiz):
        qtd = len(no.chaves)
        if eh_raiz:
            teste.assertTrue(1 <= qtd <= 2 * t - 1, f"raiz com {qtd} chaves")
        else:
            teste.assertTrue(t - 1 <= qtd <= 2 * t - 1, f"nó com {qtd} chaves (t={t})")
        teste.assertEqual(len(no.chaves), len(no.valores))
        teste.assertEqual(no.chaves, sorted(no.chaves))
        for chave, valor in zip(no.chaves, no.valores):
            teste.assertEqual(chave, valor["id"])
            if minimo is not None:
                teste.assertGreater(chave, minimo)
            if maximo is not None:
                teste.assertLess(chave, maximo)

        if no.folha:
            teste.assertEqual(no.filhos, [])
            profundidades_folhas.add(profundidade)
            return
        teste.assertEqual(len(no.filhos), qtd + 1)
        limites = [minimo] + no.chaves + [maximo]
        for i, filho in enumerate(no.filhos):
            visitar(filho, profundidade + 1, limites[i], limites[i + 1], False)

    visitar(arvore.raiz, 1, None, None, True)
    teste.assertEqual(len(profundidades_folhas), 1, "folhas em profundidades diferentes")
    teste.assertEqual(profundidades_folhas.pop(), arvore.altura())


class TesteArvoreB1000Clientes(unittest.TestCase):
    """Carga de 1.000 clientes com o grau padrão do projeto (t = 3)."""

    @classmethod
    def setUpClass(cls):
        cls.clientes = gerar_clientes()
        cls.ids = [c["id"] for c in cls.clientes]
        cls.arvore = montar_arvore(cls.clientes)

    def test_saida_em_ordem_completa_e_ordenada(self):
        ids_listados = [c["id"] for c in self.arvore.listar_em_ordem()]
        self.assertEqual(ids_listados, sorted(self.ids))

    def test_propriedades_da_arvore_b(self):
        validar_estrutura(self, self.arvore)

    def test_busca_encontra_todos(self):
        for cliente in self.clientes:
            self.assertIs(self.arvore.buscar(cliente["id"]), cliente)

    def test_busca_de_id_inexistente(self):
        existentes = set(self.ids)
        ausentes = [i for i in range(10000, 10500) if i not in existentes][:50]
        for chave in ausentes:
            self.assertIsNone(self.arvore.buscar(chave))

    def test_altura_esperada_para_t3(self):
        # 1.000 chaves com t = 3: no mínimo 4 níveis (6^4 - 1 >= 1000)
        # e na prática 5 com ids aleatórios.
        self.assertIn(self.arvore.altura(), (4, 5))

    def test_metricas(self):
        m = self.arvore.obter_metricas()
        for campo in ("grau_minimo", "max_chaves", "elementos", "altura",
                      "total_nos", "divisoes", "ultima_busca"):
            self.assertIn(campo, m)
        self.assertEqual(m["grau_minimo"], 3)
        self.assertEqual(m["max_chaves"], 5)
        self.assertEqual(m["elementos"], QTD_CLIENTES)
        # Cada divisão cria 1 nó; cada divisão da raiz cria mais 1 (a nova raiz).
        self.assertEqual(m["total_nos"], 1 + m["divisoes"] + (m["altura"] - 1))

    def test_ultima_busca_registra_caminho(self):
        chave = self.ids[123]
        self.arvore.buscar(chave)
        busca = self.arvore.obter_metricas()["ultima_busca"]
        self.assertEqual(busca["chave"], chave)
        self.assertTrue(busca["encontrado"])
        self.assertEqual(busca["nos_visitados"], len(busca["caminho"]))
        self.assertEqual(busca["caminho"][0], self.arvore.raiz.chaves)
        self.assertIn(chave, busca["caminho"][-1])
        self.assertLessEqual(busca["nos_visitados"], self.arvore.altura())
        self.assertGreaterEqual(busca["comparacoes"], busca["nos_visitados"])

    def test_busca_sem_sucesso_desce_ate_a_folha(self):
        self.arvore.buscar(5)  # menor que qualquer id de 5 dígitos
        busca = self.arvore.obter_metricas()["ultima_busca"]
        self.assertFalse(busca["encontrado"])
        self.assertEqual(busca["nos_visitados"], self.arvore.altura())

    def test_listar_niveis(self):
        niveis = self.arvore.listar_niveis()
        self.assertEqual(len(niveis), 3)
        self.assertEqual(niveis[0], [self.arvore.raiz.chaves])
        self.assertEqual(len(niveis[1]), len(self.arvore.raiz.chaves) + 1)
        for nivel in niveis:
            for no in nivel:
                self.assertIsInstance(no, list)
                self.assertTrue(all(isinstance(c, int) for c in no))
        self.assertEqual(len(self.arvore.listar_niveis(max_niveis=1)), 1)


class TesteOperacoes(unittest.TestCase):
    """Comportamento de inserir/atualizar combinado no contrato."""

    def setUp(self):
        self.clientes = gerar_clientes(200, seed=7)
        self.arvore = montar_arvore(self.clientes)

    def test_id_duplicado_recusado_sem_sobrescrever(self):
        original = self.clientes[0]
        divisoes_antes = self.arvore.obter_metricas()["divisoes"]
        self.assertFalse(self.arvore.inserir(original["id"], {"id": original["id"], "nome": "X"}))
        self.assertIs(self.arvore.buscar(original["id"]), original)
        self.assertEqual(len(self.arvore), 200)
        self.assertEqual(self.arvore.obter_metricas()["divisoes"], divisoes_antes)

    def test_atualizar_existente(self):
        chave = self.clientes[10]["id"]
        novo = {"id": chave, "nome": "Nome Alterado", "pacote": 301}
        self.assertTrue(self.arvore.atualizar(chave, novo))
        self.assertEqual(self.arvore.buscar(chave)["nome"], "Nome Alterado")
        self.assertEqual(len(self.arvore), 200)
        validar_estrutura(self, self.arvore)

    def test_atualizar_inexistente(self):
        self.assertFalse(self.arvore.atualizar(5, {"id": 5}))
        self.assertIsNone(self.arvore.buscar(5))

    def test_metricas_mudam_apos_insercoes(self):
        antes = self.arvore.obter_metricas()
        for chave in range(1, 51):
            self.assertTrue(self.arvore.inserir(chave, {"id": chave}))
        depois = self.arvore.obter_metricas()
        self.assertEqual(depois["elementos"], antes["elementos"] + 50)
        self.assertGreater(depois["divisoes"], antes["divisoes"])
        self.assertGreater(depois["total_nos"], antes["total_nos"])
        validar_estrutura(self, self.arvore)

    def test_chave_em_texto_e_convertida(self):
        self.assertTrue(self.arvore.inserir("12345", {"id": 12345}))
        self.assertIsNotNone(self.arvore.buscar(12345))
        self.assertIsNotNone(self.arvore.buscar("12345"))

    def test_arvore_vazia(self):
        vazia = ArvoreB()
        m = vazia.obter_metricas()
        self.assertEqual((m["elementos"], m["altura"], m["divisoes"]), (0, 0, 0))
        self.assertEqual(m["ultima_busca"], {})  # antes de qualquer busca
        self.assertEqual(vazia.listar_em_ordem(), [])
        self.assertEqual(vazia.listar_niveis(), [])
        self.assertIsNone(vazia.buscar(10))

    def test_grau_invalido(self):
        with self.assertRaises(ValueError):
            ArvoreB(1)


class TesteOutrosGraus(unittest.TestCase):
    """Mesmas propriedades para todos os graus e também para ids em sequência."""

    def test_propriedades_para_varios_graus(self):
        clientes = gerar_clientes()
        for t in GRAUS:
            with self.subTest(t=t):
                arvore = montar_arvore(clientes, t)
                validar_estrutura(self, arvore)
                self.assertEqual([c["id"] for c in arvore.listar_em_ordem()],
                                 sorted(c["id"] for c in clientes))

    def test_insercao_em_ordem_crescente(self):
        clientes = sorted(gerar_clientes(), key=lambda c: c["id"])
        for t in GRAUS:
            with self.subTest(t=t):
                validar_estrutura(self, montar_arvore(clientes, t))


class TesteCompararGraus(unittest.TestCase):

    def test_resultado(self):
        resultado = comparar_graus(gerar_clientes())
        self.assertEqual([r["t"] for r in resultado], list(GRAUS))
        for r in resultado:
            for campo in ("t", "altura", "divisoes", "nos", "media_nos_visitados"):
                self.assertIn(campo, r)
            # Busca bem-sucedida visita no máximo "altura" nós.
            self.assertLessEqual(r["media_nos_visitados"], r["altura"])
        # Grau maior => árvore mais baixa, menos nós e menos divisões.
        for menor, maior in zip(resultado, resultado[1:]):
            self.assertLessEqual(maior["altura"], menor["altura"])
            self.assertLess(maior["nos"], menor["nos"])
            self.assertLess(maior["divisoes"], menor["divisoes"])

    def test_graus_personalizados(self):
        resultado = comparar_graus(gerar_clientes(100), graus=[4])
        self.assertEqual(len(resultado), 1)
        self.assertEqual(resultado[0]["t"], 4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
