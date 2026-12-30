"""Um Google de mentira para os testes da conta do Google: o login (o token, com o PKCE conferido), o Drive (criar, achar pela marca, trocar o
conteúdo, a lixeira) e as Planilhas (o batchUpdate que faz tudo ou não faz nada, como o de verdade). E o Gmail (procurar e ler, com a permissão
dele). E quais agendas e listas do Google Tasks a conta tem. Nenhum token, conta ou e-mail de verdade: tudo inventado. E uma casa inventada
(sample_home), com as respostas das ferramentas de cada app."""
import base64
import copy
import hashlib
import json
import os
import re
import time
import urllib.parse
from datetime import date, datetime, timedelta
from unittest import mock

from shared.text import fold_keep_spaces
from tests.base import FakeApp, FakeServer, says_who_manages, temp_folder, remove
from tests.test_gov import msg

CID = "123456789012-abcdefghijklmnopqrstuvwxyz012345.apps.googleusercontent.com"
SECRET = "GOCSPX-segredo_de_teste_inventado"
EMAIL = "ana.inventada@exemplo.com"
SCOPES = "openid https://www.googleapis.com/auth/drive.file https://www.googleapis.com/auth/userinfo.email"  # como o Google responde
READ_GMAIL = "https://www.googleapis.com/auth/gmail.readonly"
GMAIL = "/gmail/v1/users/me/messages"
CALENDAR = ("https://www.googleapis.com/auth/calendar.calendarlist.readonly", "https://www.googleapis.com/auth/calendar.events")
READ_TASKS = "https://www.googleapis.com/auth/tasks"
SPREADSHEET, DOCUMENT = "application/vnd.google-apps.spreadsheet", "application/vnd.google-apps.document"
DISABLED_ONE = {"error": {"code": 403, "status": "PERMISSION_DENIED", "message": "Google Sheets API has not been used in project 123 before or it is disabled.",
                       "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "SERVICE_DISABLED"}]}}


def error(code, ratio="", message="erro inventado", status=""):
    """Um erro do Drive, como o Google manda: o motivo em errors[].reason."""
    return code, {"error": {"code": code, "message": message, "status": status, "errors": [{"reason": ratio, "message": message}]}}


class Refusal(Exception):
    """O batchUpdate recusado: nada do pedido vale."""


class Spreadsheet:
    def __init__(self):
        self.locale, self.timezone = "en_US", "Etc/GMT"
        # como a que o Drive cria: uma aba vazia, a de número 0
        self.tabs = {0: {"title": "Página1", "rowCount": 1000, "columnCount": 26, "frozenRowCount": 0, "celulas": {}, "larguras": {}}}
        self.order = [0]

    def properties(self):
        out = []
        for i, s in enumerate(self.order):
            a = self.tabs[s]
            p = {"title": a["title"], "index": i, "gridProperties": {"rowCount": a["rowCount"], "columnCount": a["columnCount"]}}
            out.append({"properties": p if s == 0 else dict(p, sheetId=s)})  # o Google não manda o que vale zero
        return {"sheets": out}

    def apply(self, requests):
        new_one = copy.deepcopy(self)
        for p in requests:
            (name, body), = p.items()
            getattr(new_one, "_" + name)(body)
        self.__dict__ = new_one.__dict__

    def _aba(self, sid):
        if sid not in self.tabs:
            raise Refusal(f"No grid with id: {sid}")
        return self.tabs[sid]

    def _updateSpreadsheetProperties(self, c):
        self.locale = c["properties"].get("locale", self.locale)
        self.timezone = c["properties"].get("timeZone", self.timezone)

    def _addSheet(self, c):
        p = c["properties"]
        if p["sheetId"] in self.tabs or p["title"].lower() in [a["title"].lower() for a in self.tabs.values()]:
            raise Refusal(f"A sheet with the name \"{p['title']}\" already exists")
        g = p["gridProperties"]
        if g["frozenRowCount"] >= g["rowCount"]:
            raise Refusal("You can't freeze all visible rows on a sheet.")
        self.tabs[p["sheetId"]] = dict(g, title=p["title"], celulas={}, larguras={})
        self.order.insert(p["index"], p["sheetId"])

    def _deleteSheet(self, c):
        self._aba(c["sheetId"])
        if len(self.tabs) == 1:
            raise Refusal("You can't remove all the sheets in a document.")
        self.tabs.pop(c["sheetId"])
        self.order.remove(c["sheetId"])

    def _updateSheetProperties(self, c):
        a = self._aba(c["properties"]["sheetId"])
        assert c["fields"] == "gridProperties(rowCount,columnCount,frozenRowCount)", c["fields"]
        a.update(c["properties"]["gridProperties"])

    def _updateDimensionProperties(self, c):
        r = c["range"]
        self._aba(r["sheetId"])["larguras"][r["startIndex"]] = c["properties"]["pixelSize"]

    def _updateCells(self, c):
        place = c.get("range") or c["start"]
        a = self._aba(place["sheetId"])
        if "range" in c:  # sem linhas: limpa o pedaço
            assert "rows" not in c and c["fields"] == "userEnteredValue"
            if not place["startRowIndex"] < place["endRowIndex"] <= a["rowCount"]:
                raise Refusal("Range exceeds grid limits.")
            for k in [k for k in a["celulas"] if place["startRowIndex"] <= k[0] < place["endRowIndex"] and place["startColumnIndex"] <= k[1] < place["endColumnIndex"]]:
                a["celulas"][k].pop("valor", None)
            return
        for i, row in enumerate(c["rows"]):
            for j, v in enumerate(row["values"]):
                k = (place["rowIndex"] + i, place["columnIndex"] + j)
                if k[0] >= a["rowCount"] or k[1] >= a["columnCount"]:
                    raise Refusal("Attempting to write column or row beyond the grid.")
                cel = a["celulas"].setdefault(k, {})
                cel.pop("valor", None)
                uv = v.get("userEnteredValue") or {}
                if uv:
                    (kind, value), = uv.items()
                    assert kind in ("stringValue", "numberValue"), f"uma fórmula na planilha: {uv}"
                    assert kind != "numberValue" or isinstance(value, (int, float)) and not isinstance(value, bool)
                    cel["valor"] = value
                if "bold" in c["fields"]:
                    cel["negrito"] = ((v.get("userEnteredFormat") or {}).get("textFormat") or {}).get("bold") is True

    def _repeatCell(self, c):
        r = c["range"]
        a = self._aba(r["sheetId"])
        for i in range(r["startRowIndex"], a["rowCount"]):
            a["celulas"].setdefault((i, r["startColumnIndex"]), {})["formato"] = c["cell"]["userEnteredFormat"]["numberFormat"]["pattern"]

    def view(self, title):
        """As linhas da aba com esse nome, como a pessoa vê: a data em dd/mm/aaaa, a hora em hh:mm, o dinheiro em R$ e o vazio em ""."""
        a = next(a for a in self.tabs.values() if a["title"] == title)
        full = [k for k, v in a["celulas"].items() if "valor" in v]
        rows = []
        for i in range(max((k[0] for k in full), default=-1) + 1):
            rows.append([self._display(a["celulas"].get((i, j)) or {}) for j in range(max((k[1] for k in full), default=-1) + 1)])
        return rows

    @staticmethod
    def _display(cel):
        v, f = cel.get("valor", ""), cel.get("formato") or ""
        if isinstance(v, str):
            return v
        if f == "dd/mm/yyyy":
            return (date(1899, 12, 30) + timedelta(days=v)).strftime("%d/%m/%Y")
        if f == "hh:mm":
            return f"{round(v * 1440) // 60:02d}:{round(v * 1440) % 60:02d}"
        if f.startswith('"R$"'):
            return "R$ " + f"{v:,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")
        return v

    def title_list(self):
        return [self.tabs[s]["title"] for s in self.order]


class FakeGoogle(FakeServer):
    def __init__(self):
        super().__init__()
        self.files = {}       # id -> {name, mimeType, marca, trashed, html ou planilha}
        self.errors = []          # (status, corpo) a devolver antes de atender o próximo pedido das APIs
        self.lose = 0          # quantas respostas somem depois de o Google já ter feito (a queda no meio)
        self.email, self.sub, self.scopes = EMAIL, "1001", SCOPES
        self.refresh, self.access = "rt-inventado-1", "at-inventado-1"
        self.challenge, self.swaps = "", 0
        self.secret, self.no_client = SECRET, ""  # a chave secreta que vale, e o erro de quem apagou o cliente
        # A caixa do Gmail, do e-mail mais velho para o mais novo; gmail_mark: a pessoa marca a caixa dele no consentimento
        self.box, self.attachments, self.gmail_mark, self.gmail_result = [], {}, True, False
        # As agendas e as listas de tarefas; does_not_mark: as caixas que a pessoa deixa sem marcar no consentimento
        self.calendars = [{"id": EMAIL, "summary": EMAIL, "primary": True, "accessRole": "owner"},
                        {"id": "familia@group.calendar.google.com", "summary": "familia", "summaryOverride": "Família", "accessRole": "writer"},
                        {"id": "feriados@group.v.calendar.google.com", "summary": "Feriados no Brasil", "accessRole": "reader"}]
        self.tasks = [{"id": "L1", "title": "Minhas tarefas"}, {"id": "L2", "title": "Mercado"}]
        self.does_not_mark, self.gave, self.per_page = set(), set(), 100
        owner = self

        class RouteList(dict):
            def get(self, full_path, default_value=None):
                return owner.answer
        self.route_list = RouteList()

    def enable(self, account, plan):
        """Aponta a conta e as planilhas para este Google (o endereço do consentimento continua o de verdade, mas ninguém abre)."""
        account.token_url = self.url + "/token"
        plan.sheets, plan.drive, plan.do_upload = self.url + "/v4/spreadsheets", self.url + "/drive/v3/files", self.url + "/upload/drive/v3/files"

    def consent(self, address, code="codigo-bom"):
        """A pessoa aceitou no navegador: o endereço que ela cola de volta."""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(address).query)
        assert q["code_challenge_method"] == ["S256"]
        self.challenge = q["code_challenge"][0]
        self.gmail_result = self.gmail_mark and READ_GMAIL in q["scope"][0].split()
        self.gave = {x for x in (*CALENDAR, READ_TASKS) if x in q["scope"][0].split()} - self.does_not_mark
        return q["redirect_uri"][0] + "/?" + urllib.parse.urlencode({"state": q["state"][0], "code": code, "scope": self.data()})

    def data(self):
        """As permissões que a pessoa deu."""
        return " ".join(x for x in (self.scopes, READ_GMAIL if self.gmail_result else "", *sorted(self.gave)) if x)

    def enter(self, account, more=()):
        account.complete_login(self.consent(account.login_address(more)))

    def arrives(self, mid, when, tags=("INBOX",), **k):
        """Um e-mail inventado na caixa, na hora `quando` (segundos); k: de, ar (o Authentication-Results), assunto, html, puro; arquivos: [(nome,
        tipo, bytes)], pedidos à parte, como no Gmail."""
        files = k.pop("files", ())
        m = {**msg(**k), "id": mid, "internalDate": str(int(when * 1000)), "labelIds": list(tags)}
        for i, (name, kind, datum) in enumerate(files):
            self.attachments[f"{mid}/anx{i}"] = base64.urlsafe_b64encode(datum).decode().rstrip("=")
            m["payload"]["parts"].append({"mimeType": kind, "filename": name, "body": {"attachmentId": f"anx{i}", "size": len(datum)}})
        self.box.append(m)

    def _finds(self, q):
        """A procura do Gmail, no que a missing_receipt.py usa: as palavras soltas têm de estar; entre { }, uma delas; e o período."""
        from services import missing_receipt
        ou = [re.findall(r'"[^"]+"|\S+', x) for x in re.findall(r"\{([^}]*)\}", q)]
        loose_items = re.sub(r"\{[^}]*\}", " ", q).split()
        dates = {x.split(":")[0]: time.mktime(time.strptime(x.split(":")[1], "%Y/%m/%d")) for x in loose_items if x.startswith(("after:", "before:"))}
        findings = []
        for m in reversed(self.box):
            pairs = [c["value"] for c in m["payload"]["headers"] if c["name"] in ("From", "Subject")]
            names = [p["filename"] for p in m["payload"].get("parts") or [] if p.get("filename")]
            body = " ".join(base64.urlsafe_b64decode(p["body"]["data"] + "==").decode() for p in m["payload"].get("parts") or [] if p["body"].get("data"))
            everything, when = fold_keep_spaces(" ".join([*pairs, *names, body])), int(m["internalDate"]) / 1000
            has = lambda x: any(n.lower().endswith("." + x[9:]) for n in names) if x.startswith("filename:") else bool(names) if x == "has:attachment" else x.strip('"') in everything  # noqa: E731
            if (all(has(x) for x in loose_items if not x.startswith(("-", "after:", "before:"))) and all(any(has(x) for x in g) for g in ou)
                    and dates.get("after", 0) <= when < dates.get("before", 9e12)):
                findings.append({"id": m["id"]})
        return findings

    def answer(self, h, body):
        full_path, _, search = h.path.partition("?")
        q = {k: v[0] for k, v in urllib.parse.parse_qs(search).items()}
        if full_path == "/token":
            return self._token({k: v[0] for k, v in urllib.parse.parse_qs(body.decode() if isinstance(body, bytes) else "").items()})
        if h.headers.get("Authorization") != f"Bearer {self.access}":
            return error(401, "authError", "Invalid Credentials", "UNAUTHENTICATED")
        if self.errors:
            return self.errors.pop(0)
        r = self._api(h, full_path, q, body)
        if self.lose and h.command == "POST":
            self.lose -= 1
            return 503, {"error": {"code": 503, "message": "The service is currently unavailable."}}
        return r

    def _token(self, f):
        if self.no_client or f.get("client_id") != CID or f.get("client_secret") != self.secret:
            return 401, {"error": self.no_client or "invalid_client"}
        if f.get("grant_type") == "authorization_code":
            correct = base64.urlsafe_b64encode(hashlib.sha256(f.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
            if f.get("code") != "codigo-bom" or correct != self.challenge:
                return 400, {"error": "invalid_grant"}
            who = base64.urlsafe_b64encode(json.dumps({"sub": self.sub, "email": self.email}).encode()).rstrip(b"=").decode()
            return 200, {"access_token": self.access, "expires_in": 3599, "refresh_token": self.refresh, "scope": self.data(), "id_token": f"e30.{who}.assinatura"}
        if f.get("refresh_token") == self.refresh:
            self.swaps += 1
            return 200, {"access_token": self.access, "expires_in": 3599}
        return 400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."}

    def _gmail(self, h, mid, q):
        """O Gmail de mentira: só leitura, com a permissão dele."""
        assert h.command == "GET", "do Gmail, só leitura"
        if not self.gmail_result:
            c, e = error(403, "insufficientPermissions", "Request had insufficient authentication scopes.", "PERMISSION_DENIED")
            e["error"]["details"] = [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "ACCESS_TOKEN_SCOPE_INSUFFICIENT"}]
            return c, e
        if "/attachments/" in mid:
            src, _, attachment = mid.partition("/attachments/")
            datum = self.attachments.get(f"{src}/{attachment}")
            return (200, {"size": len(datum), "data": datum}) if datum else error(404, "notFound", "Requested entity was not found.", "NOT_FOUND")
        if mid:
            assert q["format"] in ("full", "metadata")
            m = next((x for x in self.box if x["id"] == mid), None)
            if m and q["format"] == "metadata":  # Só o cabeçalho, sem o texto
                self.header_only = getattr(self, "header_only", 0) + 1
                m = {"id": mid, "payload": {"headers": [c for c in m["payload"]["headers"] if c["name"] in ("From", "Authentication-Results")]}}
            return (200, m) if m else error(404, "notFound", "Requested entity was not found.", "NOT_FOUND")
        if q["q"].startswith("subject:("):  # O Procurar lojas
            speech = lambda x: next(c["value"] for c in x["payload"]["headers"] if c["name"] == "Subject").lower()  # noqa: E731
            return 200, {"messages": [{"id": x["id"]} for x in reversed(self.box) if any(p in speech(x) for p in ("pedido", "encomenda", "entrega"))]}
        if q["q"].endswith("-category:promotions"):  # a nota de um item
            return 200, {"messages": self._finds(q["q"])[:int(q["maxResults"])]}
        m = re.fullmatch(r"from:\((.+)\) after:(\d+)", q["q"])
        src = lambda x: next(c["value"] for c in x["payload"]["headers"] if c["name"] == "From").lower()  # noqa: E731
        ids = [{"id": x["id"], "threadId": x["id"]} for x in reversed(self.box)
               if int(x["internalDate"]) / 1000 >= int(m[2]) and any(r in src(x) for r in m[1].split(" OR ")) and not {"SPAM", "TRASH"} & set(x["labelIds"])]
        i, n = int(q.get("pageToken") or 0), int(q["maxResults"])
        return 200, {**({"messages": ids[i:i + n]} if ids else {}), **({"nextPageToken": str(i + n)} if i + n < len(ids) else {}), "resultSizeEstimate": len(ids)}

    def _item_list(self, h, items, q, scope):
        """Uma página de agendas ou de listas de tarefas, com a permissão dela."""
        assert h.command == "GET", "daqui, só a lista; quem muda é a ponte do site"
        if scope not in self.gave:
            c, e = error(403, "insufficientPermissions", "Request had insufficient authentication scopes.", "PERMISSION_DENIED")
            return c, e
        i = int(q.get("pageToken") or 0)
        return 200, {"items": items[i:i + self.per_page], **({"nextPageToken": str(i + self.per_page)} if i + self.per_page < len(items) else {})}

    def _api(self, h, full_path, q, body):
        if full_path == "/calendar/v3/users/me/calendarList":
            return self._item_list(h, self.calendars, q, CALENDAR[0])
        if full_path == "/tasks/v1/users/@me/lists":
            return self._item_list(h, self.tasks, q, READ_TASKS)
        if full_path == GMAIL or full_path.startswith(GMAIL + "/"):
            return self._gmail(h, urllib.parse.unquote(full_path[len(GMAIL) + 1:]), q)
        if full_path == "/drive/v3/files" and h.command == "GET":
            m = re.fullmatch(r"appProperties has \{ key='correria' and value='([\w.:-]+)' \} and trashed=false", q["q"])
            return 200, {"files": [{"id": i} for i, a in reversed(self.files.items()) if a["marca"] == m.group(1) and not a["trashed"]][:int(q["pageSize"])]}
        if full_path == "/drive/v3/files" and h.command == "POST":
            return 200, {"id": self._create(body)}
        if full_path == "/upload/drive/v3/files" and h.command == "POST":
            assert q["uploadType"] == "multipart"
            limit = re.fullmatch(r"multipart/related; boundary=(\w+)", h.headers["Content-Type"]).group(1).encode()
            parts = [p.partition(b"\r\n\r\n")[2].removesuffix(b"\r\n") for p in body.split(b"--" + limit)[1:3]]
            return 200, {"id": self._create(json.loads(parts[0]), parts[1].decode())}
        m = re.fullmatch(r"(/upload)?/drive/v3/files/([\w-]+)", full_path)
        if m:
            a = self.files.get(m[2])
            if not a:
                return error(404, "notFound", "File not found")
            if h.command == "PATCH":
                assert m[1] and q["uploadType"] == "media" and h.headers["Content-Type"] == "text/html; charset=UTF-8"
                a["html"], a["trocas"] = body.decode(), a["trocas"] + 1
            return 200, {"id": m[2], "trashed": a["trashed"]}
        m = re.fullmatch(r"/v4/spreadsheets/([\w-]+)(:batchUpdate)?", full_path)
        if m and m[1] in self.files and "planilha" in self.files[m[1]]:
            p = self.files[m[1]]["planilha"]
            if not m[2]:
                return 200, p.properties()
            try:
                p.apply(body["requests"])
            except Refusal as e:
                return 400, {"error": {"code": 400, "message": str(e), "status": "INVALID_ARGUMENT"}}
            return 200, {"spreadsheetId": m[1]}
        return error(404, "notFound", "Requested entity was not found.")

    def _create(self, meta, html=None):
        fid = f"arquivo-inventado-{len(self.files) + 1}"
        self.files[fid] = {"name": meta["name"], "mimeType": meta["mimeType"], "marca": meta["appProperties"]["correria"], "trashed": False, "trocas": 0,
                              **({"planilha": Spreadsheet()} if meta["mimeType"] == SPREADSHEET else {"html": html})}
        return fid

    # ---- para os testes
    def find(self, name):
        """O arquivo com esse nome (o que não está na lixeira)."""
        return next(a for a in self.files.values() if a["name"] == name and not a["trashed"])

    def spreadsheet(self, name):
        return self.find(name)["planilha"]

    def requests_to(self, excerpt, method=None):
        return [p for p in self.requests if excerpt in p[1] and method in (None, p[0])]


# ---------------------------------------------------------------- a casa inventada
TODAY = date(2026, 12, 25)


def _entry(day, description, value, **k):
    return dict({"id": f"l{day}{description}", "data": day, "tipo": "gasto", "descricao": description, "valor": value, "categoria": "Mercado", "situacao": "pago",
                 "conta": "Banco Lua · Ana"}, **k)


ENTRIES = [
    _entry("2026-11-08", "Mercado Sol", 245.9), _entry("2026-11-30", "Salário", 5200, tipo="recebimento", categoria="Salário", situacao="recebido"),
    _entry("2026-12-05", "Aluguel", 1800, categoria="Casa", fixo=True), _entry("2026-12-20", "=SOMA(A1:A9)", 12.5, obs="+ um nome que parece fórmula"),
    _entry("2026-12-22", "Conta de telefone", 89.9, categoria="Casa", situacao="a pagar", data_caixa="2027-01-10", parcela="1/2"),
    _entry("2026-12-28", "Internet", 120, categoria="Casa", situacao="a pagar", fixo="ainda não lançado"),
]
INVESTMENTS = [{"id": "i1", "nome": "Reserva", "banco": "Banco Lua", "tipo": "cdb", "de_quem": "meu", "valor_hoje": 10250.33, "valor_informado": 10000, "informado_em": "2026-10-01",
                  "rendimento": "110% do CDI", "liquidez": "diária", "vencimento": "2028-01-15"},
                 {"id": "i2", "nome": "Ações da Ana", "banco": "Corretora Sol", "tipo": "acoes", "de_quem": "Carla", "valor_hoje": 900, "valor_informado": 1000, "informado_em": "2026-12-01",
                  "rendimento": "", "liquidez": "no vencimento", "codigo": "SOLA3", "quantidade": 10, "cotacao": 90, "obs": "ver com a Carla"}]
ITEMS = [{"id": "sal-1", "codigo": "SAL-001", "nome": "Sofá", "comodo": "Sala", "categoria": "Móveis", "valor": 2100, "valor_gravado": 3000, "garantia_ate": "2027-05-01", "garantia_dias": 127},
         {"id": "sal-2", "codigo": "SAL-002", "nome": "Cadeira", "comodo": "Sala", "zona": "Janela", "categoria": "Móveis", "quantidade": "4", "valor": 800, "a_venda": True, "preco_pedido": 500},
         {"id": "coz-1", "codigo": "COZ-001", "nome": "Furadeira", "comodo": "Cozinha", "categoria": "Ferramentas", "valor": 0, "emprestado_para": "Beto", "emprestado_desde": "2026-12-01"},
         {"id": "con-1", "codigo": "CON-001", "nome": "Sabão em pó", "comodo": "Consumíveis", "categoria": "Limpeza", "tipo": "consumível"}]
SHOPPING = ("Lista de compras (3 itens). Preços da última busca, de 24/12/2026.\nListas prontas: Semanal (padrão), Mensal.\n"
           "- 2 × Leite integral: em Semanal e Mensal; mais barato no Mercado Sol (Centro), R$ 5,49 (Mercado Lua R$ 6,00, Atacado (Vila) R$ 7,00), 1 L (R$ 5,49 por litro); "
           "comprado 3 vezes, a última em 20/12/2026, a cada 7 dias; deve acabar em 2 dia(s)\n"
           "- Kit: arroz e feijão: sem lista; sem preço na última busca\n"
           "- Café: em Semanal; mais barato no Mercado Lua, R$ 18,90, 500 g (R$ 37,80 por kg); comprado 1 vez, a última em 01/12/2026")
TASKS = [{"id": "t1", "lista": "Casa", "texto": "Trocar a lâmpada", "situacao": "pendente", "prazo": "2026-12-26 09:30", "comodos": ["Sala", "Cozinha"], "repete": "toda semana", "pontos": 5},
           {"id": "t2", "lista": "Casa", "texto": "Ligar para o encanador", "situacao": "pendente", "prazo": "2026-12-20", "atrasada": True, "notas": "Telefone: (11) 5555-0000"},
           {"id": "t3", "lista": "Mercado", "texto": "@fazer a lista", "situacao": "pendente"}]
TASK_LISTS = [{"id": "casa", "nome": "Casa", "pendentes": 2}, {"id": "mercado", "nome": "Mercado", "pendentes": 1}, {"id": "velha", "nome": "Velha", "pendentes": 9, "oculta": True, "indisponivel": True}]
EVENTS = [{"id": "e1", "titulo": "Dentista", "data": "2026-12-26", "de": "Beto", "inicio": "15:00", "fim": "16:00", "calendario": "Pessoal", "local": "Rua do Sol, 10"},
           {"id": "e2", "titulo": "Viagem", "data": "2026-12-28", "de": "casa", "dia_todo": True, "ate": "2027-01-02", "calendario": "Casa", "notas": "IMEI do celular: 356938035643809"},
           {"id": "e3", "titulo": "Vitamina", "data": "2026-12-25", "de": "Ana", "inicio": "08:00", "fim": "08:05", "calendario": "Ana", "modelo": "Remédio"},
           {"id": "e4", "titulo": "Conta de luz", "data": "2026-12-27", "de": "casa", "dia_todo": True, "calendario": "Casa", "modelo": "Conta a pagar", "valor": 210.4},
           {"id": "e5", "titulo": "Varrer", "data": "2026-12-25", "de": "casa", "dia_todo": True, "calendario": "Casa", "modelo": "Rotina da casa", "quem": "Davi"}]
BLOCKS = [{"id": "b1", "nome": "Mercado", "folhas": 2}, {"id": "b2", "nome": "Receitas da Carla <3", "folhas": 1}, {"id": "b3", "nome": "Antigo", "folhas": 1, "arquivado": True}]
SHEETS = {"b1": ["Compras do mês\n☐ leite\n☑ **pão**\nVer [a receita](https://exemplo.com/a?x=1&y=2)", "Anotações\nO preço é < 10 & > 5\nTelefone do João: 3333-4444"],
          "b2": ["Bolo\n{azul:Farinha} e ++ovos++"], "b3": ["Velho\nnada"]}


def _item_list(all_items, args, field, did_find="encontrados", maximum=1000, default_value=200):
    lim = min(int(args.get("limite") or default_value), maximum)
    return {did_find: len(all_items), "mostrando": min(lim, len(all_items)), field: all_items[:lim]}


def _read_block(a):
    b = next((x for x in BLOCKS if a.get("bloco") in (x["id"], x["nome"])), None)
    if not b:
        return 400, "Bloco não encontrado."
    fs = SHEETS[b["id"]]
    return {"id": b["id"], "nome": b["nome"], "folhas_no_bloco": len(fs), "mostrando": len(fs), "com_texto": len(fs),
            "folhas": [{"n": i + 1, "id": f"{b['id']}-f{i + 1}", "titulo": t.split("\n")[0], "texto": t} for i, t in enumerate(fs)]}


def _stores(gas_stations, app):
    """O criar e o apagar do GerencIA (as contas) e do CronologIA (os compromissos), com as respostas de verdade deles: o id no fim da
    primeira linha, e a frase de quando ele não existe mais. postos: {id: (o app, os argumentos)}."""
    def create(a):
        n = len(gas_stations) + 1
        is_equal = next((k for k, v in gas_stations.items() if v == (app, a)), "")
        pid = f"c0ffee{n}" if app == "gerencia" else f"calendar.casa|evento-{n}@exemplo.com|{a.get('data')}"
        gas_stations[pid] = (app, a)
        if app == "gerencia":
            return f"Lançado: {a['data']}, {a['descricao']}, R$ {a['valor']}, a pagar. id: {pid}" + (f"\nAtenção: já havia um lançamento igual (id {is_equal}). Se foi engano, apague um deles." if is_equal else "")
        return f"Criado: {a['data']}, dia todo: {a['titulo']}, calendário Casa. id: {pid}"

    def delete(a):
        if gas_stations.pop(a["id"], None):
            return "Apagado: o que estava lá"
        return 400, (f"Não encontrei o lançamento {a['id']}. Busque o id com gerencia_lancamentos." if app == "gerencia" else
                     f"Compromisso não encontrado: {a['id']}. Busque de novo com cronologia_agenda.")
    return create, delete


THEY_WRITE = {"lancar", "apagar_lancamento", "criar_compromisso", "apagar_compromisso"}


def sample_home(gas_stations=None):
    """app -> {ferramenta: a resposta, ou uma função(argumentos) -> a resposta ou (400, a frase)}. postos: onde fica o que os botões dos e-mails do
    governo põem."""
    gas_stations = {} if gas_stations is None else gas_stations
    post_entry, delete_entry = _stores(gas_stations, "gerencia")
    create_appointment, delete_appointment = _stores(gas_stations, "cronologia")
    return {
        "gerencia": {"lancamentos": lambda a: _item_list([x for x in ENTRIES if a["de"] <= x["data"] <= a["ate"]][::-1], a, "lancamentos"),
                     "investimentos": {"patrimonio": {}, "investimentos": INVESTMENTS}, "indicadores": {"gastos do mês": 2210.3},
                     "lancar": post_entry, "apagar_lancamento": delete_entry},
        "inventario": {"buscar_itens": lambda a: _item_list([x for x in ITEMS if a.get("comodo") in (None, x["comodo"])], a, "itens", maximum=200, default_value=50),
                       "resumo": {"comodos": [{"id": "Sala", "nome": "Sala"}, {"id": "Cozinha", "nome": "Cozinha"}], "categorias": [{"id": "Móveis", "nome": "Móveis"}]}},
        "economia": {"lista": SHOPPING},
        "resolvia": {"tarefas": lambda a: _item_list(TASKS, a, "tarefas", "encontradas", 500), "resumo": {"listas": TASK_LISTS}},
        "cronologia": {"agenda": lambda a: _item_list([x for x in EVENTS if a["de"] <= x["data"] <= a["ate"]], a, "eventos", maximum=500),
                       "calendarios": {"calendarios": [{"id": "calendar.pessoal", "nome": "Pessoal"}, {"id": "calendar.casa", "nome": "Casa"}]},
                       "criar_compromisso": create_appointment, "apagar_compromisso": delete_appointment},
        "memoria": {"resumo": {"blocos": BLOCKS}, "ler_bloco": _read_block, "ler_folha": lambda a: (400, "Folha não encontrada.")},
    }


NAMES = {"gerencia": "GerencIA", "inventario": "InventarIA", "economia": "EconomIA", "resolvia": "ResolvIA", "cronologia": "CronologIA", "memoria": "MemorIA"}


class HomeApp(FakeApp):
    """Um app da casa inventada, com o contrato das ferramentas e as respostas dele."""

    def __init__(self, app, responses):
        item_list = [{"nome": n, "titulo": n, "descricao": n, "entrada": {"type": "object", "properties": {}}, "grava": n in THEY_WRITE, "apaga": n.startswith("apagar_")} for n in responses]
        super().__init__(NAMES[app], tools=item_list)

        def route(h, c):
            if h.command == "GET":
                return 200, {"instrucoes": "", "ferramentas": item_list}
            r = responses[c["nome"]]
            r = r(c["argumentos"]) if callable(r) else r
            return (400, {"erro": r[1]}) if isinstance(r, tuple) else (200, {"texto": r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)})
        self.route_list["/api/integracao/ferramentas"] = route


