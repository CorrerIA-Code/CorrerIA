"""As novidades de cada equipamento: procurar, guardar e apagar."""
import os
import re
import threading
import time
from datetime import datetime, timedelta

from ai import requests_inventaria as requests, usage, web_photos
from data import files, restore, store
from helpers import dates, text_inventaria as text
from integrations import web_pages
from services import computer_apps, enabled, news_batch, news_settings, phone_apps
import settings
from services import jobs

# ---------------------------------------------------------------------------
# Novidades do produto: a IA com busca na web procura atualizações, lançamentos, modelo novo, recalls e fim de
# suporte de um item. Mesmo jeito da busca de fotos (um trabalho em segundo plano, com a mesma IA de busca).

NEWS_KINDS = ("atualizacao", "lancamento", "sucessor", "recall", "suporte", "outro")
NEWS_MAX = 3  # só as mais recentes
MOCK_NEWS = {"produto": "Produto de exemplo", "novidades": [
    {"tipo": "atualizacao", "titulo": "Atualização de firmware com correções de conexão", "resumo": "O fabricante liberou uma versão nova "
     "do firmware, que melhora a reconexão ao Wi-Fi.", "data": "2026-09-12", "fonte": "https://exemplo.com/firmware", "boato": False},
    {"tipo": "sucessor", "titulo": "Modelo novo da mesma linha anunciado", "resumo": "A nova geração chega com mais brilho e menor consumo.",
     "data": "2026-10", "fonte": "https://exemplo.com/lancamento", "boato": False},
    {"tipo": "lancamento", "titulo": "Versão com Matter pode chegar no próximo ano", "resumo": "Sites de tecnologia falam de uma versão "
     "compatível com Matter; o fabricante não confirmou.", "data": "", "fonte": "https://exemplo.com/rumor", "boato": True},
]}


def news_prompt(name: str, details: str) -> str:
    links = re.findall(r"https?://[^\s<>\"']+", details or "")
    return "\n".join(filter(None, [
        "Você acompanha os equipamentos e objetos de uma casa no Brasil.",
        f"Produto: {name}",
        f"Detalhes: {details}" if details else "",
        f"Hoje é {news_today().isoformat()}.",
        "",
        "Use a busca na web agora.",
        f"Abra primeiro a página indicada nos detalhes ({', '.join(links[:2])})." if links else "",
        # A busca comum não acha o firmware: ele fica na página de suporte do fabricante, nos downloads, e às vezes só na do mesmo modelo em
        # outro país (o código muda um pouco por região)
        ("Comece pela página de suporte do fabricante para este modelo, na parte de downloads ou de software (manuais e downloads, "
        "firmware, atualização de software): cada arquivo de firmware ou de atualização do sistema com data nos últimos 12 meses "
        "é uma atualização (no título, a versão; a data é a do arquivo; a fonte é a página de suporte). O mesmo aparelho costuma "
        "ter um código um pouco diferente em cada país (mudam as letras do começo ou do fim): se a página do Brasil não mostrar "
        "os arquivos, procure a do mesmo modelo em outro país."),
        ("Depois procure, no site do fabricante e em sites de tecnologia e de notícias confiáveis, "
        "o que saiu nos últimos 12 meses e o que já foi anunciado para os próximos meses sobre este produto:"),
        "- atualizações de firmware, software ou aplicativo;",
        "- modelo novo ou sucessor;",
        "- lançamentos anunciados da mesma linha;",
        ("- recall deste modelo: só quando o fabricante ou um órgão (como a Senacon) chama o produto de volta para troca, conserto ou reembolso. "
        "Falha de segurança corrigida por atualização é atualizacao, não recall;"),
        "- fim de suporte ou de atualizações.",
        ("Cada novidade precisa de uma fonte que apareceu na busca. Não invente: sem fonte, deixe de fora. "
        "Rumor ou vazamento só entra marcado como boato."),
        "Responda somente com um objeto JSON, sem texto antes ou depois:",
        ('{"produto": "nome do produto que você identificou", "novidades": [{"tipo": "atualizacao, lancamento, sucessor, recall, suporte ou outro", '
        '"titulo": "frase curta em português", "resumo": "uma ou duas frases em português", "data": "AAAA-MM-DD, AAAA-MM ou vazio", '
        '"fonte": "endereço da página", "boato": false}]}'),
        f"Só as {NEWS_MAX} novidades mais recentes, da mais nova para a mais antiga.",
        'Se não achar nada, responda {"produto": "...", "novidades": []}.',
        'Se não conseguir usar a busca na web, responda apenas {"erro": "sem_busca"}.',
    ]))


