"""Pontos de atenção de uma escala (nível 2).

Uso: python app/verificar.py saida/escala.json   (ou verificar.cmd saida\\escala.json)
Imprime só a lista de pontos de atenção em JSON, no formato do CONTRATO.md.

Regras do briefing (tipo):
  1 folgas_semana     semana inteira disponível com dias de trabalho diferentes do regime (5x2 = 5, 4x3 = 4)
  2 dias_seguidos     6º dia seguido de trabalho (um item por sequência)
  3 domingo_no_mes    nenhum domingo sem trabalho no período
  4 cobertura_minima  dia com menos gente do que o mínimo da loja
  5 indisponivel      escalado em férias, afastamento, antes da admissão ou depois do desligamento
Regras extras do sistema:
  folga_fixa               escalado no dia da folga fixa
  sem_acompanhamento       quem precisa de alguém experiente trabalhando sem ninguém experiente no dia
  colaborador_desconhecido código que não está no cadastro da loja
  fora_do_periodo          data da escala fora do período inicio/fim

Um dia em que a pessoa não está disponível conta como dia sem trabalho para as regras 1 a 3 (briefing),
e ela também não conta para a cobertura mínima: quem não pode trabalhar não está na loja.
"""

import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dados  # noqa: E402

INDISPONIVEIS = ("antes_admissao", "desligado", "ferias", "afastado")


def _ponto(tipo, data, colaborador, mensagem):
    return {"tipo": tipo, "data": data.isoformat() if data else None, "colaborador": colaborador, "mensagem": mensagem}


def _br(dia):
    return dia.strftime("%d/%m")


def carregar_loja(loja):
    """Colaboradores, férias e cobertura da loja. A loja do sistema usa o cadastro (com regime,
    folgas fixas e afastamentos); outra loja usa direto a planilha de dados/."""
    colaboradores = dados.listar_colaboradores() if loja == dados.LOJA else dados.importar_csv(loja)
    return colaboradores, dados.ferias(loja), dados.cobertura_minima(loja)


def pontos_de_atencao(escala, colaboradores=None, ferias=None, cobertura=None):
    loja = escala.get("loja") or dados.LOJA
    if colaboradores is None:
        colaboradores, ferias, cobertura = carregar_loja(loja)
    inicio = dados.ler_data(escala.get("inicio")) or dados.INICIO
    fim = dados.ler_data(escala.get("fim")) or dados.FIM
    dias = [inicio + dt.timedelta(days=i) for i in range((fim - inicio).days + 1)]
    por_id = {c["id"]: c for c in colaboradores}
    pontos = []

    # Quem está na escala em cada dia (sem repetição) e datas/códigos que não fazem sentido.
    escalados = {d: set() for d in dias}
    desconhecidos = set()
    for texto, ids in (escala.get("trabalham") or {}).items():
        try:
            dia = dados.ler_data(texto)
        except ValueError:
            dia = None
        if dia not in escalados:
            pontos.append({**_ponto("fora_do_periodo", None, None, f"{texto} está fora do período da escala."), "data": texto})
            continue
        for cid in ids:
            if cid in por_id:
                escalados[dia].add(cid)
            elif cid not in desconhecidos:
                desconhecidos.add(cid)
                pontos.append(_ponto("colaborador_desconhecido", None, cid, f"{cid} não está no cadastro da loja {loja}."))

    sit = {c["id"]: {d: dados.situacao(c, d, ferias) for d in dias} for c in colaboradores}

    def disponivel(cid, d):
        return sit[cid][d] not in INDISPONIVEIS

    def trabalha(cid, d):
        """Trabalho que conta para as regras: escalado e disponível."""
        return cid in escalados[d] and disponivel(cid, d)

    for c in colaboradores:
        cid, nome = c["id"], c["nome"]

        # Regras 5 e folga fixa: escalado num dia em que não pode / não quer.
        for d in dias:
            if cid not in escalados[d]:
                continue
            motivo = sit[cid][d]
            if motivo in INDISPONIVEIS:
                pontos.append(_ponto("indisponivel", d, cid, f"{nome} foi escalado(a) em {_br(d)}, mas {dados.MOTIVOS[motivo]}."))
            elif motivo == "folga_fixa":
                pontos.append(_ponto("folga_fixa", d, cid, f"{nome} foi escalado(a) em {_br(d)}, que é a folga fixa."))

        # Regra 1: semanas de segunda a domingo inteiras dentro do período e com a pessoa disponível todos os dias.
        esperado = dados.REGIMES.get(c.get("regime"), 5)
        for i, d in enumerate(dias):
            semana = dias[i:i + 7]
            if d.weekday() != 0 or len(semana) < 7:
                continue
            if not all(disponivel(cid, x) for x in semana):
                continue
            n = sum(trabalha(cid, x) for x in semana)
            if n != esperado:
                pontos.append(_ponto("folgas_semana", d, cid,
                                     f"{nome} trabalha {n} dias na semana de {_br(d)} (regime {c.get('regime', '5x2')}: {esperado} dias)."))

        # Regra 2: no máximo 5 dias seguidos. Um item por sequência, no 6º dia.
        seguidos = 0
        for d in dias:
            seguidos = seguidos + 1 if trabalha(cid, d) else 0
            if seguidos == 6:
                pontos.append(_ponto("dias_seguidos", d, cid, f"{nome} chega a 6 dias seguidos de trabalho em {_br(d)}."))

        # Regra 3: pelo menos um domingo sem trabalho (dia indisponível conta como sem trabalho).
        domingos = [d for d in dias if d.weekday() == 6]
        if domingos and all(trabalha(cid, d) for d in domingos):
            pontos.append(_ponto("domingo_no_mes", None, cid, f"{nome} trabalha todos os domingos do período."))

    for d in dias:
        presentes = [cid for cid in escalados[d] if disponivel(cid, d)]

        # Regra 4: cobertura mínima do dia da semana.
        minimo = cobertura[dados.DIAS_SEMANA[d.weekday()]]
        if len(presentes) < minimo:
            pontos.append(_ponto("cobertura_minima", d, None,
                                 f"{_br(d)} tem {len(presentes)} pessoa(s) trabalhando; o mínimo é {minimo}."))

        # Quem precisa de acompanhamento não fica sem alguém experiente.
        experientes = [cid for cid in presentes if not por_id[cid].get("acompanhamento")]
        if not experientes:
            for cid in presentes:
                pontos.append(_ponto("sem_acompanhamento", d, cid,
                                     f"{por_id[cid]['nome']} trabalha em {_br(d)} sem ninguém experiente na loja."))

    return pontos


def main(argv):
    if len(argv) != 2:
        print("Uso: verificar.cmd caminho\\da\\escala.json", file=sys.stderr)
        return 2
    try:
        escala = json.loads(Path(argv[1]).read_text(encoding="utf-8-sig"))
        pontos = pontos_de_atencao(escala)
    except (OSError, ValueError) as erro:
        print(f"Não consegui ler a escala: {erro}", file=sys.stderr)
        return 1
    # ensure_ascii: a saída fica só em ASCII e não depende da codificação do terminal.
    print(json.dumps(pontos, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
