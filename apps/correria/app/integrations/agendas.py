"""As agendas do Google e do Outlook e as listas do Google Tasks no site próprio, sem o Home Assistant (ele já tem as dele).

Aqui ficam o login (google_conta.py e microsoft_conta.py) e as escolhas: que agendas e que listas aparecem. Quem lê e grava nelas é a ponte do site
(site/app/lib/fora.js), que as mostra aos apps ao lado das dela: a cada minuto o CorrerIA leva até lá as escolhidas e o acesso de uma hora, pelo
mesmo caminho do Home Assistant (POST /core/api/correria/agendas), e ouve como cada uma está. O acesso duradouro nunca sai daqui. No Home Assistant
de verdade esse endereço não existe, e com a base da casa nele o site diz base «ha»: nos dois casos as chaves nem aparecem, porque as agendas do
Google e do Outlook chegam pela integração dele.

As escolhas ficam em /data/agendas.json, que entra no backup. Elas são da conta que entrou: com outra conta, começam de novo. Uma procura que falha
ou volta sem nenhuma não muda as escolhas. Só biblioteca padrão."""
import hashlib
import threading
import time
import urllib.parse

from integrations import google_conta
from integrations import microsoft_conta
from integrations.google_conta import ErroGoogle

DIA, MINUTO = 86400, 60
DE_NOVO = 600  # a procura que falhou por um tempo (a rede, o Google fora do ar) tenta de novo em 10 minutos
SEM_SITE = 3600  # no Home Assistant de verdade, pergunta de novo de hora em hora
MAX_ITENS = 40
CALENDARIOS = "https://www.googleapis.com/calendar/v3/users/me/calendarList"
LISTAS = "https://tasks.googleapis.com/tasks/v1/users/@me/lists"
DO_OUTLOOK = microsoft_conta.GRAPH + "/me/calendars"


def _paginas(conta, url, q):
    itens, pagina = [], ""
    for _ in range(20):
        r = conta.pedir("GET", url + "?" + urllib.parse.urlencode({**q, **({"pageToken": pagina} if pagina else {})}))
        itens += [x for x in r.get("items") or [] if isinstance(x, dict) and x.get("id")]
        pagina = r.get("nextPageToken")
        if not pagina:
            break
    return itens


def agendas_google(conta, url=CALENDARIOS):
    """As agendas da conta, a principal primeiro. A de quem só dá para ver o ocupado (freeBusyReader) não entra. A principal costuma ter o
    e-mail como nome, e o id também é ele: vira «Agenda do Google» e «primary».
    https://developers.google.com/workspace/calendar/api/v3/reference/calendarList"""
    l = []
    for x in _paginas(conta, url, {"maxResults": 250, "minAccessRole": "reader", "fields": "nextPageToken,items(id,summary,summaryOverride,primary,accessRole)"}):
        nome, minha = str(x.get("summaryOverride") or x.get("summary") or ""), x.get("primary") is True
        l.append({"la": "primary" if minha else str(x["id"]), "nome": "Agenda do Google" if minha and "@" in nome else nome,
                  "grava": x.get("accessRole") in ("owner", "writer", "writerWithoutPrivateAccess")})
    return sorted(l, key=lambda i: (i["la"] != "primary", not i["grava"]))


def listas_google(conta, url=LISTAS):
    """As listas do Google Tasks. https://developers.google.com/workspace/tasks/reference/rest/v1/tasklists/list"""
    return [{"la": str(x["id"]), "nome": str(x.get("title") or ""), "grava": True} for x in _paginas(conta, url, {"maxResults": 100})]


def agendas_outlook(conta, url=DO_OUTLOOK):
    """As agendas da conta, a principal primeiro. https://learn.microsoft.com/graph/api/user-list-calendars"""
    base, itens, onde = url.rsplit("/me/", 1)[0] + "/", [], url + "?" + urllib.parse.urlencode({"$top": 100, "$select": "id,name,canEdit,isDefaultCalendar"})
    while onde.startswith(base) and len(itens) < 1000:  # a página seguinte tem de ser do mesmo lugar: o acesso não vai para outro
        r = conta.pedir(onde)
        itens += [x for x in r.get("value") or [] if isinstance(x, dict) and x.get("id")]
        onde = str(r.get("@odata.nextLink") or "")
    l = [{"la": str(x["id"]), "nome": "Agenda do Outlook" if x.get("isDefaultCalendar") is True else str(x.get("name") or ""), "grava": x.get("canEdit") is True,
          "minha": x.get("isDefaultCalendar") is True} for x in itens]
    return [{k: i[k] for k in ("la", "nome", "grava")} for i in sorted(l, key=lambda i: (not i["minha"], not i["grava"]))]


class Tipo:
    """conta: de quem é o login; tipo: agenda ou lista, para o site; escopos: as permissões que precisa; falta: a frase sem elas."""

    def __init__(self, conta, tipo, nome, escopos, falta, ler):
        self.conta, self.tipo, self.nome, self.escopos, self.falta, self.ler = conta, tipo, nome, escopos, falta, ler