# "recall" só fica quando o texto fala de recall de verdade (chamar de volta, lote afetado, órgão do consumidor, risco);
# a IA marcava recall em atualização de segurança e em notícia comum. O resto vira atualização ou outro.
RECALL_WORDS = re.compile(r"recall|chamamento|convoca|recolhiment|recolher|senacon|cpsc|devolu|reembols|\blotes?\b|"
                          r"risco de (incendio|choque|queimadura|explosao|ferimento)|pegar fogo")
UPDATE_WORDS = re.compile(r"firmware|software|atualiza|patch|versao|aplicativo|corrig")  # falha só anunciada, sem correção: outro


def news_today():
    """Hoje (INV_HOJE fixa a data nos testes)."""
    try:
        return datetime.strptime(os.environ.get("INV_HOJE", ""), "%Y-%m-%d").date()
    except ValueError:
        return datetime.now().date()


def news_recent(date: str) -> bool:
    """Dos últimos 12 meses (ou sem data). "2023" e "2023-09" valem pelo fim do ano e do mês."""
    if not date:
        return True
    y, m, d = ([*date.split("-"), "", ""])[:3]
    try:
        y = int(y)
        m = int(m) if m else 12
        end = datetime(y, m, int(d)).date() if d else (datetime(y + (m == 12), m % 12 + 1, 1).date() - timedelta(days=1))
    except ValueError:
        return True
    return end >= news_today() - timedelta(days=365)


def news_kind(kind, title: str = "", summary: str = "") -> str:
    kind = text.fold(str(kind or "")).strip()
    kind = kind if kind in NEWS_KINDS else "outro"
    if kind == "recall":
        txt = text.fold(f"{title or ''} {summary or ''}")
        if not RECALL_WORDS.search(txt):
            kind = "atualizacao" if UPDATE_WORDS.search(txt) else "outro"
    return kind


def news_clean(data) -> dict:
    """O que a IA achou, conferido: só com fonte (http ou https), tipo conhecido, data no formato certo, sem repetidas."""
    if not isinstance(data, dict):
        data = {}
    raw = data.get("novidades") or data.get("news") or []
    out, seen = [], set()
    for n in raw if isinstance(raw, list) else []:
        if not isinstance(n, dict):
            continue
        title = " ".join(str(n.get("titulo") or n.get("title") or "").split())[:160]
        url = web_pages._fix_url(n.get("fonte") or n.get("url") or n.get("source"))
        if not title or not url:
            continue
        key = (title.lower(), url)
        if key in seen:
            continue
        seen.add(key)
        date = str(n.get("data") or n.get("date") or "").strip()[:10]
        if not re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", date):
            date = ""
        if not news_recent(date):  # a IA às vezes traz notícia de anos atrás
            continue
        summary = " ".join(str(n.get("resumo") or n.get("summary") or "").split())[:400]
        out.append({"tipo": news_kind(n.get("tipo") or n.get("type"), title, summary), "titulo": title, "resumo": summary,
                    "data": date, "fonte": url, "site": web_pages.site_of(url), "boato": n.get("boato") is True or n.get("rumor") is True})
    out.sort(key=lambda x: x["data"] or "0000", reverse=True)
    return {"produto": " ".join(str(data.get("produto") or data.get("product") or "").split())[:200], "novidades": out[:NEWS_MAX]}


