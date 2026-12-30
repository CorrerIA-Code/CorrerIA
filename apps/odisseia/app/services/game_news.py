"""As Novidades dos jogos: a IA com a busca na web traz, de cada jogo acompanhado, as novidades mais recentes, cada uma com a fonte; o que
ela achou fica guardado, e a tela, a ficha e o CorrerIA leem dali, sem chamar a IA. Aqui, só as regras: o pedido à IA, a conferência do
que ela devolve, o «novo» de cada novidade, quem é acompanhado, a hora de conferir sozinho e o texto do aviso."""
import re
import unicodedata
from datetime import date, datetime, timedelta
from urllib.parse import urlparse

KINDS = {"atualizacao": "Atualização", "temporada": "Temporada", "expansao": "Expansão", "evento": "Evento",
         "servidores": "Fim dos servidores", "anuncio": "Anúncio", "outro": "Novidade"}
BIG_ONES = ("temporada", "expansao", "servidores")  # o «Só as grandes» do aviso
MAX = 4             # por jogo, só as mais recentes
DAYS = 183          # o que saiu nos últimos 6 meses (e o que já foi anunciado para a frente)
CACHE_DAYS = 3      # conferido há menos que isso: a conferência de todos, a sozinha e o CorrerIA usam o guardado
LIMIT = 8          # jogos por conferência (o custo da IA); os que ficam vão na próxima, os mais antigos primeiro
EACH_NAMES = {0: "Só quando eu pedir", 1: "Todo dia", 7: "Toda semana", 30: "Todo mês"}  # os outros: «A cada 10 dias»
ERROR_WAIT = timedelta(hours=6)  # depois de uma conferência sozinha que deu erro, para não gastar a IA à toa

MOCK = [  # a IA simulada (fora do Home Assistant e nos testes): novidades inventadas, com a data contada de hoje
    {"tipo": "temporada", "titulo": "Temporada nova com mapa e modo cooperativo", "resumo": "A temporada traz um mapa novo, "
     "um modo para jogar junto e um passe com recompensas.", "dias": -6, "fonte_url": "https://exemplo.com/jogos/temporada-nova"},
    {"tipo": "atualizacao", "titulo": "Atualização corrige quedas no modo online", "resumo": "A versão nova corrige quedas "
     "e melhora o desempenho nos consoles.", "dias": -20, "fonte_url": "https://exemplo.com/jogos/atualizacao"},
    {"tipo": "evento", "titulo": "Evento de fim de ano com itens temáticos", "resumo": "", "dias": 10,
     "fonte_url": "https://exemplo.com/jogos/evento"},
]


def mock(today):
    """{jogo, novidades} da IA simulada (as datas contadas de hoje)."""
    return {"novidades": [{**{k: v for k, v in n.items() if k != "dias"}, "data": (today + timedelta(days=n["dias"])).isoformat()} for n in MOCK]}


