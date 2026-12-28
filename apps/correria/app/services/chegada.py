"""A pessoa, o lugar, até que horas e em que dias. Ela chega, e quem
recebe sabe a hora; passou da hora, e quem recebe sabe que ela ainda não chegou.

- Vale o que se viu: a pessoa estava fora e entrou no lugar. Quem já estava lá quando a hora começou a contar (4 horas antes) não gera aviso.
- Uma chegada por dia. Depois do «ainda não chegou», a chegada ainda é contada por 6 horas.
- Celular sem bateria parece atraso: o aviso diz há quanto tempo o celular está sem notícia, e a bateria dele.
- Nos feriados e nas férias da agenda, o aviso descansa. Sem a resposta do CronologIA, ele avisa.
- Quem é acompanhado recebe um aviso dizendo que é.
Só biblioteca padrão; quem lê, manda e grava é o server.py."""
import json
import re
import secrets
import threading
from datetime import datetime, time, timedelta

from services import despertador
from integrations import casa
from integrations.casa import dobrar
from board import catalog

TAG, CANAL = "correria-chegada", "Chegou em casa"
ANTES, DEPOIS = timedelta(hours=4), timedelta(hours=6)
TENTA = timedelta(minutes=30)     # o aviso que o Home Assistant não aceitou tenta de novo por meia hora
PERGUNTA = timedelta(minutes=5)   # de quanto em quanto pergunta de novo ao CronologIA que não respondeu
MUDO = timedelta(minutes=30)      # daqui em diante, o celular está «sem notícia»
QUANTAS = 20
ID, HORA = re.compile(r"[0-9a-f]{8}"), re.compile(r"([01]\d|2[0-3]):[0-5]\d")
PESSOA, LUGAR = re.compile(r"person\.[a-z0-9_]{1,80}"), re.compile(r"zone\.[a-z0-9_]{1,80}")
CASA = "zone.home"
SEM_NOTICIA = ("unknown", "unavailable", "", "none", None)
DIAS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
DESCANSO = re.compile(r"\b(ferias|recesso|feriado|sem aula|nao tem aula|nao ha aula)\b")
# as pessoas e os lugares do Home Assistant (POST /api/template: uma resposta de poucas linhas por minuto)
MODELO = ("{% set g = namespace(l=[]) %}{% for p in states.person %}{% set g.l = g.l + [[p.entity_id, p.name, p.state, p.last_changed.timestamp(), "
          "p.attributes.device_trackers or []]] %}{% endfor %}{% set z = namespace(l=[]) %}{% for p in states.zone %}{% set z.l = z.l + "
          "[[p.entity_id, p.name, p.attributes.persons or []]] %}{% endfor %}{{ {'gente': g.l, 'lugares': z.l} | tojson }}")


# ---------------------------------------------------------------- o que se guarda
def uma(v):
    """Uma chegada pronta para guardar. ValueError com o que falta."""
    v = v if isinstance(v, dict) else {}
    if not PESSOA.fullmatch(str(v.get("pessoa") or "")):
        raise ValueError("Escolha a pessoa.")
    if not LUGAR.fullmatch(str(v.get("lugar") or "")):
        raise ValueError("Escolha o lugar.")
    if not HORA.fullmatch(str(v.get("ate") or "")):
        raise ValueError("Escreva até que horas, como 12:40.")
    dias = sorted({d for d in v.get("dias") or [] if isinstance(d, int) and not isinstance(d, bool) and 0 <= d <= 6}) if isinstance(v.get("dias"), list) else []
    if not dias:
        raise ValueError("Escolha ao menos um dia.")
    para = [p for p in dict.fromkeys(v.get("para") or []) if isinstance(p, str) and PESSOA.fullmatch(p) and p != v["pessoa"]] if isinstance(v.get("para"), list) else []
    if not para:
        raise ValueError("Escolha quem recebe o aviso.")
    return {"id": v["id"] if ID.fullmatch(str(v.get("id") or "")) else secrets.token_hex(4), "pessoa": v["pessoa"], "lugar": v["lugar"], "ate": v["ate"],
            "dias": dias, "para": para[:30], "descansa": v.get("descansa") is not False}


def limpa(v):
    """As guardadas que valem, até 20."""
    out = []
    for x in v if isinstance(v, list) else []:
        try:
            out.append(uma(x))
        except ValueError:
            pass
    return out[:QUANTAS]


# ---------------------------------------------------------------- o que o Home Assistant diz
def dos_estados(estados):
    """O mesmo do MODELO, tirado dos estados: o site próprio não responde a modelos."""
    def quando(s):
        try:
            return datetime.fromisoformat(str(s.get("last_changed")).replace("Z", "+00:00")).timestamp()
        except ValueError:
            return 0.0
    e = [(str(s.get("entity_id") or ""), s, s.get("attributes") or {}) for s in estados]
    return {"gente": [[i, a.get("friendly_name") or i, s.get("state"), quando(s), a.get("device_trackers") or []] for i, s, a in e if i.startswith("person.")],
            "lugares": [[i, a.get("friendly_name") or i, a.get("persons") or []] for i, s, a in e if i.startswith("zone.")]}


