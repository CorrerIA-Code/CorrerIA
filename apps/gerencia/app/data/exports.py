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

from services import calc
from data import imports
import settings

# ---------------------------------------------------------------- exportar

def linhas_csv(d):
    ind = d["indices"]
    corrigir = calc.corrige_valores(d)
    bancos = {b.get("id"): b.get("nome", "") for b in d["bancos"]}
    cab = ["Nome", "Banco", "Tipo", "De quem", "Rendimento", "Indexador", "Taxa (%)",
           "Valor informado", "Data do valor", "Valor estimado hoje", "Rende por mês",
           "Liquidez", "Vencimento", "Observação"]
    linhas = [cab]
    for inv in d["investimentos"]:
        v = calc.valor_hoje(inv, ind, corrigir)
        r = calc.taxa_anual(inv, ind)
        linhas.append([
            inv.get("nome", ""), bancos.get(inv.get("banco"), ""), calc.TIPOS.get(inv.get("tipo"), ""),
            calc.dono(inv), calc.rotulo_taxa(inv), calc.INDEXADORES.get(inv.get("indexador"), ""),
            calc.fmt_num(calc.num(inv.get("taxa")), 2), calc.fmt_num(calc.num(inv.get("valor"))),
            inv.get("data_valor") or "", calc.fmt_num(v), calc.fmt_num(calc.rende_mes(v, r)),
            "Diária" if inv.get("liquidez") == "diaria" else "No vencimento",
            inv.get("vencimento") or "", inv.get("obs", ""),
        ])
    return linhas


def gerar_csv(d):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    for l in linhas_csv(d):
        w.writerow(l)
    return ("﻿" + buf.getvalue()).encode("utf-8")


def gerar_csv_lancamentos(d):
    cats = {c.get("id"): c.get("nome", "") for c in d["categorias"]}
    contas = calc.mapa_contas(d)
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(["Data", "Data no caixa", "Tipo", "Descrição", "Categoria", "Conta", "Cartão", "Valor",
                "Situação", "Parcela", "Fixo", "Observação"])
    aportes = {r.get("id") for r in d["recorrencias"] if r.get("aporte")}
    for l in sorted(d["lancamentos"], key=lambda x: str(x.get("data") or "")):
        if l.get("pulado"):
            continue
        rec, est = l.get("tipo") == "receita", calc.estorno(l)
        aporte = l.get("aporte") or l.get("recorrencia") in aportes
        dc = calc.data_caixa(l, contas, d)
        w.writerow([l.get("data") or "", dc.isoformat() if dc else "", "Estorno" if est else "Recebimento" if rec else "Aporte" if aporte else "Despesa",
                    l.get("descricao", ""), cats.get(l.get("categoria"), "Ajuste de saldo" if l.get("ajuste") else ""),
                    calc.nome_conta(contas.get(l.get("conta"))), "Sim" if l.get("cartao") else "",
                    calc.fmt_num(calc.num(l.get("valor"))),
                    ("Descontado" if est else "Recebido" if rec else "Pago") if l.get("pago") else ("A descontar" if est else "A receber" if rec else "A pagar"),
                    l.get("parcela") or "", "Sim" if l.get("recorrencia") else "", l.get("obs", "")])
        for x in calc.descontos_de(l):
            w.writerow([l.get("data") or "", dc.isoformat() if dc else "", "Desconto do recebimento",
                        f'{x["descricao"]} (de {l.get("descricao", "")})', cats.get(x.get("categoria"), ""),
                        calc.nome_conta(contas.get(l.get("conta"))), "", calc.fmt_num(x["valor"]),
                        "Pago" if l.get("pago") else "A pagar", "", "Sim" if l.get("recorrencia") else "", ""])
    for r in d["recorrencias"]:
        n = calc.meses_fixo(r)
        w.writerow([calc.quando_fixo(r), "", "Recebimento fixo" if r.get("tipo") == "receita" else ("Aporte mensal" if n == 1 else "Aporte fixo") if r.get("aporte") else "Despesa fixa",
                    r.get("descricao", ""), cats.get(r.get("categoria"), ""), calc.nome_conta(contas.get(r.get("conta"))),
                    "Sim" if r.get("cartao") else "", calc.fmt_num(calc.num(r.get("valor"))),
                    f"desde {r.get('inicio')}" + (f" até {r['fim']}" if r.get("fim") else ""), "",
                    {1: "Sim", 12: "Anual"}.get(n) or f"A{calc.cada_meses(n)[1:]}", r.get("obs", "")])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def gerar_zip(d):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("gerencia.json", json.dumps(d, ensure_ascii=False, indent=1))
        z.writestr("gerencia.csv", gerar_csv(d))
        z.writestr("lancamentos.csv", gerar_csv_lancamentos(d))
        for nome in imports.fotos_usadas(d):
            p = os.path.join(settings.FOTOS, nome)
            if os.path.isfile(p):
                z.write(p, f"fotos/{nome}")
        z.writestr("LEIA-ME.txt",
                   f"Backup do GerencIA {settings.VERSAO} criado em {settings.agora_iso()}.\n"
                   "Para restaurar: Mais > Configurações > Dados > Importar, e escolha este .zip.\n")
    return buf.getvalue()


