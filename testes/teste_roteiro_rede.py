# testes/teste_roteiro_rede.py
"""
Testes do Planejador na rede (Etapa 3, Módulo 4): servicos/roteiro_rede.py e a rota /planejador.

Executar a partir da raiz do projeto:
    python -m unittest discover -s testes -p "teste_*.py" -v
Não grava nada: só analisa o roteiro (sem ID de cliente a rota não altera dados).
"""

import unittest

import app as modulo_app
from estruturas import Grafo
from servicos.roteiro_rede import (
    MAX_DESTINOS, analisar_roteiro_na_rede, combinar_indice, nota_latencia,
)


def analisar(destinos, **kwargs):
    return analisar_roteiro_na_rede(modulo_app.grafo_rede, modulo_app.tabela_paises, destinos, **kwargs)


class TesteRoteiroNaRede(unittest.TestCase):

    def test_demo_da_etapa_2_ja_e_a_melhor_ordem(self):
        r = analisar(["BR", "PT", "ES", "IT"])
        self.assertEqual(r["custo_digitado"], 190)
        self.assertEqual(r["melhor_ordem"], ["BR", "PT", "ES", "IT"])
        self.assertEqual(r["melhor_custo"], 190)
        self.assertEqual(r["economia"], 0)
        self.assertEqual(r["testadas"], 6)  # 3! ordens dos destinos (a origem é fixa)
        self.assertEqual(r["dijkstras"], 4)

    def test_melhor_ordem_economiza_latencia(self):
        r = analisar(["BR", "IT", "PT", "ES"])
        self.assertEqual(r["custo_digitado"], 265)
        self.assertEqual(r["melhor_ordem"], ["BR", "PT", "ES", "IT"])
        self.assertEqual(r["melhor_custo"], 190)
        self.assertEqual(r["economia"], 75)

    def test_trecho_passa_por_pais_fora_do_roteiro(self):
        # ES -> IT: 25 + 30 = 55 ms via FR é menos que a conexão direta de 60 ms.
        r = analisar(["BR", "PT", "ES", "IT"])
        ultimo = r["trechos"][-1]
        self.assertEqual((ultimo["de"], ultimo["para"], ultimo["latencia"]), ("ES", "IT", 55))
        self.assertEqual(ultimo["caminho"], ["ES", "FR", "IT"])
        self.assertEqual(r["rota_completa"], ["BR", "PT", "ES", "FR", "IT"])

    def test_pais_fora_da_rede_e_ignorado(self):
        r = analisar(["BR", "PT", "XX"])
        self.assertEqual(r["ignorados"], ["XX"])
        self.assertEqual(r["melhor_ordem"], ["BR", "PT"])
        self.assertEqual(r["melhor_custo"], 120)
        self.assertTrue(r["avisos"])

    def test_voltar_a_origem_soma_o_retorno(self):
        r = analisar(["BR", "PT"], retornar=True)
        self.assertEqual(r["melhor_custo"], 240)
        self.assertEqual(r["rota_completa"], ["BR", "PT", "BR"])

    def test_nota_e_indice_com_latencia(self):
        self.assertEqual(nota_latencia(40), 1.0)
        self.assertEqual(nota_latencia(300), 0.0)
        self.assertEqual(nota_latencia(180), 0.5)
        r = analisar(["BR", "PT", "ES", "IT"], indice_etapa2=80)
        self.assertEqual(r["latencia_media"], 63.3)
        self.assertEqual(r["nota_latencia"], 0.986)
        self.assertEqual(r["indice_com_latencia"], 83.7)
        self.assertEqual(combinar_indice(80, 0.986), 83.7)

    def test_sem_rota_entre_os_paises(self):
        grafo = Grafo()
        for codigo in ("BR", "IT"):
            grafo.adicionar_vertice(codigo)  # dois vértices sem nenhuma conexão
        r = analisar_roteiro_na_rede(grafo, modulo_app.tabela_paises, ["BR", "IT"])
        self.assertTrue(r["erros"])
        self.assertIsNone(r["melhor_custo"])

    def test_limite_de_destinos_da_forca_bruta(self):
        grafo = Grafo()
        codigos = [f"A{i}" for i in range(MAX_DESTINOS + 2)]
        for c in codigos:
            grafo.adicionar_vertice(c)
        r = analisar_roteiro_na_rede(grafo, modulo_app.tabela_paises, codigos)
        self.assertTrue(r["erros"])
        self.assertEqual(r["testadas"], 0)


class TesteRotaPlanejadorRede(unittest.TestCase):

    def setUp(self):
        modulo_app.app.config["TESTING"] = True
        self.cliente = modulo_app.app.test_client()

    def test_planejador_mostra_a_rede_e_o_indice_com_latencia(self):
        r = self.cliente.post("/planejador", data={"roteiro": "BR, IT, PT, ES", "dias": "10", "perfil": "moderado"})
        html = r.get_data(as_text=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("Rota na rede", html)
        self.assertIn("265 ms", html)
        self.assertIn("190 ms", html)
        self.assertIn("75 ms", html)
        self.assertIn("<svg", html)

    def test_planejador_voltar_a_origem(self):
        r = self.cliente.post("/planejador", data={
            "roteiro": "BR, PT", "dias": "5", "perfil": "leve", "voltar_origem": "1"})
        self.assertIn("240 ms", r.get_data(as_text=True))

    def test_planejador_sem_pais_na_rede_continua_funcionando(self):
        r = self.cliente.post("/planejador", data={"roteiro": "XX", "dias": "5", "perfil": "leve"})
        self.assertEqual(r.status_code, 200)

    def test_planejador_get_continua_funcionando(self):
        self.assertEqual(self.cliente.get("/planejador").status_code, 200)


if __name__ == "__main__":
    unittest.main()
