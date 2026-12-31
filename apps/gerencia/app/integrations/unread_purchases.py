"""O aviso do banco que o GerencIA não entendeu: fica até 7 dias esperando a pessoa dizer se é compra, e a resposta vale para os próximos iguais.

O texto só vai para a tela do GerencIA (o /api/emails). O registro, a IA, as ferramentas e os outros módulos recebem no máximo a contagem."""
import secrets
from datetime import datetime

from data import bank_notices, store
from integrations import bill_emails, card_purchases
import settings
from services import calc, purchase_notices, unread_notices
from shared import people_colors


def is_on(d):
    return d["ajustes"].get("compras") is True


def _seconds_between(a, b):
    return abs((datetime.fromisoformat(a["quando"]) - datetime.fromisoformat(b["quando"])).total_seconds())


def _names(d, *stores):
    """O que nunca fica numa forma: a loja e as pessoas da casa."""
    people = [c.get("pessoa") for b in d.get("bancos", []) for c in b.get("contas") or []] + [p["nome"] for p in people_colors.read(settings.CRONOLOGIA_FILE)]
    return [str(n) for n in (*stores, *people) if n]


def _line(notice, on_card):
    """O aviso como uma linha de Conferir lançamentos, igual à compra que a tabela entende."""
    return {"tipo": "despesa", "descricao": notice["loja"] or "Compra no cartão", "valor": notice["valor"], "data": notice["quando"][:10], "categoria": "",
            "parcela_atual": 1 if notice["vezes"] else 0, "parcelas_total": notice["vezes"], "cartao": on_card, "banco": notice["banco"], "situacao": "feito",
            "confianca": "alta", **purchase_notices.whole_price(notice), **({"pessoa": notice["pessoa"]} if notice["pessoa"] else {})}


def _taught(notice, d, learned=None):
    """O que a casa já respondeu para um aviso desta forma, ou None."""
    form = unread_notices.shape(notice["texto"], _names(d, notice["loja"]))
    return next((x for x in (bank_notices.learned() if learned is None else learned) if (x["app"], x["banco"], x["forma"]) == (notice["app"], notice["banco"], form)), None)


def read(state, d):
    """O aviso de um sensor que a tabela não entendeu e que parece dinheiro que saiu, com o que a casa já respondeu para ele: (aviso, resposta ou None)."""
    a = state["attributes"]
    title, text, app = a.get("android.title"), a.get("android.text") or state.get("state"), str(a.get("package") or "")[:120]
    bank = purchase_notices.notice_bank(app, f"{title or ''} {text or ''}", [b.get("nome") for b in d.get("bancos", [])])
    got = unread_notices.read(title, text, app, bank)
    if not got:
        return None, None
    notice = {"id": secrets.token_hex(6), "app": app, "banco": bank, "pessoa": "", "quando": purchase_notices.when(state).isoformat(timespec="seconds"),
              "texto": unread_notices.without_numbers(title, text), **{k: got[k] for k in ("loja", "valor", "total", "vezes", "cartao")}}
    return notice, _taught(notice, d)


def arrived(notice, known):
    """O aviso novo: a forma que é compra vai para a conferência, a que não é some, e a que ninguém respondeu espera a pessoa. Devolve o id da
    conferência. Quem chama está com a trava dos e-mails."""
    if known:
        return card_purchases.to_check([_line(notice, known.get("cartao") is True)]) if known["compra"] else None
    pending = bank_notices.pending()
    if not any(x["texto"] == notice["texto"] and x["app"] == notice["app"] and _seconds_between(x, notice) <= 180 for x in pending):  # o banco refez o mesmo aviso
        bank_notices.save_pending([notice, *pending])
        settings.log("Compras do cartão: um aviso do banco espera a resposta no Agora")
    return None


def _entries(d):
    """O que já está aqui: os lançamentos pagos ou no cartão e as linhas que esperam a conferência, cada um com o banco."""
    accounts = {c.get("id"): str(b.get("nome") or "") for b in d.get("bancos", []) for c in b.get("contas") or []}
    waiting = [x for it in bill_emails.read_emails()["itens"] if it["estado"] == "conferir" for x in (it.get("resultado") or {}).get("lancamentos") or [] if isinstance(x, dict)]
    done = [x for x in calc.merge_purchase(d.get("lancamentos", [])) if (x.get("pago") or x.get("cartao")) and not x.get("pulado")]
    return [(x, accounts.get(x.get("conta"), "")) for x in done] + [(x, str(x.get("banco") or "")) for x in waiting]