def ai_find_news(name: str, details: str, entity: str, prompt: str | None = None, task: str = "InventarIA: novidades",
                 kind: str = "novidades") -> dict:
    """As novidades de um equipamento (ou, com outro pedido, de um app do celular), pela IA com busca na web. O app do celular conta à parte no Uso
    da IA."""
    prompt = prompt or news_prompt(name, details)
    with usage.AiCall(kind, "ai_task.simulado" if requests.mocked(entity) else entity, prompt) as call:
        if requests.mocked(entity):
            time.sleep(0.4)
            data = files.read_json(os.environ.get("INV_MOCK_NEWS") or "", None) or MOCK_NEWS
            call.answer(data)
        else:
            raw = requests.ai_call_text(task, prompt, entity, do_research=True)
            call.answer(str(raw or ""))
            try:
                data = requests.extract_json(raw)
            except settings.ApiError:
                call.result = "sem_busca"
                settings.log.info("novidades: resposta da IA fora do formato: %s", " ".join(str(raw or "").split())[:400])
                raise settings.ApiError(502, "A IA respondeu sem usar a busca na web. " + web_pages.how_to_search(entity)) from None
        if isinstance(data, dict) and data.get("erro"):
            call.result = "sem_busca"
            raise settings.ApiError(502, "A IA não usou a busca na web. " + web_pages.how_to_search(entity))
    return news_clean(data)


def news_job_start(body: dict) -> dict:
    news_settings.need_news_on()
    it = store.STORE.item(str(body.get("item") or ""))
    if not it:
        raise settings.ApiError(404, "Item não encontrado.")
    if it.get("cat") not in news_cats():
        raise settings.ApiError(400, "As novidades são só dos eletrônicos.")
    if not settings.SUPERVISOR_TOKEN and not settings.AI_MOCK:
        raise settings.ApiError(503, restore.NO_API)
    details, entity, gen = " ".join(str(it.get("details") or "").split())[:300], web_photos.search_entity(), NEWS_GEN["itens"]

    def make(job):
        found = ai_find_news(it["name"], details, entity)
        if not job.get("cancelled"):
            ids = news_group_ids(it["id"])
            found = news_mark(news_before(ids), found, outside=news_excluded(ids)) if ids else found
            for g in ids:  # o mesmo equipamento nos outros cômodos ganha o mesmo resultado
                news_save_result(g, found, gen)
        return {"news": found}
    return jobs.start("novidades", "Procurando novidades…", make, "Não consegui buscar agora. Tente de novo em instantes.", news=None)


# Novidades de todos: a IA escolhe, nas categorias marcadas, os itens em que faz sentido procurar novidades (uma
# pergunta só, sem busca na web; fica guardado até o item mudar) e o app confere um por um, guardando cada resultado.
NEWS_LOCK = threading.Lock()
# Sobe a cada Limpar (dos equipamentos ou dos apps): uma busca que começou antes não grava depois de limpar
NEWS_GEN = {"itens": 0, "apps": 0}
NEWS_FRESH_DAYS = 7  # conferido há menos que isso fica para a próxima
NEWS_CATS = ("eletronicos",)  # só Eletrônicos: móveis, panelas e roupas não têm novidades
TRIAGE_CHUNK = 60
MOCK_TRIAGE = re.compile(r"\b(tv|televis|notebook|computador|celular|smartphone|tablet|geladeira|refrigerador|micro-?ondas|maquina|lavadora|"
                         r"lampada|fone|soundbar|cafeteira|ar.?condicionado|aspirador|roteador|impressora|monitor|console|camera|forno)", re.I)  # caixa de som passiva fica de fora


def news_cats() -> list[str]:
    """Categorias em que a IA procura equipamentos: só Eletrônicos (se a categoria não foi excluída)."""
    cats = store.STORE.cat_map()
    return [c for c in NEWS_CATS if c in cats]


