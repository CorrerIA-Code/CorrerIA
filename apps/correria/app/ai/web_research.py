"""A pesquisa na internet dos assuntos acompanhados, por quem já pesquisa na Conversa: o Tavily, o Claude, o Gemini, o ChatGPT ou a IA do Home Assistant.

Aqui voltam todas as páginas que a busca achou, os sites de preferência vão no campo de cada serviço e a resposta cortada volta como veio. A IA daqui não tem
ferramenta nenhuma além da busca: uma ordem escondida numa página não tem com o que ser feita.
Os sites: https://docs.tavily.com/documentation/api-reference/endpoint/search (include_domains), https://platform.claude.com/docs/en/agents-and-tools/tool-use/server-tools
(allowed_domains) e https://developers.openai.com/api/docs/guides/tools-web-search (filters). A Busca do Google não tem o campo: vão no pedido."""
import concurrent.futures
import contextlib
import http.client
import json
import re
import time
import urllib.error
import urllib.parse

from ai import ai_correria as ia
from ai import answer, central, direct, openrouter, private_numbers, provider_apis, providers
from integrations import apps, home_assistant, tavily
from services import config, topic_rules
import context
import settings

KIND = "assunto"  # no Uso da IA
MAX_SITES = {"tavily": tavily.MAX_SITES, "chatgpt": 100}  # os sites que cabem num pedido; os outros não dizem um número
NAMES = {"tavily": "o Tavily", "claude": "o Claude", "gemini": "o Gemini", "chatgpt": "o ChatGPT", "ha": "a IA do Home Assistant"}
NO_SEARCH = "Nenhuma IA daqui pesquisa na internet. Ligue o Claude, o Gemini ou o ChatGPT em Mais › Configurações › Integrações. Com outra IA, ligue também o Tavily."
HA_NO_SEARCH = "A IA do Home Assistant não pesquisa na internet. Escolha outra em Mais › Configurações › Integrações › IA › Para pesquisar na internet."
NO_SOURCES = "A IA não disse de que páginas tirou as novidades, e nenhuma entrou na lista."
DID_NOT_SEARCH = "A IA respondeu sem pesquisar na internet."
NO_MORE = "O limite de pesquisas de hoje acabou, e a busca fica para amanhã. O limite está em Mais › Configurações › Integrações › Chaves para os módulos."
REDIRECTS = "vertexaisearch.cloud.google.com"  # o Google dá o link dele no lugar do da página


class DayIsOver(ia.ErroIA):
    """O limite de pesquisas de hoje acabou."""


# ------------------------------------------------------------ quem pesquisa
def _has_writer(c):
    return answer.quem_responde(c) != "ha" or bool(home_assistant.ias_ha())


def who_searches(c=None):
    """tavily, claude, gemini, chatgpt ou ha; "" quando nenhuma IA daqui pesquisa."""
    c = c or config.ler_config()
    if not c["ia_on"]:
        return ""
    if context.TAVILY.ready() and _has_writer(c):
        return "tavily"
    prov = answer.ia_de(c, "pesquisa")[0]
    if prov == "ha":
        return "ha" if home_assistant.ias_ha() else ""
    return prov if prov in NAMES else ""


# ------------------------------------------------------------ um pedido a cada IA
def _claude(key, model, prompt, search, sites):
    messages = [{"role": "user", "content": [{"type": "text", "text": prompt}]}]
    tool = {**provider_apis.BUSCA_WEB, **({"allowed_domains": sites} if sites else {})}
    body, beta = provider_apis.claude_corpo(model, messages, tools=[tool] if search else None)
    content, usage, last = provider_apis._claude_pausas(key, body, messages, beta, 180, as_is=True)
    wrong = next((str(b["content"].get("error_code")) for b in content if b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), dict)), "")
    found = [x.get("url") for b in content if b.get("type") == "web_search_tool_result" and isinstance(b.get("content"), list) for x in b["content"] if isinstance(x, dict)]
    found += [c.get("url") for b in content for c in b.get("citations") or [] if isinstance(c, dict)]
    if wrong and not found:  # o erro da busca vem dentro de uma resposta 200
        raise provider_apis.ErroProvedor(503, "O Claude não conseguiu pesquisar agora.", tecnico=f"a busca do Claude falhou: {wrong}", uso=usage, codigo=400 if wrong in ("request_too_large", "invalid_tool_input") else 503)
    return provider_apis._texto_final(content), found, [], usage, str(last.get("model") or model)


