"""Exportar: as planilhas, o .zip e os backups da pasta share."""
import csv
import io
import json
import os
import re
import shutil
import threading
import zipfile
from datetime import datetime, timedelta

from shared import kept_copies
from services import calc
from data import imports, store
import settings

# ---------------------------------------------------------------- exportar

def csv_rows(d):
    ind = d["indices"]
    fix_up = calc.fix_values(d)
    banks = {b.get("id"): b.get("nome", "") for b in d["bancos"]}
    hdr = ["Nome", "Banco", "Tipo", "De quem", "Rendimento", "Indexador", "Taxa (%)",
           "Valor informado", "Data do valor", "Valor estimado hoje", "Rende por mês",
           "Liquidez", "Vencimento", "Observação"]
    rows = [hdr]
    for inv in d["investimentos"]:
        v = calc.today_value(inv, ind, fix_up)
        r = calc.annual_rate(inv, ind)
        rows.append([
            inv.get("nome", ""), banks.get(inv.get("banco"), ""), calc.KINDS.get(inv.get("tipo"), ""),
            calc.owner(inv), calc.rate_label(inv), calc.INDEXERS.get(inv.get("indexador"), ""),
            calc.fmt_num(calc.num(inv.get("taxa")), 2), calc.fmt_num(calc.num(inv.get("valor"))),
            inv.get("data_valor") or "", calc.fmt_num(v), calc.fmt_num(calc.yields_month(v, r)),
            "Diária" if inv.get("liquidez") == "diaria" else "No vencimento",
            inv.get("vencimento") or "", inv.get("obs", ""),
        ])
    return rows


def generate_csv(d):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    for l in csv_rows(d):
        w.writerow(l)
    return ("﻿" + buf.getvalue()).encode("utf-8")


def generate_entries_csv(d):
    cats = {c.get("id"): c.get("nome", "") for c in d["categorias"]}
    accounts = calc.accounts_map(d)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["Data", "Data no caixa", "Tipo", "Descrição", "Categoria", "Conta", "Cartão", "Valor",
                "Situação", "Parcela", "Fixo", "Observação"])
    contributions = {r.get("id") for r in d["recorrencias"] if r.get("aporte")}
    for l in sorted(d["lancamentos"], key=lambda x: str(x.get("data") or "")):
        if l.get("pulado"):
            continue
        rec, est = l.get("tipo") == "receita", calc.reversal(l)
        contribution = l.get("aporte") or l.get("recorrencia") in contributions
        dc = calc.cash_date(l, accounts, d)
        w.writerow([l.get("data") or "", dc.isoformat() if dc else "", "Estorno" if est else "Recebimento" if rec else "Aporte" if contribution else "Despesa",
                    l.get("descricao", ""), cats.get(l.get("categoria"), "Ajuste de saldo" if l.get("ajuste") else ""),
                    calc.account_name(accounts.get(l.get("conta"))), "Sim" if l.get("cartao") else "",
                    calc.fmt_num(calc.num(l.get("valor"))),
                    ("Descontado" if est else "Recebido" if rec else "Pago") if l.get("pago") else ("A descontar" if est else "A receber" if rec else "A pagar"),
                    l.get("parcela") or "", "Sim" if l.get("recorrencia") else "", l.get("obs", "")])
        for x in calc.discounts_of(l):
            w.writerow([l.get("data") or "", dc.isoformat() if dc else "", "Desconto do recebimento",
                        f'{x["descricao"]} (de {l.get("descricao", "")})', cats.get(x.get("categoria"), ""),
                        calc.account_name(accounts.get(l.get("conta"))), "", calc.fmt_num(x["valor"]),
                        "Pago" if l.get("pago") else "A pagar", "", "Sim" if l.get("recorrencia") else "", ""])
    for r in d["recorrencias"]:
        n = calc.months_recurring(r)
        w.writerow([calc.recurring_when(r), "", "Recebimento fixo" if r.get("tipo") == "receita" else ("Aporte mensal" if n == 1 else "Aporte fixo") if r.get("aporte") else "Despesa fixa",
                    r.get("descricao", ""), cats.get(r.get("categoria"), ""), calc.account_name(accounts.get(r.get("conta"))),
                    "Sim" if r.get("cartao") else "", calc.fmt_num(calc.num(r.get("valor"))),
                    f"desde {r.get('inicio')}" + (f" até {r['fim']}" if r.get("fim") else ""), "",
                    {1: "Sim", 12: "Anual"}.get(n) or f"A{calc.every_months(n)[1:]}", r.get("obs", "")])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def generate_zip(d):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("gerencia.json", json.dumps(d, ensure_ascii=False, indent=1))
        z.writestr("gerencia.csv", generate_csv(d))
        z.writestr("lancamentos.csv", generate_entries_csv(d))
        for name in imports.photos_used(d):
            p = os.path.join(settings.PHOTOS, name)
            if os.path.isfile(p):
                z.write(p, f"fotos/{name}")
        z.writestr("README.txt",
                   f"Backup do GerencIA {settings.VERSION} criado em {settings.now_iso()}.\n"
                   "Para restaurar: Mais > Configurações > Dados > Importar, e escolha este .zip.\n")
    return buf.getvalue()


