"""Falar nas caixas da casa, para quem está sem o celular na mão: o remédio que passou da hora e as rondas. Desligado de início, e só nas
caixas que a pessoa escolher. Quais servem, o próprio Home Assistant diz, pelo que cada aparelho sabe fazer, nunca pelo nome da integração:

- a caixa que recebe o recado por entidades notify (os Echo): a que só fala e a que também leva um título, que toca o sininho antes. O grupo
de caixas só tem a segunda, e fica nas «outras»: um recado só sai em todas as Alexas de uma vez se a pessoa escolher;
- as outras (media_player que toca um arquivo), pela Texto para fala (tts.speak). A TV e a conta de música (um serviço, não um aparelho) ficam de fora.

A que não diz que é uma caixa de som vai para as «outras»: a pessoa decide.

O nome do remédio e os valores em dinheiro nunca são falados, porque a casa toda ouve; o nome do remédio também não vai para o registro.
No horário de silêncio, nada; o remédio atrasado mais de 2 horas já não é falado (melhor calar que mandar tomar a dose da noite de
manhã)."""
import hashlib
import re
import threading
import time
from datetime import datetime, timedelta

from ai import central as C
from shared import safe_files
from shared.text import fold_keep_spaces

KINDS = ("remedio", "ronda", "ronda_atrasada")
BASIC = ("remedio", "ronda")
IN_WORDS = {"remedio": "o remédio atrasado", "ronda": "a ronda concluída", "ronda_atrasada": "a ronda atrasada"}
SRC, UNTIL = "22:00", "07:00"
HOUR = re.compile(r"(?:[01]\d|2[0-3]):[0-5]\d")
ID = re.compile(r"(?:notify|media_player)\.[a-z0-9_]{1,200}")
PLAY_FILE, ANUNCIA = 512, 1 << 20    # MediaPlayerEntityFeature: PLAY_MEDIA e MEDIA_ANNOUNCE
COM_TITULO = 1    # NotifyEntityFeature.TITLE
SININHO = re.compile(r"announce|anuncio|anúncio|sino|chime", re.I)  # num Home Assistant que ainda não diz o que a entidade aceita
OVERDUE = re.compile(r"atrasado (\d{1,4}) (min|h)(?: · (.{1,80}))?")
STALE_MIN = 120
STORE_SEC = 300
TRY_SEC = 2 * 3600  # a ronda atrasada que nenhuma caixa aceitou tenta de novo por duas horas
TEST = "Teste do CorrerIA. É assim que o recado sai nesta caixa."


def in_silence(now, src, until):
    """O horário de silêncio vai até a manhã do dia seguinte quando começa à noite. Os dois iguais ou vazios: sem silêncio."""
    h = now.strftime("%H:%M")
    return False if not src or not until or src == until else src <= h < until if src < until else h >= src or h < until


def _name(state, r):
    """O nome da caixa: o da entidade sem o «Speak» do fim, que é o nome que o Home Assistant dá à voz."""
    name = " ".join(str((state.get("attributes") or {}).get("friendly_name") or r["entity_id"].split(".")[1].replace("_", " ")).split())
    for end in (r.get("name"), r.get("original_name"), "Speak", "Falar"):
        if end and fold_keep_spaces(name).endswith(" " + fold_keep_spaces(end)):
            return name[:-len(end)].strip(" -·")
    return name


def _toca_o_sino(state, r):
    is_accepted = (state.get("attributes") or {}).get("supported_features")
    return bool(is_accepted & COM_TITULO) if isinstance(is_accepted, int) and is_accepted else bool(SININHO.search(f"{r.get('translation_key') or ''} {str(r.get('unique_id') or '').rsplit('-', 1)[-1]}"))


