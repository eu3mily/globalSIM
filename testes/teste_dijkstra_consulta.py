"""Módulo 3 — Dijkstra e consulta final integrada.

Executar a partir da raiz do projeto:
    python -m unittest discover -s testes -p "teste_*.py" -v
"""
import os
import unittest

from estruturas import ArvoreB, Grafo, TabelaHashPaises
from servicos.consulta_conectividade import consultar_conectividade

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REDE = os.path.join(BASE, "arquivos", "rede.json")
PAISES = {"BR": ("Brasil", "América do Sul"), "PT": ("Portugal", "Europa"),
          "ES": ("Espanha", "Europa"), "FR": ("França", "Europa"), "IT": ("Itália", "Europa"),
          "US": ("Estados Unidos", "América do Norte"), "CA": ("Canadá", "América do Norte"),
          "JP": ("Japão", "Ásia"), "DE": ("Alemanha", "Europa")}


class TesteDijkstra(unittest.TestCase):
    def setUp(self):
        self.g = Grafo()
        self.g.carregar_json(REDE)

    def test_rota_do_enunciado(self):
        r = self.g.dijkstra("BR", "IT")
        self.assertEqual(r["caminho"], ["BR", "PT", "FR", "IT"])
        self.assertEqual(r["latencia_total"], 185)
        self.assertEqual((r["extracoes"], r["relaxamentos"]), (7, 10))

    def test_distancias_a_partir_da_origem(self):
        r = self.g.dijkstra("BR")
        self.assertEqual(r["distancias"], {"BR": 0, "CA": 135, "ES": 135, "FR": 155,
                                           "IT": 185, "JP": 260, "PT": 120, "US": 110})
        self.assertNotIn("caminho", r)

    def test_menor_latencia_nao_e_menos_saltos(self):
        self.assertEqual(self.g.caminho_menos_saltos("BR", "IT"), ["BR", "ES", "IT"])
        self.assertLess(self.g.dijkstra("BR", "IT")["latencia_total"],
                        self.g.latencia("BR", "ES") + self.g.latencia("ES", "IT"))

    def test_recalcula_sem_uma_conexao(self):
        self.g.remover_aresta("PT", "FR")
        r = self.g.dijkstra("BR", "IT")
        self.assertEqual((r["caminho"], r["latencia_total"]), (["BR", "PT", "ES", "FR", "IT"], 190))

    def test_sem_rota(self):
        self.g.adicionar_vertice("DE")
        r = self.g.dijkstra("BR", "DE")
        self.assertEqual((r["caminho"], r["latencia_total"]), ([], None))
        self.assertIsNone(self.g.dijkstra("BR")["distancias"]["DE"])

    def test_origem_igual_ao_destino_e_codigo_normalizado(self):
        r = self.g.dijkstra(" it ", "it")
        self.assertEqual((r["caminho"], r["latencia_total"]), (["IT"], 0))

    def test_pais_fora_da_rede(self):
        with self.assertRaises(ValueError):
            self.g.dijkstra("BR", "XX")
        with self.assertRaises(ValueError):
            self.g.dijkstra("XX")

    def test_instrumentacao(self):
        antes = self.g.metricas["execucoes_dijkstra"]
        self.g.dijkstra("BR", "IT")
        self.assertEqual(self.g.metricas["execucoes_dijkstra"], antes + 1)


