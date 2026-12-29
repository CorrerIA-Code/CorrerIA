"""A compra do cartão pelo aviso do banco no celular. O app Home Assistant do Android conta à casa o último aviso de cada aplicativo
escolhido (o sensor Última notificação), e a compra aprovada entra em Conferir lançamentos. Daqui sai só o que se lança (a loja, o valor,
o banco, as parcelas), e nada passa pela IA. As frases de cada banco vêm da tabela viva (shared/tables/bank-notices.json, o notice_table.py); o aviso
que ela não entende vai para o unread_notices.py."""
import json
import os
import re
import unicodedata
from datetime import datetime

from services import notice_table

# a entidade tem o nome na língua do celular; no registro do Home Assistant, o unique_id termina sempre assim
UNICO = "last_notification"
SENSOR = re.compile(r"sensor\.([a-z0-9_]+)_(?:last_notification|ultima_notificacao)")
VALOR = r"(?:\d{1,3}(?:\.\d{3})+|\d+),\d{2}"
DINHEIRO = re.compile(r"R\$?S?\s*(" + VALOR + ")", re.I)
MINUSCULAS = {"de", "da", "do", "das", "dos", "e"}


def chato(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower()


def _numero(t):
    return float(t.replace(".", "").replace(",", "."))


def nome_loja(t):
    """PADARIA LUME LTDA 012 -> Padaria Lume Ltda 012: o nome todo em maiúsculas fica com jeito de nome."""
    t = re.sub(r"\s+", " ", str(t or "")).strip(" .,;:-–*\"'·")
    if t and t == t.upper():
        t = " ".join(p.lower() if k and p.lower() in MINUSCULAS else p.capitalize() for k, p in enumerate(t.split(" ")))
    return t[:60].strip()


def banco_do_aviso(pacote, texto, bancos=()):
    """O banco do aviso: um dos da casa que está no nome do aplicativo, um dos comuns, ou um dos da casa dito no texto (o SMS)."""
    p, t = chato(pacote), chato(texto)
    meu = [(str(b or ""), re.sub(r"[^a-z0-9]", "", chato(b))) for b in bancos]
    return (next((b for b, c in meu if len(c) > 3 and c in re.sub(r"[^a-z0-9]", "", p)), "") or next((n for k, n in _rules.banks if k in p), "")
            or next((b for b, c in meu if len(c) > 2 and re.search(r"\b" + re.escape(chato(b).strip()) + r"\b", t)), ""))


def texto_inteiro(titulo, texto):
    """O título e o texto numa linha só, até onde se lê."""
    return re.sub(r"\s+", " ", f"{titulo or ''} · {texto or ''}").strip()[:notice_table.MAX_TEXT]


def ler(titulo, texto, regras=None):
    """{loja, valor, cartao, parcelas_total} de um aviso de compra aprovada, ou None (outro assunto, ou uma compra que não valeu)."""
    regras = regras or _rules
    tudo = texto_inteiro(titulo, texto)
    c = chato(tudo)
    if not regras.says("compra", c) or not regras.says("feita", c) or regras.says("nao_e", c):
        return None
    lido = ler_compra(tudo, regras)
    if not lido:
        return None  # em outra moeda, o valor em reais só vem na fatura
    debito = regras.says("debito", c) or (not regras.says("credito", c) and regras.says("da_conta", c))
    return {"loja": lido["loja"], "valor": lido["valor"], "cartao": not debito, "parcelas_total": lido["vezes"]}


def valores(tudo, regras=None):
    """Os valores do aviso que não são o limite nem o saldo que sobrou, na ordem."""
    return [m for m in DINHEIRO.finditer(tudo) if not (regras or _rules).not_the_price.search(chato(tudo[:m.start()]))]


def ler_compra(tudo, regras=None, amounts=None):
    """{loja, valor (o de cada parcela), total, vezes} do primeiro valor do aviso, seja ele de compra ou não; None sem valor em reais. amounts: os valores
    que servem, quando não são todos."""
    regras = regras or _rules
    achados = valores(tudo, regras) if amounts is None else amounts
    if not achados:
        return None
    m = achados[0]
    valor, vezes = _numero(m.group(1)), 0
    total = valor
    p = next((x for x in regras.times.finditer(tudo) if 2 <= int(x.group(1)) <= 48), None)
    if p:
        vezes = int(p.group(1))
        if not re.search(r"\bde\s*$", tudo[p.end():m.start()], re.I) or p.end() > m.start():  # «3x de R$ 40,00» já é o valor de cada uma
            valor = round(valor / vezes, 2)
        else:
            total = round(valor * vezes, 2)
    return {"loja": next(lojas_do_aviso(tudo, regras), ""), "valor": valor, "total": total, "vezes": vezes} if valor > 0 else None


def lojas_do_aviso(tudo, regras=None):
    """O que pode ser a loja, do jeito mais certo para o menos, sem os valores, as datas, as horas e as parcelas no meio do caminho."""
    regras = regras or _rules
    vezes = regras.times_words
    t = DINHEIRO.sub(" § ", tudo)
    t = re.sub(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|(?:\b[àa]s\s+)?\b\d{1,2}(?::|h)\d{2}(?::\d{2})?h?\b", " ", t, flags=re.I)
    t = re.sub(rf"\bem\s+\d{{1,2}}\s?(?:{vezes})\b|\b\d{{1,2}}\s?x de\b|\bno valor de\s+§|\bvalor de\s+§|\bvalor:?\s+§", " § ", t, flags=re.I)
    t = re.sub(r"\b(em|dia)\s*(?=[,.;]|\bem\b|\b[àa]s\b|§)", " ", re.sub(r"\s+", " ", t), flags=re.I)
    t = re.sub(r"\s+", " ", t)
    for jeito in regras.stores:
        for loja in map(nome_loja, jeito.findall(t)):
            if len(loja) > 1 and not set(re.split(r"[\s§]+", chato(loja))) <= regras.not_a_store:
                yield nome_loja(loja.replace("§", " "))


def quando(estado):
    """A hora do aviso (post_time, em milissegundos) ou a da mudança do sensor, na hora da casa."""
    try:
        return datetime.fromtimestamp(int((estado.get("attributes") or {}).get("post_time")) / 1000)
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    try:
        return datetime.fromisoformat(str(estado.get("last_changed") or "")).astimezone().replace(tzinfo=None)
    except ValueError:
        return None


def do_sensor(estado, bancos=()):
    """O lançamento para conferir (como o da leitura por IA) do estado de um sensor Última notificação, ou None."""
    a = (estado or {}).get("attributes")
    if not isinstance(a, dict):
        return None
    titulo, texto, pacote = a.get("android.title"), a.get("android.text") or estado.get("state"), str(a.get("package") or "")
    c, q = ler(titulo, texto), quando(estado)
    if not c or not q:
        return None
    return {"tipo": "despesa", "descricao": c["loja"] or "Compra no cartão", "valor": c["valor"], "data": q.date().isoformat(), "categoria": "",
            "parcela_atual": 1 if c["parcelas_total"] else 0, "parcelas_total": c["parcelas_total"], "cartao": c["cartao"],
            "banco": banco_do_aviso(pacote, f"{titulo or ''} {texto or ''}", bancos), "situacao": "feito", "confianca": "alta"}


def celulares(registro, dispositivos, estados):
    """Os celulares com o sensor: [{"ent", "nome", "aparelho"}], pelo registro do Home Assistant e, sem ele, pelo nome da entidade."""
    nomes = {x.get("id"): x.get("name_by_user") or x.get("name") or "" for x in dispositivos or [] if isinstance(x, dict)}
    fabrica = {x.get("id"): x.get("name") or "" for x in dispositivos or [] if isinstance(x, dict)}
    out = {}
    for e in registro or []:
        ent = str((e or {}).get("entity_id") or "") if isinstance(e, dict) else ""
        if ent.startswith("sensor.") and e.get("platform") == "mobile_app" and str(e.get("unique_id") or "").endswith(UNICO) and not e.get("disabled_by"):
            nome = nomes.get(e.get("device_id")) or ent[7:].replace("_", " ")
            out[ent] = {"ent": ent, "nome": nome, "aparelho": fabrica.get(e.get("device_id")) or nome}
    for s in estados or []:
        m = SENSOR.fullmatch(str((s or {}).get("entity_id") or "")) if isinstance(s, dict) else None
        if m and m.group(0) not in out:
            nome = m.group(1).replace("_", " ").capitalize()
            out[m.group(0)] = {"ent": m.group(0), "nome": nome, "aparelho": nome}
    return sorted(out.values(), key=lambda x: (chato(x["nome"]), x["ent"]))


def donos(registro, estados):
    """{o sensor: o nome da pessoa}: a do Home Assistant (ou do site) que tem o rastreador do mesmo aparelho. Vale também para o celular
    que não recebe os avisos dos apps: ele não tem o serviço notify, e é por esse que o phone_notices.py acha a pessoa."""
    reg = [e for e in registro or [] if isinstance(e, dict) and e.get("device_id")]
    aparelho = {str(e.get("entity_id") or ""): e["device_id"] for e in reg}
    de = {}
    for s in estados or []:
        a = (s.get("attributes") or {}) if isinstance(s, dict) and str(s.get("entity_id") or "").startswith("person.") else {}
        for r in a.get("device_trackers") or []:
            if str(r) in aparelho:
                de.setdefault(aparelho[str(r)], str(a.get("friendly_name") or s["entity_id"][7:]))
    return {ent: de[d] for ent, d in aparelho.items() if ent.startswith("sensor.") and d in de}


def _bundled():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tables", "bank-notices.json"), encoding="utf-8") as f:
        return json.load(f)["data"]


_rules = notice_table.Rules(_bundled())


def use_table(data):
    """A tabela que vale daqui para a frente, já conferida."""
    global _rules
    _rules = notice_table.Rules(data)


def rules():
    return _rules
