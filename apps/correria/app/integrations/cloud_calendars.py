"""As agendas do Google e do Outlook e as listas do Google Tasks no site do CorrerIA, sem o Home Assistant (que já tem as dele).

Aqui ficam o login (google_account.py e microsoft_account.py) e as escolhas: que agendas e que listas aparecem. Quem lê e grava nelas é a
ponte do site (site/app/lib/external.js): a cada minuto o CorrerIA leva até lá as escolhidas e o acesso de uma hora (POST
/core/api/correria/agendas) e ouve como cada uma está. O acesso duradouro nunca sai daqui. No Home Assistant de verdade, ou com o site
dizendo base «ha», as chaves nem aparecem.

As escolhas ficam em /data/agendas.json, que entra no backup. São da conta que entrou: com outra conta, começam de novo. Uma procura que
falha ou volta vazia não muda as escolhas."""
import hashlib
import threading
import time
import urllib.parse

from integrations import google_account
from integrations import microsoft_account
from integrations.google_account import GoogleError
from shared import api_versions

DAY, MINUTE = 86400, 60
AGAIN = 600  # a procura que falhou por um tempo (a rede, o Google fora do ar) tenta de novo em 10 minutos
NO_SITE = 3600  # no Home Assistant de verdade, pergunta de novo de hora em hora
MAX_ITEMS = 40
CALENDAR_LIST = "https://www.googleapis.com/calendar/{v}/users/me/calendarList"
ALL_LISTS = "https://tasks.googleapis.com/tasks/{v}/users/@me/lists"
OF_OUTLOOK = microsoft_account.GRAPH + "/me/calendars"


def _pages(account, url, q):
    items, page = [], ""
    for _ in range(20):
        r = account.ask_for("GET", url + "?" + urllib.parse.urlencode({**q, **({"pageToken": page} if page else {})}))
        items += [x for x in r.get("items") or [] if isinstance(x, dict) and x.get("id")]
        page = r.get("nextPageToken")
        if not page:
            break
    return items


def google_calendars(account, url=CALENDAR_LIST):
    """As agendas da conta, a principal primeiro. A de quem só dá para ver o ocupado (freeBusyReader) não entra. A principal costuma ter o
    e-mail como nome, e o id também é ele: vira «Agenda do Google» e «primary».
    https://developers.google.com/workspace/calendar/api/v3/reference/calendarList"""
    l = []
    for x in _pages(account, api_versions.address("google_calendar", url), {"maxResults": 250, "minAccessRole": "reader", "fields": "nextPageToken,items(id,summary,summaryOverride,primary,accessRole)"}):
        name, my_own = str(x.get("summaryOverride") or x.get("summary") or ""), x.get("primary") is True
        l.append({"la": "primary" if my_own else str(x["id"]), "nome": "Agenda do Google" if my_own and "@" in name else name,
                  "grava": x.get("accessRole") in ("owner", "writer", "writerWithoutPrivateAccess")})
    return sorted(l, key=lambda i: (i["la"] != "primary", not i["grava"]))


def google_lists(account, url=ALL_LISTS):
    """As listas do Google Tasks. https://developers.google.com/workspace/tasks/reference/rest/v1/tasklists/list"""
    return [{"la": str(x["id"]), "nome": str(x.get("title") or ""), "grava": True} for x in _pages(account, api_versions.address("google_tasks", url), {"maxResults": 100})]


def outlook_calendars(account, url=OF_OUTLOOK):
    """As agendas da conta, a principal primeiro. https://learn.microsoft.com/graph/api/user-list-calendars"""
    url = api_versions.address("microsoft_graph", url)
    base, items, where = url.rsplit("/me/", 1)[0] + "/", [], url + "?" + urllib.parse.urlencode({"$top": 100, "$select": "id,name,canEdit,isDefaultCalendar"})
    while where.startswith(base) and len(items) < 1000:  # a página seguinte tem de ser do mesmo lugar: o acesso não vai para outro
        r = account.ask_for(where)
        items += [x for x in r.get("value") or [] if isinstance(x, dict) and x.get("id")]
        where = str(r.get("@odata.nextLink") or "")
    l = [{"la": str(x["id"]), "nome": "Agenda do Outlook" if x.get("isDefaultCalendar") is True else str(x.get("name") or ""), "grava": x.get("canEdit") is True,
          "minha": x.get("isDefaultCalendar") is True} for x in items]
    return [{k: i[k] for k in ("la", "nome", "grava")} for i in sorted(l, key=lambda i: (not i["minha"], not i["grava"]))]


class Kind:
    """conta: de quem é o login; tipo: agenda ou lista, para o site; escopos: as permissões que precisa; falta: a frase sem elas."""

    def __init__(self, account, kind, name, scopes, missing, read):
        self.account, self.kind, self.name, self.scopes, self.missing, self.read = account, kind, name, scopes, missing, read


