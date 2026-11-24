# testes/teste_arvore_b.py
"""
Testes da Árvore B (estruturas/arvore_b.py).

Executar a partir da raiz do projeto:
    python -m unittest discover -s testes -p "teste_*.py" -v
"""

import random
import unittest

from estruturas import ArvoreB, comparar_graus


def gerar_ids(quantidade: int, semente: int = 42) -> list[int]:
    """IDs aleatórios de 5 dígitos, sem repetição (mesmo formato dos clientes)."""
    return random.Random(semente).sample(range(10000, 100000), quantidade)


def montar_arvore(ids: list[int], t: int = 3) -> ArvoreB:
    arvore = ArvoreB(t)
    for chave in ids:
        arvore.inserir(chave, {"id": chave})
    return arvore


class VerificadorInvariantes:
    """Confere as propriedades que definem uma Árvore B válida."""

    def verificar(self, teste: unittest.TestCase, arvore: ArvoreB) -> None:
        self.profundidades_folhas = set()
        self._verificar_no(teste, arvore, arvore.raiz, 0, True, float("-inf"), float("inf"))
        teste.assertLessEqual(len(self.profundidades_folhas), 1,
                              "Todas as folhas devem estar na mesma profundidade")

    def _verificar_no(self, teste, arvore, no, profundidade, eh_raiz, minimo, maximo):
        t = arvore.t
        if not eh_raiz:
            teste.assertGreaterEqual(len(no.chaves), t - 1, f"Nó com poucas chaves: {no.chaves}")
        teste.assertLessEqual(len(no.chaves), 2 * t - 1, f"Nó com chaves demais: {no.chaves}")
        teste.assertEqual(len(no.chaves), len(no.valores), "chaves e valores devem andar juntos")
        teste.assertEqual(no.chaves, sorted(no.chaves), "Chaves do nó devem estar ordenadas")
        for chave in no.chaves:
            teste.assertTrue(minimo < chave < maximo, f"Chave {chave} fora do intervalo do nó")

        if no.folha:
            teste.assertEqual(no.filhos, [], "Folha não pode ter filhos")
            self.profundidades_folhas.add(profundidade)
            return

        teste.assertEqual(len(no.filhos), len(no.chaves) + 1, "Nó interno com k chaves tem k+1 filhos")
        limites = [minimo] + no.chaves + [maximo]
        for i, filho in enumerate(no.filhos):
            self._verificar_no(teste, arvore, filho, profundidade + 1, False, limites[i], limites[i + 1])


class TesteArvoreVazia(unittest.TestCase):

    def test_arvore_vazia(self):
        arvore = ArvoreB()
        self.assertEqual(len(arvore), 0)
        self.assertIsNone(arvore.buscar(12345))
        self.assertEqual(arvore.listar_em_ordem(), [])
        self.assertEqual(arvore.listar_niveis(), [])
        self.assertEqual(arvore.obter_metricas()["altura"], 0)

    def test_grau_minimo_invalido(self):
        with self.assertRaises(ValueError):
            ArvoreB(1)


class TesteInsercaoEDivisao(unittest.TestCase):

    def test_primeira_divisao_da_raiz(self):
        # t = 3: a raiz comporta 5 chaves; a 6ª inserção obriga a dividir.
        arvore = montar_arvore([10, 20, 30, 40, 50], t=3)
        self.assertEqual(arvore.obter_metricas()["divisoes"], 0)
        self.assertEqual(arvore.obter_metricas()["altura"], 1)

        arvore.inserir(60, {"id": 60})
        metricas = arvore.obter_metricas()
        self.assertEqual(metricas["divisoes"], 1)
        self.assertEqual(metricas["altura"], 2)
        # A chave do meio (30) sobe para a nova raiz.
        self.assertEqual(arvore.listar_niveis(), [[[30]], [[10, 20], [40, 50, 60]]])

    def test_invariantes_com_ids_aleatorios(self):
        for t in (2, 3, 5, 10):
            with self.subTest(t=t):
                arvore = montar_arvore(gerar_ids(1000, semente=t), t=t)
                VerificadorInvariantes().verificar(self, arvore)
                self.assertEqual(len(arvore), 1000)

    def test_invariantes_com_ids_sequenciais(self):
        arvore = montar_arvore(list(range(1, 1001)), t=3)
        VerificadorInvariantes().verificar(self, arvore)

    def test_id_duplicado_e_recusado(self):
        ids = gerar_ids(200)
        arvore = montar_arvore(ids)
        divisoes_antes = arvore.obter_metricas()["divisoes"]

        self.assertFalse(arvore.inserir(ids[0], {"id": ids[0], "nome": "Outro"}))
        self.assertEqual(len(arvore), 200)
        self.assertEqual(arvore.obter_metricas()["divisoes"], divisoes_antes)
        self.assertNotIn("nome", arvore.buscar(ids[0]), "Duplicado não pode sobrescrever o registro")