def prompt(t, today):
    """O pedido à IA (com a busca na web) das novidades de um jogo."""
    plat = t.get("plataforma") or ", ".join(t.get("plataformas") or [])
    return "\n".join(filter(None, [
        "Você acompanha os jogos de uma casa no Brasil.",
        f"Jogo: {t['nome']}" + (f" ({t['ano']})" if t.get("ano") else ""),
        f"Nome original: {t['original']}" if t.get("original") and t["original"] != t["nome"] else "",
        f"Onde a casa joga: {plat[:160]}" if plat else "",
        f"Hoje é {today.isoformat()}.",
        "",
        ("Use a busca na web agora: o site oficial do jogo, as notas de atualização, as páginas do jogo nas lojas (Steam, "
        "PlayStation, Xbox, Nintendo) e sites de jogos confiáveis. Procure o que saiu nos últimos 6 meses e o que já foi "
        "anunciado para os próximos meses:"),
        "- atualizacao: atualização ou correção (patch);",
        "- temporada: temporada nova ou passe novo;",
        "- expansao: expansão ou conteúdo novo para baixar (DLC);",
        "- evento: evento com data;",
        "- servidores: fim dos servidores, do modo online ou da venda nas lojas;",
        "- anuncio: anúncio (continuação, versão nova, data de lançamento);",
        "- outro: outra novidade importante para quem joga.",
        "Cada novidade precisa de uma fonte que apareceu na busca. Não invente: sem fonte, deixe de fora.",
        "A data é a que a fonte diz (AAAA-MM-DD, AAAA-MM ou AAAA); se a fonte não diz a data, deixe vazio. Nunca adivinhe a data.",
        "Responda somente com um objeto JSON, sem texto antes ou depois:",
        ('{"jogo": "o nome do jogo que você identificou", "novidades": [{"tipo": "atualizacao, temporada, expansao, evento, '
        'servidores, anuncio ou outro", "titulo": "frase curta em português", "resumo": "uma ou duas frases em português", '
        '"data": "AAAA-MM-DD, AAAA-MM ou vazio", "fonte_url": "o endereço da página"}]}'),
        f"Só as {MAX} novidades mais recentes, da mais nova para a mais antiga.",
        'Se não achar nada, responda {"jogo": "...", "novidades": []}.',
        'Se não conseguir usar a busca na web, responda apenas {"erro": "sem_busca"}.',
    ]))


class NoSearch(ValueError):
    """A IA respondeu sem usar a busca na web."""


def _url(v):
    v = str(v or "").strip()
    p = urlparse(v)
    return v[:600] if p.scheme in ("http", "https") and p.netloc and not re.search(r"\s", v) else ""


def site(url):
    h = urlparse(url).netloc.lower().split("@")[-1].split(":")[0]
    return h[4:] if h.startswith("www.") else h


def data_ok(v):
    """A data como a fonte diz (AAAA-MM-DD, AAAA-MM ou AAAA), se for uma data de verdade; senão, vazia."""
    v = str(v or "").strip()[:10]
    m = re.fullmatch(r"(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?", v)
    if not m:
        return ""
    try:
        date(int(m[1]), int(m[2] or 1), int(m[3] or 1))
    except ValueError:
        return ""
    return v


def end(v):
    """O último dia de uma data: 2026 → 31/12/2026; 2026-09 → 30/09/2026."""
    p = [int(x) for x in v.split("-")]
    if len(p) == 3:
        return date(*p)
    y, m = p[0], (p[1] if len(p) > 1 else 12)
    return date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)


def recent(v, today):
    """Dos últimos 6 meses, anunciada para a frente ou sem data (a IA às vezes traz notícia de anos atrás)."""
    return not v or end(v) >= today - timedelta(days=DAYS)


def _txt(v, n):
    return " ".join(str(v or "").split())[:n]


def clear(data, today):
    """O que a IA achou, conferido: só com a fonte (http ou https), o tipo conhecido, a data no formato certo (ou vazia), dos últimos 6 meses, sem
    repetidas, as mais novas primeiro. {"erro":...} (sem a busca na web) levanta NoSearch."""
    if not isinstance(data, dict):
        data = {}
    if data.get("erro"):
        raise NoSearch(str(data["erro"]))
    raw = data.get("novidades") or data.get("news") or []
    out, seen_items = [], set()
    for n in raw if isinstance(raw, list) else []:
        if not isinstance(n, dict):
            continue
        title, url = _txt(n.get("titulo") or n.get("title"), 160), _url(n.get("fonte_url") or n.get("fonte") or n.get("url"))
        if not title or not url or (title.lower(), url) in seen_items:
            continue
        seen_items.add((title.lower(), url))
        dt = data_ok(n.get("data") or n.get("date"))
        if not recent(dt, today):
            continue
        kind = _txt(n.get("tipo") or n.get("type"), 20).lower()
        out.append({"tipo": kind if kind in KINDS else "outro", "titulo": title, "resumo": _txt(n.get("resumo") or n.get("summary"), 400),
                    "data": dt, "fonte_url": url, "site": site(url)})
    out.sort(key=lambda x: x["data"] or "0000", reverse=True)
    return {"jogo": _txt(data.get("jogo"), 160), "novidades": out[:MAX]}


