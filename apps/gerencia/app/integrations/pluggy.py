"""O extrato que chega sozinho, pelo Open Finance. A pessoa liga os bancos dela no Meu Pluggy (meu.pluggy.ai) e cria lá o acesso à API;
daqui só se lê, com o Client ID, o Client Secret e o código de cada conexão (o itemId).

As chaves, as conexões e o que já veio ficam em /data/bancos.json (600), fora do banco de dados e das exportações. O que é novo vai para
quem chama, que põe na fila do Para conferir. Documento de quem pagou ou recebeu não se guarda.

O jeito da API: a apiKey vale 2 horas (o app troca antes); /transactions, de 500 em 500; no cartão, o gasto vem positivo, e na conta o
`type` diz (DEBIT ou CREDIT); a data é um instante, e meia-noite em ponto é o dia escrito."""
import http.client
import json
import os
import re
import threading
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

from integrations import brasilapi
from services import calc
from services import bank_statement
from shared import api_versions, key_domains, safe_files

API = os.environ.get("GERENCIA_PLUGGY") or "https://api.pluggy.ai"
RE_CODE = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
HOURS = 6           # de quanto em quanto tempo o app olha
WARNS_BEFORE = 15  # dias: quanto antes de a autorização de um banco acabar o Agora avisa
DAYS = 30           # quantos dias para trás cada olhada relê: o banco põe coisa com a data de antes
PAGES = 1000        # só contra uma resposta que nunca termina
NO_KEY = "Ponha as chaves da Pluggy primeiro."


class Err(Exception):
    """tipo: chaves (a pessoa tem de trocar), sumiu (a conexão não existe), esta (só este pedido não deu: os outros bancos seguem) ou "" (tenta
    de novo mais tarde)."""

    def __init__(self, sentence, kind=""):
        super().__init__(sentence)
        self.kind = kind


def _http(full_path, body=None, key="", timeout=25):
    hdr = {"Accept": "application/json", "User-Agent": "GerencIA (Home Assistant)"}
    if body is not None:
        hdr["Content-Type"] = "application/json"
    if key:
        hdr["X-API-KEY"] = key
    req = urllib.request.Request(API + full_path, headers=hdr, data=None if body is None else json.dumps(body).encode())
    try:
        with key_domains.open_with_key("pluggy", req, timeout=timeout) as r:
            d = json.loads(r.read(8_000_000))
    except urllib.error.HTTPError as e:
        try:
            code_id = str(json.loads(e.read(20_000)).get("codeDescription") or "")
        except (OSError, ValueError, AttributeError):
            code_id = ""
        e.close()
        if code_id == "CLIENT_SECRET_EXPIRED":
            raise Err("O Client Secret venceu. Crie outro no Meu Pluggy e cole aqui.", "chaves") from None
        if e.code in (401, 403) and not key:
            raise Err("A Pluggy não aceitou essas chaves.", "chaves") from None
        if e.code in (401, 403):
            raise Err("A Pluggy não deixou ler.", "entrar") from None
        if e.code in (400, 404):
            raise Err("A Pluggy não achou essa conexão.", "sumiu") from None
        if e.code == 429:
            raise Err("A Pluggy pediu para esperar. O GerencIA tenta de novo mais tarde.") from None
        raise Err(f"A Pluggy respondeu com erro {e.code}.", "esta") from None
    except (OSError, ValueError, http.client.HTTPException):
        raise Err("Sem resposta da Pluggy.") from None
    if not isinstance(d, dict):
        raise Err("A Pluggy respondeu algo que não entendi.")
    return d


class Client:
    """Quem fala com a Pluggy, com a apiKey guardada só na memória."""

    def __init__(self, cid, secret):
        self.cid, self.secret, self.key = cid, secret, ""

    def enter(self):
        self.key = str(_http("/auth", {"clientId": self.cid, "clientSecret": self.secret}).get("apiKey") or "")
        if not self.key:
            raise Err("A Pluggy não aceitou essas chaves.", "chaves")

    def read(self, full_path):
        if not self.key:
            self.enter()
        try:
            return _http(full_path, key=self.key)
        except Err as e:
            if e.kind != "entrar":
                raise
        self.enter()  # a apiKey vale umas horas: quando a Pluggy recusa, entra de novo
        try:
            return _http(full_path, key=self.key)
        except Err as e:
            raise Err(str(e)) if e.kind == "entrar" else e from None

    def connection(self, item):
        return self.read("/items/" + item)

    def accounts(self, item):
        return [x for x in self.read("/accounts?itemId=" + item).get("results") or [] if isinstance(x, dict) and x.get("id")]

    def entries(self, account, src, until):
        base = f"/{api_versions.version('pluggy_transactions')}/transactions"
        q, out = "?" + urllib.parse.urlencode({"accountId": account, "dateFrom": src, "dateTo": until}), []
        for _ in range(PAGES):
            r = self.read(base + q)
            out += [x for x in r.get("results") or [] if isinstance(x, dict) and x.get("id")]
            nxt = str(r.get("next") or "")
            if not nxt:
                break
            q = nxt if nxt.startswith("?") else "?" + urllib.parse.urlencode({"accountId": account, "dateFrom": src, "dateTo": until, "after": nxt})
        return out