# o que não muda o equipamento nas novidades: a cor e as palavras de ligação ("Echo Spot (2024) preto" = "Echo Spot 2024")
NEWS_NOISE = set("""de da do das dos com sem e em para pra a o as os na no nas nos and with the of cor
preto preta branco branca cinza prata prateado prateada dourado dourada azul azui vermelho vermelha verde rosa roxo roxa
lila amarelo amarela laranja bege marrom grafite chumbo vinho creme nude champagne titanio
black white silver gray grey gold blue red green pink purple graphite""".split())


def news_group_key(it: dict) -> str:
    """O mesmo equipamento em vários cômodos (ou no plural, noutra cor ou com as palavras em outra ordem) é um só nas novidades: pelo código
    do modelo (LX20, K300) e a primeira palavra, no singular; sem código, pelas palavras do nome no singular, em ordem alfabética, sem a
    cor nem as de ligação."""
    words = [w[:-1] if len(w) > 3 and w.endswith("s") and not re.search(r"\d", w) else w
             for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.fold(it.get("name") or ""))]
    codes = sorted({w for w in words if len(w) >= 3 and re.search(r"\d", w) and re.search(r"[a-z]", w)})
    if codes and words:
        return f"{words[0]}|{' '.join(codes)}"
    return " ".join(sorted({w for w in words if w not in NEWS_NOISE})) or " ".join(words)


def news_group_ids(iid: str) -> list[str]:
    """Os itens do mesmo grupo do item (ele primeiro)."""
    it = store.STORE.item(iid)
    if not it:
        return [iid]
    key = news_group_key(it)
    return [iid] + [i["id"] for i in store.STORE.data["items"] if i["id"] != iid and news_group_key(i) == key]


def item_sig(it: dict) -> str:
    return text.fold(f"{it.get('name') or ''} | {' '.join(str(it.get('details') or '').split())[:200]}")


def news_read() -> dict:
    d = files.read_json_ok(settings.NEWS_FILE, {}) or {}
    if not isinstance(d, dict):
        d = {}
    for k in ("itens", "triagem", "apps", "apps_triagem", "apagadas", "apps_nomes", "apps_apagadas"):  # apps_apagadas: por app # apps_nomes: o nome que a pessoa deu # apps: as novidades de cada app do celular; apps_triagem: a escolha
        # apagadas: por item, as novidades que a pessoa apagou (a fonte e o título), que não voltam
        if not isinstance(d.get(k), dict):
            d[k] = {}
    for v in [*d["itens"].values(), *d["apps"].values()]:  # guardadas antes do limite: ficam só as mais recentes
        news = v.get("news") if isinstance(v, dict) else None
        if isinstance(news, dict) and isinstance(news.get("novidades"), list):  # guardadas antes: as mesmas regras de agora
            news["novidades"] = [n for n in news["novidades"] if isinstance(n, dict) and news_recent(str(n.get("data") or ""))][:NEWS_MAX]
            for n in news["novidades"]:
                n["tipo"] = news_kind(n.get("tipo"), n.get("titulo"), n.get("resumo"))
    return d


def news_of(iid: str) -> dict:
    """O que já foi conferido de um item ({at, news}), para a ficha; vazio se nunca foi."""
    v = news_read()["itens"].get(iid)
    if not isinstance(v, dict) or not isinstance(v.get("news"), dict) or not store.STORE.item(iid):
        return {}
    return {"at": v.get("at"), "news": v["news"]}