def _chatgpt(key, model, prompt, search, sites):
    tool = {**provider_apis.BUSCA_WEB_CHATGPT, **({"filters": {"allowed_domains": sites}} if sites else {})}
    body = {"model": model, "input": prompt, **({"tools": [tool], "max_tool_calls": provider_apis.MAX_BUSCAS, "include": ["web_search_call.action.sources"]} if search else {})}
    r = provider_apis.openai_responder(key, body, 180, keep_search=True)
    text, cited, refused = provider_apis.partes_chatgpt(r)
    usage, model = provider_apis.uso_chatgpt(r), str(r.get("model") or model)
    if refused or provider_apis.parada_chatgpt(r) == "content_filter":
        raise provider_apis.ErroProvedor(502, provider_apis.RECUSA_CHATGPT, uso={**usage, "modelo": model})
    actions = [x["action"] for x in provider_apis._itens(r.get("output")) if x.get("type") == "web_search_call" and isinstance(x.get("action"), dict)]
    found = [s.get("url") for a in actions for s in provider_apis._itens(a.get("sources"))] + [a.get("url") for a in actions] + [x["url"] for x in cited]
    return text, found, [], usage, model


def _real_link(link):
    """A página para onde o link do Google leva: pergunta só ao Google, sem abrir a página."""
    parts = urllib.parse.urlsplit(link)
    if parts.hostname != REDIRECTS or parts.scheme != "https":
        return link
    with contextlib.suppress(OSError, http.client.HTTPException):
        google = http.client.HTTPSConnection(REDIRECTS, timeout=8)
        try:
            google.request("HEAD", parts.path)
            return google.getresponse().getheader("Location") or ""
        finally:
            google.close()
    return ""


def _gemini(key, model, prompt, search, _sites):
    r = provider_apis.gemini_gerar(key, model, {"contents": [{"role": "user", "parts": [{"text": prompt}]}], **({"tools": [{"google_search": {}}]} if search else {})}, 180)
    candidate, text = provider_apis._candidato(r)
    meta = candidate["groundingMetadata"] if isinstance(candidate.get("groundingMetadata"), dict) else {}
    chunks = [str((x.get("web") or {}).get("uri") or "") if isinstance(x, dict) else "" for x in meta.get("groundingChunks") or []]
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        found = list(pool.map(_real_link, chunks))
    cited = []
    for s in provider_apis._itens(meta.get("groundingSupports")):
        links = [found[i] for i in s.get("groundingChunkIndices") or [] if isinstance(i, int) and 0 <= i < len(found) and found[i]]
        if links and isinstance(s.get("segment"), dict):
            cited.append((str(s["segment"].get("text") or ""), links[0]))
    return text, found, cited, dict(provider_apis._uso_gemini(r), buscas=len(meta.get("webSearchQueries") or []) or bool(found)), model


def _openrouter(key, model, prompt, _search, _sites):
    r = openrouter.chat(key, model, [{"role": "user", "content": prompt}])
    usage = openrouter.usage(r, model)
    return openrouter.read_answer(r)[0], [], [], usage, usage.get("modelo") or model


CALLS = {"claude": _claude, "gemini": _gemini, "chatgpt": _chatgpt, "openrouter": _openrouter}


