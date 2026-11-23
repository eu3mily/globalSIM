# testes/teste_consulta_planejador.py
"""
Testes da consulta integrada (/consulta), do Planejador de Viagem v2 (/planejador)
e do serviço servicos/planejador.py.

Executar a partir da raiz do projeto:
    python -m unittest discover -s testes -p "teste_*.py" -v
Os dados dos clientes são gravados só numa pasta temporária.
"""

import json
import os
import tempfile
import unittest

from flask import template_rendered

import app as modulo_app
from scripts.gerar_clientes import gerar_clientes
from servicos.pacotes import buscar_pacote, pacote_cobre
from servicos.planejador import analisar_roteiro, normalizar_destinos, peso_tecnologia


class TesteServicoPlanejador(unittest.TestCase):
    """Lógica pura: não depende de rotas nem de clientes."""

    def analisar(self, roteiro, dias=10, perfil="moderado"):
        return analisar_roteiro(modulo_app.tabela_paises, modulo_app.arvore_clientes, roteiro, None, dias, perfil)

    def test_normalizar_remove_repetidos_e_aceita_separadores(self):
        self.assertEqual(normalizar_destinos("br, BR, pt br;es"), ["BR", "PT", "ES"])

    def test_peso_tecnologia(self):
        self.assertEqual(peso_tecnologia("5G"), 1.0)
        self.assertEqual(peso_tecnologia("4G LTE"), 0.7)
        self.assertEqual(peso_tecnologia("3G"), 0.4)
        self.assertEqual(peso_tecnologia("desconhecida"), 0.0)

    def test_indice_sem_cliente_usa_70_30(self):
        # IT: 100% coberto e tecnologia 5G (1,0). Sem cliente: 0,7 x 1 + 0,3 x 1 = 100.
        self.assertEqual(self.analisar("IT")["indice"], 100.0)

    def test_roteiro_repetido_conta_cada_destino_uma_vez(self):
        resultado = self.analisar("BR, br, PT, PT")
        self.assertEqual([d["codigo"] for d in resultado["destinos"]], ["BR", "PT"])
        self.assertEqual(resultado["cobertura_pct"], 100.0)

    def test_pais_fora_da_rede_reduz_a_cobertura(self):
        resultado = self.analisar("BR, XX")
        self.assertEqual(resultado["cobertura_pct"], 50.0)
        self.assertFalse(next(d for d in resultado["destinos"] if d["codigo"] == "XX")["coberto"])

    def test_japao_so_e_atendido_pelo_global(self):
        resultado = self.analisar("JP", dias=5)
        self.assertEqual([p["codigo"] for p in resultado["recomendacao"]["pacotes"]], [301])

    def test_entrada_invalida_devolve_erro(self):
        self.assertIn("erro", self.analisar(""))
        self.assertIn("erro", self.analisar("BR", dias=0))
        self.assertIn("erro", analisar_roteiro(modulo_app.tabela_paises, modulo_app.arvore_clientes,
                                               "BR", None, 5, "inexistente"))


