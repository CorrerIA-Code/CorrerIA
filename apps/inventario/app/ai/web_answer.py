"""Uma pergunta à IA com pesquisa na internet, respondida em JSON (o preço de usado, os recursos, a avaliação de um produto)."""
import time

from ai import requests_inventario as requests, usage
from integrations import web_pages
import settings


def pesquisar(tipo: str, tarefa: str, prompt: str, entity: str, exemplo: dict):
    """tipo: o do Uso da IA. tarefa: o nome do pedido no Home Assistant e no CorrerIA. exemplo: a resposta da IA simulada."""
    with usage.AiCall(tipo, "ai_task.simulado" if requests.simulado(entity) else entity, prompt) as call:
        if requests.simulado(entity):
            time.sleep(0.3)
            call.answer(exemplo)
            return exemplo
        raw = requests.ai_call_text(f"InventarIA: {tarefa}", prompt, entity, pesquisar=True)
        call.answer(raw if isinstance(raw, dict) else str(raw or ""))
        try:
            data = raw if isinstance(raw, dict) else requests.extract_json(raw)
        except settings.ApiError:
            call.result = "formato"
            settings.log.info("%s: resposta da IA fora do formato: %s", tipo, " ".join(str(raw or "").split())[:400])
            raise settings.ApiError(502, "A IA respondeu fora do formato. Tente de novo.") from None
        if isinstance(data, dict) and data.get("erro"):
            call.result = "sem_busca"
            raise settings.ApiError(502, "A IA não usou a busca na web. " + web_pages.como_buscar(entity))
        return data
