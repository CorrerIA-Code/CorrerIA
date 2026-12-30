"""Quem pagou e quem deve. A despesa guarda o `racha`: {"com": quem divide, "quanto": metade | tudo | valor, "valor": a parte dele em reais
(no valor), "pagou": quem pagou, quando não é a pessoa da conta, "ok": o dia do Acertado}. No fixo, o racha tem também o "desde"
(AAAA-MM), o mês em que a divisão começou, e vale daí para a frente; o mês que tem o seu (ou None, que é não dividir) vale por si. As
mesmas contas do split_of, do split_share e do acertos da tela.

A chave Pix de cada pessoa fica nos ajustes (`pix`: {nome: chave}) e só sai no QR Code: nenhuma IA a recebe."""
import re
import unicodedata

from services import payment_code
from services import calc
from services import income_tax
from shared import qr

HOW_MANY = ("metade", "tudo", "valor")
PIX_MAX = 20


def _name(x):
    return " ".join(str(x or "").split())[:60]


def virtual(l):
    """O mês de um fixo ainda não lançado (as ocorrências do calc trazem o id do próprio fixo)."""
    return bool(l.get("virtual")) or bool(l.get("recorrencia")) and l.get("id") in (None, "", l.get("recorrencia"))


def split_of(l, recs):
    """O racha que vale para o lançamento: o dele ou, do mês em que começou para a frente, o do fixo."""
    if "racha" in l and not virtual(l):
        return l["racha"] if isinstance(l["racha"], dict) else None
    x = (recs.get(l.get("recorrencia")) or {}).get("racha")
    ym = str(l.get("competencia") or l.get("data") or "")[:7]
    return x if isinstance(x, dict) and ym >= str(x.get("desde") or "") else None


def without_since(x):
    return {k: v for k, v in x.items() if k != "desde"}


def part(l, x):
    """Quanto do gasto é de quem divide, em centavos inteiros: o centavo que sobra na metade fica com quem pagou."""
    total = int(calc.num(l.get("valor")) * 100 + 0.5)
    if x.get("quanto") == "tudo":
        return total / 100
    if x.get("quanto") == "valor":
        return min(total, int(max(0, calc.num(x.get("valor"))) * 100 + 0.5)) / 100
    return total // 2 / 100


def open_items(d, today):
    """[(o lançamento, o racha)]: o que já foi pago, ou comprado no cartão, e não teve o Acertado, do mais antigo ao mais novo."""
    recs, day = {r.get("id"): r for r in d.get("recorrencias", [])}, today.isoformat()
    ls = [l for l in d.get("lancamentos", []) if not l.get("pulado")]
    done = {(l.get("recorrencia"), l.get("competencia")) for l in d.get("lancamentos", []) if l.get("recorrencia")}
    for r in d.get("recorrencias", []):  # o fixo no cartão não é lançado mês a mês
        ym = str((r.get("racha") or {}).get("desde") or "")
        if not (r.get("cartao") and re.fullmatch(r"\d{4}-\d{2}", ym)):
            continue
        while ym <= calc._ym_plus(day[:7], 1):
            if calc.active_in(r, ym) and (r.get("id"), ym) not in done:
                ls.append({**r, "data": calc.recurring_date_ym(r, ym).isoformat(), "pago": False, "recorrencia": r.get("id"), "competencia": ym,
                           "id": f"v:{r.get('id')}:{ym}", "virtual": True})
            ym = calc._ym_plus(ym, 1)
    out = []
    for l in sorted(ls, key=lambda x: str(x.get("data") or "")):
        x, data = split_of(l, recs), str(l.get("data") or "")[:10]
        if (x and not x.get("ok") and l.get("tipo") != "receita" and not l.get("aporte") and not l.get("ajuste")
                and (l.get("pago") or l.get("cartao")) and calc.parse_data(data) and data <= day):
            out.append((l, x))
    return out


def adjustments(d, today):
    """[{deve, recebe, valor, itens}], um por par de pessoas, o maior valor primeiro. Cada item: {id, data, nome, pagou, total, parte};
    a parte é negativa quando quem pagou foi quem, no fim, deve."""
    accounts, pairs = calc.accounts_map(d), {}
    for l, x in open_items(d, today):
        did_pay, with_ = _name(x.get("pagou") or (accounts.get(l.get("conta")) or {}).get("pessoa")), _name(x.get("com"))
        a, b = calc._strip_accent(did_pay), calc._strip_accent(with_)
        v = part(l, x)
        if not a or not b or a == b or v <= 0:
            continue
        p = pairs.setdefault(tuple(sorted((a, b))), {"nomes": {}, "saldo": 0, "itens": []})
        p["nomes"].update({a: did_pay, b: with_})
        s = v if (a, b) == tuple(sorted((a, b))) else -v  # positivo: a segunda pessoa do par deve à primeira
        p["saldo"] = round(p["saldo"] + s, 2)
        p["itens"].append({"id": l.get("id"), "data": str(l["data"])[:10], "nome": str(l.get("descricao") or "").strip(), "pagou": did_pay,
                           "total": round(calc.num(l.get("valor")), 2), "parte": s, "l": l, "racha": x})
    out = []
    for (a, b), p in pairs.items():
        signal = -1 if p["saldo"] < 0 else 1
        receives, should = (a, b) if signal > 0 else (b, a)
        for i in p["itens"]:
            i["parte"] = round(i["parte"] * signal, 2)
        out.append({"deve": p["nomes"][should], "recebe": p["nomes"][receives], "valor": round(abs(p["saldo"]), 2), "itens": p["itens"][::-1]})
    return sorted(out, key=lambda p: (-p["valor"], calc._strip_accent(p["deve"]), calc._strip_accent(p["recebe"])))


