"""A casa do Home Assistant como mais um app do CorrerIA ("casa"). Para mudar algo, o pedido vai, do jeito que a pessoa falou, para o Assist
(conversation.home_assistant), que só mexe no que está exposto a ele. Para saber como algo está, os estados vêm de /api/states, sem mexer
em nada. Liga e desliga em Configurações › Integrações › Casa (ligada de início)."""
import math
import re
import unicodedata
import urllib.parse
from datetime import datetime, timedelta, time as hora_do_dia

from integrations import air_quality
from integrations import ha_alerts
from integrations import backup_ha
from services import number_options
from shared.dates import moment_or_none
from shared.text import fold_keep_spaces

ID = "casa"
APP = {"app": ID, "nome": "Casa", "assunto": "o Home Assistant: luzes, tomadas, cortinas, ar, cenas e o que mais estiver exposto ao Assist",
       "ferramentas": "/interno", "rota": None, "anexos": [], "versao": ""}
INSTRUCTIONS = ("para mudar algo da casa, casa_comando com o pedido em português, como a pessoa falou (\"liga a luz da "
              "entrada\"); para saber como algo está, casa_estado com o nome (\"luz da sala\", \"temperatura\") ou com o tipo "
              "(energia, temperatura, luzes, seguranca, baterias, sem_resposta). Você só vê e só muda o que está exposto ao Assist "
              "do Home Assistant (a previsão do tempo, as atualizações e o backup valem para a casa toda). Ligar, desligar e "
              "ajustar é feito na hora; abrir ou destrancar uma porta, o portão ou a garagem e mexer no alarme esperam o sim da pessoa.")
# O que abre a casa espera o «sim», também pelo Assist; ligar e desligar continua na hora. O pedido é comparado sem acento nem maiúscula.
# Sempre: destrancar, destravar, desarmar, o alarme, a fechadura, o cofre, a sirene e as câmeras. Abrir: sim, menos só uma cortina ou
# persiana. Ligar, apertar, acionar, levantar ou soltar o portão, a porta ou a garagem (ou o relé e o motor deles): sim. "liga a luz da
# garagem" não: a garagem ali é onde fica a luz. Também as palavras em inglês que uma IA de fora pode mandar.
ALWAYS = re.compile(r"\b(destranc\w*|destranqu\w*|destrav\w*|desarm\w*|desbloque\w*|alarm\w*|fechadur\w*|cadead\w*|cofres?|sirenes?|cameras?|unlock\w*|disarm\w*)\b")
OPEN = re.compile(r"\b(?:abr\w*|open\w*)")
CURTAIN = re.compile(r"\b(cortinas?|persianas?|toldos?|venezianas?|blackout)\b")
PORT = re.compile(r"\b(portao|portoes|garage\w*|portas?|janelas?|portinhol\w*)\b")
DOOR_ENABLE = re.compile(r"\b(?:lig\w*|apert\w*|ativ\w*|acion\w*|puls\w*|press\w*|toc\w*|toqu\w*|dispar\w*|levant\w*|sob[ea]\w*|sub[air]\w*|erg\w*|liber\w*|solt\w*)\s+"
                        r"(?:o |os |a |as |no |na )?(?:(?:botao|interruptor|rele|motor|controle|comando|trinco|trava|tranca|fecho)\s+(?:d[oae]s?\s+)?)?"
                        r"(?:portao|portoes|garage\w*|portas?)\b")
IS_OPEN = re.compile(r"\b(?:deix\w*|mant\w*|poe|ponh\w*|coloc\w*|coloqu\w*|fic\w*|quer\w*)\b.*\babert[oa]s?\b")
# O que a IA lê da casa também é só o que está exposto ao Assist
EXPOSE_NOTE = " A IA só vê o que está exposto ao Assist (Configurações › Assistentes de voz › Expor)."


def needs_yes(request):
    """O pedido abre a casa (uma porta, o portão, a garagem, a fechadura) ou mexe no alarme: espera o sim."""
    # Uma letra invisível no meio de «abre» ou a mesma letra noutro desenho (ａ, ⓐ) não esconde o pedido, e o que vem em letra de outro alfabeto (o
    # «а» russo, igual ao nosso) também espera
    t = fold_keep_spaces(cash_price(unicodedata.normalize("NFKC", str(request or ""))))
    if ALWAYS.search(t) or any(c.isalpha() and "LATIN" not in unicodedata.name(c, "") for c in t):
        return True
    if OPEN.search(t):
        return not (CURTAIN.search(t) and not PORT.search(t))
    return bool(DOOR_ENABLE.search(t) or (IS_OPEN.search(t) and PORT.search(t)))


AGENT = "conversation.home_assistant"
# o que dá para ver pelo casa_estado (sem a localização das pessoas)
DOMAINS = ("light", "switch", "fan", "cover", "climate", "lock", "sensor", "binary_sensor", "media_player", "vacuum", "input_boolean",
            "scene", "script", "alarm_control_panel", "water_heater", "humidifier", "valve", "lawn_mower", "button", "weather")
STATES = {"on": "ligado", "off": "desligado", "open": "aberto", "closed": "fechado", "opening": "abrindo", "closing": "fechando",
           "locked": "trancado", "unlocked": "destrancado", "home": "em casa", "not_home": "fora", "playing": "tocando",
           "paused": "pausado", "idle": "parado", "unavailable": "indisponível", "unknown": "desconhecido", "cleaning": "limpando",
           "docked": "na base", "heat": "aquecendo", "cool": "esfriando", "auto": "automático", "dry": "secando",
           "fan_only": "só ventilação", "heat_cool": "aquecendo e esfriando", "armed_away": "armado (fora)",
           "armed_home": "armado (em casa)", "disarmed": "desarmado", "triggered": "disparado",
           # Os que ainda saíam em inglês
           "armed_night": "armado (noite)", "arming": "armando", "pending": "esperando", "returning": "voltando à base", "error": "com erro",
           "buffering": "carregando", "standby": "em espera", "stopped": "parado", "locking": "trancando", "unlocking": "destrancando",
           "jammed": "emperrado", "above_horizon": "acima do horizonte", "below_horizon": "abaixo do horizonte"}
