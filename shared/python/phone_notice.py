"""Os avisos no celular: o app olha para a pessoa, nunca para um aparelho escolhido nele. Os celulares de uma pessoa são os apps do Home
Assistant (no celular ou no relógio) entre os rastreadores dela; o serviço de aviso de cada um (notify.mobile_app_*) tem o nome do
aparelho, não o do rastreador (device_tracker.meu_celular pode ser notify.mobile_app_celular_da_ana). Cada app tem o phone_notices.py dele, com o nome,
o ícone e os textos. A mesma regra do phones.js dos apps em Node."""
import os
import re
import socket
import time
import unicodedata

PERSON_RE = re.compile(r"^person\.[a-z0-9_]+$")
PHONE_RE = re.compile(r"^mobile_app_[a-z0-9_]+$")
CACHE_S = 60


def slug(s):
    """Como o Home Assistant nomeia as coisas: "Relógio Davi" -> "relogio_davi"."""
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def devices(entities, device_list):
    """O aparelho de cada rastreador, pelos registros: {entity_id: {"nome", "app"} ou None}. app: é um aparelho com
    o app Home Assistant. Sem os registros (None), devolve None."""
    if not isinstance(entities, dict) or not isinstance(entities.get("entities"), list) or not isinstance(device_list, list):
        return None
    by_id = {x.get("id"): x for x in device_list if isinstance(x, dict)}
    out = {}
    for e in entities["entities"]:
        ei = str((e or {}).get("ei") or "")
        if not ei.startswith("device_tracker."):
            continue
        dv = by_id.get(e.get("di")) if e.get("di") else None
        out[ei] = {"nome": dv.get("name") or "", "app": any(isinstance(i, list) and i[:1] == ["mobile_app"] for i in dv.get("identifiers") or [])} if dv else None
    return out


def phones(trackers, service_list, devices_=None):
    """Os serviços de aviso (mobile_app_*, os que existem em notify) destes rastreadores: pelo nome do aparelho do app
    Home Assistant; um rastreador de outro tipo (o roteador, uma câmera) não é celular. Sem os aparelhos, ou um
    rastreador fora deles, pelo id do rastreador (device_tracker.celular_da_ana -> mobile_app_celular_da_ana)."""
    out = []
    for t in trackers if isinstance(trackers, list) else []:
        t = str(t)
        by_the_id = "mobile_app_" + re.sub(r"^device_tracker\.", "", t)
        cands = [by_the_id]
        # O site do CorrerIA põe os navegadores dele entre os rastreadores, e o Home Assistant não os conhece
        if devices_ is not None and t in devices_ and not t.startswith("device_tracker.site_"):
            a = devices_[t]
            cands = ["mobile_app_" + slug(a["nome"]), by_the_id] if a and a["app"] else []
        target = next((c for c in cands if c in service_list), None)
        if target and target not in out:
            out.append(target)
    return out


def rows(items, n=5):
    """Os itens do aviso, um por linha (até n), e quantos ficaram de fora."""
    return "\n".join([f"• {x}" for x in items[:n]] + ([f"e mais {len(items) - n}"] if len(items) > n else []))


def item_list(items, one, several, n=5):
    """{title, message} de um aviso com uma linha por item; varios leva o {n}."""
    return {"title": one if len(items) == 1 else several.format(n=len(items)), "message": rows(items, n)}


def app_address(slug_app, variable, host=None):
    """O endereço do app no Home Assistant, para o toque no aviso abrir o app e para o Atalho no celular: /app/<slug>, pelo nome do
    contêiner, que troca os _ por - (a1b2c3d4-gerencia -> /app/a1b2c3d4_gerencia). Fora do Home Assistant, None. A variável de
    ambiente troca o nome do contêiner nos testes."""
    host = host if host is not None else (os.environ.get(variable) or socket.gethostname())
    return "/app/" + host.replace("-", "_") if re.fullmatch("[a-z0-9]+-" + slug_app, host or "") else None


