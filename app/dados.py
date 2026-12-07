"""Leitura dos dados da loja, cadastro de colaboradores e gravação da escala.

Os CSV de dados/ vêm da planilha do gerente e têm inconsistências (datas em dois formatos,
colaborador duplicado, cargo escrito de jeitos diferentes). Tudo é normalizado aqui.
"""

import csv
import datetime as dt
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados"
CADASTRO = RAIZ / "cadastro" / "colaboradores.json"
ESCALA = RAIZ / "saida" / "escala.json"

LOJA = "L004"
INICIO = dt.date(2027, 3, 1)
FIM = dt.date(2027, 3, 28)
DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sab", "dom"]
# Regime de trabalho: quantos dias a pessoa trabalha numa semana em que está disponível todos os dias.
REGIMES = {"5x2": 5, "4x3": 4}

# Folgas fixas pedidas pelos colaboradores (pedido do lojista ao montar o sistema).
FOLGAS_FIXAS_INICIAIS = {
    "C0033": "seg",  # Kaique
    "C0037": "ter",  # Tatiane
    "C0031": "sab",  # Bianca: "Pediu para folgar aos sábados"
}
# Quem não pode ficar na loja sem alguém experiente (anotação do gerente sobre o Lucas).
ACOMPANHAMENTO_INICIAL = {"C0034"}


def ler_data(texto):
    """Aceita AAAA-MM-DD e DD/MM/AAAA. Vazio vira None."""
    texto = (texto or "").strip()
    if not texto:
        return None
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return dt.datetime.strptime(texto, formato).date()
        except ValueError:
            pass
    raise ValueError(f"Data inválida: {texto!r} (use AAAA-MM-DD ou DD/MM/AAAA)")


