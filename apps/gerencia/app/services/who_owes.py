"""Quem pagou e quem deve. A despesa guarda o `racha`: {"com": quem divide, "quanto": metade | tudo | valor, "valor": a parte dele em reais
(no valor), "pagou": quem pagou, quando não é a pessoa da conta, "ok": o dia do Acertado}. No fixo, o racha tem também o "desde"
(AAAA-MM), o mês em que a divisão começou, e vale daí para a frente; o mês que tem o seu (ou None, que é não dividir) vale por si. As
mesmas contas do rachaDe, do parteRacha e do acertos da tela.

A chave Pix de cada pessoa fica nos ajustes (`pix`: {nome: chave}) e só sai no QR Code: nenhuma IA a recebe."""
import re
import unicodedata

from services import payment_code
from services import calc
from services import income_tax
from shared import qr

QUANTOS = ("metade", "tudo", "valor")
PIX_MAX = 20


def _nome(x):
    return " ".join(str(x or "").split())[:60]


def virtual(l):
    """O mês de um fixo ainda não lançado (as ocorrências do calc trazem o id do próprio fixo)."""
    return bool(l.get("virtual")) or bool(l.get("recorrencia")) and l.get("id") in (None, "", l.get("recorrencia"))


def racha_de(l, recs):
    """O racha que vale para o lançamento: o dele ou, do mês em que começou para a frente, o do fixo."""
    if "racha" in l and not virtual(l):
        return l["racha"] if isinstance(l["racha"], dict) else None
    x = (recs.get(l.get("recorrencia")) or {}).get("racha")
    ym = str(l.get("competencia") or l.get("data") or "")[:7]
    return x if isinstance(x, dict) and ym >= str(x.get("desde") or "") else None


def sem_desde(x):
    return {k: v for k, v in x.items() if k != "desde"}


def parte(l, x):
    """Quanto do gasto é de quem divide, em centavos inteiros: o centavo que sobra na metade fica com quem pagou."""
    total = int(calc.num(l.get("valor")) * 100 + 0.5)
    if x.get("quanto") == "tudo":
        return total / 100
    if x.get("quanto") == "valor":
        return min(total, int(max(0, calc.num(x.get("valor"))) * 100 + 0.5)) / 100
    return total // 2 / 100


def abertos(d, hoje):
    """[(o lançamento, o racha)]: o que já foi pago, ou comprado no cartão, e não teve o Acertado, do mais antigo ao mais novo."""
    recs, dia = {r.get("id"): r for r in d.get("recorrencias", [])}, hoje.isoformat()
    ls = [l for l in d.get("lancamentos", []) if not l.get("pulado")]
    feitos = {(l.get("recorrencia"), l.get("competencia")) for l in d.get("lancamentos", []) if l.get("recorrencia")}
    for r in d.get("recorrencias", []):  # o fixo no cartão não é lançado mês a mês
        ym = str((r.get("racha") or {}).get("desde") or "")
        if not (r.get("cartao") and re.fullmatch(r"\d{4}-\d{2}", ym)):
            continue
        while ym <= calc._ym_mais(dia[:7], 1):
            if calc.ativa_em(r, ym) and (r.get("id"), ym) not in feitos:
                ls.append({**r, "data": calc.data_fixo_ym(r, ym).isoformat(), "pago": False, "recorrencia": r.get("id"), "competencia": ym,
                           "id": f"v:{r.get('id')}:{ym}", "virtual": True})
            ym = calc._ym_mais(ym, 1)
    out = []
    for l in sorted(ls, key=lambda x: str(x.get("data") or "")):
        x, data = racha_de(l, recs), str(l.get("data") or "")[:10]
        if (x and not x.get("ok") and l.get("tipo") != "receita" and not l.get("aporte") and not l.get("ajuste")
                and (l.get("pago") or l.get("cartao")) and calc.parse_data(data) and data <= dia):
            out.append((l, x))
    return out


def acertos(d, hoje):
    """[{deve, recebe, valor, itens}], um por par de pessoas, o maior valor primeiro. Cada item: {id, data, nome, pagou, total, parte};
    a parte é negativa quando quem pagou foi quem, no fim, deve."""
    contas, pares = calc.mapa_contas(d), {}
    for l, x in abertos(d, hoje):
        pagou, com = _nome(x.get("pagou") or (contas.get(l.get("conta")) or {}).get("pessoa")), _nome(x.get("com"))
        a, b = calc._sem_acento(pagou), calc._sem_acento(com)
        v = parte(l, x)
        if not a or not b or a == b or v <= 0:
            continue
        p = pares.setdefault(tuple(sorted((a, b))), {"nomes": {}, "saldo": 0, "itens": []})
        p["nomes"].update({a: pagou, b: com})
        s = v if (a, b) == tuple(sorted((a, b))) else -v  # positivo: a segunda pessoa do par deve à primeira
        p["saldo"] = round(p["saldo"] + s, 2)
        p["itens"].append({"id": l.get("id"), "data": str(l["data"])[:10], "nome": str(l.get("descricao") or "").strip(), "pagou": pagou,
                           "total": round(calc.num(l.get("valor")), 2), "parte": s, "l": l, "racha": x})
    out = []
    for (a, b), p in pares.items():
        sinal = -1 if p["saldo"] < 0 else 1
        recebe, deve = (a, b) if sinal > 0 else (b, a)
        for i in p["itens"]:
            i["parte"] = round(i["parte"] * sinal, 2)
        out.append({"deve": p["nomes"][deve], "recebe": p["nomes"][recebe], "valor": round(abs(p["saldo"]), 2), "itens": p["itens"][::-1]})
    return sorted(out, key=lambda p: (-p["valor"], calc._sem_acento(p["deve"]), calc._sem_acento(p["recebe"])))