# Um sensor que só diz sim ou não fala com a palavra do que ele mede: a porta está «fechada», não «desligada»
OF_KIND = {**dict.fromkeys(("door", "window"), ("aberta", "fechada")), **dict.fromkeys(("garage_door", "opening"), ("aberto", "fechado")),
           **dict.fromkeys(("motion", "occupancy", "presence", "smoke", "gas", "carbon_monoxide", "moisture", "vibration", "sound"), ("detectado", "livre")),
           "lock": ("destrancado", "trancado"), "battery": ("fraca", "normal"), "connectivity": ("conectado", "sem conexão"),
           "problem": ("com problema", "sem problema")}
MAX = 40
# o nome de cada tipo, para achar "as luzes" mesmo num abajur
WORDS = {"light": "luz lampada", "switch": "tomada interruptor", "fan": "ventilador", "cover": "cortina persiana portao",
            "climate": "ar condicionado clima", "lock": "fechadura tranca porta", "media_player": "tv som caixa",
            "vacuum": "aspirador robo", "sensor": "sensor", "binary_sensor": "sensor", "scene": "cena", "script": "script rotina",
            "alarm_control_panel": "alarme"}

TOOLS = [
    {"nome": "comando", "titulo": "Mexer na casa",
     "descricao": "Manda um pedido para o Assist do Home Assistant: ligar e desligar luzes e tomadas, abrir e fechar cortinas, "
                  "mudar a temperatura do ar, ligar uma cena ou um script, trancar a porta… Escreva o pedido em português, "
                  "como a pessoa falaria (\"liga a luz da entrada\", \"apaga todas as luzes da sala\"). Só mexe no que está "
                  "exposto ao Assist. Ligar, desligar e ajustar é feito na hora; abrir ou destrancar uma porta, o portão ou a "
                  "garagem e mexer no alarme esperam o sim da pessoa.",
     "entrada": {"type": "object", "properties": {"pedido": {"type": "string", "description": "O pedido, como a pessoa falou."}},
                 "required": ["pedido"], "additionalProperties": False},
     # Direto: o CorrerIA faz assim que a IA chama, sem o sim (ia.na_hora)
     "grava": True, "apaga": False, "direto": True},
    {"nome": "estado", "titulo": "Ver como está a casa",
     "descricao": "Como estão as coisas da casa no Home Assistant (luzes, tomadas, cortinas, ar, sensores de temperatura, "
                  "portas…): o nome, o estado e o id. busca: palavras do nome (\"luz da sala\", \"temperatura\", \"porta\"); "
                  "sem busca, as luzes, tomadas, cortinas e o ar. ligados: true, só o que está ligado, aberto ou destrancado "
                  "(também as portas e janelas com sensor). comodo: só o que está nesse cômodo (a área do Home Assistant com esse "
                  "nome). tipo: energia (o que gasta agora, em watts, do maior para o menor), temperatura (a temperatura e a umidade "
                  "de cada cômodo e o ar), luzes (as acesas, com o brilho e a cor), seguranca (as fechaduras, o alarme e as portas e "
                  "janelas abertas), baterias (as fracas) ou "
                  "sem_resposta (o que o Home Assistant não alcança); cada linha diz o cômodo. Só o que está exposto ao Assist. "
                  "Não mexe em nada.",
     "entrada": {"type": "object", "properties": {"busca": {"type": "string"},
                                                  "ligados": {"type": "boolean", "description": "Só o que está ligado, aberto ou destrancado."},
                                                  "comodo": {"type": "string", "description": "O cômodo (a área do Home Assistant)."},
                                                  "tipo": {"type": "string", "enum": ["energia", "temperatura", "luzes", "seguranca", "baterias", "sem_resposta"],
                                                           "description": "Uma visão pronta da casa."}},
                 "additionalProperties": False},
     "grava": False, "apaga": False},
    # O histórico de um dia, pelo /api/history
    {"nome": "historico", "titulo": "Histórico da casa",
     "descricao": "O que aconteceu num dia com uma coisa da casa, pelo histórico do Home Assistant: quando ligou e desligou (ou abriu "
                  "e fechou) e quanto tempo ficou ligada; num sensor de número, a mínima, a máxima e a média (a temperatura do quarto); "
                  "num medidor de energia, quanto gastou. busca: palavras do nome (\"porta da frente\", \"temperatura do quarto\"). "
                  "tipo energia (sem busca): o consumo de cada medidor de energia no dia, do maior para o menor, com o do dia anterior "
                  "para comparar. dia: hoje (padrão), ontem ou AAAA-MM-DD (até 30 dias atrás). Só o que está exposto ao Assist. "
                  "Não mexe em nada.",
     "entrada": {"type": "object", "properties": {"busca": {"type": "string", "description": "Palavras do nome da coisa."},
                                                  "tipo": {"type": "string", "enum": ["energia"], "description": "O consumo de energia do dia."},
                                                  "dia": {"type": "string", "description": "hoje, ontem ou AAAA-MM-DD."}},
                 "additionalProperties": False},
     "grava": False, "apaga": False},
    # A previsão do tempo, a casa em dia e um recado
    {"nome": "tempo", "titulo": "Previsão do tempo",
     "descricao": "O tempo de agora, a qualidade do ar (se a casa ligou) e a previsão dos próximos dias (a máxima, a mínima e a chuva), pela "
                  "previsão do tempo da casa. Use também em «como está o ar?» e «dá para correr lá fora?». Não mexe em nada.",
     "entrada": {"type": "object", "properties": {"dias": {"type": "integer", "minimum": 1, "maximum": 7, "description": "Quantos dias (padrão 3)."}},
                 "additionalProperties": False},
     "grava": False, "apaga": False},
    {"nome": "manutencao", "titulo": "A casa em dia",
     "descricao": "O que o Home Assistant tem para cuidar: a correção urgente que falta nele, as atualizações pendentes (com a versão), as automações desligadas "
                  "(só as expostas ao Assist), quando foi o último backup e onde ele está. Não mexe em nada: para atualizar, a pessoa usa as "
                  "Configurações do Home Assistant.",
     "entrada": {"type": "object", "properties": {}, "additionalProperties": False},
     "grava": False, "apaga": False},
    {"nome": "avisar", "titulo": "Mandar um recado",
     "descricao": "Manda um recado para o celular de uma pessoa da casa (o aviso do app Home Assistant): para quem (o nome, ou "
                  "«todos») e a mensagem, como a pessoa ditou. Só para pessoas da casa.",
     "entrada": {"type": "object", "properties": {"para": {"type": "string", "description": "O nome da pessoa da casa, ou todos."},
                                                  "mensagem": {"type": "string", "description": "O recado (até 300 letras)."}},
                 "required": ["para", "mensagem"], "additionalProperties": False},
     "grava": True, "apaga": False},
]


