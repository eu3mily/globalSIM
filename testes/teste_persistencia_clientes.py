# testes/teste_persistencia_clientes.py
"""
Testes da persistência dos clientes (clientes.json <-> Árvore B) e do gerador.

Executar a partir da raiz do projeto:
    python -m unittest discover -s testes -p "teste_*.py" -v

Os testes gravam apenas em uma pasta temporária; o arquivos/clientes.json real
nunca é alterado.
"""

import json
import os
import tempfile
import unittest

import app
from scripts.gerar_clientes import gerar_clientes


class TesteGerador(unittest.TestCase):

    def test_reproduzivel_e_unico(self):
        clientes = gerar_clientes(1000, semente=2026)
        self.assertEqual(clientes, gerar_clientes(1000, semente=2026), "Mesma semente, mesma base")
        self.assertEqual(len({c["id"] for c in clientes}), 1000)
        self.assertEqual(len({c["email"] for c in clientes}), 1000)
        esims = [c["esim"] for c in clientes if c["esim"]]
        self.assertEqual(len(esims), len(set(esims)), "eSIMs não podem se repetir")
        self.assertEqual([c["ordem_cadastro"] for c in clientes], list(range(1, 1001)))

    def test_formato_dos_registros(self):
        for cliente in gerar_clientes(300, semente=1):
            self.assertTrue(10000 <= cliente["id"] <= 99999)
            self.assertIn(cliente["status"], ("ativo", "inativo", "suspenso"))
            if cliente["esim"] is None:
                self.assertIsNone(cliente["pacote"])
            else:
                self.assertRegex(cliente["esim"], r"^ESIM-\d{5}$")
                self.assertIn(cliente["pacote"], (101, 102, 201, 202, 301))


class TestePersistenciaClientes(unittest.TestCase):

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.caminho = os.path.join(self.pasta.name, "clientes.json")
        self.clientes = gerar_clientes(1000, semente=99)
        with open(self.caminho, "w", encoding="utf-8") as arquivo:
            json.dump(self.clientes, arquivo)

    def tearDown(self):
        self.pasta.cleanup()
        app.carregar_clientes()  # devolve o app ao estado do arquivo real

    def test_carga_insere_todos_na_arvore(self):
        app.carregar_clientes(self.caminho)
        self.assertEqual(len(app.arvore_clientes), 1000)
        alvo = self.clientes[500]
        self.assertEqual(app.arvore_clientes.buscar(alvo["id"]), alvo)
        self.assertEqual(app.proxima_ordem_cadastro, 1001)

    def test_reiniciar_reconstroi_a_mesma_arvore(self):
        app.carregar_clientes(self.caminho)
        antes_niveis = app.arvore_clientes.listar_niveis(max_niveis=99)
        antes = app.arvore_clientes.obter_metricas()

        app.salvar_clientes(self.caminho)   # grava...
        app.carregar_clientes(self.caminho)  # ...e "reinicia o servidor"

        depois = app.arvore_clientes.obter_metricas()
        self.assertEqual(app.arvore_clientes.listar_niveis(max_niveis=99), antes_niveis)
        for campo in ("altura", "total_nos", "divisoes", "elementos"):
            self.assertEqual(depois[campo], antes[campo], campo)

    def test_arquivo_gravado_na_ordem_de_cadastro(self):
        app.carregar_clientes(self.caminho)
        app.salvar_clientes(self.caminho)
        with open(self.caminho, encoding="utf-8") as arquivo:
            gravados = json.load(arquivo)
        self.assertEqual([c["ordem_cadastro"] for c in gravados], list(range(1, 1001)))
        self.assertFalse(os.path.exists(self.caminho + ".tmp"), "Arquivo temporário deve sumir")

    def test_cliente_novo_vai_para_o_fim(self):
        app.carregar_clientes(self.caminho)
        novo = {"id": 5, "nome": "Teste", "email": "t@email.com", "esim": None,
                "pacote": None, "status": "inativo", "ordem_cadastro": app.reservar_ordem_cadastro()}
        app.arvore_clientes.inserir(novo["id"], novo)
        app.salvar_clientes(self.caminho)
        app.carregar_clientes(self.caminho)
        self.assertEqual(app.arvore_clientes.buscar(5)["ordem_cadastro"], 1001)
        self.assertEqual(app.proxima_ordem_cadastro, 1002)

    def test_id_repetido_no_arquivo_e_erro(self):
        repetido = dict(self.clientes[0], ordem_cadastro=2000)
        with open(self.caminho, "w", encoding="utf-8") as arquivo:
            json.dump(self.clientes + [repetido], arquivo)
        with self.assertRaises(ValueError):
            app.carregar_clientes(self.caminho)

    def test_sem_arquivo_comeca_vazio(self):
        app.carregar_clientes(os.path.join(self.pasta.name, "nao_existe.json"))
        self.assertEqual(len(app.arvore_clientes), 0)
        self.assertEqual(app.proxima_ordem_cadastro, 1)


if __name__ == "__main__":
    unittest.main()
