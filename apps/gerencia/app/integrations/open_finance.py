"""O extrato que chega sozinho pelo Open Finance."""
import os
import secrets

from services import bank_statement
from integrations import pluggy
from ai import prompts
from data import store
from integrations import bill_emails, card_purchases
import settings
from shared import safe_files
from assistant import email_bills

# O extrato que chega sozinho: o pluggy.py lê os bancos; aqui, o que já está lançado só ganha o número do banco (e não aparece de novo) e o resto
# fica para conferir, um item do emails.json por conta (a origem «banco»), na conferência do extrato em arquivo.
BANKS_OPEN_FINANCE = pluggy.Banks(os.path.join(settings.DATA_DIR, "bancos.json"), lambda t: safe_files.write(BANKS_OPEN_FINANCE.file, t, 0o600), settings.log)


def stalled_banks(d):
    """O banco que parou de mandar o extrato até a pessoa fazer algo, ou que vai parar (vence), como um aviso com erro (a tela e o CronologIA)."""
    if d["ajustes"].get("openfinance") is not True:
        return []
    return [{"id": "banco-" + k, "assunto": "", "data": "", "recebido_em": "", "arquivo": "", "estado": "erro", "erro": sentence, "origem": "banco",
             "de": src, "endereco": "", **({"vence": True} if soon else {})} for rows, soon in ((BANKS_OPEN_FINANCE.idle(), False), (BANKS_OPEN_FINANCE.expiring(), True)) for k, src, sentence in rows]


def bank_statement_arrived(bank, account, rows):
    """As linhas novas de uma conta. Devolve os ids que ficaram resolvidos: já lançadas, pagamento da própria fatura ou postas na fila. A
    compra que também espera a conferência pelo aviso do celular fica para a próxima, quando já tiver sido lançada ou ignorada."""
    items = [dict(x, pessoa=account["dono"]) for x in bank_statement.to_check({"cartao": account["cartao"], "banco": bank, "itens": sorted(rows, key=lambda x: x["data"])})]
    is_ready = {x["id_banco"] for x in items if x.get("pagamento_fatura")}
    with store.LOCK:
        d, changed = store.load(), False
        bank = prompts.seen_bank({"banco": bank}, d)  # como está nos Bancos daqui, se já está
        accounts = {c["id"] for c in (email_bills._bank_by_name(d, bank) or {}).get("contas") or []}
        for x in items:
            x["banco"] = bank
            l = None if x["id_banco"] in is_ready else email_bills.already_posted(d["lancamentos"], x, accounts)
            if l:
                is_ready.add(x["id_banco"])
                for y in l.get("_partes") or [l]:  # A compra separada por categoria é uma linha só no banco
                    if not y.get("id_banco"):
                        y["id_banco"], changed = x["id_banco"], True
        if changed:
            d["rev"] = d["rev"] + 1
            store.save(d, version=False)
    with bill_emails._emails_lock:
        e = bill_emails.read_emails()
        is_waiting = [x for it in e["itens"] if it.get("origem") == "celular" and it["estado"] == "conferir" for x in it["resultado"]["lancamentos"]]
        enter_all = []
        for x in items:
            is_equal = None if x["id_banco"] in is_ready or not x["cartao"] else next((y for y in is_waiting if email_bills.same_row(y, x)), None)
            if is_equal:
                is_waiting.remove(is_equal)
            elif x["id_banco"] not in is_ready:
                enter_all.append(x)
        it = next((y for y in e["itens"] if y.get("origem") == "banco" and y.get("conta_banco") == account["id"] and y["estado"] == "conferir"), None)
        enter_all = enter_all[:card_purchases.PURCHASES_MAX - len(it["resultado"]["lancamentos"] if it else ())]
        if enter_all:
            if it:
                e["itens"].remove(it)
            else:
                it = {"id": secrets.token_hex(6), "origem": "banco", "conta_banco": account["id"], "chave": "", "de": bank, "arquivo": "", "estado": "conferir",
                      "erro": "", "resultado": {"lancamentos": [], "investimentos": []}}
            it.update(data=settings.now_iso(), recebido_em=settings.now_iso(), assunto=account["nome"] + (f" final {account['final']}" if account["final"] else ""))
            it["resultado"]["lancamentos"] += enter_all
            e["itens"].insert(0, it)
            for stale in e["itens"][bill_emails.EMAILS_MAX:]:
                bill_emails._email_delete_pdf(stale["id"])
            e["itens"] = e["itens"][:bill_emails.EMAILS_MAX]
            bill_emails._write_emails(e)
    return is_ready | {x["id_banco"] for x in enter_all}


def banks_fetch():
    n = BANKS_OPEN_FINANCE.fetch(bank_statement_arrived)
    if n:
        settings.log(f"Open Finance: {n} {'lançamento novo' if n == 1 else 'lançamentos novos'} no extrato")
    return n


def banks_without_error():
    try:
        banks_fetch()
    except Exception as e:  # noqa: BLE001
        settings.log("Open Finance:", e)


def banks_change(c):
    """O cartão das Configurações: guarda a mudança e, com banco novo, conta ligada ou o Atualizar agora, já busca o extrato."""
    if c.get("atualizar") is not True:
        BANKS_OPEN_FINANCE.do_change(c)
    if store.load()["ajustes"].get("openfinance") is True and (c.get("atualizar") is True or c.get("item") or c.get("segredo") or c.get("on") is True):
        banks_fetch()
    return bill_emails.emails_state()
