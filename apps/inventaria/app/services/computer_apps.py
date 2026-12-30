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
PC_NAME_MAX = 60
MOCK_PC_READ = [{"nome": "Editor Fácil"}, {"nome": "Planilha Lua"}, {"nome": "Navegador Exemplo"},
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


def pc_name(v) -> str:
    """O nome escrito: sem os espaços sobrando; vazio ou longo demais, 400."""
    name = " ".join(v.split()) if isinstance(v, str) else ""
    if not name:
        raise settings.ApiError(400, "Escreva o nome do app.")
    if len(name) > PC_NAME_MAX:
        raise settings.ApiError(400, f"Use um nome de até {PC_NAME_MAX} letras.")
    return name


def _pc_id(name: str, used_items) -> str:
    base = APP_PC + (re.sub(r"[^a-z0-9]+", "_", text.fold(name)).strip("_") or "app")
    pid, i = base, 2
    while pid in used_items:
        pid, i = f"{base}_{i}", i + 1
    return pid


def _pc_add(names: list[str], origin: str) -> list[str]:
    """Põe os apps na lista (um nome que já está, sem acento e sem maiúscula, fica de fora); devolve os ids novos."""
    now = dates.now_iso()
    with PC_LOCK:
        d = pc_read()
        seen_items = {text.fold(v["nome"]) for v in d["apps"].values()}
        new_ones = []
        for name in names:
            if text.fold(name) in seen_items:
                continue
            seen_items.add(text.fold(name))
            new_ones.append(name)
        if len(d["apps"]) + len(new_ones) > PC_MAX:
            raise settings.ApiError(400, f"A lista vai até {PC_MAX} apps do computador. Apague algum antes.")
        ids = []
        for name in new_ones:
            pid = _pc_id(name, d["apps"])
            d["apps"][pid] = {"nome": name, "adicionado": now, "origem": origin}
            ids.append(pid)
        if ids:
            files.write_json_atomic(settings.APPS_PC_FILE, d)
    return ids


def pc_new(body: dict) -> dict:
    """O Novo app: o nome escrito pela pessoa entra na lista (o mesmo nome de novo, 409)."""
    need_pc_on()
    name = pc_name(body.get("nome"))
    ids = _pc_add([name], "manual")
    if not ids:
        raise settings.ApiError(409, "Esse app já está na lista.")
    return {**news_batch.news_overview(), "id": ids[0], "nome": name}


def pc_find_prompt(message: str, photos: int) -> str:
    return "\n".join([
        "Você ajuda a montar a lista dos programas que uma família usa no computador (Windows, Mac ou Linux, no Brasil).",
        ("Nas imagens anexadas (prints da lista de programas instalados, do menu Iniciar, da barra de tarefas, da área de "
         "trabalho ou da loja de apps)" + (" e no texto abaixo" if message else "") if photos else "No texto abaixo")
        + ", liste cada programa que aparece.",
        "- nome: como o programa se chama no site dele (ex.: \"Microsoft Excel\", não \"EXCEL.EXE\"); sem a versão; sem repetir.",
        ("- sistema: true para as partes do sistema e para os drivers, as bibliotecas e os atualizadores (ex.: \"Microsoft "
        "Visual C++ Redistributable\", \"Driver de vídeo\", \"Windows Update\"); false para o resto."),
        f"No máximo {phone_apps.APPS_READ_MAX} programas. Não invente: só o que está escrito.",
        'Responda somente com um objeto JSON, sem texto antes ou depois: {"apps": [{"nome": "...", "sistema": false}]}',
    ] + (["", "Texto:", "<<<", message, ">>>"] if message else []))


def _pc_read(parsed, existing: dict) -> list[dict]:
    """Os apps que a IA leu, limpos (o id é pc.<nome>); os que já estão na lista vêm marcados."""
    item_list = parsed.get("apps") if isinstance(parsed, dict) else parsed
    names = {text.fold(v["nome"]) for v in existing.values()}
    out, seen_items = [], set()
    for x in (item_list if isinstance(item_list, list) else [])[:phone_apps.APPS_READ_MAX * 2]:
        if not isinstance(x, dict):
            continue
        name = " ".join(str(x.get("nome") or "").split())[:PC_NAME_MAX]
        if not name or text.fold(name) in seen_items:
            continue
        seen_items.add(text.fold(name))
        out.append({"id": _pc_id(name, ()), "nome": name, "pacote": "", "sistema": x.get("sistema") is True, "ja": text.fold(name) in names})
        if len(out) >= phone_apps.APPS_READ_MAX:
            break
    return out


def read_pc(body: dict) -> dict:
    """O Encontrar com IA dos apps do computador: os prints e o texto colado, para a tela escolher quais entram."""
    need_pc_on()
    requests.need_ai_on()
    res = phone_apps._read_apps_with_ai(body, pc_find_prompt, "InventarIA: encontrar apps do computador", {"apps": MOCK_PC_READ})
    return {"apps": _pc_read(res, pc_read()["apps"])}


def pc_add(body: dict) -> dict:
    """Os apps escolhidos depois do Encontrar com IA entram na lista; os que já estavam ficam como estão."""
    need_pc_on()
    item_list = body.get("apps") if isinstance(body.get("apps"), list) else []
    read_set = _pc_read({"apps": item_list}, {})
    if not read_set:
        raise settings.ApiError(400, "Escolha os apps para adicionar.")
    ids = _pc_add([x["nome"] for x in read_set], "ia")
    return {**news_batch.news_overview(), "adicionados": len(ids)}


def pc_rename(pkg: str, body: dict) -> dict:
    name = pc_name(body.get("nome"))
    with PC_LOCK:
        d = pc_read()
        if pkg not in d["apps"]:
            raise settings.ApiError(404, "App não encontrado.")
        if any(text.fold(v["nome"]) == text.fold(name) for k, v in d["apps"].items() if k != pkg):
            raise settings.ApiError(409, "Esse app já está na lista.")
        d["apps"][pkg]["nome"] = name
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
    item_list = []
    for pid, v in pcs.items():
        r = d["apps"].get(pid) if isinstance(d["apps"].get(pid), dict) else None
        item_list.append({"pacote": pid, "nome": v["nome"], **({"ia": True} if v.get("origem") == "ia" else {}), "pc": True,
                      "conferir": True, "manual": True, "pessoas": [], "res": {"at": r.get("at"), "news": r.get("news")} if r else None})
    item_list.sort(key=lambda a: text.fold(a["nome"]))
    return {"lista": item_list}
