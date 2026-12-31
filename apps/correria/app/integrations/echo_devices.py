"""As Alexas da casa, sem o Home Assistant. A conta e os pedidos à Amazon são do alexa.py; aqui ficam o áudio, as listas iguais dos dois
lados e o que a tela e a Conversa mostram.

O áudio: a Amazon busca o arquivo num endereço da internet. Ele fica só na memória, por 10 minutos, com um nome sorteado
(/alexa/<nome>.mp3, na porta pública), no formato que a Alexa toca (o lame converte).
As listas: a de compras anda com a do EconomIA e a de tarefas com uma lista do ResolvIA. O comparar olha o que mudou de cada lado desde a
volta anterior; na primeira, o que falta num lado entra no outro."""
import io
import json
import os
import re
import secrets
import subprocess
import threading
import time
import wave

from data import tables
from integrations import alexa
from integrations.apps import AppError, ToolError
from shared import safe_files
from shared.text import fold_keep_spaces

AlexaError = alexa.AlexaError
RATE = 16000                  # a gravação da tela: 16 bits, mono
AUDIO_VALID, AUDIOS = 600, 10
WAIT_FETCH = 8             # quanto esperar a Amazon buscar o arquivo antes de dizer que ela não veio
RETURN, EACH, AFTER_ERROR = 60, 300, 900
AROUND = 25                # mudanças na Amazon em cada volta: muitas de uma vez, e ela recusa
LIST_ID = re.compile(r"todo\.[a-z0-9_]{1,200}")
HOUR = re.compile(r"([01]?\d|2[0-3])[:h]([0-5]\d)?")
DAYS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
NO_ADDRESS = "Para mandar um áudio, escreva o Endereço da casa na internet em Configurações › MCP e ligue o conector."
DID_NOT_FETCH = "A Amazon não buscou o áudio. Confira se o endereço da casa abre fora do Wi-Fi."
DID_NOT_CONVERT = "Não consegui preparar o áudio. Grave de novo."
DID_NOT_HEAR = "Não ouvi nada. Toque em Gravar e fale."


