"""As novidades dos apps do celular."""
import base64
from shared import central_ia
import os
import re
import secrets
import threading
import time
import urllib.request
from datetime import datetime, timedelta

from ai import requests, usage, web_photos
from data import clean, files, restore, store
from helpers import dates, text
from integrations import home_assistant, notify, web_pages
from services import computer_apps, news, news_batch, news_settings
import settings

# ---------- Apps do celular: as novidades dos apps que a casa usa, pelo sensor Último app usado do app Home
# Assistant no Android (o pacote do app aberto; ligado em Configurações › Aplicativo complementar › Gerenciar sensores).
# O app junta, pelo histórico do Home Assistant, os apps que apareceram em cada celular; a IA escolhe os que vale
# acompanhar (fora a tela inicial, as configurações, o teclado...) e as Novidades conferem como os eletrônicos.
APPS_LOCK = threading.Lock()
PKG_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+")  # com.amazon.dee.app
APPS_SENSOR_RE = re.compile(r"sensor\.[a-z0-9_]+_(last_used_app|ultimo_app_usado|ultimo_aplicativo_usado)")
APPS_HIST_DAYS = 10  # o Home Assistant guarda 10 dias de histórico (o padrão)
APPS_READ_EVERY = 600  # de quanto em quanto tempo (s), no máximo, a tela das Novidades lê o histórico de novo
APPS_MAX = 300
MOCK_APPS = [  # sem Home Assistant (dev/run.sh e testes): apps inventados, de um celular de teste
    ("com.exemplo.casaconectada", "Casa Conectada"), ("com.exemplo.musicaja", "Música Já"), ("com.exemplo.mercadinho", "Mercadinho"),
    ("com.android.launcher3", "Tela inicial"), ("com.android.settings", "Configurações")]
MOCK_APPS_FORA = re.compile(r"launcher|systemui|settings|inputmethod|keyboard|packageinstaller|permissioncontroller|^android$")
MOCK_APP_NEWS = {"produto": "App de exemplo", "novidades": [
    {"tipo": "atualizacao", "titulo": "Novo modo de economia de bateria", "resumo": "A versão nova gasta menos bateria quando o app fica "
     "aberto em segundo plano.", "data": "2026-10-20", "fonte": "https://exemplo.com/blog/bateria", "boato": False},
    {"tipo": "outro", "titulo": "Plano família chega ao Brasil", "resumo": "Até seis pessoas na mesma assinatura.", "data": "2026-09",
     "fonte": "https://exemplo.com/planos", "boato": False}]}


def apps_enabled() -> bool:
    """Apps do celular (Configurações › Opções › Novidades): desligado de início; só com as Novidades (e a IA) ligadas."""
    return store.STORE.settings.get("news_apps") is True and news_settings.news_enabled() and requests.ai_enabled()


def apps_read() -> dict:
    d = files.read_json_ok(settings.APPS_FILE, {}) or {}
    if not isinstance(d, dict):
        d = {}
    for k in ("apps", "lido", "apagados"):  # apagados: {pacote: quando} os que a pessoa apagou da lista
        if not isinstance(d.get(k), dict):
            d[k] = {}
    return d


def _ts(v) -> float:
    try:
        return datetime.fromisoformat(str(v)).timestamp() if v else 0.0
    except (TypeError, ValueError):
        return 0.0


def apps_sensors() -> tuple[list[dict], dict]:
    """Os sensores Último app usado dos celulares e as pessoas de cada um, [{entity, pessoas}], e os estados de agora
    ({entity_id: estado}). Pelo registro do Home
    Assistant (do mobile_app, com o unique_id terminado em last_used_app: o nome da entidade muda com a língua do celular)
    e, sem o registro, pelo nome da entidade. A pessoa é a dona do rastreador do mesmo aparelho."""
    states = home_assistant.ha_request("GET", "/states", timeout=15) or []
    states = [s for s in states if isinstance(s, dict)] if isinstance(states, list) else []
    try:
        reg = home_assistant.ha_ws({"type": "config/entity_registry/list"}, timeout=15)
    except (settings.ApiError, OSError, ValueError):
        reg = None
    reg = [e for e in reg if isinstance(e, dict)] if isinstance(reg, list) else None
    found = {}  # entidade -> aparelho (o id no registro, ou o nome do aparelho tirado da entidade)
    if reg is not None:
        for e in reg:
            eid = str(e.get("entity_id") or "")
            if (e.get("platform") == "mobile_app" and str(e.get("unique_id") or "").endswith("last_used_app")
                    and eid.startswith("sensor.") and not e.get("disabled_by")):
                found[eid] = e.get("device_id") or eid
    for st in states:
        m = APPS_SENSOR_RE.fullmatch(str(st.get("entity_id") or ""))
        if m and st["entity_id"] not in found:
            found[st["entity_id"]] = st["entity_id"][7:m.start(1) - 1]  # sensor.celular_da_ana_last_used_app -> celular_da_ana
    dev_of = {str(e.get("entity_id") or ""): e.get("device_id") for e in reg or []}
    out = []
    for eid, dev in found.items():
        pessoas = []
        for st in states:
            if re.fullmatch(r"person\.[a-z0-9_]+", str(st.get("entity_id") or "")):
                a = st.get("attributes") or {}
                trackers = a.get("device_trackers") if isinstance(a.get("device_trackers"), list) else []
                if any(dev_of.get(t) == dev or str(t) == f"device_tracker.{dev}" for t in trackers):
                    pessoas.append(str(a.get("friendly_name") or st["entity_id"][7:]))
        out.append({"entity": eid, "pessoas": pessoas})
    return out, {s.get("entity_id"): s for s in states}


