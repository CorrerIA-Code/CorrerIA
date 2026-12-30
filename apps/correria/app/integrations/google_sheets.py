"""As listas da casa em planilhas do Google e os textos em documentos, com a conta do Google da casa (google_account.py).

Cada lista é uma planilha, sempre a mesma: o link não muda, e dá para compartilhar uma sem mostrar as outras. As linhas vêm inteiras das
ferramentas dos apps (sheet_rows.py); se faltar alguma, nada é gravado. A gravação é um spreadsheets.batchUpdate só, que o Google faz
inteiro ou não faz; um nome que começa com = nunca vira fórmula. Só mexe nas abas dele, achadas pelo sheetId: a pessoa pode mudar o nome,
a largura e a ordem, e as abas dela ficam. O Resumo do mês (um por mês) e os blocos do MemorIA (um por bloco) viram documentos.

As escolhas ficam em /data/planilhas.json, que entra no backup; o id de cada arquivo, a última vez e o erro, em
/data/planilhas_estado.json, fora dele. Cada arquivo leva no Drive uma marca que só o CorrerIA vê (appProperties: o código desta casa e a
lista), procurada antes de criar: uma criação que caiu no meio, ou um backup trazido para outro computador, segue na mesma planilha.

A rede, o 429 e o Google fora do ar tentam de novo sozinhos, cada vez mais espaçados; o resto espera a próxima volta ou o Atualizar
agora. Um login vencido para tudo até a pessoa entrar de novo."""
import hashlib
import json
import os
import re
import secrets
import threading
import time
import unicodedata
import urllib.parse
from datetime import date, datetime, timedelta

from integrations import apps
from helpers import html_documents
from integrations import notebook
from integrations import sheet_rows as L
from integrations.google_account import GoogleError
from integrations.sheet_rows import ListError
import contextlib
from shared import api_versions

SHEETS = "https://sheets.googleapis.com/{v}/spreadsheets"
DRIVE = "https://www.googleapis.com/drive/{v}/files"
DO_UPLOAD = "https://www.googleapis.com/upload/drive/{v}/files"
SPREADSHEET, DOCUMENT = "application/vnd.google-apps.spreadsheet", "application/vnd.google-apps.document"
ADDRESS = {SPREADSHEET: "https://docs.google.com/spreadsheets/d/{}/edit", DOCUMENT: "https://docs.google.com/document/d/{}/edit"}
FORMATS = {L.DATA: {"type": "DATE", "pattern": "dd/mm/yyyy"}, L.HOUR: {"type": "TIME", "pattern": "hh:mm"},
            L.BRL: {"type": "CURRENCY", "pattern": '"R$" #,##0.00'}}
ZERO = date(1899, 12, 30)  # o dia 0 das datas do Google Planilhas
WAITS = (5, 15, 30, 60)  # os minutos até tentar de novo, a cada falha de agora
EVERY_LIMIT = 365
TIME_RE = re.compile(r"^([01]\d|2[0-3]):(00|30)$")
TIMEZONE_RE = re.compile(r"^[A-Za-z]+(?:/[A-Za-z0-9_+-]+)+$")
MAX_BLOCKS = 50
MAX_BYTES = 5_000_000  # o envio de um documento vai até 5 MB
NEW_NOTICE_F = 7 * 86400  # por quantos dias a tela diz que criou outra no lugar da apagada
OF_MEMORIA = ("resumo", "ler_bloco", "ler_folha")


