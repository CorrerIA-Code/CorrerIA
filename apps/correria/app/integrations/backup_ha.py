"""Onde está o último backup automático do Home Assistant, para o Casa em dia e o casa_manutencao.

A data vem do sensor. O lugar só existe no WebSocket backup/info, que pode mudar sem avisar: sem ele, ou na dúvida, a linha fica só com a
data. «Só em casa» só sai quando nada nega: a cópia está só neste aparelho, nenhum lugar deu erro e as escolhas do backup não têm outro
lugar.

As escolhas (backup/config/info) trazem junto a chave que abre as cópias: daqui só saem os lugares, e nada disso vai para o registro,
para um arquivo ou para a tela. O nome que o Home Assistant dá a cada lugar é o da conta (um e-mail): fica o da integração, que ele também diz
(manifest/list). Nenhum nome de serviço mora aqui."""
import re
import threading
import time
from datetime import datetime, timedelta

VALID_SEC = 3600       # a leitura vale uma hora; um backup novo (os sensores mudam) lê de novo na hora
RETRY_SEC = 600      # o Home Assistant não respondeu: a próxima tentativa


def _data(x):
    try:
        d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.astimezone()


def _largest(*dates):
    return max((d for d in dates if d), default=None)


def sensor(states):
    """O sensor da data do último backup automático (o do tamanho começa igual), ou None."""
    return next((s for s in states or [] if str(s.get("entity_id") or "").startswith("sensor.backup_last_successful")
                 and not str(s.get("entity_id")).endswith("_size")), None)


def at_home(place):
    """O disco do próprio Home Assistant (o hassio.local e, sem o Supervisor, o backup.local)."""
    return place in ("hassio.local", "backup.local")


def name(place, names=None):
    """(o artigo, o nome) de um lugar de fora. nomes: {integração: o nome que o Home Assistant dá a ela}; sem ele, o código dela em palavras."""
    domain, _, rest = str(place).partition(".")
    if domain == "hassio":  # uma pasta da rede, com o nome que a pessoa deu
        return "a", "pasta de rede " + rest.replace("_", " ")[:30]
    return "o", (names or {}).get(domain) or domain.replace("_", " ").title()[:30]


def _names(places, names=None):
    return sorted(dict.fromkeys(name(x, names) for x in places), key=lambda n: n[1])


def _merge(parts):
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " e " + parts[-1]


def where(home, outside, names=None):
    """«em casa e no Google Drive», «só em casa», «no Google Drive»."""
    if not outside:
        return "só em casa"
    return _merge((["em casa"] if home else []) + [f"n{a} {n}" for a, n in _names(outside, names)])


def _reason(place, error, known_items, names=None):
    """Por que a cópia não chegou a um lugar, em palavras de casa. erro: o que ele responde agora (a chave da tradução ou a frase em
    inglês), ou ""; conhecidos: os lugares que o Home Assistant tem agora, ou None sem saber."""
    a, n = name(place, names)
    subject_name = f"{a.upper()} {n}"
    if re.search(r"auth|credential|token|login|expired", error, re.I):
        return f"{subject_name} pede para entrar de novo"
    if re.search(r"space|quota|storage.*full|insufficient", error, re.I):
        return f"Falta espaço n{a} {n}"
    if re.search(r"time|unreach|connect|network|resolve", error, re.I):
        return f"{subject_name} não respondeu"
    if known_items is not None and place not in known_items:
        return f"{subject_name} está desconectad{a}"
    return f"O envio para {a} {n} falhou"


def summary(info, chosen=None, known_items=None, names=None):
    """O que o backup/info diz do último backup automático: {quando, casa, fora, falhou, duvida, tentou, nomes?}, ou None quando a resposta não tem o formato
    esperado. escolhidos e conhecidos leem as escolhas e os lugares de agora, e nomes(integrações), o nome de cada uma, só quando precisa."""
    if not isinstance(info, dict) or not isinstance(info.get("backups"), list) or "last_completed_automatic_backup" not in info:
        return None
    dele = [(d, b) for b in info["backups"] if isinstance(b, dict) and b.get("with_automatic_settings") is True and (d := _data(b.get("date")))]
    done, did_try = _data(info.get("last_completed_automatic_backup")), _data(info.get("last_attempted_automatic_backup"))
    if not dele:
        return {"quando": done, "casa": False, "fora": [], "falhou": [], "duvida": True, "tentou": None}
    when, b = max(dele, key=lambda x: x[0])
    places = [str(x) for x in (b.get("agents") or {})]
    outside = [x for x in places if not at_home(x)]
    errors = info.get("agent_errors") if isinstance(info.get("agent_errors"), dict) else {}
    keys = info.get("agent_error_translations") if isinstance(info.get("agent_error_translations"), dict) else {}
    ids = [str(x) for x in b.get("failed_agent_ids") or [] if not at_home(x) and str(x) not in outside]
    has = known_items() if ids and known_items else None
    chamam = names(sorted({x.partition(".")[0] for x in [*outside, *ids]} - {"hassio"})) if names and (outside or ids) else {}
    failed = [{"lugar": name(x, chamam), "motivo": _reason(x, f"{(keys.get(x) or {}).get('translation_key') or ''} {errors.get(x) or ''}".strip(), has, chamam)} for x in ids]
    doubt = False
    if not outside and not failed:
        # só este aparelho: o lugar de fora que não respondeu agora (ou que saiu do ar) pode ter a cópia
        item_list = None if any(not at_home(x) for x in errors) or not places else chosen() if chosen else None
        doubt = item_list is None or any(not at_home(x) for x in item_list)
    # um backup que nem chegou a existir: o Home Assistant tentou depois do último e não está fazendo um agora
    stopped = str(info.get("state") or "idle") == "idle"
    after = did_try if stopped and did_try and did_try > _largest(when, done) + timedelta(minutes=10) else None
    return {"quando": when, "casa": any(at_home(x) for x in places), "fora": outside, "falhou": failed, "duvida": doubt, "tentou": after, **({"nomes": chamam} if chamam else {})}