def texto(d, hoje):
    """Para o CorrerIA: quem deve a quem e por quê. A chave Pix não vai."""
    if d.get("ajustes", {}).get("dividir") is not True:
        return {"acertos": [], "aviso": "Dividir gastos está desligado em Mais › Configurações › Opções › Fluxo de caixa."}
    ps = acertos(d, hoje)
    return {"acertos": [{**{k: p[k] for k in ("deve", "recebe", "valor")}, "gastos": [{k: i[k] for k in ("id", "data", "nome", "pagou", "total", "parte")} for i in p["itens"][:30]],
                         "quantos_gastos": len(p["itens"])} for p in ps], **({} if ps else {"aviso": "Ninguém deve nada."})}


# ---------------------------------------------------------------- o Pix

def chave_pix(texto):
    """(a chave como o banco lê, o tipo) ou ("", "") se não parece uma chave: e-mail, CPF, CNPJ, celular ou a aleatória."""
    s = str(texto or "").strip()
    if re.fullmatch(r"[^\s@]{1,64}@[^\s@]+\.[^\s@]{2,}", s) and len(s) <= 77:
        return s.lower(), "e-mail"
    if re.fullmatch(r"[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", s):
        return s.lower(), "chave aleatória"
    if re.search(r"[^\dA-Za-z\s()+./-]", s):
        return "", ""
    n, doc = re.sub(r"\D", "", s), income_tax.ler_doc(s)
    tel = s.startswith("+") or "(" in s
    if doc and not tel:
        return doc, "CPF" if len(doc) == 11 else "CNPJ"
    if not re.search(r"[A-Za-z./]", s):  # com ponto ou barra é um CPF ou CNPJ que não confere, nunca um celular
        n = n[2:] if len(n) == 13 and n.startswith("55") else n
        if re.fullmatch(r"[1-9]{2}9\d{8}", n):
            return "+55" + n, "celular"
    return "", ""


def chave_escrita(chave, tipo):
    if tipo in ("CPF", "CNPJ"):
        return income_tax.doc_escrito(chave)
    return f"({chave[3:5]}) {chave[5:10]}-{chave[10:]}" if tipo == "celular" else chave


def codigo_pix(chave, nome, valor):
    """O Pix Copia e Cola de quem recebe, com o valor (o QR Code estático do Manual de Padrões para Iniciação do Pix, do Banco Central)."""
    campo = lambda k, v: f"{k}{len(v):02d}{v}"  # noqa: E731
    limpo = unicodedata.normalize("NFD", _nome(nome)).encode("ascii", "ignore").decode()
    limpo = " ".join(re.sub(r"[^A-Za-z0-9 ]", " ", limpo).split())[:25].strip() or "PIX"
    s = (campo("00", "01") + campo("26", campo("00", "br.gov.bcb.pix") + campo("01", chave)) + campo("52", "0000") + campo("53", "986")
         + campo("54", f"{valor:.2f}") + campo("58", "BR") + campo("59", limpo) + campo("60", "BRASIL") + campo("62", campo("05", "***")) + "6304")
    return s + payment_code._crc16(s)


def cobrar(chave, nome, valor):
    """{codigo, chave, tipo, lado, desenho}: o código e o QR Code (as tiras escuras num path de um quadrado de `lado`, já com a margem)."""
    k, tipo = chave_pix(chave)
    if not k:
        raise ValueError("Essa chave não parece uma chave Pix. Confira os números, o e-mail ou a chave aleatória.")
    v = calc.num(valor)
    if not 0 < v < 1e7:
        raise ValueError("Sem valor para cobrar.")
    codigo = codigo_pix(k, nome, v)
    m = qr.matriz(codigo)
    return {"codigo": codigo, "chave": chave_escrita(k, tipo), "tipo": tipo, "lado": len(m) + 8,
            "desenho": "".join(f"M{x + 4} {y + 4}h{n}v1h-{n}z" for x, y, n in qr.faixas(m))}


def limpar_ajustes(aj):
    aj["dividir"] = aj.get("dividir") is True
    p = aj.get("pix") if isinstance(aj.get("pix"), dict) else {}
    aj["pix"] = {_nome(n): chave_escrita(*chave_pix(c)) for n, c in list(p.items())[:PIX_MAX] if isinstance(c, str) and _nome(n) and chave_pix(c)[0]}