def gente(resposta):
    """{pessoas: {id: {nome, onde, desde, celulares}}, lugares: {id: {nome, tem}}}; None se a resposta não serve."""
    try:
        v = json.loads(resposta) if isinstance(resposta, str) else resposta
        return {"pessoas": {str(i): {"nome": str(n), "onde": o, "desde": float(d), "celulares": [str(t) for t in c]} for i, n, o, d, c in v["gente"]},
                "lugares": {str(i): {"nome": "Em casa" if i == CASA else str(n), "tem": [str(p) for p in t]} for i, n, t in v["lugares"]}}
    except (ValueError, TypeError, KeyError):
        return None


def esta(x, g):
    """True (no lugar), False (fora dele) ou None (sem notícia)."""
    p, z = g["pessoas"].get(x["pessoa"]), g["lugares"].get(x["lugar"])
    if not p or not z or p["onde"] in SEM_NOTICIA:
        return None
    return p["onde"] == "home" if x["lugar"] == CASA else p["onde"] == z["nome"] or x["pessoa"] in z["tem"]


def celular(trackers, estados, agora):
    """A última notícia do celular da pessoa: {noticia: datetime ou None, bateria: número ou None}."""
    slugs, quando, bateria = [t.split(".", 1)[-1] for t in trackers], [], None
    for s in estados:
        eid = str(s.get("entity_id") or "")
        if not any(eid == f"device_tracker.{t}" or eid.startswith(f"sensor.{t}_") or eid.startswith(f"binary_sensor.{t}_") for t in slugs):
            continue
        try:
            quando.append(datetime.fromisoformat(str(s.get("last_reported") or s.get("last_updated")).replace("Z", "+00:00")).astimezone(agora.tzinfo))
        except ValueError:
            pass
        if eid.endswith("_battery_level") and (b := casa._num(s.get("state"))) is not None:
            bateria = int(b)
    return {"noticia": max(quando, default=None), "bateria": bateria}


# ---------------------------------------------------------------- as frases
def dias(ds):
    if len(ds) == 7:
        return "todos os dias"
    if len(ds) > 2 and ds == list(range(ds[0], ds[-1] + 1)):
        return f"de {DIAS[ds[0]]} a {DIAS[ds[-1]]}"
    nomes = [DIAS[d] for d in ds]
    return " e ".join([", ".join(nomes[:-1]), nomes[-1]] if len(nomes) > 1 else nomes)


def chegou(nome, lugar, hora):
    return f"🏠 {nome} chegou", f"{lugar}, às {hora}."


