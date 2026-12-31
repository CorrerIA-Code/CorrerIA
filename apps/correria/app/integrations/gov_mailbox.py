"""Os e-mails do governo no Gmail da casa, com a conta do Google (google_account.py); as contas puras são do gov_rules.py.

De tempos em tempos, lê os e-mails novos dos remetentes escolhidos que chegaram depois de ligar. Só leitura: lá nada muda, nem o «não
lido». Cada um vira uma mensagem na Conversa e um aviso no celular, com o resumo da IA (que lê sem ferramenta nenhuma) ou, sem ela, com o
assunto. O corpo nunca é guardado nem vai para o registro, e nada é lançado sozinho.

Mais duas listas de remetentes: a dos compromissos (agenda), de que a IA tira o dia, a hora e o local para a pessoa pôr na agenda (sem o
dia certo, nada); e a das encomendas (entregas), que junta os vários e-mails da mesma compra numa encomenda só (parcel_rules.py).

As escolhas ficam em /data/emails_gov.json, que entra no backup. O que chegou nos últimos 30 dias, desde quando e o erro ficam em
/data/emails_gov_estado.json, fora dele: num computador novo ou com outra conta do Google, começa dos e-mails que chegarem dali em
diante."""
import concurrent.futures
import base64
import json
import os
import re
import threading
import time
import urllib.parse
from datetime import datetime

from data import tables
from services import email_events
from services import parcel_phrases
from services import parcel_rules
from helpers.cut import cut
from services import gov_rules
from services import missing_receipt
from integrations import notebook
from integrations.google_account import GoogleError
import contextlib
from shared import api_versions
from shared.text_sizes import NAME

GMAIL = "https://gmail.googleapis.com/gmail/{v}/users/me/messages"
READ = "https://www.googleapis.com/auth/gmail.readonly"
ALLOW = "Falta permitir o Gmail. Entre com o Google de novo e marque a caixa do Gmail."
DAY = 86400
DAYS = 30  # quanto tempo o que chegou fica guardado
PER_TIME = 20  # lidos em cada volta; o resto, na do minuto seguinte
PAGES = 5  # de 100 e-mails, no máximo, em cada procura
MINUTES = (15, 10080)  # entre uma procura e outra: de 15 minutos a 7 dias
WAITS = (5, 15, 60, 180)  # os minutos até tentar de novo com a rede, o limite ou o Google fora do ar
AGAIN, AGAIN_UNTIL = 600, 7200  # o aviso que não saiu: de 10 em 10 minutos, por 2 horas; depois, junto com cada procura
SENDERS_A_SEARCH = 25  # os de cada busca no Gmail: uma lista grande demais numa só não cabe no endereço
ITS = {"SENT", "DRAFT", "CHAT"}  # o que a própria pessoa escreveu
STORES_DAYS, STORES_READ = 1095, 100  # o Procurar lojas: até onde vai, e quantos e-mails lê a cada toque (só o cabeçalho)
TIME_RE = re.compile(r"([01]\d|2[0-3]):[0-5]\d")
NO_AI_AFTER = 3  # a IA que não responde: tenta de novo antes de mandar o e-mail só com o assunto


class NoAi(Exception):
    """A IA não respondeu na hora de ler: esse e-mail fica para a volta seguinte."""


class AiUnavailable(Exception):
    """A IA segue sem responder. Sem ela não há compromisso: o e-mail fica para a próxima procura, sem segurar os do governo."""


