"""Um Google de mentira para os testes da conta do Google: o login (o token, com o PKCE conferido), o Drive (criar, achar pela marca, trocar o
conteúdo, a lixeira) e as Planilhas (o batchUpdate que faz tudo ou não faz nada, como o de verdade). E o Gmail (procurar e ler, com a permissão
dele). E quais agendas e listas do Google Tasks a conta tem. Nenhum token, conta ou e-mail de verdade: tudo inventado. E uma casa inventada
(casa_de_exemplo), com as respostas das ferramentas de cada app."""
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

from tests.base import AppFalso, ServidorFalso, diz_quem_administra, pasta_temp, remover
from tests.test_gov import msg

CID = "123456789012-abcdefghijklmnopqrstuvwxyz012345.apps.googleusercontent.com"
SEGREDO = "GOCSPX-segredo_de_teste_inventado"
EMAIL = "ana.inventada@exemplo.com"
ESCOPOS = "openid https://www.googleapis.com/auth/drive.file https://www.googleapis.com/auth/userinfo.email"  # como o Google responde
LER_GMAIL = "https://www.googleapis.com/auth/gmail.readonly"
GMAIL = "/gmail/v1/users/me/messages"
AGENDA = ("https://www.googleapis.com/auth/calendar.calendarlist.readonly", "https://www.googleapis.com/auth/calendar.events")
LER_TAREFAS = "https://www.googleapis.com/auth/tasks"
PLANILHA, DOCUMENTO = "application/vnd.google-apps.spreadsheet", "application/vnd.google-apps.document"
DESLIGADA = {"error": {"code": 403, "status": "PERMISSION_DENIED", "message": "Google Sheets API has not been used in project 123 before or it is disabled.",
                       "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "SERVICE_DISABLED"}]}}


def erro(codigo, razao="", mensagem="erro inventado", status=""):
    """Um erro do Drive, como o Google manda: o motivo em errors[].reason."""
    return codigo, {"error": {"code": codigo, "message": mensagem, "status": status, "errors": [{"reason": razao, "message": mensagem}]}}


class Recusa(Exception):
    """O batchUpdate recusado: nada do pedido vale."""


class Planilha:
    def __init__(self):
        self.locale, self.fuso = "en_US", "Etc/GMT"
        # como a que o Drive cria: uma aba vazia, a de número 0
        self.abas = {0: {"title": "Página1", "rowCount": 1000, "columnCount": 26, "frozenRowCount": 0, "celulas": {}, "larguras": {}}}
        self.ordem = [0]

    def propriedades(self):
        out = []
        for i, s in enumerate(self.ordem):
            a = self.abas[s]
            p = {"title": a["title"], "index": i, "gridProperties": {"rowCount": a["rowCount"], "columnCount": a["columnCount"]}}
            out.append({"properties": p if s == 0 else dict(p, sheetId=s)})  # o Google não manda o que vale zero
        return {"sheets": out}

    def aplicar(self, pedidos):
        nova = copy.deepcopy(self)
        for p in pedidos:
            (nome, corpo), = p.items()
            getattr(nova, "_" + nome)(corpo)
        self.__dict__ = nova.__dict__

    def _aba(self, sid):
        if sid not in self.abas:
            raise Recusa(f"No grid with id: {sid}")
        return self.abas[sid]

    def _updateSpreadsheetProperties(self, c):
        self.locale = c["properties"].get("locale", self.locale)
        self.fuso = c["properties"].get("timeZone", self.fuso)

    def _addSheet(self, c):
        p = c["properties"]
        if p["sheetId"] in self.abas or p["title"].lower() in [a["title"].lower() for a in self.abas.values()]:
            raise Recusa(f"A sheet with the name \"{p['title']}\" already exists")
        g = p["gridProperties"]
        if g["frozenRowCount"] >= g["rowCount"]:
            raise Recusa("You can't freeze all visible rows on a sheet.")
        self.abas[p["sheetId"]] = dict(g, title=p["title"], celulas={}, larguras={})
        self.ordem.insert(p["index"], p["sheetId"])

    def _deleteSheet(self, c):
        self._aba(c["sheetId"])
        if len(self.abas) == 1:
            raise Recusa("You can't remove all the sheets in a document.")
        self.abas.pop(c["sheetId"])
        self.ordem.remove(c["sheetId"])

    def _updateSheetProperties(self, c):
        a = self._aba(c["properties"]["sheetId"])
        assert c["fields"] == "gridProperties(rowCount,columnCount,frozenRowCount)", c["fields"]
        a.update(c["properties"]["gridProperties"])

    def _updateDimensionProperties(self, c):
        r = c["range"]
        self._aba(r["sheetId"])["larguras"][r["startIndex"]] = c["properties"]["pixelSize"]

    def _updateCells(self, c):
        lugar = c.get("range") or c["start"]
        a = self._aba(lugar["sheetId"])
        if "range" in c:  # sem linhas: limpa o pedaço
            assert "rows" not in c and c["fields"] == "userEnteredValue"
            if not lugar["startRowIndex"] < lugar["endRowIndex"] <= a["rowCount"]:
                raise Recusa("Range exceeds grid limits.")
            for k in [k for k in a["celulas"] if lugar["startRowIndex"] <= k[0] < lugar["endRowIndex"] and lugar["startColumnIndex"] <= k[1] < lugar["endColumnIndex"]]:
                a["celulas"][k].pop("valor", None)
            return
        for i, linha in enumerate(c["rows"]):
            for j, v in enumerate(linha["values"]):
                k = (lugar["rowIndex"] + i, lugar["columnIndex"] + j)
                if k[0] >= a["rowCount"] or k[1] >= a["columnCount"]:
                    raise Recusa("Attempting to write column or row beyond the grid.")
                cel = a["celulas"].setdefault(k, {})
                cel.pop("valor", None)
                uv = v.get("userEnteredValue") or {}
                if uv:
                    (tipo, valor), = uv.items()
                    assert tipo in ("stringValue", "numberValue"), f"uma fórmula na planilha: {uv}"
                    assert tipo != "numberValue" or isinstance(valor, (int, float)) and not isinstance(valor, bool)
                    cel["valor"] = valor
                if "bold" in c["fields"]:
                    cel["negrito"] = ((v.get("userEnteredFormat") or {}).get("textFormat") or {}).get("bold") is True

    def _repeatCell(self, c):
        r = c["range"]
        a = self._aba(r["sheetId"])
        for i in range(r["startRowIndex"], a["rowCount"]):
            a["celulas"].setdefault((i, r["startColumnIndex"]), {})["formato"] = c["cell"]["userEnteredFormat"]["numberFormat"]["pattern"]

    def ver(self, titulo):
        """As linhas da aba com esse nome, como a pessoa vê: a data em dd/mm/aaaa, a hora em hh:mm, o dinheiro em R$ e o vazio em ""."""
        a = next(a for a in self.abas.values() if a["title"] == titulo)
        cheias = [k for k, v in a["celulas"].items() if "valor" in v]
        linhas = []
        for i in range(max((k[0] for k in cheias), default=-1) + 1):
            linhas.append([self._mostrar(a["celulas"].get((i, j)) or {}) for j in range(max((k[1] for k in cheias), default=-1) + 1)])
        return linhas

    @staticmethod
    def _mostrar(cel):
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

    def titulos(self):
        return [self.abas[s]["title"] for s in self.ordem]


class GoogleFalso(ServidorFalso):
    def __init__(self):
        super().__init__()
        self.arquivos = {}       # id -> {name, mimeType, marca, trashed, html ou planilha}
        self.erros = []          # (status, corpo) a devolver antes de atender o próximo pedido das APIs
        self.perder = 0          # quantas respostas somem depois de o Google já ter feito (a queda no meio)
        self.email, self.sub, self.escopos = EMAIL, "1001", ESCOPOS
        self.refresh, self.acesso = "rt-inventado-1", "at-inventado-1"
        self.desafio, self.trocas = "", 0
        self.segredo, self.sem_cliente = SEGREDO, ""  # a chave secreta que vale, e o erro de quem apagou o cliente
        # A caixa do Gmail, do e-mail mais velho para o mais novo; marca_gmail: a pessoa marca a caixa dele no consentimento
        self.caixa, self.anexos, self.marca_gmail, self.deu_gmail = [], {}, True, False
        # As agendas e as listas de tarefas; nao_marca: as caixas que a pessoa deixa sem marcar no consentimento
        self.agendas = [{"id": EMAIL, "summary": EMAIL, "primary": True, "accessRole": "owner"},
                        {"id": "familia@group.calendar.google.com", "summary": "familia", "summaryOverride": "Família", "accessRole": "writer"},
                        {"id": "feriados@group.v.calendar.google.com", "summary": "Feriados no Brasil", "accessRole": "reader"}]
        self.tarefas = [{"id": "L1", "title": "Minhas tarefas"}, {"id": "L2", "title": "Mercado"}]
        self.nao_marca, self.deu, self.por_pagina = set(), set(), 100
        dono = self

        class Rotas(dict):
            def get(self, caminho, padrao=None):
                return dono.responder
        self.rotas = Rotas()

    def ligar(self, conta, plan):
        """Aponta a conta e as planilhas para este Google (o endereço do consentimento continua o de verdade, mas ninguém abre)."""
        conta.token_url = self.url + "/token"
        plan.sheets, plan.drive, plan.subir = self.url + "/v4/spreadsheets", self.url + "/drive/v3/files", self.url + "/upload/drive/v3/files"

    def consentir(self, endereco, codigo="codigo-bom"):
        """A pessoa aceitou no navegador: o endereço que ela cola de volta."""
        q = urllib.parse.parse_qs(urllib.parse.urlparse(endereco).query)
        assert q["code_challenge_method"] == ["S256"]
        self.desafio = q["code_challenge"][0]
        self.deu_gmail = self.marca_gmail and LER_GMAIL in q["scope"][0].split()
        self.deu = {x for x in (*AGENDA, LER_TAREFAS) if x in q["scope"][0].split()} - self.nao_marca
        return q["redirect_uri"][0] + "/?" + urllib.parse.urlencode({"state": q["state"][0], "code": codigo, "scope": self.dados()})

    def dados(self):
        """As permissões que a pessoa deu."""
        return " ".join(x for x in (self.escopos, LER_GMAIL if self.deu_gmail else "", *sorted(self.deu)) if x)

    def entrar(self, conta, mais=()):
        conta.concluir_login(self.consentir(conta.endereco_login(mais)))

    def chega(self, mid, quando, etiquetas=("INBOX",), **k):
        """Um e-mail inventado na caixa, na hora `quando` (segundos); k: de, ar (o Authentication-Results), assunto, html, puro; arquivos: [(nome,
        tipo, bytes)], pedidos à parte, como no Gmail."""
        arquivos = k.pop("arquivos", ())
        m = {**msg(**k), "id": mid, "internalDate": str(int(quando * 1000)), "labelIds": list(etiquetas)}
        for i, (nome, tipo, dado) in enumerate(arquivos):
            self.anexos[f"{mid}/anx{i}"] = base64.urlsafe_b64encode(dado).decode().rstrip("=")
            m["payload"]["parts"].append({"mimeType": tipo, "filename": nome, "body": {"attachmentId": f"anx{i}", "size": len(dado)}})
        self.caixa.append(m)

    def _acha(self, q):
        """A procura do Gmail, no que a missing_receipt.py usa: as palavras soltas têm de estar; entre { }, uma delas; e o período."""
        from services import missing_receipt
        ou = [re.findall(r'"[^"]+"|\S+', x) for x in re.findall(r"\{([^}]*)\}", q)]
        soltas = re.sub(r"\{[^}]*\}", " ", q).split()
        datas = {x.split(":")[0]: time.mktime(time.strptime(x.split(":")[1], "%Y/%m/%d")) for x in soltas if x.startswith(("after:", "before:"))}
        achados = []
        for m in reversed(self.caixa):
            pares = [c["value"] for c in m["payload"]["headers"] if c["name"] in ("From", "Subject")]
            nomes = [p["filename"] for p in m["payload"].get("parts") or [] if p.get("filename")]
            corpo = " ".join(base64.urlsafe_b64decode(p["body"]["data"] + "==").decode() for p in m["payload"].get("parts") or [] if p["body"].get("data"))
            tudo, quando = missing_receipt.liso(" ".join([*pares, *nomes, corpo])), int(m["internalDate"]) / 1000
            tem = lambda x: any(n.lower().endswith("." + x[9:]) for n in nomes) if x.startswith("filename:") else bool(nomes) if x == "has:attachment" else x.strip('"') in tudo  # noqa: E731
            if (all(tem(x) for x in soltas if not x.startswith(("-", "after:", "before:"))) and all(any(tem(x) for x in g) for g in ou)
                    and datas.get("after", 0) <= quando < datas.get("before", 9e12)):
                achados.append({"id": m["id"]})
        return achados

    def responder(self, h, corpo):
        caminho, _, busca = h.path.partition("?")
        q = {k: v[0] for k, v in urllib.parse.parse_qs(busca).items()}
        if caminho == "/token":
            return self._token({k: v[0] for k, v in urllib.parse.parse_qs(corpo.decode() if isinstance(corpo, bytes) else "").items()})
        if h.headers.get("Authorization") != f"Bearer {self.acesso}":
            return erro(401, "authError", "Invalid Credentials", "UNAUTHENTICATED")
        if self.erros:
            return self.erros.pop(0)
        r = self._api(h, caminho, q, corpo)
        if self.perder and h.command == "POST":
            self.perder -= 1
            return 503, {"error": {"code": 503, "message": "The service is currently unavailable."}}
        return r

    def _token(self, f):
        if self.sem_cliente or f.get("client_id") != CID or f.get("client_secret") != self.segredo:
            return 401, {"error": self.sem_cliente or "invalid_client"}
        if f.get("grant_type") == "authorization_code":
            certo = base64.urlsafe_b64encode(hashlib.sha256(f.get("code_verifier", "").encode()).digest()).rstrip(b"=").decode()
            if f.get("code") != "codigo-bom" or certo != self.desafio:
                return 400, {"error": "invalid_grant"}
            quem = base64.urlsafe_b64encode(json.dumps({"sub": self.sub, "email": self.email}).encode()).rstrip(b"=").decode()
            return 200, {"access_token": self.acesso, "expires_in": 3599, "refresh_token": self.refresh, "scope": self.dados(), "id_token": f"e30.{quem}.assinatura"}
        if f.get("refresh_token") == self.refresh:
            self.trocas += 1
            return 200, {"access_token": self.acesso, "expires_in": 3599}
        return 400, {"error": "invalid_grant", "error_description": "Token has been expired or revoked."}

    def _gmail(self, h, mid, q):
        """O Gmail de mentira: só leitura, com a permissão dele."""
        assert h.command == "GET", "do Gmail, só leitura"
        if not self.deu_gmail:
            c, e = erro(403, "insufficientPermissions", "Request had insufficient authentication scopes.", "PERMISSION_DENIED")
            e["error"]["details"] = [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "ACCESS_TOKEN_SCOPE_INSUFFICIENT"}]
            return c, e
        if "/attachments/" in mid:
            de, _, anexo = mid.partition("/attachments/")
            dado = self.anexos.get(f"{de}/{anexo}")
            return (200, {"size": len(dado), "data": dado}) if dado else erro(404, "notFound", "Requested entity was not found.", "NOT_FOUND")
        if mid:
            assert q["format"] in ("full", "metadata")
            m = next((x for x in self.caixa if x["id"] == mid), None)
            if m and q["format"] == "metadata":  # Só o cabeçalho, sem o texto
                self.so_cabecalho = getattr(self, "so_cabecalho", 0) + 1
                m = {"id": mid, "payload": {"headers": [c for c in m["payload"]["headers"] if c["name"] in ("From", "Authentication-Results")]}}
            return (200, m) if m else erro(404, "notFound", "Requested entity was not found.", "NOT_FOUND")
        if q["q"].startswith("subject:("):  # O Procurar lojas
            fala = lambda x: next(c["value"] for c in x["payload"]["headers"] if c["name"] == "Subject").lower()  # noqa: E731
            return 200, {"messages": [{"id": x["id"]} for x in reversed(self.caixa) if any(p in fala(x) for p in ("pedido", "encomenda", "entrega"))]}
        if q["q"].endswith("-category:promotions"):  # a nota de um item
            return 200, {"messages": self._acha(q["q"])[:int(q["maxResults"])]}
        m = re.fullmatch(r"from:\((.+)\) after:(\d+)", q["q"])
        de = lambda x: next(c["value"] for c in x["payload"]["headers"] if c["name"] == "From").lower()  # noqa: E731
        ids = [{"id": x["id"], "threadId": x["id"]} for x in reversed(self.caixa)
               if int(x["internalDate"]) / 1000 >= int(m[2]) and any(r in de(x) for r in m[1].split(" OR ")) and not {"SPAM", "TRASH"} & set(x["labelIds"])]
        i, n = int(q.get("pageToken") or 0), int(q["maxResults"])
        return 200, {**({"messages": ids[i:i + n]} if ids else {}), **({"nextPageToken": str(i + n)} if i + n < len(ids) else {}), "resultSizeEstimate": len(ids)}

    def _lista(self, h, itens, q, escopo):
        """Uma página de agendas ou de listas de tarefas, com a permissão dela."""
        assert h.command == "GET", "daqui, só a lista; quem muda é a ponte do site"
        if escopo not in self.deu:
            c, e = erro(403, "insufficientPermissions", "Request had insufficient authentication scopes.", "PERMISSION_DENIED")
            return c, e
        i = int(q.get("pageToken") or 0)
        return 200, {"items": itens[i:i + self.por_pagina], **({"nextPageToken": str(i + self.por_pagina)} if i + self.por_pagina < len(itens) else {})}

    def _api(self, h, caminho, q, corpo):
        if caminho == "/calendar/v3/users/me/calendarList":
            return self._lista(h, self.agendas, q, AGENDA[0])
        if caminho == "/tasks/v1/users/@me/lists":
            return self._lista(h, self.tarefas, q, LER_TAREFAS)
        if caminho == GMAIL or caminho.startswith(GMAIL + "/"):
            return self._gmail(h, urllib.parse.unquote(caminho[len(GMAIL) + 1:]), q)
        if caminho == "/drive/v3/files" and h.command == "GET":
            m = re.fullmatch(r"appProperties has \{ key='correria' and value='([\w.:-]+)' \} and trashed=false", q["q"])
            return 200, {"files": [{"id": i} for i, a in reversed(self.arquivos.items()) if a["marca"] == m.group(1) and not a["trashed"]][:int(q["pageSize"])]}
        if caminho == "/drive/v3/files" and h.command == "POST":
            return 200, {"id": self._criar(corpo)}
        if caminho == "/upload/drive/v3/files" and h.command == "POST":
            assert q["uploadType"] == "multipart"
            limite = re.fullmatch(r"multipart/related; boundary=(\w+)", h.headers["Content-Type"]).group(1).encode()
            partes = [p.partition(b"\r\n\r\n")[2].removesuffix(b"\r\n") for p in corpo.split(b"--" + limite)[1:3]]
            return 200, {"id": self._criar(json.loads(partes[0]), partes[1].decode())}
        m = re.fullmatch(r"(/upload)?/drive/v3/files/([\w-]+)", caminho)
        if m:
            a = self.arquivos.get(m[2])
            if not a:
                return erro(404, "notFound", "File not found")
            if h.command == "PATCH":
                assert m[1] and q["uploadType"] == "media" and h.headers["Content-Type"] == "text/html; charset=UTF-8"
                a["html"], a["trocas"] = corpo.decode(), a["trocas"] + 1
            return 200, {"id": m[2], "trashed": a["trashed"]}
        m = re.fullmatch(r"/v4/spreadsheets/([\w-]+)(:batchUpdate)?", caminho)
        if m and m[1] in self.arquivos and "planilha" in self.arquivos[m[1]]:
            p = self.arquivos[m[1]]["planilha"]
            if not m[2]:
                return 200, p.propriedades()
            try:
                p.aplicar(corpo["requests"])
            except Recusa as e:
                return 400, {"error": {"code": 400, "message": str(e), "status": "INVALID_ARGUMENT"}}
            return 200, {"spreadsheetId": m[1]}
        return erro(404, "notFound", "Requested entity was not found.")

    def _criar(self, meta, html=None):
        fid = f"arquivo-inventado-{len(self.arquivos) + 1}"
        self.arquivos[fid] = {"name": meta["name"], "mimeType": meta["mimeType"], "marca": meta["appProperties"]["correria"], "trashed": False, "trocas": 0,
                              **({"planilha": Planilha()} if meta["mimeType"] == PLANILHA else {"html": html})}
        return fid

    # ---- para os testes
    def achar(self, nome):
        """O arquivo com esse nome (o que não está na lixeira)."""
        return next(a for a in self.arquivos.values() if a["name"] == nome and not a["trashed"])

    def planilha(self, nome):
        return self.achar(nome)["planilha"]

    def pedidos_a(self, trecho, metodo=None):
        return [p for p in self.pedidos if trecho in p[1] and metodo in (None, p[0])]


# ---------------------------------------------------------------- a casa inventada
HOJE = date(2026, 12, 25)


def _lancamento(dia, descricao, valor, **k):
    return dict({"id": f"l{dia}{descricao}", "data": dia, "tipo": "gasto", "descricao": descricao, "valor": valor, "categoria": "Mercado", "situacao": "pago",
                 "conta": "Banco Lua · Ana"}, **k)


LANCAMENTOS = [
    _lancamento("2026-11-08", "Mercado Sol", 245.9), _lancamento("2026-11-30", "Salário", 5200, tipo="recebimento", categoria="Salário", situacao="recebido"),
    _lancamento("2026-12-05", "Aluguel", 1800, categoria="Casa", fixo=True), _lancamento("2026-12-20", "=SOMA(A1:A9)", 12.5, obs="+ um nome que parece fórmula"),
    _lancamento("2026-12-22", "Conta de telefone", 89.9, categoria="Casa", situacao="a pagar", data_caixa="2027-01-10", parcela="1/2"),
    _lancamento("2026-12-28", "Internet", 120, categoria="Casa", situacao="a pagar", fixo="ainda não lançado"),
]
INVESTIMENTOS = [{"id": "i1", "nome": "Reserva", "banco": "Banco Lua", "tipo": "cdb", "de_quem": "meu", "valor_hoje": 10250.33, "valor_informado": 10000, "informado_em": "2026-10-01",
                  "rendimento": "110% do CDI", "liquidez": "diária", "vencimento": "2028-01-15"},
                 {"id": "i2", "nome": "Ações da Ana", "banco": "Corretora Sol", "tipo": "acoes", "de_quem": "Carla", "valor_hoje": 900, "valor_informado": 1000, "informado_em": "2026-12-01",
                  "rendimento": "", "liquidez": "no vencimento", "codigo": "SOLA3", "quantidade": 10, "cotacao": 90, "obs": "ver com a Carla"}]
ITENS = [{"id": "sal-1", "codigo": "SAL-001", "nome": "Sofá", "comodo": "Sala", "categoria": "Móveis", "valor": 2100, "valor_gravado": 3000, "garantia_ate": "2027-05-01", "garantia_dias": 127},
         {"id": "sal-2", "codigo": "SAL-002", "nome": "Cadeira", "comodo": "Sala", "zona": "Janela", "categoria": "Móveis", "quantidade": "4", "valor": 800, "a_venda": True, "preco_pedido": 500},
         {"id": "coz-1", "codigo": "COZ-001", "nome": "Furadeira", "comodo": "Cozinha", "categoria": "Ferramentas", "valor": 0, "emprestado_para": "Beto", "emprestado_desde": "2026-12-01"},
         {"id": "con-1", "codigo": "CON-001", "nome": "Sabão em pó", "comodo": "Consumíveis", "categoria": "Limpeza", "tipo": "consumível"}]
COMPRAS = ("Lista de compras (3 itens). Preços da última busca, de 24/12/2026.\nListas prontas: Semanal (padrão), Mensal.\n"
           "- 2 × Leite integral: em Semanal e Mensal; mais barato no Mercado Sol (Centro), R$ 5,49 (Mercado Lua R$ 6,00, Atacado (Vila) R$ 7,00), 1 L (R$ 5,49 por litro); "
           "comprado 3 vezes, a última em 20/12/2026, a cada 7 dias; deve acabar em 2 dia(s)\n"
           "- Kit: arroz e feijão: sem lista; sem preço na última busca\n"
           "- Café: em Semanal; mais barato no Mercado Lua, R$ 18,90, 500 g (R$ 37,80 por kg); comprado 1 vez, a última em 01/12/2026")
TAREFAS = [{"id": "t1", "lista": "Casa", "texto": "Trocar a lâmpada", "situacao": "pendente", "prazo": "2026-12-26 09:30", "comodos": ["Sala", "Cozinha"], "repete": "toda semana", "pontos": 5},
           {"id": "t2", "lista": "Casa", "texto": "Ligar para o encanador", "situacao": "pendente", "prazo": "2026-12-20", "atrasada": True, "notas": "Telefone: (11) 5555-0000"},
           {"id": "t3", "lista": "Mercado", "texto": "@fazer a lista", "situacao": "pendente"}]
LISTAS_TAREFAS = [{"id": "casa", "nome": "Casa", "pendentes": 2}, {"id": "mercado", "nome": "Mercado", "pendentes": 1}, {"id": "velha", "nome": "Velha", "pendentes": 9, "oculta": True, "indisponivel": True}]
EVENTOS = [{"id": "e1", "titulo": "Dentista", "data": "2026-12-26", "de": "Beto", "inicio": "15:00", "fim": "16:00", "calendario": "Pessoal", "local": "Rua do Sol, 10"},
           {"id": "e2", "titulo": "Viagem", "data": "2026-12-28", "de": "casa", "dia_todo": True, "ate": "2027-01-02", "calendario": "Casa", "notas": "IMEI do celular: 356938035643809"},
           {"id": "e3", "titulo": "Vitamina", "data": "2026-12-25", "de": "Ana", "inicio": "08:00", "fim": "08:05", "calendario": "Ana", "modelo": "Remédio"},
           {"id": "e4", "titulo": "Conta de luz", "data": "2026-12-27", "de": "casa", "dia_todo": True, "calendario": "Casa", "modelo": "Conta a pagar", "valor": 210.4},
           {"id": "e5", "titulo": "Varrer", "data": "2026-12-25", "de": "casa", "dia_todo": True, "calendario": "Casa", "modelo": "Rotina da casa", "quem": "Davi"}]
BLOCOS = [{"id": "b1", "nome": "Mercado", "folhas": 2}, {"id": "b2", "nome": "Receitas da Carla <3", "folhas": 1}, {"id": "b3", "nome": "Antigo", "folhas": 1, "arquivado": True}]
FOLHAS = {"b1": ["Compras do mês\n☐ leite\n☑ **pão**\nVer [a receita](https://exemplo.com/a?x=1&y=2)", "Anotações\nO preço é < 10 & > 5\nTelefone do João: 3333-4444"],
          "b2": ["Bolo\n{azul:Farinha} e ++ovos++"], "b3": ["Velho\nnada"]}


def _lista(todos, args, campo, achou="encontrados", maximo=1000, padrao=200):
    lim = min(int(args.get("limite") or padrao), maximo)
    return {achou: len(todos), "mostrando": min(lim, len(todos)), campo: todos[:lim]}


def _ler_bloco(a):
    b = next((x for x in BLOCOS if a.get("bloco") in (x["id"], x["nome"])), None)
    if not b:
        return 400, "Bloco não encontrado."
    fs = FOLHAS[b["id"]]
    return {"id": b["id"], "nome": b["nome"], "folhas_no_bloco": len(fs), "mostrando": len(fs), "com_texto": len(fs),
            "folhas": [{"n": i + 1, "id": f"{b['id']}-f{i + 1}", "titulo": t.split("\n")[0], "texto": t} for i, t in enumerate(fs)]}


def _guarda(postos, app):
    """O criar e o apagar do GerencIA (as contas) e do CronologIA (os compromissos), com as respostas de verdade deles: o id no fim da
    primeira linha, e a frase de quando ele não existe mais. postos: {id: (o app, os argumentos)}."""
    def criar(a):
        n = len(postos) + 1
        igual = next((k for k, v in postos.items() if v == (app, a)), "")
        pid = f"c0ffee{n}" if app == "gerencia" else f"calendar.casa|evento-{n}@exemplo.com|{a.get('data')}"
        postos[pid] = (app, a)
        if app == "gerencia":
            return f"Lançado: {a['data']}, {a['descricao']}, R$ {a['valor']}, a pagar. id: {pid}" + (f"\nAtenção: já havia um lançamento igual (id {igual}). Se foi engano, apague um deles." if igual else "")
        return f"Criado: {a['data']}, dia todo: {a['titulo']}, calendário Casa. id: {pid}"

    def apagar(a):
        if postos.pop(a["id"], None):
            return "Apagado: o que estava lá"
        return 400, (f"Não encontrei o lançamento {a['id']}. Busque o id com gerencia_lancamentos." if app == "gerencia" else
                     f"Evento não encontrado: {a['id']}. Busque de novo com cronologia_agenda.")
    return criar, apagar


GRAVAM = {"lancar", "apagar_lancamento", "criar_compromisso", "apagar_compromisso"}


def casa_de_exemplo(postos=None):
    """app -> {ferramenta: a resposta, ou uma função(argumentos) -> a resposta ou (400, a frase)}. postos: onde fica o que os botões dos e-mails do
    governo põem."""
    postos = {} if postos is None else postos
    lancar, apagar_lancamento = _guarda(postos, "gerencia")
    criar_compromisso, apagar_compromisso = _guarda(postos, "cronologia")
    return {
        "gerencia": {"lancamentos": lambda a: _lista([x for x in LANCAMENTOS if a["de"] <= x["data"] <= a["ate"]][::-1], a, "lancamentos"),
                     "investimentos": {"patrimonio": {}, "investimentos": INVESTIMENTOS}, "indicadores": {"gastos do mês": 2210.3},
                     "lancar": lancar, "apagar_lancamento": apagar_lancamento},
        "inventario": {"buscar_itens": lambda a: _lista([x for x in ITENS if a.get("comodo") in (None, x["comodo"])], a, "itens", maximo=200, padrao=50),
                       "resumo": {"comodos": [{"id": "Sala", "nome": "Sala"}, {"id": "Cozinha", "nome": "Cozinha"}], "categorias": [{"id": "Móveis", "nome": "Móveis"}]}},
        "economia": {"lista": COMPRAS},
        "resolvia": {"tarefas": lambda a: _lista(TAREFAS, a, "tarefas", "encontradas", 500), "resumo": {"listas": LISTAS_TAREFAS}},
        "cronologia": {"agenda": lambda a: _lista([x for x in EVENTOS if a["de"] <= x["data"] <= a["ate"]], a, "eventos", maximo=500),
                       "calendarios": {"calendarios": [{"id": "calendar.pessoal", "nome": "Pessoal"}, {"id": "calendar.casa", "nome": "Casa"}]},
                       "criar_compromisso": criar_compromisso, "apagar_compromisso": apagar_compromisso},
        "memoria": {"resumo": {"blocos": BLOCOS}, "ler_bloco": _ler_bloco, "ler_folha": lambda a: (400, "Folha não encontrada.")},
    }


NOMES = {"gerencia": "GerencIA", "inventario": "InventarIA", "economia": "EconomIA", "resolvia": "ResolvIA", "cronologia": "CronologIA", "memoria": "MemorIA"}


class AppDaCasa(AppFalso):
    """Um app da casa inventada, com o contrato das ferramentas e as respostas dele."""

    def __init__(self, app, respostas):
        lista = [{"nome": n, "titulo": n, "descricao": n, "entrada": {"type": "object", "properties": {}}, "grava": n in GRAVAM, "apaga": n.startswith("apagar_")} for n in respostas]
        super().__init__(NOMES[app], ferramentas=lista)

        def rota(h, c):
            if h.command == "GET":
                return 200, {"instrucoes": "", "ferramentas": lista}
            r = respostas[c["nome"]]
            r = r(c["argumentos"]) if callable(r) else r
            return (400, {"erro": r[1]}) if isinstance(r, tuple) else (200, {"texto": r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)})
        self.rotas["/api/integracao/ferramentas"] = rota


