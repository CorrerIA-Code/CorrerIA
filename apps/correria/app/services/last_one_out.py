"""O último saiu de casa → o celular diz o que ficou ligado ou aberto, e um toque apaga as luzes. Só avisa: nada apaga sozinho. A volta é de
minuto em minuto, só com o aviso ligado:

- vale o que se viu: alguém estava em casa e, depois, ninguém. O que já estava vazio quando o CorrerIA abriu não avisa;
- o aviso espera 5 minutos: quem voltou antes não recebe nada, e um pulo da localização também não;
- a pessoa sem notícia (o celular sem sinal) deixa a dúvida, e na dúvida não avisa: os 5 minutos recomeçam. Quem não tem localização
nenhuma não conta, e a tela diz quem é;
- uma saída, um aviso. Quem voltou por menos de 5 minutos e deixou tudo igual não recebe de novo.

Com janela aberta e a casa vazia, a chuva também avisa, uma vez por saída. O botão Apagar luzes segue o do approvals.py: um segredo por
celular, que só vale com o login da pessoa daquele celular, uma vez, por 12 horas. Apaga só as luzes daquele aviso, e nada se alguém já
voltou. O aviso aberto fica num arquivo, fora do backup: o botão continua valendo depois de o CorrerIA reiniciar."""
import json
import re
import secrets
import threading
import time
from datetime import datetime, timedelta

from integrations import notify_correria as notices
from ai import central as C
from integrations import house_assist
from board import settings
from board import house
from shared import phone_notice, safe_files
from shared.text import fold_keep_spaces

KINDS = ("luzes", "ar", "aberturas", "tv", "chuva")
IN_WORDS = {"luzes": "as luzes", "ar": "o ar e o ventilador", "aberturas": "as portas e janelas", "tv": "a TV e o som", "chuva": "a chuva com janela aberta"}
WAIT_SEC = 5 * 60
RETURN_SEC = 5 * 60
TRY_SEC = 30 * 60   # o aviso que o Home Assistant não aceitou tenta de novo por meia hora
RAIN_SEC = 30 * 60   # com a casa vazia e uma janela aberta, de quanto em quanto olha a previsão
RAIN_HOURS = 12
VALID_SEC = 12 * 3600
MAX_NAMES = 3         # de cada tipo; com mais, a conta: «5 luzes acesas»
TAG, CHANNEL, TITLE = "correria-saiu", "Saiu e esqueceu ligado", "🏠 Todos saíram"
ACTION = re.compile(r"CORRERIA_APAGAR_([0-9a-f]{32})")
SECRET = re.compile(r"[0-9a-f]{32}")
# cada pessoa: o nome, onde está e quantos rastreadores tem (POST /api/template: uma resposta de poucas linhas por minuto)
FOLKS = ("{% set o = namespace(l=[]) %}{% for p in states.person %}{% set o.l = o.l + [[p.name, p.state, "
         "(p.attributes.device_trackers or []) | length]] %}{% endfor %}{{ o.l | tojson }}")
NO_NEWS = ("unknown", "unavailable", "", "none", None)
PLAYING = ("playing", "buffering")
RAINS = ("rainy", "pouring", "lightning-rainy", "snowy-rainy", "hail")


def of_states(states):
    """O mesmo do GENTE, tirado dos estados: o site do CorrerIA não responde a modelos."""
    e = [(s, s.get("attributes") or {}) for s in states if str(s.get("entity_id") or "").startswith("person.")]
    return [[a.get("friendly_name") or s["entity_id"], s.get("state"), len(a.get("device_trackers") or [])] for s, a in e]


def who(response):
    """{em, fora, mudas (sem notícia agora), sem (sem localização nenhuma)}: os nomes; None se a resposta não serve."""
    try:
        v = json.loads(response) if isinstance(response, str) else response
        out = {"em": [], "fora": [], "mudas": [], "sem": []}
        for name, where, how_many in v:
            out["em" if where == "home" else "sem" if not how_many else "mudas" if where in NO_NEWS else "fora"].append(str(name))
        return out
    except (ValueError, TypeError):
        return None


def has_people(q):
    """Tem alguém em casa? True, False ou None (não dá para saber)."""
    return None if q is None else True if q["em"] else None if q["mudas"] or not q["fora"] else False


# ---- o que ficou ligado ou aberto