def news_clear(so: str = "") -> dict:
    """Apaga as novidades guardadas e as escolhas da IA: de tudo (so ""), só dos equipamentos ("itens") ou só dos apps ("apps"). Para a
    conferência em andamento que mexe no que foi limpo, e o que uma busca começada antes achar não é gravado (NEWS_GEN). O Conferir
    sozinho continua contando da última conferência (ultima_at), para não buscar tudo de novo logo depois."""
    if so not in ("", "itens", "apps"):
        raise settings.ApiError(400, "Escolha o que limpar: todas as novidades, só os equipamentos ou só os apps.")
    for jid, job in web_pages.web_jobs():
        if job.get("kind") == "lote" and (not so or (job.get("so") or "") in ("", so) or (so == "apps" and job.get("so") == "pc")):
            job.update(cancelled=True, cleared=True)
            web_pages.WEB_JOBS.pop(jid, None)
    with NEWS_LOCK:
        d = news_read()
        for k in ("itens", "apps") if not so else (so,):
            NEWS_GEN[k] += 1
        if so != "apps":
            d.update(itens={}, triagem={}, apagadas={})
        if so != "itens":  # dos apps, fica o que a pessoa escolheu (Acompanhar e Deixar de fora): não é escolha da IA
            d.update(apps={}, apps_apagadas={}, apps_triagem={k: v for k, v in d["apps_triagem"].items() if isinstance(v, dict) and v.get("manual")})
        if not so:
            d["ultima_at"] = (d.get("ultima") or {}).get("at") or d.get("ultima_at")
            d.pop("ultima", None)
        files.write_json_atomic(settings.NEWS_FILE, d)
    return news_batch.news_overview()


def news_keys(n: dict) -> list[str]:
    """Como uma novidade é reconhecida de uma conferência para outra: pela fonte ou pelo título."""
    return [k for k in (str(n.get("fonte") or ""), text.fold(str(n.get("titulo") or ""))) if k]


# A IA escreve o título de outro jeito a cada busca e às vezes cita outra página do mesmo site: comparando a fonte e o título exatos, a
# mesma novidade voltaria como Nova.
NEWS_COMMON_WORDS = frozenset("""a o as os um uma uns umas de do da dos das e em no na nos nas com sem para por pelo pela
pelos pelas ao aos que se seu sua seus suas mais mas ja agora the and for with of to in on""".split())
NEWS_VERSION = re.compile(r"\d+(?:[.,]\d+)+")


def news_page(url) -> str:
    """A mesma página, também com http ou https, com ou sem o www, a barra no fim, o ? e o #."""
    u = str(url or "").strip().lower().split("#")[0].split("?")[0]
    return re.sub(r"^[a-z][a-z0-9+.-]*://(www\d?\.|m\.)?", "", u).rstrip("/")


def news_words(title, outside=frozenset()) -> set[str]:
    """As palavras que dizem do que a novidade fala: sem as comuns e sem as do nome do produto (fora)."""
    return {p for p in re.findall(r"[a-z0-9]+(?:[.,][0-9]+)*", text.fold(title or ""))
            if (len(p) > 2 or any(c.isdigit() for c in p)) and p not in NEWS_COMMON_WORDS and p not in outside}


def news_same(a: dict, b: dict, product=frozenset()) -> bool:
    """A mesma novidade, contada de outro jeito: a mesma página; o mesmo título; a mesma versão sem outra que só um tem; o mesmo modelo (730bt) no
    mesmo tipo; metade das palavras iguais; ou o mesmo site, dia e tipo."""
    ta, tb = text.fold(str(a.get("titulo") or "")), text.fold(str(b.get("titulo") or ""))
    if ta and ta == tb:
        return True
    pa, pb = news_words(ta, product), news_words(tb, product)
    va, vb = {p for p in pa if NEWS_VERSION.fullmatch(p)}, {p for p in pb if NEWS_VERSION.fullmatch(p)}
    if va and vb and (va - vb) and (vb - va):
        return False  # versões diferentes: 4.2.0 e 4.3.0 são duas atualizações, também na mesma página de notas
    pg = news_page(a.get("fonte"))
    if "/" in pg and pg == news_page(b.get("fonte")):
        return True  # a mesma página (só o site, sem o caminho, não basta: duas novidades citam o mesmo site)
    if va & vb:
        return True
    common = pa & pb
    if a.get("tipo") and a.get("tipo") == b.get("tipo") and any(any(c.isdigit() for c in p) for p in common - va - vb):
        return True
    if len(common) >= 2 and len(common) / len(pa | pb) >= 0.5:
        return True
    of_it = str(a.get("data") or "")
    return (len(of_it) == 10 and of_it == str(b.get("data") or "") and a.get("tipo") == b.get("tipo")
            and bool(web_pages.site_of(str(a.get("fonte") or ""))) and web_pages.site_of(str(a.get("fonte") or "")) == web_pages.site_of(str(b.get("fonte") or "")))


