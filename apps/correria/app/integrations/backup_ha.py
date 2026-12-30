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

VALE_SEG = 3600       # a leitura vale uma hora; um backup novo (os sensores mudam) lê de novo na hora
TENTAR_SEG = 600      # o Home Assistant não respondeu: a próxima tentativa


def _data(x):
    try:
        d = datetime.fromisoformat(str(x).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.astimezone()


def _maior(*datas):
    return max((d for d in datas if d), default=None)


def sensor(estados):
    """O sensor da data do último backup automático (o do tamanho começa igual), ou None."""
    return next((s for s in estados or [] if str(s.get("entity_id") or "").startswith("sensor.backup_last_successful")
                 and not str(s.get("entity_id")).endswith("_size")), None)


def em_casa(lugar):
    """O disco do próprio Home Assistant (o hassio.local e, sem o Supervisor, o backup.local)."""
    return lugar in ("hassio.local", "backup.local")


def nome(lugar, nomes=None):
    """(o artigo, o nome) de um lugar de fora. nomes: {integração: o nome que o Home Assistant dá a ela}; sem ele, o código dela em palavras."""
    dominio, _, resto = str(lugar).partition(".")
    if dominio == "hassio":  # uma pasta da rede, com o nome que a pessoa deu
        return "a", "pasta de rede " + resto.replace("_", " ")[:30]
    return "o", (nomes or {}).get(dominio) or dominio.replace("_", " ").title()[:30]


def _nomes(lugares, nomes=None):
    return sorted(dict.fromkeys(nome(x, nomes) for x in lugares), key=lambda n: n[1])


def _junta(partes):
    return partes[0] if len(partes) == 1 else ", ".join(partes[:-1]) + " e " + partes[-1]


def onde(casa, fora, nomes=None):
    """«em casa e no Google Drive», «só em casa», «no Google Drive»."""
    if not fora:
        return "só em casa"
    return _junta((["em casa"] if casa else []) + [f"n{a} {n}" for a, n in _nomes(fora, nomes)])


def _motivo(lugar, erro, conhecidos, nomes=None):
    """Por que a cópia não chegou a um lugar, em palavras de casa. erro: o que ele responde agora (a chave da tradução ou a frase em
    inglês), ou ""; conhecidos: os lugares que o Home Assistant tem agora, ou None sem saber."""
    a, n = nome(lugar, nomes)
    sujeito = f"{a.upper()} {n}"
    if re.search(r"auth|credential|token|login|expired", erro, re.I):
        return f"{sujeito} pede para entrar de novo"
    if re.search(r"space|quota|storage.*full|insufficient", erro, re.I):
        return f"Falta espaço n{a} {n}"
    if re.search(r"time|unreach|connect|network|resolve", erro, re.I):
        return f"{sujeito} não respondeu"
    if conhecidos is not None and lugar not in conhecidos:
        return f"{sujeito} está desconectad{a}"
    return f"O envio para {a} {n} falhou"


def resumo(info, escolhidos=None, conhecidos=None, nomes=None):
    """O que o backup/info diz do último backup automático: {quando, casa, fora, falhou, duvida, tentou, nomes?}, ou None quando a resposta não tem o formato
    esperado. escolhidos e conhecidos leem as escolhas e os lugares de agora, e nomes(integrações), o nome de cada uma, só quando precisa."""
    if not isinstance(info, dict) or not isinstance(info.get("backups"), list) or "last_completed_automatic_backup" not in info:
        return None
    dele = [(d, b) for b in info["backups"] if isinstance(b, dict) and b.get("with_automatic_settings") is True and (d := _data(b.get("date")))]
    feito, tentou = _data(info.get("last_completed_automatic_backup")), _data(info.get("last_attempted_automatic_backup"))
    if not dele:
        return {"quando": feito, "casa": False, "fora": [], "falhou": [], "duvida": True, "tentou": None}
    quando, b = max(dele, key=lambda x: x[0])
    lugares = [str(x) for x in (b.get("agents") or {})]
    fora = [x for x in lugares if not em_casa(x)]
    erros = info.get("agent_errors") if isinstance(info.get("agent_errors"), dict) else {}
    chaves = info.get("agent_error_translations") if isinstance(info.get("agent_error_translations"), dict) else {}
    ids = [str(x) for x in b.get("failed_agent_ids") or [] if not em_casa(x) and str(x) not in fora]
    tem = conhecidos() if ids and conhecidos else None
    chamam = nomes(sorted({x.partition(".")[0] for x in [*fora, *ids]} - {"hassio"})) if nomes and (fora or ids) else {}
    falhou = [{"lugar": nome(x, chamam), "motivo": _motivo(x, f"{(chaves.get(x) or {}).get('translation_key') or ''} {erros.get(x) or ''}".strip(), tem, chamam)} for x in ids]
    duvida = False
    if not fora and not falhou:
        # só este aparelho: o lugar de fora que não respondeu agora (ou que saiu do ar) pode ter a cópia
        lista = None if any(not em_casa(x) for x in erros) or not lugares else escolhidos() if escolhidos else None
        duvida = lista is None or any(not em_casa(x) for x in lista)
    # um backup que nem chegou a existir: o Home Assistant tentou depois do último e não está fazendo um agora
    parado = str(info.get("state") or "idle") == "idle"
    depois = tentou if parado and tentou and tentou > _maior(quando, feito) + timedelta(minutes=10) else None
    return {"quando": quando, "casa": any(em_casa(x) for x in lugares), "fora": fora, "falhou": falhou, "duvida": duvida, "tentou": depois, **({"nomes": chamam} if chamam else {})}


def dia(quando, agora=None):
    d = max(0, ((agora or datetime.now(quando.tzinfo)) - quando).days)
    return "hoje" if d == 0 else "ontem" if d == 1 else f"há {d} dias"


def linha(estados, lido=None, agora=None):
    """O último backup automático, para as duas telas: {dia, dias, onde, motivos, tom, tipo}, com dia None quando ainda não
    houve um; None sem nada para dizer. lido: o resumo do canal, ou None (fica só a data, a do sensor)."""
    s = sensor(estados)
    do_sensor = _data(s.get("state")) if s else None
    lido = lido if isinstance(lido, dict) else {}
    quando = _maior(do_sensor, lido.get("quando"))
    if not quando:
        return {"dia": None, "dias": None, "onde": "", "motivos": [], "tom": "", "tipo": ""} if s or lido else None
    agora = agora or datetime.now(quando.tzinfo)
    r = {"dia": dia(quando, agora), "dias": max(0, (agora - quando).days), "onde": "", "motivos": [], "tom": "", "tipo": ""}
    # a leitura é de um backup mais velho que o do sensor: espera a próxima
    if not lido.get("quando") or do_sensor and do_sensor > lido["quando"] + timedelta(hours=6):
        return r
    if not lido["duvida"]:
        r["onde"] = onde(lido["casa"], lido["fora"], lido.get("nomes"))
        r["tipo"] = "" if lido["fora"] else "casa"
    r["motivos"] = [f["motivo"] for f in lido["falhou"]]
    if lido["falhou"]:
        r["tipo"] = "envio"
        r["falhou"] = _junta([f"{a} {n}" for a, n in dict.fromkeys(f["lugar"] for f in lido["falhou"])])
    if lido["tentou"]:
        d = dia(lido["tentou"], agora)
        r["motivos"].append(f"O de {d} falhou" if d in ("hoje", "ontem") else "A última tentativa falhou")
    r["tom"] = "atrasado" if r["tipo"] or lido["tentou"] else "hoje" if r["onde"] else ""
    return r


def _lugares(r, dentro):
    """Só os ids dos lugares da resposta das escolhas: a chave que abre as cópias vem junto, e não passa daqui."""
    try:
        ids = [x["agent_id"] for x in r["agents"]] if dentro == "agents" else r["config"]["create_backup"]["agent_ids"]
    except (KeyError, TypeError):
        return None
    return [str(x) for x in ids] if isinstance(ids, list) else None


class Backup:
    """A leitura, guardada: comando(cmd) fala com o Home Assistant. Ele pergunta a cada lugar de fora na hora, e demora: a
    tela não espera, e a linha ganha o lugar na próxima volta."""

    def __init__(self, comando, log=print, relogio=time.monotonic):
        self.comando, self.log, self.relogio = comando, log, relogio
        self.t, self.v, self.sinal, self.vale = 0.0, None, None, 0
        self.trava, self.calado, self.fio = threading.Lock(), False, None

    def _tentar(self, cmd, dentro):
        try:
            return _lugares(self.comando({"type": cmd}), dentro)
        except Exception as e:  # noqa: BLE001 (sem a resposta, a linha não diz o lugar)
            self.log(f"Backup do Home Assistant: {type(e).__name__} ao ver os lugares")
            return None

    def _nomes(self, integracoes):
        """{integração: o nome dela}, como o Home Assistant a chama."""
        try:
            lista = self.comando({"type": "manifest/list", "integrations": integracoes})
            return {str(x["domain"]): " ".join(str(x["name"]).split())[:40] for x in lista or [] if isinstance(x, dict) and x.get("domain") in integracoes and x.get("name")}
        except Exception as e:  # noqa: BLE001 (sem o nome, vale o código dela)
            self.log(f"Backup do Home Assistant: {type(e).__name__} ao ver o nome dos lugares")
            return {}

    def ler(self, sinal):
        try:
            v = resumo(self.comando({"type": "backup/info"}), lambda: self._tentar("backup/config/info", "config"),
                       lambda: self._tentar("backup/agents/info", "agents"), self._nomes)
            erro = "" if v else "a resposta mudou de formato"
        except Exception as e:  # noqa: BLE001 (o Home Assistant fora do ar, sem o backup, ou outra versão)
            v, erro = None, str(e) or type(e).__name__
        if erro and not self.calado:  # uma vez só por parada
            self.log("Backup do Home Assistant: não consegui ver onde ele está:", erro)
        self.calado = bool(erro)
        self.v, self.t, self.sinal, self.vale = v, self.relogio(), sinal, VALE_SEG if v else TENTAR_SEG

    def ver(self, estados, esperar=0):
        """O resumo guardado, ou None. esperar: até quantos segundos a pergunta de uma IA espera pela leitura."""
        sinal = tuple(sorted(f"{s.get('entity_id')}={s.get('state')}" for s in estados or [] if re.match(r"(sensor|event)\.backup_", str(s.get("entity_id") or ""))))
        if self.vale and self.sinal == sinal and self.relogio() - self.t < self.vale:
            return self.v
        with self.trava:
            if not self.fio or not self.fio.is_alive():
                self.fio = threading.Thread(target=self.ler, args=(sinal,), daemon=True)
                self.fio.start()
            fio = self.fio
        if esperar:
            fio.join(esperar)
        return self.v
