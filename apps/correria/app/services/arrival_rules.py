"""A chegada de uma pessoa a um lugar, até uma hora e em alguns dias: ela chega, e quem recebe sabe; passou da hora, e quem recebe sabe que
ela ainda não chegou.

- Vale o que se viu: a pessoa estava fora e entrou no lugar. Quem já estava lá quando a hora começou a contar (4 horas antes) não gera
aviso.
- Uma chegada por dia. Depois do «ainda não chegou», a chegada ainda é contada por 6 horas.
- Celular sem bateria parece atraso: o aviso diz há quanto tempo o celular está sem notícia, e a bateria dele.
- Nos feriados e nas férias da agenda, o aviso descansa. Sem a resposta do CronologIA, ele avisa.
- Quem é acompanhado recebe um aviso dizendo que é."""
import json
import re
import secrets
import threading
from datetime import datetime, time, timedelta

from services import alarm_clock
from integrations import house_assist
from services import number_options
from shared.text import fold_keep_spaces
import contextlib

TAG, CHANNEL = "correria-chegada", "Chegou em casa"
BEFORE, AFTER = timedelta(hours=4), timedelta(hours=6)
TRY = timedelta(minutes=30)     # o aviso que o Home Assistant não aceitou tenta de novo por meia hora
QUESTION = timedelta(minutes=5)   # de quanto em quanto pergunta de novo ao CronologIA que não respondeu
MUTED = timedelta(minutes=30)      # daqui em diante, o celular está «sem notícia»
ID, HOUR = re.compile(r"[0-9a-f]{8}"), re.compile(r"([01]\d|2[0-3]):[0-5]\d")
PERSON, PLACE = re.compile(r"person\.[a-z0-9_]{1,80}"), re.compile(r"zone\.[a-z0-9_]{1,80}")
HOME = "zone.home"
NO_NEWS = ("unknown", "unavailable", "", "none", None)
DAYS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
REST_BREAK = re.compile(r"\b(ferias|recesso|feriado|sem aula|nao tem aula|nao ha aula)\b")
# as pessoas e os lugares do Home Assistant (POST /api/template: uma resposta de poucas linhas por minuto)
MODEL = ("{% set g = namespace(l=[]) %}{% for p in states.person %}{% set g.l = g.l + [[p.entity_id, p.name, p.state, p.last_changed.timestamp(), "
          "p.attributes.device_trackers or []]] %}{% endfor %}{% set z = namespace(l=[]) %}{% for p in states.zone %}{% set z.l = z.l + "
          "[[p.entity_id, p.name, p.attributes.persons or []]] %}{% endfor %}{{ {'gente': g.l, 'lugares': z.l} | tojson }}")


# ---------------------------------------------------------------- o que se guarda
def single(v):
    """Uma chegada pronta para guardar. ValueError com o que falta."""
    v = v if isinstance(v, dict) else {}
    if not PERSON.fullmatch(str(v.get("pessoa") or "")):
        raise ValueError("Escolha a pessoa.")
    if not PLACE.fullmatch(str(v.get("lugar") or "")):
        raise ValueError("Escolha o lugar.")
    if not HOUR.fullmatch(str(v.get("ate") or "")):
        raise ValueError("Escreva até que horas, como 12:40.")
    days = sorted({d for d in v.get("dias") or [] if isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6}) if isinstance(v.get("dias"), list) else []
    if not days:
        raise ValueError("Escolha ao menos um dia.")
    to = [p for p in dict.fromkeys(v.get("para") or []) if isinstance(p, str) and PERSON.fullmatch(p) and p != v["pessoa"]] if isinstance(v.get("para"), list) else []
    if not to:
        raise ValueError("Escolha quem recebe o aviso.")
    return {"id": v["id"] if ID.fullmatch(str(v.get("id") or "")) else secrets.token_hex(4), "pessoa": v["pessoa"], "lugar": v["lugar"], "ate": v["ate"],
            "dias": days, "para": to, "descansa": v.get("descansa") is not False}


def clean(v):
    """As guardadas que valem."""
    out = []
    for x in v if isinstance(v, list) else []:
        with contextlib.suppress(ValueError):
            out.append(single(x))
    return out


# ---------------------------------------------------------------- o que o Home Assistant diz
def of_states(states):
    """O mesmo do MODELO, tirado dos estados: o site do CorrerIA não responde a modelos."""
    def when(s):
        try:
            return datetime.fromisoformat(str(s.get("last_changed")).replace("Z", "+00:00")).timestamp()
        except ValueError:
            return 0.0
    e = [(str(s.get("entity_id") or ""), s, s.get("attributes") or {}) for s in states]
    return {"gente": [[i, a.get("friendly_name") or i, s.get("state"), when(s), a.get("device_trackers") or []] for i, s, a in e if i.startswith("person.")],
            "lugares": [[i, a.get("friendly_name") or i, a.get("persons") or []] for i, s, a in e if i.startswith("zone.")]}