class FakeSite:
    """A ponte do site: guarda o que o CorrerIA leva. base: "" é o Home Assistant de verdade (não tem este endereço); recusa: o acesso que o Google
    não aceita mais; caiu: não responde."""

    def __init__(self, base=""):
        self.base, self.carried_items, self.refusal, self.fell, self.errors = base, [], "", False, {}

    def __call__(self, accounts):
        if self.fell:
            raise OSError("fora do ar")
        if not self.base:
            return None
        if accounts is not None:
            self.carried_items.append(accounts)
        now = self.carried_items[-1] if self.carried_items else {}
        items = [dict(conta=c, tipo=i["tipo"], la=i["la"], id="x", lida=True, em=0, erro=self.errors.get(i["la"], "")) for c, d in now.items() for i in d["itens"]]
        return {"base": self.base, "pede": [c for c, d in now.items() if d["acesso"] in ("", self.refusal)], "itens": items}


APPLICATION = "00000000-1111-2222-3333-444444444444"
OUTLOOK_CALENDARS = [{"id": "AAMkT", "name": "Trabalho", "canEdit": True}, {"id": "AAMkF", "name": "Feriados", "canEdit": False}, {"id": "AAMkC/1=", "name": "Calendário", "canEdit": True, "isDefaultCalendar": True}]


