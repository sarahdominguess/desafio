"""Testes dos pontos de atenção (nível 2). Rode: python -m unittest discover tests

Cada teste monta uma loja pequena em memória e uma escala com um problema só, e confere o item gerado.
"""

import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "app"))
import dados  # noqa: E402
import verificar  # noqa: E402

D = dt.date
SEM_MINIMO = {d: 0 for d in dados.DIAS_SEMANA}


def pessoa(cid, **extra):
    return {"id": cid, "nome": f"Pessoa {cid}", "cargo": "vendedor", "admissao": "2020-01-01",
            "desligamento": None, "folga_fixa": None, "acompanhamento": False, "anotacao": "",
            "regime": "5x2", "afastamentos": [], **extra}


def dias(*numeros):
    """Datas de março de 2027 em texto."""
    return [D(2027, 3, n).isoformat() for n in numeros]


def escala(trabalham):
    return {"loja": "L004", "inicio": "2027-03-01", "fim": "2027-03-28", "trabalham": trabalham}


def padrao_5x2(cid, folgas=(6, 7)):
    """Trabalha de segunda a sexta e folga no fim de semana (dias da semana 1-7), as quatro semanas."""
    return {d: [cid] for s in range(4) for d in dias(*[s * 7 + i for i in range(1, 8) if i not in folgas])}


def juntar(*escalas):
    resultado = {}
    for e in escalas:
        for d, ids in e.items():
            resultado.setdefault(d, []).extend(ids)
    return resultado


class Base(unittest.TestCase):
    def verificar(self, trabalham, pessoas, ferias=None, cobertura=None):
        return verificar.pontos_de_atencao(escala(trabalham), pessoas, ferias or {}, cobertura or SEM_MINIMO)

    def do_tipo(self, pontos, tipo):
        return [(p["data"], p["colaborador"]) for p in pontos if p["tipo"] == tipo]


class TestEscalaSemProblemas(Base):
    def test_5x2_com_folga_no_fim_de_semana_nao_gera_pontos(self):
        self.assertEqual(self.verificar(padrao_5x2("A"), [pessoa("A")]), [])

    def test_todo_item_tem_os_campos_do_contrato(self):
        for p in self.verificar({}, [pessoa("A")], cobertura={d: 1 for d in dados.DIAS_SEMANA}):
            self.assertTrue({"tipo", "data", "colaborador", "mensagem"} <= set(p))


class TestRegra1FolgasSemana(Base):
    def test_quatro_ou_seis_dias_numa_semana(self):
        trabalham = padrao_5x2("A")
        trabalham[dias(5)[0]] = []                 # semana 1: 4 dias
        trabalham[dias(13)[0]] = ["A"]             # semana 2: 6 dias (sábado 13)
        pontos = self.do_tipo(self.verificar(trabalham, [pessoa("A")]), "folgas_semana")
        self.assertEqual(pontos, [("2027-03-01", "A"), ("2027-03-08", "A")])

    def test_semana_com_ferias_ou_admissao_nao_conta(self):
        trabalham = padrao_5x2("A")
        for d in dias(8, 9, 10):
            trabalham[d] = []
        ferias = {"A": [(D(2027, 3, 10), D(2027, 3, 12))]}
        novo = pessoa("A", admissao="2027-03-03")  # semana 1 também incompleta
        pontos = self.verificar({d: ids for d, ids in trabalham.items() if d >= "2027-03-03"}, [novo], ferias)
        self.assertEqual(self.do_tipo(pontos, "folgas_semana"), [])

    def test_regime_4x3(self):
        quatro_dias = padrao_5x2("A", folgas=(5, 6, 7))
        self.assertEqual(self.verificar(quatro_dias, [pessoa("A", regime="4x3")]), [])
        pontos = self.verificar(padrao_5x2("A"), [pessoa("A", regime="4x3")])
        self.assertEqual(len(self.do_tipo(pontos, "folgas_semana")), 4)

    def test_folga_fixa_nao_torna_a_semana_indisponivel(self):
        trabalham = padrao_5x2("A", folgas=(1, 7))  # folga na segunda (fixa) e no domingo
        self.assertEqual(self.verificar(trabalham, [pessoa("A", folga_fixa="seg")]), [])