def _text(v, n=80):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n].strip()


def _instant(v):
    try:
        q = datetime.fromisoformat(str(v or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return q.astimezone(timezone.utc).replace(tzinfo=None) if q.tzinfo else q


def day(v):
    """O dia de um lançamento: com hora, no horário daqui; meia-noite em ponto é o dia que está escrito."""
    q = _instant(v)
    if not q:
        return ""
    return (q - timedelta(hours=3) if (q.hour, q.minute, q.second) != (0, 0, 0) else q).date().isoformat()


def needs_sign_in(x, now):
    """A conexão parou até a pessoa entrar de novo no Meu Pluggy?"""
    due = _instant(x.get("consentExpiresAt"))
    return (x.get("status") in ("LOGIN_ERROR", "WAITING_USER_ACTION") or str(x.get("executionStatus") or "").startswith("USER_AUTHORIZATION")
            or bool(due and due < now))


def read_account(x):
    """A conta do jeito que o app guarda: {id, nome, final, cartao, dono}."""
    card = x.get("type") == "CREDIT"
    num = re.sub(r"\D", "", str(x.get("number") or ""))[-4:]
    name = _text(x.get("marketingName") or x.get("name"), 40)
    return {"id": str(x["id"]), "nome": name or ("Cartão" if card else "Poupança" if x.get("subtype") == "SAVINGS_ACCOUNT" else "Conta corrente"),
            "final": num, "cartao": card, "dono": _text(x.get("owner"), 60).title()}


def bank_name(connection, accounts):
    """O nome do banco: o da conexão ou, se ela é o próprio Meu Pluggy, o do código do banco no número da conta."""
    name = _text((connection.get("connector") or {}).get("name"), 40)
    if name and re.sub(r"\W", "", name.lower()) != "meupluggy":
        official = brasilapi.per_name(name)
        return official["nome"] if official else name
    for c in accounts:
        code_id = str((c.get("bankData") or {}).get("transferNumber") or "").split("/")[0].strip()
        b = brasilapi.by_code(code_id.zfill(3)) if code_id.isdigit() and len(code_id) <= 3 else None
        if b:
            return b["nome"]
    return "Meu Pluggy"


def row(t, account, today):
    """Um lançamento da Pluggy como o extrato.ler entrega (o valor com o sinal da conta: negativo é gasto), ou None se não é para trazer:
    sem valor, com a data para a frente ou agendado na conta."""
    v = calc.num(t.get("amountInAccountCurrency")) or calc.num(t.get("amount"))
    d = day(t.get("date"))
    if not v or not d or d > today or (not account["cartao"] and t.get("status") == "PENDING"):
        return None
    has_left = v > 0 if account["cartao"] else t["type"] == "DEBIT" if t.get("type") in ("DEBIT", "CREDIT") else v < 0
    name = _text(re.sub(r"\s*\|\s*", " · ", str(t.get("description") or t.get("descriptionRaw") or "")))
    page_no = t.get("paymentData") if isinstance(t.get("paymentData"), dict) else {}
    other = page_no.get("receiver" if has_left else "payer")
    who = _text((other if isinstance(other, dict) else {}).get("name"), 40).title()
    if who and bank_statement._annoying(who) not in bank_statement._annoying(name):  # «Pix enviado» não diz para quem
        name = _text(f"{name} · {who}" if name else who)
    m = t.get("creditCardMetadata") if isinstance(t.get("creditCardMetadata"), dict) else {}
    n, src = int(calc.num(m.get("installmentNumber")) or 0), int(calc.num(m.get("totalInstallments")) or 0)
    installment = (n, src) if src > 1 and 1 <= n <= src else (0, 0)
    return {"data": d, "nome": name, "valor": round(-abs(v) if has_left else abs(v), 2), "id": str(t["id"]), "parcela_atual": installment[0], "parcelas_total": installment[1]}


def brand(x):
    """O que não muda quando o mesmo lançamento volta com outro número."""
    return f"{x['data']}|{x['valor']:.2f}|{bank_statement._annoying(x['nome'])[:8]}"


def new_ones(rows, seen_items):
    """(as que não tinham vindo, os vistos que ficam). O mesmo lançamento troca de número quando sai de pendente ou quando o banco é ligado
    de novo: se um dos vistos sumiu e veio um igual a ele, é ele."""
    now = {x["id"] for x in rows}
    free_list = Counter(m for i, m in seen_items.items() if i not in now)
    out, stays = [], {i: m for i, m in seen_items.items() if i in now}
    for x in rows:
        if x["id"] in seen_items:
            continue
        m = brand(x)
        if free_list[m] > 0:
            free_list[m] -= 1
            stays[x["id"]] = m
        else:
            out.append(x)
    for i, m in seen_items.items():  # os que sumiram e nada trocou: ficam enquanto a data deles ainda se relê
        if i not in now and free_list[m] > 0:
            free_list[m] -= 1
            stays[i] = m
    return out, stays


class Banks:
    """As chaves, as conexões e o que já veio. `gravar(texto)` guarda o arquivo com a permissão certa."""

    def __init__(self, file, write, log, now=datetime.now):
        self.file, self.write, self.log, self.now = file, write, log, now
        self.lock, self._cli = threading.RLock(), None

    def read(self):
        return safe_files.read_dict(self.file)

    def _store(self, b):
        self.write(json.dumps(b, ensure_ascii=False))

    def _client(self, b):
        if not b.get("id") or not b.get("segredo"):
            raise Err(NO_KEY, "chaves")
        if not self._cli or (self._cli.cid, self._cli.secret) != (b["id"], b["segredo"]):
            self._cli = Client(b["id"], b["segredo"])
        return self._cli

    def state(self):
        """Para a tela: do segredo, só o fim."""
        b = self.read()
        return {"tem": bool(b.get("id") and b.get("segredo")), "fim": "••••" + str(b.get("segredo") or "")[-4:] if b.get("segredo") else "",
                "atualizado_em": b.get("em") or "", "erro": b.get("erro") or "", "trocar": b.get("tipo") == "chaves",
                "bancos": [{"item": i["item"], "nome": i["nome"], "situacao": i.get("situacao") or "ok", "ate": i.get("ate") or "",
                            "contas": [{k: c.get(k) for k in ("id", "nome", "final", "cartao", "on")} for c in i.get("contas") or []]} for i in b.get("itens") or []]}

    def idle(self):
        """[(chave, de quem, o que fazer)]: o que a pessoa precisa resolver para o extrato voltar a chegar."""
        b = self.read()
        if b.get("tipo") == "chaves" and b.get("itens"):
            return [("chaves", "Open Finance", b.get("erro") or "Troque as chaves da Pluggy")]
        return [(i["item"], i["nome"], "Entre de novo no Meu Pluggy" if i["situacao"] == "entrar" else "A conexão saiu do Meu Pluggy")
                for i in b.get("itens") or [] if i.get("situacao") in ("entrar", "sumiu")]

    def expiring(self):
        """[(chave, de quem, o que fazer)]: os bancos com a autorização perto do fim, pela data que a Pluggy informa."""
        today, soon = self.now().date().isoformat(), (self.now().date() + timedelta(days=WARNS_BEFORE)).isoformat()
        return [(i["item"], i["nome"], f"A autorização vence em {'/'.join(reversed(i['ate'].split('-')))}. Entre de novo no Meu Pluggy.")
                for i in self.read().get("itens") or [] if (i.get("situacao") or "ok") == "ok" and today <= (i.get("ate") or "") <= soon]

    def immediately(self):
        b = self.read()
        if not b.get("segredo") or not b.get("itens"):
            return False
        did_try = _instant(b.get("tentou"))
        return not did_try or not timedelta(0) <= self.now() - did_try < timedelta(hours=HOURS)

    def _view(self, cli, item, before=None):
        """A conexão como está agora: o nome, a situação e as contas (as novas entram ligadas, desde o começo do mês)."""
        x, accounts = cli.connection(item), cli.accounts(item)
        had = {c["id"]: c for c in (before or {}).get("contas") or []}
        since = self.now().date().replace(day=1).isoformat()
        read_items = [read_account(c) for c in accounts]
        enter = needs_sign_in(x, self.now())
        return {"item": item, "ate": day(x.get("consentExpiresAt")), "nome": (before or {}).get("nome") or bank_name(x, accounts), "situacao": "entrar" if enter else "ok",
                # sem a autorização, a Pluggy devolve a lista vazia: as contas de antes ficam
                "contas": [{**c, "on": had.get(c["id"], {}).get("on", True), "desde": had.get(c["id"], {}).get("desde", since)} for c in read_items]
                or list(had.values())}

    def do_change(self, c):
        """{id, segredo}: confere e guarda as chaves · {item}: liga um banco · {tirar: item} · {conta, on} · {apagar: true}."""
        with self.lock:
            b = self.read()
            if c.get("apagar") is True:
                self._cli = None
                return self._store({})
            if "conta" in c:
                for i in b.get("itens") or []:
                    for x in i.get("contas") or []:
                        if x["id"] == c["conta"]:
                            x["on"] = c.get("on") is True
                return self._store(b)
            if "tirar" in c:
                leaves = [i for i in b.get("itens") or [] if i["item"] == c["tirar"]]
                b["itens"] = [i for i in b.get("itens") or [] if i["item"] != c["tirar"]]
                for i in leaves:
                    for x in i.get("contas") or []:
                        (b.get("vistos") or {}).pop(x["id"], None)
                return self._store(b)
            try:
                if "segredo" in c or "id" in c:
                    cid, sec = str(c.get("id") or b.get("id") or "").strip().lower(), str(c.get("segredo") or "").strip()
                    if not RE_CODE.fullmatch(cid):
                        raise ValueError("Cole o Client ID do Meu Pluggy.")
                    if not 8 <= len(sec) <= 300 or re.search(r"\s", sec):
                        raise ValueError("Cole o Client Secret do Meu Pluggy.")
                    new_item = {**b, "id": cid, "segredo": sec, "erro": "", "tipo": "", "tentou": ""}
                    self._client(new_item).enter()
                    b = new_item
                if c.get("item"):
                    item = str(c["item"]).strip().lower()
                    if not RE_CODE.fullmatch(item):
                        raise ValueError("Cole o itemId da conexão, como está no Meu Pluggy.")
                    if any(i["item"] == item for i in b.get("itens") or []):
                        raise ValueError("Esse banco já está aqui.")
                    b.setdefault("itens", []).append(self._view(self._client(b), item))
                    b["tentou"] = ""
            except Err as e:
                self._cli = None
                raise ValueError(str(e)) from None
            self._store(b)
        return None

    def fetch(self, receive):
        """Lê cada conta ligada e entrega o que é novo a `receber(banco, conta, linhas)`, que devolve os ids que ficaram com ele (os outros
        voltam na próxima). Devolve quantos lançamentos ficaram."""
        with self.lock:
            b, how_many, error = self.read(), 0, None
            if not b.get("itens"):
                return 0
            today = self.now().date()

            def note(i, e):
                """O erro de um banco só, com o nome dele; o das chaves ou da rede para tudo."""
                if e.kind not in ("esta", "sumiu"):
                    raise e
                self.log("Open Finance:", i["nome"], e)
                return Err(f"{i['nome']}: {e}", e.kind)

            b["tentou"] = self.now().isoformat(timespec="seconds")
            try:
                cli = self._client(b)
                for n, i in enumerate(b["itens"]):
                    try:
                        i = b["itens"][n] = self._view(cli, i["item"], i)
                    except Err as e:
                        if e.kind == "esta":  # só este banco: os outros não esperam por ele
                            one = note(i, e)
                            error = error or one
                            continue
                        if e.kind != "sumiu":
                            raise
                        i["situacao"] = "sumiu"
                    if i["situacao"] != "ok":
                        continue
                    for c in i["contas"]:
                        if c["on"]:
                            try:
                                how_many += self._account(cli, b, i, c, today, receive)
                            except Err as e:
                                one = note(i, e)
                                error = error or one
            except Err as e:
                error = e
                self.log("Open Finance:", e)
            b.update(erro=str(error or ""), tipo=error.kind if error else "")
            if not error:
                b["em"] = b["tentou"]
            self._store(b)
            return how_many

    def _account(self, cli, b, i, c, today, receive):
        src = max(c["desde"], (today - timedelta(days=DAYS)).isoformat())
        rows = [x for x in (row(t, c, today.isoformat()) for t in cli.entries(c["id"], src, today.isoformat())) if x and x["data"] >= src]
        seen_items = (b.setdefault("vistos", {})).get(c["id"]) or {}
        arrived, stays = new_ones(rows, seen_items)
        stayed_list = receive(i["nome"], c, arrived) if arrived else []
        stays.update({x["id"]: brand(x) for x in arrived if x["id"] in stayed_list})
        b["vistos"][c["id"]] = {k: m for k, m in stays.items() if m[:10] >= src}
        self._store(b)  # conta a conta: se o app cair no meio, o que já está na fila não entra de novo
        return len(stayed_list)
