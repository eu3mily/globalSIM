# testes/teste_pacotes.py
"""
Testes de servicos/pacotes.py: cobertura de região e recomendação por força bruta.

Executar a partir da raiz do projeto:
    python -m unittest discover -s testes -p "teste_*.py" -v
"""

import unittest

from servicos.pacotes import buscar_pacote, listar_pacotes, pacote_cobre, recomendar, recomendar_unico


class TestePacoteCobre(unittest.TestCase):

    def test_pacote_regional_cobre_so_sua_regiao(self):
        europa = buscar_pacote(101)
        self.assertTrue(pacote_cobre(europa, "Europa"))
        self.assertFalse(pacote_cobre(europa, "Ásia"))

    def test_pacote_global_cobre_qualquer_regiao(self):
        global_ = buscar_pacote(301)
        self.assertTrue(pacote_cobre(global_, "Ásia"))
        self.assertTrue(pacote_cobre(global_, "Europa"))

    def test_none_nao_cobre(self):
        self.assertFalse(pacote_cobre(None, "Europa"))


class TesteRecomendacao(unittest.TestCase):

    def test_roteiro_com_japao_so_e_atendido_pelo_global(self):
        resultado = recomendar({"Ásia"}, dias=10, gb=3)
        self.assertEqual([p["codigo"] for p in resultado["pacotes"]], [301])
        self.assertEqual(resultado["preco_total"], 69.9)

    def test_so_europa_em_10_dias_escolhe_europa_basic_se_os_dados_bastam(self):
        resultado = recomendar({"Europa"}, dias=10, gb=4)
        self.assertEqual([p["codigo"] for p in resultado["pacotes"]], [101])
        self.assertEqual(resultado["preco_total"], 19.9)

    def test_viagem_com_mais_de_30_dias_nao_tem_solucao(self):
        self.assertIsNone(recomendar({"Europa"}, dias=31, gb=1))
        self.assertIsNone(recomendar_unico({"Europa"}, dias=31, gb=1))

    def test_dados_insuficientes_leva_a_pacote_maior(self):
        resultado = recomendar_unico({"Europa"}, dias=10, gb=8)
        self.assertEqual(resultado["pacotes"][0]["codigo"], 102)

    def test_combinacao_pode_ser_mais_barata_que_o_pacote_unico(self):
        # Europa + América do Sul: 101 + 201 (R$ 39,80) sai mais barato que o Global (R$ 69,90).
        regioes = {"Europa", "América do Sul"}
        combinado = recomendar(regioes, dias=10, gb=8)
        unico = recomendar_unico(regioes, dias=10, gb=8)
        self.assertEqual(sorted(p["codigo"] for p in combinado["pacotes"]), [101, 201])
        self.assertEqual(combinado["preco_total"], 39.8)
        self.assertEqual([p["codigo"] for p in unico["pacotes"]], [301])

    def test_empate_de_preco_prefere_menos_pacotes(self):
        # A (R$ 19,90, 5 GB) atende sozinho. B + C (R$ 9,95 cada, 2 GB cada) somam
        # R$ 19,90 e 4 GB: mesmo preço, mais pacotes. Deve vencer A, que é único.
        pacotes_fake = [
            {"codigo": 1, "nome": "A", "dados_gb": 5, "validade_dias": 30, "regioes": ["X"], "preco": 19.9},
            {"codigo": 2, "nome": "B", "dados_gb": 2, "validade_dias": 30, "regioes": ["X"], "preco": 9.95},
            {"codigo": 3, "nome": "C", "dados_gb": 2, "validade_dias": 30, "regioes": ["X"], "preco": 9.95},
        ]
        import servicos.pacotes as modulo
        modulo._pacotes = pacotes_fake
        try:
            resultado = recomendar({"X"}, dias=1, gb=4)
        finally:
            modulo._pacotes = None
        self.assertEqual([p["codigo"] for p in resultado["pacotes"]], [1])
        self.assertEqual(resultado["preco_total"], 19.9)

    def test_sem_regioes_nao_recomenda(self):
        self.assertIsNone(recomendar(set(), dias=5, gb=1))

    def test_sao_31_combinacoes_com_5_pacotes(self):
        self.assertEqual(len(listar_pacotes()), 5)
        self.assertEqual(2 ** len(listar_pacotes()) - 1, 31)


if __name__ == "__main__":
    unittest.main()