class FakeMicrosoft(FakeServer):
    """O login pelo código e a lista de agendas da Microsoft. personal_only: o registro que recusa o /common; aceitou: a pessoa já aceitou; recusa: o
    que o token responde no lugar, (o código HTTP, o error, a descrição)."""

    def __init__(self):
        super().__init__()
        self.n, self.personal_only, self.did_accept, self.refusal, self.refuse_code = 0, False, False, None, None
        self.refresh, self.access, self.scope, self.email, self.sub = "refresh-ms-0", "", "openid email https://graph.microsoft.com/Calendars.ReadWrite", "ana.inventada@exemplo.com", "ana"
        self.calendars, self.per_page, self.errors, self.page = OUTLOOK_CALENDARS, 2, [], "https://microsoft.com/devicelogin"
        owner = self

        class RouteList(dict):
            def get(self, full_path, default_value=None):
                return owner.answer
        self.route_list = RouteList()

    def answer(self, h, body):
        u = urllib.parse.urlparse(h.path)
        q = dict(urllib.parse.parse_qsl(u.query)) if h.command == "GET" else dict(urllib.parse.parse_qsl(body.decode()))
        if self.errors:
            return self.errors.pop(0)
        if u.path.endswith("/me/calendars"):
            if h.headers.get("Authorization") != f"Bearer {self.access}":
                return 401, {"error": {"code": "InvalidAuthenticationToken"}}
            src = int(q.get("$skip") or 0)
            more = {"@odata.nextLink": f"{self.url}{u.path}?$skip={src + self.per_page}"} if src + self.per_page < len(self.calendars) else {}
            return 200, {"value": self.calendars[src:src + self.per_page], **more}
        _, where, _, _, which = u.path.split("/")
        no = lambda error, text: (400, {"error": error, "error_description": text})  # noqa: E731
        if q.get("client_id") != APPLICATION:
            return no("unauthorized_client", "AADSTS700016: Application not found")
        if self.personal_only and where != "consumers":
            return no("invalid_request", "AADSTS9002331: use the /consumers endpoint")
        if which == "devicecode":
            if self.refuse_code:
                return no(*self.refuse_code)
            self.n += 1
            return 200, {"device_code": f"segredo-{self.n}", "user_code": f"ABCD{self.n}EFG", "verification_uri": self.page, "expires_in": 900, "interval": 5}
        if self.refusal:
            return no(*self.refusal)
        if q["grant_type"] == "refresh_token":
            if q["refresh_token"] != self.refresh:
                return no("invalid_grant", "AADSTS700082: The refresh token has expired")
        elif q["device_code"] != f"segredo-{self.n}":
            return no("bad_verification_code", "AADSTS70018")
        elif not self.did_accept:
            return no("authorization_pending", "AADSTS70016: pending")
        self.n += 1
        self.refresh, self.access = f"refresh-ms-{self.n}", f"acesso-ms-{self.n}"
        return 200, {"token_type": "Bearer", "scope": self.scope, "expires_in": 3600, "access_token": self.access, "refresh_token": self.refresh,
                     "id_token": "x." + base64.urlsafe_b64encode(json.dumps({"email": self.email, "sub": self.sub}).encode()).decode().rstrip("=") + ".x"}