class SiteFalso:
    """A ponte do site: guarda o que o CorrerIA leva. base: "" é o Home Assistant de verdade (não tem este endereço); recusa: o acesso que o Google
    não aceita mais; caiu: não responde."""

    def __init__(self, base=""):
        self.base, self.levados, self.recusa, self.caiu, self.erros = base, [], "", False, {}

    def __call__(self, contas):
        if self.caiu:
            raise OSError("fora do ar")
        if not self.base:
            return None
        if contas is not None:
            self.levados.append(contas)
        agora = self.levados[-1] if self.levados else {}
        itens = [dict(conta=c, tipo=i["tipo"], la=i["la"], id="x", lida=True, em=0, erro=self.erros.get(i["la"], "")) for c, d in agora.items() for i in d["itens"]]
        return {"base": self.base, "pede": [c for c, d in agora.items() if d["acesso"] in ("", self.recusa)], "itens": itens}


APLICATIVO = "00000000-1111-2222-3333-444444444444"
AGENDAS_OUTLOOK = [{"id": "AAMkT", "name": "Trabalho", "canEdit": True}, {"id": "AAMkF", "name": "Feriados", "canEdit": False}, {"id": "AAMkC/1=", "name": "Calendário", "canEdit": True, "isDefaultCalendar": True}]


