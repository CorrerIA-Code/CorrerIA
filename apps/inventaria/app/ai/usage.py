"""O Uso da IA: quantos pedidos, tokens e custo, e o sensor dele."""
import json
import threading
import time

from ai import requests_inventaria as requests
from data import files, store
from helpers import dates
from integrations import home_assistant, sensors
from services import enabled
import settings
from shared.late_call import after
from shared import ai_errors, usage_days

# -- uso da IA: o Home Assistant não devolve tokens nem custo, então o app conta as chamadas (como no EconomIA)
USAGE_SENSOR = "sensor.inventaria_ia_hoje"
_usage_sensor = {"day": None, "checked": 0.0}


# Sem o parêntese da regra de outro serviço
QUOTA_MSG = ai_errors.PHRASES[ai_errors.LIMIT]


def ai_stopped(e: settings.ApiError) -> bool:
    """Num lote, a falha que se repete em todos: a cota (daqui ou do CorrerIA), a IA desligada ou que saiu, sem a chave, sem a busca na web ou fora do ar; ou o
    SerpApi que recusou a chave. O lote para em vez de perguntar mais uma vez por item."""
    return e.status in (409, 429, 503) or usage_days.is_quota(e.msg) or "busca na web" in e.msg or "recusou a chave" in e.msg or e.msg == ai_errors.PHRASES[ai_errors.DOWN]


def usage_day(ts=None) -> str:
    return usage_days.day_of(ts)


USAGE = usage_days.UsageByDay("InventarIA", USAGE_SENSOR, lambda: files.read_json_ok(settings.USAGE_FILE, {}), lambda u: files.write_json_atomic(settings.USAGE_FILE, u),
                         dates.now_iso, usage_days.ENGLISH, after(__name__, "usage_day"))
USAGE.options = lambda: store.STORE.settings


def record_usage(kind: str, entity: str, chars_in: int, chars_out: int, images: int, seconds: float, result: str, usage=None, error=""):
    USAGE.record(kind, entity, chars_in, chars_out, images, seconds, result, error, usage)
    threading.Thread(target=publish_usage_sensor, daemon=True).start()


# a AiCall de agora em cada thread: o ai_generate põe nela o uso de verdade (os tokens e o custo) do CorrerIA
_AI_NOW = threading.local()

# O nome de cada uso, o mesmo do Uso da IA daqui (USAGE_KIND na tela). O pedido ao CorrerIA vai com ele, e o Uso da IA de lá diz o que gerou o
# custo
USAGE_NAME = {"foto": "Digitalizar com IA", "identificar": "Identificar item pela foto", "catalogo": "Catalogar itens", "mensagem": "Ler mensagem colada",
               "busca": "Buscar foto na internet", "parecer": "Avaliar item com IA", "mercado": "Preço de mercado do item",
               "fala": "Falar os itens", "novidades": "Novidades dos equipamentos", "novidades_app": "Novidades dos apps",
               "triagem": "Escolher equipamentos", "triagem_apps": "Escolher apps", "chat": "Conversa por chat",
               "recursos": "Recursos dos equipamentos", "apps": "Encontrar apps", "manual": "Manual e recall",
               "anexo": "Anexos de itens", "anexo_bem": "Anexos de bens", "nota_email": "Ler a nota no e-mail", "pecas": "Peças e refis do item", "consumivel": "Ler foto do consumível",
               "cupom": "Leitura de NFC-e/NF-e", "voz": "Passar a fala para texto"}


class AiCall:
    """Mede uma chamada à IA e registra no uso, com o resultado: ok, cota, formato, sem_busca ou erro."""

    def __init__(self, kind: str, entity: str, prompt: str, images: int = 0):
        self.kind, self.entity, self.chars_in, self.images = kind, entity, len(prompt or ""), images
        self.out, self.result, self.usage = 0, None, None

    def answer(self, raw):
        try:
            self.out = len(raw if isinstance(raw, str) else json.dumps(raw, ensure_ascii=False))
        except (TypeError, ValueError):
            self.out = 0

    def __enter__(self):
        self.t0 = time.time()
        self._before = getattr(_AI_NOW, "call", None)
        _AI_NOW.call = self
        return self

    def __exit__(self, et, ev, tb):
        _AI_NOW.call = self._before
        error = "" if et is None else getattr(ev, "technical", "") or getattr(ev, "msg", "") or str(ev) or et.__name__
        result = self.result or ("ok" if et is None else "cota" if usage_days.is_quota(error) else "erro")
        try:
            record_usage(self.kind, self.entity, self.chars_in, self.out, self.images, time.time() - self.t0, result, usage=self.usage,
                         error=error if result in ("cota", "erro") else "")
        except Exception:  # noqa: BLE001
            settings.log.exception("uso da IA")
        return False


def usage_summary() -> dict:
    return USAGE.summary()


def publish_usage_sensor():
    """Sensor no Home Assistant com as chamadas de hoje, para painel e automação (só com Sensores ligado)."""
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK or not enabled.sensors_enabled() or not requests.ai_enabled():
        return
    try:
        home_assistant.ha_request("POST", "/states/" + USAGE_SENSOR, USAGE.state(), timeout=10)
        _usage_sensor["day"] = usage_day()
    except Exception as e:  # noqa: BLE001
        if _usage_sensor["day"] != usage_day():
            settings.log.info("sensor de uso da IA: %s", getattr(e, "msg", e))
        _usage_sensor["day"] = usage_day()


def remove_usage_sensor():
    """Tira o sensor do Home Assistant (quando a opção é desligada, ou o que uma versão antiga deixou)."""
    if not settings.SUPERVISOR_TOKEN or settings.AI_MOCK:
        return
    try:
        home_assistant.ha_request("DELETE", "/states/" + USAGE_SENSOR, timeout=10)
        settings.log.info("sensor de uso da IA retirado do Home Assistant")
    except settings.ApiError:
        pass  # já não existia
    _usage_sensor["day"] = None


def usage_sensor_loop():
    """Os sensores a cada minuto (sensors_back): o que mudou, a virada do dia e a volta depois de o Home Assistant
    reiniciar (estados da API não ficam salvos lá)."""
    while True:
        time.sleep(60)
        try:
            store.STORE.reopen()  # Os dados que não abriram, de novo, sem esperar alguém abrir a tela
            sensors.sensors_back()
        except Exception:  # noqa: BLE001
            settings.log.exception("sensores")
