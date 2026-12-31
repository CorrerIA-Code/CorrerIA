"""A compra do cartão pelo aviso do banco no celular. O celular Android conta à casa o último aviso de cada aplicativo escolhido (o sensor que a
pessoa marcou, no notice_sensors.py), e a compra aprovada entra em Conferir lançamentos. Daqui sai só o que se lança (a loja, o valor,
o banco, as parcelas), e nada passa pela IA. As frases de cada banco vêm da tabela viva (shared/tables/bank-notices.json, o notice_table.py); o aviso
que ela não entende vai para o unread_notices.py."""
import re
from datetime import datetime

from services import notice_table
from shared.live_tables import bundled
from shared.text import fold_keep_spaces

VALUE = r"(?:\d{1,3}(?:\.\d{3})+|\d+),\d{2}"
MONEY = re.compile(r"R\$?S?\s*(" + VALUE + ")", re.I)
LOWERCASE_WORDS = {"de", "da", "do", "das", "dos", "e"}


def _number(t):
    return float(t.replace(".", "").replace(",", "."))


def name_of_store(t):
    """PADARIA LUME LTDA 012 -> Padaria Lume Ltda 012: o nome todo em maiúsculas fica com jeito de nome."""
    t = re.sub(r"\s+", " ", str(t or "")).strip(" .,;:-–*\"'·")
    if t and t == t.upper():
        t = " ".join(p.lower() if k and p.lower() in LOWERCASE_WORDS else p.capitalize() for k, p in enumerate(t.split(" ")))
    return t[:60].strip()


def notice_bank(package, text, banks=()):
    """O banco do aviso: um dos da casa que está no nome do aplicativo, um dos comuns, ou um dos da casa dito no texto (o SMS)."""
    p, t = fold_keep_spaces(package), fold_keep_spaces(text)
    my_one = [(str(b or ""), re.sub(r"[^a-z0-9]", "", fold_keep_spaces(b))) for b in banks]
    return (next((b for b, c in my_one if len(c) > 3 and c in re.sub(r"[^a-z0-9]", "", p)), "") or next((n for k, n in _rules.banks if k in p), "")
            or next((b for b, c in my_one if len(c) > 2 and re.search(r"\b" + re.escape(fold_keep_spaces(b).strip()) + r"\b", t)), ""))


def texto_inteiro(title, text):
    """O título e o texto numa linha só, até onde se lê."""
    return re.sub(r"\s+", " ", f"{title or ''} · {text or ''}").strip()[:notice_table.MAX_TEXT]


def read(title, text, rule_list=None):
    """{loja, valor, cartao, parcelas_total} de um aviso de compra aprovada, ou None (outro assunto, ou uma compra que não valeu). Com o whole_price."""
    rule_list = rule_list or _rules
    everything = texto_inteiro(title, text)
    c = fold_keep_spaces(everything)
    if not rule_list.says("compra", c) or not rule_list.says("feita", c) or rule_list.says("nao_e", c):
        return None
    read_data = ler_compra(everything, rule_list)
    if not read_data:
        return None  # em outra moeda, o valor em reais só vem na fatura
    debit = rule_list.says("debito", c) or (not rule_list.says("credito", c) and rule_list.says("da_conta", c))
    return {"loja": read_data["loja"], "valor": read_data["valor"], "cartao": not debit, "parcelas_total": read_data["vezes"], **whole_price(read_data)}


def whole_price(read_data):
    """{valor_total} da compra em que as parcelas iguais não fecham o preço (R$ 100,00 em 3x): os centavos que sobram ficam na última."""
    return {"valor_total": read_data["total"]} if read_data["vezes"] and abs(read_data["total"] - read_data["valor"] * read_data["vezes"]) > 0.005 else {}


def last_installment(value, times, whole):
    """O valor da última parcela: o preço da compra menos as outras. Sem o preço, ou com o valor mudado à mão, o mesmo das outras. O da tela: ai-review.js."""
    return round(whole - value * (times - 1), 2) if whole and abs(whole - value * times) < 0.01 * times else value


def values(everything, rule_list=None):
    """Os valores do aviso que não são o limite nem o saldo que sobrou, na ordem."""
    return [m for m in MONEY.finditer(everything) if not (rule_list or _rules).not_the_price.search(fold_keep_spaces(everything[:m.start()]))]