def folks(response):
    """{pessoas: {id: {nome, onde, desde, celulares}}, lugares: {id: {nome, tem}}}; None se a resposta não serve."""
    try:
        v = json.loads(response) if isinstance(response, str) else response
        return {"pessoas": {str(i): {"nome": str(n), "onde": o, "desde": float(d), "celulares": [str(t) for t in c]} for i, n, o, d, c in v["gente"]},
                "lugares": {str(i): {"nome": "Em casa" if i == HOME else str(n), "tem": [str(p) for p in t]} for i, n, t in v["lugares"]}}
    except (ValueError, TypeError, KeyError):
        return None


def this_one(x, g):
    """True (no lugar), False (fora dele) ou None (sem notícia)."""
    p, z = g["pessoas"].get(x["pessoa"]), g["lugares"].get(x["lugar"])
    if not p or not z or p["onde"] in NO_NEWS:
        return None
    return p["onde"] == "home" if x["lugar"] == HOME else p["onde"] == z["nome"] or x["pessoa"] in z["tem"]


def phone(trackers, states, now):
    """A última notícia do celular da pessoa: {noticia: datetime ou None, bateria: número ou None}."""
    slugs, when, battery = [t.split(".", 1)[-1] for t in trackers], [], None
    ids = [(str(s.get("entity_id") or ""), s) for s in states]
    # o «iphone_2» começa igual ao «iphone»: o que é de outro celular não conta
    others = [t for eid, _ in ids if eid.startswith("device_tracker.") and (t := eid.split(".", 1)[1]) not in slugs and any(t.startswith(f"{x}_") for x in slugs)]
    for eid, s in ids:
        if not any(eid == f"device_tracker.{t}" or eid.startswith(f"sensor.{t}_") or eid.startswith(f"binary_sensor.{t}_") for t in slugs):
            continue
        if any(eid.split(".", 1)[1].startswith(f"{t}_") for t in others):
            continue
        with contextlib.suppress(ValueError):
            when.append(datetime.fromisoformat(str(s.get("last_reported") or s.get("last_updated")).replace("Z", "+00:00")).astimezone(now.tzinfo))
        if eid.endswith("_battery_level") and (b := house_assist._num(s.get("state"))) is not None:
            battery = int(b)
    return {"noticia": max(when, default=None), "bateria": battery}


# ---------------------------------------------------------------- as frases
def days(ds):
    if len(ds) == 7:
        return "todos os dias"
    if len(ds) > 2 and ds == list(range(ds[0], ds[-1] + 1)):
        return f"de {DAYS[ds[0]]} a {DAYS[ds[-1]]}"
    names = [DAYS[d] for d in ds]
    return " e ".join([", ".join(names[:-1]), names[-1]] if len(names) > 1 else names)


def arrived(name, place, hour):
    return f"🏠 {name} chegou", f"{place}, às {hour}."


