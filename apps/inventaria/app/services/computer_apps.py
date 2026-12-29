"""As novidades dos apps do computador."""
import re
import threading

from ai import requests_inventaria as requests
from data import files, store
from helpers import dates, text_inventaria as text
from services import news, news_batch, news_settings, phone_apps
import settings

# A lista que a pessoa escreve ou que a IA lê dos prints, em /data/apps_pc.json; as novidades ficam com as dos apps do celular (pc.<nome>)
APP_PC = "pc."
PC_LOCK = threading.Lock()
PC_MAX = 200
PC_NOME_MAX = 60
MOCK_PC_LIDOS = [{"nome": "Editor Fácil"}, {"nome": "Planilha Lua"}, {"nome": "Navegador Exemplo"},
                 {"nome": "Atualizador do sistema", "sistema": True}]


def pc_enabled() -> bool:
    return store.STORE.settings.get("news_pc") is True and news_settings.news_enabled() and requests.ai_enabled()


def need_pc_on():
    news_settings.need_news_on()
    if not pc_enabled():
        raise settings.ApiError(409, "Os apps do computador estão desligados. Para usar, ligue em Mais › Configurações › Opções.")


def pc_read() -> dict:
    d = files.read_json_ok(settings.APPS_PC_FILE, {}) or {}
    apps = d.get("apps") if isinstance(d, dict) and isinstance(d.get("apps"), dict) else {}
    return {"apps": {k: v for k, v in apps.items() if isinstance(k, str) and k.startswith(APP_PC) and phone_apps.PKG_RE.fullmatch(k)
                     and isinstance(v, dict) and isinstance(v.get("nome"), str) and v["nome"].strip()}}


def pc_nome(v) -> str:
    """O nome escrito: sem os espaços sobrando; vazio ou longo demais, 400."""
    nome = " ".join(v.split()) if isinstance(v, str) else ""
    if not nome:
        raise settings.ApiError(400, "Escreva o nome do app.")
    if len(nome) > PC_NOME_MAX:
        raise settings.ApiError(400, f"Use um nome de até {PC_NOME_MAX} letras.")
    return nome


def _pc_id(nome: str, usados) -> str:
    base = APP_PC + (re.sub(r"[^a-z0-9]+", "_", text.fold(nome)).strip("_") or "app")
    pid, i = base, 2
    while pid in usados:
        pid, i = f"{base}_{i}", i + 1
    return pid


def _pc_add(nomes: list[str], origem: str) -> list[str]:
    """Põe os apps na lista (um nome que já está, sem acento e sem maiúscula, fica de fora); devolve os ids novos."""
    agora = dates.now_iso()
    with PC_LOCK:
        d = pc_read()
        vistos = {text.fold(v["nome"]) for v in d["apps"].values()}
        novos = []
        for nome in nomes:
            if text.fold(nome) in vistos:
                continue
            vistos.add(text.fold(nome))
            novos.append(nome)
        if len(d["apps"]) + len(novos) > PC_MAX:
            raise settings.ApiError(400, f"A lista vai até {PC_MAX} apps do computador. Apague algum antes.")
        ids = []
        for nome in novos:
            pid = _pc_id(nome, d["apps"])
            d["apps"][pid] = {"nome": nome, "adicionado": agora, "origem": origem}
            ids.append(pid)
        if ids:
            files.write_json_atomic(settings.APPS_PC_FILE, d)
    return ids


def pc_novo(body: dict) -> dict:
    """O Novo app: o nome escrito pela pessoa entra na lista (o mesmo nome de novo, 409)."""
    need_pc_on()
    nome = pc_nome(body.get("nome"))
    ids = _pc_add([nome], "manual")
    if not ids:
        raise settings.ApiError(409, "Esse app já está na lista.")
    return {**news_batch.news_overview(), "id": ids[0], "nome": nome}


def pc_find_prompt(texto: str, fotos: int) -> str:
    return "\n".join([
        "Você ajuda a montar a lista dos programas que uma família usa no computador (Windows, Mac ou Linux, no Brasil).",
        ("Nas imagens anexadas (prints da lista de programas instalados, do menu Iniciar, da barra de tarefas, da área de "
         "trabalho ou da loja de apps)" + (" e no texto abaixo" if texto else "") if fotos else "No texto abaixo")
        + ", liste cada programa que aparece.",
        "- nome: como o programa se chama no site dele (ex.: \"Microsoft Excel\", não \"EXCEL.EXE\"); sem a versão; sem repetir.",
        ("- sistema: true para as partes do sistema e para os drivers, as bibliotecas e os atualizadores (ex.: \"Microsoft "
        "Visual C++ Redistributable\", \"Driver de vídeo\", \"Windows Update\"); false para o resto."),
        f"No máximo {phone_apps.APPS_LER_MAX} programas. Não invente: só o que está escrito.",
        'Responda somente com um objeto JSON, sem texto antes ou depois: {"apps": [{"nome": "...", "sistema": false}]}',
    ] + (["", "Texto:", "<<<", texto, ">>>"] if texto else []))


