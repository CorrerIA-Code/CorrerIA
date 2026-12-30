"""Uma pergunta à IA com pesquisa na internet, respondida em JSON (o preço de usado, os recursos, a avaliação de um produto)."""
import time

from ai import requests_inventaria as requests, usage
from integrations import web_pages
import settings


def do_research(kind: str, task: str, prompt: str, entity: str, example: dict):
    """tipo: o do Uso da IA. tarefa: o nome do pedido no Home Assistant e no CorrerIA. exemplo: a resposta da IA simulada."""
    with usage.AiCall(kind, "ai_task.simulado" if requests.mocked(entity) else entity, prompt) as call:
        if requests.mocked(entity):
            time.sleep(0.3)
            call.answer(example)
            return example
        raw = requests.ai_call_text(f"InventarIA: {task}", prompt, entity, do_research=True)
        call.answer(raw if isinstance(raw, dict) else str(raw or ""))
        try:
            data = raw if isinstance(raw, dict) else requests.extract_json(raw)
        except settings.ApiError:
            call.result = "formato"
            settings.log.info("%s: resposta da IA fora do formato: %s", kind, " ".join(str(raw or "").split())[:400])
            raise settings.ApiError(502, "Não deu para ler a resposta da IA. Tente de novo.") from None
        if isinstance(data, dict) and data.get("erro"):
            call.result = "sem_busca"
            raise settings.ApiError(502, "A IA não usou a busca na web. " + web_pages.how_to_search(entity))
        return data
