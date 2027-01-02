"""Os vetores direto do Gemini, com uma chave: só a calibragem à mão (tests/llm/embeddings.py) e os testes pedem assim; no módulo, quem pede é o CorrerIA."""
import json
import os
import urllib.error
import urllib.request

GEMINI = "https://generativelanguage.googleapis.com/{v}"  # a versão vem da tabela (shared/api_versions.py); SENTIDO_GEMINI no ambiente troca (os testes)
TAKES_TASK, TASK_TEXT = "gemini-embedding-001", "task: sentence similarity | query: "  # só esse modelo aceita o tipo à parte; nos outros, vai no texto


def via_gemini(texts, key, model, timeout=20):
    """Um batchEmbedContents (até BATCH textos) → (modelo, [vetores])."""
    from ai import embeddings as E  # o de agora: cada servidor de teste carrega os módulos de novo
    from shared import api_versions, key_domains
    one = (lambda t: {"content": {"parts": [{"text": t}]}, "taskType": E.KIND}) if model == TAKES_TASK else (lambda t: {"content": {"parts": [{"text": TASK_TEXT + t}]}})
    body = {"requests": [{"model": f"models/{model}", **one(E.clean_text(t)), "outputDimensionality": E.DIM} for t in texts[:E.BATCH]]}
    base = api_versions.address("gemini", os.environ.get("SENTIDO_GEMINI") or GEMINI)
    req = urllib.request.Request(f"{base}/models/{model}:batchEmbedContents", data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with key_domains.open_with_key("google", req, timeout=timeout) as r:
            d = json.loads(r.read(20_000_000).decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise E.SemanticError("O Gemini pediu para esperar (limite da chave).", 429, E._waits(e)[0]) from e
        if e.code in (400, 401, 403):
            raise E.SemanticError(f"O Gemini recusou a chave ({e.code}). Confira a chave no Google AI Studio.", e.code) from e
        raise E.SemanticError(f"O Gemini respondeu com erro {e.code}.", e.code) from e
    except (OSError, ValueError) as e:
        raise E.SemanticError("Sem conexão com o Gemini.") from e
    vs = [x.get("values") for x in (d.get("embeddings") or []) if isinstance(x, dict)]
    if len(vs) != len(body["requests"]) or not all(isinstance(v, list) and v for v in vs):
        raise E.SemanticError("O Gemini respondeu sem os vetores.")
    return model, vs