def nome_arquivo(ext):
    return f"gerencia-{datetime.now().strftime('%Y-%m-%d-%H%M')}.{ext}"


RE_BACKUP = re.compile(r"gerencia-[\w\-]+\.zip")
RE_BACKUP_NOSSO = re.compile(r"gerencia-\d{4}-\d{2}-\d{2}-\d{4}\.zip")  # o nome que o app dá (o que a pessoa renomeou não sai)
MAX_BACKUPS, BACKUP_DIAS = 10, 7  # Ficam os 10 últimos, e o Criar backup sozinho faz um por semana
BACKUP_LIVRE = 2_000_000_000  # Com menos de 2 GB livres na pasta share, o sozinho espera
FAZENDO_BACKUP = threading.Lock()  # um de cada vez


def listar_backups():
    if not os.path.isdir(settings.SHARE_DIR):
        return []
    saida = []
    for nome in os.listdir(settings.SHARE_DIR):
        caminho = os.path.join(settings.SHARE_DIR, nome)
        if RE_BACKUP.fullmatch(nome) and os.path.isfile(caminho):
            st = os.stat(caminho)
            saida.append({"nome": nome, "tamanho": st.st_size, "quando": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds")})
    return sorted(saida, key=lambda b: (b["quando"], b["nome"]), reverse=True)[:MAX_BACKUPS]


def podar_backups():
    """Ficam os MAX_BACKUPS mais novos do app; sai também o que uma queda de luz deixou pela metade."""
    nossos = []
    for nome in os.listdir(settings.SHARE_DIR):
        caminho = os.path.join(settings.SHARE_DIR, nome)
        if RE_BACKUP_NOSSO.fullmatch(nome):
            nossos.append((os.path.getmtime(caminho), nome, caminho))
        elif RE_BACKUP_NOSSO.fullmatch(nome.removesuffix(".tmp")):
            os.remove(caminho)
    for _, _, caminho in sorted(nossos, reverse=True)[MAX_BACKUPS:]:
        os.remove(caminho)


def share_ok():
    """A pasta share existe (ou dá para criar) e deixa gravar."""
    try:
        os.makedirs(settings.SHARE_DIR, exist_ok=True)
    except OSError:
        return False
    return os.access(settings.SHARE_DIR, os.W_OK)


def falta_backup(agora=None):
    """Criar backup sozinho: a pasta share deixa gravar e não tem nenhum backup dos últimos 7 dias."""
    desde = (agora or datetime.now()) - timedelta(days=BACKUP_DIAS)
    return share_ok() and not any(datetime.fromisoformat(b["quando"]) > desde for b in listar_backups())


def sem_espaco():
    """Menos de 2 GB livres na pasta share. O Criar backup sozinho nunca enche o disco (o do
    botão continua valendo). Sem como perguntar, vale como tem espaço."""
    try:
        return shutil.disk_usage(settings.SHARE_DIR).free < BACKUP_LIVRE
    except OSError:
        return False


def backups_da_tela():
    """O que o cartão Backup na pasta share mostra: a lista, se a pasta deixa gravar e, só quando falta espaço, o sem_espaco."""
    return {"disponivel": share_ok(), "backups": listar_backups(), **({"sem_espaco": True} if sem_espaco() else {})}


def restaurar_backup(nome):
    if not RE_BACKUP.fullmatch(nome or "") or not os.path.isfile(os.path.join(settings.SHARE_DIR, nome)):
        raise ValueError("Esse backup não existe mais.")
    with open(os.path.join(settings.SHARE_DIR, nome), "rb") as f:
        return imports.importar(f.read(), nome)
