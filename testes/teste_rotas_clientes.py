# testes/teste_rotas_clientes.py
"""
Testes das rotas de clientes (app.py, seção "Clientes").

Executar a partir da raiz do projeto:
    python -m unittest discover -s testes -p "teste_*.py" -v

Enquanto os templates do Membro 3 não existem, os testes usam templates mínimos
injetados só durante o teste e conferem as VARIÁVEIS que cada rota envia ao
template (o contrato com a interface). Quando os templates reais chegarem, eles
passam a ser usados automaticamente, e os testes continuam valendo.
Os dados são gravados só em uma pasta temporária.
"""

import json
import os
import tempfile
import unittest

from flask import template_rendered
from jinja2 import ChoiceLoader, DictLoader

import app as modulo_app
from scripts.gerar_clientes import gerar_clientes

TEMPLATES_PROVISORIOS = {
    "clientes.html": "clientes={{ clientes|length }}",
    "cliente_detalhe.html": "cliente={{ cliente.id }}",
    "arvore.html": "altura={{ metricas_arvore.altura }}",
}


class TesteRotasClientes(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        flask_app = modulo_app.app
        cls.loader_original = flask_app.jinja_env.loader
        # Templates reais primeiro; os provisórios só cobrem os que ainda faltam.
        flask_app.jinja_env.loader = ChoiceLoader([cls.loader_original, DictLoader(TEMPLATES_PROVISORIOS)])
        flask_app.config["TESTING"] = True

    @classmethod
    def tearDownClass(cls):
        modulo_app.app.jinja_env.loader = cls.loader_original

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.caminho_original = modulo_app.CAMINHO_CLIENTES
        modulo_app.CAMINHO_CLIENTES = os.path.join(self.pasta.name, "clientes.json")

        self.clientes = gerar_clientes(1000, semente=5)
        with open(modulo_app.CAMINHO_CLIENTES, "w", encoding="utf-8") as arquivo:
            json.dump(self.clientes, arquivo)
        modulo_app.carregar_clientes()

        self.com_esim = next(c for c in self.clientes if c["esim"])
        self.sem_esim = next(c for c in self.clientes if not c["esim"])
        self.cliente = modulo_app.app.test_client()

        self.renderizados = []
        template_rendered.connect(self._registrar, modulo_app.app)

    def tearDown(self):
        template_rendered.disconnect(self._registrar, modulo_app.app)
        modulo_app.CAMINHO_CLIENTES = self.caminho_original
        modulo_app.carregar_clientes()
        self.pasta.cleanup()

    def _registrar(self, remetente, template, context, **extra):
        self.renderizados.append((template.name, context))

    def contexto(self, nome_template):
        return next(ctx for nome, ctx in reversed(self.renderizados) if nome == nome_template)

    def recarregar_do_disco(self):
        """Simula reiniciar o servidor: recria a Árvore B a partir do arquivo."""
        modulo_app.carregar_clientes()

    # ---------- Listagem e busca ----------

    def test_listagem_paginada_e_ordenada(self):
        resposta = self.cliente.get("/clientes?pagina=2")
        self.assertEqual(resposta.status_code, 200)
        ctx = self.contexto("clientes.html")
        self.assertEqual(ctx["pagina"], 2)
        self.assertEqual(ctx["total_paginas"], 20)
        self.assertEqual(ctx["total_clientes"], 1000)
        ids = [c["id"] for c in ctx["clientes"]]
        self.assertEqual(len(ids), 50)
        self.assertEqual(ids, sorted(self.clientes_ids())[50:100])
        for chave in ("metricas_arvore", "formulario", "pacotes", "status_opcoes"):
            self.assertIn(chave, ctx)
        self.assertIsNone(ctx["formulario"])

    def test_pagina_fora_do_intervalo(self):
        self.cliente.get("/clientes?pagina=999")
        self.assertEqual(self.contexto("clientes.html")["pagina"], 20)
        self.cliente.get("/clientes?pagina=-3")
        self.assertEqual(self.contexto("clientes.html")["pagina"], 1)

    def test_buscar_por_id(self):
        resposta = self.cliente.get(f"/clientes/buscar?id={self.com_esim['id']}")
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.location.endswith(f"/clientes/{self.com_esim['id']}"))
        resposta = self.cliente.get("/clientes/buscar?id=abc")
        self.assertTrue(resposta.location.endswith("/clientes"))

    def test_detalhe_mostra_caminho_da_busca(self):
        resposta = self.cliente.get(f"/clientes/{self.com_esim['id']}")
        self.assertEqual(resposta.status_code, 200)
        ctx = self.contexto("cliente_detalhe.html")
        self.assertEqual(ctx["cliente"]["id"], self.com_esim["id"])
        self.assertEqual(ctx["pacote"]["codigo"], self.com_esim["pacote"])
        self.assertEqual(len(ctx["pacotes"]), 5)
        self.assertTrue(ctx["busca"]["encontrado"])
        self.assertIn(self.com_esim["id"], ctx["caminho"][-1])
        self.assertEqual(ctx["busca"]["nos_visitados"], len(ctx["caminho"]))

    def test_detalhe_cliente_sem_pacote(self):
        self.cliente.get(f"/clientes/{self.sem_esim['id']}")
        self.assertIsNone(self.contexto("cliente_detalhe.html")["pacote"])

    def test_detalhe_inexistente_volta_para_listagem(self):
        resposta = self.cliente.get("/clientes/10")
        self.assertEqual(resposta.status_code, 302)
        self.assertTrue(resposta.location.endswith("/clientes"))

    # ---------- Cadastro ----------

    def test_formulario_de_cadastro(self):
        self.assertEqual(self.cliente.get("/clientes/novo").status_code, 200)
        formulario = self.contexto("clientes.html")["formulario"]
        self.assertEqual(set(formulario), {"titulo", "acao", "dados", "erros"})

    def test_cadastro_com_id_informado(self):
        id_livre = self.id_livre()
        resposta = self.cliente.post("/clientes/novo", data={
            "id": str(id_livre), "nome": "  Maria   Silva ", "email": "Maria@Email.com",
            "status": "ativo", "pacote": "102"})
        self.assertEqual(resposta.status_code, 302)
        novo = modulo_app.arvore_clientes.buscar(id_livre)
        self.assertEqual(novo["nome"], "Maria Silva")
        self.assertEqual(novo["email"], "maria@email.com")
        self.assertEqual(novo["pacote"], 102)
        self.assertRegex(novo["esim"], r"^ESIM-\d{5}$")
        self.assertEqual(modulo_app.indice_esims.buscar(novo["esim"]), {"id": id_livre})
        self.assertEqual(novo["ordem_cadastro"], 1001)

        self.recarregar_do_disco()
        self.assertEqual(modulo_app.arvore_clientes.buscar(id_livre), novo, "Cadastro deve persistir")

    def test_cadastro_sem_id_gera_id_livre(self):
        self.cliente.post("/clientes/novo", data={
            "nome": "Sem Id", "email": "semid@email.com", "status": "inativo", "pacote": ""})
        self.assertEqual(len(modulo_app.arvore_clientes), 1001)
        novo = max(modulo_app.arvore_clientes.listar_em_ordem(), key=lambda c: c["ordem_cadastro"])
        self.assertEqual(novo["nome"], "Sem Id")
        self.assertTrue(10000 <= novo["id"] <= 99999)
        self.assertIsNone(novo["esim"])

    def test_cadastro_id_duplicado(self):
        resposta = self.cliente.post("/clientes/novo", data={
            "id": str(self.com_esim["id"]), "nome": "Outro", "email": "o@email.com",
            "status": "ativo", "pacote": "101"})
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(len(modulo_app.arvore_clientes), 1000)
        self.assertTrue(any("Já existe" in e for e in self.contexto("clientes.html")["formulario"]["erros"]))

    def test_cadastro_invalido(self):
        resposta = self.cliente.post("/clientes/novo", data={
            "id": "123", "nome": "A", "email": "sem-arroba", "status": "banido", "pacote": "999"})
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(len(self.contexto("clientes.html")["formulario"]["erros"]), 5)
        self.assertEqual(len(modulo_app.arvore_clientes), 1000)

    def test_cliente_ativo_precisa_de_pacote(self):
        resposta = self.cliente.post("/clientes/novo", data={
            "nome": "Ativo Sem Pacote", "email": "a@email.com", "status": "ativo", "pacote": ""})
        self.assertEqual(resposta.status_code, 400)

    # ---------- Edição ----------

    def test_edicao_preserva_esim_pacote_e_forma_da_arvore(self):
        alvo = self.com_esim
        niveis_antes = modulo_app.arvore_clientes.listar_niveis(max_niveis=99)
        resposta = self.cliente.post(f"/clientes/{alvo['id']}/editar", data={
            "nome": "Nome Novo", "email": "novo@email.com", "status": "suspenso",
            "pacote": "301", "id": "11111"})  # pacote e id do formulário são ignorados
        self.assertEqual(resposta.status_code, 302)
        editado = modulo_app.arvore_clientes.buscar(alvo["id"])
        self.assertEqual((editado["nome"], editado["email"], editado["status"]),
                         ("Nome Novo", "novo@email.com", "suspenso"))
        self.assertEqual((editado["esim"], editado["pacote"], editado["ordem_cadastro"]),
                         (alvo["esim"], alvo["pacote"], alvo["ordem_cadastro"]))
        self.assertEqual(modulo_app.arvore_clientes.listar_niveis(max_niveis=99), niveis_antes)

        self.recarregar_do_disco()
        self.assertEqual(modulo_app.arvore_clientes.buscar(alvo["id"])["nome"], "Nome Novo")

    def test_edicao_invalida(self):
        resposta = self.cliente.post(f"/clientes/{self.com_esim['id']}/editar", data={
            "nome": "", "email": "x", "status": "ativo"})
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(modulo_app.arvore_clientes.buscar(self.com_esim["id"])["nome"], self.com_esim["nome"])

    def test_ativar_cliente_sem_esim_pela_edicao_e_recusado(self):
        resposta = self.cliente.post(f"/clientes/{self.sem_esim['id']}/editar", data={
            "nome": self.sem_esim["nome"], "email": self.sem_esim["email"], "status": "ativo"})
        self.assertEqual(resposta.status_code, 400)

    # ---------- Associação de eSIM e pacote ----------

    def test_associar_gera_esim_e_ativa(self):
        alvo = self.sem_esim
        resposta = self.cliente.post(f"/clientes/{alvo['id']}/associar", data={"pacote": "202"})
        self.assertEqual(resposta.status_code, 302)
        atualizado = modulo_app.arvore_clientes.buscar(alvo["id"])
        self.assertEqual(atualizado["pacote"], 202)
        self.assertEqual(atualizado["status"], "ativo")
        self.assertRegex(atualizado["esim"], r"^ESIM-\d{5}$")
        self.assertEqual(modulo_app.indice_esims.buscar(atualizado["esim"]), {"id": alvo["id"]})

        self.recarregar_do_disco()
        self.assertEqual(modulo_app.arvore_clientes.buscar(alvo["id"])["esim"], atualizado["esim"])

    def test_associar_troca_pacote_e_mantem_esim(self):
        alvo = self.com_esim
        novo_pacote = 301 if alvo["pacote"] != 301 else 101
        self.cliente.post(f"/clientes/{alvo['id']}/associar", data={"pacote": str(novo_pacote)})
        atualizado = modulo_app.arvore_clientes.buscar(alvo["id"])
        self.assertEqual(atualizado["pacote"], novo_pacote)
        self.assertEqual(atualizado["esim"], alvo["esim"])
        self.assertEqual(atualizado["status"], alvo["status"])

    def test_associar_pacote_invalido(self):
        self.cliente.post(f"/clientes/{self.sem_esim['id']}/associar", data={"pacote": "999"})
        self.assertIsNone(modulo_app.arvore_clientes.buscar(self.sem_esim["id"])["pacote"])

    def test_associar_exige_post(self):
        self.assertEqual(self.cliente.get(f"/clientes/{self.sem_esim['id']}/associar").status_code, 405)

    def test_esim_unico_no_carregamento(self):
        repetido = dict(self.sem_esim, esim=self.com_esim["esim"], pacote=101)
        dados = [repetido if c["id"] == repetido["id"] else c for c in self.clientes]
        with open(modulo_app.CAMINHO_CLIENTES, "w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo)
        with self.assertRaises(ValueError):
            modulo_app.carregar_clientes()

    # ---------- Painel da Árvore B (/arvore) ----------

    def test_painel_arvore(self):
        self.assertEqual(self.cliente.get("/arvore").status_code, 200)
        ctx = self.contexto("arvore.html")
        metricas = ctx["metricas_arvore"]
        self.assertEqual(metricas["elementos"], 1000)
        self.assertEqual(metricas["grau_minimo"], 3)
        self.assertEqual(len(ctx["niveis"]), 3)
        self.assertEqual(ctx["niveis"][0], [modulo_app.arvore_clientes.raiz.chaves])
        self.assertIsNone(ctx["busca"])
        self.assertEqual(ctx["media_comparacoes_lista"], 500.5)

    def test_comparacao_de_graus_coincide_com_arvore_real(self):
        self.cliente.get("/arvore")
        ctx = self.contexto("arvore.html")
        self.assertEqual([linha["t"] for linha in ctx["comparacao"]], [2, 3, 5, 10])
        linha_t3 = next(linha for linha in ctx["comparacao"] if linha["t"] == 3)
        metricas = ctx["metricas_arvore"]
        self.assertEqual(linha_t3["altura"], metricas["altura"])
        self.assertEqual(linha_t3["divisoes"], metricas["divisoes"])
        self.assertEqual(linha_t3["nos"], metricas["total_nos"])

    def test_painel_arvore_com_busca(self):
        self.cliente.get(f"/arvore?id={self.com_esim['id']}")
        busca = self.contexto("arvore.html")["busca"]
        self.assertTrue(busca["encontrado"])
        self.assertEqual(busca["chave"], self.com_esim["id"])
        self.assertIn(self.com_esim["id"], busca["caminho"][-1])

        self.cliente.get("/arvore?id=10")  # id inválido (não tem 5 dígitos)
        self.assertIsNone(self.contexto("arvore.html")["busca"])

        self.cliente.get(f"/arvore?id={self.id_livre()}")  # id válido, mas inexistente
        self.assertFalse(self.contexto("arvore.html")["busca"]["encontrado"])

    # ---------- Apoio ----------

    def clientes_ids(self):
        return [c["id"] for c in self.clientes]

    def id_livre(self):
        usados = set(self.clientes_ids())
        return next(i for i in range(10000, 100000) if i not in usados)


if __name__ == "__main__":
    unittest.main()