class TestRegra2DiasSeguidos(Base):
    def test_um_item_por_sequencia_no_sexto_dia(self):
        trabalham = {d: ["A"] for d in dias(1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12, 13, 14, 15)}
        pontos = self.do_tipo(self.verificar(trabalham, [pessoa("A")]), "dias_seguidos")
        self.assertEqual(pontos, [("2027-03-06", "A"), ("2027-03-15", "A")])

    def test_cinco_seguidos_pode(self):
        trabalham = {d: ["A"] for d in dias(1, 2, 3, 4, 5, 7, 8, 9, 10, 11)}
        self.assertEqual(self.do_tipo(self.verificar(trabalham, [pessoa("A")]), "dias_seguidos"), [])

    def test_na_virada_da_semana(self):
        trabalham = {d: ["A"] for d in dias(5, 6, 7, 8, 9, 10)}  # sexta a quarta
        pontos = self.do_tipo(self.verificar(trabalham, [pessoa("A")]), "dias_seguidos")
        self.assertEqual(pontos, [("2027-03-10", "A")])

    def test_dia_indisponivel_quebra_a_sequencia(self):
        trabalham = {d: ["A"] for d in dias(1, 2, 3, 4, 5, 6)}
        ferias = {"A": [(D(2027, 3, 3), D(2027, 3, 3))]}
        pontos = self.verificar(trabalham, [pessoa("A")], ferias)
        self.assertEqual(self.do_tipo(pontos, "dias_seguidos"), [])
        self.assertEqual(self.do_tipo(pontos, "indisponivel"), [("2027-03-03", "A")])


class TestRegra3Domingo(Base):
    def test_todos_os_domingos(self):
        trabalham = padrao_5x2("A", folgas=(5, 6))  # folga sexta e sábado, trabalha domingo
        pontos = self.verificar(trabalham, [pessoa("A")])
        self.assertEqual(self.do_tipo(pontos, "domingo_no_mes"), [(None, "A")])

    def test_domingo_indisponivel_conta_como_folga(self):
        trabalham = padrao_5x2("A", folgas=(5, 6))
        trabalham = {d: ids for d, ids in trabalham.items() if d < "2027-03-28"}
        pontos = self.verificar(trabalham, [pessoa("A", desligamento="2027-03-27")])
        self.assertEqual(self.do_tipo(pontos, "domingo_no_mes"), [])


class TestRegra4Cobertura(Base):
    def test_dia_abaixo_do_minimo(self):
        cobertura = {**SEM_MINIMO, "seg": 2}
        trabalham = juntar(padrao_5x2("A"), padrao_5x2("B"))
        trabalham[dias(8)[0]] = ["A"]  # segunda da semana 2 com uma pessoa só
        pontos = self.verificar(trabalham, [pessoa("A"), pessoa("B")], cobertura=cobertura)
        self.assertEqual(self.do_tipo(pontos, "cobertura_minima"), [("2027-03-08", None)])

    def test_quem_nao_pode_trabalhar_nao_conta(self):
        cobertura = {**SEM_MINIMO, "seg": 2}
        trabalham = juntar(padrao_5x2("A"), padrao_5x2("B"))
        ferias = {"B": [(D(2027, 3, 1), D(2027, 3, 1))]}
        pontos = self.verificar(trabalham, [pessoa("A"), pessoa("B")], ferias, cobertura)
        self.assertIn(("2027-03-01", None), self.do_tipo(pontos, "cobertura_minima"))

    def test_codigo_repetido_conta_uma_vez(self):
        cobertura = {**SEM_MINIMO, "seg": 2}
        pontos = self.verificar({"2027-03-01": ["A", "A"]}, [pessoa("A")], cobertura=cobertura)
        self.assertIn(("2027-03-01", None), self.do_tipo(pontos, "cobertura_minima"))