class HomeError(Exception):
    """O pedido não deu (o Assist não achou ou o Home Assistant falhou): a mensagem vai para a IA e para a pessoa."""


NO_ANSWER = "O Home Assistant não respondeu. Espere um pouco e tente de novo."  # A mesma nos 8 apps; o técnico, no registro


def cash_price(s):
    """Só o que a pessoa vê: sem as letras invisíveis, as de controle e as que mudam a direção do texto (as categorias C
    do Unicode), e com um espaço de cada vez."""
    return " ".join("".join(c for c in str(s or "") if c.isspace() or unicodedata.category(c)[0] != "C").split())


def state_txt(s):
    st = str(s.get("state", ""))
    a = s.get("attributes") or {}
    txt = STATES.get(st, st)
    unit = a.get("unit_of_measurement")
    if unit and st not in ("unavailable", "unknown"):
        txt = f"{st} {unit}"
    dom = s["entity_id"].split(".")[0]
    if dom == "binary_sensor" and st in ("on", "off") and a.get("device_class") in OF_KIND:
        txt = OF_KIND[a["device_class"]][st == "off"]
    if dom == "weather":
        txt = TIME.get(st, txt)
    if dom == "light" and st == "on" and isinstance(a.get("brightness"), (int, float)):
        txt += f", {round(a['brightness'] / 255 * 100)}%"
    if dom == "climate":
        extra = [f"{a['current_temperature']}° agora" if a.get("current_temperature") is not None else "",
                 f"alvo {a['temperature']}°" if a.get("temperature") is not None else ""]
        txt += "".join(f", {x}" for x in extra if x)
    if dom == "cover" and isinstance(a.get("current_position"), (int, float)):
        txt += f", {a['current_position']}%"
    return txt


# O que conta como ligado ou aberto em cada tipo, e as portas e janelas (os sensores de abrir: o device_class)
IS_ENABLED = {"light": ("on",), "switch": ("on",), "fan": ("on",), "input_boolean": ("on",), "cover": ("open", "opening", "closing"),
          "lock": ("unlocked", "open", "opening"), "media_player": ("on", "playing", "paused", "idle", "buffering"),
          "valve": ("open", "opening"), "humidifier": ("on",), "vacuum": ("cleaning", "returning")}
OPENS = ("door", "window", "garage_door", "opening")
# as áreas do Home Assistant e o que está em cada uma (uma linha por coisa: «id|área»)
AREAS = ("{% for a in areas() %}{% for e in area_entities(a) %}{{ e }}|{{ area_name(a) }}\n{% endfor %}{% endfor %}")


def is_enabled(s):
    """Está ligado, aberto ou destrancado? (o ar: fora do desligado; uma porta ou janela: o sensor dela marcando aberta)"""
    eid, st = str(s.get("entity_id", "")), str(s.get("state", ""))
    dom = eid.split(".")[0]
    if dom == "climate":
        return st not in ("off", "unavailable", "unknown", "")
    if dom == "binary_sensor":
        return st == "on" and (s.get("attributes") or {}).get("device_class") in OPENS
    return st in IS_ENABLED.get(dom, ())


def now(home):
    """(o app, as ferramentas, as instruções) desta casa: no site sem o Home Assistant, ficam o tempo e os recados."""
    if not getattr(home, "no_devices", bool)():
        return APP, TOOLS, INSTRUCTIONS
    return (dict(APP, assunto="a previsão do tempo e os recados no celular"), [f for f in TOOLS if f["nome"] in ("tempo", "avisar")],
            "casa_tempo: a previsão do tempo; casa_avisar: um recado no celular de alguém da casa.")