def _pc_lidos(parsed, existentes: dict) -> list[dict]:
    """Os apps que a IA leu, limpos (o id é pc.<nome>); os que já estão na lista vêm marcados."""
    lista = parsed.get("apps") if isinstance(parsed, dict) else parsed
    nomes = {text.fold(v["nome"]) for v in existentes.values()}
    out, vistos = [], set()
    for x in (lista if isinstance(lista, list) else [])[:phone_apps.APPS_LER_MAX * 2]:
        if not isinstance(x, dict):
            continue
        nome = " ".join(str(x.get("nome") or "").split())[:PC_NOME_MAX]
        if not nome or text.fold(nome) in vistos:
            continue
        vistos.add(text.fold(nome))
        out.append({"id": _pc_id(nome, ()), "nome": nome, "pacote": "", "sistema": x.get("sistema") is True, "ja": text.fold(nome) in nomes})
        if len(out) >= phone_apps.APPS_LER_MAX:
            break
    return out


def pc_ler(body: dict) -> dict:
    """O Encontrar com IA dos apps do computador: os prints e o texto colado, para a tela escolher quais entram."""
    need_pc_on()
    requests.need_ai_on()
    res = phone_apps._ler_apps_com_ia(body, pc_find_prompt, "InventarIA: encontrar apps do computador", {"apps": MOCK_PC_LIDOS})
    return {"apps": _pc_lidos(res, pc_read()["apps"])}


def pc_adicionar(body: dict) -> dict:
    """Os apps escolhidos depois do Encontrar com IA entram na lista; os que já estavam ficam como estão."""
    need_pc_on()
    lista = body.get("apps") if isinstance(body.get("apps"), list) else []
    lidos = _pc_lidos({"apps": lista}, {})
    if not lidos:
        raise settings.ApiError(400, "Escolha os apps para adicionar.")
    ids = _pc_add([x["nome"] for x in lidos], "ia")
    return {**news_batch.news_overview(), "adicionados": len(ids)}


def pc_rename(pkg: str, body: dict) -> dict:
    nome = pc_nome(body.get("nome"))
    with PC_LOCK:
        d = pc_read()
        if pkg not in d["apps"]:
            raise settings.ApiError(404, "App não encontrado.")
        if any(text.fold(v["nome"]) == text.fold(nome) for k, v in d["apps"].items() if k != pkg):
            raise settings.ApiError(409, "Esse app já está na lista.")
        d["apps"][pkg]["nome"] = nome
        files.write_json_atomic(settings.APPS_PC_FILE, d)
    return news_batch.news_overview()


def pc_remove(pkg: str) -> dict:
    """Apagar um app do computador: sai da lista, com as novidades achadas dele."""
    with PC_LOCK:
        d = pc_read()
        if pkg not in d["apps"]:
            raise settings.ApiError(404, "App não encontrado.")
        del d["apps"][pkg]
        files.write_json_atomic(settings.APPS_PC_FILE, d)
    with news.NEWS_LOCK:
        n = news.news_read()
        for k in ("apps", "apps_apagadas"):
            n[k].pop(pkg, None)
        files.write_json_atomic(settings.NEWS_FILE, n)
    return news_batch.news_overview()


def pc_overview() -> dict:
    """Os apps do computador para a tela das Novidades, pelo nome: [{pacote (o id), nome, ia?, pc, conferir, manual, res}]."""
    pcs, d = pc_read()["apps"], news.news_read()
    lista = []
    for pid, v in pcs.items():
        r = d["apps"].get(pid) if isinstance(d["apps"].get(pid), dict) else None
        lista.append({"pacote": pid, "nome": v["nome"], **({"ia": True} if v.get("origem") == "ia" else {}), "pc": True,
                      "conferir": True, "manual": True, "pessoas": [], "res": {"at": r.get("at"), "news": r.get("news")} if r else None})
    lista.sort(key=lambda a: text.fold(a["nome"]))
    return {"lista": lista}
