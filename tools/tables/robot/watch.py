"""A vigia: as páginas e os PDFs oficiais das tabelas que uma pessoa precisa ler (vacinas, ICMS, imposto e a guia do eSocial). Não muda tabela nenhuma: guarda o texto e a impressão
digital de cada um e, quando mudou, diz o que mudou."""
import difflib
import hashlib
import html
import io
import re
import unicodedata
import urllib.parse
import zipfile
import zlib

import fetch

RECIPE = "https://www.gov.br/receitafederal/pt-br/assuntos/meu-imposto-de-renda/tabelas"
CMED = "https://www.gov.br/anvisa/pt-br/assuntos/medicamentos/cmed/precos"
CODE = "https://raw.githubusercontent.com"  # o código aberto, no GitHub
SHEET_BYTES = 12 * 1024 * 1024  # do começo de cada parte da planilha: o cabeçalho está nas primeiras linhas
STATES = "AC AL AM AP BA CE DF ES GO MA MG MS MT PA PB PE PI PR RJ RN RO RR RS SC SE SP TO".split()
# o dia em que alguém imprimiu ou gerou o arquivo não é mudança
PRINTED = re.compile(r"(?i)\s*(?:(?:impress|gerad|emitid)[oa] em\b.*|\d{2}/\d{2}/\d{4},? \d{2}:\d{2}\b.*)")
MAX_DIFF_LINES, MAX_LINE = 40, 300


# ---------- o texto de cada tipo de página ----------

def sentences(text):
    """Uma frase por linha: a quebra de linha da página muda sem o texto mudar."""
    return re.sub(r"(?<=[.;:]) (?=\S)", "\n", " ".join(text.split()))


def read_pdf(url, get):
    pages = []
    for page in fetch.pdf_text(get(url), layout=True).split("\f"):
        lines = [x for x in page.splitlines() if x.strip()]
        for i in (-1, 0):  # o número da página, no pé ou no alto
            if lines and re.fullmatch(r"\s*(?:Página\s+)?\d{1,4}(?:\s*(?:de|/)\s*\d{1,4})?\s*", lines[i]):
                lines.pop(i)
        pages += [x for x in lines if not PRINTED.fullmatch(x)]
    return sentences("\n".join(pages))


def read_pdf_section(start, end):
    """O texto do PDF entre dois títulos; o mesmo título no sumário não conta."""
    def read(url, get):
        found = re.findall(f"{start}(?:(?!{start}).)*?(?={end})", " ".join(read_pdf(url, get).split()))
        if not found:
            raise fetch.WrongPage(f"não achei «{start}» no documento")
        return sentences(found[-1])
    return read