def _app_label(attrs) -> str:
    """O nome do app que o sensor manda junto (Label), quando vem."""
    if isinstance(attrs, dict):
        for k in ("Label", "label", "app_label", "App label"):
            if isinstance(attrs.get(k), str) and attrs[k].strip():
                return " ".join(attrs[k].split())[:80]
    return ""


def _app_seen(apps: dict, pkg: str, when: str, label: str, pessoas: list[str]):
    """Mais um uso do app: quantas vezes apareceu, em quantos dias, o último, de quem."""
    a = apps.setdefault(pkg, {"nome": "", "vezes": 0, "dias": 0, "dia": "", "primeiro": when, "ultimo": when, "pessoas": []})
    a["vezes"] += 1
    dia = (when or "")[:10]
    if dia and dia != a.get("dia"):
        a["dias"] = int(a.get("dias") or 0) + 1
        a["dia"] = dia
    if _ts(when) >= _ts(a.get("ultimo")):
        a["ultimo"] = when
    if label:
        a["nome"] = label
    for p in pessoas:
        if p not in a["pessoas"]:
            a["pessoas"].append(p)


def apps_collect(force: bool = False) -> dict:
    """Lê o histórico de cada sensor desde a última leitura (na primeira, os últimos 10 dias) e junta os apps em apps.json.
    Sem histórico (o sensor fora do registro do Home Assistant), vale o estado de agora. Sem Home Assistant (dev/run.sh),
    os apps de exemplo."""
    with APPS_LOCK:
        d = apps_read()
        if not force and time.time() - _ts(d.get("lido_em")) < APPS_READ_EVERY:
            return d
        agora = datetime.now().astimezone()
        if settings.AI_MOCK and not settings.SUPERVISOR_TOKEN:
            if not d["apps"]:
                for pkg, nome in MOCK_APPS:
                    _app_seen(d["apps"], pkg, agora.isoformat(timespec="seconds"), nome, ["Pessoa de Teste"])
            d.update(lido_em=agora.isoformat(timespec="seconds"), sensores=1,
                     celulares=[{"entity": "sensor.celular_de_teste_last_used_app", "pessoas": ["Pessoa de Teste"]}])
            files.write_json_atomic(settings.APPS_FILE, d)
            return d
        sensors, states = apps_sensors()
        for s in sensors:
            eid = s["entity"]
            desde = d["lido"].get(eid) or (agora - timedelta(days=APPS_HIST_DAYS)).isoformat(timespec="seconds")
            q = urllib.parse.urlencode({"filter_entity_id": eid, "end_time": agora.isoformat(timespec="seconds")})
            try:
                hist = home_assistant.ha_request("GET", f"/history/period/{urllib.parse.quote(desde)}?{q}", timeout=30)
            except settings.ApiError as e:
                settings.log.info("apps do celular: histórico de %s: %s", eid, e.msg)
                hist = None
            lista = hist[0] if isinstance(hist, list) and hist and isinstance(hist[0], list) else []
            if not lista and eid in states:
                lista = [states[eid]]
            for st in lista:
                pkg = str((st or {}).get("state") or "")
                when = str(st.get("last_changed") or st.get("last_updated") or "")
                if not PKG_RE.fullmatch(pkg) or _ts(when) <= _ts(desde):  # o primeiro é o de antes da leitura: já contado
                    continue
                pkg = (d.get("iguais") or {}).get(pkg, pkg)  # O mesmo app com outro pacote conta no que ficou
                if pkg in d["apagados"]:  # apagado da lista: volta só se for usado depois de apagar
                    if _ts(when) <= _ts(d["apagados"][pkg]):
                        continue
                    del d["apagados"][pkg]
                _app_seen(d["apps"], pkg, when, _app_label(st.get("attributes")), s["pessoas"])
            d["lido"][eid] = agora.isoformat(timespec="seconds")
        if len(d["apps"]) > APPS_MAX:  # os usados há mais tempo saem primeiro
            for k in sorted(d["apps"], key=lambda k: _ts(d["apps"][k].get("ultimo") or d["apps"][k].get("adicionado")))[:len(d["apps"]) - APPS_MAX]:
                del d["apps"][k]
        d.update(lido_em=agora.isoformat(timespec="seconds"), sensores=len(sensors), celulares=sensors)
        files.write_json_atomic(settings.APPS_FILE, d)
        return d