def atrasou(nome, lugar, x, onde, cel, agora):
    """O «ainda não chegou», com o que o celular diz. onde: o lugar do Home Assistant em que a pessoa está, ou ""."""
    partes = [f"{lugar}, até {x['ate']}."]
    if onde:
        partes.append(f"Agora: {onde}.")
    passou = agora - cel["noticia"] if cel["noticia"] else None
    if passou is None:
        partes.append("O celular não manda a localização.")
    elif passou >= MUDO:
        partes.append(f"O celular está sem notícia há {despertador.tempo(int(passou.total_seconds() // 60))}.")
    else:
        m = int(passou.total_seconds() // 60)
        partes.append(f"O celular deu notícia há {despertador.tempo(m)}." if m else "O celular deu notícia agora.")
    if cel["bateria"] is not None and cel["bateria"] <= catalog.BATERIA_FRACA:
        partes.append(f"A bateria estava em {cel['bateria']}%.")
    return f"🕒 {nome} ainda não chegou", " ".join(partes)


def acompanhada(x, lugar, quem):
    """O aviso a quem é acompanhado."""
    fica = "em casa: " if x["lugar"] == CASA else f"a este lugar: {lugar}, "
    return "🏠 Sua chegada avisa", f"{quem} {'recebem' if len(x['para']) > 1 else 'recebe'} um aviso quando você chegar {fica}{dias(x['dias'])}, até {x['ate']}."


def situacao(x, g, agora):
    """Para a tela: onde a pessoa está agora."""
    p, em = g["pessoas"].get(x["pessoa"]), esta(x, g)
    if em is None:
        return {"tem": bool(p and p["celulares"]), "texto": "Sem notícia agora" if p and p["celulares"] else "Sem localização"}
    if em:
        d = datetime.fromtimestamp(p["desde"], agora.tzinfo)
        return {"tem": True, "texto": f"{g['lugares'][x['lugar']]['nome']} agora" + (f", desde {d:%H:%M}" if d.date() == agora.date() else "")}
    return {"tem": True, "texto": "Fora agora" if p["onde"] == "not_home" else f"Agora: {'em casa' if p['onde'] == 'home' else p['onde']}"}


def descanso(eventos, nome):
    """O dia todo de férias, de recesso ou sem aula, na agenda da pessoa ou da casa."""
    return any(isinstance(e, dict) and e.get("dia_todo") and not e.get("modelo") and dobrar(e.get("de") or "casa") in ("casa", dobrar(nome))
               and DESCANSO.search(dobrar(e.get("titulo") or "")) for e in eventos)


class Chegadas:
    """A volta de minuto em minuto. O arquivo, fora do backup, guarda o que já se viu e disse hoje de cada chegada."""

    def __init__(self, arquivo, lista, ler, gravar, modelo, estados, mandar, descansa, log):
        self.arquivo, self.lista, self.ler, self.gravar = arquivo, lista, ler, gravar
        self.modelo, self.estados, self.mandar, self.descansa, self.log = modelo, estados, mandar, descansa, log
        self.trava = threading.Lock()

    def volta(self, agora=None):
        agora = agora or datetime.now().astimezone()
        if not self.trava.acquire(blocking=False):
            return 0
        try:
            return self._volta(agora)
        finally:
            self.trava.release()

    def _volta(self, agora):
        mem, vivas = self.ler(self.arquivo), []
        for x in self.lista():
            for dia in (agora.date(), agora.date() - timedelta(days=1)):  # a de tarde da noite passa da meia-noite
                ate = datetime.combine(dia, time.fromisoformat(x["ate"]), agora.tzinfo)
                if dia.weekday() in x["dias"] and ate - ANTES <= agora <= ate + DEPOIS:
                    m = mem.get(x["id"])
                    m = m if isinstance(m, dict) and m.get("dia") == dia.isoformat() and m.get("chave") == self.chave(x) else {"dia": dia.isoformat(), "chave": self.chave(x)}
                    if not m.get("fim"):
                        vivas.append((x, ate, m))
                    break
        if not vivas:
            return 0
        g, n = gente(self.modelo()), 0
        if not g:
            return 0
        antes = json.dumps(mem, sort_keys=True)
        for x, ate, m in vivas:
            mem[x["id"]] = m
            try:
                n += self._uma(x, ate, m, g, agora)
            except Exception as e:  # noqa: BLE001 - uma não segura as outras
                self.log("Chegou em casa:", repr(e))
        ids = {x["id"] for x in self.lista()}
        mem = {k: v for k, v in mem.items() if k in ids}
        if json.dumps(mem, sort_keys=True) != antes:
            self.gravar(self.arquivo, json.dumps(mem))
        return n

    @staticmethod
    def chave(x):
        """Mudou a pessoa, o lugar ou a hora: a conta do dia recomeça."""
        return f"{x['pessoa']} {x['lugar']} {x['ate']}"

    def _uma(self, x, ate, m, g, agora):
        p = g["pessoas"].get(x["pessoa"])
        if not p or x["lugar"] not in g["lugares"]:  # a pessoa ou o lugar saiu do Home Assistant: a tela diz
            return 0
        if x["descansa"] and "descansa" not in m and agora - datetime.fromisoformat(m.get("perguntou") or "2000-01-01T00:00:00+00:00") >= PERGUNTA:
            m["perguntou"] = agora.isoformat()
            r = self.descansa(p["nome"], ate.date().isoformat())
            if r is not None:
                m["descansa"] = r
        if m.get("descansa"):
            m["fim"] = True
            return 0
        lugar, em = g["lugares"][x["lugar"]]["nome"], esta(x, g)
        if em is False:
            m["fora"] = agora.isoformat()
        elif em and m.get("fora") and not m.get("chegou"):
            d = datetime.fromtimestamp(p["desde"], agora.tzinfo)  # a hora do Home Assistant, se ela cabe entre a última vez fora e agora
            m["chegou"] = (d if datetime.fromisoformat(m["fora"]) <= d <= agora else agora).isoformat()
        if m.get("chegou"):
            q = datetime.fromisoformat(m["chegou"])
            foi = self.mandar(x, *chegou(p["nome"], lugar, f"{q:%H:%M}"))
            m["fim"] = bool(foi) or agora - q >= TENTA
            return int(bool(foi))
        if em:  # já estava lá: na hora marcada, nada a dizer
            m["fim"] = agora >= ate
            return 0
        if agora < ate or m.get("atrasou") or agora - ate > TENTA:
            return 0
        if em is None and agora - ate < PERGUNTA:  # o Home Assistant reiniciando: espera a localização voltar
            return 0
        onde = "" if em is None or p["onde"] == "not_home" else "em casa" if p["onde"] == "home" else str(p["onde"])
        cel = celular(p["celulares"], self.estados(), agora)
        m["atrasou"] = bool(self.mandar(x, *atrasou(p["nome"], lugar, x, onde, cel, agora)))
        return int(m["atrasou"])
