"""Testes do cadastro e da escala manual. Rode: python -m unittest discover tests"""

import datetime as dt
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "app"))
import dados  # noqa: E402

D = dt.date


class ComArquivosTemporarios(unittest.TestCase):
    """Cadastro e escala vão para uma pasta temporária, sem tocar nos arquivos reais."""

    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.originais = (dados.CADASTRO, dados.ESCALA)
        dados.CADASTRO = Path(self.pasta.name) / "colaboradores.json"
        dados.ESCALA = Path(self.pasta.name) / "escala.json"

    def tearDown(self):
        dados.CADASTRO, dados.ESCALA = self.originais
        self.pasta.cleanup()

    def pessoa(self, cid):
        return next(c for c in dados.listar_colaboradores() if c["id"] == cid)


class TestImportacao(ComArquivosTemporarios):
    def test_datas_nos_dois_formatos(self):
        self.assertEqual(dados.ler_data("17/03/2027"), D(2027, 3, 17))
        self.assertEqual(dados.ler_data("2027-03-17"), D(2027, 3, 17))
        self.assertIsNone(dados.ler_data(""))
        with self.assertRaises(ValueError):
            dados.ler_data("31/02/2027")

    def test_remove_kaique_duplicado(self):
        ids = [c["id"] for c in dados.importar_csv()]
        self.assertEqual(ids.count("C0033"), 1)
        self.assertEqual(len(ids), 11)

    def test_normaliza_cargo_e_admissao(self):
        self.assertEqual(self.pessoa("C0036")["cargo"], "vendedor")  # "Vendedora" na planilha
        self.assertEqual(self.pessoa("C1203")["admissao"], "2027-03-17")  # "17/03/2027" na planilha

    def test_folgas_fixas_e_acompanhamento(self):
        self.assertEqual(self.pessoa("C0033")["folga_fixa"], "seg")
        self.assertEqual(self.pessoa("C0037")["folga_fixa"], "ter")
        self.assertEqual(self.pessoa("C0031")["folga_fixa"], "sab")
        self.assertTrue(self.pessoa("C0034")["acompanhamento"])

    def test_ferias_em_formato_brasileiro(self):
        self.assertEqual(dados.ferias()["C0036"], [(D(2027, 3, 17), D(2027, 3, 23))])


class TestSituacao(ComArquivosTemporarios):
    def setUp(self):
        super().setUp()
        self.ferias = dados.ferias()

    def sit(self, cid, dia):
        return dados.situacao(self.pessoa(cid), dia, self.ferias)

    def test_admissao_no_meio_do_periodo(self):
        self.assertEqual(self.sit("C1203", D(2027, 3, 16)), "antes_admissao")
        self.assertIsNone(self.sit("C1203", D(2027, 3, 17)))

    def test_desligamento_e_ultimo_dia_de_trabalho(self):
        self.assertIsNone(self.sit("C0038", D(2027, 3, 19)))
        self.assertEqual(self.sit("C0038", D(2027, 3, 20)), "desligado")

    def test_ferias_inclui_primeiro_e_ultimo_dia(self):
        self.assertIsNone(self.sit("C0035", D(2027, 3, 7)))
        self.assertEqual(self.sit("C0035", D(2027, 3, 8)), "ferias")
        self.assertEqual(self.sit("C0035", D(2027, 3, 14)), "ferias")
        self.assertIsNone(self.sit("C0035", D(2027, 3, 15)))

    def test_folga_fixa(self):
        self.assertEqual(self.sit("C0037", D(2027, 3, 2)), "folga_fixa")   # terça
        self.assertEqual(self.sit("C0033", D(2027, 3, 1)), "folga_fixa")   # segunda
        self.assertEqual(self.sit("C0031", D(2027, 3, 6)), "folga_fixa")   # sábado
        self.assertIsNone(self.sit("C0037", D(2027, 3, 3)))


class TestRegimeEAfastamento(ComArquivosTemporarios):
    def test_afastamento_bloqueia_os_dias_inclusive(self):
        dados.gravar_colaborador({**self.pessoa("C0032"),
                                  "afastamentos": [{"inicio": "10/03/2027", "fim": "2027-03-12", "motivo": "atestado"}]})
        sabrina, ferias = self.pessoa("C0032"), dados.ferias()
        self.assertIsNone(dados.situacao(sabrina, D(2027, 3, 9), ferias))
        for dia in (10, 11, 12):
            self.assertEqual(dados.situacao(sabrina, D(2027, 3, dia), ferias), "afastado")
        self.assertIsNone(dados.situacao(sabrina, D(2027, 3, 13), ferias))
        with self.assertRaises(ValueError):
            dados.validar_escala({"2027-03-11": ["C0032"]})

    def test_afastamento_invalido(self):
        with self.assertRaises(ValueError):
            dados.gravar_colaborador({"id": "C1", "nome": "X", "admissao": "2027-03-01",
                                      "afastamentos": [{"inicio": "2027-03-12", "fim": "2027-03-10"}]})

    def test_regime(self):
        self.assertEqual(self.pessoa("C0032")["regime"], "5x2")  # padrão de quem veio da planilha
        novo = dados.gravar_colaborador({"id": "C0050", "nome": "Meio período", "admissao": "2027-03-22", "regime": "4x3"})
        self.assertEqual(dados.REGIMES[novo["regime"]], 4)
        with self.assertRaises(ValueError):
            dados.gravar_colaborador({"id": "C0051", "nome": "X", "admissao": "2027-03-22", "regime": "6x1"})


