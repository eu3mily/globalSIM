"""Testes do Módulo 2: BFS, DFS, caminho com menos saltos e desenho SVG."""

import unittest

from estruturas import Grafo
from servicos.visualizacao import montar_desenho

PAISES = ["BR", "CA", "ES", "FR", "IT", "JP", "PT", "US"]
ARESTAS = [
    ("BR", "ES", 140), ("BR", "PT", 120), ("BR", "US", 110), ("CA", "JP", 140),
    ("CA", "US", 25), ("ES", "FR", 25), ("ES", "IT", 60), ("ES", "PT", 15),
    ("FR", "IT", 30), ("FR", "PT", 35), ("FR", "US", 90), ("IT", "JP", 210),
    ("JP", "US", 150),
]


def montar_rede():
    g = Grafo()
    for c in PAISES:
        g.adicionar_vertice(c)
    for origem, destino, latencia in ARESTAS:
        g.adicionar_aresta(origem, destino, latencia)
    return g


class TestBuscasGrafo(unittest.TestCase):
    def setUp(self):
        self.g = montar_rede()

    def test_bfs_ordem_do_guia(self):
        r = self.g.bfs("BR")
        self.assertEqual(r["ordem"], ["BR", "ES", "PT", "US", "FR", "IT", "CA", "JP"])

    def test_bfs_niveis_e_arestas_examinadas(self):
        r = self.g.bfs("BR")
        self.assertEqual(r["nivel"]["ES"], 1)
        self.assertEqual(r["nivel"]["IT"], 2)
        self.assertEqual(r["nivel"]["CA"], 2)
        self.assertEqual(r["arestas_examinadas"], 26)  # cada aresta vista uma vez de cada lado

    def test_bfs_pai_de_it_e_es(self):
        r = self.g.bfs("BR")
        self.assertEqual(r["pai"]["ES"], "BR")
        self.assertEqual(r["pai"]["IT"], "ES")

    def test_dfs_ordem_do_guia(self):
        r = self.g.dfs("BR")
        self.assertEqual(r["ordem"], ["BR", "ES", "FR", "IT", "JP", "CA", "US", "PT"])

    def test_dfs_visita_tudo_e_registra_pilha(self):
        r = self.g.dfs("BR")
        self.assertEqual(r["nao_alcancados"], [])
        self.assertEqual(r["arestas_examinadas"], 26)
        self.assertGreaterEqual(r["maior_pilha"], 2)

    def test_caminho_menos_saltos_br_it(self):
        self.assertEqual(self.g.caminho_menos_saltos("BR", "IT"), ["BR", "ES", "IT"])

    def test_pais_isolado_aparece_em_nao_alcancados(self):
        self.g.adicionar_vertice("ZZ")
        self.assertEqual(self.g.bfs("BR")["nao_alcancados"], ["ZZ"])
        self.assertEqual(self.g.dfs("BR")["nao_alcancados"], ["ZZ"])
        self.assertEqual(self.g.caminho_menos_saltos("BR", "ZZ"), [])

    def test_origem_inexistente_levanta_erro(self):
        with self.assertRaises(ValueError):
            self.g.bfs("XX")
        with self.assertRaises(ValueError):
            self.g.dfs("XX")

    def test_desenho_destaca_caminho(self):
        d = montar_desenho(self.g, caminho=["BR", "ES", "IT"])
        self.assertEqual(sum(1 for l in d["linhas"] if l["destaque"]), 2)
        self.assertEqual(sum(1 for n in d["nos"] if n["destaque"]), 3)

    def test_desenho_tem_coordenadas_para_todos_os_paises(self):
        d = montar_desenho(self.g, rotulos={"BR": "1º"})
        self.assertEqual(len(d["nos"]), len(PAISES))
        for n in d["nos"]:
            self.assertIsInstance(n["x"], (int, float))
            self.assertIsInstance(n["y"], (int, float))
        self.assertEqual(next(n for n in d["nos"] if n["codigo"] == "BR")["rotulo"], "1º")


class TestRotaBuscas(unittest.TestCase):
    def test_pagina_responde_com_bfs_dfs_e_caminho(self):
        from app import app

        resposta = app.test_client().get("/rede/buscas?origem=BR&destino=IT")
        self.assertEqual(resposta.status_code, 200)
        texto = resposta.get_data(as_text=True)
        self.assertIn("BFS a partir de BR", texto)
        self.assertIn("DFS a partir de BR", texto)
        self.assertIn("BR → ES → IT", texto)
        self.assertIn("<svg", texto)


if __name__ == "__main__":
    unittest.main()