def things(states, account, outside=()):
    """[{id, tipo, nome, como, dc}] do que está ligado ou aberto agora, dos tipos que contam, sem o que ficou de fora."""
    out, dc = [], lambda s: str((s.get("attributes") or {}).get("device_class") or "")  # noqa: E731
    by = lambda kind, s, how: out.append({"id": s["entity_id"], "tipo": kind, "nome": settings._name_of(s), "como": how, "dc": dc(s)})  # noqa: E731
    dom = lambda s: str(s.get("entity_id") or "").split(".")[0]  # noqa: E731
    if "luzes" in account:
        for s in house.lights_of(states):
            if s.get("state") == "on":
                by("luzes", s, "acesa")
    if "ar" in account:
        for s in states:
            if dom(s) == "climate" and s.get("state") not in ("off", *NO_NEWS) or dom(s) == "fan" and s.get("state") == "on":
                by("ar", s, "ligado")
    if "aberturas" in account:
        for s, how in house.openings_of(states)[1]:
            by("aberturas", s, how)
    if "tv" in account:
        for s in states:
            if dom(s) == "media_player" and (s.get("state") in PLAYING or dc(s) == "tv" and s.get("state") in ("on", "paused")):
                by("tv", s, "ligada")
    order = lambda x: (KINDS.index(x["tipo"]), fold_keep_spaces(x["nome"]))  # noqa: E731
    return sorted((x for x in out if x["id"] not in outside), key=order)


def get_wet(items):
    """As janelas e portas por onde a chuva entra: a garagem, o portão e a fechadura destrancada, não."""
    return [x for x in items if x["tipo"] == "aberturas" and x["dc"] in ("window", "door", "opening") and x["como"] != "destrancada"]


def rain(states, hour_list, days, now):
    """«Está chovendo», «Vai chover às 15h» (nas próximas 12 horas), «Vai chover hoje» (sem a previsão por hora) ou ""."""
    s = house.time_of(states)
    if not s:
        return ""
    if s.get("state") in RAINS:
        return "Está chovendo"

    def gets_wet(d):
        p = house_assist._num(d.get("precipitation_probability"))
        return p >= 50 if p is not None else d.get("condition") in RAINS

    def when(d):
        try:
            t = datetime.fromisoformat(str(d.get("datetime") or "").replace("Z", "+00:00"))
            return t.astimezone().replace(tzinfo=None) if t.tzinfo else t
        except ValueError:
            return None
    with_hour = [(t, d) for d in hour_list if isinstance(d, dict) and (t := when(d))]
    for t, d in sorted(with_hour, key=lambda x: x[0]):
        if now - timedelta(hours=1) < t <= now + timedelta(hours=RAIN_HOURS) and gets_wet(d):
            return "Vai chover " + ("daqui a pouco" if t <= now else {0: "à meia-noite", 1: "à 1h"}.get(t.hour, f"às {t.hour}h"))
    today = next((d for d in days if isinstance(d, dict) and (t := when(d)) and t.date() == now.date()), None)
    return "Vai chover hoje" if not with_hour and today and gets_wet(today) else ""


# ---- em palavras

GENRE = {**dict.fromkeys(("luz", "lampada", "luminaria", "arandela", "fita", "janela", "porta", "garagem", "tv", "televisao", "caixa", "fechadura", "portinhola"), "a"),
          **dict.fromkeys(("ar", "abajur", "lustre", "spot", "led", "pendente", "refletor", "holofote", "letreiro", "split", "climatizador", "ventilador", "aquecedor",
                           "exaustor", "portao", "som", "radio", "basculante", "vitro"), "o")}
NAME = {"luzes": ("a", "luz"), "ar": ("o", "ar"), "tv": ("o", "som"), "aberturas": ("a", "porta")}
DC_NAME = {"window": ("a", "janela"), "garage_door": ("a", "garagem"), "garage": ("a", "garagem"), "gate": ("o", "portão"), "tv": ("a", "TV")}
MANY = {"luzes": "luzes acesas", "ar": "aparelhos de ar ligados", "aberturas": "portas e janelas abertas", "tv": "aparelhos de TV e som ligados"}