class TestCadastro(ComArquivosTemporarios):
    def test_cadastra_e_edita(self):
        dados.gravar_colaborador({"id": "c0040", "nome": "Nova", "admissao": "01/03/2027"})
        self.assertEqual(self.pessoa("C0040")["admissao"], "2027-03-01")
        dados.gravar_colaborador({"id": "C0040", "nome": "Nova", "admissao": "2027-03-01", "folga_fixa": "qua"})
        self.assertEqual(self.pessoa("C0040")["folga_fixa"], "qua")
        self.assertEqual(len(dados.listar_colaboradores()), 12)

    def test_recusa_dados_invalidos(self):
        for invalido in ({"id": "", "nome": "X", "admissao": "2027-03-01"},
                         {"id": "C1", "nome": "X", "admissao": ""},
                         {"id": "C1", "nome": "X", "admissao": "2027-03-10", "desligamento": "2027-03-01"},
                         {"id": "C1", "nome": "X", "admissao": "2027-03-01", "folga_fixa": "feriado"}):
            with self.assertRaises(ValueError):
                dados.gravar_colaborador(invalido)

    def test_remover_tira_da_escala(self):
        dados.salvar_escala(dados.validar_escala({"2027-03-01": ["C0030", "C0032"]}))
        dados.remover_colaborador("C0032")
        self.assertEqual(dados.ler_escala()["trabalham"]["2027-03-01"], ["C0030"])


class TestEscala(ComArquivosTemporarios):
    def test_formato_do_contrato(self):
        escala = dados.validar_escala({"2027-03-01": ["C0032", "C0030", "C0030"]})
        self.assertEqual(escala["loja"], "L004")
        self.assertEqual((escala["inicio"], escala["fim"]), ("2027-03-01", "2027-03-28"))
        self.assertEqual(len(escala["trabalham"]), 28)
        self.assertEqual(escala["trabalham"]["2027-03-01"], ["C0030", "C0032"])  # sem repetição
        self.assertEqual(escala["trabalham"]["2027-03-02"], [])

    def test_recusa_folga_fixa_e_indisponivel(self):
        for dia, cid in (("2027-03-02", "C0037"),   # Tatiane na terça
                         ("2027-03-01", "C0033"),   # Kaique na segunda
                         ("2027-03-06", "C0031"),   # Bianca no sábado
                         ("2027-03-10", "C0035"),   # Marcelo de férias
                         ("2027-03-16", "C1203"),   # Paula antes da admissão
                         ("2027-03-20", "C0038"),   # Vanessa depois do desligamento
                         ("2027-02-28", "C0030"),   # fora do período
                         ("2027-03-01", "C9999")):  # não cadastrado
            with self.subTest(dia=dia, cid=cid), self.assertRaises(ValueError):
                dados.validar_escala({dia: [cid]})


class TestEscalaEntregue(unittest.TestCase):
    """Confere saida/escala.json contra as regras do briefing e os pedidos do lojista."""

    def setUp(self):
        if not dados.ESCALA.exists():
            self.skipTest("saida/escala.json ainda não existe")
        self.escala = dados.ler_escala()
        self.pessoas = dados.listar_colaboradores()
        self.ferias = dados.ferias()
        self.dias = dados.periodo()

    def trabalha(self, cid, dia):
        return cid in self.escala["trabalham"].get(dia.isoformat(), [])

    def disponivel(self, c, dia):
        return dados.situacao(c, dia, self.ferias) in (None, "folga_fixa")

    def test_passa_na_validacao_do_sistema(self):
        dados.validar_escala(self.escala["trabalham"])

    def test_regra1_dias_por_semana_do_regime(self):
        for c in self.pessoas:
            for i in range(0, 28, 7):
                semana = self.dias[i:i + 7]
                if all(self.disponivel(c, d) for d in semana):
                    with self.subTest(c=c["nome"], semana=i // 7 + 1):
                        esperado = dados.REGIMES[c["regime"]]
                        self.assertEqual(sum(self.trabalha(c["id"], d) for d in semana), esperado)

    def test_regra2_no_maximo_cinco_seguidos(self):
        for c in self.pessoas:
            seguidos = 0
            for d in self.dias:
                seguidos = seguidos + 1 if self.trabalha(c["id"], d) else 0
                self.assertLessEqual(seguidos, 5, f"{c['nome']} em {d}")

    def test_regra3_um_domingo_livre(self):
        for c in self.pessoas:
            domingos = [d for d in self.dias if d.weekday() == 6]
            with self.subTest(c=c["nome"]):
                self.assertTrue(any(not self.trabalha(c["id"], d) for d in domingos))

    def test_regra4_cobertura_minima(self):
        minimo = dados.cobertura_minima()
        for d in self.dias:
            with self.subTest(dia=d):
                n = len(self.escala["trabalham"].get(d.isoformat(), []))
                self.assertGreaterEqual(n, minimo[dados.DIAS_SEMANA[d.weekday()]])

    def test_lucas_nunca_sozinho(self):
        for d in self.dias:
            ids = self.escala["trabalham"].get(d.isoformat(), [])
            if "C0034" in ids:
                self.assertGreater(len(ids), 1, d)


if __name__ == "__main__":
    unittest.main()
