"""As anotações do MemorIA."""
import json
import re
import urllib.request

from data import store
import settings

# -- Anotações no MemorIA: com Usar equipamentos ligado lá (MemorIA 1.86.0), o share/memoria/integracao.json leva a rota das anotações; aqui, com
# Integrações › MemorIA › Anotações na ficha ligado, a ficha de um item da casa mostra os blocos do MemorIA ligados a ele. Daqui só vai o id do item;
# nada fica guardado aqui.

MEMORIA_CORES = ("vermelho", "coral", "laranja", "ouro", "verde", "menta", "turquesa", "azul", "indigo", "lilas", "rosa", "grafite")
MEMORIA_PAPEIS = ("pautado", "quadriculado", "pontilhado", "liso")


def memoria_info() -> dict | None:
    try:
        with open(settings.MEMORIA_APP_ARQ, encoding="utf-8") as f:
            info = json.load(f)
    except (OSError, ValueError):
        return None
    ok = isinstance(info, dict) and info.get("chave") and (info.get("url") or info.get("ip_url")) and str(info.get("anotacoes") or "").startswith("/api/")
    return info if ok else None


def memoria_on() -> bool:
    return store.STORE.settings.get("memoria") is True and memoria_info() is not None


def memoria_painel() -> str | None:
    """O painel do MemorIA no Home Assistant (/app/<slug>), para o toque num bloco abrir o bloco lá."""
    p = (memoria_info() or {}).get("painel")
    return p if isinstance(p, str) and re.fullmatch(r"/app/[a-z0-9_]{1,64}", p) else None


def memoria_tela() -> str | None:
    """O endereço da tela do MemorIA no
    navegador (a tela do integracao.json de lá, MemorIA 1.98.0), para a ficha abrir a janela Nova folha de lá
    (<tela>/?novo=folha&janela=1&equipamento=<id>&nome=<nome>). Sem ela (um MemorIA de antes, ou que nunca foi aberto), None."""
    if not memoria_on():
        return None
    t = (memoria_info() or {}).get("tela")
    return t if isinstance(t, str) and re.fullmatch(r"/api/hassio_ingress/[A-Za-z0-9_-]{8,128}", t) else None


def memoria_pedir(item: str) -> dict:
    info = memoria_info()
    if not info:
        raise settings.ApiError(409, "O MemorIA não está ligado ao InventarIA. Lá, ligue Mais › Configurações › Integrações › InventarIA › Usar equipamentos.")
    sem_proxy = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    ultimo = "O MemorIA não respondeu."
    for base in (info.get("url"), info.get("ip_url")):
        if not base:
            continue
        req = urllib.request.Request(str(base).rstrip("/") + info["anotacoes"] + "?item=" + urllib.parse.quote(item),
                                     headers={"Authorization": "Bearer " + str(info["chave"]), "X-App": "InventarIA"})
        try:
            with sem_proxy.open(req, timeout=8) as r:
                out = json.loads(r.read(400_000))
            if isinstance(out, dict):
                return out
        except urllib.error.HTTPError as e:
            if e.code == 401:
                raise settings.ApiError(409, "O MemorIA recusou. Abra o MemorIA uma vez para ele gravar a chave de novo.") from None
            ultimo = "O MemorIA não aceitou o pedido. Atualize o MemorIA."
        except (OSError, ValueError):
            continue
    raise settings.ApiError(502, ultimo)


def memoria_anotacoes(out: dict) -> list:
    """Só o que a tela usa, limpo (o que vem de outro app não vai direto para a página)."""
    txt = lambda v, n: " ".join(str(v or "").split())[:n]  # noqa: E731
    idok = lambda v: v if isinstance(v, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", v) else ""  # noqa: E731
    lista = []
    for a in (out.get("anotacoes") if isinstance(out.get("anotacoes"), list) else [])[:30]:
        if not isinstance(a, dict) or not idok(a.get("bloco_id")):
            continue
        n = a.get("folhas")
        lista.append({"bloco_id": a["bloco_id"], "bloco": txt(a.get("bloco"), 80) or "Bloco",
                      "cor": a.get("cor") if a.get("cor") in MEMORIA_CORES else "",
                      "folhas": n if isinstance(n, int) and not isinstance(n, bool) and n >= 0 else 0,
                      "titulo": txt(a.get("titulo"), 120), "trecho": txt(a.get("trecho"), 160),
                      # 1.156.0 (o MemorIA 1.88.0): o texto da folha, com as linhas, para ler aqui como num caderno
                      "texto": "\n".join(" ".join(l.split()) for l in str(a.get("texto") or "").replace("\r", "").split("\n"))[:4000].strip(),
                      "atualizada": a.get("atualizada")[:10] if isinstance(a.get("atualizada"), str) and re.match(r"\d{4}-\d{2}-\d{2}", a.get("atualizada")) else "",
                      # 1.157.0 (o MemorIA 1.89.0): a folha com o papel e a letra do bloco
                      "papel": a.get("papel") if a.get("papel") in MEMORIA_PAPEIS else "pautado",
                      "letra": "normal" if a.get("letra") == "normal" else "mao",
                      "arquivado": a.get("arquivado") is True})
    return lista