def ler_compra(everything, rule_list=None, amounts=None):
    """{loja, valor (o de cada parcela), total, vezes} do primeiro valor do aviso, seja ele de compra ou não; None sem valor em reais. amounts: os valores
    que servem, quando não são todos."""
    rule_list = rule_list or _rules
    findings = values(everything, rule_list) if amounts is None else amounts
    if not findings:
        return None
    m = findings[0]
    value, times = _number(m.group(1)), 0
    total = value
    p = next((x for x in rule_list.times.finditer(everything) if 2 <= int(x.group(1)) <= 48), None)
    if p:
        times = int(p.group(1))
        if not re.search(r"\bde\s*$", everything[p.end():m.start()], re.I) or p.end() > m.start():  # «3x de R$ 40,00» já é o valor de cada uma
            value = round(value / times, 2)
        else:
            total = round(value * times, 2)
    return {"loja": next(lojas_do_aviso(everything, rule_list), ""), "valor": value, "total": total, "vezes": times} if value > 0 else None


def lojas_do_aviso(everything, rule_list=None):
    """O que pode ser a loja, do jeito mais certo para o menos, sem os valores, as datas, as horas e as parcelas no meio do caminho."""
    rule_list = rule_list or _rules
    times = rule_list.times_words
    t = MONEY.sub(" § ", everything)
    t = re.sub(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b|(?:\b[àa]s\s+)?\b\d{1,2}(?::|h)\d{2}(?::\d{2})?h?\b", " ", t, flags=re.I)
    t = re.sub(rf"\bem\s+\d{{1,2}}\s?(?:{times})\b|\b\d{{1,2}}\s?x de\b|\bno valor de\s+§|\bvalor de\s+§|\bvalor:?\s+§", " § ", t, flags=re.I)
    t = re.sub(r"\b(em|dia)\s*(?=[,.;]|\bem\b|\b[àa]s\b|§)", " ", re.sub(r"\s+", " ", t), flags=re.I)
    t = re.sub(r"\s+", " ", t)
    for manner in rule_list.stores:
        for store in map(name_of_store, manner.findall(t)):
            if len(store) > 1 and not set(re.split(r"[\s§]+", fold_keep_spaces(store))) <= rule_list.not_a_store:
                yield name_of_store(store.replace("§", " "))


def when(state):
    """A hora do aviso (post_time, em milissegundos) ou a da mudança do sensor, na hora da casa."""
    try:
        return datetime.fromtimestamp(int((state.get("attributes") or {}).get("post_time")) / 1000)
    except (TypeError, ValueError, OverflowError, OSError):
        pass
    try:
        return datetime.fromisoformat(str(state.get("last_changed") or "")).astimezone().replace(tzinfo=None)
    except ValueError:
        return None


def of_sensor(state, banks=()):
    """O lançamento para conferir (como o da leitura por IA) do estado de um sensor do aviso, ou None."""
    a = (state or {}).get("attributes")
    if not isinstance(a, dict):
        return None
    title, text, package = a.get("android.title"), a.get("android.text") or state.get("state"), str(a.get("package") or "")
    c, q = read(title, text), when(state)
    if not c or not q:
        return None
    return {"tipo": "despesa", "descricao": c["loja"] or "Compra no cartão", "valor": c["valor"], "data": q.date().isoformat(), "categoria": "",
            "parcela_atual": 1 if c["parcelas_total"] else 0, "parcelas_total": c["parcelas_total"], "cartao": c["cartao"], **{k: c[k] for k in ("valor_total",) if k in c},
            "banco": notice_bank(package, f"{title or ''} {text or ''}", banks), "situacao": "feito", "confianca": "alta"}


def owners(log, states):
    """{o sensor: o nome da pessoa}: a do Home Assistant (ou do site) que tem o rastreador do mesmo aparelho. Vale também para o celular
    que não recebe os avisos dos apps: ele não tem o serviço notify, e é por esse que o phone_notices.py acha a pessoa."""
    reg = [e for e in log or [] if isinstance(e, dict) and e.get("device_id")]
    device = {str(e.get("entity_id") or ""): e["device_id"] for e in reg}
    src = {}
    for s in states or []:
        a = (s.get("attributes") or {}) if isinstance(s, dict) and str(s.get("entity_id") or "").startswith("person.") else {}
        for r in a.get("device_trackers") or []:
            if str(r) in device:
                src.setdefault(device[str(r)], str(a.get("friendly_name") or s["entity_id"][7:]))
    return {ent: src[d] for ent, d in device.items() if ent.startswith("sensor.") and d in src}


_rules = notice_table.Rules(bundled("bank-notices"))


def use_table(data):
    """A tabela que vale daqui para a frente, já conferida."""
    global _rules
    _rules = notice_table.Rules(data)


def rules():
    return _rules