TIPOS = {
    "google_agenda": Tipo("google", "agenda", "Google Agenda", google_conta.AGENDA, google_conta.PERMITIR_AGENDA, agendas_google),
    "google_tarefas": Tipo("google", "lista", "Google Tasks", google_conta.TAREFAS, google_conta.PERMITIR_TAREFAS, listas_google),
    "outlook": Tipo("outlook", "agenda", "Outlook", (microsoft_conta.AGENDA,), microsoft_conta.FALTOU, agendas_outlook),
}


class Agendas:
    """contas: {"google": a google_conta.Conta, "outlook": a microsoft_conta.Conta}. ler e gravar: as escolhas. site(contas ou None): leva (ou só pergunta) e devolve o que o
    site responde; None quando não há site (o Home Assistant de verdade)."""

    def __init__(self, contas, ler, gravar, site, log=print, agora=time.time):
        self.contas, self._ler, self._gravar, self.site, self.log, self.agora = contas, ler, gravar, site, log, agora
        self.trava, self.levando = threading.RLock(), threading.Lock()
        self.base, self.proxima = "", 0.0  # a base que o site disse, e quando perguntar de novo
        self.do_site = {"pede": [], "itens": []}
        self.erros, self.procurou = {}, {}  # de cada tipo: a falha da última procura, e quando foi
        self.procurando = set()
        self.falhou = False

    # ---- as escolhas
    def escolhas(self):
        d = self._ler()
        d = d if isinstance(d, dict) else {}
        e = {"quem": {c: str((d.get("quem") if isinstance(d.get("quem"), dict) else {}).get(c) or "") for c in self.contas}}
        for k in TIPOS:
            v = d.get(k) if isinstance(d.get(k), dict) else {}
            itens = [i for i in (v.get("itens") if isinstance(v.get("itens"), list) else []) if isinstance(i, dict) and i.get("la")]
            e[k] = {"on": v.get("on") is True, "itens": [{"la": str(i["la"]), "nome": str(i.get("nome") or "") or "Sem nome", "grava": i.get("grava") is True,
                                                          "sim": i.get("sim") is True} for i in itens]}
        return e

    @staticmethod
    def codigo(k, la):
        """O id de uma na tela: o do Google pode ser um e-mail."""
        return hashlib.sha256(f"{k} {la}".encode()).hexdigest()[:12]

    @property
    def disponivel(self):
        return self.base in ("site", "aparelhos")

    def ligados(self, conta=""):
        """Os tipos ligados (de uma conta). Fora do site, nenhum: um backup restaurado no Home Assistant não pede permissão a mais."""
        if not self.disponivel:
            return []
        e = self.escolhas()
        return [k for k, t in TIPOS.items() if e[k]["on"] and conta in ("", t.conta)]

    def escopos(self, conta):
        """As permissões a mais que o login desta conta pede."""
        return [x for k in self.ligados(conta) for x in TIPOS[k].escopos]

    def pode(self, k):
        t = TIPOS[k]
        return all(self.contas[t.conta].permite(x) for x in t.escopos)

    def mudar(self, c):
        """{qual, on}: liga ou desliga; {qual, id, sim}: escolhe uma. Desligado, as escolhas ficam para quando ligar de novo."""
        k = c.get("qual")
        if k not in TIPOS or not self.disponivel:
            raise ValueError("Isto só existe no site, com a base da casa nele.")
        chave = "on" if "on" in c else "sim"
        if not isinstance(c.get(chave), bool):
            raise ValueError("Ligado ou desligado.")
        with self.trava:
            e = self.escolhas()
            if chave == "on":
                e[k]["on"] = c["on"]
            else:
                i = next((i for i in e[k]["itens"] if self.codigo(k, i["la"]) == c.get("id")), None)
                if not i:
                    raise ValueError("Não achei. Toque em Atualizar agora.")
                if c["sim"] and sum(x["sim"] for x in e[k]["itens"]) >= MAX_ITENS:
                    raise ValueError(f"Dá para escolher até {MAX_ITENS}.")
                i["sim"] = c["sim"]
            self._gravar(e)
        if c.get("on") and self.pode(k):
            self.procurar(k)
        self.levar()

    # ---- procurar o que há na conta
    def procurar(self, k):
        """Lê as agendas ou as listas da conta. As marcadas continuam marcadas; a que saiu de lá sai daqui."""
        t = TIPOS[k]
        conta = self.contas[t.conta]
        with self.trava:
            if k in self.procurando:
                return
            self.procurando.add(k)
        try:
            quem, achou = conta.quem(), t.ler(conta)
            if not achou:
                raise ErroGoogle("Não achei nenhuma lista nesta conta." if t.tipo == "lista" else "Não achei nenhuma agenda nesta conta.")
            with self.trava:
                e = self.escolhas()
                sim = {i["la"] for i in e[k]["itens"] if i["sim"]} if e["quem"][t.conta] == quem else set()
                if e["quem"][t.conta] != quem:
                    for o, x in TIPOS.items():
                        if x.conta == t.conta:
                            e[o]["itens"] = []
                e["quem"][t.conta] = quem
                e[k]["itens"] = [{**i, "nome": " ".join(i["nome"].split())[:60] or "Sem nome", "sim": i["la"] in sim} for i in achou]
                if e != self.escolhas():
                    self._gravar(e)
            self.erros.pop(k, None)
        except ErroGoogle as e:
            self.erros[k] = {"texto": str(e), "link": e.link, "depois": e.depois}
        finally:
            self.procurou[k] = self.agora()
            self.procurando.discard(k)

    def atualizar(self, k):
        """O Atualizar agora: o que há na conta, e o site lê tudo de novo."""
        if k not in self.ligados():
            raise ValueError("Ligue antes o que você quer atualizar.")
        if not self.pode(k):
            raise ValueError(TIPOS[k].falta)
        self.procurar(k)
        self.levar()

    def entrou(self, conta):
        """Alguém entrou na conta agora: lê o que há nela."""
        for k in self.ligados(conta):
            if self.pode(k):
                self.procurar(k)
        self.levar()

    # ---- levar ao site
    def _pacote(self, renovar=()):
        e, contas = self.escolhas(), {}
        for k in self.ligados():
            t = TIPOS[k]
            conta, sim = self.contas[t.conta], [i for i in e[k]["itens"] if i["sim"]]
            # sem ninguém na conta, nada vai (e a cópia do site sai); com o login vencido, vai: o que já se via continua à vista
            if not sim or e["quem"][t.conta] != conta.quem():
                continue
            c = contas.setdefault(t.conta, {"acesso": "", "vale": 0, "parou": False, "itens": []})
            c["itens"] += [{"la": i["la"], "tipo": t.tipo, "nome": i["nome"], "grava": i["grava"]} for i in sim]
        for nome, c in contas.items():
            try:
                acesso, ate = self.contas[nome].acesso_ate(nome in renovar)
                c.update(acesso=acesso, vale=int(ate * 1000))
            except ErroGoogle as x:
                c["parou"] = x.login
        return contas

    def levar(self):
        """As escolhidas e o acesso, agora. Se o site diz que o acesso não serve mais, leva outro."""
        with self.levando:
            try:
                r = self.site(self._pacote() if self.disponivel else None)
                if r and self.base != r.get("base"):  # só agora se sabe onde está: leva de novo, com o que vale nessa base
                    self.base = str(r.get("base") or "")
                    if self.disponivel:
                        r = self.site(self._pacote())
                elif r and self.disponivel and r.get("pede"):
                    r = self.site(self._pacote(r["pede"])) or r
            except (OSError, ValueError) as x:
                if not self.falhou:
                    self.log("Agendas de fora: não consegui falar com o site:", x)
                self.falhou = True
                return
            self.falhou = False
            if r is None:
                self.base, self.proxima = "", self.agora() + SEM_SITE
                return
            self.do_site = {"pede": r.get("pede") or [], "itens": [i for i in r.get("itens") or [] if isinstance(i, dict)]}

    def volta(self):
        """De minuto em minuto: leva o acesso, e uma vez por dia procura o que há de novo na conta."""
        if self.agora() < self.proxima:
            return
        self.levar()
        for k in self.ligados():
            erro = self.erros.get(k)
            if self.pode(k) and self.agora() - self.procurou.get(k, 0) > (DE_NOVO if erro and erro["depois"] else DIA):
                self.procurar(k)

    # ---- a tela
    def publico(self):
        """O que a tela vê. falta: «permitir» quando a pessoa entrou sem marcar a caixa desta parte."""
        if not self.disponivel:
            return {"disponivel": False}
        e, r = self.escolhas(), {"disponivel": True}
        como = {(i.get("conta"), i.get("tipo"), i.get("la")): i for i in self.do_site["itens"]}
        for k, t in TIPOS.items():
            conta = self.contas[t.conta]
            dentro, meu = conta.conectado(), e["quem"][t.conta] == conta.quem()
            erro = self.erros.get(k) or {}
            r[k] = {"on": e[k]["on"], "falta": "permitir" if e[k]["on"] and dentro and not self.pode(k) else "", "erro": erro.get("texto") or "", "link": erro.get("link"),
                    "itens": [{"id": self.codigo(k, i["la"]), "nome": i["nome"], "grava": i["grava"], "sim": i["sim"],
                               "erro": str((como.get((t.conta, t.tipo, i["la"])) or {}).get("erro") or "") if i["sim"] else ""} for i in e[k]["itens"]] if meu else []}
        return r

    def esquecer(self):
        """Depois do Começar do zero: as escolhas saíram com os dados, e as cópias saem do site."""
        self.erros, self.procurou = {}, {}
        if self.disponivel:
            self.levar()