class TestRegra5Indisponivel(Base):
    def test_cada_tipo_de_indisponibilidade(self):
        pessoas = [pessoa("FE"), pessoa("AD", admissao="2027-03-17"), pessoa("DE", desligamento="2027-03-19"),
                   pessoa("AF", afastamentos=[{"inicio": "2027-03-10", "fim": "2027-03-12", "motivo": "atestado"}])]
        ferias = {"FE": [(D(2027, 3, 8), D(2027, 3, 14))]}
        trabalham = {"2027-03-09": ["FE"], "2027-03-16": ["AD"], "2027-03-20": ["DE"], "2027-03-11": ["AF"],
                     "2027-03-17": ["AD"], "2027-03-19": ["DE"]}  # primeiro e último dia: pode
        pontos = self.do_tipo(self.verificar(trabalham, pessoas, ferias), "indisponivel")
        self.assertCountEqual(pontos, [("2027-03-09", "FE"), ("2027-03-16", "AD"),
                                       ("2027-03-20", "DE"), ("2027-03-11", "AF")])


class TestRegrasExtras(Base):
    def test_folga_fixa(self):
        pontos = self.verificar({"2027-03-02": ["A"]}, [pessoa("A", folga_fixa="ter")])
        self.assertEqual(self.do_tipo(pontos, "folga_fixa"), [("2027-03-02", "A")])

    def test_sem_acompanhamento(self):
        pessoas = [pessoa("L", acompanhamento=True), pessoa("X")]
        pontos = self.verificar({"2027-03-01": ["L"], "2027-03-02": ["L", "X"]}, pessoas)
        self.assertEqual(self.do_tipo(pontos, "sem_acompanhamento"), [("2027-03-01", "L")])

    def test_codigo_desconhecido_e_data_fora_do_periodo(self):
        pontos = self.verificar({"2027-03-01": ["Z9", "Z9"], "2027-04-01": ["A"], "xx": []}, [pessoa("A")])
        self.assertEqual(self.do_tipo(pontos, "colaborador_desconhecido"), [(None, "Z9")])
        self.assertCountEqual(self.do_tipo(pontos, "fora_do_periodo"), [("2027-04-01", None), ("xx", None)])


class TestComDadosDaLoja(unittest.TestCase):
    """Usa o cadastro real da L004 (Otávio 4x3, atestado da Sabrina, folgas fixas)."""

    def test_escala_vazia_aponta_cobertura_todos_os_dias(self):
        pontos = verificar.pontos_de_atencao(dados.escala_vazia())
        cobertura = [p for p in pontos if p["tipo"] == "cobertura_minima"]
        self.assertEqual(len(cobertura), 28)

    def test_kaique_na_segunda_e_marcelo_de_ferias(self):
        pontos = verificar.pontos_de_atencao(escala({"2027-03-01": ["C0033"], "2027-03-10": ["C0035"]}))
        itens = {(p["tipo"], p["data"], p["colaborador"]) for p in pontos}
        self.assertIn(("folga_fixa", "2027-03-01", "C0033"), itens)
        self.assertIn(("indisponivel", "2027-03-10", "C0035"), itens)


class TestComando(unittest.TestCase):
    """verificar.cmd imprime só o JSON."""

    def rodar(self, caminho):
        if os.name != "nt":
            self.skipTest("verificar.cmd é para Windows")
        r = subprocess.run([str(RAIZ / "verificar.cmd"), str(caminho)], cwd=RAIZ, capture_output=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_escala_entregue_sem_pontos(self):
        if not dados.ESCALA.exists():
            self.skipTest("saida/escala.json ainda não existe")
        self.assertEqual(self.rodar(dados.ESCALA), [])

    def test_escala_com_problema(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "escala.json"
            caminho.write_text(json.dumps(escala({"2027-03-01": ["C0033"]})), encoding="utf-8")
            pontos = self.rodar(caminho)
        tipos = {p["tipo"] for p in pontos}
        self.assertEqual(tipos, {"folga_fixa", "cobertura_minima", "folgas_semana"})


if __name__ == "__main__":
    unittest.main()