def apps_triage_prompt(apps: list[tuple[str, str]]) -> str:
    return "\n".join([
        "Você ajuda a acompanhar as novidades dos aplicativos que uma família usa no celular (Android, no Brasil).",
        "Para cada pacote abaixo, diga o nome do app como aparece na loja e se vale acompanhar as novidades dele "
        "(recursos novos, mudanças, planos e preços, fim de recurso).",
        "Não vale para as partes do sistema do celular: tela inicial, configurações, teclado, interface do sistema, instalador "
        "de apps, permissões, serviços do Google ou do fabricante que a pessoa não abre.",
        "",
        "Apps (pacote: nome, quando se sabe):",
        *[f"{p}" + (f": {n}" if n else "") for p, n in apps],
        "",
        'Responda somente com um objeto JSON, sem texto antes ou depois: {"apps": [{"pacote": "com.exemplo.app", "nome": "Nome do app", '
        '"conferir": true}]}, com todos os pacotes da lista.',
    ])


def ai_apps_triage(apps: list[tuple[str, str]]) -> dict:
    """{pacote: {"conferir", "nome"}} para cada app, numa pergunta à IA (sem busca na web) para cada bloco."""
    out = {}
    entity = requests.chat_entity()
    for k in range(0, len(apps), news.TRIAGE_CHUNK):
        part = apps[k:k + news.TRIAGE_CHUNK]
        prompt = apps_triage_prompt(part)
        with usage.AiCall("triagem_apps", "ai_task.simulado" if requests.simulado(entity) else entity, prompt) as call:
            if requests.simulado(entity):
                data = {"apps": [{"pacote": p, "nome": n or p.rsplit(".", 1)[-1].capitalize(), "conferir": not MOCK_APPS_FORA.search(p)} for p, n in part]}
                call.answer(data)
            else:
                raw = requests.ai_call_text("InventarIA: escolher apps", prompt, entity, timeout=180)
                if raw is None:
                    call.result = "formato"
                    raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
                call.answer(raw)
                try:
                    data = requests.extract_json(raw)
                except settings.ApiError:
                    call.result = "formato"
                    raise
        got = data.get("apps") if isinstance(data, dict) else data
        names = dict(part)
        for x in got if isinstance(got, list) else []:
            p = str(x.get("pacote") or x.get("package") or "") if isinstance(x, dict) else ""
            if p in names:
                out[p] = {"conferir": x.get("conferir") is True, "nome": " ".join(str(x.get("nome") or names[p] or "").split())[:80]}
        for p, n in part:  # um que a IA não devolveu fica de fora (ela vê de novo na próxima, se a pessoa não escolher antes)
            out.setdefault(p, {"conferir": False, "nome": n, "faltou": True})
    return out


def app_news_prompt(nome: str, pacote: str) -> str:
    if pacote.startswith(computer_apps.APP_PC):
        return pc_news_prompt(nome)
    return "\n".join(["Você acompanha os aplicativos de celular de uma família no Brasil.", f"Aplicativo: {nome} (Android{'' if pacote.startswith(APP_IA) else f', pacote {pacote}'})", f"Hoje é {news.news_today().isoformat()}.", "", "Use a busca na web agora.", "Procure no site e no blog oficial do app ou da empresa, na página dele na Google Play e em sites de tecnologia e de " "notícias confiáveis o que mudou nos últimos 12 meses e o que já foi anunciado para os próximos meses:", "- recursos novos e mudanças que a pessoa vai ver no app;", "- novidades do serviço do app (planos, preços, o que entra ou sai), mesmo que saiam em outro app ou no site da mesma empresa;", "- fim de um recurso, do app ou do suporte a versões antigas do Android.", *_app_news_fim("app")])