def _ler_csv(nome):
    with open(DADOS / nome, encoding="utf-8-sig", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def normalizar_cargo(cargo):
    cargo = (cargo or "").strip().lower()
    return "vendedor" if cargo in ("vendedor", "vendedora") else cargo


def periodo():
    dias, dia = [], INICIO
    while dia <= FIM:
        dias.append(dia)
        dia += dt.timedelta(days=1)
    return dias


def cobertura_minima(loja=LOJA):
    for linha in _ler_csv("cobertura_minima.csv"):
        if linha["loja_id"] == loja:
            return {d: int(linha[d]) for d in DIAS_SEMANA}
    return {d: 0 for d in DIAS_SEMANA}


def ferias(loja=LOJA):
    """{colaborador_id: [(inicio, fim), ...]} da loja."""
    resultado = {}
    for linha in _ler_csv("ferias.csv"):
        if linha["loja_id"] != loja:
            continue
        intervalo = (ler_data(linha["inicio"]), ler_data(linha["fim"]))
        resultado.setdefault(linha["colaborador_id"], []).append(intervalo)
    return resultado


def importar_csv(loja=LOJA):
    """Lê colaboradores.csv, normaliza e remove duplicados (fica a primeira ocorrência)."""
    colaboradores, vistos = [], set()
    for linha in _ler_csv("colaboradores.csv"):
        cid = linha["colaborador_id"].strip()
        if linha["loja_id"] != loja or cid in vistos:
            continue
        vistos.add(cid)
        desligamento = ler_data(linha["data_desligamento"])
        colaboradores.append({
            "id": cid,
            "nome": linha["nome"].strip(),
            "cargo": normalizar_cargo(linha["cargo"]),
            "admissao": ler_data(linha["data_admissao"]).isoformat(),
            "desligamento": desligamento.isoformat() if desligamento else None,
            "folga_fixa": FOLGAS_FIXAS_INICIAIS.get(cid) if loja == LOJA else None,
            "acompanhamento": loja == LOJA and cid in ACOMPANHAMENTO_INICIAL,
            "anotacao": linha["anotacao_do_gerente"].strip(),
            "regime": "5x2",
            "afastamentos": [],
        })
    return colaboradores


# ---------- cadastro ----------

def listar_colaboradores():
    if not CADASTRO.exists():
        salvar_colaboradores(importar_csv())
    colaboradores = json.loads(CADASTRO.read_text(encoding="utf-8"))
    for c in colaboradores:  # cadastros gravados antes destes campos existirem
        c.setdefault("regime", "5x2")
        c.setdefault("afastamentos", [])
    return colaboradores


def validar_afastamentos(lista):
    """Atestado, licença etc.: períodos em que a pessoa não pode trabalhar, como as férias."""
    resultado = []
    for item in lista or []:
        inicio, fim = ler_data(item.get("inicio")), ler_data(item.get("fim") or item.get("inicio"))
        if not inicio:
            raise ValueError("Afastamento sem data de início.")
        if fim < inicio:
            raise ValueError("O fim do afastamento não pode ser antes do início.")
        motivo = (item.get("motivo") or "").strip() or "afastamento"
        resultado.append({"inicio": inicio.isoformat(), "fim": fim.isoformat(), "motivo": motivo})
    return sorted(resultado, key=lambda a: a["inicio"])


def salvar_colaboradores(colaboradores):
    CADASTRO.parent.mkdir(parents=True, exist_ok=True)
    texto = json.dumps(colaboradores, ensure_ascii=False, indent=2)
    CADASTRO.write_text(texto + "\n", encoding="utf-8")


def validar_colaborador(dados):
    """Devolve o colaborador normalizado ou levanta ValueError com a mensagem para a tela."""
    cid = (dados.get("id") or "").strip().upper()
    nome = (dados.get("nome") or "").strip()
    if not cid or not nome:
        raise ValueError("Código e nome são obrigatórios.")
    admissao = ler_data(dados.get("admissao"))
    if not admissao:
        raise ValueError("Data de admissão é obrigatória.")
    desligamento = ler_data(dados.get("desligamento"))
    if desligamento and desligamento < admissao:
        raise ValueError("O desligamento não pode ser antes da admissão.")
    folga = dados.get("folga_fixa") or None
    if folga and folga not in DIAS_SEMANA:
        raise ValueError("Folga fixa inválida.")
    regime = dados.get("regime") or "5x2"
    if regime not in REGIMES:
        raise ValueError("Regime inválido (use 5x2 ou 4x3).")
    return {
        "id": cid,
        "nome": nome,
        "cargo": normalizar_cargo(dados.get("cargo")) or "vendedor",
        "admissao": admissao.isoformat(),
        "desligamento": desligamento.isoformat() if desligamento else None,
        "folga_fixa": folga,
        "acompanhamento": bool(dados.get("acompanhamento")),
        "anotacao": (dados.get("anotacao") or "").strip(),
        "regime": regime,
        "afastamentos": validar_afastamentos(dados.get("afastamentos")),
    }


def gravar_colaborador(dados):
    """Cria ou atualiza (pelo código)."""
    novo = validar_colaborador(dados)
    colaboradores = [c for c in listar_colaboradores() if c["id"] != novo["id"]]
    colaboradores.append(novo)
    colaboradores.sort(key=lambda c: c["id"])
    salvar_colaboradores(colaboradores)
    return novo


def remover_colaborador(cid):
    colaboradores = listar_colaboradores()
    restantes = [c for c in colaboradores if c["id"] != cid]
    if len(restantes) == len(colaboradores):
        raise ValueError("Colaborador não encontrado.")
    salvar_colaboradores(restantes)
    escala = ler_escala()
    for dia in escala["trabalham"]:
        escala["trabalham"][dia] = [x for x in escala["trabalham"][dia] if x != cid]
    salvar_escala(escala)


# ---------- disponibilidade ----------

def situacao(colaborador, dia, ferias_por_id):
    """Por que a pessoa não pode trabalhar no dia, ou None se pode.

    'antes_admissao', 'desligado', 'ferias', 'afastado' (indisponível) ou 'folga_fixa'.
    """
    if dia < dt.date.fromisoformat(colaborador["admissao"]):
        return "antes_admissao"
    if colaborador["desligamento"] and dia > dt.date.fromisoformat(colaborador["desligamento"]):
        return "desligado"
    for inicio, fim in ferias_por_id.get(colaborador["id"], []):
        if inicio <= dia <= fim:
            return "ferias"
    for afastamento in colaborador.get("afastamentos", []):
        if afastamento["inicio"] <= dia.isoformat() <= afastamento["fim"]:
            return "afastado"
    if colaborador["folga_fixa"] == DIAS_SEMANA[dia.weekday()]:
        return "folga_fixa"
    return None


MOTIVOS = {
    "antes_admissao": "ainda não foi admitido(a)",
    "desligado": "já foi desligado(a)",
    "ferias": "está de férias",
    "afastado": "está afastado(a)",
    "folga_fixa": "é a folga fixa",
}


# ---------- escala ----------

def escala_vazia():
    return {"loja": LOJA, "inicio": INICIO.isoformat(), "fim": FIM.isoformat(),
            "trabalham": {d.isoformat(): [] for d in periodo()}}


def ler_escala():
    if not ESCALA.exists():
        return escala_vazia()
    return json.loads(ESCALA.read_text(encoding="utf-8"))


def validar_escala(trabalham):
    """Confere o que a escala manual não pode ter: data fora do período, código desconhecido,
    pessoa escalada sem poder trabalhar ou numa folga fixa. Devolve a escala no formato do contrato."""
    colaboradores = {c["id"]: c for c in listar_colaboradores()}
    ferias_por_id = ferias()
    dias_validos = {d.isoformat(): d for d in periodo()}
    erros = []
    resultado = {}
    for texto, ids in trabalham.items():
        if texto not in dias_validos:
            erros.append(f"{texto}: fora do período da escala.")
            continue
        dia = dias_validos[texto]
        lista = []
        for cid in ids:
            if cid not in colaboradores:
                erros.append(f"{texto}: colaborador {cid} não cadastrado.")
                continue
            motivo = situacao(colaboradores[cid], dia, ferias_por_id)
            if motivo:
                nome = colaboradores[cid]["nome"]
                erros.append(f"{texto}: {nome} não pode trabalhar ({MOTIVOS[motivo]}).")
                continue
            if cid not in lista:
                lista.append(cid)
        resultado[texto] = sorted(lista)
    if erros:
        raise ValueError("\n".join(erros))
    escala = escala_vazia()
    escala["trabalham"].update(resultado)
    return escala


def salvar_escala(escala):
    ESCALA.parent.mkdir(parents=True, exist_ok=True)
    ESCALA.write_text(json.dumps(escala, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