class MicrosoftFalsa(ServidorFalso):
    """O login pelo código e a lista de agendas da Microsoft. so_pessoal: o registro que recusa o /common; aceitou: a pessoa já aceitou; recusa: o
    que o token responde no lugar, (o código HTTP, o error, a descrição)."""

    def __init__(self):
        super().__init__()
        self.n, self.so_pessoal, self.aceitou, self.recusa, self.recusa_codigo = 0, False, False, None, None
        self.refresh, self.acesso, self.escopo, self.email, self.sub = "refresh-ms-0", "", "openid email https://graph.microsoft.com/Calendars.ReadWrite", "ana.inventada@exemplo.com", "ana"
        self.agendas, self.por_pagina, self.erros, self.pagina = AGENDAS_OUTLOOK, 2, [], "https://microsoft.com/devicelogin"
        dono = self

        class Rotas(dict):
            def get(self, caminho, padrao=None):
                return dono.responder
        self.rotas = Rotas()

    def responder(self, h, corpo):
        u = urllib.parse.urlparse(h.path)
        q = dict(urllib.parse.parse_qsl(u.query)) if h.command == "GET" else dict(urllib.parse.parse_qsl(corpo.decode()))
        if self.erros:
            return self.erros.pop(0)
        if u.path.endswith("/me/calendars"):
            if h.headers.get("Authorization") != f"Bearer {self.acesso}":
                return 401, {"error": {"code": "InvalidAuthenticationToken"}}
            de = int(q.get("$skip") or 0)
            mais = {"@odata.nextLink": f"{self.url}{u.path}?$skip={de + self.por_pagina}"} if de + self.por_pagina < len(self.agendas) else {}
            return 200, {"value": self.agendas[de:de + self.por_pagina], **mais}
        _, onde, _, _, qual = u.path.split("/")
        nao = lambda erro, texto: (400, {"error": erro, "error_description": texto})  # noqa: E731
        if q.get("client_id") != APLICATIVO:
            return nao("unauthorized_client", "AADSTS700016: Application not found")
        if self.so_pessoal and onde != "consumers":
            return nao("invalid_request", "AADSTS9002331: use the /consumers endpoint")
        if qual == "devicecode":
            if self.recusa_codigo:
                return nao(*self.recusa_codigo)
            self.n += 1
            return 200, {"device_code": f"segredo-{self.n}", "user_code": f"ABCD{self.n}EFG", "verification_uri": self.pagina, "expires_in": 900, "interval": 5}
        if self.recusa:
            return nao(*self.recusa)
        if q["grant_type"] == "refresh_token":
            if q["refresh_token"] != self.refresh:
                return nao("invalid_grant", "AADSTS700082: The refresh token has expired")
        elif q["device_code"] != f"segredo-{self.n}":
            return nao("bad_verification_code", "AADSTS70018")
        elif not self.aceitou:
            return nao("authorization_pending", "AADSTS70016: pending")
        self.n += 1
        self.refresh, self.acesso = f"refresh-ms-{self.n}", f"acesso-ms-{self.n}"
        return 200, {"token_type": "Bearer", "scope": self.escopo, "expires_in": 3600, "access_token": self.acesso, "refresh_token": self.refresh,
                     "id_token": "x." + base64.urlsafe_b64encode(json.dumps({"email": self.email, "sub": self.sub}).encode()).decode().rstrip("=") + ".x"}