class TesteConsulta(unittest.TestCase):
    def setUp(self):
        self.tabela = TabelaHashPaises()
        for codigo, (nome, regiao) in PAISES.items():
            self.tabela.inserir(codigo, {"codigo": codigo, "pais": nome, "regiao": regiao,
                                         "operadora": f"Operadora {codigo}", "tecnologia": "5G"})
        self.arvore = ArvoreB(3)
        self.arvore.inserir(77085, {"id": 77085, "nome": "Cliente Europa", "esim": "ESIM-11111",
                                    "pacote": 102, "status": "ativo"})
        self.arvore.inserir(25613, {"id": 25613, "nome": "Cliente América", "esim": "ESIM-22222",
                                    "pacote": 201, "status": "ativo"})
        self.arvore.inserir(94829, {"id": 94829, "nome": "Sem Pacote", "esim": None,
                                    "pacote": None, "status": "inativo"})
        self.g = Grafo()
        self.g.carregar_json(REDE)

    def consultar(self, id_cliente, destino, origem="BR"):
        return consultar_conectividade(self.arvore, self.tabela, self.g, id_cliente, origem, destino)

    def test_consulta_completa(self):
        r = self.consultar("77085", "it")
        self.assertTrue(r["ok"])
        self.assertEqual([e["estrutura"] for e in r["etapas"]],
                         ["Árvore B", "Tabela Hash", "Pacotes", "Grafo", "Grafo — Dijkstra", "Resultado"])
        self.assertEqual(r["rota"]["nomes"], ["Brasil", "Portugal", "França", "Itália"])
        self.assertEqual(r["rota"]["latencia_total"], 185)
        self.assertEqual(sum(t["latencia"] for t in r["rota"]["trechos"]), 185)
        self.assertEqual(r["rota"]["menos_saltos"], ["BR", "ES", "IT"])
        self.assertTrue(r["pacote_cobre"])
        self.assertEqual(r["avisos"], [])

    def test_pacote_que_nao_cobre_gera_aviso(self):
        r = self.consultar("25613", "IT")
        self.assertTrue(r["ok"])
        self.assertFalse(r["pacote_cobre"])
        self.assertIn("não cobre", r["avisos"][0])

    def test_para_na_estrutura_que_falhou(self):
        self.assertEqual(self.consultar("12345", "IT")["etapas"][-1]["estrutura"], "Árvore B")
        self.assertEqual(self.consultar("77085", "XX")["etapas"][-1]["estrutura"], "Tabela Hash")
        self.assertEqual(self.consultar("94829", "IT")["etapas"][-1]["estrutura"], "Pacotes")
        self.assertEqual(self.consultar("77085", "DE")["etapas"][-1]["estrutura"], "Grafo")
        self.assertFalse(self.consultar("abc", "IT")["ok"])
        self.assertFalse(self.consultar("", "IT")["ok"])

    def test_sem_rota_para_no_dijkstra(self):
        self.g.adicionar_vertice("DE")
        r = self.consultar("77085", "DE")
        self.assertFalse(r["ok"])
        self.assertEqual(r["etapas"][-1]["estrutura"], "Grafo — Dijkstra")


class TesteRotaConsultaRede(unittest.TestCase):
    """Página /consulta-rede com as estruturas reais do app (só leitura)."""

    @classmethod
    def setUpClass(cls):
        import app as modulo_app
        modulo_app.app.config["TESTING"] = True
        cls.cliente = modulo_app.app.test_client()

    def test_pagina_vazia(self):
        resposta = self.cliente.get("/consulta-rede")
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("Consulta de conectividade", resposta.get_data(as_text=True))

    def test_card_do_enunciado(self):
        html = self.cliente.get("/consulta-rede?cliente=77085&origem=BR&destino=IT").get_data(as_text=True)
        for trecho in ("Europa Plus", "10 GB", "30 dias", "Itália",
                       "Brasil → Portugal → França → Itália", "185 ms"):
            self.assertIn(trecho, html)

    def test_falha_mostra_a_etapa(self):
        html = self.cliente.get("/consulta-rede?cliente=12345&destino=IT").get_data(as_text=True)
        self.assertIn("list-group-item-danger", html)
        self.assertIn("não encontrado", html)

    def test_links_no_menu_e_na_consulta_da_etapa2(self):
        self.assertIn('href="/consulta-rede"', self.cliente.get("/").get_data(as_text=True))
        self.assertIn('href="/consulta-rede"', self.cliente.get("/consulta").get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