def sentence(x):
    """«a luz da sala acesa», «os spots da cozinha acesos», «a janela Sala aberta» (o nome que não diz o que é leva o tipo)."""
    name = " ".join(x["nome"].split())
    word = name.split(" ", 1)[0]
    w, plural = fold_keep_spaces(word), False
    if w not in GENRE:
        one = next((c for c in (w[:-1], w[:-2]) if w.endswith("s") and c in GENRE), None)
        w, plural = one or w, bool(one)
    if w in GENRE:
        g = GENRE[w]
        name = name if word.isupper() and len(word) > 1 else name[0].lower() + name[1:]
    else:
        g, que = ("o", "ventilador") if x["id"].startswith("fan.") else DC_NAME.get(x["dc"]) or NAME[x["tipo"]]
        name = f"{que} {name}"
    s = "s" if plural else ""
    return f"{g}{s} {name} {x['como'][:-1]}{g}{s}"


def stayed(items, verb_word="Ficou"):
    """«Ficou o ar do quarto ligado e a janela da sala aberta.», ou "" sem nada."""
    parts = []
    for kind in KINDS:
        of_kind = [x for x in items if x["tipo"] == kind]
        parts += [f"{len(of_kind)} {MANY[kind]}"] if len(of_kind) > MAX_NAMES else [sentence(x) for x in of_kind]
    if not parts:
        return ""
    if re.match(r"\d|[ao]s ", parts[0]):
        verb_word = {"Ficou": "Ficaram"}.get(verb_word, verb_word + "m")
    return f"{verb_word} {', '.join(parts[:-1]) + ' e ' if len(parts) > 1 else ''}{parts[-1]}."


def teste(items):
    """O que o Testar no meu celular diz: o aviso de agora, com o que conta."""
    return "Teste: se todos saíssem agora, " + (stayed(items, "ficaria") or "nada ficaria ligado nem aberto.")


def body(title, message, url=None, secret=None):
    c = notices.body(title, message, TAG, url, group=TAG, channel=CHANNEL)
    c["data"].update(importance="high", priority="high", ttl=0)  # chega com o celular parado no bolso
    if secret:
        c["data"]["actions"] = [{"action": f"CORRERIA_APAGAR_{secret}", "title": "Apagar luzes"}]
    return c