def _app_news_fim(o_que: str) -> list[str]:
    """O fim do pedido das novidades de um app, o mesmo para o celular e para o computador."""
    return [
        "Só o que vale no Brasil: deixe de fora o que é só de outro país ou só de teste fechado (beta, acesso antecipado), a não "
        "ser que diga quando chega aqui. Deixe de fora o texto genérico de atualização da loja (correções de erros e melhorias).",
        "Cada novidade precisa de uma fonte que apareceu na busca. Não invente: sem fonte, deixe de fora. "
        "Rumor ou vazamento só entra marcado como boato.",
        "Responda somente com um objeto JSON, sem texto antes ou depois:",
        f'{{"produto": "nome do {o_que}", "novidades": [{{"tipo": "atualizacao, lancamento, suporte ou outro", '
        '"titulo": "frase curta em português", "resumo": "uma ou duas frases em português", "data": "AAAA-MM-DD, AAAA-MM ou vazio", '
        '"fonte": "endereço da página", "boato": false}]}',
        f"Só as {news.NEWS_MAX} novidades mais recentes, da mais nova para a mais antiga.",
        'Se não achar nada, responda {"produto": "...", "novidades": []}.',
        'Se não conseguir usar a busca na web, responda apenas {"erro": "sem_busca"}.',
    ]


def pc_news_prompt(nome: str) -> str:
    """As novidades de um app do computador (o site e as notas de versão, não a Google Play)."""
    return "\n".join(["Você acompanha os programas de computador de uma família no Brasil.", f"Programa: {nome} (no computador: Windows, Mac ou Linux)", f"Hoje é {news.news_today().isoformat()}.", "", "Use a busca na web agora.", "Procure no site e no blog oficial do programa ou da empresa, nas notas de versão, na loja de apps do sistema e em " "sites de tecnologia e de notícias confiáveis o que mudou nos últimos 12 meses e o que já foi anunciado para os próximos meses:", "- versões novas, recursos novos e mudanças que a pessoa vai ver no programa;", "- novidades do serviço do programa (planos, preços, o que entra ou sai), mesmo que saiam no site ou no app de celular da mesma empresa;", "- fim de um recurso, do programa ou do suporte a uma versão do Windows, do Mac ou do Linux;", "- falhas de segurança corrigidas que pedem atualizar o programa.", *_app_news_fim("programa")])


def ai_find_app_news(nome: str, pacote: str, entity: str) -> dict:
    if requests.simulado(entity) and not os.environ.get("INV_MOCK_NEWS"):
        with usage.AiCall("novidades_app", "ai_task.simulado", app_news_prompt(nome, pacote)) as call:
            time.sleep(0.2)
            call.answer(MOCK_APP_NEWS)
        return news.news_clean(MOCK_APP_NEWS)
    return news.ai_find_news(nome, "", entity, prompt=app_news_prompt(nome, pacote), task="InventarIA: novidades de app", kind="novidades_app")


def celular_nome(s: dict) -> str:
    """Um celular com o sensor, para a tela: as pessoas dele ("Ana e Beto") ou, sem pessoa, o nome do aparelho."""
    p = [str(x) for x in s.get("pessoas") or [] if x] if isinstance(s, dict) else []
    if p:
        return p[0] if len(p) == 1 else f"{', '.join(p[:-1])} e {p[-1]}"
    e = str((s or {}).get("entity") or "") if isinstance(s, dict) else ""
    return re.sub(r"_(last_used_app|ultimo_app_usado|ultimo_aplicativo_usado)$", "", e[7:]).replace("_", " ") or "um celular"


def app_name(pkg: str, apps: dict | None = None, tri: dict | None = None, nomes: dict | None = None) -> str:
    """O nome do app: o que a pessoa deu (Renomear, 1.66.0), o que a IA deu, o que o sensor mandou ou o fim do pacote."""
    t = (tri or {}).get(pkg) or {}
    a = (apps or {}).get(pkg) or {}
    return str((nomes or {}).get(pkg) or "") or t.get("nome") or a.get("nome") or pkg.rsplit(".", 1)[-1]


def app_remove(pkg: str) -> dict:
    """Apagar um app de Apps detectados, com o que foi achado dele, a escolha e o nome dado. Volta se for usado de
    novo no celular depois de apagar (o sensor) ou adicionado de novo (Encontrar apps com IA). Um app do
    computador sai da lista dele."""
    if pkg.startswith(computer_apps.APP_PC):
        computer_apps.need_pc_on()
        return computer_apps.pc_remove(pkg)
    need_apps_on()
    with APPS_LOCK:
        d = apps_read()
        if pkg not in d["apps"]:
            raise settings.ApiError(404, "App não encontrado.")
        del d["apps"][pkg]
        d["apagados"][pkg] = dates.now_iso()
        for k in sorted(d["apagados"], key=lambda k: str(d["apagados"][k]))[:max(0, len(d["apagados"]) - APPS_MAX)]:
            del d["apagados"][k]  # os mais antigos saem (no máximo APPS_MAX lembrados)
        files.write_json_atomic(settings.APPS_FILE, d)
    with news.NEWS_LOCK:
        n = news.news_read()
        for k in ("apps", "apps_triagem", "apps_nomes"):
            n[k].pop(pkg, None)
        files.write_json_atomic(settings.NEWS_FILE, n)
    return news_batch.news_overview()


