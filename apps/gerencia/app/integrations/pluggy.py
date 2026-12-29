"""O extrato que chega sozinho, pelo Open Finance. A pessoa liga os bancos dela no Meu Pluggy (meu.pluggy.ai) e cria lá o acesso à API;
daqui só se lê, com o Client ID, o Client Secret e o código de cada conexão (o itemId).

As chaves, as conexões e o que já veio ficam em /data/bancos.json (600), fora do banco de dados e das exportações. O que é novo vai para
quem chama, que põe na fila do Para conferir. Documento de quem pagou ou recebeu não se guarda.

O jeito da API: a apiKey vale 2 horas (o app troca antes); /v2/transactions, de 500 em 500; no cartão, o gasto vem positivo, e na conta o
`type` diz (DEBIT ou CREDIT); a data é um instante, e meia-noite em ponto é o dia escrito."""
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timedelta, timezone

from integrations import brasilapi
from services import calc
from services import bank_statement

API = os.environ.get("GERENCIA_PLUGGY") or "https://api.pluggy.ai"
RE_CODIGO = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
HORAS = 6           # de quanto em quanto tempo o app olha
WARNS_BEFORE = 15  # dias: quanto antes de a autorização de um banco acabar o Agora avisa
DIAS = 30           # quantos dias para trás cada olhada relê: o banco põe coisa com a data de antes
MAX_CONEXOES = 20
PAGINAS = 20
VALE = 110 * 60     # a apiKey dura 2 horas
SEM_CHAVE = "Ponha as chaves da Pluggy primeiro."


class Erro(Exception):
    """tipo: chaves (a pessoa tem de trocar), sumiu (a conexão não existe) ou "" (tenta de novo mais tarde)."""

    def __init__(self, frase, tipo=""):
        super().__init__(frase)
        self.tipo = tipo


def _http(caminho, corpo=None, chave="", timeout=25):
    cab = {"Accept": "application/json", "User-Agent": "GerencIA (Home Assistant)"}
    if corpo is not None:
        cab["Content-Type"] = "application/json"
    if chave:
        cab["X-API-KEY"] = chave
    req = urllib.request.Request(API + caminho, headers=cab, data=None if corpo is None else json.dumps(corpo).encode())
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            d = json.loads(r.read(8_000_000))
    except urllib.error.HTTPError as e:
        try:
            cod = str(json.loads(e.read(20_000)).get("codeDescription") or "")
        except (OSError, ValueError, AttributeError):
            cod = ""
        e.close()
        if cod == "CLIENT_SECRET_EXPIRED":
            raise Erro("O Client Secret venceu. Crie outro no Meu Pluggy e cole aqui.", "chaves") from None
        if e.code in (401, 403) and not chave:
            raise Erro("A Pluggy não aceitou essas chaves.", "chaves") from None
        if e.code in (401, 403):
            raise Erro("A Pluggy não deixou ler.", "entrar") from None
        if e.code in (400, 404):
            raise Erro("A Pluggy não achou essa conexão.", "sumiu") from None
        raise Erro("A Pluggy pediu para esperar. O GerencIA tenta de novo mais tarde." if e.code == 429 else f"A Pluggy respondeu com erro {e.code}.") from None
    except (OSError, ValueError, http.client.HTTPException):
        raise Erro("Sem resposta da Pluggy.") from None
    if not isinstance(d, dict):
        raise Erro("A Pluggy respondeu algo que não entendi.")
    return d


class Cliente:
    """Quem fala com a Pluggy, com a apiKey guardada só na memória."""

    def __init__(self, cid, segredo):
        self.cid, self.segredo, self.chave, self.ate = cid, segredo, "", 0

    def entrar(self):
        self.chave = str(_http("/auth", {"clientId": self.cid, "clientSecret": self.segredo}).get("apiKey") or "")
        if not self.chave:
            raise Erro("A Pluggy não aceitou essas chaves.", "chaves")
        self.ate = time.time() + VALE

    def ler(self, caminho):
        if not self.chave or time.time() > self.ate:
            self.entrar()
        try:
            return _http(caminho, chave=self.chave)
        except Erro as e:
            if e.tipo != "entrar":
                raise
        self.entrar()  # a chave caiu antes da hora
        try:
            return _http(caminho, chave=self.chave)
        except Erro as e:
            raise Erro(str(e)) if e.tipo == "entrar" else e from None

    def conexao(self, item):
        return self.ler("/items/" + item)

    def contas(self, item):
        return [x for x in self.ler("/accounts?itemId=" + item).get("results") or [] if isinstance(x, dict) and x.get("id")]

    def lancamentos(self, conta, de, ate):
        base = "/v2/transactions"
        q, out = "?" + urllib.parse.urlencode({"accountId": conta, "dateFrom": de, "dateTo": ate}), []
        for _ in range(PAGINAS):
            r = self.ler(base + q)
            out += [x for x in r.get("results") or [] if isinstance(x, dict) and x.get("id")]
            prox = str(r.get("next") or "")
            if not prox:
                break
            q = prox if prox.startswith("?") else "?" + urllib.parse.urlencode({"accountId": conta, "dateFrom": de, "dateTo": ate, "after": prox})
        return out