class InServer:
    """Para um teste com o servidor de verdade (S): a conta e as planilhas dele com este Google, às 15h do dia da casa inventada, com
    cada atualização feita na hora do pedido."""

    def connect_google(self, S):
        from integrations import cloud_calendars
        from integrations import gov_mailbox
        from integrations import google_account
        from integrations import microsoft_account
        from integrations import google_sheets
        says_who_manages(self, S)  # A conta da casa é de quem administra (a Ana)
        self.g, self.ms = FakeGoogle(), FakeMicrosoft()
        self.addCleanup(self.g.close)
        self.addCleanup(self.ms.close)
        self.clock = [datetime.combine(TODAY, datetime.min.time()).timestamp() + 15 * 3600]
        self.dir, now = temp_folder(self), lambda: self.clock[0]
        self.account = google_account.Account(os.path.join(self.dir, "google.json"), S.GOOGLE.lent, log=lambda *a: None, now=now, snooze=lambda s: None)
        self.plan = google_sheets.Spreadsheets(self.account, os.path.join(self.dir, "planilhas_estado.json"), S.PLAN._read, S.PLAN._write, S.PLAN.apps, log=lambda *a: None,
                                        is_enabled=S.PLAN.is_enabled, summary=S.PLAN.summary, now=now, background=lambda f: f())
        self.g.enable(self.account, self.plan)
        self.emails = gov_mailbox.Emails(self.account, os.path.join(self.dir, "emails_gov_estado.json"), S.EMAILS._read, S.EMAILS._write, S.EMAILS.ia, S.EMAILS.arrived,
                                        log=lambda *a: None, now=now, ai_calendar=S.EMAILS.ai_calendar, calendar_missing=S.EMAILS.calendar_missing,
                                        delivery_ai=S.EMAILS.delivery_ai, has_ai=S.EMAILS.has_ai)
        self.outlook = microsoft_account.Account(os.path.join(self.dir, "microsoft.json"), log=lambda *a: None, now=now, snooze=lambda s: time.sleep(0.02), login=self.ms.url)
        self.site = FakeSite()
        self.calendars = cloud_calendars.Calendars({"google": self.account, "outlook": self.outlook}, S.CALENDARS._read, S.CALENDARS._write, self.site, log=lambda *a: None, now=now)
        self.points_to(cloud_calendars)
        for where, name, new_item in ((S, "GOOGLE", self.account), (S, "PLAN", self.plan), (S, "EMAILS", self.emails), (gov_mailbox, "GMAIL", self.g.url + GMAIL),
                                 (S, "CALENDARS", self.calendars), (S, "MICROSOFT", self.outlook)):
            p = mock.patch.object(where, name, new_item)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(remove, S.SPREADSHEETS_FILE)
        self.addCleanup(remove, S.EMAILS_FILE)
        self.addCleanup(remove, S.CALENDARS_FILE)

    def points_to(self, calendars):
        """As agendas e as listas de tarefas deste Google e desta Microsoft."""
        for k, where in (("google_agenda", self.g.url + "/calendar/v3/users/me/calendarList"), ("google_tarefas", self.g.url + "/tasks/v1/users/@me/lists"),
                        ("outlook", self.ms.url + "/v1.0/me/calendars")):
            read = calendars.KINDS[k].read
            p = mock.patch.object(calendars.KINDS[k], "read", lambda account, read=read, url=where: read(account, url))
            p.start()
            self.addCleanup(p.stop)

    def the_apps(self, S, *which_ones):
        """Os seis apps da casa inventada (ou só estes), com as ferramentas que as listas leem."""
        self.gas_stations = {}
        self.home = sample_home(self.gas_stations)
        for app in which_ones or self.home:
            a = HomeApp(app, self.home[app])
            self.addCleanup(a.close)
            a.publish(S.SHARE_DIR, app)
        S.APPS.item_list(force=True)
        S.APPS._tool_def.clear()
        self.addCleanup(S.APPS._tool_def.clear)