def waiting(d):
    """Os avisos que a tela mostra: os que ainda valem e que não viraram lançamento, fatura nem extrato."""
    notices = bank_notices.pending() if is_on(d) else []
    return unread_notices.not_here_yet(notices, _entries(d)) if notices else []


def for_screen(d):
    """A lista do Agora e o que a casa aprendeu, para o cartão Compras do cartão."""
    return {"nao_entendidos": waiting(d), "aprendidos": [{k: x[k] for k in ("id", "banco", "forma", "compra")} for x in bank_notices.learned()]}


def stamp():
    """Muda quando muda o que a tela mostra: também quando um lançamento novo responde por um aviso."""
    return "".join(x["id"][:4] for x in waiting(store.load())) if bank_notices.has_pending_file() else ""


def tidy():
    """De tempos em tempos: tira o que passou de 7 dias e lê de novo o resto, porque a tabela das frases pode ter mudado."""
    if not bank_notices.has_pending_file():
        return
    with bill_emails._emails_lock:  # o prazo primeiro: vale mesmo com os dados que não abrem
        bank_notices.drop_expired()
    d = store.read_correctly()
    if not is_on(d):
        bank_notices.forget_pending()
        return
    with bill_emails._emails_lock:
        left, bought = [], []
        for notice in waiting(d):
            text = unread_notices.readable(notice["texto"])
            got = purchase_notices.read("", text)
            if got:
                bought.append(dict(_line(notice, got["cartao"]), descricao=got["loja"] or notice["loja"] or "Compra no cartão"))
            elif unread_notices.read("", text, notice["app"], notice["banco"]):
                left.append(notice)
        bank_notices.save_pending(left)
        card_purchases.to_check(bought)


def tidy_quietly():
    try:
        tidy()
    except store.DataError:
        pass  # já está no registro
    except Exception as e:  # noqa: BLE001
        settings.log("Avisos do banco:", type(e).__name__)


def answer(c):
    """A resposta da tela: {id, resposta: compra|nao, loja, cartao}, {dispensar: "todos"} ou {esquecer: o id do aprendido}."""
    d = store.load()
    with bill_emails._emails_lock:
        if c.get("esquecer"):
            bank_notices.save_learned([x for x in bank_notices.learned() if x["id"] != c["esquecer"]])
        elif c.get("dispensar") == "todos":
            bank_notices.forget_pending()
        elif c.get("resposta") in ("compra", "nao"):
            _teach(d, str(c.get("id") or ""), c["resposta"] == "compra", str(c.get("loja") or "")[:120], c.get("cartao") is True)
        else:
            raise ValueError("resposta: compra ou nao.")
    return bill_emails.emails_state()


def _teach(d, notice_id, is_purchase, store_name, on_card):
    """Tira o aviso, aprende a forma dele e responde pelos outros iguais que esperavam."""
    notices = waiting(d)
    notice = next((x for x in notices if x["id"] == notice_id), None) or next((x for x in bank_notices.pending() if x["id"] == notice_id), None)
    if not notice:  # respondido em outro aparelho
        return
    left = [x for x in notices if x["id"] != notice_id]
    form = unread_notices.shape(notice["texto"], _names(d, store_name, notice["loja"]))
    if unread_notices.can_teach(form):
        new = {"id": secrets.token_hex(4), "app": notice["app"], "banco": notice["banco"], "forma": form, "compra": is_purchase, "cartao": on_card}
        same = lambda x: (x["app"], x["banco"], x["forma"]) == (new["app"], new["banco"], new["forma"])  # noqa: E731
        bank_notices.save_learned([new, *(x for x in bank_notices.learned() if not same(x))])
        equal = [x for x in left if _taught(x, d, [new])]
        left = [x for x in left if x not in equal]
        if is_purchase:
            card_purchases.to_check([_line(x, on_card) for x in equal])
    bank_notices.save_pending(left)