def _number(v, default_value=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default_value


def _pure(t):
    """Texto de fora numa mensagem da Conversa: sem os sinais que lá viram link, imagem, título ou negrito."""
    return " ".join(re.sub(r"[*_`#|~\\]", " ", str(t or "")).translate(str.maketrans("[]<>", "()‹›")).split())


def _gmail():
    return api_versions.address("gmail", GMAIL)


def domain_store(domain):
    """O domínio da loja, sem o que vem na frente: envios.loja.com.br vira loja.com.br. Assim um remetente só vale para todos os dela."""
    p = domain.split(".")
    return ".".join(p[-3:] if len(p) > 2 and len(p[-1]) == 2 and len(p[-2]) <= 3 else p[-2:])


def brl(v):
    return "R$ " + f"{v:,.2f}".replace(",", "x").replace(".", ",").replace("x", ".")


def br_day(iso):
    a, m, d = str(iso)[:10].split("-")
    return f"{d}/{m}/{a}"


def detail(it):
    """O valor e a data numa linha: «R$ 830,00, vence em 15/01/2027»; no prazo, «até 15/01/2027»."""
    due = it.get("vencimento") and br_day(it["vencimento"])
    if it.get("valor"):
        return brl(it["valor"]) + (f", vence em {due}" if due else "")
    return f"até {due}" if due else ""


def whose(name, address):
    """«Detran (detran.sc.gov.br)»: o nome, cada um escreve o que quer; o domínio é o que o Gmail conferiu."""
    return f"{name} ({address.rpartition('@')[2]})" if name else address


def fake_sentence(sender):
    """Quem se diz do remetente e não passou. Sem o assunto e sem o link: o golpe da multa falsa é comum."""
    who = "se diz do governo" if sender == gov_rules.GOV or sender.endswith("." + gov_rules.GOV) else f"diz ser de {sender}"
    return f"Um e-mail que {who} não passou na conferência do Gmail. Não abra os links desse e-mail."


def message(it):
    """O que chega na Conversa."""
    if it["tipo"] == "falso":
        return fake_sentence(it["de"])
    if it["tipo"] == "compromisso":
        return email_events.message(it)
    more = detail(it)
    return "\n".join(x for x in (f"**{it['titulo']}**", f"{it['de']}, {br_day(it['dia'])}", it["resumo"], more[:1].upper() + more[1:], it["onde"]) if x)


def notice(it):
    """(o título, o texto) do aviso no celular; None no que não passou: o golpe não ganha um aviso. O do compromisso é do email_events.py."""
    if it["tipo"] == "falso":
        return None
    more = detail(it)
    return it["titulo"], f"De {it['de']}." + (f" {more[:1].upper() + more[1:]}." if more else f" {it['resumo']}" if it["resumo"] else "")


class Emails:
    """conta: a google_conta.Conta. ler e gravar: as escolhas. ia, ai_calendar e delivery_ai (pedido): os campos da ESTRUTURA do gov_rules.py, do
    email_events.py e do parcel_rules.py, ou None com a IA desligada. agenda_falta: "" ou o que falta («ia», «cronologia»). has_ai: a IA está ligada? Sem ela, as encomendas saem das
    frases da tabela (parcel_phrases.py).
    chegou(item): põe na Conversa e avisa no celular; se levantar, vai de novo em 10 minutos, só para quem não está em item["foram"]."""

    def __init__(self, account, state_file, read, write, ia, arrived, log=print, now=time.time, ai_calendar=None, calendar_missing=lambda: "",
                 delivery_ai=None, has_ai=lambda: True):
        self.account, self.state_file, self._read, self._write, self.ia, self.arrived = account, state_file, read, write, ia, arrived
        self.ai_calendar, self.calendar_missing, self.delivery_ai, self.has_ai = ai_calendar, calendar_missing, delivery_ai, has_ai
        self.log, self.now = log, now
        self.lock, self.is_reading = threading.RLock(), threading.Lock()
        self.found_invoice = {}  # {quem: os ids que o search_invoice mostrou}; só na memória

    # ---- as escolhas
    def choices(self):
        d = self._read()
        d = d if isinstance(d, dict) else {}
        rem, calendar, deliveries = [], [], []
        of_list = lambda k, without: d[k] if isinstance(d.get(k), list) else without  # noqa: E731
        for item_list, comes in ((rem, of_list("remetentes", [gov_rules.GOV])), (calendar, of_list("agenda", [])), (deliveries, of_list("entregas", []))):
            for r in comes:
                try:
                    r = gov_rules.valid_sender(r)
                except ValueError:  # um backup mexido à mão
                    continue
                if r not in rem + calendar + deliveries:
                    item_list.append(r)
        minutes_count = int(_number(d.get("minutos"), 60))
        receives = d.get("recebe") if isinstance(d.get("recebe"), list) else []
        return {"on": d.get("on") is True, "remetentes": rem, "minutos": min(max(minutes_count, MINUTES[0]), MINUTES[1]),
                "recebe": [r for r in receives if isinstance(r, str) and r], "agenda_on": d.get("agenda_on") is True, "agenda": calendar,
                "entregas_on": d.get("entregas_on") is True, "entregas": deliveries,
                "entregas_hora": d["entregas_hora"] if d.get("entregas_hora") == "" or TIME_RE.fullmatch(str(d.get("entregas_hora") or "")) else "08:00"}

    def whose(self, e=None):
        """De quem ler agora: os do governo e, com a chave ligada e sem nada faltando, os dos compromissos e os das encomendas."""
        e = e or self.choices()
        return (e["remetentes"] + (e["agenda"] if e["agenda_on"] and e["agenda"] and not self.calendar_missing() else [])
                + (e["entregas"] if e["entregas_on"] and e["entregas"] else []))

    def do_change(self, c):
        """Uma escolha da tela: on, remetente, minutos ou recebe; agenda_on e agenda; entregas_on, entregas e entregas_hora ("" não avisa).
        Só valem os e-mails que chegarem depois; das lojas, também os dos últimos dias, para achar o que já está a caminho. Um remetente
        fica numa lista só: a última escolhida."""
        with self.lock:
            e, st, now = self.choices(), self.state(), self.now()
            from_before = now - parcel_rules.BEHIND * DAY

            def of_stores(which_ones):  # a procura seguinte volta ao começo delas; o que já foi lido não se lê de novo
                st["desde"].update({r: from_before for r in which_ones})
                st.update(**({"ate": min(st["ate"], from_before), "ultima": 0} if which_ones else {}))
            if "on" in c:
                if c["on"] is True and not e["on"]:
                    st.update(desde={r: now for r in e["remetentes"] + e["agenda"]}, ate=0, ultima=0, novos=0, erro=None, falhas=0, espera=0, mais=False)
                    of_stores(e["entregas"])
                elif c["on"] is not True:
                    st["desde"] = {}  # um backup de quando estava ligado também recomeça dali em diante
                e["on"] = c["on"] is True
            if "agenda_on" in c:
                e["agenda_on"] = c["agenda_on"] is True
                st["desde"].update({r: now for r in e["agenda"]})
            if "entregas_on" in c:
                e["entregas_on"] = c["entregas_on"] is True
                of_stores(e["entregas"] if e["entregas_on"] else [])
            if "entregas_hora" in c:
                if c["entregas_hora"] != "" and not TIME_RE.fullmatch(str(c["entregas_hora"] or "")):
                    raise ValueError("Escolha a hora do aviso.")
                e["entregas_hora"] = c["entregas_hora"]
            for field, item_list in (("remetente", "remetentes"), ("agenda", "agenda"), ("entregas", "entregas")):
                if field not in c:
                    continue
                r = gov_rules.valid_sender(c[field])
                if c.get("marca") is False:
                    e[item_list] = [x for x in e[item_list] if x != r]
                    st["desde"].pop(r, None)
                elif r not in e[item_list]:
                    if item_list != "remetentes" and r == gov_rules.GOV:  # levaria todos os avisos do governo
                        raise ValueError("Escreva o endereço inteiro do órgão.")
                    for another in ("remetentes", "agenda", "entregas"):
                        e[another] = [x for x in e[another] if x != r]
                    e[item_list].append(r)
                    st["desde"][r] = now
                    of_stores([r] if item_list == "entregas" else [])
            if "minutos" in c:
                n = c["minutos"]
                if not isinstance(n, int) or isinstance(n, bool) or not MINUTES[0] <= n <= MINUTES[1]:
                    raise ValueError("Escolha de 15 minutos a 7 dias.")
                e["minutos"] = n
            if "recebe" in c:
                e["recebe"] = [r for r in c["recebe"] if isinstance(r, str) and r] if isinstance(c["recebe"], list) else []
            self._write(e)
            self._write_state(st)
            return e

    # ---- o que chegou
    def state(self):
        """O de agora. O de outra conta do Google não vale: recomeça, sem o que era dela."""
        try:
            with self.lock, open(self.state_file, encoding="utf-8") as f:  # a tela lê enquanto o app grava, e o Windows negaria a troca
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        account = self.account.who()
        if not isinstance(d, dict) or d.get("conta") not in ("", account):  # "": ligou antes de entrar com o Google
            d = {}
        of_kind = lambda k, t: d[k] if isinstance(d.get(k), t) else t()  # noqa: E731
        return {"conta": account, "desde": {k: _number(v) for k, v in of_kind("desde", dict).items()}, "vistos": of_kind("vistos", dict),
                "itens": [i for i in of_kind("itens", list) if isinstance(i, dict) and i.get("id") and i.get("tipo")], "falsos": of_kind("falsos", dict),
                "encomendas": [x for x in of_kind("encomendas", list) if isinstance(x, dict) and x.get("id") and x.get("situacao") in parcel_rules.ORDER],
                "ate": _number(d.get("ate")), "ultima": _number(d.get("ultima")), "erro": d.get("erro") if isinstance(d.get("erro"), dict) else None,
                "falhas": int(_number(d.get("falhas"))), "novos": int(_number(d.get("novos"))), "espera": _number(d.get("espera")), "mais": d.get("mais") is True,
                "sem_frase": {"dia": "", "lojas": {}, **of_kind("sem_frase", dict)}, "sem_encomenda": {k: int(_number(v)) for k, v in of_kind("sem_encomenda", dict).items()}}

    def _write_state(self, st):
        notebook.write_owner_only(self.state_file, json.dumps(st, ensure_ascii=False))

    def forget(self):
        """O Começar do zero: o que chegou e desde quando."""
        with self.lock:
            with contextlib.suppress(OSError):
                os.remove(self.state_file)

    def items(self, fakes=False):
        """Os dos últimos 30 dias, do mais novo para o mais velho; sem os dispensados e, sem o falsos, sem o que não passou."""
        cutoff = self.now() - DAYS * DAY
        return sorted((i for i in self.state()["itens"] if (fakes or i["tipo"] != "falso") and not i.get("dispensado") and _number(i.get("quando")) >= cutoff),
                      key=lambda i: -_number(i.get("quando")))

    def item(self, mid, fake=False):
        it = next((i for i in self.state()["itens"] if i["id"] == mid and (fake or i["tipo"] != "falso")), None)
        if not it:
            raise ValueError("Esse e-mail não está mais guardado aqui. Ele continua no Gmail.")
        return it

    def _change_item(self, mid, **k):
        with self.lock:
            st = self.state()
            for i in st["itens"]:
                if i["id"] == mid:
                    i.update(k)
            self._write_state(st)

    def dismiss(self, mid, on=True):
        """Sai da lista; o Desfazer (on=False) traz de volta."""
        self.item(mid, True)
        self._change_item(mid, dispensado=on is not False)

    # ---- As encomendas
    def today(self):
        return datetime.fromtimestamp(self.now()).date()

    def read_deliveries(self):
        e = self.choices()
        return e["on"] and e["entregas_on"]

    def parcels(self):
        """As que estão a caminho e as que chegaram, na ordem da tela."""
        return parcel_rules.visible(parcel_rules.tidy(self.state()["encomendas"], self.today()), self.today())

    def change_parcel(self, eid, **k):
        """Muda uma encomenda e a devolve; ValueError quando ela já saiu da lista."""
        with self.lock:
            st = self.state()
            st["encomendas"] = parcel_rules.tidy(st["encomendas"], self.today())
            x = next((x for x in st["encomendas"] if x["id"] == eid), None)
            if not x:
                raise ValueError("Essa encomenda não está mais na lista.")
            x.update(k)
            self._write_state(st)
            return x

    def notified_packages(self, ids):
        with self.lock:
            st, h = self.state(), self.today().isoformat()
            for x in st["encomendas"]:
                if x["id"] in ids:
                    x["avisou"] = h
            self._write_state(st)

    def stores(self, turn=0):
        """O Procurar lojas: {lojas: [{dominio, nome, n}], mais} de quem mandou e-mails de pedido, a que mais mandou antes; `turn` 0 lê os mais novos, e cada Procurar
        mais, os de antes desses (mais: ainda há). Lê só o cabeçalho (de quem é e se passou na conferência): nada do texto, e nada vai para a IA."""
        if not self.account.allows(READ):
            raise GoogleError(ALLOW, login=True)
        found, used_items = {}, set(self.choices()["remetentes"] + self.choices()["agenda"])
        ids = self._ids(f"{parcel_phrases.gmail_query()} newer_than:{STORES_DAYS}d", turn + 2)
        for mid in ids[turn * STORES_READ:(turn + 1) * STORES_READ]:
            try:
                msg = self.account.ask_for("GET", f"{_gmail()}/{urllib.parse.quote(mid, safe='')}?format=metadata&metadataHeaders=From&metadataHeaders=Authentication-Results")
            except GoogleError as err:
                if err.code != 404:
                    raise
                continue
            domain = gov_rules.domain_of(msg)
            store = domain_store(domain) if domain else ""
            if not store or gov_rules.is_of_all(domain) or gov_rules.RE_AGENCY_ONLY.fullmatch(domain) or store in used_items:
                continue
            how, name, _ = gov_rules.who_sent(msg, [store])
            if how == "ok":
                x = found.setdefault(store, {"dominio": store, "nome": "", "n": 0})
                x.update(nome=x["nome"] or _pure(name), n=x["n"] + 1)
        return {"lojas": sorted(found.values(), key=lambda x: (-x["n"], x["dominio"])), "mais": len(ids) > (turn + 1) * STORES_READ}

    # ---- A nota de um item do InventarIA (missing_receipt.py), só quando a pessoa toca lá em Procurar no e-mail
    def search_invoice(self, who, name, store="", day=""):
        """[{id, de, assunto, dia, arquivos: [nome]}], o mais provável antes. Só o que passou na conferência do Gmail. Guarda o que `quem`
        achou: o grab_invoice só abre um desses."""
        if not self.account.allows(READ):
            raise GoogleError(ALLOW, login=True)
        ps, stores = missing_receipt.words(name), missing_receipt.words(store, 2)
        ids = []
        for q in missing_receipt.queries(name, store, day):
            ids += [x for x in self._ids(q, 1)[:missing_receipt.EACH_QUERY] if x not in ids]
            if len(ids) >= missing_receipt.MAX_READ:
                break
        findings = []
        ids = ids[:missing_receipt.MAX_READ]
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            messages = list(pool.map(self._read_one, ids))
        for mid, msg in zip(ids, messages):
            domain = gov_rules.domain_of(msg)
            how, who_is, addr = gov_rules.who_sent(msg, [domain]) if domain else ("", "", "")
            if how != "ok" or ITS & set(msg.get("labelIds") or []):
                continue
            attachments, subject = missing_receipt.files(msg), gov_rules.strip_links(gov_rules.subject(msg)).strip()
            n = missing_receipt.point_list(subject, gov_rules.text(msg), attachments, ps, stores)
            if n:
                when = datetime.fromtimestamp(_number(msg.get("internalDate")) / 1000).date().isoformat()
                findings.append((n, {"id": mid, "de": whose(who_is, addr), "assunto": cut(subject, NAME) or "Sem assunto", "dia": when, "arquivos": [a["nome"] for a in attachments]}))
        findings = [x for _, x in sorted(findings, key=lambda x: (-x[0], x[1]["dia"]))]
        self.found_invoice[who] = {x["id"] for x in findings}
        return findings

    def grab_invoice(self, who, mid):
        """O e-mail que a pessoa escolheu: {loja, dia, texto, arquivos: [{nome, tipo, b64}]}, sem nenhum link."""
        if mid not in self.found_invoice.get(who, ()):
            raise ValueError("Procure de novo: esse e-mail não está mais na lista.")
        msg = self._read_one(mid)
        if not msg:
            raise ValueError("Esse e-mail não está mais no Gmail.")
        they_leave, fits = [], missing_receipt.MAX_BYTES
        for a in missing_receipt.files(msg):
            datum = a["dado"] or self.account.ask_for("GET", f"{_gmail()}/{urllib.parse.quote(mid, safe='')}/attachments/{urllib.parse.quote(a['id'], safe='')}").get("data")
            try:
                datum = missing_receipt.opens(datum)
            except ValueError:
                continue
            if missing_receipt.serve(a["tipo"], datum) and len(datum) <= fits:
                fits -= len(datum)
                they_leave.append({"nome": a["nome"], "tipo": a["tipo"], "b64": base64.b64encode(datum).decode()})
        _, name, addr = gov_rules.who_sent(msg, [gov_rules.domain_of(msg)])
        return {"loja": _pure(name) or domain_store(gov_rules.domain_of(msg)), "de": whose(name, addr), "assunto": gov_rules.strip_links(gov_rules.subject(msg)).strip()[:140],
                "dia": datetime.fromtimestamp(_number(msg.get("internalDate")) / 1000).date().isoformat(), "texto": gov_rules.text(msg).replace("[link]", "").strip(), "arquivos": they_leave}

    def _read_one(self, mid):
        """Um e-mail inteiro; {} se foi apagado."""
        try:
            return self.account.ask_for("GET", f"{_gmail()}/{urllib.parse.quote(mid, safe='')}?format=full")
        except GoogleError as err:
            if err.code != 404:
                raise
            return {}

    # ---- pôr na conta ou no calendário, só com o toque da pessoa e o Sim de sempre
    def request(self, mid, where):
        """(o app, a ferramenta, os argumentos) do Pôr nas contas ou do Pôr no calendário; se já foi posto, do Tirar."""
        it = self.item(mid)
        done = it.get("feito") or {}
        ref = done.get(where)
        if where in done and not ref:  # o app não disse o id: daqui não dá para tirar, e pôr de novo seria em dobro
            raise ValueError("Já está nas contas. Para tirar, apague o lançamento no GerencIA." if where == "contas" else
                             f"Já está {'na agenda' if where == 'agenda' else 'no calendário'}. Para tirar, apague o compromisso no CronologIA.")
        if where == "contas":
            if ref:
                return "gerencia", "apagar_lancamento", {"id": ref}
            if not it.get("valor"):
                raise ValueError("Esse e-mail não tem um valor para pôr nas contas.")
            return "gerencia", "lancar", {"tipo": "despesa", "descricao": it["titulo"], "valor": it["valor"], "pago": False,
                                          "data": it.get("vencimento") or datetime.fromtimestamp(self.now()).date().isoformat(),
                                          "obs": f"Do e-mail de {it['de']}, {br_day(it['dia'])}."}
        if where not in ("calendario", "agenda"):
            raise ValueError("Escolha as contas ou o calendário.")
        if ref:
            return "cronologia", "apagar_compromisso", {"id": ref}
        if (it["tipo"] == "compromisso") is not (where == "agenda"):
            raise ValueError("Esse e-mail não tem um compromisso para pôr na agenda." if where == "agenda" else "O compromisso vai para a agenda.")
        if where == "agenda":
            return "cronologia", "criar_compromisso", email_events.request(it)
        if not it.get("vencimento"):
            raise ValueError("Esse e-mail não tem uma data para pôr no calendário.")
        return "cronologia", "criar_compromisso", {"titulo": it["titulo"], "data": it["vencimento"],
                                                   "notas": "\n".join(x for x in (it["resumo"], f"Do e-mail de {it['de']}, {br_day(it['dia'])}.") if x)}

    def did(self, mid, where, response=""):
        """Guarda o id do que foi posto, para o mesmo toque tirar; sem resposta, foi tirado. O app diz «id: …» no fim da primeira linha:
        vale o último dela, porque o título do e-mail, que vem antes, também pode ter um."""
        done = dict(self.item(mid).get("feito") or {})
        m = re.search(r".*\bid: ?(\S.*?)\.?$", (str(response or "").strip().splitlines() or [""])[0])
        if response:
            done[where] = m[1] if m else ""
        else:
            done.pop(where, None)
        self._change_item(mid, feito=done)
        return bool(m)

    # ---- a leitura
    def immediately(self):
        e, st, now = self.choices(), self.state(), self.now()
        if not (e["on"] and self.whose(e) and self.account.allows(READ)) or st["espera"] > now and st["espera"] - now <= WAITS[-1] * 60:
            return False
        # a que falhou não espera a hora marcada; o relógio que voltou também conta
        return st["mais"] or st["falhas"] > 0 or not 0 <= now - st["ultima"] < e["minutos"] * 60

    def iteration(self):
        """De minuto em minuto, pelo laço do servidor."""
        if self.immediately():
            try:
                self.check()
            except GoogleError:  # a frase já está na tela
                pass
        elif self.choices()["on"] and self.is_reading.acquire(blocking=False):
            try:
                st, now = self.state(), self.now()
                for i in st["itens"]:
                    if not i.get("avisado") and now - _number(i.get("tentou")) >= AGAIN and now - _number(st["vistos"].get(i["id"])) <= AGAIN_UNTIL:
                        self._notify(i)
            finally:
                self.is_reading.release()

    def check(self):
        """Procura e lê os novos (a hora marcada e o Conferir agora). Devolve quantos chegaram; GoogleError com a frase para a pessoa."""
        if not self.is_reading.acquire(blocking=False):  # a hora marcada e o botão juntos: um só lê
            return 0
        try:
            e, beginning = self.choices(), self.now()
            if not (e["on"] and self.whose(e)):
                return 0
            if not self.account.allows(READ):
                raise GoogleError(ALLOW, login=True)
            n, more, waiting = self._new_items_of(e)
            with self.lock:
                st = self.state()
                st.update(ultima=self.now(), novos=n + (st["novos"] if st["mais"] else 0), erro=None, falhas=0, espera=0, mais=more,
                          ate=st["ate"] if more or waiting else beginning)  # o que a IA ainda não leu continua dentro da procura
                self._write_state(st)
            return n
        except GoogleError as err:
            with self.lock:
                st = self.state()
                st["erro"] = {"texto": str(err), "link": list(err.link) if err.link else None, "login": err.login}
                if err.after:
                    st["espera"] = self.now() + WAITS[min(st["falhas"], len(WAITS) - 1)] * 60
                    st["falhas"] += 1
                else:
                    st.update(ultima=self.now(), falhas=0, espera=0)
                self._write_state(st)
            raise
        finally:
            self.is_reading.release()

    def _new_items_of(self, e):
        now, rem = self.now(), self.whose(e)
        with self.lock:
            st = self.state()
            for r in rem:
                st["desde"].setdefault(r, now)  # um backup trazido para outro computador: dali em diante
            cutoff = now - (DAYS + 2) * DAY
            st["itens"] = [i for i in st["itens"] if _number(i.get("quando")) >= cutoff]
            st["vistos"] = {k: v for k, v in st["vistos"].items() if _number(v) >= cutoff}
            st["falsos"] = {k: v for k, v in st["falsos"].items() if k in e["remetentes"] + e["agenda"] + e["entregas"]}
            st["encomendas"] = parcel_rules.tidy(st["encomendas"], self.today())
            self._write_state(st)
        for i in st["itens"]:
            if not i.get("avisado"):  # o app parou, ou o Home Assistant não respondeu, na hora de avisar
                self._notify(i)
        start = max(now - DAYS * DAY, min(st["desde"][r] for r in rem), min(st["ate"], now) - DAY)
        found = [i for n in range(0, len(rem), SENDERS_A_SEARCH) for i in self._ids(gov_rules.search(rem[n:n + SENDERS_A_SEARCH], start))]
        new_ones = [i for i in reversed(dict.fromkeys(found)) if i not in st["vistos"]]
        n = was_missing = followed = waiting = 0
        for i in new_ones[:PER_TIME]:
            try:
                arrived = self._one(i, rem, st["desde"])
                n, followed = n + arrived, 0 if arrived else followed
            except AiUnavailable:
                waiting += 1
            except NoAi:  # os outros não esperam por ele; com dois seguidos, é ela que está fora do ar
                was_missing, followed = was_missing + 1, followed + 1
                if followed == 2:
                    break
        if was_missing:
            raise GoogleError("A IA não respondeu agora. O CorrerIA tenta de novo sozinho.", after=True)
        return n, len(new_ones) > PER_TIME, waiting

    def _ids(self, q, pages=PAGES):
        """Os ids do que o Gmail achou, do mais novo para o mais velho. O Spam e a Lixeira ficam de fora."""
        ids, page = [], ""
        for _ in range(pages):
            r = self.account.ask_for("GET", _gmail() + "?" + urllib.parse.urlencode({"q": q, "maxResults": tables.per_page("gmail"), **({"pageToken": page} if page else {})}))
            findings = r.get("messages")
            ids += [str(m["id"]) for m in (findings if isinstance(findings, list) else []) if isinstance(m, dict) and m.get("id")]
            page = r.get("nextPageToken")
            if not page:
                break
        return list(dict.fromkeys(ids))

    def _one(self, mid, rem, since):
        """Lê um e-mail e guarda só o que a pessoa vê. 1 se chegou algo para ela."""
        if not self.choices()["on"]:
            return 0
        try:
            msg = self.account.ask_for("GET", f"{_gmail()}/{urllib.parse.quote(mid, safe='')}?format=full")
        except GoogleError as err:
            if err.code != 404:
                raise
            msg = {}  # apagado entre a procura e a leitura
        now, it = self.now(), None
        try:
            it = self._item(mid, msg, rem, since, now)
        except (NoAi, AiUnavailable):
            raise
        except Exception as err:  # um e-mail malfeito não segura os outros
            self.log(f"E-mails do governo: um e-mail não abriu ({type(err).__name__})")
        with self.lock:
            if not self.choices()["on"]:  # desligou, ou começou do zero, durante a leitura: nada fica
                return 0
            st, today = self.state(), datetime.fromtimestamp(now).date().isoformat()
            if it and it["tipo"] == "falso":  # uma linha por dia de cada remetente
                if st["falsos"].get(it["de"]) == today:
                    it = None
                else:
                    st["falsos"][it["de"]] = today
            st["vistos"][mid] = now
            if it and it["tipo"] == "encomenda":  # Junta com os outros e-mails da mesma compra; não vai para a Conversa
                changed = parcel_rules.do_merge(st["encomendas"], it, now)
                self._write_state(st)
                return 1 if changed else 0
            if it:
                st["itens"].append(it)
            self._write_state(st)
        if it:
            self._notify(it)
        return 1 if it else 0

    def _item(self, mid, msg, rem, since, now):
        """O que fica de um e-mail; None se não é de um dos escolhidos, se é da própria pessoa ou de antes de ligar."""
        if not msg or ITS & set(msg.get("labelIds") or []):
            return None
        when, day = _number(msg.get("internalDate")) / 1000, lambda s: datetime.fromtimestamp(s).date()
        how, name, src = gov_rules.who_sent(msg, rem)
        dele = gov_rules.of_which(src, rem) if how == "ok" else [src] if how else []
        if not any(when >= since.get(r, now) for r in dele):
            return None
        e = self.choices()
        calendar, stores = set(dele) & set(e["agenda"]), set(dele) & set(e["entregas"])
        if how == "ok" and stores:
            return self._delivery(mid, msg, whose(name, src), domain_store(src.rpartition("@")[2]), day(when))
        if how != "ok":
            it = {"tipo": "falso", "de": src}
        else:
            it = self._appointment(msg, whose(name, src), day(now)) if calendar else None
            if not it and set(dele) - calendar:  # o do órgão que está nas duas listas (o saude.gov.br, com todo .gov.br marcado) ainda é um aviso
                it, calendar = self._summary(msg, whose(name, src), day(now)), None
        if not it:
            return None
        if calendar:
            it["agenda"] = True
        return {"id": mid, "quando": when, "dia": day(when).isoformat(), **it, "avisado": False}

    def _summary(self, msg, src, today):
        subject, text, read_data = gov_rules.subject(msg), "", None
        try:
            text = gov_rules.text(msg)
        except Exception as err:  # vai com o assunto
            self.log(f"E-mails do governo: o texto de um e-mail não abriu ({type(err).__name__})")
        try:
            read_data = gov_rules.checks(self.ia(gov_rules.instructions(src, subject, text, today)), text, subject, today)
        except Exception as err:
            self.log(f"E-mails do governo: a IA não resumiu ({type(err).__name__})")
            if self.state()["falhas"] < NO_AI_AFTER:  # sem ela, o valor e a data se perderiam
                raise NoAi from err
        read_data = read_data or {"tipo": "aviso", "titulo": "", "resumo": "", "valor": None, "vencimento": ""}
        return {**read_data, "titulo": _pure(read_data["titulo"]) or cut(_pure(subject), NAME) or "Sem assunto", "resumo": _pure(read_data["resumo"]), "de": _pure(src),
                "assunto": _pure(subject), "onde": gov_rules.where_to_check(subject, text)}

    def _appointment(self, msg, src, today):
        """O compromisso do e-mail, com o dia certo; None quando não há, ou quando é o mesmo que já foi perguntado (a companhia
        manda a compra, o lembrete e o check-in do mesmo voo)."""
        subject, text = gov_rules.subject(msg), ""
        try:
            text = gov_rules.text(msg)
        except Exception as err:  # o assunto também pode dizer o dia
            self.log(f"Compromissos por e-mail: o texto de um e-mail não abriu ({type(err).__name__})")
        try:
            read_data = self.ai_calendar(email_events.instructions(src, subject, text, today))
        except Exception as err:
            self.log(f"Compromissos por e-mail: um e-mail não foi lido ({type(err).__name__})")
            if self.state()["falhas"] < NO_AI_AFTER:
                raise NoAi from err
            raise AiUnavailable from err
        c = email_events.checks(read_data, text, subject, datetime.fromtimestamp(self.now()))
        site = lambda x: x.rpartition("(")[2]  # noqa: E731
        if not c or any((i.get("data"), i.get("hora")) == (c["data"], c["hora"]) and site(i["de"]) == site(_pure(src)) for i in self.state()["itens"]):
            return None
        return {"tipo": "compromisso", **c, "titulo": _pure(c["titulo"]) or "Compromisso", "local": _pure(c["local"]), "de": _pure(src), "assunto": _pure(subject),
                "resumo": "", "valor": None, "vencimento": "", "onde": ""}

    def _delivery(self, mid, msg, src, site, day):
        """O que o e-mail da loja diz da encomenda; None na propaganda. A IA lê o que tem uma frase conhecida e, até um limite por dia, o que não tem. dia: o do e-mail."""
        subject, text = gov_rules.subject(msg), ""
        try:
            text = gov_rules.text(msg)
        except Exception as err:  # o assunto também diz («Seu pedido saiu para entrega»)
            self.log(f"Encomendas: o texto de um e-mail não abriu ({type(err).__name__})")
        known, has_ai = parcel_phrases.mentions(subject, text), self.has_ai()
        ask = has_ai and (known or self._may_ask(site))
        try:
            read_data = self.delivery_ai(parcel_rules.instructions(src, subject, text, day)) if ask else None
        except Exception as err:
            self.log(f"Encomendas: um e-mail não foi lido ({type(err).__name__})")
            if not known:  # um e-mail assim vai uma vez só
                return None
            if self.state()["falhas"] < NO_AI_AFTER:
                raise NoAi from err
            raise AiUnavailable from err
        x = parcel_rules.checks(read_data, text, subject, day) if read_data else parcel_rules.without_ai(subject, text, day)
        self._count_misses(site, bool(x) or has_ai and (read_data is not None or not ask))
        return x and {"tipo": "encomenda", **x, "produto": _pure(x["produto"]), "id": mid, "de": _pure(src), "site": site,
                      "dia": day.isoformat()}

    def _may_ask(self, site):
        with self.lock:
            st = self.state()
            may = parcel_rules.may_ask(st["sem_frase"], site, self.today().isoformat())
            self._write_state(st)
            return may

    def _count_misses(self, site, settled):
        """Quantos e-mails seguidos desta loja, sem uma IA para conferir, não falaram de encomenda: com muitos, a tela diz. settled: a encomenda veio, ou a IA leu."""
        with self.lock:
            st = self.state()
            st["sem_encomenda"] = {k: v for k, v in st["sem_encomenda"].items() if k != site} | ({} if settled else {site: st["sem_encomenda"].get(site, 0) + 1})
            self._write_state(st)

    def silent_stores(self):
        """As lojas escolhidas que mandam e-mail e não rendem encomenda, sem uma IA para conferir."""
        chosen = {domain_store(r.rpartition("@")[2]) for r in self.choices()["entregas"]}
        return [s for s in parcel_rules.silent_stores(self.state()["sem_encomenda"]) if s in chosen]

    def _notify(self, it):
        was_done = True
        try:
            self.arrived(it)
        except Exception as err:  # vai de novo (o rodada)
            self.log(f"E-mails do governo: o aviso não saiu ({type(err).__name__})")
            was_done = False
        self._change_item(it["id"], avisado=was_done, tentou=self.now(), foram=it.get("foram") or [])

    # ---- a tela
    def public_item(self, fakes=False):
        """O que o cartão mostra: nada do corpo de um e-mail. falsos: também o alerta do que não passou (a tela sem a Conversa)."""
        reading = self.is_reading.locked()  # antes do que foi achado, como no topic_follow.py
        e, st = self.choices(), self.state()
        return {**e, "agenda_falta": self.calendar_missing(), "lojas_mudas": self.silent_stores(), "le": bool(self.whose(e)), "permitido": self.account.allows(READ), "gov": gov_rules.GOV in e["remetentes"], "outros": [r for r in e["remetentes"] if r != gov_rules.GOV],
                "ultima": datetime.fromtimestamp(st["ultima"]).isoformat(timespec="minutes") if st["ultima"] else "", "erro": st["erro"],
                "novos": st["novos"], "lendo": reading, "itens": [{k: i.get(k) for k in ("id", "tipo", "titulo", "resumo", "de", "dia", "valor", "vencimento", "onde")}
                                                       | {"feito": sorted(i.get("feito") or {})}
                                                       | ({k: i[k] for k in ("data", "hora", "local", "outra")} if i["tipo"] == "compromisso" else {})
                                                       | ({"titulo": "E-mail suspeito", "resumo": fake_sentence(i["de"]), "de": ""} if i["tipo"] == "falso" else {}) for i in self.items(fakes)]}