class NoServidor:
    """Para um teste com o servidor de verdade (S): a conta e as planilhas dele com este Google, às 15h do dia da casa inventada, com
    cada atualização feita na hora do pedido."""

    def ligar_google(self, S):
        from integrations import cloud_calendars
        from integrations import gov_mailbox
        from integrations import google_account
        from integrations import microsoft_account
        from integrations import google_sheets
        diz_quem_administra(self, S)  # A conta da casa é de quem administra (a Ana)
        self.g, self.ms = GoogleFalso(), MicrosoftFalsa()
        self.addCleanup(self.g.fechar)
        self.addCleanup(self.ms.fechar)
        self.relogio = [datetime.combine(HOJE, datetime.min.time()).timestamp() + 15 * 3600]
        self.dir, agora = pasta_temp(self), lambda: self.relogio[0]
        self.conta = google_account.Conta(os.path.join(self.dir, "google.json"), S.GOOGLE.emprestado, log=lambda *a: None, agora=agora, dormir=lambda s: None)
        self.plan = google_sheets.Planilhas(self.conta, os.path.join(self.dir, "planilhas_estado.json"), S.PLAN._ler, S.PLAN._gravar, S.PLAN.apps, log=lambda *a: None,
                                        ligado=S.PLAN.ligado, resumo=S.PLAN.resumo, agora=agora, fundo=lambda f: f())
        self.g.ligar(self.conta, self.plan)
        self.emails = gov_mailbox.Emails(self.conta, os.path.join(self.dir, "emails_gov_estado.json"), S.EMAILS._ler, S.EMAILS._gravar, S.EMAILS.ia, S.EMAILS.chegou,
                                        log=lambda *a: None, agora=agora, ia_agenda=S.EMAILS.ia_agenda, agenda_falta=S.EMAILS.agenda_falta,
                                        ia_entrega=S.EMAILS.ia_entrega, entrega_falta=S.EMAILS.entrega_falta)
        self.outlook = microsoft_account.Conta(os.path.join(self.dir, "microsoft.json"), log=lambda *a: None, agora=agora, dormir=lambda s: time.sleep(0.02), login=self.ms.url)
        self.site = SiteFalso()
        self.agendas = cloud_calendars.Agendas({"google": self.conta, "outlook": self.outlook}, S.AGENDAS._ler, S.AGENDAS._gravar, self.site, log=lambda *a: None, agora=agora)
        self.aponta(cloud_calendars)
        for onde, nome, novo in ((S, "GOOGLE", self.conta), (S, "PLAN", self.plan), (S, "EMAILS", self.emails), (gov_mailbox, "GMAIL", self.g.url + GMAIL),
                                 (S, "AGENDAS", self.agendas), (S, "MICROSOFT", self.outlook)):
            p = mock.patch.object(onde, nome, novo)
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(remover, S.PLANILHAS_ARQ)
        self.addCleanup(remover, S.EMAILS_ARQ)
        self.addCleanup(remover, S.AGENDAS_ARQ)

    def aponta(self, agendas):
        """As agendas e as listas de tarefas deste Google e desta Microsoft."""
        for k, onde in (("google_agenda", self.g.url + "/calendar/v3/users/me/calendarList"), ("google_tarefas", self.g.url + "/tasks/v1/users/@me/lists"),
                        ("outlook", self.ms.url + "/v1.0/me/calendars")):
            ler = agendas.TIPOS[k].ler
            p = mock.patch.object(agendas.TIPOS[k], "ler", lambda conta, ler=ler, url=onde: ler(conta, url))
            p.start()
            self.addCleanup(p.stop)

    def os_apps(self, S, *quais):
        """Os seis apps da casa inventada (ou só estes), com as ferramentas que as listas leem."""
        self.postos = {}
        self.casa = casa_de_exemplo(self.postos)
        for app in quais or self.casa:
            a = AppDaCasa(app, self.casa[app])
            self.addCleanup(a.fechar)
            a.publicar(S.SHARE_DIR, app)
        S.APPS.lista(forcar=True)
        S.APPS._ferr.clear()
        self.addCleanup(S.APPS._ferr.clear)