def list_items(states, registry, with_voice, devices=(), chosen_list=()):
    """[{id, nome, tipo: alexa (fala por uma entidade notify) ou voz, sino?: a entidade que toca o sininho antes, fora?, outra?: não diz que é uma caixa de som}] pelo
    nome. with_voice: há Texto para fala. escolhidas: a que a pessoa já usa fica na lista, mesmo sem dizer que serve."""
    est = {s["entity_id"]: s for s in states if isinstance(s, dict) and s.get("entity_id")}
    reg = {r["entity_id"]: r for r in registry if isinstance(r, dict) and r.get("entity_id")}
    service_list = {d.get("id") for d in devices if isinstance(d, dict) and d.get("entry_type") == "service"}
    outside = lambda i: (est.get(i) or {}).get("state") == "unavailable"  # noqa: E731
    has = {}  # o que há em cada aparelho: os domínios e, se há, a classe do media_player
    for i, r in reg.items():
        if r.get("device_id"):
            has.setdefault(r["device_id"], {})[i.split(".")[0]] = ((est.get(i) or {}).get("attributes") or {}).get("device_class")
    voices, out = {}, []
    for i, r in reg.items():
        do = has.get(r.get("device_id")) or {}
        if i.startswith("notify.") and i in est and do and not r.get("hidden_by") and r["device_id"] not in service_list and "device_tracker" not in do and do.get("media_player") != "tv":
            voices.setdefault(r["device_id"], {}).setdefault("sino" if _toca_o_sino(est[i], r) else "fala", r)
    for d, e in voices.items():
        if "fala" in e:
            i, bell = e["fala"]["entity_id"], (e.get("sino") or {}).get("entity_id")
            out.append({"id": i, "nome": _name(est[i], e["fala"]), "tipo": "alexa", **({"sino": bell} if bell and not outside(bell) else {}), **({"fora": True} if outside(i) else {}),
                        **({} if bell or "media_player" in has[d] else {"outra": True})})
        elif "media_player" in has[d]:
            i = e["sino"]["entity_id"]
            out.append({"id": i, "nome": _name(est[i], e["sino"]), "tipo": "alexa", "outra": True, **({"fora": True} if outside(i) else {})})
    already = {d for d, e in voices.items() if "fala" in e or "media_player" in has[d]}
    for i, s in est.items():
        a, r = s.get("attributes") or {}, reg.get(i) or {}
        plays = a.get("supported_features")
        serve = isinstance(plays, int) and plays & PLAY_FILE and a.get("device_class") != "tv" and r.get("device_id") not in service_list | already and not r.get("hidden_by")
        if with_voice and i.startswith("media_player.") and (serve or i in chosen_list):
            box = i in chosen_list or a.get("device_class") == "speaker" or plays & ANUNCIA
            out.append({"id": i, "nome": _name(s, {"entity_id": i}), "tipo": "voz", **({"fora": True} if outside(i) else {}), **({} if box else {"outra": True})})
    return sorted(out, key=lambda x: (fold_keep_spaces(x["nome"]), x["id"]))


def speech_voice(engines):
    """(a Texto para fala que fala português, o código do idioma dela) ou None. A que o Home Assistant diz que vai sair fica por último."""
    good = [m for m in engines if isinstance(m, dict) and m.get("engine_id") and m.get("supported_languages")]
    m = next(iter(sorted(good, key=lambda x: (x.get("deprecated") is True, not str(x["engine_id"]).startswith("tts.")))), None)
    return (m["engine_id"], m["supported_languages"][0]) if m else None


# ---- o que é falado