def _norm(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return " ".join("".join(c for c in s if unicodedata.category(c) != "Mn").split())


# ---------------------------------------------------------------- os pedidos da planilha
def cell(v, kind):
    """O valor de uma célula. O texto vai sempre como texto (stringValue): o Google nunca lê uma fórmula nele."""
    if v is None or v == "":
        return {}
    if isinstance(v, date):
        return {"userEnteredValue": {"numberValue": (v - ZERO).days}}
    if isinstance(v, (int, float)):
        return {"userEnteredValue": {"numberValue": v / 1440 if kind == L.HOUR else v}}
    return {"userEnteredValue": {"stringValue": v}}


def _free(title, used_items):
    """Um nome de aba que ninguém usa: se a pessoa já tem uma «Tarefas» dela, a daqui fica «Tarefas (CorrerIA)»."""
    name, n = title, 1
    while name.lower() in used_items:  # para o Google, «tarefas» e «Tarefas» são o mesmo nome
        name, n = f"{title} (CorrerIA{'' if n == 1 else f' {n}'})", n + 1
    used_items.add(name.lower())
    return name


def build(tabs, sheets, timezone=""):
    """Os pedidos do batchUpdate que deixam as abas daqui iguais às lidas. folhas: as propriedades das abas que a planilha tem agora.
    O ano mais novo fica na frente, de janeiro a dezembro; uma aba sem linhas só é criada se for a de sempre (a do mês de hoje)."""
    there_are = {p.get("sheetId"): p for p in sheets}
    order = [p.get("sheetId") for p in sorted(sheets, key=lambda p: p.get("index") or 0)]
    used_items = {str(p.get("title") or "").lower() for p in sheets}
    new_one = order == [0]  # a planilha recém-criada, só com a aba vazia que o Google põe
    out = []
    if new_one:
        out.append({"updateSpreadsheetProperties": {"properties": {"locale": "pt_BR", **({"timeZone": timezone} if timezone else {})},
                                                    "fields": "locale,timeZone" if timezone else "locale"}})
    before, gap = None, []
    for a in sorted(tabs, key=lambda a: (-(a.id // 100), a.id)):
        n, cols = len(a.rows), len(a.columns)
        if a.id in there_are:
            g = there_are[a.id].get("gridProperties") or {}
            height = max(int(g.get("rowCount") or 0), n + 1, 2)
            out.append({"updateSheetProperties": {
                "properties": {"sheetId": a.id, "gridProperties": {"rowCount": height, "columnCount": max(int(g.get("columnCount") or 0), cols), "frozenRowCount": 1}},
                "fields": "gridProperties(rowCount,columnCount,frozenRowCount)"}})
        elif n or a.always:
            where, height = order.index(before) + 1 if before is not None else 0, max(n + 1, 2)
            order.insert(where, a.id)
            out.append({"addSheet": {"properties": {"sheetId": a.id, "title": _free(a.title, used_items), "index": where,
                                                    "gridProperties": {"rowCount": height, "columnCount": cols, "frozenRowCount": 1}}}})
            out += [{"updateDimensionProperties": {"range": {"sheetId": a.id, "dimension": "COLUMNS", "startIndex": j, "endIndex": j + 1},
                                                   "properties": {"pixelSize": wid}, "fields": "pixelSize"}} for j, (_, _, wid) in enumerate(a.columns)]
        else:
            continue
        before = a.id
        gap.append((a, height))
    if new_one and gap:
        out.append({"deleteSheet": {"sheetId": 0}})
    for a, height in gap:
        n, cols = len(a.rows), len(a.columns)
        out.append({"updateCells": {"start": {"sheetId": a.id, "rowIndex": 0, "columnIndex": 0}, "fields": "userEnteredValue,userEnteredFormat.textFormat.bold",
                                    "rows": [{"values": [{"userEnteredValue": {"stringValue": t}, "userEnteredFormat": {"textFormat": {"bold": True}}} for t, _, _ in a.columns]}]}})
        if n:
            out.append({"updateCells": {"start": {"sheetId": a.id, "rowIndex": 1, "columnIndex": 0}, "fields": "userEnteredValue",
                                        "rows": [{"values": [cell(v, c[1]) for v, c in zip(row, a.columns)]} for row in a.rows]}})
        if height > n + 1:  # o que sobrou da vez anterior
            out.append({"updateCells": {"range": {"sheetId": a.id, "startRowIndex": n + 1, "endRowIndex": height, "startColumnIndex": 0, "endColumnIndex": cols},
                                        "fields": "userEnteredValue"}})
        out += [{"repeatCell": {"range": {"sheetId": a.id, "startRowIndex": 1, "startColumnIndex": j, "endColumnIndex": j + 1},
                                "cell": {"userEnteredFormat": {"numberFormat": FORMATS[kind]}}, "fields": "userEnteredFormat.numberFormat"}}
                for j, (_, kind, _) in enumerate(a.columns) if kind in FORMATS]
    return out


class Spreadsheets:
    def __init__(self, account, state_file, read, write, of_apps, log=print, is_enabled=None, summary=None, now=time.time, timezone="", sheets=SHEETS, drive=DRIVE,
                 do_upload=DO_UPLOAD, background=None):
        self.account, self.state_file, self.log = account, state_file, log
        self._read, self._write = read, write  # as escolhas, pelo servidor (o planilhas.json entra no backup)
        self.apps = of_apps  # uma função: o apps.Apps de agora
        self.is_enabled = is_enabled or (lambda: True)
        self.summary = summary or (lambda now: "")  # o texto do Resumo do mês, em Markdown
        self.now = now
        self.timezone = timezone if TIMEZONE_RE.match(str(timezone or "")) else ""
        self.sheets, self.drive, self.do_upload = sheets, drive, do_upload
        self.background = background or (lambda f: threading.Thread(target=f, daemon=True).start())
        self.lock, self.occasion = threading.RLock(), threading.Lock()  # vez: uma atualização por vez
        self.doing = ""  # a chave da que está sendo atualizada agora

    def _url(self, which, rest):
        return api_versions.address("google_sheets" if which == "sheets" else "google_drive", {"sheets": self.sheets, "drive": self.drive, "subir": self.do_upload}[which]) + rest

    # ---- as escolhas
    def choices(self):
        d = self._read()
        each, blocks = d.get("cada"), d.get("blocos") if isinstance(d.get("blocos"), list) else []
        return {"casa": str(d.get("casa") or ""), "listas": [x.id for x in L.ALL_LISTS if x.id in (d.get("listas") or [])], "resumo": d.get("resumo") is True,
                "blocos": [{"id": str(b["id"]), "nome": str(b.get("nome") or "Bloco")} for b in blocks if isinstance(b, dict) and b.get("id")][:MAX_BLOCKS],
                "cada": each if isinstance(each, int) and not isinstance(each, bool) and 0 <= each <= EVERY_LIMIT else 1,
                "hora": d["hora"] if TIME_RE.match(str(d.get("hora") or "")) else "06:00"}

    def _store(self, e):
        e["casa"] = e["casa"] or secrets.token_hex(4)
        self._write(e)

    def keys(self, e=None):
        e = e or self.choices()
        return e["listas"] + (["resumo"] if e["resumo"] else []) + [f"bloco:{b['id']}" for b in e["blocos"]]

    def choose(self, key, on, name=""):
        """Marca ou desmarca uma lista, o Resumo do mês ou um bloco. Marcada, a planilha já é criada; desmarcada, ela fica no Drive."""
        key = str(key or "")
        with self.lock:
            e = self.choices()
            if key in L.BY_ID:
                e["listas"] = [x.id for x in L.ALL_LISTS if (x.id in e["listas"] and x.id != key) or (on and x.id == key)]
            elif key == "resumo":
                e["resumo"] = bool(on)
            elif re.fullmatch(r"bloco:.{1,80}", key):
                bid = key[6:]
                e["blocos"] = [b for b in e["blocos"] if b["id"] != bid]
                if on:
                    if len(e["blocos"]) >= MAX_BLOCKS:
                        raise ValueError(f"Dá para escolher até {MAX_BLOCKS} blocos.")
                    e["blocos"].append({"id": bid, "nome": " ".join(str(name or "").split())[:120] or "Bloco"})
            else:
                raise ValueError("Lista desconhecida.")
            self._store(e)
        if on:
            self.ask_for([key])
        else:
            self._change_item(key, pendente=False, erro="", link=None)

    def when(self, body):
        """De quanto em quanto tempo (cada: 0 é só quando a pessoa pedir) e a hora."""
        with self.lock:
            e = self.choices()
            if "cada" in body:
                v = body["cada"]
                if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= EVERY_LIMIT:
                    raise ValueError(f"Escolha de 1 a {EVERY_LIMIT} dias.")
                e["cada"] = v
            if "hora" in body:
                if not TIME_RE.match(str(body["hora"] or "")):
                    raise ValueError("O horário vale de meia em meia hora (07:00, 07:30…).")
                e["hora"] = body["hora"]
            self._store(e)

    # ---- o estado (o id de cada arquivo, a última vez, o erro, a fila)
    def state(self):
        """O de agora. O de outra conta do Google, ou de outra casa (um backup importado), não vale: recomeça, e os arquivos são achados
        pela marca."""
        try:
            with open(self.state_file, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        account, home = self.account.who(), self.choices()["casa"]
        if not isinstance(d, dict) or d.get("conta") != account or d.get("casa") != home or not isinstance(d.get("itens"), dict):
            d = {"conta": account, "casa": home, "itens": {}}
        return d

    def _write_state(self, d):
        notebook.write_owner_only(self.state_file, json.dumps(d, ensure_ascii=False))

    def forget(self):
        """O id, a última vez e a fila (o Começar do zero). Os arquivos continuam no Drive."""
        with self.lock:
            with contextlib.suppress(OSError):
                os.remove(self.state_file)

    def _item(self, key):
        return dict(self.state()["itens"].get(key) or {})

    def _change_item(self, key, **k):
        with self.lock:
            d = self.state()
            it = d["itens"].setdefault(key, {})
            it.update(k)
            for x in [x for x, v in it.items() if v in (None, "", False)]:
                it.pop(x)
            self._write_state(d)

    # ---- a fila
    def ask_for(self, keys=None):
        """Põe na fila, sem espera (sem chaves, todas as escolhidas), e começa já."""
        chosen_list = self.keys()
        for c in chosen_list if keys is None else [c for c in keys if c in chosen_list]:
            self._change_item(c, pendente=True, pedida=True, tentar=0, vezes=0, erro="", link=None)
        if self.is_enabled() and self.account.is_connected():
            self.background(self.run_queue)

    def _next_in_queue(self):
        items, now = self.state()["itens"], self.now()
        return next((c for c in self.keys() if (items.get(c) or {}).get("pendente") and (items[c].get("tentar") or 0) <= now), "")

    def run_queue(self):
        """As que esperam, uma de cada vez. Quem chega com outra rodada no meio sai: a de agora pega o que entrou."""
        if not self.occasion.acquire(blocking=False):
            return
        try:
            while self.is_enabled() and self.account.is_connected() and (key := self._next_in_queue()):
                self._a_single(key)
        finally:
            self.occasion.release()

    def _on_the_spot(self, now):
        """Chegou a hora marcada: todas na fila. O Resumo do mês, só se o do mês passado não foi feito."""
        e = self.choices()
        if not e["cada"]:
            return
        with self.lock:
            st, today = self.state(), now.date()
            passed = f"{now:%H:%M}" >= e["hora"]
            back = _iso_day(st.get("volta"))
            if back and back <= today:
                if not passed or (today - back).days < e["cada"]:
                    return
                for c in self.keys(e):
                    it = st["itens"].setdefault(c, {})
                    if c != "resumo" or it.get("mes") != self._month(now):
                        it.update(pendente=True, tentar=0, vezes=0)
                back = today
            else:  # a primeira vez: as que a pessoa marcou já foram feitas na hora
                back = today if passed else today - timedelta(days=e["cada"])
            st["volta"] = back.isoformat()
            self._write_state(st)

    def iteration(self):
        """De minuto em minuto, pelo laço do servidor."""
        if self.is_enabled() and self.account.is_connected() and self.keys():
            self._on_the_spot(datetime.fromtimestamp(self.now()))
            self.run_queue()

    def next_one(self, e, st):
        """Quando é a próxima volta (AAAA-MM-DDTHH:MM), ou vazio com o Só quando eu pedir."""
        if not e["cada"]:
            return ""
        now = datetime.fromtimestamp(self.now())
        today, back, each = now.date(), _iso_day(st.get("volta")), timedelta(days=e["cada"])
        day = max(back + each, today) if back else today + each if f"{now:%H:%M}" >= e["hora"] else today
        return f"{day.isoformat()}T{e['hora']}"

    # ---- uma atualização
    def _a_single(self, key):
        """Atualiza uma, e guarda como foi. Devolve o erro, ou None."""
        self.doing = key
        try:
            r = self._make(key)
        except (GoogleError, ListError) as e:
            self._failed(key, e)
            return e
        except Exception as e:  # noqa: BLE001 (um jeito que ninguém previu: conta no registro e tenta de novo mais tarde)
            self.log(f"Conta do Google: {self.name(key)}: {type(e).__name__}: {e}")
            error = ListError("Não consegui atualizar agora.", after=True)
            self._failed(key, error)
            return error
        finally:
            self.doing = ""
        self._change_item(key, em=int(self.now()), pendente=False, pedida=False, tentar=0, vezes=0, erro="", link=None, **r)
        self.log(f"Conta do Google: {self.name(key)} em dia.")
        return None

    @staticmethod
    def _sentence(key, e):
        """O erro na linha da lista, com o próximo passo de quem não tenta de novo sozinho."""
        this_one = "o bloco" if key.startswith("bloco:") else "a lista" if key in L.BY_ID else "o Resumo do mês"
        return f"{e} {(getattr(e, 'step', '') or '').format(isto=this_one)}".strip()

    def _failed(self, key, e):
        self.log(f"Conta do Google: {self.name(key)}: {e}")
        if getattr(e, "login", False):
            return  # fica na fila: quando a pessoa entrar de novo, ela vai
        times = (self._item(key).get("vezes") or 0) + 1 if e.after else 0
        self._change_item(key, erro=self._sentence(key, e), link=list(getattr(e, "link", None) or []) or None, pendente=e.after, vezes=times,
                         tentar=self.now() + 60 * WAITS[min(times, len(WAITS)) - 1] if e.after else 0)

    def _month(self, now):
        a, m = notebook.last_month(now)
        return f"{a}-{m:02d}"

    def name(self, key, e=None):
        """O nome para a pessoa: Lançamentos, Resumo do mês, Mercado (o do bloco)."""
        if key in L.BY_ID:
            return L.BY_ID[key].name
        return next((b["nome"] for b in (e or self.choices())["blocos"] if f"bloco:{b['id']}" == key), "Bloco") if key.startswith("bloco:") else "Resumo do mês"

    def _use(self, app):
        """Como chamar uma ferramenta de um app: a resposta inteira, e a frase certa quando ele não responde."""
        ap = next((a for a in self.apps().item_list() if a["app"] == app), None)
        name = next(n for a, n, _ in apps.FAMILY if a == app)
        if not ap:
            raise ListError(f"O {name} não está ligado ao CorrerIA. No {name}, ligue em Mais › Configurações › Integrações › CorrerIA.")

        def use(tool, args):
            try:
                return self.apps().use(ap, tool, args, None, "CorrerIA", maximum=None)
            except apps.ToolError as e:
                raise ListError(f"O {name} recusou: {str(e).rstrip('. ')}.", step=L.AGAIN) from e
            except apps.AppError as e:
                raise ListError(f"O {name} não respondeu agora.", after=True) from e
        return use

    def _make(self, key):
        now = datetime.fromtimestamp(self.now())
        if key in L.BY_ID:
            item_list = L.BY_ID[key]
            tabs = item_list.read(self._use(item_list.app), now.date())
            r = self._spreadsheet(key, item_list.file, tabs)
            today = now.year * 100 + now.month
            return dict(r, linhas=sum(len(a.rows) for a in tabs), gid=today if any(a.id == today for a in tabs) else tabs[0].id)
        if key == "resumo":
            month = self._month(now)
            name = f"Casa — Resumo de {notebook.month_title(*notebook.last_month(now)).split(' — ')[1]}"
            return dict(self._document(key, f"resumo-{month}", name, html_documents.md_html(name, self.summary(now)), new_item=self._item(key).get("mes") != month), mes=month)
        name, sheets = html_documents.read_blocks(self._use("memoria"), key[6:])
        name = html_documents.without_brands(name)
        with self.lock:  # o bloco mudou de nome no MemorIA: a tela mostra o de agora
            e = self.choices()
            if any(f"bloco:{b['id']}" == key and b["nome"] != name for b in e["blocos"]):
                e["blocos"] = [dict(b, nome=name) if f"bloco:{b['id']}" == key else b for b in e["blocos"]]
                self._store(e)
        name = L.strip_numbers(name).strip()
        return self._document(key, key, f"Casa — {name}", html_documents.html_block(name, sheets))

    # ---- no Google
    def _file_of(self, key, brand, create, new_item=False):
        """(o id do arquivo no Drive, se foi criado agora). O de sempre, se ele está lá; o que tem a marca, de uma criação que caiu no meio
        ou de antes de um backup; ou um novo."""
        fid = "" if new_item else self._item(key).get("id")
        if fid:
            try:
                if not self.account.ask_for("GET", self._url("drive", f"/{fid}?fields=id,trashed")).get("trashed"):
                    return fid, False
            except GoogleError as e:
                if e.code != 404:
                    raise
        brand = re.sub(r"[^A-Za-z0-9_.:-]", "-", f"{self.choices()['casa']}.{brand}")[:100]
        q = {"q": f"appProperties has {{ key='correria' and value='{brand}' }} and trashed=false", "orderBy": "modifiedTime desc", "pageSize": 1, "fields": "files(id)"}
        r = self.account.ask_for("GET", self._url("drive", f"?{urllib.parse.urlencode(q)}"))
        found = next((f["id"] for f in r.get("files") or [] if isinstance(f, dict) and f.get("id")), "")
        if found:
            return found, False
        new_item_id = str(create({"correria": brand}).get("id") or "")
        if not new_item_id:
            raise GoogleError("O Google não respondeu direito agora.", after=True)
        return new_item_id, True

    def _store_id(self, key, fid, created):
        """O id já fica guardado: se a gravação cair agora, a próxima continua nele. No lugar de um apagado, a tela diz que é outro."""
        before = self._item(key).get("id")
        self._change_item(key, id=fid, **({"nova": int(self.now())} if created and before else {}))

    def _spreadsheet(self, key, name, tabs):
        fid, created = self._file_of(key, key, lambda brand: self.account.ask_for("POST", self._url("drive", "?fields=id"), {"name": name, "mimeType": SPREADSHEET, "appProperties": brand}))
        self._store_id(key, fid, created)
        fields = "sheets.properties(sheetId,title,index,gridProperties(rowCount,columnCount))"
        r = self.account.ask_for("GET", self._url("sheets", f"/{fid}?{urllib.parse.urlencode({'fields': fields})}"))
        sheets = [s["properties"] for s in r.get("sheets") or [] if isinstance(s, dict) and isinstance(s.get("properties"), dict)]
        for p in sheets:
            p.setdefault("sheetId", 0)  # o Google não manda o que vale zero
        self.account.ask_for("POST", self._url("sheets", f"/{fid}:batchUpdate?fields=spreadsheetId"), {"requests": build(tabs, sheets, self.timezone)})
        return {"id": fid, "tipo": "planilha"}

    def _document(self, key, brand, name, html, new_item=False):
        """Um documento, sempre o mesmo: o conteúdo inteiro é trocado, e só quando mudou ou a pessoa pediu."""
        body = html.encode("utf-8", "ignore")
        if len(body) > MAX_BYTES:
            raise ListError("O texto é grande demais para um documento do Google. O documento fica como estava.",
                            step=L.SPLIT if key.startswith("bloco:") else L.UNMARK)
        sha, it = hashlib.sha256(body).hexdigest(), self._item(key)

        def create(brand):
            limit = secrets.token_hex(16)
            meta = json.dumps({"name": name, "mimeType": DOCUMENT, "appProperties": brand}, ensure_ascii=False).encode("utf-8", "ignore")
            raw = (f"--{limit}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n".encode() + meta
                     + f"\r\n--{limit}\r\nContent-Type: text/html; charset=UTF-8\r\n\r\n".encode() + body + f"\r\n--{limit}--\r\n".encode())
            return self.account.ask_for("POST", self._url("subir", "?uploadType=multipart&fields=id"), raw=raw, kind=f"multipart/related; boundary={limit}")
        fid, created = self._file_of(key, brand, create, new_item)
        if new_item:
            self._change_item(key, id=fid)
        else:
            self._store_id(key, fid, created)
        if not created and (it.get("pedida") or it.get("sha") != sha or it.get("id") != fid):
            self.account.ask_for("PATCH", self._url("subir", f"/{fid}?uploadType=media&fields=id"), raw=body, kind="text/html; charset=UTF-8")
        return {"id": fid, "tipo": "documento", "sha": sha}

    # ---- para a tela e para as ferramentas
    @staticmethod
    def address(it):
        """O link do Google (na planilha, já na aba de agora)."""
        if not re.fullmatch(r"[A-Za-z0-9_-]{8,120}", str(it.get("id") or "")) or not it.get("em"):
            return ""
        doc = it.get("tipo") == "documento"
        return ADDRESS[DOCUMENT if doc else SPREADSHEET].format(it["id"]) + ("" if doc or not it.get("gid") else f"#gid={it['gid']}")

    def _one(self, key, items):
        it = items.get(key) or {}
        return {"em": notebook.now_iso(it["em"]) if it.get("em") else "", "abrir": self.address(it), "erro": it.get("erro") or "", "link": it.get("link") or [],
                "espera": bool(it.get("pendente")), "fazendo": self.doing == key, "nova": bool(it.get("nova")) and self.now() - it["nova"] < NEW_NOTICE_F}

    def public_item(self, every_one):
        """O que a tela vê. todas: as ferramentas de agora dos apps (cada lista só aparece com a dela), e as que já estão marcadas."""
        e, st, has = self.choices(), self.state(), {}
        for f in every_one:
            has.setdefault(f["app"]["app"], set()).add(f["nome"])
        items = st["itens"]
        return {"conta": self.account.public_item(),
                "listas": [dict(self._one(x.id, items), id=x.id, nome=x.name, app=x.app, on=x.id in e["listas"]) for x in L.ALL_LISTS
                           if x.id in e["listas"] or set(x.tools) <= has.get(x.app, set())],
                "resumo": dict(self._one("resumo", items), on=e["resumo"]),
                "blocos": [dict(self._one(f"bloco:{b['id']}", items), id=b["id"], nome=b["nome"]) for b in e["blocos"]],
                "memoria": set(OF_MEMORIA) <= has.get("memoria", set()), "cada": e["cada"], "hora": e["hora"], "proxima": self.next_one(e, st)}

    def blocks(self):
        """Os blocos do MemorIA que dão para escolher (os que não estão arquivados): [{id, nome, folhas}]."""
        v = L.object_(self._use("memoria"), "resumo", {})
        try:
            return [{"id": str(b["id"]), "nome": html_documents.without_brands(str(b.get("nome") or "Bloco")), "folhas": int(b.get("folhas") or 0)}
                    for b in v.get("blocos") or [] if isinstance(b, dict) and b.get("id") and not b.get("arquivado")]
        except (ValueError, TypeError):
            raise ListError(L.NOT_UNDERSTOOD) from None

    def text(self):
        """correria_planilhas: as escolhidas, a última vez e os links."""
        e, items = self.choices(), self.state()["itens"]
        c = self.account.public_item()

        def one(key):
            u = self._one(key, items)
            app = L.BY_ID[key].app if key in L.BY_ID else "memoria" if key.startswith("bloco:") else ""
            return {"nome": self.name(key, e), **({"app": next(n for a, n, _ in apps.FAMILY if a == app)} if app else {}),
                    "tipo": "planilha" if key in L.BY_ID else "documento", "atualizada_em": u["em"] or None, **({"link": u["abrir"]} if u["abrir"] else {}),
                    **({"erro": u["erro"]} if u["erro"] else {}), **({"na_fila": True} if u["espera"] else {})}
        each = "só quando a pessoa pedir" if not e["cada"] else f"{'todo dia' if e['cada'] == 1 else 'a cada ' + str(e['cada']) + ' dias'} às {e['hora']}"
        return json.dumps({"conectado": c["conectado"], **({"login": c["vencido"]} if c["vencido"] else {}), "atualiza": each, "arquivos": [one(k) for k in self.keys(e)]},
                          ensure_ascii=False)

    def refresh(self, which):
        """correria_atualizar_planilha: atualiza uma das escolhidas agora e devolve o link."""
        if not self.account.is_connected():
            raise ValueError(self.account.public_item()["vencido"] or "O CorrerIA não está na conta do Google. A pessoa entra em Mais › Configurações › Integrações › Conta do Google.")
        e, n = self.choices(), _norm(which)
        keys = self.keys(e)
        if not keys:
            raise ValueError("Nenhuma lista foi escolhida. A pessoa escolhe em Mais › Configurações › Integrações › Conta do Google.")
        names = {k: _norm(self.name(k, e)) for k in keys}
        # um bloco do MemorIA pode ter o nome de uma lista: vale a lista, que vem antes. A chave de dentro (compras), só sem nome igual
        found = [k for k in keys if names[k] == n][:1] or [k for k in keys if k == which] or [k for k in keys if n and n in names[k]]
        if len(found) != 1:
            raise ValueError(f"{'Escolha uma só' if found else 'Não achei essa lista'}. As escolhidas: {', '.join(self.name(k, e) for k in keys)}.")
        key = found[0]
        if not self.occasion.acquire(timeout=90):
            raise ValueError("As planilhas estão sendo atualizadas agora. Tente de novo em um minuto.")
        try:
            self._change_item(key, pedida=True)
            error = self._a_single(key)
        finally:
            self.occasion.release()
        if error:
            raise ValueError(f"{self.name(key, e)}: {self._sentence(key, error)}{' ' + error.link[1] if getattr(error, 'link', None) else ''}")
        it = self._item(key)
        how_many_of = it.get("linhas")
        return f"{self.name(key, e)}: em dia{'' if how_many_of is None else ', com 1 linha' if how_many_of == 1 else f', com {how_many_of} linhas'}. {self.address(it)}"


def _iso_day(s):
    try:
        return date.fromisoformat(str(s or ""))
    except ValueError:
        return None