class TesteBuscaEListagem(unittest.TestCase):

    def setUp(self):
        self.ids = gerar_ids(1000)
        self.arvore = montar_arvore(self.ids)

    def test_busca_encontra_todos(self):
        for chave in self.ids:
            self.assertEqual(self.arvore.buscar(chave)["id"], chave)

    def test_busca_aceita_id_em_texto(self):
        # Os ids chegam dos formulários como texto.
        self.assertEqual(self.arvore.buscar(str(self.ids[0]))["id"], self.ids[0])

    def test_busca_inexistente(self):
        self.assertIsNone(self.arvore.buscar(5))
        ultima = self.arvore.obter_metricas()["ultima_busca"]
        self.assertFalse(ultima["encontrado"])
        # Busca sem sucesso sempre desce até uma folha.
        self.assertEqual(ultima["nos_visitados"], self.arvore.obter_metricas()["altura"])

    def test_caminho_da_busca(self):
        chave = self.ids[123]
        self.arvore.buscar(chave)
        ultima = self.arvore.obter_metricas()["ultima_busca"]
        self.assertTrue(ultima["encontrado"])
        self.assertEqual(ultima["chave"], chave)
        self.assertEqual(ultima["caminho"][0], self.arvore.raiz.chaves, "Caminho começa na raiz")
        self.assertIn(chave, ultima["caminho"][-1], "Caminho termina no nó que contém a chave")
        self.assertEqual(ultima["nos_visitados"], len(ultima["caminho"]))
        self.assertLessEqual(ultima["nos_visitados"], self.arvore.obter_metricas()["altura"])
        self.assertGreaterEqual(ultima["comparacoes"], ultima["nos_visitados"])

    def test_listagem_em_ordem(self):
        self.assertEqual([r["id"] for r in self.arvore.listar_em_ordem()], sorted(self.ids))

    def test_listar_niveis(self):
        niveis = self.arvore.listar_niveis(max_niveis=2)
        self.assertEqual(len(niveis), 2)
        self.assertEqual(niveis[0], [self.arvore.raiz.chaves])
        self.assertEqual(len(niveis[1]), len(self.arvore.raiz.filhos))

    def test_metricas(self):
        metricas = self.arvore.obter_metricas()
        self.assertEqual(metricas["grau_minimo"], 3)
        self.assertEqual(metricas["max_chaves"], 5)
        self.assertEqual(metricas["elementos"], 1000)
        # Toda divisão cria um nó (o irmão da direita). Divisão da raiz cria também
        # a nova raiz, e acontece (altura - 1) vezes; somando a raiz inicial:
        # nós = divisões + (altura - 1) + 1 = divisões + altura.
        self.assertEqual(metricas["total_nos"], metricas["divisoes"] + metricas["altura"])


class TesteAtualizacao(unittest.TestCase):

    def test_atualizar_existente(self):
        ids = gerar_ids(300)
        arvore = montar_arvore(ids)
        niveis_antes = arvore.listar_niveis(max_niveis=10)

        self.assertTrue(arvore.atualizar(ids[10], {"id": ids[10], "status": "suspenso"}))
        self.assertEqual(arvore.buscar(ids[10])["status"], "suspenso")
        self.assertEqual(arvore.listar_niveis(max_niveis=10), niveis_antes, "Atualizar não muda a forma")

    def test_atualizar_inexistente(self):
        arvore = montar_arvore(gerar_ids(50))
        self.assertFalse(arvore.atualizar(5, {"id": 5}))
        self.assertEqual(len(arvore), 50)


class TesteComparacaoGraus(unittest.TestCase):

    def setUp(self):
        self.registros = [{"id": chave} for chave in gerar_ids(1000)]

    def test_formato(self):
        resultado = comparar_graus(self.registros, graus=(2, 3, 5, 10))
        self.assertEqual([linha["t"] for linha in resultado], [2, 3, 5, 10])
        for linha in resultado:
            self.assertEqual(set(linha), {"t", "altura", "divisoes", "nos",
                                          "media_nos_visitados", "media_comparacoes"})
            self.assertLessEqual(linha["media_nos_visitados"], linha["altura"])

    def test_grau_maior_deixa_arvore_mais_baixa(self):
        resultado = comparar_graus(self.registros, graus=(2, 3, 5, 10))
        alturas = [linha["altura"] for linha in resultado]
        nos = [linha["nos"] for linha in resultado]
        self.assertEqual(alturas, sorted(alturas, reverse=True))
        self.assertEqual(nos, sorted(nos, reverse=True))

    def test_confere_com_arvore_montada_a_parte(self):
        arvore = montar_arvore([r["id"] for r in self.registros], t=3)
        linha = comparar_graus(self.registros, graus=(3,))[0]
        metricas = arvore.obter_metricas()
        self.assertEqual(linha["altura"], metricas["altura"])
        self.assertEqual(linha["divisoes"], metricas["divisoes"])
        self.assertEqual(linha["nos"], metricas["total_nos"])

    def test_lista_vazia(self):
        resultado = comparar_graus([], graus=(3,))
        self.assertEqual(resultado[0]["media_nos_visitados"], 0)


if __name__ == "__main__":
    unittest.main()