def text(d, today):
    """Para o CorrerIA: quem deve a quem e por quê. A chave Pix não vai."""
    if d.get("ajustes", {}).get("dividir") is not True:
        return {"acertos": [], "aviso": "Dividir gastos está desligado em Mais › Configurações › Opções › Fluxo de caixa."}
    ps = adjustments(d, today)
    return {"acertos": [{**{k: p[k] for k in ("deve", "recebe", "valor")}, "gastos": [{k: i[k] for k in ("id", "data", "nome", "pagou", "total", "parte")} for i in p["itens"][:30]],
                         "quantos_gastos": len(p["itens"])} for p in ps], **({} if ps else {"aviso": "Ninguém deve nada."})}


# ---------------------------------------------------------------- o Pix

def pix_key(text):
    """(a chave como o banco lê, o tipo) ou ("", "") se não parece uma chave: e-mail, CPF, CNPJ, celular ou a aleatória."""
    s = str(text or "").strip()
    if re.fullmatch(r"[^\s@]{1,64}@[^\s@]+\.[^\s@]{2,}", s) and len(s) <= 77:
        return s.lower(), "e-mail"
    if re.fullmatch(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", s):
        return s.lower(), "chave aleatória"
    if re.search(r"[^\dA-Za-z\s()+./-]", s):
        return "", ""
    n, doc = re.sub(r"\D", "", s), income_tax.read_doc(s)
    tel = s.startswith("+") or "(" in s
    if doc and not tel:
        return doc, "CPF" if len(doc) == 11 else "CNPJ"
    if not re.search(r"[A-Za-z./]", s):  # com ponto ou barra é um CPF ou CNPJ que não confere, nunca um celular
        n = n[2:] if len(n) == 13 and n.startswith("55") else n
        if re.fullmatch(r"[1-9]{2}9\d{8}", n):
            return "+55" + n, "celular"
    return "", ""


def written_key(key, kind):
    if kind in ("CPF", "CNPJ"):
        return income_tax.written_doc(key)
    return f"({key[3:5]}) {key[5:10]}-{key[10:]}" if kind == "celular" else key


def pix_code(key, name, value):
    """O Pix Copia e Cola de quem recebe, com o valor (o QR Code estático do Manual de Padrões para Iniciação do Pix, do Banco Central)."""
    field = lambda k, v: f"{k}{len(v):02d}{v}"  # noqa: E731
    cleaned = unicodedata.normalize("NFD", _name(name)).encode("ascii", "ignore").decode()
    cleaned = " ".join(re.sub(r"[^A-Za-z0-9 ]", " ", cleaned).split())[:25].strip() or "PIX"
    s = (field("00", "01") + field("26", field("00", "br.gov.bcb.pix") + field("01", key)) + field("52", "0000") + field("53", "986")
         + field("54", f"{value:.2f}") + field("58", "BR") + field("59", cleaned) + field("60", "BRASIL") + field("62", field("05", "***")) + "6304")
    return s + payment_code._crc16(s)


def charge(key, name, value):
    """{codigo, chave, tipo, lado, desenho}: o código e o QR Code (as tiras escuras num path de um quadrado de `lado`, já com a margem)."""
    k, kind = pix_key(key)
    if not k:
        raise ValueError("Essa chave não parece uma chave Pix. Confira os números, o e-mail ou a chave aleatória.")
    v = calc.num(value)
    if not 0 < v < 1e7:
        raise ValueError("Sem valor para cobrar.")
    code = pix_code(k, name, v)
    m = qr.matrix(code)
    return {"codigo": code, "chave": written_key(k, kind), "tipo": kind, "lado": len(m) + 8,
            "desenho": "".join(f"M{x + 4} {y + 4}h{n}v1h-{n}z" for x, y, n in qr.bands(m))}


def clean_settings(aj):
    aj["dividir"] = aj.get("dividir") is True
    p = aj.get("pix") if isinstance(aj.get("pix"), dict) else {}
    aj["pix"] = {_name(n): written_key(*pix_key(c)) for n, c in list(p.items())[:PIX_MAX] if isinstance(c, str) and _name(n) and pix_key(c)[0]}