def _home(prompt, entity):
    """A IA do Home Assistant só devolve o texto: as páginas são as que ela diz que achou."""
    c, start = config.ler_config(), time.time()
    if not settings.TOKEN:
        return _pretend(prompt)
    name, body = home_assistant.nome_da_ia(c, entity), {"task_name": "CorrerIA · assunto acompanhado", "instructions": prompt, **({"entity_id": entity} if entity else {})}
    try:
        r = home_assistant.ha_post("/services/ai_task/generate_data?return_response", body, timeout=150)
        data = ((r or {}).get("service_response") or {}).get("data")
        if data is None:
            raise ia.ErroIA(apps.FORA_DO_AR, "sem resposta")
    except (urllib.error.URLError, http.client.HTTPException, OSError, ValueError, ia.ErroIA) as e:
        said, technical = home_assistant.erro_ha(e)
        home_assistant.contar_uso(KIND, len(prompt), 0, time.time() - start, technical, ia=name)
        raise ia.ErroIA(said, technical) from None
    text = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    home_assistant.contar_uso(KIND, len(prompt), len(text), time.time() - start, ia=name)
    return text


def _direct(prov, prompt, search=False, sites=()):
    """(o texto, as páginas, os trechos com a fonte) de uma das IAs com a chave daqui, contado no Uso da IA."""
    c, start = config.ler_config(), time.time()
    model = c[f"{prov}_modelo"]
    try:
        text, found, cited, usage, model = CALLS[prov](c[f"{prov}_chave"], model, prompt, search, list(sites))
    except provider_apis.ErroProvedor as e:
        providers.registrar_direta(f"{KIND}:{prov}", e.uso.get("modelo") or model, e.uso, time.time() - start, e.tecnico)
        settings.log(f"{topic_rules.TITLE} ({model}):", e.tecnico)
        if sites and e.codigo == 400:  # o serviço não aceitou a lista de sites: eles já vão no pedido, e a ordem é daqui
            return _direct(prov, prompt, search)
        raise ia.ErroIA(direct.frase(e), e.tecnico) from None
    failed = "" if text else "sem resposta"
    providers.registrar_direta(f"{KIND}:{prov}", usage.get("modelo") or model, usage, time.time() - start, failed or None)
    if failed:
        raise ia.ErroIA(apps.FORA_DO_AR, failed)
    if search and not usage.get("buscas") and not any(found):
        raise ia.ErroIA(DID_NOT_SEARCH, DID_NOT_SEARCH)
    return text, found, cited


def write(prompt):
    """O texto da IA que conversa, sem pesquisa e sem ferramenta nenhuma."""
    c = config.ler_config()
    prov = answer.quem_responde(c)
    return _home(prompt, c["ia_entidade"]) if prov == "ha" else _direct(prov, prompt)[0]


# ------------------------------------------------------------ a pesquisa
def _by_tavily(ask, subject, sites, since):
    pages = context.TAVILY.pages(private_numbers.clean(subject), since, sites)
    if pages is None:
        return None
    if not pages:
        return {"text": '{"novidades": []}', "pages": [], "cited": []}
    clean = lambda text, size: " ".join(str(text or "").split())[:size]  # noqa: E731
    found = "\n\n".join(f"{clean(p.get('title'), 200)}{f' (de {day})' if (day := clean(p.get('published_date'), 40)) else ''}\n{p['url']}\n{clean(p.get('content'), 2000)}" for p in pages)
    return {"text": write(ask(found=found)), "pages": [p["url"] for p in pages], "cited": [], "full": len(pages) >= tavily.MAX_PAGES}


def _once(ask, subject, sites, since):
    """Uma pesquisa, contada no limite do dia."""
    c = config.ler_config()
    who = who_searches(c)
    if not who:
        raise ia.ErroIA(NO_SEARCH, "sem IA que pesquise")
    try:
        context.CENTRAL.count_here("buscar", c)
    except central.Recusa:
        raise DayIsOver(NO_MORE, "o limite do dia") from None
    if who == "tavily":
        got = _by_tavily(ask, subject, sites, since)
        if got:
            return got
        who = answer.ia_de(c, "pesquisa")[0]  # sem crédito ou sem resposta: pesquisa a IA de sempre
        if who not in NAMES:
            raise ia.ErroIA(NO_SEARCH, "o Tavily não respondeu, e a IA não pesquisa")
    if who == "ha":
        text = _home(ask(lists_pages=True), answer.ia_de(c, "pesquisa")[1])
        if topic_rules.cannot_search(text):
            raise ia.ErroIA(HA_NO_SEARCH, "a IA do Home Assistant não pesquisa")
        return {"text": text, "pages": topic_rules.read_pages(text), "cited": []}
    text, found, cited = _direct(who, ask(), search=True, sites=sites)
    return {"text": text, "pages": [str(x) for x in found if x], "cited": cited}