def app_title(app, title):
    """O título do aviso com o nome do app na frente (uma vez só)."""
    t = str(title or "").strip()
    return t if t.startswith(app + " · ") else f"{app} · {t}" if t else app


def body(app, icon_name, title, message, tag, url=None, group="", channel=""):
    """O que vai para notify.mobile_app_*: o título com o nome do app (no celular, todos chegam como Home Assistant), o ícone dele e a
    tela que o toque abre. grupo e canal separam os avisos no Android."""
    return {"title": app_title(app, title), "message": message,
            "data": {"tag": tag, "group": group, "channel": channel, "notification_icon": icon_name, **({"url": url, "clickAction": url} if url else {})}}


def of_states(states, ha_services, devices_):
    """[{"id": "person.ana", "nome", "user_id", "celulares": [...]}], pelo nome. estados: /states; ha_services: /services; devices_: o aparelho de
    cada rastreador (aparelhos), None sem os registros."""
    service_list = {k for dom in ha_services or [] if isinstance(dom, dict) and dom.get("domain") == "notify" for k in dom.get("services") or {} if PHONE_RE.match(k)}
    out = []
    for st in states if isinstance(states, list) else []:
        ei = str((st or {}).get("entity_id") or "")
        if PERSON_RE.match(ei):
            a = st.get("attributes") or {}
            out.append({"id": ei, "nome": str(a.get("friendly_name") or ei[7:]), "user_id": str(a.get("user_id") or ""),
                        "celulares": phones(a.get("device_trackers"), service_list, devices_)})
    return sorted(out, key=lambda p: slug(p["nome"]))


class Notices:
    """As pessoas da casa e os celulares delas, e o envio do aviso. rest(metodo, caminho, corpo) fala com a API REST do Home Assistant;
    ws(comando) faz uma pergunta à API WebSocket (os registros de entidades e aparelhos); simulado (fora dele): as pessoas de exemplo, e
    o aviso fica em enviados, sem sair."""
    APP = ICON_DEFAULT = SLUG = VARIABLE = GROUP = CHANNEL = ""  # cada app põe os dele

    def __init__(self, rest, ws, log, mocked=None):
        self.rest, self.ws, self.log, self.mocked = rest, ws, log, mocked
        self.cache = None  # (quando, pessoas)
        self.sent = []  # os do simulado: [(celular, título, mensagem, dados)]

    def people_list(self, force=False):
        if self.mocked:
            return [dict(p) for p in self.mocked]
        if not force and self.cache and time.time() - self.cache[0] < CACHE_S:
            return self.cache[1]
        states, service_list, ap = self.rest("GET", "/states"), self.rest("GET", "/services"), None
        try:
            ap = devices(self.ws({"type": "config/entity_registry/list_for_display"}), self.ws({"type": "config/device_registry/list"}))
        except Exception as e:  # noqa: BLE001  (sem os registros: pelo id do rastreador)
            self.log(f"Avisos: sem os registros do Home Assistant: {e}")
        self.cache = (time.time(), of_states(states, service_list, ap))
        return self.cache[1]

    def submit(self, targets, text, tag, *, group="", channel="", full_path=""):
        """Manda o aviso ({title, message}) para estes celulares; devolve quantos o Home Assistant aceitou. caminho: a tela que o toque
        abre (/mais/lojas), que a tela recebe do Home Assistant."""
        url, channel = app_address(self.SLUG, self.VARIABLE), channel or self.CHANNEL
        c = body(self.APP, self.ICON_DEFAULT, text["title"], text["message"], tag, url and url + full_path, group or self.GROUP, channel)
        n = 0
        for target in targets:
            try:
                if self.mocked:
                    self.sent.append((target, c["title"], c["message"], c["data"]))
                else:
                    self.rest("POST", f"/services/notify/{target}", c)
                n += 1
                self.log(f"Aviso ({channel}) para {target}")
            except Exception as e:  # noqa: BLE001 (um celular que falha não para os outros)
                self.log(f"Aviso ({channel}) para {target}: {e}")
        return n
