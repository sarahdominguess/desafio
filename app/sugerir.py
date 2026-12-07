"""Folgas automáticas (nível 3): sugere uma escala que respeita as regras.

Uso: python app/sugerir.py            imprime a escala sugerida (formato do CONTRATO.md)
     python app/sugerir.py --salvar   grava em saida/escala.json

Como funciona (busca local, sem bibliotecas externas):
- Cada pessoa, em cada semana, tem um "bloco": os dias em que pode trabalhar (disponível e fora da folga fixa).
  Na semana em que está disponível todos os dias, trabalha exatamente os dias do regime (5x2 = 5, 4x3 = 4);
  isso vale por construção e nunca é quebrado. Na semana incompleta (férias, admissão, desligamento,
  afastamento) trabalha no máximo o regime, e a busca tenta chegar a esse máximo.
- Começa de uma escolha aleatória e troca dias de trabalho e de folga dentro dos blocos (simulated annealing),
  minimizando as violações: cobertura mínima, mais de 5 dias seguidos, nenhum domingo livre e quem precisa
  de acompanhamento sozinho. Nunca escala ninguém indisponível ou na folga fixa.
- É determinística para a mesma semente. Se não zerar as violações, tenta de novo com outra semente até o
  limite de tempo e devolve a melhor que achou (o verificador mostra o que sobrou).
"""

import datetime as dt
import json
import math
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dados  # noqa: E402
import verificar  # noqa: E402

PESO_REGRA = 10        # cada unidade de violação de regra
PESO_DIA_A_MENOS = 1   # cada dia a menos que o regime numa semana incompleta (não é regra, é preferência)
ITERACOES = 30000