def was_delayed(name, place, x, where, cel, now):
    """O «ainda não chegou», com o que o celular diz. onde: o lugar do Home Assistant em que a pessoa está, ou ""."""
    parts = [f"{place}, até {x['ate']}."]
    if where:
        parts.append(f"Agora: {where}.")
    passed = now - cel["noticia"] if cel["noticia"] else None
    if passed is None:
        parts.append("O celular não manda a localização.")
    elif passed >= MUTED:
        parts.append(f"O celular está sem notícia há {alarm_clock.duration(int(passed.total_seconds() // 60))}.")
    else:
        m = int(passed.total_seconds() // 60)
        parts.append(f"O celular deu notícia há {alarm_clock.duration(m)}." if m else "O celular deu notícia agora.")
    if cel["bateria"] is not None and cel["bateria"] <= number_options.chosen("bateria_fraca"):
        parts.append(f"A bateria estava em {cel['bateria']}%.")
    return f"🕒 {name} ainda não chegou", " ".join(parts)


def followed(x, place, who):
    """O aviso a quem é acompanhado."""
    stays = "em casa: " if x["lugar"] == HOME else f"a este lugar: {place}, "
    return "🏠 Sua chegada avisa", f"{who} {'recebem' if len(x['para']) > 1 else 'recebe'} um aviso quando você chegar {stays}{days(x['dias'])}, até {x['ate']}."


def situation(x, g, now):
    """Para a tela: onde a pessoa está agora."""
    p, at = g["pessoas"].get(x["pessoa"]), this_one(x, g)
    if at is None:
        return {"tem": bool(p and p["celulares"]), "texto": "Sem notícia agora" if p and p["celulares"] else "Sem localização"}
    if at:
        d = datetime.fromtimestamp(p["desde"], now.tzinfo)
        return {"tem": True, "texto": f"{g['lugares'][x['lugar']]['nome']} agora" + (f", desde {d:%H:%M}" if d.date() == now.date() else "")}
    return {"tem": True, "texto": "Fora agora" if p["onde"] == "not_home" else f"Agora: {'em casa' if p['onde'] == 'home' else p['onde']}"}


def rest_break(events, name):
    """O dia todo de férias, de recesso ou sem aula, na agenda da pessoa ou da casa."""
    return any(isinstance(e, dict) and e.get("dia_todo") and not e.get("modelo") and fold_keep_spaces(e.get("de") or "casa") in ("casa", fold_keep_spaces(name))
               and REST_BREAK.search(fold_keep_spaces(e.get("titulo") or "")) for e in events)


class Arrivals:
    """A volta de minuto em minuto. O arquivo, fora do backup, guarda o que já se viu e disse hoje de cada chegada."""

    def __init__(self, file, item_list, read, write, model, states, do_send, rests, log):
        self.file, self.item_list, self.read, self.write = file, item_list, read, write
        self.model, self.states, self.do_send, self.rests, self.log = model, states, do_send, rests, log
        self.lock = threading.Lock()

    def back(self, now=None):
        now = now or datetime.now().astimezone()
        if not self.lock.acquire(blocking=False):
            return 0
        try:
            return self._return(now)
        finally:
            self.lock.release()

    def _return(self, now):
        mem, alive = self.read(self.file), []
        for x in self.item_list():
            for day in (now.date() + timedelta(days=n) for n in (0, -1, 1)):  # a de tarde da noite passa da meia-noite, e a da madrugada começa a contar na véspera
                until = datetime.combine(day, time.fromisoformat(x["ate"]), now.tzinfo)
                night = (until - BEFORE).date()  # até 03:59, a janela começa na véspera: vale o dia da noite escolhida
                if night.weekday() in x["dias"] and until - BEFORE <= now <= until + AFTER:
                    m = mem.get(x["id"])
                    m = m if isinstance(m, dict) and m.get("dia") == night.isoformat() and m.get("chave") == self.key(x) else {"dia": night.isoformat(), "chave": self.key(x)}
                    if not m.get("fim"):
                        alive.append((x, until, m))
                    break
        if not alive:
            return 0
        g, n = folks(self.model()), 0
        if not g:
            return 0
        before = json.dumps(mem, sort_keys=True)
        for x, until, m in alive:
            mem[x["id"]] = m
            try:
                n += self._a_single(x, until, m, g, now)
            except Exception as e:  # noqa: BLE001 - uma não segura as outras
                self.log("Chegou em casa:", repr(e))
        ids = {x["id"] for x in self.item_list()}
        mem = {k: v for k, v in mem.items() if k in ids}
        if json.dumps(mem, sort_keys=True) != before:
            self.write(self.file, json.dumps(mem))
        return n

    @staticmethod
    def key(x):
        """Mudou a pessoa, o lugar ou a hora: a conta do dia recomeça."""
        return f"{x['pessoa']} {x['lugar']} {x['ate']}"

    def _a_single(self, x, until, m, g, now):
        p = g["pessoas"].get(x["pessoa"])
        if not p or x["lugar"] not in g["lugares"]:  # a pessoa ou o lugar saiu do Home Assistant: a tela diz
            return 0
        if x["descansa"] and "descansa" not in m and now - datetime.fromisoformat(m.get("perguntou") or "2000-01-01T00:00:00+00:00") >= QUESTION:
            m["perguntou"] = now.isoformat()
            r = self.rests(p["nome"], m["dia"])
            if r is not None:
                m["descansa"] = r
        if m.get("descansa"):
            m["fim"] = True
            return 0
        place, at = g["lugares"][x["lugar"]]["nome"], this_one(x, g)
        if at is False:
            m["fora"] = now.isoformat()
        elif at and m.get("fora") and not m.get("chegou"):
            d = datetime.fromtimestamp(p["desde"], now.tzinfo)  # a hora do Home Assistant, se ela cabe entre a última vez fora e agora
            m["chegou"] = (d if datetime.fromisoformat(m["fora"]) <= d <= now else now).isoformat()
        if m.get("chegou"):
            q = datetime.fromisoformat(m["chegou"])
            was_done = self.do_send(x, *arrived(p["nome"], place, f"{q:%H:%M}"))
            m["fim"] = bool(was_done) or now - q >= TRY
            return int(bool(was_done))
        if at:  # já estava lá: na hora marcada, nada a dizer
            m["fim"] = now >= until
            return 0
        if now < until or m.get("atrasou") or now - until > TRY:
            return 0
        if at is None and now - until < QUESTION:  # o Home Assistant reiniciando: espera a localização voltar
            return 0
        where = "" if at is None or p["onde"] == "not_home" else "em casa" if p["onde"] == "home" else str(p["onde"])
        cel = phone(p["celulares"], self.states(), now)
        m["atrasou"] = bool(self.do_send(x, *was_delayed(p["nome"], place, x, where, cel, now)))
        return int(m["atrasou"])