def read_table(url, get):
    """A primeira tabela da página: uma linha por linha."""
    m = re.search(r"(?s)<table.*?</table>", _page(url, get))
    rows = [" | ".join(fetch.plain(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", row)) for row in re.findall(r"(?s)<tr.*?</tr>", m.group() if m else "")]
    if len(rows) < 2:
        raise fetch.WrongPage("não achei a tabela na página")
    return "\n".join(rows)


def read_links(pattern):
    def read(url, get):
        return "\n".join(fetch.links(_page(url, get), url, pattern))
    return read


def read_section(start, end):
    """O texto da página entre dois títulos."""
    def read(url, get):
        text = " ".join(fetch.element_text(_page(url, get), "content-core").split())
        m = re.search(f"{start}.*?(?={end})", text)
        if not m:
            raise fetch.WrongPage(f"não achei «{start}» na página")
        return sentences(m.group())
    return read


def read_phrases(*patterns):
    """As frases da página que dizem cada coisa, uma por linha."""
    def read(url, get):
        text, found = fetch.plain(_page(url, get)), []
        for pattern in patterns:
            m = re.search(pattern, text)
            if not m:
                raise fetch.WrongPage(f"não achei «{pattern}» na página")
            found.append(m.group())
        return "\n".join(found)
    return read


def read_matches(pattern):
    """Tudo o que casa com o padrão na página, uma vez cada, uma por linha: o resto da página pode mudar à vontade."""
    def read(url, get):
        return "\n".join(dict.fromkeys(re.findall(pattern, fetch.plain(_page(url, get)))))
    return read


def read_networks(start="", end=""):
    """As redes de internet escritas na página, uma por linha; com start e end, só as que estão entre os dois títulos."""
    def read(url, get):
        text = fetch.plain(_page(url, get))
        stop = text.find(end) if end else len(text)
        begin = text.rfind(start, 0, max(stop, 0)) if start else 0
        found = re.findall(r"(?<![\w.:])(?:\d{1,3}(?:\.\d{1,3}){3}|[0-9a-f]{1,4}:[0-9a-f:]*:)/\d{1,3}(?!\w)", text[begin:stop]) if stop >= 0 and begin >= 0 else []
        if not found:
            raise fetch.WrongPage(f"não achei as redes{f' em «{start}»' if start else ''} na página")
        return "\n".join(dict.fromkeys(found))
    return read


def read_link(label):
    """O endereço do link com este texto."""
    def read(url, get):
        for target, inside in re.findall(r'(?is)<a\b[^>]*?href="([^"]{1,500})"[^>]*>(.*?)</a>', _page(url, get)):
            if fetch.plain(inside) == label:
                return html.unescape(target)
        raise fetch.WrongPage(f"não achei o link «{label}» na página")
    return read


def read_states(url, get):
    """A tabela dos estados: uma linha por estado, com as alíquotas."""
    rows = {}
    for row in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", _page(url, get)):
        cells = [" ".join(html.unescape(re.sub(r"<[^>]*>", " ", c)).split()) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", row)]
        if cells and cells[0] in STATES and any("%" in c for c in cells):
            rows.setdefault(cells[0], " | ".join(cells))
    if len(rows) != len(STATES):
        raise fetch.WrongPage(f"achei {len(rows)} dos 27 estados")
    return "\n".join(rows[s] for s in STATES)


CONSUMER = re.compile(r"\b(?:pmc|precos? maximos? (?:de venda )?(?:ao|do|para o) consumidor)\b")


def price_sheet(url, get):
    """A planilha da lista do consumidor, achada como o `cmed.py` do EconomIA acha: pelo que o link diz que é, no texto ou no nome do arquivo."""
    found = []
    for href, text in re.findall(r"""(?i)<a\b[^>]*?\bhref=["']([^"'<>\s]{1,500})["'][^>]*>([^<]*)""", _page(url, get)):
        address = urllib.parse.urljoin(url, html.unescape(href))
        name = re.sub(r"[\s_-]+", " ", unicodedata.normalize("NFKD", f"{text} {address.split('.xlsx')[0].rsplit('/', 1)[-1]}".lower()).encode("ascii", "ignore").decode())
        if re.search(r"(?i)\.xlsx(?:/@@download/file|/view)?$", address) and fetch.allowed(address) and CONSUMER.search(name) and not re.search(r"\b(?:pmvg|governo)\b", name):
            found.append(address.removesuffix("/view"))
    if not found:
        raise fetch.WrongPage("não achei a planilha na página")
    return get(max(found))


def read_price_columns(url, get):
    """As colunas de preço máximo da planilha da CMED: uma nova quer dizer que um estado mudou para uma alíquota que não existia."""
    rates = {m[1] for cell in _header(price_sheet(url, get)) if (m := RATE.fullmatch(cell))}
    if len(rates) < 5:
        raise fetch.WrongPage("não achei as colunas na planilha")
    return "\n".join(f"PMC {r}%" for r in sorted(rates, key=lambda r: float(r.replace(",", "."))))


# as colunas que o `cmed.py` lê pelo nome; as duas últimas, pelo começo: o resto muda de um ano para o outro
PRICE_FIELDS = ("SUBSTÂNCIA", "CNPJ", "LABORATÓRIO", "EAN 1", "EAN 2", "EAN 3", "PRODUTO", "APRESENTAÇÃO", "REGIME DE PREÇO", "RESTRIÇÃO HOSPITALAR", "ICMS 0%", "TARJA", "TIPO DE PRODUTO", "COMERCIALIZAÇÃO")


def read_price_fields(url, get):
    """Das colunas que o EconomIA lê pelo nome, as que a planilha tem: a que some daqui parou de ser lida lá."""
    cells = _header(price_sheet(url, get))
    return "\n".join(name for name in PRICE_FIELDS if any(cell == name or name in PRICE_FIELDS[-2:] and cell.startswith(name) for cell in cells))


RATE = re.compile(r"PMC (\d{1,2}(?:,\d)?) ?%")


def _header(data):
    """Os nomes das colunas: a primeira linha que tem o preço máximo de alguma alíquota. Vazio sem ela."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            def start(name):
                with z.open(name) as f:
                    return f.read(SHEET_BYTES).decode("utf-8", "replace")
            texts = [html.unescape("".join(re.findall(r"<t(?:\s[^>]*)?>([^<]*)</t>", x))) for x in start("xl/sharedStrings.xml").split("</si>")]
            for name in (n for n in z.namelist() if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)):
                for row in start(name).split("</row>")[:300]:
                    cells = [" ".join(texts[int(i)].split()) for i in re.findall(r'<c\s[^>]*t="s"[^>]*><v>(\d{1,7})</v>', row) if int(i) < len(texts)]
                    if any(RATE.fullmatch(cell) for cell in cells):
                        return cells
    except (KeyError, EOFError, zlib.error, zipfile.BadZipFile) as e:
        raise fetch.WrongPage("a planilha não abriu") from e
    return []


def _page(url, get):
    return get(url).decode("utf-8", "replace")


# ---------- o que vigiar ----------

# (nome, as tabelas que dependem dela, o que é, o endereço ou None: o source da primeira, como ler). Sem tabela, quem lê o serviço é o próprio módulo, e o «o que é» diz qual
PAGES = [
    ("vaccines-instruction", ("vaccines",), "Instrução Normativa do Calendário Nacional de Vacinação", None, read_pdf),
    ("vaccines-list", ("vaccines",), "Publicações de vacinação do Ministério da Saúde (a instrução do ano que vem)", "https://www.gov.br/saude/pt-br/vacinacao/publicacoes",
     read_links(r"instrucao-normativa[^/]*calendario")),
    ("tax-investments", ("investment-tax",), "Receita Federal: imposto sobre os rendimentos de capital em 2026", f"{RECIPE}/2026", read_section("Rendimentos de Capital", "Participação nos Lucros")),
    ("tax-education", ("income-tax",), "Receita Federal: os limites anuais do imposto de renda de 2026", f"{RECIPE}/2026", read_section("Dedução anual por dependente", "Tabela de Redução Anual")),
    ("tax-years", ("investment-tax", "income-tax"), "Receita Federal: as tabelas de cada ano (a do ano que vem)", RECIPE, read_links(r"/tabelas/20\d\d$")),
    # a página do Planalto derruba a conexão do robô
    ("consumer-law", ("consumer-law",), "Código de Defesa do Consumidor, na Câmara dos Deputados: os artigos 26, 49 e 50", None,
     read_phrases(*(rf"Art\. {n}\. .{{40,4000}}?(?= Art\. {n + 1}\b)" for n in (26, 49, 50)))),
    ("domestic-worker", ("domestic-worker",), "eSocial, Manual do Empregador Doméstico: o vencimento da guia e quem é empregado doméstico",
     "https://www.gov.br/esocial/pt-br/empregador-domestico/manual-do-empregador-domestico",
     read_phrases(r"O DAE emitido dentro do prazo.{1,300}?dia não útil", r"presta serviços de forma contínua.{1,300}?dias por semana")),
    ("health-plan", ("health-plan",), "ANS: em quantos dias o plano de saúde paga um reembolso", None, read_phrases(r"efetuar o pagamento do reembolso no prazo.{1,120}?beneficiário")),
    ("savings-law", ("savings-rule",), "Câmara dos Deputados: quanto a poupança rende (Lei 8.177/1991, art. 12, II)", None, read_phrases(r"como remuneração adicional, por juros de: a\).{1,600}?nos demais casos")),
    ("card-iof", ("card-iof",), "Câmara dos Deputados: o IOF da compra no exterior com o cartão (Decreto 6.306/2007, art. 15-B, VII)", None, read_phrases(r"VII - nas operações de câmbio destinadas.{1,400}?inciso VIII: .{1,400}?(?= VIII - )")),
    ("age-ratings", ("age-ratings",), "Ministério da Justiça: as portarias da classificação indicativa (uma nova pode criar uma faixa)", None, read_matches(r"Portaria MJ(?:SP)? ?n[º°] ?[\d.]+,? de \d{4}")),
    ("pharmacy-diapers", ("popular-pharmacy",), "Farmácia Popular: quem leva a fralda geriátrica e o que apresenta (o primeiro de `outros`)", "https://www.gov.br/saude/pt-br/composicao/sectics/farmacia-popular",
     read_phrases(r"(?i)idade igual ou superior a 60.{1,120}?deficiência", r"(?i)prescrição, laudo ou atestado médico.{1,120}?fralda geriátrica")),
    ("pharmacy-pads", ("popular-pharmacy",), "Farmácia Popular: quem leva o absorvente e o que apresenta (o segundo de `outros`)", "https://www.gov.br/saude/pt-br/composicao/saps/dignidade-menstrual",
     read_phrases(r"(?i)10 (?:a|e) 49 anos", r"(?i)autorização.{1,200}?Meu SUS Digital")),
    ("cloudflare-check", ("robot-walls",), "Cloudflare: como se reconhece uma página de verificação dela", None, read_phrases(r"will have the cf-mitigated header.{1,60}", r"For the cf-mitigated header,.{1,60}? valid value")),
    ("claude-networks", ("known-networks",), "Anthropic: os endereços de onde o Claude chama um conector (Outbound IP addresses)", None, read_networks("Outbound IP addresses", "Which traffic uses which range")),
    ("claude-callback", ("known-networks",), "Anthropic: para onde o Claude volta depois do login num conector (Callback URLs). O manual também diz, em `docs/topics/correria/mcp.md` do CorrerIA", "https://claude.com/docs/connectors/building/authentication.md",
     read_matches(r"https?://[\w.-]+/[\w./-]*auth_callback\b")),
    ("cloudflare-ipv4", ("known-networks",), "Cloudflare: as redes dela em IPv4. As casas leem sozinhas; a tabela é a reserva", "https://www.cloudflare.com/ips-v4", read_networks()),
    ("cloudflare-ipv6", ("known-networks",), "Cloudflare: as redes dela em IPv6. As casas leem sozinhas; a tabela é a reserva", "https://www.cloudflare.com/ips-v6", read_networks()),
    ("notebook-limits", ("service-limits",), "Google: os limites da API do Gemini Notebook", None,
     read_phrases(r"CreateSource \d[\d,]* requests per minute \(RPM\) per user", r"Maximum inline text_content payload size .{1,40}?\)", r"Maximum uploaded file size .{1,60}?bytes\)")),
    ("telegram-limits", ("service-limits",), "Telegram: o tamanho de uma mensagem e o do arquivo que um bot baixa", "https://core.telegram.org/bots/api",
     read_phrases(r"Text of the message to be sent, 1-\d+ characters", r"bots can download files of up to \d+ ?MB")),
    ("google-places-page", ("google-limits",), "Google: quantos lugares cabem num pedido por texto (`servicos.lojas_texto.por_pedido`) e quantos ele dá ao todo (isso vezes `servicos.lojas_texto.paginas`)", "https://developers.google.com/maps/documentation/places/web-service/text-search?hl=en",
     read_phrases(r"API returns at most \d+ results on each page", r"returns a maximum of \d+ results across all pages")),
    ("google-places-nearby", ("google-limits",), "Google: quantos lugares cabem num pedido por perto (`servicos.lojas_perto.por_pedido`)", "https://developers.google.com/maps/documentation/places/web-service/nearby-search?hl=en",
     read_phrases(r"Must be between \d+ and \d+ \(default\) inclusive")),
    ("google-routes-size", ("google-limits",), "Google: quantas paradas cabem num caminho (`servicos.rotas.por_pedido`) e quantas lojas num pedido de distância (`servicos.distancias.por_pedido`)", "https://developers.google.com/maps/documentation/routes/usage-and-billing?hl=en",
     read_phrases(r"intermediate waypoints per ComputeRoutes request is \d+", r"elements per ComputeRouteMatrix request otherwise is \d+")),
    ("brave-rate", ("service-limits",), "Brave: as buscas por segundo do plano Search (`brave.por_segundo`)", "https://brave.com/search/api/", read_phrases(r"Capacity \d+ queries per second")),
    ("giveaway-stores", ("giveaway-stores",), "GamerPower: as lojas que ela conhece", None, read_phrases(r"Platforms Available .{60,900}?(?= Giveaway Types)")),
    ("sensor-attributes", ("service-limits",), "Home Assistant: o tamanho dos atributos de um sensor que o histórico guarda (`home_assistant.atributos_bytes`)", f"{CODE}/home-assistant/core/dev/homeassistant/components/recorder/db_schema.py",
     read_matches(r"MAX_STATE_ATTRS_BYTES = \d+")),
    ("tavily-sites", ("service-limits",), "Tavily: quantos sites cabem numa pesquisa (`tavily.sites`). Quem divide é o `apps/correria/app/ai/web_research.py`", "https://docs.tavily.com/documentation/api-reference/endpoint/search.md",
     read_matches(r"Maximum \d+ domains")),
    ("openai-sites", ("service-limits",), "OpenAI: quantos sites cabem no filtro da pesquisa (`chatgpt.sites`). Quem divide é o `apps/correria/app/ai/web_research.py`", "https://developers.openai.com/api/docs/guides/tools-web-search.md",
     read_matches(r"up to \d+ `?(?:allowed|blocked)_domains")),
    ("tavily-usage", (), "Tavily: a rota que diz os créditos da conta. Quem lê é o `apps/correria/app/integrations/tavily.py`", "https://docs.tavily.com/documentation/api-reference/endpoint/usage.md",
     read_matches(r"\b[a-z]+_(?:usage|limit)\b")),
    ("microsoft-errors", ("service-errors",), "Microsoft: o que quer dizer cada código do login que o CorrerIA explica", None,
     read_phrases(*(rf"{code} (?:(?!AADSTS).){{20,120}}" for code in ("AADSTS7000218", "AADSTS700016", "AADSTS50194", "AADSTS650059")))),
    ("google-errors", ("service-errors",), "Google Drive: os motivos de recusa por limite e por falta de espaço", "https://developers.google.com/workspace/drive/api/guides/handle-errors",
     read_matches(r"\b[a-zA-Z]+(?:LimitExceeded|QuotaExceeded)\b")),
    ("calendar-errors", ("service-errors",), "Google Agenda: os motivos de recusa por limite (`google.limite`)", "https://developers.google.com/workspace/calendar/api/guides/errors?hl=en",
     read_matches(r"\b[a-zA-Z]*(?:LimitExceeded|[qQ]uotaExceeded)\b")),
    ("gemini-terms", ("speech-privacy",), "Google: o que os termos da Gemini API dizem do que ele faz com o que recebe, no nível grátis e no pago", "https://ai.google.dev/gemini-api/terms",
     read_phrases(r"When you use Unpaid Services.{1,900}?consistent with our", r"human reviewers may.{1,200}?\.", r"When you use Paid Services.{1,500}?to improve our products")),
    # as regras da v5 ainda mandam dar o crédito com a página da v4: quando a v5 ganhar a dela, o endereço da tabela muda
    ("safe-browsing-credit", ("service-addresses",), "Google: a página do crédito que as regras do Safe Browsing pedem (`safe_browsing_advisory`)", "https://developers.google.com/safe-browsing/reference/Appropriate.Usage?hl=en",
     read_link("Safe Browsing Advisory")),
    # quem entrega o aviso de cada navegador: o código dele ou a documentação da empresa
    ("push-chrome", ("push-services",), "Chromium: o servidor dos avisos do Chrome e do Edge no Android", f"{CODE}/chromium/chromium/main/components/push_messaging/push_messaging_constants.cc", read_matches(r"https://[\w.-]+(?=/)")),
    ("push-firefox", ("push-services",), "Firefox: o serviço de avisos que ele usa", f"{CODE}/mozilla-firefox/firefox/main/modules/libpref/init/all.js", read_phrases(r'dom\.push\.serverURL", "[^"]{1,200}"')),
    ("push-mozilla", ("push-services",), "Mozilla: o endereço dos avisos na documentação do serviço dela", f"{CODE}/mozilla-services/autopush-rs/master/docs/src/http.md", read_matches(r"https://[\w.-]+(?=/wpush/)")),
    ("push-windows", ("push-services",), "Microsoft: os servidores de avisos do Windows (o Edge no computador)", "https://learn.microsoft.com/en-us/windows/apps/develop/notifications/push-notifications/firewall-allowlist-config",
     read_matches(r"\*\.[\w.]{1,80}\.com\b")),
    ("push-safari", ("push-services",), "Apple: os servidores de avisos do Safari", "https://developer.apple.com/tutorials/data/documentation/usernotifications/sending-web-push-notifications-in-web-apps-and-browsers.json",
     read_matches(r"https:\\?/\\?/\*\.[\w.]{1,80}\w")),
    ("peak-hours", ("peak-hours",), "ANEEL: o painel dos postos tarifários das distribuidoras (só abre na tela: aqui, só se ele muda de endereço)",
     "https://www.gov.br/aneel/pt-br/centrais-de-conteudos/relatorios-e-indicadores/tarifas-e-informacoes-economico-financeiras", read_link("Postos Tarifários das Distribuidoras")),
    ("peak-length", ("peak-hours",), "ANEEL: quantas horas seguidas dura a hora mais cara (`horas_da_ponta`)", "https://www.gov.br/aneel/pt-br/assuntos/tarifas/entenda-a-tarifa/postos-tarifarios",
     read_phrases(r"período diário de \d{1,2} ?h(?:oras)? consecutivas")),
    ("map-servers", ("service-addresses",), "wiki do OpenStreetMap: os servidores públicos do mapa das lojas (Overpass). Quem usa é o `apps/economia/app/integrations/overpass.py`", "https://wiki.openstreetmap.org/wiki/Overpass_API",
     read_matches(r"https://[\w./-]+/interpreter\b")),
    ("map-terms", ("service-addresses",), "dresel.systems: o que o primeiro servidor do mapa das lojas aceita e o limite dele", "https://ovp.dresel.systems/faq.html",
     read_phrases(r"Darf ich den Dienst kommerziell nutzen\?.{1,400}?\.", r"Brauche ich einen API-Schlüssel.{1,900}?gern gesehen\.", r"Was gilt als faire Nutzung\?.{1,900}?(?=Daten Welcher)", r"Welche Limits gibt es.{1,1700}?(?=Dein Kontingent)")),
    ("map-terms-spare", ("service-addresses",), "Private.coffee: as condições do segundo servidor do mapa das lojas", "https://overpass.private.coffee/", read_phrases(r"4\. User Obligations.{1,3000}?(?=7\. Reliability)")),
    # o rastreio de encomendas do CorrerIA (o `pacotevicio.py`): o endereço com a versão está na tabela, e o resto o módulo lê da resposta
    ("parcel-couriers", ("service-addresses",), "PacoteVício: as transportadoras do catálogo e o que cada uma pede. As casas leem sozinhas", "https://painel.pacotevicio.dev/docs/couriers",
     read_matches(r'"id": "[^"]{1,40}", "name": "[^"]{1,60}", "required_headers": \[[^\]]{0,200}\]')),
    ("parcel-api", ("service-addresses",), "PacoteVício: a versão da API e a regra do crédito no plano grátis (o `parcel-tracking.js` e o `pacotevicio.py` o mostram)", "https://painel.pacotevicio.dev/docs/getting-started",
     read_phrases(r"prefixo de versão /v\d+", r"o primeiro item é a atribuição.{1,400}?chaves de API")),
    ("parcel-errors", ("service-addresses",), "PacoteVício: os códigos de erro que o `tracking.py`, no CorrerIA, explica", "https://painel.pacotevicio.dev/docs/errors", read_matches(r"\b[45]\d\d [a-z]+(?:_[a-z]+)+\b")),
    ("parcel-plans", ("service-addresses",), "PacoteVício: o preço e as consultas de cada plano. O manual não diz número nenhum; confira se ainda há um plano grátis", "https://pacotevicio.dev/llms.txt",
     read_matches(r"\| [^|]{1,40} \| R\$ [\d.,]+ \| [\d.]+ \| [^|]{1,40} \|")),
    # as bases do código de barras (o `shared/python/open_facts.py` e o `barcodes.py` do InventarIA)
    ("open-facts-api", ("service-addresses", "service-limits"), "Open Food Facts: as versões da API, a que está valendo, e as leituras por minuto", f"{CODE}/openfoodfacts/openfoodfacts-server/main/docs/api/index.md",
     read_matches(r"\| \**v\d[^|]{0,60}\| [^|]{3,90}\||\d+ req/min/IP address for all read product queries")),
    ("open-facts-changes", ("service-addresses",), "Open Food Facts: o que mudou em cada versão da API", f"{CODE}/openfoodfacts/openfoodfacts-server/main/docs/api/ref-api-and-product-schema-change-log.md",
     read_matches(r"### 20\d\d-\d\d\b[^#]{0,60}? API version [\d.]+")),
    ("si5-api", ("service-addresses",), "SI5 Global: a versão da API e o que o plano grátis dá (o InventarIA lê o limite da resposta)", "https://global.si5.com.br/openapi.json",
     read_phrases(r'"title": "SI5 Global API", "version": "[^"]{1,20}"', r"Free plan: [^.]{1,120}\.")),
    ("icms-columns", ("medicine-icms",), "Anvisa: as alíquotas que a planilha de preços tem", CMED, read_price_columns),
    ("cmed-fields", (), "Anvisa: as colunas da planilha de preços que o EconomIA lê pelo nome. Quem lê é o `apps/economia/app/integrations/cmed.py`", CMED, read_price_fields),
    ("mercado-livre-condition", (), "SerpApi: como a resposta do Mercado Livre separa os novos dos usados. Quem lê é o `shared/python/mercado_livre_condition.py`, no EconomIA e no InventarIA", "https://serpapi.com/mercado-libre-search-api",
     read_matches(r'"name": "(?:Novo|Usado)", "value": "[^"]{3,60}"')),
    # o texto da RDC está no Diário Oficial, que não deixa robô ler; este documento da Anvisa diz os alimentos e ganha edição nova quando a lista muda
    ("allergens-list", ("allergens",), "Anvisa, perguntas e respostas sobre alergênicos: os alimentos que o rótulo destaca", "https://www.gov.br/anvisa/pt-br/centraisdeconteudo/publicacoes/alimentos/perguntas-e-respostas-arquivos/rotulagem-de-alergenicos.pdf/@@download/file",
     read_pdf_section(r"17\. Como foi definida a lista dos principais alimentos alergênicos\?", r"18\. Como faço")),
    # quando um estado vai mudar de endereço, esta lista diz antes, com as datas; a da consulta pela chave se põe em dia sozinha (o receipt_portals.py)
    ("receipt-portals-qr", ("receipt-portals",), "ENCAT: o endereço do QR Code da nota em cada estado", "https://nfce.encat.org/desenvolvedor/qrcode/", read_table),
    ("icms-states", ("medicine-icms",), "Brasil Indicadores: o ICMS geral de cada estado (não é fonte oficial: confira na lei do estado)", "https://brasilindicadores.com.br/icms/", read_states),
    # sem tabela: quem aprende a novidade é o código
    ("claude-version", (), "Anthropic: a versão da API do Claude (o `apps/correria/app/ai/provider_apis.py`)", "https://platform.claude.com/docs/en/api/versioning.md", read_matches(r"\b20\d\d-\d\d-\d\d\b")),
    ("claude-web-search", (), "Anthropic: as versões da busca na internet do Claude (o `apps/correria/app/ai/provider_apis.py`)", "https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool.md",
     read_matches(r"web_search_20\d{6}")),
    ("claude-tool-search", (), "Anthropic: as versões da busca de ferramentas do Claude (o `apps/correria/app/ai/direct.py`)", "https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool.md",
     read_matches(r"tool_search_tool_bm25_20\d{6}")),
    ("claude-fallback", (), "Anthropic: as versões da reserva automática do Claude (o `FALLBACK_BETA` do `apps/correria/app/ai/provider_apis.py`)",
     "https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback/server-side-fallback.md", read_matches(r"server-side-fallback-20\d\d-\d\d-\d\d")),
    ("brapi-plan", (), "brapi: o que o plano grátis dá (o `apps/gerencia/app/integrations/stock_quotes.py`)", "https://brapi.dev/pricing", read_phrases(r"Gratuito · R\$ 0 /mês .{10,120}?ativos? por requisição · [^·]{3,60}")),
    ("pluggy-news", (), "Pluggy: as novidades de cada mês, onde ela avisa o que vai acabar (o `apps/gerencia/app/integrations/pluggy.py`)", "https://docs.pluggy.ai/changelog",
     read_matches(r"v 20\d\d\.\d\d Publicado \d+ de \w+ de 20\d\d")),
]


def fingerprint(text):
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()


def difference(before, now):
    """As frases que saíram (-) e as que entraram (+), até um limite."""
    changed = [x for x in difflib.unified_diff(before.splitlines(), now.splitlines(), lineterm="", n=0) if x[:1] in "+-" and x[:3] not in ("+++", "---")]
    lines = [x[:MAX_LINE] + ("…" if len(x) > MAX_LINE else "") for x in changed[:MAX_DIFF_LINES]]
    return "\n".join(lines + ([f"… e mais {len(changed) - MAX_DIFF_LINES} linhas"] if len(changed) > MAX_DIFF_LINES else []))


def read_all(sources, due=lambda name: True, get=fetch.download):
    """({nome: o texto de agora}, {nome: por que não abriu}, {nome: o que não foi entendido}). sources: {tabela: o endereço da fonte dela}; due(nome): se é a vez desta página."""
    texts, failed, wrong = {}, {}, {}
    for name, tables, _, url, read in PAGES:
        if not due(name):
            continue
        try:
            text = read(url or sources[tables[0]], get)
            if not text:
                raise fetch.WrongPage("a página veio sem o que ler")
            texts[name] = text
        except fetch.FetchError as e:
            failed[name] = str(e)
        except fetch.WrongPage as e:  # uma página de forma nova não para as outras
            wrong[name] = str(e)
        except (ValueError, LookupError) as e:
            wrong[name] = f"não entendi a página ({type(e).__name__})"
    return texts, failed, wrong


def compare(saved, before, texts, sources, today):
    """Cada página contra a guardada: (o que guardar, as que mudaram). saved: {nome: {fingerprint, since}}; before: {nome: o texto guardado}. A primeira leitura de
    uma página só é guardada."""
    state, changes = dict(saved), []
    for name, tables, title, url, _ in PAGES:
        if name not in texts:
            continue
        mark = fingerprint(texts[name])
        old = saved.get(name)
        if old and old["fingerprint"] == mark:
            continue
        state[name] = {"title": title, "url": url or sources[tables[0]], "fingerprint": mark, "since": today}
        if old:
            changes.append({"name": name, "tables": tables, "title": title, "url": url or sources[tables[0]], "fingerprint": mark, "difference": difference(before.get(name, ""), texts[name])})
    return state, changes