class TesteRotasConsultaPlanejador(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = modulo_app.app
        cls.app.config["TESTING"] = True

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.caminho_original = modulo_app.CAMINHO_CLIENTES
        modulo_app.CAMINHO_CLIENTES = os.path.join(self.pasta.name, "clientes.json")

        self.clientes = gerar_clientes(1000, semente=5)
        with open(modulo_app.CAMINHO_CLIENTES, "w", encoding="utf-8") as arquivo:
            json.dump(self.clientes, arquivo)
        modulo_app.carregar_clientes()

        self.com_pacote = next(c for c in self.clientes if c["pacote"] and c["status"] == "ativo")
        ids = {c["id"] for c in self.clientes}
        self.id_inexistente = next(i for i in range(10000, 99999) if i not in ids)
        self.cliente = self.app.test_client()

        self.renderizados = []
        template_rendered.connect(self._registrar, self.app, weak=False)

    def tearDown(self):
        template_rendered.disconnect(self._registrar, self.app)
        modulo_app.CAMINHO_CLIENTES = self.caminho_original
        modulo_app.carregar_clientes()
        self.pasta.cleanup()

    def _registrar(self, remetente, template, context, **extra):
        self.renderizados.append((template.name, context))

    def contexto(self, nome_template):
        return next(ctx for nome, ctx in reversed(self.renderizados) if nome == nome_template)

    # ----- /consulta -----

    def test_consulta_get_responde(self):
        self.assertEqual(self.cliente.get("/consulta").status_code, 200)

    def test_consulta_id_invalido_mostra_erro(self):
        self.cliente.post("/consulta", data={"id_cliente": "123", "codigo": "BR"})
        ctx = self.contexto("consulta.html")
        self.assertTrue(any("inválido" in e for e in ctx["erros"]))
        self.assertIsNone(ctx["cliente"])

    def test_consulta_cliente_inexistente(self):
        self.cliente.post("/consulta", data={"id_cliente": str(self.id_inexistente), "codigo": "BR"})
        ctx = self.contexto("consulta.html")
        self.assertTrue(any("não encontrado" in e for e in ctx["erros"]))

    def test_consulta_cliente_com_pacote_e_pais(self):
        self.cliente.post("/consulta", data={"id_cliente": str(self.com_pacote["id"]), "codigo": "IT"})
        ctx = self.contexto("consulta.html")
        self.assertEqual(ctx["cliente"]["id"], self.com_pacote["id"])
        self.assertEqual(ctx["busca"]["chave"], self.com_pacote["id"])
        self.assertTrue(ctx["caminho"])
        self.assertEqual(ctx["pais"]["regiao"], "Europa")
        esperado = pacote_cobre(buscar_pacote(self.com_pacote["pacote"]), "Europa")
        self.assertEqual(ctx["pacote_cobre"], esperado)

    def test_consulta_pais_sem_cobertura(self):
        self.cliente.post("/consulta", data={"id_cliente": str(self.com_pacote["id"]), "codigo": "XX"})
        ctx = self.contexto("consulta.html")
        self.assertTrue(any("XX" in e for e in ctx["erros"]))
        self.assertIsNone(ctx["pais"])

    def test_consulta_nao_altera_o_arquivo_de_clientes(self):
        with open(modulo_app.CAMINHO_CLIENTES, encoding="utf-8") as arquivo:
            antes = arquivo.read()
        self.cliente.post("/consulta", data={"id_cliente": str(self.com_pacote["id"]), "codigo": "BR"})
        with open(modulo_app.CAMINHO_CLIENTES, encoding="utf-8") as arquivo:
            self.assertEqual(arquivo.read(), antes)

    # ----- /planejador -----

    def test_planejador_get_responde(self):
        self.assertEqual(self.cliente.get("/planejador").status_code, 200)

    def test_planejador_dias_invalidos_mostra_erro(self):
        self.cliente.post("/planejador", data={"roteiro": "BR", "dias": "0", "perfil": "leve"})
        ctx = self.contexto("planejador_roteiro.html")
        self.assertIsNone(ctx["analise"])
        self.assertTrue(ctx["erros"])

    def test_planejador_sem_destinos_repetidos(self):
        self.cliente.post("/planejador", data={"roteiro": "BR, br, PT, PT", "dias": "10", "perfil": "moderado"})
        analise = self.contexto("planejador_roteiro.html")["analise"]
        self.assertEqual([d["codigo"] for d in analise["destinos"]], ["BR", "PT"])
        self.assertEqual(analise["cobertura_pct"], 100.0)

    def test_planejador_com_cliente_calcula_compatibilidade(self):
        self.cliente.post("/planejador", data={
            "roteiro": "IT, ES", "dias": "10", "perfil": "moderado", "id_cliente": str(self.com_pacote["id"]),
        })
        analise = self.contexto("planejador_roteiro.html")["analise"]
        self.assertEqual(analise["cliente"]["id"], self.com_pacote["id"])
        self.assertIsNotNone(analise["compatibilidade_pct"])
        self.assertTrue(0 <= analise["indice"] <= 100)

    def test_planejador_sem_cliente_nao_tem_compatibilidade(self):
        self.cliente.post("/planejador", data={"roteiro": "IT", "dias": "10", "perfil": "leve"})
        analise = self.contexto("planejador_roteiro.html")["analise"]
        self.assertIsNone(analise["compatibilidade_pct"])
        self.assertIsNone(analise["cliente"])

    def test_planejador_cliente_inexistente_mostra_aviso(self):
        self.cliente.post("/planejador", data={
            "roteiro": "IT", "dias": "10", "perfil": "leve", "id_cliente": str(self.id_inexistente),
        })
        analise = self.contexto("planejador_roteiro.html")["analise"]
        self.assertIn("não encontrado", analise["aviso_cliente"])

    def test_aplicar_pacote_recomendado_altera_o_cliente_e_redireciona(self):
        cliente_id = self.com_pacote["id"]
        resposta = self.cliente.post(f"/clientes/{cliente_id}/associar", data={"pacote": "301"})
        self.assertEqual(resposta.status_code, 302)  # PRG
        self.assertEqual(modulo_app.arvore_clientes.buscar(cliente_id)["pacote"], 301)
        with open(modulo_app.CAMINHO_CLIENTES, encoding="utf-8") as arquivo:
            gravado = next(c for c in json.load(arquivo) if c["id"] == cliente_id)
        self.assertEqual(gravado["pacote"], 301)


if __name__ == "__main__":
    unittest.main()