def research(ask, subject, sites, since):
    """{text: a resposta da IA, no formato do topic_rules; pages: os endereços que a busca achou; cited; full: o serviço chegou ao máximo de páginas}. ask(**como): o pedido. Com mais sites do que cabem num
    pedido, são mais pedidos. ErroIA com a frase para a tela; DayIsOver no fim do limite do dia."""
    size = MAX_SITES.get(who_searches(), len(sites)) or 1
    answers = [_once(ask, subject, sites[i:i + size], since) for i in range(0, len(sites) or 1, size)]
    out = answers[0] if len(answers) == 1 else {"text": json.dumps({"novidades": [x for a in answers for x in topic_rules.read_answer(a["text"])[0] or []]}, ensure_ascii=False),
                                                "pages": [p for a in answers for p in a["pages"]], "cited": [x for a in answers for x in a["cited"]], "full": any(a.get("full") for a in answers)}
    if not out["pages"] and topic_rules.read_answer(out["text"])[0]:
        raise ia.ErroIA(NO_SOURCES, "a resposta veio sem fontes")
    return out


# ------------------------------------------------------------ o endereço de um site
_WHICH_SITE = """Qual é o endereço do site que uma pessoa chama de «{name}»? O assunto que ela acompanha: «{subject}».
Responda só com um objeto JSON: {{"endereco": "exemplo.com.br"}}. Só o domínio principal, sem https nem caminho. Se não sabe qual é, responda {{"endereco": ""}}."""


def site_address(name, subject):
    """O endereço de um site que a pessoa disse pelo nome, para ela conferir; "" quando a IA não sabe. O endereço que a pessoa escreveu não passa pela IA."""
    if address := topic_rules.domain_of(name):
        return address
    name, subject = (private_numbers.clean(" ".join(str(x or "").split())[:size]) for x, size in ((name, topic_rules.MAX_SITE), (subject, topic_rules.MAX_SUBJECT)))
    data = provider_apis.json_do_texto(write(_WHICH_SITE.format(name=name, subject=subject)))
    return topic_rules.domain_of(data.get("endereco")) if isinstance(data, dict) else ""


# ------------------------------------------------------------ fora do Home Assistant, para mexer no código
_PRETEND = [("Entropy: Zero 3", "Campanha nova de seis horas, com fases abertas e dublagem.", "moddb.com/mods/entropy-zero-3"),
            ("City 17: Os Últimos Dias", "Conta a queda da cidade pelo lado de quem morava nela.", "nexusmods.com/halflife2/mods/1700"),
            ("Texturas em 4K do Projeto Lambda", "Deixa o jogo com cara de novo sem pedir um computador melhor.", "example.com/projeto-lambda")]


def _pretend(prompt):
    """A IA simulada: três novidades de exemplo, com os sites de preferência respeitados."""
    if "exemplo.com.br" in prompt and "novidades" not in prompt:
        return json.dumps({"endereco": {"nexus": "nexusmods.com", "steam": "steampowered.com"}.get(re.search(r"«(.+?)»", prompt)[1].lower(), "")})
    asked = re.search(r"Procure só nestes sites: (.+)\.\n", prompt)
    links = [(n, w, "https://" + link) for n, w, link in _PRETEND if not asked or any(link.startswith(s) for s in asked[1].split(", "))]
    return json.dumps({"paginas": [x[2] for x in links], "novidades": [{"nome": n, "porque": w, "link": link, "quando": ""} for n, w, link in links]}, ensure_ascii=False)