def app_rename(body: dict) -> dict:
    """Renomear um app (o nome vale na tela, nas buscas da IA e nos avisos); vazio volta ao nome de antes. Fica
    mesmo depois de Limpar novidades. Um app do computador muda o nome da lista dele."""
    pkg = str(body.get("pacote") or "")
    if pkg.startswith(computer_apps.APP_PC):
        computer_apps.need_pc_on()
        return computer_apps.pc_rename(pkg, body)
    need_apps_on()
    if pkg not in apps_read()["apps"]:
        raise settings.ApiError(404, "App não encontrado.")
    nome = " ".join(str(body.get("nome") or "").split())
    if len(nome) > 60:
        raise settings.ApiError(400, "Use um nome de até 60 letras.")
    with news.NEWS_LOCK:
        d = news.news_read()
        if nome:
            d["apps_nomes"][pkg] = nome
        else:
            d["apps_nomes"].pop(pkg, None)
        files.write_json_atomic(settings.NEWS_FILE, d)
    return news_batch.news_overview()


def apps_dedupe() -> bool:
    """Um app só por nome. Dois pacotes com o mesmo nome (o que a IA achou num print e o que o celular usa de
    verdade, ou duas versões do mesmo app) viram um: fica o visto no celular e, entre eles, o usado por último; ele leva os
    usos, as pessoas, o nome dado, a escolha e as novidades do outro. O pacote que saiu fica em `iguais`, e um uso dele
    depois conta no que ficou (não volta repetido)."""
    n = news.news_read()
    with APPS_LOCK:
        a = apps_read()
        grupos = {}
        for pkg in a["apps"]:
            grupos.setdefault(text.fold(app_name(pkg, a["apps"], n["apps_triagem"], n["apps_nomes"])), []).append(pkg)
        trocas = {}
        for pkgs in grupos.values():
            if len(pkgs) < 2:
                continue
            pkgs.sort(key=lambda p: (a["apps"][p].get("origem") != "ia", _ts(a["apps"][p].get("ultimo") or a["apps"][p].get("adicionado"))), reverse=True)
            fica, *sai = pkgs
            f = a["apps"][fica]
            for p in sai:
                v = a["apps"].pop(p)
                f["vezes"] = int(f.get("vezes") or 0) + int(v.get("vezes") or 0)
                f["dias"] = max(int(f.get("dias") or 0), int(v.get("dias") or 0))
                if _ts(v.get("ultimo")) > _ts(f.get("ultimo")):
                    f["ultimo"] = v["ultimo"]
                if v.get("primeiro") and (not f.get("primeiro") or _ts(v["primeiro"]) < _ts(f["primeiro"])):
                    f["primeiro"] = v["primeiro"]
                f["pessoas"] = list(dict.fromkeys([*(f.get("pessoas") or []), *(v.get("pessoas") or [])]))
                trocas[p] = fica
        if not trocas:
            return False
        a.setdefault("iguais", {}).update(trocas)
        files.write_json_atomic(settings.APPS_FILE, a)
    with news.NEWS_LOCK:
        n = news.news_read()
        for p, fica in trocas.items():
            for k in ("apps", "apps_triagem", "apps_nomes", "apps_apagadas"):
                if p not in n.get(k, {}):
                    continue
                v = n[k].pop(p)
                atual = n[k].get(fica)
                melhor = (atual is None
                          or (k == "apps_triagem" and isinstance(v, dict) and v.get("manual") and not (atual or {}).get("manual"))
                          or (k == "apps" and _ts((v or {}).get("at")) > _ts((atual or {}).get("at"))))
                if melhor:
                    n[k][fica] = v
        files.write_json_atomic(settings.NEWS_FILE, n)
    return True


