"""Avisos no celular: o app olha para a pessoa, nunca para um aparelho escolhido nele. Os celulares de uma pessoa são os apps do Home
Assistant (no celular ou no relógio) entre os rastreadores dela (Configurações › Pessoas); o serviço de aviso de cada um
(notify.mobile_app_*) tem o nome do aparelho, não o do rastreador (device_tracker.meu_celular pode ser notify.mobile_app_celular_do_davi).
Cada app tem o avisos.py dele, com o nome, o ícone e os textos. A mesma regra do phones.js dos apps em Node. Só biblioteca padrão."""
import os
import re
import socket
import time
import unicodedata

PESSOA_RE = re.compile(r"^person\.[a-z0-9_]+$")
CELULAR_RE = re.compile(r"^mobile_app_[a-z0-9_]+$")
CACHE_S = 60


def slug(s):
    """Como o Home Assistant nomeia as coisas: "Relógio Davi" -> "relogio_davi"."""
    s = unicodedata.normalize("NFD", str(s or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def aparelhos(entidades, dispositivos):
    """O aparelho de cada rastreador, pelos registros: {entity_id: {"nome", "app"} ou None}. app: é um aparelho com
    o app Home Assistant. Sem os registros (None), devolve None."""
    if not isinstance(entidades, dict) or not isinstance(entidades.get("entities"), list) or not isinstance(dispositivos, list):
        return None
    por_id = {x.get("id"): x for x in dispositivos if isinstance(x, dict)}
    out = {}
    for e in entidades["entities"]:
        ei = str((e or {}).get("ei") or "")
        if not ei.startswith("device_tracker."):
            continue
        dv = por_id.get(e.get("di")) if e.get("di") else None
        out[ei] = {"nome": dv.get("name") or "", "app": any(isinstance(i, list) and i[:1] == ["mobile_app"] for i in dv.get("identifiers") or [])} if dv else None
    return out


def celulares(rastreadores, servicos, aparelhos_=None):
    """Os serviços de aviso (mobile_app_*, os que existem em notify) destes rastreadores: pelo nome do aparelho do app
    Home Assistant; um rastreador de outro tipo (o roteador, uma câmera) não é celular. Sem os aparelhos, ou um
    rastreador fora deles, pelo id do rastreador (device_tracker.celular_da_ana -> mobile_app_celular_da_ana)."""
    out = []
    for t in rastreadores if isinstance(rastreadores, list) else []:
        t = str(t)
        pelo_id = "mobile_app_" + re.sub(r"^device_tracker\.", "", t)
        cands = [pelo_id]
        # O site próprio põe os navegadores dele entre os rastreadores, e o Home Assistant não os conhece
        if aparelhos_ is not None and t in aparelhos_ and not t.startswith("device_tracker.site_"):
            a = aparelhos_[t]
            cands = ["mobile_app_" + slug(a["nome"]), pelo_id] if a and a["app"] else []
        alvo = next((c for c in cands if c in servicos), None)
        if alvo and alvo not in out:
            out.append(alvo)
    return out


def linhas(itens, n=5):
    """Os itens do aviso, um por linha (até n), e quantos ficaram de fora."""
    return "\n".join([f"• {x}" for x in itens[:n]] + ([f"e mais {len(itens) - n}"] if len(itens) > n else []))


def lista(itens, um, varios, n=5):
    """{title, message} de um aviso com uma linha por item; varios leva o {n}."""
    return {"title": um if len(itens) == 1 else varios.format(n=len(itens)), "message": linhas(itens, n)}


def endereco_app(slug_app, variavel, host=None):
    """O endereço do app no Home Assistant, para o toque no aviso abrir o app e para o Atalho no celular: /app/<slug>, pelo nome do
    contêiner, que troca os _ por - (a1b2c3d4-gerencia -> /app/a1b2c3d4_gerencia). Fora do Home Assistant, None. A variável de
    ambiente troca o nome do contêiner nos testes."""
    host = host if host is not None else (os.environ.get(variavel) or socket.gethostname())
    return "/app/" + host.replace("-", "_") if re.fullmatch("[a-z0-9]+-" + slug_app, host or "") else None


def titulo_do_app(app, titulo):
    """O título do aviso com o nome do app na frente (uma vez só)."""
    t = str(titulo or "").strip()
    return t if t.startswith(app + " · ") else f"{app} · {t}" if t else app


def corpo(app, icone, titulo, mensagem, tag, url=None, grupo="", canal=""):
    """O que vai para notify.mobile_app_*: o título com o nome do app (no celular, todos chegam como Home Assistant), o ícone dele e a
    tela que o toque abre. grupo e canal separam os avisos no Android."""
    return {"title": titulo_do_app(app, titulo), "message": mensagem,
            "data": {"tag": tag, "group": grupo, "channel": canal, "notification_icon": icone, **({"url": url, "clickAction": url} if url else {})}}


def dos_estados(estados, servicos_ha, aparelhos_):
    """[{"id": "person.ana", "nome", "user_id", "celulares": [...]}], pelo nome. estados: /states; servicos_ha: /services; aparelhos_: o aparelho de
    cada rastreador (aparelhos), None sem os registros."""
    servicos = {k for dom in servicos_ha or [] if isinstance(dom, dict) and dom.get("domain") == "notify" for k in dom.get("services") or {} if CELULAR_RE.match(k)}
    out = []
    for st in estados if isinstance(estados, list) else []:
        ei = str((st or {}).get("entity_id") or "")
        if PESSOA_RE.match(ei):
            a = st.get("attributes") or {}
            out.append({"id": ei, "nome": str(a.get("friendly_name") or ei[7:]), "user_id": str(a.get("user_id") or ""),
                        "celulares": celulares(a.get("device_trackers"), servicos, aparelhos_)})
    return sorted(out, key=lambda p: slug(p["nome"]))


class Avisos:
    """As pessoas da casa e os celulares delas, e o envio do aviso. rest(metodo, caminho, corpo) fala com a API REST do Home Assistant;
    ws(comando) faz uma pergunta à API WebSocket (os registros de entidades e aparelhos); simulado (fora dele): as pessoas de exemplo, e
    o aviso fica em enviados, sem sair."""
    APP = ICONE = SLUG = VARIAVEL = GRUPO = CANAL = ""  # cada app põe os dele

    def __init__(self, rest, ws, log, simulado=None):
        self.rest, self.ws, self.log, self.simulado = rest, ws, log, simulado
        self.cache = None  # (quando, pessoas)
        self.enviados = []  # os do simulado: [(celular, título, mensagem, dados)]

    def pessoas(self, forcar=False):
        if self.simulado:
            return [dict(p) for p in self.simulado]
        if not forcar and self.cache and time.time() - self.cache[0] < CACHE_S:
            return self.cache[1]
        estados, servicos, ap = self.rest("GET", "/states"), self.rest("GET", "/services"), None
        try:
            ap = aparelhos(self.ws({"type": "config/entity_registry/list_for_display"}), self.ws({"type": "config/device_registry/list"}))
        except Exception as e:  # noqa: BLE001  (sem os registros: pelo id do rastreador)
            self.log(f"Avisos: sem os registros do Home Assistant: {e}")
        self.cache = (time.time(), dos_estados(estados, servicos, ap))
        return self.cache[1]

    def enviar(self, alvos, texto, tag, grupo="", canal="", caminho=""):
        """Manda o aviso ({title, message}) para estes celulares; devolve quantos o Home Assistant aceitou. caminho: a tela que o toque
        abre (/mais/lojas), que a tela recebe do Home Assistant."""
        url, canal = endereco_app(self.SLUG, self.VARIAVEL), canal or self.CANAL
        c = corpo(self.APP, self.ICONE, texto["title"], texto["message"], tag, url and url + caminho, grupo or self.GRUPO, canal)
        n = 0
        for alvo in alvos:
            try:
                if self.simulado:
                    self.enviados.append((alvo, c["title"], c["message"], c["data"]))
                else:
                    self.rest("POST", f"/services/notify/{alvo}", c)
                n += 1
                self.log(f"Aviso ({canal}) para {alvo}")
            except Exception as e:  # noqa: BLE001 (um celular que falha não para os outros)
                self.log(f"Aviso ({canal}) para {alvo}: {e}")
        return n