def news_day(data, end: bool = False):
    """AAAA, AAAA-MM ou AAAA-MM-DD para comparar: sem o mês ou o dia, o começo (ou, com fim, o fim) do ano ou do mês."""
    m = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", str(data or ""))
    if not m:
        return None
    y, mo, d = m.groups()
    return int(y), int(mo) if mo else (12 if end else 0), int(d) if d else (31 if end else 0)


def news_seen_until(news) -> str:
    """A data da novidade mais recente que a pessoa já viu: a guardada (visto_ate) e as que não estão mais como Nova."""
    if not isinstance(news, dict):
        return ""
    date_list = [str(news.get("visto_ate") or "")] + [str(n.get("data") or "") for n in news.get("novidades") or []
                                                   if isinstance(n, dict) and not n.get("nova")]
    date_list = [x for x in date_list if news_day(x)]
    return max(date_list, key=lambda x: news_day(x, True)) if date_list else ""


def news_mark(before, found: dict, at: str = "", outside=()) -> dict:
    """Junta as novidades achadas com as de antes. desde: quando cada uma apareceu; nova: true na que não estava na conferência anterior,
    até a pessoa abrir (news_seen). A mesma escrita de outro jeito (news_same) fica com o desde e o nova de antes; a que é mais velha
    que a última que a pessoa já viu (visto_ate) não é Nova. As que a pessoa apagou (fora: as chaves de news_keys) não entram, e apagadas
    diz quantas. novas_agora: quantas são novas desta vez; novas_recall: quantas delas são recall (o item já avisado pela conferência de
    recall não recebe outro aviso)."""
    at = at or dates.now_iso()
    outside = set(outside)
    every_one = (found or {}).get("novidades") or []
    found = {**(found or {}), "novidades": [n for n in every_one if not outside.intersection(news_keys(n))]}
    found["apagadas"] = len(every_one) - len(found["novidades"])
    before = before if isinstance(before, dict) else {}
    prev = [n for n in before.get("novidades") or [] if isinstance(n, dict)]
    product = news_words(found.get("produto")) | news_words(before.get("produto"))
    seen = news_seen_until(before)
    limit = news_day(seen, True)
    out, now, recall = [], 0, 0
    for n in found["novidades"]:
        old = next((o for o in prev if news_same(n, o, product)), None)
        m = {k: v for k, v in n.items() if k not in ("nova", "desde")}
        if old:
            if old.get("desde"):
                m["desde"] = old["desde"]
            if old.get("nova"):
                m["nova"] = True  # ainda não aberta: continua Nova
        else:
            m["desde"] = at
            day = news_day(n.get("data"))
            if not (day and limit and day <= limit):
                m["nova"] = True
                now += 1
                recall += m.get("tipo") == "recall"
        out.append(m)
    res = {**found, "novidades": out, "novas_agora": now, "novas_recall": recall}
    if seen:
        res["visto_ate"] = seen
    return res


def news_excluded(ids) -> set[str]:
    """As novidades apagadas de qualquer um desses itens (o mesmo equipamento em vários cômodos)."""
    ap = news_read()["apagadas"]
    return {k for i in ids for k in (ap.get(i) or []) if isinstance(k, str)}


DELETED_NEWS_MAX = 60  # por item, as últimas apagadas (a IA traz só as 3 mais recentes)


def app_news_excluded(pkg: str) -> set[str]:
    """As novidades apagadas de um app, que não voltam nas próximas conferências."""
    return {k for k in (news_read()["apps_apagadas"].get(pkg) or []) if isinstance(k, str)}