class Home:
    def __init__(self, get, post, log, text=None, message_left=None, kwh_price=None, exposed=None, backup=None, urgent=None, urgent_stale=None, no_devices=None, air=None):
        self.get, self.post, self.log = get, post, log  # get(caminho) e post(caminho, corpo): a API do Home Assistant
        # Expostos -> os ids expostos ao Assist (o que a IA pode ler), ou None: sem filtro (fora do Home Assistant)
        self.exposed = exposed
        self._did_filter = False
        self.text = text  # texto(modelo): o que o /api/template responde (as áreas, para o cômodo)
        self.kwh_price = kwh_price  # Preco_kwh -> o preço do kWh em reais que a pessoa pôs (0: nenhum)
        self.message_left = message_left  # Recado(para, mensagem, de) -> texto (o servidor sabe os celulares de cada pessoa)
        self.backup = backup  # Backup(estados) -> onde está o último backup (backup_ha.py), ou None
        self.no_devices = no_devices or (lambda: False)  # O site sem o Home Assistant: ficam o tempo e os recados
        self.air = air or (lambda: None)  # Ar -> a leitura da qualidade do ar (air_quality.py), ou None: desligada
        self.urgent = urgent  # Urgente -> a correção grave que falta no Home Assistant (ha_alerts.py), ou None
        self.urgent_stale = urgent_stale or (lambda: "")  # o dia em que as listas das falhas pararam de abrir, ou vazio

    def _price(self):
        try:
            p = float(self.kwh_price() or 0) if self.kwh_price else 0.0
        except (TypeError, ValueError):
            p = 0.0
        return p if 0 < p <= 10 else 0.0

    def use(self, name, args, person=None):
        args = args if isinstance(args, dict) else {}
        if name == "tempo":
            return self.duration(args.get("dias"))
        if name == "manutencao":
            return self.upkeep()
        if name == "avisar":
            to, msg = re.sub(r"\s+", " ", str(args.get("para") or "")).strip()[:60], re.sub(r"\s+", " ", str(args.get("mensagem") or "")).strip()[:300]
            if not to or not msg:
                raise HomeError("Faltam para (o nome da pessoa, ou todos) e a mensagem.")
            if not self.message_left:
                raise HomeError("Os recados não estão disponíveis aqui.")
            return self.message_left(to, msg, person)
        if name == "comando":
            return self.command(str(args.get("pedido") or "").strip())
        if name == "estado":
            kind = str(args.get("tipo") or "").strip()
            if kind and kind not in KINDS:
                raise HomeError(f"tipo vale {', '.join(KINDS)}.")
            return self.state(str(args.get("busca") or "").strip(), enabled=args.get("ligados") is True,
                               room=str(args.get("comodo") or "").strip(), kind=kind)
        if name == "historico":
            return self.history_log(str(args.get("busca") or "").strip(), str(args.get("dia") or "").strip(), str(args.get("tipo") or "").strip())
        raise HomeError(f"Ferramenta desconhecida: {name}.")

    def command(self, request):
        request = re.sub(r"\s+", " ", request)[:300]
        if not request:
            raise HomeError("Falta o pedido (ex.: liga a luz da entrada).")
        try:
            r = self.post("/conversation/process", {"text": request, "language": "pt-BR", "agent_id": AGENT})
        except Exception as e:  # noqa: BLE001 (o Home Assistant fora do ar, sem o Assist…)
            raise self._is_muted(e) from e
        resp = (r or {}).get("response") or {}
        speech = ((resp.get("speech") or {}).get("plain") or {}).get("speech") or ""
        if resp.get("response_type") == "error":
            raise HomeError(speech or "O Assist não entendeu o pedido.")
        data = resp.get("data") or {}
        failed = [x.get("name") or x.get("id") for x in data.get("failed") or [] if isinstance(x, dict)]
        if failed and not data.get("success"):
            raise HomeError(speech or f"Não deu: {', '.join(map(str, failed))}.")
        done = [x.get("name") or x.get("id") for x in data.get("success") or [] if isinstance(x, dict) and x.get("type") == "entity"]
        return (speech or "Feito.") + (f" ({', '.join(map(str, done[:8]))})" if done and not any(str(n) in speech for n in done) else "")

    def _is_muted(self, e, what=""):
        """O Home Assistant não respondeu: a frase para a pessoa; o motivo (em inglês) vai para o registro."""
        self.log(f"Casa: o Home Assistant não respondeu{f' ({what})' if what else ''}: {e}")
        return HomeError(NO_ANSWER)

    def _filter(self):
        """Os ids expostos ao Assist, ou None (sem filtro). Sem a resposta do Home Assistant, a leitura não sai."""
        if not self.exposed:
            return None
        try:
            v = self.exposed()
        except Exception as e:  # noqa: BLE001
            raise self._is_muted(e, "o que está exposto ao Assist") from e
        return None if v is None else set(v)

    def _states(self, all_items=False):
        """Os estados do Home Assistant; de início, só os expostos ao Assist (todos: a casa toda, para o tempo e a manutenção)."""
        try:
            item_list = self.get("/states")
        except Exception as e:  # noqa: BLE001
            raise self._is_muted(e) from e
        item_list = [s for s in item_list or [] if isinstance(s, dict)]
        ok = None if all_items else self._filter()
        self._did_filter = ok is not None
        return item_list if ok is None else [s for s in item_list if s.get("entity_id") in ok]

    def _note(self):
        return EXPOSE_NOTE if self._did_filter else ""

    def duration(self, days=None):
        """O tempo de agora (a primeira entidade weather.*) e a previsão de cada dia, pelo weather.get_forecasts."""
        try:
            n = max(1, min(7, int(days))) if days is not None else 3
        except (TypeError, ValueError):
            raise HomeError("dias: de 1 a 7.") from None
        w = sorted((s for s in self._states(all_items=True) if str(s.get("entity_id", "")).startswith("weather.") and s.get("state") not in ("unavailable", "unknown")),
                   key=lambda s: s["entity_id"])
        air = self.air()
        do_ar = [f"Qualidade do ar: {air_quality.text(air)}"] if air else []
        if not w and do_ar:
            return do_ar[0]
        if not w:
            raise HomeError("Não há previsão do tempo. No Home Assistant, ela vem de uma integração de tempo (Configurações › Dispositivos e serviços). No site, de Administrar o site › Lugares e tempo.")
        s = w[0]
        a = s.get("attributes") or {}
        unit = a.get("temperature_unit") or "°C"
        now = f"Agora ({a.get('friendly_name') or s['entity_id']}): {TIME.get(s.get('state'), s.get('state'))}"
        if _num(a.get("temperature")) is not None:
            now += f", {_br(_num(a['temperature']))} {unit}"
        if _num(a.get("humidity")) is not None:
            now += f", umidade {_br(_num(a['humidity']), 0)}%"
        rows = [now + ".", *do_ar]
        try:
            r = self.post("/services/weather/get_forecasts?return_response", {"entity_id": s["entity_id"], "type": "daily"})
            prev = (((r or {}).get("service_response") or {}).get(s["entity_id"]) or {}).get("forecast") or []
        except Exception as e:  # noqa: BLE001 (a integração sem a previsão diária)
            self.log(f"Casa: a previsão do tempo não veio ({e})")
            prev = []
        today = datetime.now().date()  # pela data: há previsão que começa amanhã, ou ainda com o dia de ontem
        for day, d in [x for x in forecast_days(prev, today) if x[0] >= today][:n]:
            name = "Hoje" if day == today else "Amanhã" if day == today + timedelta(days=1) else f"{day:%d/%m}"
            t = f"{name}: {TIME.get(d.get('condition'), d.get('condition') or 'sem previsão')}"
            if _num(d.get("temperature")) is not None:
                t += f", máxima {_br(_num(d['temperature']), 0)} {unit}"
            if _num(d.get("templow")) is not None:
                t += f", mínima {_br(_num(d['templow']), 0)} {unit}"
            if _num(d.get("precipitation_probability")) is not None:
                t += f", {_br(_num(d['precipitation_probability']), 0)}% de chance de chuva"
            if _num(d.get("precipitation")):
                t += f" ({_br(_num(d['precipitation']))} mm)"
            rows.append(t + ".")
        if len(rows) == 1 + len(do_ar):
            rows.append("Essa previsão do tempo não dá os próximos dias.")
        return "\n".join(rows)

    def upkeep(self, now=None):
        """As atualizações pendentes (update.* ligado), as automações desligadas e o último backup (o backup_ha.py, a
        mesma regra do Casa em dia). Onde ele está e, se o envio falhou, por quê.
        antes de tudo, a correção urgente do Home Assistant."""
        all_items = self._states(all_items=True)
        ok = self._filter()
        name = lambda s: str((s.get("attributes") or {}).get("friendly_name") or s.get("entity_id"))  # noqa: E731
        ups = sorted((s for s in all_items if str(s.get("entity_id", "")).startswith("update.") and s.get("state") == "on"), key=lambda s: fold_keep_spaces(name(s)))
        autos = sorted((name(s) for s in all_items if str(s.get("entity_id", "")).startswith("automation.") and s.get("state") == "off"
                        and (ok is None or s.get("entity_id") in ok)), key=fold_keep_spaces)
        u = self.urgent() if self.urgent else None
        rows = [f"Atualize o Home Assistant hoje. {ha_alerts.sentence(u)}"] if u else []
        stale = self.urgent_stale()
        if stale:
            rows.append(f"Desde {stale[8:]}/{stale[5:7]} o CorrerIA não consegue ler a lista de falhas graves do Home Assistant: pode haver uma correção que ele não viu.")
        rows += [f"{len(ups)} {'atualização pendente' if len(ups) == 1 else 'atualizações pendentes'}" + (":" if ups else ".")]
        for s in ups[:12]:
            a = s.get("attributes") or {}
            rows.append(f"- {a.get('title') or name(s)}" + (f": {a.get('installed_version')} → {a.get('latest_version')}" if a.get("latest_version") else ""))
        if len(ups) > 12:
            rows.append(f"- e mais {len(ups) - 12}")
        rows.append(f"{len(autos)} {'automação desligada' if len(autos) == 1 else 'automações desligadas'}" + (": " + ", ".join(autos[:10]) + ("…" if len(autos) > 10 else "") + "." if autos else "."))
        bk = backup_ha.row(all_items, self.backup(all_items) if self.backup else None, now)
        if bk and bk["dia"]:
            rows.append("Último backup do Home Assistant: " + ", ".join(x for x in (bk["dia"], bk["onde"]) if x) + ("." if bk["dias"] <= 7 else ": faz mais de uma semana.")
                          + "".join(f" {m}." for m in bk["motivos"]))
        else:
            rows.append("Não sei do último backup (o Home Assistant não tem o backup automático ligado, ou não o mostra)." if not bk else "Ainda não há um backup automático feito.")
        return "\n".join(rows)

    def areas(self):
        """{id: área} de tudo o que tem área no Home Assistant, ou None sem o /api/template."""
        if not self.text:
            return None
        try:
            rows = str(self.text(AREAS) or "")
        except Exception as e:  # noqa: BLE001 (um Home Assistant antigo, sem areas())
            self.log(f"Casa: as áreas não vieram ({e})")
            return None
        map_data = {}
        for l in rows.splitlines():
            eid, _, area = l.strip().partition("|")
            if eid and area:
                map_data[eid] = area
        return map_data

    def area_of(self, room, map_data=False):
        """{id: área} das coisas na área com o nome do cômodo (sem acento nem maiúsculas; o nome inteiro, ou a área que
        começa por ele), ou None: sem o /api/template ou sem essa área (aí vale o cômodo no nome de cada coisa)."""
        map_data = self.areas() if map_data is False else map_data
        if not map_data:
            return None
        target = fold_keep_spaces(room).strip()
        names = {fold_keep_spaces(a).strip() for a in map_data.values()}
        which_ones = {target} if target in names else {n for n in names if n.startswith(target) or target.startswith(n)}
        if not which_ones:
            return None
        return {e: a for e, a in map_data.items() if fold_keep_spaces(a).strip() in which_ones}

    def state(self, search, enabled=False, room="", kind=""):
        all_items = self._states()
        map_data = self.areas() if (room or kind) else None
        area = self.area_of(room, map_data) if room else None
        if kind:
            return by_kind(kind, all_items, map_data or {}, area, room, self._note())
        # sem a área no Home Assistant, o cômodo vai na busca (pelo nome de cada coisa: «Luz da sala»)
        if room and area is None:
            search = f"{search} {room}".strip()
        words = [p for p in re.findall(r"[a-z0-9]+", fold_keep_spaces(search)) if len(p) > 1 and p not in ("da", "do", "de", "das", "dos", "na", "no", "a", "o", "e")]
        findings = []
        for s in all_items if isinstance(all_items, list) else []:
            eid = str((s or {}).get("entity_id", ""))
            dom = eid.split(".")[0]
            if dom not in DOMAINS:
                continue
            if area is not None and eid not in area:
                continue
            name = (s.get("attributes") or {}).get("friendly_name") or eid
            toks = re.findall(r"[a-z0-9]+", fold_keep_spaces(f"{name} {eid.replace('_', ' ')} {WORDS.get(dom, '')}"))
            if words:
                # cada palavra no começo de uma palavra do nome (luzes: luz; persiana não é "ana")
                if not all(any(t.startswith(x) for t in toks for x in (p, p[:-1] if p.endswith("s") else "", p[:-2] if p.endswith("es") else "") if x) for p in words):
                    continue
            elif enabled:
                if dom not in IS_ENABLED and dom not in ("climate", "binary_sensor"):
                    continue
            elif dom not in ("light", "switch", "cover", "climate", "fan", "lock"):
                continue
            if enabled and not is_enabled(s):
                continue
            findings.append(f"- {name}: {state_txt(s)} ({eid})")
        if not findings:
            where = f" em «{room}»" if room else ""
            if enabled:
                return f"Nada ligado ou aberto{where}.{self._note()}"
            return (f"Nada com “{search}” no Home Assistant." if search else f"Nenhuma luz, tomada, cortina ou ar{where} no Home Assistant.") + self._note()
        more = len(findings) - MAX
        return "\n".join(findings[:MAX]) + (f"\n… e mais {more}." if more > 0 else "")


    # ---------- O histórico de um dia (GET /api/history/period)
    def _day(self, day, now):
        d = fold_keep_spaces(day)
        today = now.date()
        if d in ("", "hoje"):
            return today
        if d == "ontem":
            return today - timedelta(days=1)
        if d == "anteontem":
            return today - timedelta(days=2)
        try:
            v = datetime.strptime(day, "%Y-%m-%d").date()
        except ValueError:
            raise HomeError("dia: hoje, ontem ou AAAA-MM-DD.") from None
        if v > today or (today - v).days > 30:
            raise HomeError("dia: de hoje até 30 dias atrás.")
        return v

    def _date_range(self, ini, end, ids):
        if len(ids) > METERS_A_READ:  # a casa com muitas tomadas que medem: aos poucos, para a resposta não vir enorme
            return {k: v for n in range(0, len(ids), METERS_A_READ) for k, v in self._date_range(ini, end, ids[n:n + METERS_A_READ]).items()}
        q = urllib.parse.urlencode({"end_time": end.isoformat(), "filter_entity_id": ",".join(ids)})
        try:
            v = self.get(f"/history/period/{urllib.parse.quote(ini.isoformat())}?{q}&minimal_response&no_attributes")
        except Exception as e:  # noqa: BLE001
            raise self._is_muted(e) from e
        out = {}
        for row in v if isinstance(v, list) else []:
            eid = next((str(x.get("entity_id")) for x in row if isinstance(x, dict) and x.get("entity_id")), "") if isinstance(row, list) else ""
            if eid:
                out[eid] = [(moment_or_none(x.get("last_changed") or x.get("last_updated")), str(x.get("state", ""))) for x in row if isinstance(x, dict)]
                out[eid] = [(t, st) for t, st in out[eid] if t is not None]
        return out

    def energy_day(self, now=None, dc="energy"):
        """O quadro Energia de hoje (na tela, não para a IA): [{nome, hoje, antes, un}], o que cada medidor gastou hoje e no dia anterior,
        do maior para o menor (a conta do historico tipo energia)."""
        now = now or datetime.now().astimezone()
        ini = datetime.combine(now.date(), hora_do_dia.min).replace(tzinfo=now.tzinfo)
        # Dc water, a Água de hoje (os medidores de água, em L ou m³)
        med = [s for s in self._states(all_items=True) if str(s.get("entity_id", "")).startswith("sensor.") and (s.get("attributes") or {}).get("device_class") == dc
               and (s.get("attributes") or {}).get("state_class") in ("total_increasing", "total")]
        if not med:
            return []
        h = self._date_range(ini - timedelta(days=1), now, [s["entity_id"] for s in med])
        out = []
        for s in med:
            occasion, before = day_and_before(h.get(s["entity_id"]) or [], ini)
            if occasion is None:
                continue
            a = s.get("attributes") or {}
            out.append({"nome": str(a.get("friendly_name") or s["entity_id"]), "hoje": occasion, "antes": before,
                        "un": str(a.get("unit_of_measurement") or "kWh")})
        return sorted(out, key=lambda d: -d["hoje"])

    def history_log(self, search="", day="", kind="", now=None):
        now = now or datetime.now().astimezone()
        if kind and kind != "energia":
            raise HomeError("tipo vale energia.")
        d = self._day(day, now)
        ini = datetime.combine(d, hora_do_dia.min).replace(tzinfo=now.tzinfo)
        end = min(ini + timedelta(days=1), now)
        day_name = "hoje" if d == now.date() else "ontem" if d == now.date() - timedelta(days=1) else d.strftime("%d/%m/%Y")
        all_items = self._states()
        if kind == "energia":
            med = [s for s in all_items if str(s.get("entity_id", "")).startswith("sensor.") and (s.get("attributes") or {}).get("device_class") == "energy"
                   and (s.get("attributes") or {}).get("state_class") in ("total_increasing", "total")]
            if not med:
                return "Nenhum medidor de energia no Home Assistant (um sensor de energia que soma o consumo, em kWh)." + self._note()
            h = self._date_range(ini - timedelta(days=1), end, [s["entity_id"] for s in med])
            rows = []
            price = self._price()
            for s in med:
                a = s.get("attributes") or {}
                occasion, before = day_and_before(h.get(s["entity_id"]) or [], ini)
                if occasion is None:
                    continue
                unit = str(a.get("unit_of_measurement") or "kWh")
                rows.append((occasion, f"- {a.get('friendly_name') or s['entity_id']}: {_br(occasion, 2)} {unit}{in_brl(occasion, unit, price)} {day_name}"
                                    + (f" (no dia anterior, {_br(before, 2)} {unit}{in_brl(before, unit, price)})" if before is not None else "")))
            if not rows:
                return f"Os medidores de energia não têm histórico de {day_name}."
            rows.sort(key=lambda x: -x[0])
            return (f"Consumo de energia de {day_name}, do maior para o menor:\n" + "\n".join(t for _, t in rows)
                    + (f"\nEm reais pelo preço do kWh das Configurações (R$ {_br(price, 4).rstrip('0').rstrip(',')}): uma estimativa, sem a taxa de iluminação "
                       "e outras cobranças da conta; um medidor que soma os outros conta duas vezes." if price else ""))
        words = [p for p in re.findall(r"[a-z0-9]+", fold_keep_spaces(search)) if len(p) > 1 and p not in ("da", "do", "de", "das", "dos", "na", "no", "a", "o", "e")]
        if not words:
            raise HomeError("Diga a busca (palavras do nome da coisa) ou tipo energia.")
        findings = []
        for s in all_items:
            eid = str(s.get("entity_id", ""))
            dom = eid.split(".")[0]
            if dom not in DOMAINS:
                continue
            name = (s.get("attributes") or {}).get("friendly_name") or eid
            toks = re.findall(r"[a-z0-9]+", fold_keep_spaces(f"{name} {eid.replace('_', ' ')} {WORDS.get(dom, '')}"))
            if all(any(t.startswith(x) for t in toks for x in (p, p[:-1] if p.endswith("s") else "") if x) for p in words):
                findings.append(s)
        if not findings:
            return f"Nada com “{search}” no Home Assistant.{self._note()}"
        if len(findings) > 3:
            return (f"{len(findings)} coisas com “{search}”: diga qual. " + "; ".join(str((s.get('attributes') or {}).get('friendly_name') or s['entity_id']) for s in findings[:12])
                    + ("…" if len(findings) > 12 else "."))
        h = self._date_range(ini, end, [s["entity_id"] for s in findings])
        return "\n".join(day_row(s, h.get(s["entity_id"]) or [], ini, end, day_name, self._price()) for s in findings)