def merge(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " e " + names[-1]


def cleaned(text):
    """Só o que dá para falar: sem os sinais que a caixa leria como código."""
    return " ".join(re.sub(r"[<>&*_`#]+", " ", str(text or "")).split())


def date_range(t):
    return "manhã" if 4 <= t.hour < 12 else "tarde" if 12 <= t.hour < 18 else "noite"


def overdue(rows, now):
    """[{chave, de, periodo}] dos remédios que passaram da hora, das linhas do «agora» do CronologIA. O nome do remédio só entra na
    chave, embaralhado."""
    out = []
    for l in rows or []:
        m = OVERDUE.fullmatch(str(l.get("detalhe") or "")) if l.get("tipo") == "remedio" and l.get("tom") == "atrasado" else None
        minutes_count = int(m.group(1)) * (60 if m.group(2) == "h" else 1) if m else None
        if m and minutes_count < STALE_MIN:
            src = cleaned(m.group(3))
            src = "" if fold_keep_spaces(src) in ("todos", "casa", "a casa") else src
            out.append({"chave": hashlib.sha256(f"{l.get('texto')}|{src}".encode()).hexdigest()[:16], "de": src, "periodo": date_range(now - timedelta(minutes=minutes_count))})
    return out


def medicines_sentence(items):
    """«Está na hora do remédio da manhã de Ana e Beto.» Um remédio ou vários, a casa ouve a mesma coisa: nunca quais são."""
    groups = {}
    for x in items:
        groups.setdefault(x["periodo"], []).append(x["de"])
    sentences = []
    for p, src in groups.items():
        names = list(dict.fromkeys(n for n in src if n))
        several = len(src) > max(1, len(names))
        sentences.append(f"Está na hora {'dos remédios' if several else 'do remédio'} da {p}" + (f" de {merge(names)}" if names and all(src) else "") + ".")
    return " ".join(sentences)


def round_sentence(name, where, person, still_missing):
    """«Ronda da casa concluída por Ana: Cozinha. Ainda atrasadas: Sala e Quarto.»"""
    done = f"{name} concluída" + (f" por {person}" if person else "") + (f": {where}" if where else "")
    more = len(still_missing) - 5
    return cleaned(done + "." + (f" Ainda atrasadas: {merge([*still_missing[:5], *([f'mais {more}'] if more > 0 else [])])}." if still_missing else ""))


class Speakers:
    """opcoes: a config; estados, registro, aparelhos, motores: do Home Assistant, e um erro neles sobe; chamar(servico, corpo)."""

    def __init__(self, file, *, options, states, registry, engines, call_fn, log, devices=lambda: [], now=datetime.now, clock=time.time):
        self.file, self.options, self.states, self.registry, self.engines, self.call_fn = file, options, states, registry, engines, call_fn
        self.devices = devices
        self.log, self.now, self.clock = log, now, clock
        self.lock, self.kept, self.voiced_list, self.trying = threading.RLock(), None, {}, None

    def view(self, force=False):
        """{caixas, voz}: as da casa agora, guardadas por 5 minutos."""
        with self.lock:
            if not force and self.kept and self.clock() - self.kept[0] < STORE_SEC:
                return self.kept[1]
        v = speech_voice(self.engines())
        r = {"caixas": list_items(self.states(), self.registry(), bool(v), self.devices(), self.options().get("falar_onde") or ()), "voz": v}
        with self.lock:
            self.kept = (self.clock(), r)
        return r

    def speech(self, kind):
        """Dá para falar isto agora? A chave ligada, a caixa e o tipo escolhidos e fora do horário de silêncio."""
        c = self.options()
        return bool(c["falar_on"] and c["falar_onde"] and kind in c["falar_que"] and not in_silence(self.now(), c["falar_de"], c["falar_ate"]))

    def speak(self, text):
        """Fala nas caixas escolhidas; devolve o nome das que receberam. Uma que falha não cala as outras."""
        c, v = self.options(), self.view()
        which_ones = [x for x in v["caixas"] if x["id"] in c["falar_onde"]]
        if len(which_ones) < len(c["falar_onde"]):  # a caixa que mudou de nome ou voltou agora: olha de novo antes de desistir
            v = self.view(True)
            which_ones = [x for x in v["caixas"] if x["id"] in c["falar_onde"]]
        were = []
        for kind in ("alexa", "voz"):
            of_this = [x for x in which_ones if x["tipo"] == kind and not x.get("fora")]
            if not of_this:
                continue
            try:
                if kind == "alexa":
                    self.call_fn("notify/send_message", {"entity_id": [x.get("sino") if c["falar_sino"] and x.get("sino") else x["id"] for x in of_this], "message": text})
                else:
                    self.call_fn("tts/speak", {"entity_id": v["voz"][0], "media_player_entity_id": [x["id"] for x in of_this], "message": text, "language": v["voz"][1], "cache": False})
                were += [x["nome"] for x in of_this]
            except Exception as e:  # noqa: BLE001 (o Home Assistant fora do ar ou a caixa que não aceitou)
                self.log("Falar nas caixas:", e)
        return were

    def say(self, kind, text):
        """Fala um aviso, se dá, e anota no registro sem o texto."""
        if not text or not self.speech(kind):
            return []
        try:
            were = self.speak(text)
        except Exception as e:  # noqa: BLE001 (sem a resposta do Home Assistant, fica para a volta seguinte)
            self.log("Falar nas caixas:", e)
            return []
        if were:
            self.log(f"Falei {IN_WORDS[kind]} em: {', '.join(were)}")
        return were

    def medicines(self, rows):
        """Cada remédio que passou da hora é falado uma vez, os do mesmo momento juntos. O que saiu da lista (tomado, pulado) e
        voltou a atrasar é outro. A caixa que não aceitou tenta na volta seguinte."""
        with self.lock:
            now_, account = overdue(rows, self.now()), {}
            new_ones = []
            for x in now_:
                account[x["chave"]] = account.get(x["chave"], 0) + 1
                if account[x["chave"]] > self.voiced_list.get(x["chave"], 0):
                    new_ones.append(x)
            self.voiced_list = {k: min(n, self.voiced_list.get(k, 0)) for k, n in account.items()}
            if new_ones and self.say("remedio", medicines_sentence(new_ones)):
                self.voiced_list = account
            return new_ones

    def late_round(self, hour, text):
        """Uma vez por dia, a partir do horário do aviso das rondas. texto: a frase, só pedida na hora; vazia, nada atrasado hoje."""
        now_ = self.now()
        today = now_.strftime("%Y-%m-%d")
        if not self.speech("ronda_atrasada") or now_.strftime("%H:%M") < hour or (safe_files.read_dict(self.file) or {}).get("ronda") == today:
            return []
        if not self.trying or self.trying[0] != today:
            self.trying = (today, self.clock())
        t = cleaned(text())
        were = self.say("ronda_atrasada", t)
        if were or not t or self.clock() - self.trying[1] >= TRY_SEC:
            C._write_json(self.file, {"ronda": today})
        return were

    def testar(self):
        """O Testar da tela: fala agora, também no horário de silêncio, porque quem tocou está esperando ouvir."""
        if not self.options()["falar_onde"]:
            raise ValueError("Escolha uma caixa.")
        try:
            self.view(True)
            were = self.speak(TEST)
        except Exception as e:  # noqa: BLE001
            self.log("Falar nas caixas:", e)
            raise ValueError("O Home Assistant não respondeu. Espere um pouco e tente de novo.") from e
        if not were:
            raise ValueError("A caixa não respondeu. Veja se ela está ligada e tente de novo.")
        return were