def app_news_dismiss(pkg: str) -> dict:
    """Apaga as novidades achadas de um app (como as de um equipamento): não voltam nas próximas
     conferências; o que sair de novo aparece. Devolve o que a janela mostra ({at, news}, com novidades vazias)."""
    news_settings.need_news_on()
    computer_apps.need_pc_on() if pkg.startswith(computer_apps.APP_PC) else phone_apps.need_apps_on()
    with NEWS_LOCK:
        d = news_read()
        v = d["apps"].get(pkg)
        if not isinstance(v, dict) or not isinstance(v.get("news"), dict):
            raise settings.ApiError(404, "Este app não tem novidades.")
        ks = [k for k in (d["apps_apagadas"].get(pkg) or []) if isinstance(k, str)]
        for n in v["news"].get("novidades") or []:
            ks += [k for k in news_keys(n) if k not in ks]
        d["apps_apagadas"][pkg] = ks[-DELETED_NEWS_MAX:]
        v["news"] = {**v["news"], "novidades": [], "apagadas": len(v["news"].get("novidades") or []) + int(v["news"].get("apagadas") or 0)}
        files.write_json_atomic(settings.NEWS_FILE, d)
    return {"at": v.get("at"), "news": v["news"]}


def news_dismiss(iid: str) -> dict:
    """Apaga as novidades achadas de um equipamento (e dos outros cômodos com o mesmo), e elas não voltam nas
    próximas conferências; o que sair de novo aparece. Devolve o que a ficha mostra ({at, news}, com novidades vazias)."""
    news_settings.need_news_on()
    if not store.STORE.item(iid):
        raise settings.ApiError(404, "Item não encontrado.")
    with NEWS_LOCK:
        d = news_read()
        for i in news_group_ids(iid):
            v = d["itens"].get(i)
            if not isinstance(v, dict) or not isinstance(v.get("news"), dict):
                continue
            ks = [k for k in (d["apagadas"].get(i) or []) if isinstance(k, str)]
            for n in v["news"].get("novidades") or []:
                ks += [k for k in news_keys(n) if k not in ks]
            d["apagadas"][i] = ks[-DELETED_NEWS_MAX:]
            v["news"] = {**v["news"], "novidades": [], "apagadas": len(v["news"].get("novidades") or []) + int(v["news"].get("apagadas") or 0)}
        files.write_json_atomic(settings.NEWS_FILE, d)
    return news_of(iid)


def news_seen(body: dict) -> dict:
    """As novidades de um equipamento (e dos outros cômodos com o mesmo) ou de um app foram vistas (a pessoa abriu
    a janela ou a ficha): deixam de ser novas na lista. Devolve quantas eram novas."""
    news_settings.need_news_on()
    iid, pkg = str(body.get("item") or ""), str(body.get("pacote") or "")
    if not iid and not pkg:
        raise settings.ApiError(400, "Diga o item ou o app.")
    n = 0
    with NEWS_LOCK:
        d = news_read()
        targets = [d["itens"].get(i) for i in news_group_ids(iid)] if iid else [d["apps"].get(pkg)]
        for v in targets:
            news = (v or {}).get("news") if isinstance(v, dict) else None
            for x in (news or {}).get("novidades") or [] if isinstance(news, dict) else []:
                if x.pop("nova", None):
                    n += 1
            if isinstance(news, dict) and news_seen_until(news):
                news["visto_ate"] = news_seen_until(news)  # O que a pessoa já viu, também depois de apagar
        if n:
            files.write_json_atomic(settings.NEWS_FILE, d)
    return {"vistas": n}