def as_mp3(pcm):
    """A gravação da tela no MP3 que a Alexa toca (48 kbps, 24 kHz)."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    try:
        r = subprocess.run(["lame", "-S", "-t", "--cbr", "-b", "48", "--resample", "24", "-m", "m", "-", "-"], input=buf.getvalue(), capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        raise AlexaError(DID_NOT_CONVERT) from None
    if r.returncode or not r.stdout:
        raise AlexaError(DID_NOT_CONVERT)
    return r.stdout


def _k(text):
    return " ".join(fold_keep_spaces(text).split())


def compare(pairs, A, B):
    """O que mudou de cada lado. A e B: {id: (texto, feito)}, da Alexa e do app; pares: [{a, b, na, nb, fa, fb}], o que cada lado dizia na
    volta anterior. Devolve (os pares que ficam, [(lado, verbo, par, valor)]), com o lado onde a mudança tem de ser feita."""
    stays, does = [], []
    for p in map(dict, pairs):
        a, b = A.get(p["a"]), B.get(p["b"])
        if a is None and b is None:
            continue
        if not p["b"]:  # foi para o app, e ele guardou com outro nome: fica quieto até sair da Alexa
            stays.append(p)
            continue
        if a is None or b is None:
            if p["fa"] or p["fb"] or (a or b)[1]:  # já estava feito: sair de um lado não apaga do outro
                continue
            stays.append(p)
            does.append(("app" if a is None else "alexa", "apagar", p, None))
            continue
        stays.append(p)
        if _k(a[0]) == _k(b[0]):
            p["na"] = p["nb"] = _k(a[0])
        if a[1] == b[1]:
            p["fa"] = p["fb"] = a[1]
        if _k(a[0]) != p["na"]:
            does.append(("app", "renomear", p, a[0]))
        elif _k(b[0]) != p["nb"]:
            does.append(("alexa", "renomear", p, b[0]))
        if a[1] != p["fa"]:
            does.append(("app", "marcar", p, a[1]))
        elif b[1] != p["fb"]:
            does.append(("alexa", "marcar", p, b[1]))
    already_a, already_b = {p["a"] for p in stays}, {p["b"] for p in stays}
    names = {p[c] for p in stays for c in ("na", "nb")}  # o repetido de um lado só não vira outro no outro lado
    loose = {}
    for i, (t, done) in B.items():
        if i not in already_b:
            loose.setdefault(_k(t), (i, t, done))
    from_alexa = {}
    for i, (t, done) in A.items():
        if i not in already_a and _k(t) and _k(t) not in names:
            before = from_alexa.get(_k(t))
            if before is None or before[2] and not done:
                from_alexa[_k(t)] = (i, t, done)
    for n, (i, t, done) in from_alexa.items():
        b = loose.pop(n, None)
        if b is None:
            if not done:
                does.append(("app", "por", {"a": i, "b": "", "na": n, "nb": n, "fa": False, "fb": False}, t))
        elif done and b[2]:
            continue
        else:
            p = {"a": i, "b": b[0], "na": n, "nb": n, "fa": done, "fb": b[2]}
            stays.append(p)
            if b[2]:
                does.append(("app", "por", p, t))      # a casa quer de novo o que já tinha comprado
            elif done:
                does.append(("alexa", "marcar", p, False))
    for n, (i, t, done) in loose.items():
        if not done and n and n not in names:
            does.append(("alexa", "por", {"a": "", "b": i, "na": n, "nb": n, "fa": False, "fb": False}, t))
    return stays, does


class Shopping:
    """A lista de compras do EconomIA: o item é o nome dele."""
    from_alexa, app = "compras", "economia"

    def __init__(self, use, read):
        self.use, self.read = use, read  # ler(o texto do economia_lista) → [(nome, comprado)]

    def items(self):
        return {_k(n): (n, done) for n, done in self.read(self.use(self.app, "lista", {})) if _k(n)}

    def by(self, text):
        self.use(self.app, "por_na_lista", {"produto": text})

    def mark(self, i, text, done):
        try:
            self.use(self.app, "comprei", {"produto": text} if done else {"produto": text, "desfazer": True})
        except ToolError:
            if done:
                raise
            self.by(text)  # a compra é de outro dia: ela fica, e o item volta a faltar

    def rename(self, i, text, new_item):
        self.delete(i, text)
        self.by(new_item)

    def delete(self, i, text):
        self.use(self.app, "tirar_da_lista", {"produto": text})


class Tasks:
    """Uma lista do ResolvIA."""
    from_alexa, app = "tarefas", "resolvia"

    def __init__(self, use, item_list):
        self.use, self.item_list = use, item_list

    def items(self):
        r = json.loads(self.use(self.app, "tarefas", {"lista": self.item_list, "situacao": "todas", "limite": 500}))
        if r.get("listas_sem_resposta"):  # vazia porque o Home Assistant não respondeu: igualar apagaria tudo da Alexa
            raise AppError("a lista não respondeu")
        return {t["id"]: (t["texto"], t["situacao"] != "pendente") for t in r["tarefas"]}

    def by(self, text):
        self.use(self.app, "criar_tarefa", {"lista": self.item_list, "texto": text})

    def mark(self, i, text, done):
        self.use(self.app, "concluir_tarefa", {"id": i, "quem": "ninguém", "concluida": done})  # quem falou com a Alexa, ela não diz

    def rename(self, i, text, new_item):
        self.use(self.app, "editar_tarefa", {"id": i, "texto": new_item})

    def delete(self, i, text):
        self.use(self.app, "apagar_tarefa", {"id": i})


class Home:
    """opcoes: {compras, tarefas (a lista do ResolvIA)}; usar(app, ferramenta, argumentos) → o texto; publico: o endereço da casa na internet, ou "";
    read_shopping(texto) → [(nome, comprado)]."""

    def __init__(self, folder, options, use, public_item, read_shopping, log, account=None, converter=as_mp3, clock=time.time):
        self.account = account or alexa.Alexa(os.path.join(folder, "alexa.json"), log)
        self.file = os.path.join(folder, "alexa_listas.json")
        self.options, self.use, self.public_item, self.read_shopping, self.log, self.converter, self.clock = options, use, public_item, read_shopping, log, converter, clock
        self.wakes = threading.Event()
        self._lock, self._audios, self._watched_items, self._errors, self._time = threading.Lock(), {}, {}, {}, 0
        self._est = safe_files.read_dict(self.file)

    def is_enabled(self):
        return self.account.state()["ligada"]

    # ---------- o que a tela mostra
    def summary(self):
        """No estado do app: sem falar com a Amazon."""
        e = self.account.state()
        return {"ligada": e["ligada"], "conta": e["conta"], "erro": e["erro"], "listas": dict(self._errors)}

    def screen(self):
        """As Alexas e o que está marcado nelas (os alarmes, os lembretes e os timers)."""
        names = {}
        aps = self.account.devices()
        for x in aps:
            names[x["id"]] = x["nome"]
        return {"aparelhos": [{k: x[k] for k in ("id", "nome", "tipo", "online")} for x in aps], "audio": bool(self.public_item()), "segundos": tables.service_limit("alexa", "segundos_do_audio"),
                "avisos": [dict(a, onde=names.get(a["aparelho"], "Alexa"), quando_txt=when(a)) for a in self.account.notices() if a["ligado"] or a["tipo"] == "alarme"]}

    def names(self, ids):
        aps = {x["id"]: x["nome"] for x in self.account._speakers().values()}
        return [aps.get(i, "Alexa") for i in ids]

    def per_name(self, names):
        """Os ids das Alexas pelos nomes que a pessoa disse; None quando é a casa toda."""
        names = [names] if isinstance(names, str) else names
        if not names:
            return None
        aps, out = self.account.devices(), []
        for n in names:
            if _k(n) in ("todas", "todos", "casa toda", "casa inteira", "toda a casa"):
                return None
            serve = [x for x in aps if _k(x["nome"]) == _k(n)] or [x for x in aps if _k(n) and _k(n) in _k(x["nome"])]
            if len(serve) != 1:
                raise AlexaError(f"Não achei a Alexa «{n}». As da casa: {', '.join(x['nome'] for x in aps) or 'nenhuma'}.")
            out.append(serve[0]["id"])
        return out

    # ---------- falar e tocar
    def say(self, text, ids=None, bell=False):
        """O texto na voz da Alexa. Devolve a frase do que aconteceu."""
        return self._went((self.account.announce if bell else self.account.speak)(text, ids))

    def _went(self, r):
        outside = self.names(r["fora"])
        return "Enviado: " + merge(self.names(r["para"])) + (f". Sem internet: {merge(outside)}." if outside else "")

    def written(self, pcm, ids=None):
        """A gravação da tela nas Alexas."""
        base = self.public_item()
        if not base:
            raise AlexaError(NO_ADDRESS)
        if len(pcm) < RATE * 2 * 0.4:
            raise AlexaError(DID_NOT_HEAR)
        most = RATE * 2 * (tables.service_limit("alexa", "segundos_do_audio") + 1)
        mp3, name, came = self.converter(pcm[:most]), secrets.token_urlsafe(12), threading.Event()
        with self._lock:
            now = self.clock()
            alive_items = [(n, x) for n, x in self._audios.items() if x[1] > now][-(AUDIOS - 1):]
            self._audios = dict(alive_items, **{name: (mp3, now + AUDIO_VALID, came)})
        r = self.account.play(f"{base}/alexa/{name}.mp3", ids)
        if not came.wait(WAIT_FETCH):
            raise AlexaError(DID_NOT_FETCH)
        return self._went(r)

    def audio(self, name):
        """O MP3 deste nome, para a porta pública; None quando não há ou venceu."""
        x = self._audios.get(name)
        if not x or x[1] <= self.clock():
            return None
        x[2].set()
        return x[0]

    # ---------- as listas
    def _sides(self):
        o, out = self.options(), []
        if o["compras"]:
            out.append((Shopping(self.use, self.read_shopping), "economia"))
        if o["tarefas"]:
            out.append((Tasks(self.use, o["tarefas"]), o["tarefas"]))
        return out

    def _write(self):
        tmp = self.file + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._est, f, ensure_ascii=False)
            os.replace(tmp, self.file)
        except OSError as e:
            self.log("Alexa: não gravei as listas:", type(e).__name__)

    def check(self, force=False):
        """Uma volta: o app é lido a cada minuto; a Amazon, a cada 5, ou na hora em que a lista do app mudou."""
        sides = self._sides() if self.is_enabled() else []
        for name in [n for n in self._errors if n not in {x.from_alexa for x, _ in sides}]:
            self._errors.pop(name)
        now = self.clock()
        due = force or now - self._time >= (AFTER_ERROR if any(self._errors.values()) else EACH)
        for side, with_ in sides:
            try:
                B = side.items()
                if due or (B != self._watched_items.get(side.from_alexa) and not self._errors.get(side.from_alexa)):
                    self._equalize(side, with_, B)
                self._errors[side.from_alexa] = ""
            except AlexaError as e:
                self._errored(side, str(e))
            except Exception as e:  # noqa: BLE001  (o app fora do ar ou uma resposta de outra versão: tenta na próxima)
                self._errored(side, f"O {'EconomIA' if side.app == 'economia' else 'ResolvIA'} não respondeu.", type(e).__name__)
        if due:
            self._time = now

    def _errored(self, side, sentence, detail=""):
        if self._errors.get(side.from_alexa) != sentence:
            self.log(f"Alexa, lista de {side.from_alexa}: {sentence}", detail)
        self._errors[side.from_alexa] = sentence

    def _equalize(self, side, with_, B):
        A = {i["id"]: (i["texto"], i["feito"]) for i in self.account.items(side.from_alexa)}
        est = self._est.get(side.from_alexa)
        if not est or est.get("com") != with_:
            est = {"com": with_, "pares": [], "sumiu": 0}
        pairs, does = compare(est["pares"], A, B)
        # sumiu quase tudo de um lado: pode ser uma resposta pela metade. Só apaga do outro se continuar assim na terceira volta
        some = [x for x in does if x[1] == "apagar"]
        much = len(some) > 3 and len(some) * 2 > len(pairs)
        est["sumiu"] = est.get("sumiu", 0) + 1 if much else 0
        if much and est["sumiu"] < 3:
            does = [x for x in does if x[1] != "apagar"]
        new_ones, in_amazon = [], 0
        try:
            for where, verb_word, p, v in does:
                if where == "alexa":
                    if in_amazon >= AROUND:
                        continue
                    in_amazon += 1
                try:
                    if self._make(side, where, verb_word, p, v, A, B, pairs):
                        new_ones.append(p)
                except ToolError as e:  # o app não quis: fica como cada lado está, sem pedir de novo a cada volta
                    self.log(f"Alexa, lista de {side.from_alexa}: o módulo não aceitou {verb_word}:", str(e)[:200])
                    a, b = A.get(p["a"]), B.get(p["b"])
                    if a and b:
                        p.update(na=_k(a[0]), nb=_k(b[0]), fa=a[1], fb=b[1])
                    elif verb_word == "apagar":
                        pairs.remove(p)
                    else:
                        pairs.append(p)
                except AlexaError as e:
                    if str(e) not in (alexa.NO_ITEM, alexa.CHANGED, alexa.LONG_ITEM):  # o deste item: os outros seguem
                        raise
            if new_ones:
                self._find(side, new_ones, {p["b"] for p in pairs})
        finally:
            self._est[side.from_alexa] = dict(est, pares=pairs)
            self._write()
        self._watched_items[side.from_alexa] = side.items() if does else B

    def _make(self, side, where, verb_word, p, v, A, B, pairs):
        """Uma mudança; o par só guarda o que deu certo, e o resto volta na próxima. True: entrou no app e falta saber com que id."""
        if where == "app":
            text = B.get(p["b"], ("",))[0]
            if verb_word == "por":
                side.by(v[:1].upper() + v[1:])  # a Alexa escreve tudo em minúsculas
                if p["b"]:
                    return False
                pairs.append(p)
                return True
            if verb_word == "apagar":
                side.delete(p["b"], text)
                pairs.remove(p)
            elif verb_word == "renomear":
                side.rename(p["b"], text, v)
                p["na"] = p["nb"] = _k(v)
                if side.app == "economia":  # lá o id é o nome
                    p["b"] = _k(v)
            else:
                side.mark(p["b"], text, v)
                p["fa"] = p["fb"] = v
            return False
        if verb_word == "por":
            r = self.account.by(side.from_alexa, v)
            if r:
                pairs.append(dict(p, a=r["id"], na=_k(r["texto"] or v)))
        elif verb_word == "apagar":
            self.account.delete(side.from_alexa, p["a"])
            pairs.remove(p)
        elif verb_word == "renomear":
            self.account.rename(side.from_alexa, p["a"], v)
            p["na"] = p["nb"] = _k(v)
        else:
            self.account.mark(side.from_alexa, p["a"], v)
            p["fa"] = p["fb"] = v
        return False

    def _find(self, side, new_ones, already):
        """O id que o app deu ao que acabou de entrar, pelo nome."""
        per_name = {_k(t): i for i, (t, done) in side.items().items() if i not in already and not done}
        for p in new_ones:
            p["b"] = per_name.pop(p["na"], "")

    def loop(self):
        while True:
            try:
                self.check(self.wakes.is_set())
            except Exception as e:  # noqa: BLE001
                self.log("Alexa: a volta das listas falhou:", type(e).__name__)
            self.wakes.clear()
            self.wakes.wait(RETURN)


def merge(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " e " + names[-1] if names else ""


def when(a):
    """«07:00 · segunda e quarta», «amanhã às 07:00» fica com a tela; aqui, a hora e os dias."""
    d = a["repete"]
    days = "" if d == [] else "repete" if d is None else "todos os dias" if len(d) == 7 else "dias úteis" if d == [0, 1, 2, 3, 4] else "fim de semana" if d == [5, 6] else merge([DAYS[x] for x in d])
    day = f"{a['quando'][8:10]}/{a['quando'][5:7]}" if a["quando"] and not days else ""
    return " · ".join(x for x in (a["hora"], days or day) if x)


def time_of(text):
    """«7:30», «7h», «07h30» → (7, 30); AlexaError no que não é hora."""
    m = HOUR.fullmatch(str(text or "").strip().lower())
    if not m:
        raise AlexaError(alexa.BAD_HOUR)
    return int(m.group(1)), int(m.group(2) or 0)