def file_name(ext):
    return f"gerencia-{datetime.now().strftime('%Y-%m-%d-%H%M')}.{ext}"


RE_BACKUP = re.compile(r"gerencia-[\w\-]+\.zip")
RE_OUR_BACKUP = re.compile(r"gerencia-\d{4}-\d{2}-\d{2}-\d{4}\.zip")  # o nome que o app dá (o que a pessoa renomeou não sai)
DOING_BACKUP = threading.Lock()  # um de cada vez


def list_backups():
    if not os.path.isdir(settings.SHARE_DIR):
        return []
    exit_ = []
    for name in os.listdir(settings.SHARE_DIR):
        full_path = os.path.join(settings.SHARE_DIR, name)
        if RE_BACKUP.fullmatch(name) and os.path.isfile(full_path):
            st = os.stat(full_path)
            exit_.append({"nome": name, "tamanho": st.st_size, "quando": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")})
    return sorted(exit_, key=lambda b: (b["quando"], b["nome"]), reverse=True)


def prune_backups(made=""):
    """Ficam os mais novos do app, quantos a casa escolheu, contando o que acabou de ser feito (made); sai também o que uma queda de luz deixou pela metade."""
    ours = []
    for name in os.listdir(settings.SHARE_DIR):
        full_path = os.path.join(settings.SHARE_DIR, name)
        if RE_OUR_BACKUP.fullmatch(name):
            ours.append((os.path.getmtime(full_path), name))
        elif RE_OUR_BACKUP.fullmatch(name.removesuffix(".tmp")):
            os.remove(full_path)
    keep = kept_copies.how_many(store.load()["ajustes"], "backup_guardar", settings.SHARE_DIR)
    for stale in kept_copies.surplus([name for _, name in sorted(ours, reverse=True)], keep, made=made):
        os.remove(os.path.join(settings.SHARE_DIR, stale))


def share_ok():
    """A pasta share existe (ou dá para criar) e deixa gravar."""
    try:
        os.makedirs(settings.SHARE_DIR, exist_ok=True)
    except OSError:
        return False
    return os.access(settings.SHARE_DIR, os.W_OK)


def missing_backup(now=None):
    """Criar backup sozinho: a pasta share deixa gravar e não tem nenhum backup dos últimos dias que a casa escolheu. Um com a data no futuro (o relógio
    estava errado) não conta."""
    now, lasts = now or datetime.now(), timedelta(days=kept_copies.days(store.load()["ajustes"]))
    return share_ok() and not any(abs(now - datetime.fromisoformat(b["quando"])) < lasts for b in list_backups())


def without_space():
    """Menos espaço livre na pasta share do que a casa quer deixar. O Criar backup sozinho nunca enche o disco (o do
    botão continua valendo). Sem como perguntar, vale como tem espaço."""
    try:
        return shutil.disk_usage(settings.SHARE_DIR).free < kept_copies.spare(store.load()["ajustes"])
    except OSError:
        return False


def screen_backups():
    """O que o cartão Backup na pasta share mostra: a lista, se a pasta deixa gravar e, só quando falta espaço, o sem_espaco."""
    return {"disponivel": share_ok(), "backups": list_backups(), **({"sem_espaco": True} if without_space() else {})}


def restore_backup(name):
    if not RE_BACKUP.fullmatch(name or "") or not os.path.isfile(os.path.join(settings.SHARE_DIR, name)):
        raise ValueError("Esse backup não existe mais.")
    with open(os.path.join(settings.SHARE_DIR, name), "rb") as f:
        return imports.do_import(f.read(), name)