def apps_overview(collect: bool = True) -> dict:
    """Os apps para a tela das Novidades: [{pacote, nome, pessoas, ultimo, conferir (da IA ou da pessoa; None se ainda não
    viu), manual, res}], e quantos sensores achou na última leitura."""
    if collect:
        try:
            apps_collect()
        except settings.ApiError as e:
            settings.log.info("apps do celular: %s", e.msg)
    apps_dedupe()
    a = apps_read()
    d = news.news_read()
    tri, res = d["apps_triagem"], d["apps"]
    lista = []
    for pkg, v in a["apps"].items():
        t = tri.get(pkg) if isinstance(tri.get(pkg), dict) else {}
        r = res.get(pkg) if isinstance(res.get(pkg), dict) else None
        lista.append({"pacote": pkg, "nome": app_name(pkg, a["apps"], tri, d["apps_nomes"]), **({"renomeado": True} if d["apps_nomes"].get(pkg) else {}), "pessoas": v.get("pessoas") or [], "ultimo": v.get("ultimo") or None,
                      **({"ia": True} if v.get("origem") == "ia" else {}),
                      "conferir": t.get("conferir") if "conferir" in t and not t.get("faltou") else None, "manual": bool(t.get("manual")),
                      "res": {"at": r.get("at"), "news": r.get("news")} if r else None})
    return {"sensores": a.get("sensores"), "lido_em": a.get("lido_em"), "lista": lista,
            "celulares": [celular_nome(c) for c in a.get("celulares") or [] if isinstance(c, dict)]}


def apps_selected(d: dict, apps: dict) -> list[str]:
    """Os apps que as Novidades conferem: os que a IA ou a pessoa escolheu e os que já foram conferidos."""
    return [p for p in apps if (d["apps_triagem"].get(p) or {}).get("conferir") or p in d["apps"]]


def apps_triage_pending(job: dict | None = None):
    """A IA escolhe os apps que ainda não viu (uma pergunta só, sem busca na web); a escolha da pessoa fica."""
    apps = apps_read()["apps"]
    d = news.news_read()
    nao = [p for p in apps if not isinstance(d["apps_triagem"].get(p), dict) or d["apps_triagem"][p].get("faltou")]
    if not nao:
        return
    if job is not None:
        job["msg"] = "A IA está escolhendo os apps…"
    got = ai_apps_triage([(p, apps[p].get("nome") or "") for p in nao])
    with news.NEWS_LOCK:
        d = news.news_read()
        for p, v in got.items():
            if not (d["apps_triagem"].get(p) or {}).get("manual"):
                d["apps_triagem"][p] = v
        files.write_json_atomic(settings.NEWS_FILE, d)


def app_news_save(pkg: str, found: dict, gen: int | None = None):
    with news.NEWS_LOCK:
        if gen is not None and gen != news.NEWS_GEN["apps"]:
            return  # limpou depois que a busca começou
        d = news.news_read()
        d["apps"][pkg] = {"at": dates.now_iso(), "news": found}
        files.write_json_atomic(settings.NEWS_FILE, d)


def need_apps_on():
    news_settings.need_news_on()
    if not apps_enabled():
        raise settings.ApiError(409, "Os apps do celular estão desligados. Para usar, ligue em Mais › Configurações › Opções.")


def _app_news_job_run(jid: str, pkg: str, nome: str, entity: str):
    job = web_pages.WEB_JOBS[jid]
    gen = news.NEWS_GEN["apps"]
    try:
        found = ai_find_app_news(nome, pkg, entity)
        if not job.get("cancelled"):
            found = news.news_mark((news.news_read()["apps"].get(pkg) or {}).get("news"), found, fora=news.app_news_fora(pkg))
            app_news_save(pkg, found, gen)
            job.update(stage="done", msg="", news=found)
    except settings.ApiError as e:
        job.update(stage="error", msg=e.msg)
    except Exception:  # noqa: BLE001
        settings.log.exception("novidades de app")
        job.update(stage="error", msg="Não consegui buscar agora. Tente de novo em instantes.")


def app_news_job_start(body: dict) -> dict:
    """Conferir um app (a janela dele em Mais › Novidades): um deixado de fora conferido passa para a lista. Também um app do computador."""
    pkg = str(body.get("pacote") or "")
    if pkg.startswith(computer_apps.APP_PC):
        computer_apps.need_pc_on()
        pcs = computer_apps.pc_read()["apps"]
        if pkg not in pcs:
            raise settings.ApiError(404, "App não encontrado.")
        nome = pcs[pkg]["nome"]
    else:
        need_apps_on()
        apps = apps_read()["apps"]
        if pkg not in apps:
            raise settings.ApiError(404, "App não encontrado.")
        d = news.news_read()
        nome = app_name(pkg, apps, d["apps_triagem"], d["apps_nomes"])
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    web_pages.web_jobs_cleanup()
    jid = secrets.token_hex(8)
    with web_pages.WEB_LOCK:
        web_pages.WEB_JOBS[jid] = {"stage": "busy", "msg": "Procurando novidades…", "results": [], "news": None, "at": time.time(), "kind": "novidades"}
    threading.Thread(target=_app_news_job_run, args=(jid, pkg, nome, web_photos.search_entity()), daemon=True).start()
    return {"id": jid}