class Busca:
    def __init__(self, colaboradores, ferias, cobertura, inicio, fim):
        self.pessoas = colaboradores
        self.dias = [inicio + dt.timedelta(days=i) for i in range((fim - inicio).days + 1)]
        n = len(self.dias)
        sit = [[dados.situacao(c, d, ferias) for d in self.dias] for c in colaboradores]
        self.disponivel = [[s not in verificar.INDISPONIVEIS for s in linha] for linha in sit]
        self.minimo = [cobertura[dados.DIAS_SEMANA[d.weekday()]] for d in self.dias]
        self.domingos = [i for i, d in enumerate(self.dias) if d.weekday() == 6]
        self.acompanhamento = [bool(c.get("acompanhamento")) for c in colaboradores]

        # Blocos: (pessoa, dias livres da semana, alvo, exato).
        semanas = {}
        for i, d in enumerate(self.dias):
            semanas.setdefault(d - dt.timedelta(days=d.weekday()), []).append(i)
        self.blocos = []
        self.blocos_da_pessoa = [[] for _ in colaboradores]
        for p, c in enumerate(colaboradores):
            regime = dados.REGIMES.get(c.get("regime"), 5)
            for idx in semanas.values():
                livres = [i for i in idx if sit[p][i] is None]
                exato = len(idx) == 7 and all(self.disponivel[p][i] for i in idx)
                bloco = {"p": p, "dias": livres, "alvo": min(regime, len(livres)), "exato": exato}
                self.blocos.append(bloco)
                self.blocos_da_pessoa[p].append(bloco)
        self.moveis = [b for b in self.blocos if 0 < b["alvo"] < len(b["dias"]) or (not b["exato"] and b["dias"])]
        self.n = n

    # ---------- custo ----------

    def custo_pessoa(self, p):
        x = self.x[p]
        custo, seguidos = 0, 0
        for i in range(self.n):
            seguidos = seguidos + 1 if x[i] else 0
            if seguidos > 5:
                custo += PESO_REGRA
        if self.domingos and all(x[i] for i in self.domingos):
            custo += PESO_REGRA
        for b in self.blocos_da_pessoa[p]:
            if not b["exato"]:
                custo += PESO_DIA_A_MENOS * (b["alvo"] - sum(x[i] for i in b["dias"]))
        return custo

    def custo_dia(self, i):
        custo = PESO_REGRA * max(0, self.minimo[i] - self.total[i])
        if self.com_acompanhamento[i] and self.total[i] == self.com_acompanhamento[i]:
            custo += PESO_REGRA
        return custo

    def custo_total(self):
        return sum(self.custo_pessoa(p) for p in range(len(self.pessoas))) + sum(self.custo_dia(i) for i in range(self.n))

    def marcar(self, p, i, valor):
        if self.x[p][i] == valor:
            return
        self.x[p][i] = valor
        delta = 1 if valor else -1
        self.total[i] += delta
        if self.acompanhamento[p]:
            self.com_acompanhamento[i] += delta

    # ---------- busca ----------

    def inicial(self, rnd):
        self.x = [[False] * self.n for _ in self.pessoas]
        self.total = [0] * self.n
        self.com_acompanhamento = [0] * self.n
        for b in self.blocos:
            for i in rnd.sample(b["dias"], b["alvo"]):
                self.marcar(b["p"], i, True)

    def movimento(self, rnd):
        """Lista de (pessoa, dia, novo valor), ou None."""
        b = rnd.choice(self.moveis)
        p = b["p"]
        trabalha = [i for i in b["dias"] if self.x[p][i]]
        folga = [i for i in b["dias"] if not self.x[p][i]]
        opcoes = []
        if trabalha and folga:
            opcoes.append("troca")
        if not b["exato"]:
            if folga and len(trabalha) < b["alvo"]:
                opcoes.append("liga")
            if trabalha:
                opcoes.append("desliga")
        if not opcoes:
            return None
        tipo = rnd.choice(opcoes)
        if tipo == "troca":
            return [(p, rnd.choice(trabalha), False), (p, rnd.choice(folga), True)]
        if tipo == "liga":
            return [(p, rnd.choice(folga), True)]
        return [(p, rnd.choice(trabalha), False)]

    def rodar(self, semente, iteracoes=ITERACOES):
        rnd = random.Random(semente)
        self.inicial(rnd)
        custo = self.custo_total()
        melhor = (custo, [linha[:] for linha in self.x])
        if not self.moveis:
            return melhor
        t_ini, t_fim = 3.0, 0.05
        for k in range(iteracoes):
            if custo == 0:
                break
            mov = self.movimento(rnd)
            if not mov:
                continue
            p = mov[0][0]
            dias_mov = {i for _, i, _ in mov}
            antes = self.custo_pessoa(p) + sum(self.custo_dia(i) for i in dias_mov)
            anteriores = [(p, i, self.x[p][i]) for _, i, _ in mov]
            for _, i, v in mov:
                self.marcar(p, i, v)
            delta = self.custo_pessoa(p) + sum(self.custo_dia(i) for i in dias_mov) - antes
            temperatura = t_ini * (t_fim / t_ini) ** (k / iteracoes)
            if delta <= 0 or rnd.random() < math.exp(-delta / temperatura):
                custo += delta
                if custo < melhor[0]:
                    melhor = (custo, [linha[:] for linha in self.x])
            else:
                for _, i, v in reversed(anteriores):
                    self.marcar(p, i, v)
        return melhor


def sugerir(colaboradores=None, ferias=None, cobertura=None, inicio=dados.INICIO, fim=dados.FIM,
            semente=0, limite_segundos=15, iteracoes=ITERACOES):
    """Devolve {data: [ids]} da melhor escala encontrada."""
    if colaboradores is None:
        colaboradores, ferias, cobertura = verificar.carregar_loja(dados.LOJA)
    busca = Busca(colaboradores, ferias, cobertura, inicio, fim)
    fim_do_tempo = time.monotonic() + limite_segundos
    melhor = None
    tentativa = 0
    while True:
        resultado = busca.rodar(semente + tentativa, iteracoes)
        if melhor is None or resultado[0] < melhor[0]:
            melhor = resultado
        tentativa += 1
        if melhor[0] == 0 or time.monotonic() > fim_do_tempo:
            break
    _, x = melhor
    return {d.isoformat(): sorted(c["id"] for p, c in enumerate(colaboradores) if x[p][i])
            for i, d in enumerate(busca.dias)}


def main(argv):
    escala = dados.escala_vazia()
    escala["trabalham"] = sugerir()
    if "--salvar" in argv:
        dados.salvar_escala(escala)
        print(f"Escala sugerida gravada em {dados.ESCALA}. Pontos de atenção: {len(verificar.pontos_de_atencao(escala))}")
    else:
        print(json.dumps(escala, indent=2))


if __name__ == "__main__":
    main(sys.argv[1:])