def day(when, now=None):
    d = max(0, ((now or datetime.now(when.tzinfo)) - when).days)
    return "hoje" if d == 0 else "ontem" if d == 1 else f"há {d} dias"


def row(states, read_data=None, now=None):
    """O último backup automático, para as duas telas: {dia, dias, onde, motivos, tom, tipo}, com dia None quando ainda não
    houve um; None sem nada para dizer. lido: o resumo do canal, ou None (fica só a data, a do sensor)."""
    s = sensor(states)
    of_sensor = _data(s.get("state")) if s else None
    read_data = read_data if isinstance(read_data, dict) else {}
    when = _largest(of_sensor, read_data.get("quando"))
    if not when:
        return {"dia": None, "dias": None, "onde": "", "motivos": [], "tom": "", "tipo": ""} if s or read_data else None
    now = now or datetime.now(when.tzinfo)
    r = {"dia": day(when, now), "dias": max(0, (now - when).days), "onde": "", "motivos": [], "tom": "", "tipo": ""}
    # a leitura é de um backup mais velho que o do sensor: espera a próxima
    if not read_data.get("quando") or of_sensor and of_sensor > read_data["quando"] + timedelta(hours=6):
        return r
    if not read_data["duvida"]:
        r["onde"] = where(read_data["casa"], read_data["fora"], read_data.get("nomes"))
        r["tipo"] = "" if read_data["fora"] else "casa"
    r["motivos"] = [f["motivo"] for f in read_data["falhou"]]
    if read_data["falhou"]:
        r["tipo"] = "envio"
        r["falhou"] = _merge([f"{a} {n}" for a, n in dict.fromkeys(f["lugar"] for f in read_data["falhou"])])
    if read_data["tentou"]:
        d = day(read_data["tentou"], now)
        r["motivos"].append(f"O de {d} falhou" if d in ("hoje", "ontem") else "A última tentativa falhou")
    r["tom"] = "atrasado" if r["tipo"] or read_data["tentou"] else "hoje" if r["onde"] else ""
    return r


def _places(r, inside):
    """Só os ids dos lugares da resposta das escolhas: a chave que abre as cópias vem junto, e não passa daqui."""
    try:
        ids = [x["agent_id"] for x in r["agents"]] if inside == "agents" else r["config"]["create_backup"]["agent_ids"]
    except (KeyError, TypeError):
        return None
    return [str(x) for x in ids] if isinstance(ids, list) else None


class Backup:
    """A leitura, guardada: comando(cmd) fala com o Home Assistant. Ele pergunta a cada lugar de fora na hora, e demora: a
    tela não espera, e a linha ganha o lugar na próxima volta."""

    def __init__(self, command, log=print, clock=time.monotonic):
        self.command, self.log, self.clock = command, log, clock
        self.t, self.v, self.signal, self.is_valid = 0.0, None, None, 0
        self.lock, self.silenced, self.thread = threading.Lock(), False, None

    def _try(self, cmd, inside):
        try:
            return _places(self.command({"type": cmd}), inside)
        except Exception as e:  # noqa: BLE001 (sem a resposta, a linha não diz o lugar)
            self.log(f"Backup do Home Assistant: {type(e).__name__} ao ver os lugares")
            return None

    def _names(self, integrations):
        """{integração: o nome dela}, como o Home Assistant a chama."""
        try:
            item_list = self.command({"type": "manifest/list", "integrations": integrations})
            return {str(x["domain"]): " ".join(str(x["name"]).split())[:40] for x in item_list or [] if isinstance(x, dict) and x.get("domain") in integrations and x.get("name")}
        except Exception as e:  # noqa: BLE001 (sem o nome, vale o código dela)
            self.log(f"Backup do Home Assistant: {type(e).__name__} ao ver o nome dos lugares")
            return {}

    def read(self, signal):
        try:
            v = summary(self.command({"type": "backup/info"}), lambda: self._try("backup/config/info", "config"),
                       lambda: self._try("backup/agents/info", "agents"), self._names)
            error = "" if v else "a resposta mudou de formato"
        except Exception as e:  # noqa: BLE001 (o Home Assistant fora do ar, sem o backup, ou outra versão)
            v, error = None, str(e) or type(e).__name__
        if error and not self.silenced:  # uma vez só por parada
            self.log("Backup do Home Assistant: não consegui ver onde ele está:", error)
        self.silenced = bool(error)
        self.v, self.t, self.signal, self.is_valid = v, self.clock(), signal, VALID_SEC if v else RETRY_SEC

    def view(self, states, wait=0):
        """O resumo guardado, ou None. esperar: até quantos segundos a pergunta de uma IA espera pela leitura."""
        signal = tuple(sorted(f"{s.get('entity_id')}={s.get('state')}" for s in states or [] if re.match(r"(sensor|event)\.backup_", str(s.get("entity_id") or ""))))
        if self.is_valid and self.signal == signal and self.clock() - self.t < self.is_valid:
            return self.v
        with self.lock:
            if not self.thread or not self.thread.is_alive():
                self.thread = threading.Thread(target=self.read, args=(signal,), daemon=True)
                self.thread.start()
            thread = self.thread
        if wait:
            thread.join(wait)
        return self.v
