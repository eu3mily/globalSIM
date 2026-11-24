"""Módulo 1 — estrutura do Grafo e persistência do rede.json."""
import json
import os
import tempfile
import unittest

from estruturas import Grafo

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REDE = os.path.join(BASE, "arquivos", "rede.json")


class TesteGrafo(unittest.TestCase):
    def setUp(self):
        self.g = Grafo()
        self.g.carregar_json(REDE)

    def test_carga_do_rede_json(self):
        r = self.g.resumo()
        self.assertEqual((r["vertices"], r["arestas"]), (8, 13))
        self.assertEqual(r["isolados"], [])

    def test_aresta_nos_dois_sentidos(self):
        self.assertEqual(self.g.latencia("BR", "PT"), 120)
        self.assertEqual(self.g.latencia("PT", "BR"), 120)

    def test_validacoes_da_aresta(self):
        with self.assertRaises(ValueError):
            self.g.adicionar_aresta("BR", "BR", 10)       # laço
        with self.assertRaises(ValueError):
            self.g.adicionar_aresta("BR", "XX", 10)       # vértice inexistente
        with self.assertRaises(ValueError):
            self.g.adicionar_aresta("BR", "JP", 0)        # latência não positiva

    def test_atualizar_latencia_nao_duplica_aresta(self):
        self.assertFalse(self.g.adicionar_aresta("BR", "PT", 99))
        self.assertEqual(self.g.latencia("PT", "BR"), 99)
        self.assertEqual(self.g.resumo()["arestas"], 13)

    def test_remover_vertice_remove_conexoes(self):
        self.g.remover_vertice("FR")
        self.assertFalse(self.g.existe_vertice("FR"))
        self.assertNotIn("FR", [v for v, _ in self.g.vizinhos("PT")])
        self.assertEqual(self.g.resumo()["arestas"], 9)

    def test_carga_ignora_pais_fora_da_tabela_hash(self):
        g = Grafo()
        avisos = g.carregar_json(REDE, codigos_validos=lambda c: c != "JP")
        self.assertFalse(g.existe_vertice("JP"))
        self.assertTrue(any("JP" in a for a in avisos))

    def test_salvar_e_recarregar(self):
        self.g.adicionar_aresta("BR", "JP", 300)
        with tempfile.TemporaryDirectory() as pasta:
            caminho = os.path.join(pasta, "rede.json")
            self.g.salvar_json(caminho)
            outro = Grafo()
            outro.carregar_json(caminho)
            self.assertEqual(outro.arestas(), self.g.arestas())
            with open(caminho, encoding="utf-8") as f:
                self.assertIn("vertices", json.load(f))


if __name__ == "__main__":
    unittest.main()