def _texto(v, n=80):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:n].strip()


def _instante(v):
    try:
        q = datetime.fromisoformat(str(v or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    return q.astimezone(timezone.utc).replace(tzinfo=None) if q.tzinfo else q


def dia(v):
    """O dia de um lançamento: com hora, no horário daqui; meia-noite em ponto é o dia que está escrito."""
    q = _instante(v)
    if not q:
        return ""
    return (q - timedelta(hours=3) if (q.hour, q.minute, q.second) != (0, 0, 0) else q).date().isoformat()


def precisa_entrar(x, agora):
    """A conexão parou até a pessoa entrar de novo no Meu Pluggy?"""
    vence = _instante(x.get("consentExpiresAt"))
    return (x.get("status") in ("LOGIN_ERROR", "WAITING_USER_ACTION") or str(x.get("executionStatus") or "").startswith("USER_AUTHORIZATION")
            or bool(vence and vence < agora))


def ler_conta(x):
    """A conta do jeito que o app guarda: {id, nome, final, cartao, dono}."""
    cartao = x.get("type") == "CREDIT"
    num = re.sub(r"\D", "", str(x.get("number") or ""))[-4:]
    nome = _texto(x.get("marketingName") or x.get("name"), 40)
    return {"id": str(x["id"]), "nome": nome or ("Cartão" if cartao else "Poupança" if x.get("subtype") == "SAVINGS_ACCOUNT" else "Conta corrente"),
            "final": num, "cartao": cartao, "dono": _texto(x.get("owner"), 60).title()}


def nome_banco(conexao, contas):
    """O nome do banco: o da conexão ou, se ela é o próprio Meu Pluggy, o do código do banco no número da conta."""
    nome = _texto((conexao.get("connector") or {}).get("name"), 40)
    if nome and re.sub(r"\W", "", nome.lower()) != "meupluggy":
        oficial = brasilapi.por_nome(nome)
        return oficial["nome"] if oficial else nome
    for c in contas:
        cod = str((c.get("bankData") or {}).get("transferNumber") or "").split("/")[0].strip()
        b = brasilapi.por_codigo(cod.zfill(3)) if cod.isdigit() and len(cod) <= 3 else None
        if b:
            return b["nome"]
    return "Meu Pluggy"


def linha(t, conta, hoje):
    """Um lançamento da Pluggy como o extrato.ler entrega (o valor com o sinal da conta: negativo é gasto), ou None se não é para trazer:
    sem valor, com a data para a frente ou agendado na conta."""
    v = calc.num(t.get("amountInAccountCurrency")) or calc.num(t.get("amount"))
    d = dia(t.get("date"))
    if not v or not d or d > hoje or (not conta["cartao"] and t.get("status") == "PENDING"):
        return None
    saiu = v > 0 if conta["cartao"] else t["type"] == "DEBIT" if t.get("type") in ("DEBIT", "CREDIT") else v < 0
    nome = _texto(re.sub(r"\s*\|\s*", " · ", str(t.get("description") or t.get("descriptionRaw") or "")))
    pag = t.get("paymentData") if isinstance(t.get("paymentData"), dict) else {}
    outro = pag.get("receiver" if saiu else "payer")
    quem = _texto((outro if isinstance(outro, dict) else {}).get("name"), 40).title()
    if quem and bank_statement._chato(quem) not in bank_statement._chato(nome):  # «Pix enviado» não diz para quem
        nome = _texto(f"{nome} · {quem}" if nome else quem)
    m = t.get("creditCardMetadata") if isinstance(t.get("creditCardMetadata"), dict) else {}
    n, de = int(calc.num(m.get("installmentNumber")) or 0), int(calc.num(m.get("totalInstallments")) or 0)
    parcela = (n, de) if de > 1 and 1 <= n <= de else (0, 0)
    return {"data": d, "nome": nome, "valor": round(-abs(v) if saiu else abs(v), 2), "id": str(t["id"]), "parcela_atual": parcela[0], "parcelas_total": parcela[1]}


def marca(x):
    """O que não muda quando o mesmo lançamento volta com outro número."""
    return f"{x['data']}|{x['valor']:.2f}|{bank_statement._chato(x['nome'])[:8]}"


def novos(linhas, vistos):
    """(as que não tinham vindo, os vistos que ficam). O mesmo lançamento troca de número quando sai de pendente ou quando o banco é ligado
    de novo: se um dos vistos sumiu e veio um igual a ele, é ele."""
    agora = {x["id"] for x in linhas}
    livres = Counter(m for i, m in vistos.items() if i not in agora)
    out, fica = [], {i: m for i, m in vistos.items() if i in agora}
    for x in linhas:
        if x["id"] in vistos:
            continue
        m = marca(x)
        if livres[m] > 0:
            livres[m] -= 1
            fica[x["id"]] = m
        else:
            out.append(x)
    for i, m in vistos.items():  # os que sumiram e nada trocou: ficam enquanto a data deles ainda se relê
        if i not in agora and livres[m] > 0:
            livres[m] -= 1
            fica[i] = m
    return out, fica


class Bancos:
    """As chaves, as conexões e o que já veio. `gravar(texto)` guarda o arquivo com a permissão certa."""

    def __init__(self, arq, gravar, log, agora=datetime.now):
        self.arq, self.gravar, self.log, self.agora = arq, gravar, log, agora
        self.trava, self._cli = threading.RLock(), None

    def ler(self):
        try:
            with open(self.arq, encoding="utf-8") as f:
                b = json.load(f)
            return b if isinstance(b, dict) else {}
        except (OSError, ValueError):
            return {}

    def _guardar(self, b):
        self.gravar(json.dumps(b, ensure_ascii=False))

    def _cliente(self, b):
        if not b.get("id") or not b.get("segredo"):
            raise Erro(SEM_CHAVE, "chaves")
        if not self._cli or (self._cli.cid, self._cli.segredo) != (b["id"], b["segredo"]):
            self._cli = Cliente(b["id"], b["segredo"])
        return self._cli

    def estado(self):
        """Para a tela: do segredo, só o fim."""
        b = self.ler()
        return {"tem": bool(b.get("id") and b.get("segredo")), "fim": "••••" + str(b.get("segredo") or "")[-4:] if b.get("segredo") else "",
                "atualizado_em": b.get("em") or "", "erro": b.get("erro") or "", "trocar": b.get("tipo") == "chaves",
                "bancos": [{"item": i["item"], "nome": i["nome"], "situacao": i.get("situacao") or "ok", "ate": i.get("ate") or "",
                            "contas": [{k: c.get(k) for k in ("id", "nome", "final", "cartao", "on")} for c in i.get("contas") or []]} for i in b.get("itens") or []]}

    def parados(self):
        """[(chave, de quem, o que fazer)]: o que a pessoa precisa resolver para o extrato voltar a chegar."""
        b = self.ler()
        if b.get("tipo") == "chaves" and b.get("itens"):
            return [("chaves", "Open Finance", b.get("erro") or "Troque as chaves da Pluggy")]
        return [(i["item"], i["nome"], "Entre de novo no Meu Pluggy" if i["situacao"] == "entrar" else "A conexão saiu do Meu Pluggy")
                for i in b.get("itens") or [] if i.get("situacao") in ("entrar", "sumiu")]

    def vencendo(self):
        """[(chave, de quem, o que fazer)]: os bancos com a autorização perto do fim, pela data que a Pluggy informa."""
        today, soon = self.agora().date().isoformat(), (self.agora().date() + timedelta(days=WARNS_BEFORE)).isoformat()
        return [(i["item"], i["nome"], f"A autorização vence em {'/'.join(reversed(i['ate'].split('-')))}. Entre de novo no Meu Pluggy.")
                for i in self.ler().get("itens") or [] if (i.get("situacao") or "ok") == "ok" and today <= (i.get("ate") or "") <= soon]

    def na_hora(self):
        b = self.ler()
        if not b.get("segredo") or not b.get("itens"):
            return False
        tentou = _instante(b.get("tentou"))
        return not tentou or not timedelta(0) <= self.agora() - tentou < timedelta(hours=HORAS)

    def _ver(self, cli, item, antes=None):
        """A conexão como está agora: o nome, a situação e as contas (as novas entram ligadas, desde o começo do mês)."""
        x, contas = cli.conexao(item), cli.contas(item)
        tinha = {c["id"]: c for c in (antes or {}).get("contas") or []}
        desde = self.agora().date().replace(day=1).isoformat()
        lidas = [ler_conta(c) for c in contas]
        entrar = precisa_entrar(x, self.agora())
        return {"item": item, "ate": dia(x.get("consentExpiresAt")), "nome": (antes or {}).get("nome") or nome_banco(x, contas), "situacao": "entrar" if entrar else "ok",
                # sem a autorização, a Pluggy devolve a lista vazia: as contas de antes ficam
                "contas": [{**c, "on": tinha.get(c["id"], {}).get("on", True), "desde": tinha.get(c["id"], {}).get("desde", desde)} for c in lidas]
                or list(tinha.values())}

    def mudar(self, c):
        """{id, segredo}: confere e guarda as chaves · {item}: liga um banco · {tirar: item} · {conta, on} · {apagar: true}."""
        with self.trava:
            b = self.ler()
            if c.get("apagar") is True:
                self._cli = None
                return self._guardar({})
            if "conta" in c:
                for i in b.get("itens") or []:
                    for x in i.get("contas") or []:
                        if x["id"] == c["conta"]:
                            x["on"] = c.get("on") is True
                return self._guardar(b)
            if "tirar" in c:
                sai = [i for i in b.get("itens") or [] if i["item"] == c["tirar"]]
                b["itens"] = [i for i in b.get("itens") or [] if i["item"] != c["tirar"]]
                for i in sai:
                    for x in i.get("contas") or []:
                        (b.get("vistos") or {}).pop(x["id"], None)
                return self._guardar(b)
            try:
                if "segredo" in c or "id" in c:
                    cid, seg = str(c.get("id") or b.get("id") or "").strip().lower(), str(c.get("segredo") or "").strip()
                    if not RE_CODIGO.fullmatch(cid):
                        raise ValueError("Cole o Client ID do Meu Pluggy.")
                    if not 8 <= len(seg) <= 300 or re.search(r"\s", seg):
                        raise ValueError("Cole o Client Secret do Meu Pluggy.")
                    novo = {**b, "id": cid, "segredo": seg, "erro": "", "tipo": "", "tentou": ""}
                    self._cliente(novo).entrar()
                    b = novo
                if c.get("item"):
                    item = str(c["item"]).strip().lower()
                    if not RE_CODIGO.fullmatch(item):
                        raise ValueError("Cole o itemId da conexão, como está no Meu Pluggy.")
                    if any(i["item"] == item for i in b.get("itens") or []):
                        raise ValueError("Esse banco já está aqui.")
                    if len(b.get("itens") or []) >= MAX_CONEXOES:
                        raise ValueError(f"O limite é de {MAX_CONEXOES} bancos.")
                    b.setdefault("itens", []).append(self._ver(self._cliente(b), item))
                    b["tentou"] = ""
            except Erro as e:
                self._cli = None
                raise ValueError(str(e)) from None
            self._guardar(b)
        return None

    def buscar(self, receber):
        """Lê cada conta ligada e entrega o que é novo a `receber(banco, conta, linhas)`, que devolve os ids que ficaram com ele (os outros
        voltam na próxima). Devolve quantos lançamentos ficaram."""
        with self.trava:
            b, quantos, erro = self.ler(), 0, None
            if not b.get("itens"):
                return 0
            hoje = self.agora().date()
            b["tentou"] = self.agora().isoformat(timespec="seconds")
            try:
                cli = self._cliente(b)
                for n, i in enumerate(b["itens"]):
                    try:
                        i = b["itens"][n] = self._ver(cli, i["item"], i)
                    except Erro as e:
                        if e.tipo != "sumiu":
                            raise
                        i["situacao"] = "sumiu"
                    if i["situacao"] != "ok":
                        continue
                    for c in i["contas"]:
                        if c["on"]:
                            quantos += self._conta(cli, b, i, c, hoje, receber)
            except Erro as e:
                erro = e
                self.log("Open Finance:", e)
            b.update(erro=str(erro or ""), tipo=erro.tipo if erro else "")
            if not erro:
                b["em"] = b["tentou"]
            self._guardar(b)
            return quantos

    def _conta(self, cli, b, i, c, hoje, receber):
        de = max(c["desde"], (hoje - timedelta(days=DIAS)).isoformat())
        linhas = [x for x in (linha(t, c, hoje.isoformat()) for t in cli.lancamentos(c["id"], de, hoje.isoformat())) if x and x["data"] >= de]
        vistos = (b.setdefault("vistos", {})).get(c["id"]) or {}
        chegou, fica = novos(linhas, vistos)
        ficaram = receber(i["nome"], c, chegou) if chegou else []
        fica.update({x["id"]: marca(x) for x in chegou if x["id"] in ficaram})
        b["vistos"][c["id"]] = {k: m for k, m in fica.items() if m[:10] >= de}
        self._guardar(b)  # conta a conta: se o app cair no meio, o que já está na fila não entra de novo
        return len(ficaram)