def _norm(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return " ".join(re.sub(r"[^a-z0-9]+", " ", "".join(c for c in s if not unicodedata.combining(c))).split())


def identical(a, b):
    """A mesma novidade, escrita de outro jeito ou não: o mesmo título, ou a mesma página com o mesmo tipo e a mesma data."""
    return _norm(a.get("titulo")) == _norm(b.get("titulo")) or (
        a.get("fonte_url") == b.get("fonte_url") and a.get("tipo") == b.get("tipo") and a.get("data") == b.get("data"))


def mark(before, did_find, now):
    """Cada novidade guarda desde quando aparece (desde); a que não estava na conferência anterior ganha nova: true, e
    continua nova até a pessoa abrir as novidades do jogo (visto). novas_agora: quantas são novas desta vez (o aviso)."""
    prev = [n for n in (before or {}).get("novidades") or [] if isinstance(n, dict)]
    out, new_list = [], []
    for n in did_find["novidades"]:
        stale = next((o for o in prev if identical(n, o)), None)
        m = dict(n, desde=(stale or {}).get("desde") or now)
        if stale is None or stale.get("nova"):
            m["nova"] = True
        if stale is None:
            new_list.append(m["tipo"])
        out.append(m)
    return {"jogo": did_find.get("jogo") or "", "novidades": out, "novas_agora": len(new_list), "grandes_agora": sum(t in BIG_ONES for t in new_list)}


def new_list(g):
    """Quantas novidades do jogo ninguém leu ainda."""
    return sum(1 for n in (g or {}).get("novidades") or [] if isinstance(n, dict) and n.get("nova"))


def seen(g):
    """Abriu as novidades do jogo: o que era novo deixa de ser."""
    for n in (g or {}).get("novidades") or []:
        n.pop("nova", None)
    return g


def _dt(v):
    try:
        return datetime.fromisoformat(str(v)) if v else None
    except ValueError:
        return None


def reread(games, now):
    """No arquivo antigo, abrir a ficha do jogo dava as novidades como lidas também com a seção fechada: as achadas nos últimos 30 dias
    voltam a contar como por ler, uma vez (o news_read_state)."""
    for g in games.values():
        for n in (g or {}).get("novidades") or []:
            since = _dt(n.get("desde")) if isinstance(n, dict) else None
            if since and now - since < timedelta(days=30):
                n["nova"] = True


def recent_item(g, now):
    """Conferido há menos de 3 dias: vale o guardado."""
    at = _dt((g or {}).get("at"))
    return bool(at) and now - at < timedelta(days=CACHE_DAYS)


def followed(t, choice, stashes):
    """Quem a conferência olha: escolha é o Acompanhar (True) ou o Deixar de fora (False) da ficha; sem escolha, os jogos
    em Quero jogar. Um Jogado só com o Acompanhar e com o Guardar o que foi concluído ligado."""
    if t.get("tipo") != "jogo":
        return False
    if t.get("situacao") == "visto":
        return stashes and choice is True
    return choice is not False


def queue(games, stored, now, force=False):
    """Os jogos a conferir agora, os que nunca foram conferidos e os mais antigos primeiro; sem forcar, deixa de fora os
    conferidos há menos de 3 dias. Até o limite (o custo da IA)."""
    item_list = [t for t in games if force or not recent_item(stored.get(t["id"]), now)]
    item_list.sort(key=lambda t: str((stored.get(t["id"]) or {}).get("at") or ""))
    return item_list[:LIMIT]


def each_name(n):
    """O Conferir a cada por extenso, também o número que a pessoa escreveu no Outro («A cada 10 dias»)."""
    return EACH_NAMES.get(n or 0) or f"A cada {n} dias"


def is_due(aj, data, now):
    """Está na hora de conferir sozinho? A cada N dias (Conferir a cada), a partir do horário: N dias depois do dia da
    última conferência; nunca conferido, hoje a partir do horário. Depois de uma tentativa, 6 horas de espera."""
    each = aj.get("nov_cada") or 0
    if not each:
        return False
    tent = _dt(data.get("tentativa"))
    if tent and now - tent < ERROR_WAIT:
        return False
    h, m = (int(x) for x in str(aj.get("nov_hora") or "10:00").split(":"))
    last = _dt((data.get("ultima") or {}).get("at"))
    day = last.date() + timedelta(days=each) if last else now.date()
    return now >= datetime(day.year, day.month, day.day, h, m)


def _rows(items, n=5):
    out = [f"• {x}" for x in items[:n]]
    if len(items) > n:
        out.append(f"e mais {len(items) - n}")
    return "\n".join(out)


def notice(findings, big):
    """O aviso de uma conferência: um só, com os jogos que tiveram novidade nova, uma linha curta de cada (com o Só as
    grandes, só temporada, expansão e fim dos servidores). achados: [(nome do jogo, [as novidades novas])]. None: nada."""
    rows = []
    for name, new_list in findings:
        n = next((x for x in new_list if not big or x["tipo"] in BIG_ONES), None)
        if n:
            rows.append(f"{name}: {n['titulo']}")
    if not rows:
        return None
    return {"title": "🎮 Novidade de jogo" if len(rows) == 1 else f"🎮 Novidades em {len(rows)} jogos", "message": _rows(rows)}


def _data_txt(v):
    p = v.split("-")
    month = ("jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez.")
    return f"{int(p[2])} {month[int(p[1]) - 1]} {p[0]}" if len(p) == 3 else f"{month[int(p[1]) - 1]} {p[0]}" if len(p) == 2 else p[0]


def text(games, aj, who):
    """A ferramenta novidades (o CorrerIA e a Conversa): as opções e, de cada jogo, o que foi achado. jogos: [(o título,
    o guardado ou None)]; quem: os nomes de quem recebe o aviso."""
    rows = [f"Novidades dos jogos: conferir {each_name(aj.get('nov_cada')).lower()}" + (f", às {aj.get('nov_hora')}" if aj.get("nov_cada") else "") + "; "
              + (f"aviso no celular para {', '.join(who)} ({'só as grandes' if aj.get('nov_grandes') else 'todas'})" if aj.get("nov_aviso") and who and aj.get("nov_cada")
                 else "sem aviso no celular") + "."]
    if not games:
        return rows[0] + "\nNenhum jogo acompanhado (os jogos em Quero jogar entram sozinhos; na ficha, Acompanhar)."
    for t, g in games:
        if not g:
            rows.append(f"- {t['nome']} ({t['id']}): ainda não conferido.")
            continue
        ns = g.get("novidades") or []
        new_list = sum(1 for n in ns if n.get("nova"))
        rows.append(f"- {t['nome']} ({t['id']}; conferido em {when(g.get('at'))}): " + (f"{len(ns)} novidade(s), {new_list} nova(s) desde a última olhada." if ns else "nada novo nos últimos 6 meses."))
        for n in ns:
            rows.append(f"  · {'[nova] ' if n.get('nova') else ''}{KINDS.get(n['tipo'], 'Novidade')}" + (f", {_data_txt(n['data'])}" if n.get("data") else ", sem data")
                          + f": {n['titulo']}" + (f". {n['resumo']}" if n.get("resumo") else "") + f" (fonte: {n['fonte_url']})")
    return "\n".join(rows)


def when(v):
    """«12/12/2026» (a data de uma conferência, para o CorrerIA)."""
    d = _dt(v)
    return d.strftime("%d/%m/%Y") if d else ""
