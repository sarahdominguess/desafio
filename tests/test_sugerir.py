"""Testes das folgas automáticas (nível 3). Rode: python -m unittest discover tests

O juiz é o verificador do nível 2: uma sugestão boa não tem nenhum ponto de atenção.
"""

import datetime as dt
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # para importar test_verificar fora do discover
import dados  # noqa: E402
import sugerir  # noqa: E402
import verificar  # noqa: E402
from test_verificar import pessoa  # noqa: E402

D = dt.date


def pontos(trabalham, *loja):
    escala = dados.escala_vazia()
    escala["trabalham"] = trabalham
    return verificar.pontos_de_atencao(escala, *loja)


class TestLojaL004(unittest.TestCase):
    """Cadastro real: férias do Marcelo e da Renata, atestado da Sabrina, Vanessa saindo, Paula e Otávio
    entrando, folgas fixas e o Lucas, com a cobertura de 5 a 8 pessoas."""

    @classmethod
    def setUpClass(cls):
        cls.loja = verificar.carregar_loja(dados.LOJA)
        cls.trabalham = sugerir.sugerir(*cls.loja, semente=0)

    def test_sugestao_sem_pontos_de_atencao(self):
        self.assertEqual(pontos(self.trabalham, *self.loja), [])

    def test_outras_sementes_tambem_resolvem(self):
        for semente in (7, 42):
            with self.subTest(semente=semente):
                self.assertEqual(pontos(sugerir.sugerir(*self.loja, semente=semente), *self.loja), [])

    def test_mesma_semente_mesma_escala(self):
        self.assertEqual(sugerir.sugerir(*self.loja, semente=0), self.trabalham)

    def test_formato_do_contrato(self):
        self.assertEqual(list(self.trabalham), [d.isoformat() for d in dados.periodo()])

    def test_otavio_4x3_e_paula_na_semana_de_admissao(self):
        def dias(cid, de, ate):
            return sum(cid in self.trabalham[f"2027-03-{n:02d}"] for n in range(de, ate + 1))
        self.assertEqual(dias("C1204", 22, 28), 4)   # Otávio, 4x3, semana inteira
        self.assertEqual(dias("C1204", 1, 21), 0)    # antes da admissão
        self.assertEqual(dias("C1203", 17, 21), 5)   # Paula entra na quarta: trabalha os 5 dias que tem


class TestLojaPequena(unittest.TestCase):
    def test_tres_pessoas_cobrindo_duas_por_dia(self):
        loja = ([pessoa("A"), pessoa("B"), pessoa("C", folga_fixa="qua")], {}, {d: 2 for d in dados.DIAS_SEMANA})
        trabalham = sugerir.sugerir(*loja)
        self.assertEqual(pontos(trabalham, *loja), [])
        self.assertTrue(all("C" not in trabalham[d.isoformat()] for d in dados.periodo() if d.weekday() == 2))

    def test_acompanhamento_nunca_sozinho(self):
        loja = ([pessoa("L", acompanhamento=True), pessoa("X"), pessoa("Y")], {}, {d: 1 for d in dados.DIAS_SEMANA})
        trabalham = sugerir.sugerir(*loja)
        self.assertEqual(pontos(trabalham, *loja), [])

    def test_impossivel_devolve_o_melhor_sem_quebrar_as_regras_fixas(self):
        """Duas pessoas não cobrem 3 por dia: sobra só cobertura, nunca indisponível ou semana errada."""
        ferias = {"B": [(D(2027, 3, 8), D(2027, 3, 14))]}
        loja = ([pessoa("A"), pessoa("B")], ferias, {d: 3 for d in dados.DIAS_SEMANA})
        trabalham = sugerir.sugerir(*loja, limite_segundos=0.5, iteracoes=3000)
        self.assertEqual({p["tipo"] for p in pontos(trabalham, *loja)}, {"cobertura_minima"})
        self.assertTrue(all("B" not in trabalham[f"2027-03-{n:02d}"] for n in range(8, 15)))


if __name__ == "__main__":
    unittest.main()