KINDS = {
    "google_agenda": Kind("google", "agenda", "Google Agenda", google_account.CALENDAR, google_account.ALLOW_CALENDAR, google_calendars),
    "google_tarefas": Kind("google", "lista", "Google Tasks", google_account.TASKS, google_account.ALLOW_TASKS, google_lists),
    "outlook": Kind("outlook", "agenda", "Outlook", (microsoft_account.CALENDAR,), microsoft_account.WAS_MISSING, outlook_calendars),
}


class Calendars:
    """contas: {"google": a google_conta.Conta, "outlook": a microsoft_conta.Conta}. ler e gravar: as escolhas. site(contas ou None): leva (ou só pergunta) e devolve o que o
    site responde; None quando não há site (o Home Assistant de verdade)."""

    def __init__(self, accounts, read, write, site, log=print, now=time.time):
        self.accounts, self._read, self._write, self.site, self.log, self.now = accounts, read, write, site, log, now
        self.lock, self.carrying = threading.RLock(), threading.Lock()
        self.base, self.next_one = "", 0.0  # a base que o site disse, e quando perguntar de novo
        self.do_site = {"pede": [], "itens": []}
        self.errors, self.searched = {}, {}  # de cada tipo: a falha da última procura, e quando foi
        self.searching = set()
        self.failed = False

    # ---- as escolhas
    def choices(self):
        d = self._read()
        d = d if isinstance(d, dict) else {}
        e = {"quem": {c: str((d.get("quem") if isinstance(d.get("quem"), dict) else {}).get(c) or "") for c in self.accounts}}
        for k in KINDS:
            v = d.get(k) if isinstance(d.get(k), dict) else {}
            items = [i for i in (v.get("itens") if isinstance(v.get("itens"), list) else []) if isinstance(i, dict) and i.get("la")]
            e[k] = {"on": v.get("on") is True, "itens": [{"la": str(i["la"]), "nome": str(i.get("nome") or "") or "Sem nome", "grava": i.get("grava") is True,
                                                          "sim": i.get("sim") is True} for i in items]}
        return e

    @staticmethod
    def code(k, la):
        """O id de uma na tela: o do Google pode ser um e-mail."""
        return hashlib.sha256(f"{k} {la}".encode()).hexdigest()[:12]

    @property
    def is_available(self):
        return self.base in ("site", "aparelhos")

    def enabled(self, account=""):
        """Os tipos ligados (de uma conta). Fora do site, nenhum: um backup restaurado no Home Assistant não pede permissão a mais."""
        if not self.is_available:
            return []
        e = self.choices()
        return [k for k, t in KINDS.items() if e[k]["on"] and account in ("", t.account)]

    def scopes(self, account):
        """As permissões a mais que o login desta conta pede."""
        return [x for k in self.enabled(account) for x in KINDS[k].scopes]

    def can(self, k):
        t = KINDS[k]
        return all(self.accounts[t.account].allows(x) for x in t.scopes)

    def do_change(self, c):
        """{qual, on}: liga ou desliga; {qual, id, sim}: escolhe uma. Desligado, as escolhas ficam para quando ligar de novo."""
        k = c.get("qual")
        if k not in KINDS or not self.is_available:
            raise ValueError("Isto só existe no site, com a base da casa nele.")
        key = "on" if "on" in c else "sim"
        if not isinstance(c.get(key), bool):
            raise ValueError("Ligado ou desligado.")
        with self.lock:
            e = self.choices()
            if key == "on":
                e[k]["on"] = c["on"]
            else:
                i = next((i for i in e[k]["itens"] if self.code(k, i["la"]) == c.get("id")), None)
                if not i:
                    raise ValueError("Não achei. Toque em Atualizar agora.")
                if c["sim"] and sum(x["sim"] for x in e[k]["itens"]) >= MAX_ITEMS:
                    raise ValueError(f"Dá para escolher até {MAX_ITEMS}.")
                i["sim"] = c["sim"]
            self._write(e)
        if c.get("on") and self.can(k):
            self.search_for(k)
        self.take()

    # ---- procurar o que há na conta
    def search_for(self, k):
        """Lê as agendas ou as listas da conta. As marcadas continuam marcadas; a que saiu de lá sai daqui."""
        t = KINDS[k]
        account = self.accounts[t.account]
        with self.lock:
            if k in self.searching:
                return
            self.searching.add(k)
        try:
            who, did_find = account.who(), t.read(account)
            if not did_find:
                raise GoogleError("Não achei nenhuma lista nesta conta." if t.kind == "lista" else "Não achei nenhuma agenda nesta conta.")
            with self.lock:
                e = self.choices()
                yes = {i["la"] for i in e[k]["itens"] if i["sim"]} if e["quem"][t.account] == who else set()
                if e["quem"][t.account] != who:
                    for o, x in KINDS.items():
                        if x.account == t.account:
                            e[o]["itens"] = []
                e["quem"][t.account] = who
                e[k]["itens"] = [{**i, "nome": " ".join(i["nome"].split())[:60] or "Sem nome", "sim": i["la"] in yes} for i in did_find]
                if e != self.choices():
                    self._write(e)
            self.errors.pop(k, None)
        except GoogleError as e:
            self.errors[k] = {"texto": str(e), "link": e.link, "depois": e.after}
        finally:
            self.searched[k] = self.now()
            self.searching.discard(k)

    def refresh(self, k):
        """O Atualizar agora: o que há na conta, e o site lê tudo de novo."""
        if k not in self.enabled():
            raise ValueError("Ligue antes o que você quer atualizar.")
        if not self.can(k):
            raise ValueError(KINDS[k].missing)
        self.search_for(k)
        self.take()

    def entered(self, account):
        """Alguém entrou na conta agora: lê o que há nela."""
        for k in self.enabled(account):
            if self.can(k):
                self.search_for(k)
        self.take()

    # ---- levar ao site
    def _package(self, renew=()):
        e, accounts = self.choices(), {}
        for k in self.enabled():
            t = KINDS[k]
            account, yes = self.accounts[t.account], [i for i in e[k]["itens"] if i["sim"]]
            # sem ninguém na conta, nada vai (e a cópia do site sai); com o login vencido, vai: o que já se via continua à vista
            if not yes or e["quem"][t.account] != account.who():
                continue
            c = accounts.setdefault(t.account, {"acesso": "", "vale": 0, "parou": False, "itens": []})
            c["itens"] += [{"la": i["la"], "tipo": t.kind, "nome": i["nome"], "grava": i["grava"]} for i in yes]
        for name, c in accounts.items():
            try:
                access, until = self.accounts[name].access_until(name in renew)
                c.update(acesso=access, vale=int(until * 1000))
            except GoogleError as x:
                c["parou"] = x.login
        return accounts

    def take(self):
        """As escolhidas e o acesso, agora. Se o site diz que o acesso não serve mais, leva outro."""
        with self.carrying:
            try:
                r = self.site(self._package() if self.is_available else None)
                if r and self.base != r.get("base"):  # só agora se sabe onde está: leva de novo, com o que vale nessa base
                    self.base = str(r.get("base") or "")
                    if self.is_available:
                        r = self.site(self._package())
                elif r and self.is_available and r.get("pede"):
                    r = self.site(self._package(r["pede"])) or r
            except (OSError, ValueError) as x:
                if not self.failed:
                    self.log("Agendas de fora: não consegui falar com o site:", x)
                self.failed = True
                return
            self.failed = False
            if r is None:
                self.base, self.next_one = "", self.now() + NO_SITE
                return
            self.do_site = {"pede": r.get("pede") or [], "itens": [i for i in r.get("itens") or [] if isinstance(i, dict)]}

    def back(self):
        """De minuto em minuto: leva o acesso, e uma vez por dia procura o que há de novo na conta."""
        if self.now() < self.next_one:
            return
        self.take()
        for k in self.enabled():
            error = self.errors.get(k)
            if self.can(k) and self.now() - self.searched.get(k, 0) > (AGAIN if error and error["depois"] else DAY):
                self.search_for(k)

    # ---- a tela
    def public_item(self):
        """O que a tela vê. falta: «permitir» quando a pessoa entrou sem marcar a caixa desta parte."""
        if not self.is_available:
            return {"disponivel": False}
        e, r = self.choices(), {"disponivel": True}
        how = {(i.get("conta"), i.get("tipo"), i.get("la")): i for i in self.do_site["itens"]}
        for k, t in KINDS.items():
            account = self.accounts[t.account]
            inside, my_one = account.is_connected(), e["quem"][t.account] == account.who()
            error = self.errors.get(k) or {}
            r[k] = {"on": e[k]["on"], "falta": "permitir" if e[k]["on"] and inside and not self.can(k) else "", "erro": error.get("texto") or "", "link": error.get("link"),
                    "itens": [{"id": self.code(k, i["la"]), "nome": i["nome"], "grava": i["grava"], "sim": i["sim"],
                               "erro": str((how.get((t.account, t.kind, i["la"])) or {}).get("erro") or "") if i["sim"] else ""} for i in e[k]["itens"]] if my_one else []}
        return r

    def forget(self):
        """Depois do Começar do zero: as escolhas saíram com os dados, e as cópias saem do site."""
        self.errors, self.searched = {}, {}
        if self.is_available:
            self.take()