# Encontrar apps com IA: a pessoa manda prints da lista de apps do celular (ou cola os nomes); a IA lê os apps, a tela mostra para escolher e os
# escolhidos entram em Apps detectados, acompanhados, como se o sensor tivesse visto
APP_IA = "ia."  # o id do app achado pela IA sem o pacote: ia.<nome>
APPS_LER_FOTOS = 6
APPS_LER_MAX = 60
MOCK_APPS_LIDOS = [{"nome": "Casa Conectada", "pacote": "com.exemplo.casaconectada"}, {"nome": "Banco Lua", "pacote": "com.exemplo.bancolua"},
                   {"nome": "Mapa Fácil", "pacote": ""}, {"nome": "Configurações", "pacote": "com.android.settings", "sistema": True}]


def apps_find_prompt(texto: str, fotos: int) -> str:
    return "\n".join([
        "Você ajuda a montar a lista dos aplicativos que uma família usa no celular (Android, no Brasil).",
        ("Nas imagens anexadas (prints da lista de apps, da tela inicial, da Google Play ou das configurações do celular)"
         + (" e no texto abaixo" if texto else "") if fotos else "No texto abaixo") + ", liste cada aplicativo que aparece.",
        "- nome: como aparece na loja (ex.: \"Amazon Alexa\", não \"Alexa\" se a loja chama de outro jeito); sem repetir.",
        "- pacote: o nome do pacote na Google Play (ex.: com.amazon.dee.app) só se tiver certeza; senão, vazio.",
        "- sistema: true para as partes do sistema do celular (tela inicial, configurações, câmera, galeria, relógio, telefone, "
        "mensagens do sistema, teclado, loja de apps); false para o resto.",
        f"No máximo {APPS_LER_MAX} apps. Não invente: só o que está escrito.",
        'Responda somente com um objeto JSON, sem texto antes ou depois: {"apps": [{"nome": "...", "pacote": "", "sistema": false}]}',
    ] + (["", "Texto:", "<<<", texto, ">>>"] if texto else []))


def _apps_lidos(parsed, existentes: dict) -> list[dict]:
    """Os apps que a IA leu, limpos: o id é o pacote (quando ela deu um que parece de verdade) ou ia.<nome>; os que já estão
    em Apps detectados (pelo pacote ou pelo nome) vêm marcados."""
    lista = parsed.get("apps") if isinstance(parsed, dict) else parsed
    nomes = {text.fold(v.get("nome") or ""): k for k, v in existentes.items() if v.get("nome")}
    out, vistos = [], set()
    for x in (lista if isinstance(lista, list) else [])[:APPS_LER_MAX * 2]:
        if not isinstance(x, dict):
            continue
        nome = " ".join(str(x.get("nome") or "").split())[:60]
        if not nome:
            continue
        pac = str(x.get("pacote") or "").strip()[:150]
        pac = pac if PKG_RE.fullmatch(pac) and not pac.startswith(APP_IA) else ""
        aid = pac or APP_IA + (re.sub(r"[^a-z0-9]+", "_", text.fold(nome)).strip("_") or "app")
        if aid in vistos or text.fold(nome) in {text.fold(o["nome"]) for o in out}:
            continue
        vistos.add(aid)
        ja = aid in existentes or text.fold(nome) in nomes
        out.append({"id": aid, "nome": nome, "pacote": pac, "sistema": x.get("sistema") is True, "ja": ja})
        if len(out) >= APPS_LER_MAX:
            break
    return out


def apps_ler(body: dict) -> dict:
    """Lê os prints (até 6, JPG ou PNG em base64) e o texto colado: os apps para a tela escolher."""
    news_settings.need_news_on()
    need_apps_on()
    requests.need_ai_on()
    res = _ler_apps_com_ia(body, apps_find_prompt, "InventarIA: encontrar apps", {"apps": MOCK_APPS_LIDOS})
    return {"apps": _apps_lidos(res, apps_read()["apps"])}