def in_brl(n, unit, price):
    """« (R$ 3,45)» de um consumo em kWh (ou Wh) pelo preço do kWh; "" sem o preço ou noutra unidade."""
    k = {"kwh": 1.0, "wh": 0.001, "mwh": 1000.0}.get(str(unit or "").strip().lower())
    return f" (R$ {_br(round(n * k * price + 1e-9, 2), 2)})" if price and k and n is not None else ""


def expense(pts):
    """Quanto um medidor que só soma andou: a soma das subidas (uma queda é o medidor recomeçando)."""
    ns = [n for n in (_num(st) for _, st in pts) if n is not None]
    if len(ns) < 2:
        return None
    return sum(b - a for a, b in zip(ns, ns[1:]) if b > a)


def day_and_before(pts, ini):
    """(quanto o medidor andou de ini em diante, quanto andou antes). A subida entre a última leitura de ontem e a primeira de hoje é de hoje:
    sem ela, o medidor que anda de 1 em 1 (a água, em m³) não gastava nada."""
    before, after = [p for p in pts if p[0] < ini], [p for p in pts if p[0] >= ini]
    last = [p for p in before if _num(p[1]) is not None][-1:]
    return expense(last + after) if after else None, expense(before)


def forecast_days(prev, today):
    """[(a data, o dia da previsão)]; o que veio sem data vale pela ordem."""
    out = []
    for i, d in enumerate(x for x in prev if isinstance(x, dict)):
        try:
            day = datetime.strptime(str(d.get("datetime") or "")[:10], "%Y-%m-%d").date()
        except ValueError:
            day = today + timedelta(days=i)
        out.append((day, d))
    return out


