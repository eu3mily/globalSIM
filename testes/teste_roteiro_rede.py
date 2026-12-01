"""Módulo 4 — diferencial: rota do roteiro na rede e índice com latência.

Executar a partir da raiz do projeto:
    python -m unittest discover -s testes -p "teste_*.py" -v
"""
import os
import unittest

from estruturas import Grafo, TabelaHashPaises
from servicos.roteiro_rede import analisar_roteiro_na_rede, combinar_indice, nota_latencia

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REDE = os.path.join(BASE, "arquivos", "rede.json")


class TesteRoteiroRede(unittest.TestCase):
    def setUp(self):
        self.tabela = TabelaHashPaises()
        for codigo in ["BR", "PT", "ES", "FR", "IT", "US", "CA", "JP", "DE"]:
            self.tabela.inserir(codigo, {"codigo": codigo, "pais": codigo, "regiao": "?",
                                         "tecnologia": "5G"})
        self.g = Grafo()
        self.g.carregar_json(REDE)

    def test_ordem_ja_otima(self):
        r = analisar_roteiro_na_rede(self.g, self.tabela, ["BR", "PT", "ES", "IT"])
        self.assertEqual(r["ordem_otimizada"], ["PT", "ES", "IT"])
        self.assertEqual((r["custo_digitado"], r["custo_otimizado"], r["economia_ms"]), (190, 190, 0))
        self.assertEqual((r["execucoes_dijkstra"], r["permutacoes_testadas"]), (4, 6))

    def test_melhor_ordem_economiza(self):
        r = analisar_roteiro_na_rede(self.g, self.tabela, ["BR", "IT", "PT", "ES"])
        self.assertEqual(r["custo_digitado"], 265)
        self.assertEqual(r["ordem_otimizada"], ["PT", "ES", "IT"])
        self.assertEqual(r["economia_ms"], 75)

    def test_rota_completa_passa_pelos_intermediarios(self):
        r = analisar_roteiro_na_rede(self.g, self.tabela, ["BR", "IT"])
        self.assertEqual(r["rota_completa"], ["BR", "PT", "FR", "IT"])

    def test_paises_fora_da_rede_sao_ignorados(self):
        r = analisar_roteiro_na_rede(self.g, self.tabela, ["BR", "XX", "DE", "IT"])
        self.assertEqual(len(r["avisos"]), 2)
        self.assertEqual(r["ordem_otimizada"], ["IT"])

    def test_roteiro_sem_destino(self):
        self.assertTrue(analisar_roteiro_na_rede(self.g, self.tabela, ["BR"])["erros"])

    def test_nota_e_indice(self):
        self.assertEqual(nota_latencia(50), 1.0)
        self.assertEqual(nota_latencia(300), 0.0)
        self.assertEqual(nota_latencia(180), 0.5)
        self.assertEqual(combinar_indice(80, 0.5), 74.0)


class TestePaginaPlanejador(unittest.TestCase):
    """Página /planejador com as estruturas reais do app.
    A análise só lê os dados (não clica em "aplicar pacote"), então nenhum JSON é alterado."""

    @classmethod
    def setUpClass(cls):
        import app as modulo_app
        modulo_app.app.config["TESTING"] = True
        cls.cliente = modulo_app.app.test_client()

    def analisar(self, **extra):
        dados = {"roteiro": "BR, IT, PT, ES", "id_cliente": "25613", "dias": "10", "perfil": "moderado"}
        dados.update(extra)
        return self.cliente.post("/planejador", data=dados).get_data(as_text=True)

    def test_secao_rota_na_rede(self):
        html = self.analisar()
        self.assertIn("Rota na rede (Grafo + Dijkstra)", html)
        self.assertIn("BR → PT → ES → IT", html)
        self.assertIn("75 ms", html)                       # economia em relação à ordem digitada
        self.assertIn("ES → FR → IT", html)                # trecho ES → IT passa pela França
        self.assertIn("81.7", html)                        # 0,8 × 77,5 + 0,2 × 98,6
        self.assertIn("Índice de Roteiro (0 a 100)", html)  # o índice da Etapa 2 continua na página

    def test_voltar_a_origem_e_get(self):
        html = self.analisar(voltar_origem="1")
        self.assertIn("375 ms", html)                      # 190 ms + volta IT → BR (185 ms)
        self.assertIn("checked", html)
        self.assertEqual(self.cliente.get("/planejador").status_code, 200)


if __name__ == "__main__":
    unittest.main()