# O que a marca Nova diz que ninguém abriu ainda. A conferência de recalls não entra: ela guarda os recalls que ela mesma já viu (recalls_vistos,
# para não repetir o aviso no celular), e não os que a pessoa leu; os recalls daqui são os que as Novidades acham.
def unread_news() -> list:
    """Uma linha por equipamento (o mesmo em vários cômodos é um só) ou app com novidade que ninguém leu: [{tipo: item | app, id, itens? (os
    do grupo), pc?, nome, onde, titulo, recall?}], os recalls primeiro, depois a mais nova. O título é o da mais nova (de um recall, se
    houver). Vazia com a IA ou as Novidades desligadas."""
    if not (requests.ai_enabled() and news_settings.news_enabled()):
        return []
    d, out = news_read(), []

    def row(v, **k):
        news = v.get("news") if isinstance(v, dict) else None
        new_list = [n for n in (news.get("novidades") or [] if isinstance(news, dict) else []) if isinstance(n, dict) and n.get("nova")]
        if not new_list:
            return
        recall = [n for n in new_list if n.get("tipo") == "recall"]
        day = lambda n: news_day(n.get("data"), True) or (0, 0, 0)  # noqa: E731
        n = max(recall or new_list, key=day)
        title = " ".join(str(n.get("titulo") or "").split()) or "Novidade"
        if recall and "recall" not in text.fold(title):
            title = f"Recall: {title}"
        out.append(((not recall, *(-x for x in day(n)), text.fold(k["nome"])), {**k, "titulo": title, **({"recall": True} if recall else {})}))

    rooms, pat = enabled.visible_data(consumables=False)
    room, cats, groups = {r["id"]: r.get("name") or "" for r in rooms}, news_cats(), {}
    for it in pat:
        if it.get("cat") in cats and isinstance(d["itens"].get(it["id"]), dict):
            groups.setdefault(news_group_key(it), []).append(it)
    for its in groups.values():
        newest = max(its, key=lambda i: str(d["itens"][i["id"]].get("at") or ""))
        where = list(dict.fromkeys(i.get("room") for i in its))
        row(d["itens"][newest["id"]], tipo="item", id=newest["id"], itens=[i["id"] for i in its],
              nome=min((i["name"] for i in its), key=len), onde=room.get(where[0], "") if len(where) == 1 else f"{len(where)} cômodos")
    if phone_apps.apps_enabled():
        apps = phone_apps.apps_read()["apps"]
        for pkg, a in apps.items():
            folks = [str(p) for p in a.get("pessoas") or []]
            row(d["apps"].get(pkg), tipo="app", id=pkg, nome=phone_apps.app_name(pkg, apps, d["apps_triagem"], d["apps_nomes"]),
                  onde=" e ".join(x for x in (", ".join(folks[:-1]), *folks[-1:]) if x) or "App do celular")
    if computer_apps.pc_enabled():
        for pid, a in computer_apps.pc_read()["apps"].items():
            row(d["apps"].get(pid), tipo="app", id=pid, pc=True, nome=a["nome"], onde="App do computador")
    return [x for _k, x in sorted(out, key=lambda x: x[0])]


def app_news_of(pkg: str) -> dict:
    """O que já foi conferido de um app ({at, news}), como o news_of de um item; vazio se nunca foi."""
    computer_apps.need_pc_on() if pkg.startswith(computer_apps.APP_PC) else phone_apps.need_apps_on()
    v = news_read()["apps"].get(pkg)
    return {"at": v.get("at"), "news": v["news"]} if isinstance(v, dict) and isinstance(v.get("news"), dict) else {}


def news_before(ids) -> dict | None:
    """A conferência guardada mais recente entre esses itens (o mesmo equipamento em vários cômodos)."""
    its = news_read()["itens"]
    vs = [its[i] for i in ids if isinstance(its.get(i), dict) and isinstance(its[i].get("news"), dict)]
    return max(vs, key=lambda v: str(v.get("at") or ""))["news"] if vs else None


def news_save_result(iid: str, found: dict, gen: int | None = None):
    with NEWS_LOCK:
        if gen is not None and gen != NEWS_GEN["itens"]:
            return  # limpou depois que a busca começou
        d = news_read()
        it = store.STORE.item(iid)
        d["itens"][iid] = {"at": dates.now_iso(), "sig": item_sig(it) if it else "", "news": found}
        files.write_json_atomic(settings.NEWS_FILE, d)