def _lasts(sec):
    m = int(round(sec / 60))
    return f"{m // 60} h {m % 60:02d} min" if m >= 60 else f"{m} min"


def day_row(s, pts, ini, end, day_name, price=0):
    """Uma coisa num dia: o sensor de número (mínima, máxima, média), o medidor de energia (quanto andou), o que liga e
    desliga (quantas vezes e quanto tempo) ou as mudanças de estado, com a hora."""
    a = s.get("attributes") or {}
    name = a.get("friendly_name") or s["entity_id"]
    hm = lambda t: t.astimezone(ini.tzinfo).strftime("%H:%M")  # noqa: E731
    if not pts:
        return f"- {name}: sem histórico de {day_name}."
    nums = [(t, n) for t, n in ((t, _num(st)) for t, st in pts) if n is not None]
    unit = str(a.get("unit_of_measurement") or "")
    if unit and len(nums) >= max(1, len(pts) // 2):
        if a.get("device_class") == "energy" and a.get("state_class") in ("total_increasing", "total"):
            g = expense(pts)
            return f"- {name}: {_br(g or 0, 2)} {unit}{in_brl(g or 0, unit, price)} {day_name}."
        mn, mx = min(nums, key=lambda x: x[1]), max(nums, key=lambda x: x[1])
        # a média pelo tempo que cada valor durou
        total = weight = 0.0
        for (t, n), (t2, _) in zip(nums, [*nums[1:], (end, 0)]):
            sec = max(0.0, (t2 - max(t, ini)).total_seconds())
            total, weight = total + n * sec, weight + sec
        media = total / weight if weight else sum(n for _, n in nums) / len(nums)
        return (f"- {name}, {day_name}: mínima {_br(mn[1])} {unit} às {hm(max(mn[0], ini))}, máxima {_br(mx[1])} {unit} às {hm(max(mx[0], ini))}, "
                f"média {_br(media)} {unit}; por último, {_br(nums[-1][1])} {unit}.")
    dom = s["entity_id"].split(".")[0]
    mud = [(t, st) for k, (t, st) in enumerate(pts) if k == 0 or st != pts[k - 1][1]]
    txt = lambda st: state_txt({"entity_id": s["entity_id"], "state": st, "attributes": {"device_class": a.get("device_class")}})  # noqa: E731
    parts = " · ".join(f"{hm(max(t, ini))} {txt(st)}" for t, st in mud[-12:])
    if dom in IS_ENABLED or dom == "binary_sensor":
        is_on = 0.0
        times = 0
        for k, (t, st) in enumerate(mud):
            on = st == "on" if dom == "binary_sensor" else is_enabled({"entity_id": s["entity_id"], "state": st, "attributes": a})
            if on:
                is_on += ((mud[k + 1][0] if k + 1 < len(mud) else end) - max(t, ini)).total_seconds()
                times += 1 if k > 0 else 0
        summary = (f"{times} {'vez' if times == 1 else 'vezes'}, {_lasts(is_on)} ao todo" if is_on else "nenhuma vez")
        return f"- {name}, {day_name}: {summary}. {parts}" + (" (as 12 últimas mudanças)" if len(mud) > 12 else "")
    return f"- {name}, {day_name}: {parts}" + (" (as 12 últimas mudanças)" if len(mud) > 12 else "")


# As visões prontas do casa_estado, para as etapas das rondas. Cada linha diz o cômodo (a área do Home Assistant), quando há.
TIME = {"clear-night": "céu limpo", "cloudy": "nublado", "fog": "neblina", "hail": "granizo", "lightning": "raios", "lightning-rainy": "tempestade",
         "partlycloudy": "parcialmente nublado", "pouring": "chuva forte", "rainy": "chuva", "snowy": "neve", "snowy-rainy": "neve com chuva",
         "sunny": "sol", "windy": "vento", "windy-variant": "vento com nuvens", "exceptional": "tempo fora do comum"}
KINDS = ("energia", "temperatura", "luzes", "seguranca", "baterias", "sem_resposta")
METERS_A_READ = 20  # os medidores de cada pergunta ao histórico do Home Assistant
# o nome da cor de uma luz pelo matiz (0 a 360) do hs_color; pouca saturação é branca
HUES = ((15, "vermelha"), (40, "laranja"), (70, "amarela"), (160, "verde"), (200, "ciano"), (250, "azul"), (290, "roxa"),
           (345, "rosa"), (361, "vermelha"))


def _num(v):
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if math.isfinite(n) else None


def _br(n, homes=1):
    t = f"{n:.{homes}f}".replace(".", ",")
    return t[:-2] if homes == 1 and t.endswith(",0") else t


def light_color(a):
    """A cor de uma luz acesa, em português: «branca quente», «azul»… ("" sem cor)."""
    mode = str(a.get("color_mode") or "")
    k = _num(a.get("color_temp_kelvin")) or (1e6 / m if (m := _num(a.get("color_temp"))) else None)
    if mode == "color_temp" or (k and not a.get("hs_color")):
        if not k:
            return "branca"
        return "branca quente" if k <= 3300 else "branca neutra" if k <= 4600 else "branca fria"
    hs = a.get("hs_color")
    if not (isinstance(hs, (list, tuple)) and len(hs) == 2 and _num(hs[0]) is not None and _num(hs[1]) is not None):
        rgb = a.get("rgb_color")
        if not (isinstance(rgb, (list, tuple)) and len(rgb) == 3 and all(_num(x) is not None for x in rgb)):
            return ""
        import colorsys
        h, _l, sat = colorsys.rgb_to_hls(*(float(x) / 255 for x in rgb))
        hs = (h * 360, sat * 100)
    h, sat = float(hs[0]) % 360, float(hs[1])
    if sat < 20:
        return "branca"
    return next(name for until, name in HUES if h < until)


def by_kind(kind, all_items, map_data, area, room, note=""):
    """O texto de uma visão pronta (tipo) da casa; area: {id: área} do cômodo pedido (None: o cômodo no nome); nota: o que vai no fim de uma resposta
    vazia (que a IA só vê o que está exposto ao Assist)."""
    def is_valid(s):
        eid = str(s.get("entity_id", ""))
        if area is not None:
            return eid in area
        if room:
            name = (s.get("attributes") or {}).get("friendly_name") or eid
            return all(p in fold_keep_spaces(f"{name} {eid.replace('_', ' ')}") for p in re.findall(r"[a-z0-9]{2,}", fold_keep_spaces(room)))
        return True
    states = [s for s in all_items if isinstance(s, dict) and s.get("entity_id") and is_valid(s)]
    where = f" em «{room}»" if room else ""
    name = lambda s: (s.get("attributes") or {}).get("friendly_name") or s["entity_id"]  # noqa: E731
    cls = lambda s: (s.get("attributes") or {}).get("device_class")  # noqa: E731
    dom = lambda s: s["entity_id"].split(".")[0]  # noqa: E731
    place = lambda s: f" · {map_data[s['entity_id']]}" if map_data.get(s["entity_id"]) else ""  # noqa: E731
    rows = []
    if kind == "energia":
        findings = []
        for s in states:
            unit = str((s.get("attributes") or {}).get("unit_of_measurement") or "")
            w = _num(s.get("state"))
            if dom(s) != "sensor" or cls(s) != "power" or w is None or unit not in ("W", "kW"):
                continue
            w = w * 1000 if unit == "kW" else w
            if w > 0:
                findings.append((w, s))
        rows = [f"- {name(s)}: {_br(w, 0)} W ({s['entity_id']}){place(s)}" for w, s in sorted(findings, key=lambda x: -x[0])]
        empty = f"Nada gastando agora{where} (nenhum sensor de consumo, em watts, acima de zero)."
    elif kind == "temperatura":
        groups, loose = {}, []
        for s in states:
            a = s.get("attributes") or {}
            if dom(s) == "sensor" and cls(s) in ("temperature", "humidity") and _num(s.get("state")) is not None:
                v = _num(s["state"])
                txt = f"{_br(v)} {a.get('unit_of_measurement') or ('°C' if cls(s) == 'temperature' else '%')}"
                txt = txt if cls(s) == "temperature" else f"umidade {_br(v, 0)}%"
            elif dom(s) == "climate" and s.get("state") not in ("unavailable", "unknown"):
                txt = f"{name(s)}: {state_txt(s)}"
            else:
                continue
            air = map_data.get(s["entity_id"])
            if air:
                groups.setdefault(air, []).append((cls(s) or "climate", txt))
            else:
                loose.append(f"- {name(s)}: {txt if dom(s) != 'climate' else state_txt(s)} ({s['entity_id']})")
        order = {"temperature": 0, "humidity": 1, "climate": 2}
        for air in sorted(groups, key=fold_keep_spaces):
            parts = [t for _c, t in sorted(groups[air], key=lambda x: order.get(x[0], 3))]
            rows.append(f"- {air}: {' · '.join(dict.fromkeys(parts))}")
        rows += loose
        empty = f"Nenhum sensor de temperatura nem ar{where} no Home Assistant."
    elif kind == "luzes":
        for s in states:
            if dom(s) != "light" or s.get("state") != "on":
                continue
            a = s.get("attributes") or {}
            parts = [f"{round(a['brightness'] / 255 * 100)}%"] if isinstance(a.get("brightness"), (int, float)) else []
            if light_color(a):
                parts.append(light_color(a))
            rows.append(f"- {name(s)}: acesa{''.join(', ' + p for p in parts)} ({s['entity_id']}){place(s)}")
        empty = f"Nenhuma luz acesa{where}."
    elif kind == "seguranca":
        for s in states:
            d, st = dom(s), str(s.get("state", ""))
            if d in ("lock", "alarm_control_panel") and st not in ("unknown", ""):
                rows.append(f"- {name(s)}: {state_txt(s)} ({s['entity_id']}){place(s)}")
            elif (d == "binary_sensor" and cls(s) in OPENS and st == "on") or (d == "cover" and cls(s) in ("garage", "gate", "door") and st in IS_ENABLED["cover"]):
                rows.append(f"- {name(s)}: {state_txt(s) if d == 'binary_sensor' else 'aberto'} ({s['entity_id']}){place(s)}")
        empty = f"Nenhuma fechadura, alarme nem porta aberta{where} no Home Assistant."
    elif kind == "baterias":
        findings, low = [], number_options.chosen("bateria_fraca")
        for s in states:
            if cls(s) != "battery":
                continue
            v = _num(s.get("state"))
            if dom(s) == "sensor" and v is not None and v <= low:
                findings.append((v, f"- {name(s)}: {_br(v, 0)}% ({s['entity_id']}){place(s)}"))
            elif dom(s) == "binary_sensor" and s.get("state") == "on":
                findings.append((-1, f"- {name(s)}: fraca ({s['entity_id']}){place(s)}"))
        rows = [t for _v, t in sorted(findings, key=lambda x: x[0])]
        empty = f"Nenhuma bateria fraca{where} ({low}% ou menos)."
    else:  # sem_resposta
        outside = ("scene", "script", "button", "weather", "input_boolean")
        rows = [f"- {name(s)} ({s['entity_id']}){place(s)}" for s in states
                  if dom(s) in DOMAINS and dom(s) not in outside and s.get("state") == "unavailable"]
        empty = f"Tudo{where} responde no Home Assistant."
    if not rows:
        return empty + note
    more = len(rows) - MAX
    return "\n".join(rows[:MAX]) + (f"\n… e mais {more}." if more > 0 else "")