class LastOneOut:
    """O que vem do server.py: opcoes -> a configuração; gente -> a resposta do GENTE; estados -> /api/states; previsao(estados)
    -> (as horas, os dias); pessoas -> [{id, nome, usuario, celulares}]; mandar(celular, corpo) -> o Home Assistant aceitou?;
    apagar([luzes]); listen(pronto, chegou, segue) (ws_ha.ouvir); url -> a tela que o toque abre."""

    def __init__(self, file, *, options, folks, states, forecast, people_list, do_send, delete, listen, url, log=print,
                 clock=time.monotonic, now=datetime.now, snooze=time.sleep):
        self.file, self.options, self.folks, self.states, self.forecast, self.people_list = file, options, folks, states, forecast, people_list
        self.do_send, self.delete, self.listen, self.url, self.log = do_send, delete, listen, url, log
        self.clock, self.now, self.snooze = clock, now, snooze
        self.step, self.lock = threading.Lock(), threading.RLock()  # uma volta por vez; o aviso aberto
        self.seen, self.since, self.armed, self.looked = None, 0.0, False, 0.0
        self.d, self.silenced = None, False
        self.row, self.is_ready = None, threading.Event()

    # ---- o arquivo: {saida, chuva, avisado: [ids], aviso: {ate, luzes, celulares: {celular: {login: nome}}, segredos: {segredo: celular}}}

    def data(self):
        with self.lock:
            if self.d is None:
                self.d = self._valid(safe_files.read_dict(self.file))
            return self.d

    @staticmethod
    def _valid(d):
        """Só com o que vale: o arquivo pode ter estragado, e dele saem os celulares e as luzes."""
        texts = lambda v: [x for x in v if isinstance(x, str)] if isinstance(v, list) else []  # noqa: E731
        dic = lambda v: v if isinstance(v, dict) else {}  # noqa: E731
        a = dic(d.get("aviso"))
        cels = {c: {str(u): str(n) for u, n in dic(v).items()} for c, v in dic(a.get("celulares")).items() if phone_notice.PHONE_RE.match(c)}
        notice = {"ate": a["ate"], "luzes": [x for x in texts(a.get("luzes")) if x.startswith("light.")], "celulares": cels,
                 "segredos": {s: c for s, c in dic(a.get("segredos")).items() if SECRET.fullmatch(s) and c in cels}} if isinstance(a.get("ate"), (int, float)) else None
        return {"saida": d.get("saida") is True, "chuva": d.get("chuva") is True, "avisado": texts(d.get("avisado")), "aviso": notice}

    def _do_change(self, **v):
        with self.lock:
            new_item = {**self.data(), **v}
            if new_item != self.d:
                self.d = new_item
                try:
                    C._write_json(self.file, new_item)
                except OSError as e:
                    self.log("Saiu e esqueceu ligado: não consegui guardar:", e)

    # ---- de minuto em minuto

    def back(self, waits=False):
        """espera: a chave mudou agora, e desligada não há próximo minuto."""
        if self.step.acquire(blocking=waits):  # a volta de antes ainda espera o Home Assistant: fica para o próximo minuto
            try:
                self._return(self.options())
            except Exception as e:  # noqa: BLE001
                self.log("Saiu e esqueceu ligado:", repr(e))
            finally:
                self.step.release()

    def who(self):
        """Quem está em casa agora; sem o Home Assistant, None (uma linha no registro, até ele voltar)."""
        try:
            q, error = who(self.folks()), "a resposta mudou de formato"
        except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciando)
            q, error = None, e
        if q is None and not self.silenced:
            self.log("Saiu e esqueceu ligado: não consegui ver quem está em casa:", error)
        self.silenced = q is None
        return q

    def _return(self, c):
        if not c["saiu_aviso"]:
            self.seen, self.armed = None, False
            return self._finished()
        notice = self.data()["aviso"]
        if notice and self.now().timestamp() >= notice["ate"]:
            self._remove()
        elif notice and notice["segredos"]:
            self._listening(0)
        has, now = has_people(self.who()), self.clock()
        if has is not self.seen:
            self.seen, self.since = has, now
        passed = now - self.since
        if has:
            self.armed = True
            if passed >= RETURN_SEC:
                self._finished()
        elif has is False and self.armed:
            if passed >= WAIT_SEC and (self._left_or_not(c) or passed >= TRY_SEC):
                self.armed, self.looked = False, now
        elif has is False and self.data()["saida"] and not self.data()["chuva"] and "chuva" in c["saiu_conta"] and now - self.looked >= RAIN_SEC:
            self.looked = now
            self._left(c, after=True)
        return None

    def _left_or_not(self, c):
        try:
            return self._left(c)
        except Exception as e:  # noqa: BLE001 (o Home Assistant caiu no meio)
            self.log("Saiu e esqueceu ligado: o aviso não saiu:", repr(e))
            return False

    def _left(self, c, after=False):
        """O aviso da saída ou, depois dela, o da chuva que a previsão não dizia. False quando fica para o próximo minuto."""
        states = self.states()
        items = things(states, c["saiu_conta"], c["saiu_fora"])
        open_ones = get_wet(things(states, ("aberturas",), c["saiu_fora"])) if "chuva" in c["saiu_conta"] else []
        rains = rain(states, *self.forecast(states), self.now()) if open_ones else ""
        if rains:
            items = sorted(items + [x for x in open_ones if x not in items], key=lambda x: KINDS.index(x["tipo"]))
        elif after:
            return True
        ids, before = [x["id"] for x in items], self.data()
        if not ids:
            self._remove()  # quem voltou por um instante apagou tudo
        if not after and set(ids) <= set(before["avisado"]) and (not rains or before["chuva"]):  # nada ligado, ou a volta rápida que deixou tudo igual
            self._do_change(saida=True)
            return True
        was_done = self._notify(c, items, f"🌧️ {rains}" if after else TITLE, f"A casa está vazia. {stayed(items)}" if after else stayed(items) + (f" {rains}." if rains else ""))
        if was_done:
            self._do_change(saida=True, chuva=before["chuva"] or bool(rains), avisado=ids)
        return was_done

    def _notify(self, c, items, title, text):
        """Manda a cada celular de quem recebe, cada um com o botão dele. True quando algum recebeu ou não há a quem mandar."""
        owners = {}  # um celular ligado a duas pessoas recebe um aviso só, e vale o login de qualquer uma das duas
        for p in self.people_list():
            if p["id"] in c["saiu_para"]:
                for cel in p["celulares"]:
                    owners.setdefault(cel, {}).update({p["usuario"]: p["nome"]} if p["usuario"] else {})
        if not owners:
            return True
        before = self.data()["aviso"]
        were = self._do_send({"ate": self.now().timestamp() + VALID_SEC, "luzes": [x["id"] for x in items if x["tipo"] == "luzes"], "celulares": owners}, title, text)
        if not were:
            self._do_change(aviso=before)
        return bool(were)

    def _do_send(self, a, title, text, button=True):
        """O aviso, igual em todos os celulares dele, cada um com um segredo novo; sem luz para apagar, sem o botão. Quantos foram."""
        secs_list = {cel: secrets.token_hex(16) for cel, logins in a["celulares"].items() if button and a["luzes"] and logins}
        self._do_change(aviso={**a, "segredos": {s: cel for cel, s in secs_list.items()}})
        if secs_list:
            self._listening()
        return sum(bool(self.do_send(cel, body(title, text, self.url(), secs_list.get(cel)))) for cel in a["celulares"])

    def _remove(self):
        """O aviso sai dos celulares, e o botão dele não vale mais."""
        notice = self.data()["aviso"]
        if notice:
            self._do_change(aviso=None)
            for cel in notice["celulares"]:
                self.do_send(cel, {"message": "clear_notification", "data": {"tag": TAG}})

    def _finished(self):
        """Alguém voltou para ficar, ou a chave foi desligada: a próxima saída é outra."""
        self._remove()
        self._do_change(saida=False, chuva=False, avisado=[])

    # ---- o botão Apagar luzes

    def _is_open(self):
        """O aviso com um botão que ainda vale, ou None."""
        a = self.data()["aviso"]
        return a if a and a["segredos"] and self.now().timestamp() < a["ate"] else None

    def _listening(self, limit=8):
        """A escuta de pé antes de o aviso sair: sem ela, o toque se perderia."""
        with self.lock:
            if not self.row or not self.row.is_alive():
                self.row = threading.Thread(target=self._loop_run, daemon=True)
                self.row.start()
        return self.is_ready.wait(limit)

    def _loop_run(self):
        silenced = False
        while True:
            try:
                self.listen(self.is_ready.set, self.answer, lambda: bool(self._is_open()))
                silenced = False
            except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciou: liga de novo)
                if not silenced:
                    self.log("Saiu e esqueceu ligado: a conexão com o Home Assistant caiu:", repr(e))
                silenced = True
                self.snooze(5)
            self.is_ready.clear()
            with self.lock:
                if not self._is_open():
                    self.row = None
                    return

    def answer(self, event):
        """Um toque num botão de aviso (o evento do Home Assistant). True quando ele valeu; qualquer outro não faz nada."""
        data, context = (event.get(k) if isinstance(event.get(k), dict) else {} for k in ("data", "context"))
        action = ACTION.fullmatch(str(data.get("action") or ""))
        if not action:
            return False
        with self.lock:
            a = self._is_open()
            cel = a["segredos"].get(action[1]) if a else None
            if not cel:
                return False
            name = a["celulares"][cel].get(str(context.get("user_id") or ""))
            if name is None:
                self.log("Saiu e esqueceu ligado: o toque veio de outro login do Home Assistant e não vale.")
                return False
            self._do_change(aviso={**a, "segredos": {}})  # daqui em diante, nenhum outro toque deste aviso vale
        threading.Thread(target=self._delete, args=(a, name), daemon=True).start()  # quem ouve o Home Assistant segue ouvindo
        return True

    def _delete(self, a, name):
        """Apaga as luzes do aviso, confere e conta nos celulares como ficou; o que não deu certo volta com o botão."""
        at = (self.who() or {"em": []})["em"]
        if at:
            return self._replace(a, "💡 Não apaguei", f"{at[0]} está em casa.")
        c, hour = self.options(), self.now().strftime("%H:%M")
        try:
            self.delete(a["luzes"])
            self.snooze(4)  # a lâmpada leva um instante para dizer que apagou
            items = things(self.states(), ("luzes", *c["saiu_conta"]), c["saiu_fora"])
        except Exception as e:  # noqa: BLE001
            self.log("Saiu e esqueceu ligado: não consegui apagar as luzes:", repr(e))
            return self._replace(a, "💡 As luzes não apagaram", "O Home Assistant não respondeu. Tente de novo.", True)
        lit = [x for x in items if x["id"] in a["luzes"]]
        if lit:
            return self._replace(a, "💡 Nem tudo apagou", stayed(lit), True)
        self._replace(a, "💡 Luzes apagadas", " ".join(x for x in (f"{name} apagou às {hour}.", stayed([x for x in items if x["tipo"] in c["saiu_conta"]])) if x))
        return None

    def _replace(self, a, title, text, button=False):
        """O mesmo aviso, com outro texto, em todos os celulares que receberam."""
        if self.data()["aviso"]:  # senão, alguém voltou, e ele já saiu dos celulares
            self._do_send(a, title, text, button)