def _ler_apps_com_ia(body: dict, prompt_de, tarefa: str, simulado: dict):
    """Os prints (até 6, JPG ou PNG em base64) e o texto colado vão para a IA com o pedido de `prompt_de(texto, fotos)`; devolve o JSON que ela
    respondeu (no computador, `simulado`). O mesmo para os apps do computador."""
    texto = clean.text(body.get("texto"), 4000, "texto")
    fotos = body.get("fotos") if isinstance(body.get("fotos"), list) else []
    if len(fotos) > APPS_LER_FOTOS:
        raise settings.ApiError(400, f"No máximo {APPS_LER_FOTOS} prints de cada vez.")
    imgs = []
    for f in fotos:
        raw = str(f or "")
        try:
            dado = base64.b64decode(raw.split(",", 1)[1] if raw.startswith("data:") else raw, validate=True)
        except (ValueError, TypeError):
            raise settings.ApiError(400, "Um dos prints não abriu. Use JPG ou PNG.") from None
        tipo = "image/jpeg" if dado[:3] == b"\xff\xd8\xff" else "image/png" if dado[:8] == b"\x89PNG\r\n\x1a\n" else ""
        if not tipo or len(dado) > 8 * 1024 * 1024:
            raise settings.ApiError(400, "Um dos prints não abriu. Use JPG ou PNG, até 8 MB.")
        imgs.append((dado, tipo))
    if not imgs and not texto:
        raise settings.ApiError(400, "Escolha os prints ou cole os nomes dos apps.")
    prompt = prompt_de(texto, len(imgs))
    entity = requests.photo_entity()
    if settings.AI_MOCK and not central_ia.eh_central(entity):  # a IA simulada (simulado aqui é a resposta de exemplo)
        with usage.AiCall("apps", "ai_task.simulado", prompt, images=len(imgs)) as call:
            time.sleep(0.6)
            call.answer(simulado)
        return simulado
    if imgs and not os.path.isdir(settings.MEDIA_ROOT) and not central_ia.eh_central(entity):
        raise settings.ApiError(500, restore.SEM_MIDIA)
    with usage.AiCall("apps", entity, prompt, images=len(imgs)) as call:
        data = requests.ia_gerar(tarefa, prompt, entity, imgs)
        if data is None:
            call.result = "formato"
            raise settings.ApiError(502, "A IA não devolveu resposta. Tente de novo.")
        call.answer(data)
        try:
            parsed = requests.extract_json(data)
        except settings.ApiError:
            call.result = "formato"
            raise
    return parsed


def apps_adicionar(body: dict, user_id: str = "") -> dict:
    """Os apps escolhidos entram em Apps detectados (de quem está na tela), acompanhados; os que já estavam ficam como estão."""
    need_apps_on()
    lista = body.get("apps") if isinstance(body.get("apps"), list) else []
    lidos = _apps_lidos({"apps": lista}, {})
    if not lidos:
        raise settings.ApiError(400, "Escolha os apps para adicionar.")
    eu = notify.my_person(user_id) if settings.SUPERVISOR_TOKEN or settings.AI_MOCK else None
    pessoa = [eu["name"]] if eu and eu.get("name") else []
    agora = dates.now_iso()
    novos = []
    with APPS_LOCK:
        d = apps_read()
        # O mesmo nome em qualquer lugar (o que a pessoa deu, o da IA ou o do celular) é o mesmo app
        nt = news.news_read()
        nomes = {text.fold(app_name(k, d["apps"], nt["apps_triagem"], nt["apps_nomes"])): k for k in d["apps"]}
        for x in lidos:
            if x["id"] in d["apps"] or text.fold(x["nome"]) in nomes:
                continue
            d["apagados"].pop(x["id"], None)  # adicionado de novo pela pessoa
            d["apps"][x["id"]] = {"nome": x["nome"], "vezes": 0, "dias": 0, "dia": "", "primeiro": agora, "ultimo": "",
                                  "pessoas": pessoa, "origem": "ia", "adicionado": agora}
            novos.append(x)
        files.write_json_atomic(settings.APPS_FILE, d)
    with news.NEWS_LOCK:
        n = news.news_read()
        for x in novos:
            n["apps_triagem"][x["id"]] = {"conferir": True, "nome": x["nome"], "manual": True}
        files.write_json_atomic(settings.NEWS_FILE, n)
    return {**news_batch.news_overview(), "adicionados": len(novos)}


def app_choice(body: dict) -> dict:
    """Acompanhar ou Deixar de fora um app (a escolha da pessoa vale sobre a da IA). Deixado de fora, sai o que já foi achado."""
    pkg = str(body.get("pacote") or "")
    if pkg.startswith(computer_apps.APP_PC):
        raise settings.ApiError(400, "Para tirar um app do computador, apague ele.")
    need_apps_on()
    apps = apps_read()["apps"]
    if pkg not in apps:
        raise settings.ApiError(404, "App não encontrado.")
    if not isinstance(body.get("acompanhar"), bool):
        raise settings.ApiError(400, "Diga se é para acompanhar o app.")
    with news.NEWS_LOCK:
        d = news.news_read()
        d["apps_triagem"][pkg] = {"conferir": body["acompanhar"], "nome": app_name(pkg, apps, d["apps_triagem"]), "manual": True}
        if not body["acompanhar"]:
            d["apps"].pop(pkg, None)
        files.write_json_atomic(settings.NEWS_FILE, d)
    return news_batch.news_overview()
