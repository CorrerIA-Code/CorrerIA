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
BANCOS = pluggy.Bancos(os.path.join(settings.DATA_DIR, "bancos.json"), lambda t: safe_files.gravar(BANCOS.arq, t, 0o600), settings.log)


def bancos_parados(d):
    """O banco que parou de mandar o extrato até a pessoa fazer algo, ou que vai parar (vence), como um aviso com erro (a tela e o CronologIA)."""
    if d["ajustes"].get("openfinance") is not True:
        return []
    return [{"id": "banco-" + k, "assunto": "", "data": "", "recebido_em": "", "arquivo": "", "estado": "erro", "erro": frase, "origem": "banco",
             "de": de, "endereco": "", **({"vence": True} if soon else {})} for rows, soon in ((BANCOS.parados(), False), (BANCOS.vencendo(), True)) for k, de, frase in rows]


def extrato_chegou(banco, conta, linhas):
    """As linhas novas de uma conta. Devolve os ids que ficaram resolvidos: já lançadas, pagamento da própria fatura ou postas na fila. A
    compra que também espera a conferência pelo aviso do celular fica para a próxima, quando já tiver sido lançada ou ignorada."""
    itens = [dict(x, pessoa=conta["dono"]) for x in bank_statement.para_conferir({"cartao": conta["cartao"], "banco": banco, "itens": sorted(linhas, key=lambda x: x["data"])})]
    pronto = {x["id_banco"] for x in itens if x.get("pagamento_fatura")}
    with store.TRAVA:
        d, mudou = store.ler(), False
        banco = prompts.banco_visto({"banco": banco}, d)  # como está nos Bancos daqui, se já está
        contas = {c["id"] for c in (email_bills._banco_por_nome(d, banco) or {}).get("contas") or []}
        for x in itens:
            x["banco"] = banco
            l = None if x["id_banco"] in pronto else email_bills.ja_lancado(d["lancamentos"], x, contas)
            if l:
                pronto.add(x["id_banco"])
                for y in l.get("_partes") or [l]:  # A compra separada por categoria é uma linha só no banco
                    if not y.get("id_banco"):
                        y["id_banco"], mudou = x["id_banco"], True
        if mudou:
            d["rev"] = d["rev"] + 1
            store.salvar(d, versao=False)
    with bill_emails._trava_emails:
        e = bill_emails.emails_ler()
        esperando = [x for it in e["itens"] if it.get("origem") == "celular" and it["estado"] == "conferir" for x in it["resultado"]["lancamentos"]]
        entram = []
        for x in itens:
            igual = None if x["id_banco"] in pronto or not x["cartao"] else next((y for y in esperando if email_bills.mesma_linha(y, x)), None)
            if igual:
                esperando.remove(igual)
            elif x["id_banco"] not in pronto:
                entram.append(x)
        it = next((y for y in e["itens"] if y.get("origem") == "banco" and y.get("conta_banco") == conta["id"] and y["estado"] == "conferir"), None)
        entram = entram[:card_purchases.COMPRAS_MAX - len(it["resultado"]["lancamentos"] if it else ())]
        if entram:
            if it:
                e["itens"].remove(it)
            else:
                it = {"id": secrets.token_hex(6), "origem": "banco", "conta_banco": conta["id"], "chave": "", "de": banco, "arquivo": "", "estado": "conferir",
                      "erro": "", "resultado": {"lancamentos": [], "investimentos": []}}
            it.update(data=settings.agora_iso(), recebido_em=settings.agora_iso(), assunto=conta["nome"] + (f" final {conta['final']}" if conta["final"] else ""))
            it["resultado"]["lancamentos"] += entram
            e["itens"].insert(0, it)
            for velho in e["itens"][bill_emails.EMAILS_MAX:]:
                bill_emails._email_apagar_pdf(velho["id"])
            e["itens"] = e["itens"][:bill_emails.EMAILS_MAX]
            bill_emails._emails_gravar(e)
    return pronto | {x["id_banco"] for x in entram}


def bancos_buscar():
    n = BANCOS.buscar(extrato_chegou)
    if n:
        settings.log(f"Open Finance: {n} {'lançamento novo' if n == 1 else 'lançamentos novos'} no extrato")
    return n


def bancos_sem_erro():
    try:
        bancos_buscar()
    except Exception as e:  # noqa: BLE001
        settings.log("Open Finance:", e)


def bancos_mudar(c):
    """O cartão das Configurações: guarda a mudança e, com banco novo, conta ligada ou o Atualizar agora, já busca o extrato."""
    if c.get("atualizar") is not True:
        BANCOS.mudar(c)
    if store.ler()["ajustes"].get("openfinance") is True and (c.get("atualizar") is True or c.get("item") or c.get("segredo") or c.get("on") is True):
        bancos_buscar()
    return bill_emails.emails_estado()
