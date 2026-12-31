"""Os apps da família ligados ao CorrerIA. Cada um, com a opção ligada nele, grava share/<app>/correria.json ({app, nome, assunto, url,
ip_url, chave, ferramentas?, rota?, anexos?, tela?, novos?}); o CorrerIA lê esses arquivos e chama com Authorization: Bearer <chave> e
X-App: CorrerIA:

- ferramentas: GET <url><ferramentas> → {instrucoes, ferramentas: [{nome, titulo, descricao, entrada, grava, apaga}]} e POST {nome,
argumentos, pessoa, cliente} → {texto} (400 {erro}: argumento inválido, a IA tenta de novo);
- rota (só quem responde com a IA dele, hoje o GerencIA, para fotos e PDFs): POST {texto, historico, pessoa, canal, anexo?} → {resposta};
- tela: o endereço da tela do app no navegador (/api/hassio_ingress/<token>); novos: [{tipo, nome, ic}], o que dá para criar pela janela
de cadastro."""
import contextlib
import glob
import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request

from services import number_options
from shared import ai_errors
from shared.text import fold_keep_spaces

ARCHIVE_FILE = "correria.json"
APP_RE = re.compile(r"^[a-z0-9]{1,20}$")
RESERVED = {"casa", "correria", "internet"}  # os apps daqui (a casa, as ferramentas próprias e a pesquisa)
NAME_RE = re.compile(r"^[a-z0-9_]{1,40}$")
MAX_TOOLS = 300  # de cada app; o tools/tool_count.py reprova antes de um chegar perto
# O que está ligado em cada app (o recursos do correria.json): {"<id>": true|false}; sem o mapa ou sem a chave, ligado
FEATURE_RE = re.compile(r"^[a-z][a-z0-9_]{0,30}$")
MAX_RESOURCES = 40
MAX_TEXT = 60000      # o resultado de uma ferramenta que a IA lê de uma vez
TOO_LONG = "\n(A resposta é maior que isto e o resto não veio. Peça um período menor, uma busca ou uma parte de cada vez.)"

# As palavras de cada app, para escolher quando há mais de um (o "assunto" do arquivo também conta) e para achar as ferramentas que vão para
# a IA (tool_scope.py). A que termina em * vale como começo (gast*: gasto, gastei, gastando), e as FRASES valem VALID_SENTENCE
WORDS = {
    "gerencia": "gast* paguei pag* conta contas fatura* cartao cartoes sald* dinheiro real reais investi* rend* patrimonio salario receb* "
                "mercado banco bancos despesa* caixa compra compras boleto* pix lanca lancar lancei lancou lancamento* orcament* parcel* "
                "juros emprestimo* divida* credito debito beneficio* milhas meta metas assinatura* cambio dolar* euro euros cotac* luz kwh "
                "previs* financ* comprometid* sobra sobrou extrato* limite*",
    "cronologia": "agend* compromisso* evento* remedio* rotina* lembrete* consulta* aniversari* calendario* amanha semana horario* feriado* "
                  "ponte pontes ferias placar recompensa* premio* demerito* dentista medic* reuniao reunioes viage* viajar marcar marcado "
                  "marcada manutenc* vacina* comprimido* capsula* dose doses reveza* revezam",
    "resolvia": "tarefa* lista listas fazer pendente* pontos limpar limpeza afazer* atrasad* concluir conclui* repeticao repeticoes "
                "responsave* faxina arrumar",
    "inventario": "item itens comodo* inventari* seguro garantia* equipamento* consumive* cadastra cadastrar cadastre estoque duracao dura "
                  "guardad* guardei movel moveis eletrodomestico* eletronico* aparelho* objeto* fipe veiculo* venda vender vendi vendido* "
                  "emprestei emprestou emprestamos emprestad* devolve* devolvi* etiqueta* validade* duplicad*",
    "economia": "oferta* preco* cupo* encarte* farmacia* supermercado* reposic* repor promoc* barat* caro caros custa custam custo* loja lojas "
                "produto* marca marcas gasolina etanol diesel combustive* posto postos frete carrinho feira* padaria acougue hortifruti "
                "desconto* mercado mercados comprei comprar reclam* confiavel confiaveis",
    "memoria": "anotacao anotacoes anota anote anotar nota notas folha folhas bloco blocos caderno* escrev* link links ideia ideias receita receitas",
    "odisseia": "filme* serie* episodio* temporada* assistir assisti assistindo vendo vi netflix streaming colecao saga* livro* jogo* jogar "
                "jogando lendo leitura anime* documentario* cinema",
    "casa": "luz luzes lampada* liga ligar ligue desliga* acend* temperatura graus ar condicionado tomada* cortina* persiana* portao porta "
            "portas janela* alarme* fechadura* tranca trancar destranca* sensor* energia consumo kwh tempo clima chuva chov* previs* umidade "
            "camera* aspirador* televisao tv som volume musica cena* abre abrir fecha fechar aquecedor* ventilador* bateria* garagem",
    "youtube": "youtube video videos tocar toca clipe clipes",
    # As de mudar o próprio CorrerIA (o quadro, as rondas, as opções, a Memória da IA, o backup, o notebook)
    "correria": "quadro* ronda* opcao opcoes configur* esquec* backup* notebook* etapa* resumo_do_dia aviso avisos recolher planilha* documento* "
                "google drive governo radio*",
    # O extra MCP Brasil (extras/mcp-brasil), quando quem administra o ligou: o id é o do cadastro (mcp_external.montar)
    "mcpbrasil": "cep ddd cnpj isbn feriado* selic cdi ipca inflacao dolar euro cotac* dengue zika chikungunya hospita* upa upas ubs mare mares queimada* "
                 "noticia* populacao habitantes",
}
# O jeito de perguntar que diz o app sem uma palavra dele («onde está a furadeira?», «tenho leite em casa?»)
SENTENCES = {
    "correria": re.compile(r"\bvigi(?:a|e|ar|ando|ada|adas)\b|\b(?:avis\w{1,4}|fica\w{0,3} de olho)\b[^\n]{0,120}\b(?:mudar|mudarem|baixar|voltar|abrir|abrirem|aparecer|sair)\b[^\n]{0,200}(?:https?://|\bpagina|\bsite|\blink)"
                           r"|\bassuntos?\b|\bacompanh\w{1,5}\b|\bnovidades?\b|\b(?:a cada|tod[oa]s?|de \w{1,12} em) [^\n]{1,30}\b(?:me (?:conta|conte|manda|mande|avisa|avise|diz|diga|fala)|pesquis\w{1,4})\b"
                           r"|\bme (?:conta|conte|manda|mande|avisa|avise|diz|diga|fala)\b[^\n]{0,120}\b(?:lancament\w{1,3}|lanc\w{1,4}|sair|saiu|sairem|nov[oa]s?)\b|\bprefer\w{2,7}\b[^\n]{0,60}\bsites?\b|\bda preferencia\b"),
    "inventario": re.compile(r"\bonde (?:esta|estao|fica|ficam|guardei|guardamos|deixei|coloquei|botei)\b|"
                             r"\b(?:tenho|temos) (?:um|uma|algum|alguma|alguns|algumas)\b|\bem casa\b"),
    "economia": re.compile(r"\blistas? de compras?\b|\bnota fiscal\b|\bcupom fiscal\b|\bnotinha\b|\bmais barat"),
    "resolvia": re.compile(r"\b(?:para|por|a) fazer\b"),
    "cronologia": re.compile(r"\bde quem e a vez\b|\ba vez (?:e )?de quem\b|\bultimo dia (?:util )?do mes\b"),
    "gerencia": re.compile(r"\bconta de (?:luz|agua|gas|internet|telefone|celular)\b|\bquanto (?:gastei|gastamos|paguei|pagamos|devo|tenho|sobra)\b"),
}
VALID_SENTENCE = 2


def _vocab(app_id):
    """As palavras de um app: (as inteiras, os começos das que terminam em *)."""
    ws = WORDS.get(app_id, "").split()
    return {w for w in ws if not w.endswith("*")}, tuple(w[:-1] for w in ws if w.endswith("*"))


# Palavras do assunto de um app que qualquer frase tem: não dizem de que app é o pedido
COMMON_ONES = frozenset("para pela pelo pelas pelos casa como cada mais menos onde quando quem qual quais isso esse essa esses essas este esta "
                   "estes estas tudo todo toda todos todas outro outra outros outras entre sobre seus suas dele dela deles delas fica ficam "
                   "chegam chega pode podem cada".split())
VALID_NAME = 3  # o nome do app na frase («põe no inventário») vale mais que uma palavra do assunto


# Os apps da família, na ordem da tela (a do nome): a tela mostra todos, e diz qual está com a integração desligada
FAMILY = (
    ("cronologia", "CronologIA", "agenda da família: compromissos, rotinas da casa, remédios, contas, manutenção e recompensas"),
    ("economia", "EconomIA", "compras da casa: a lista de compras, os preços das lojas do bairro e online, ofertas e cupons"),
    ("gerencia", "GerencIA", "finanças da casa: caixa, gastos, contas a pagar, cartões, investimentos, patrimônio, metas, benefícios e milhas"),
    ("inventario", "InventarIA", "inventário da casa: cômodos, itens com valor, garantias, notas fiscais, manuais, consertos, consumíveis e os bens"),
    ("memoria", "MemorIA", "anotações em blocos (cadernos): folhas, categorias e links"),
    ("odisseia", "OdisseIA", "filmes, séries, jogos e livros da casa: o que cada um quer ver (jogar, ler) ou já viu (jogou, leu), episódios, categorias e onde assistir"),
    ("resolvia", "ResolvIA", "listas de tarefas da casa: o que fazer, prazos, compras, repetição e pontos"),
)


# o que a pessoa lê quando a IA falha (shared/ai_errors.py); o texto inteiro do provedor fica no registro e no Uso da IA
LIMIT = ai_errors.PHRASES[ai_errors.LIMIT]
OFFLINE = ai_errors.NO_ANSWER


def raw_error(text) -> bool:
    """O texto é o erro do provedor da IA como ele veio (JSON com status e code, ou UNAVAILABLE), e não uma resposta."""
    t = str(text or "")
    return (ai_errors.has_code(t) or ai_errors.kind(t) == ai_errors.DOWN) and ("{" in t or len(t) < 400)


def ai_sentence(error) -> str:
    """A frase para a pessoa, pelo texto do erro da IA."""
    return ai_errors.phrase(error)


APP_PANEL_RE = re.compile(r"^/app/[a-z0-9_]{3,80}$")


def panel_of(a):
    """O endereço do app dentro do Home Assistant (/app/<slug>), para os links das Rondas: o `painel` do arquivo ou o nome da máquina do
    `url` (http://a1b2c3d4-inventario:8099 → /app/a1b2c3d4_inventario). Fora do Home Assistant (um IP, localhost), None: sem link."""
    p = str(a.get("painel") or "")
    if APP_PANEL_RE.match(p):
        return p
    m = re.match(r"^https?://([a-z0-9]+-[a-z0-9-]+)(:\d+)?$", str(a.get("url") or "").rstrip("/"))
    p = "/app/" + m.group(1).replace("-", "_") if m else ""
    return p if APP_PANEL_RE.match(p) else None


# O endereço da tela de cada app e o que dá para criar nela
SCREEN_RE = re.compile(r"^/api/hassio_ingress/[A-Za-z0-9_-]+$")
KIND_RE = re.compile(r"^[a-z_]{1,20}$")
IC_RE = re.compile(r"^[a-z0-9-]{1,30}$")
MAX_NEW = 12
MAX_NEW_NAME = 30


def screen_of(a):
    """O endereço da tela do app no navegador (/api/hassio_ingress/<token>), sem a barra do fim; o que não for isso, ""."""
    t = a.get("tela").rstrip("/") if isinstance(a.get("tela"), str) else ""
    return t if SCREEN_RE.fullmatch(t) else ""


def new_of(a):
    """O que dá para criar no app ([{tipo, nome, ic}], na ordem dele): o tipo em [a-z_] (até 20), o nome curto (até 30, sem
    quebras de linha), o ícone em [a-z0-9-] (até 30; outro vira "", e a tela usa o do app). Sem tipo ou sem nome, ou o tipo
    repetido, fica de fora; até 12."""
    out, seen_items = [], set()
    for n in a.get("novos") if isinstance(a.get("novos"), list) else []:
        if not isinstance(n, dict) or not isinstance(n.get("tipo"), str) or not KIND_RE.fullmatch(n["tipo"]) or n["tipo"] in seen_items:
            continue
        name = " ".join(n["nome"].split())[:MAX_NEW_NAME].strip() if isinstance(n.get("nome"), str) else ""
        if not name:
            continue
        ic_ = n.get("ic") if isinstance(n.get("ic"), str) and IC_RE.fullmatch(n["ic"]) else ""
        seen_items.add(n["tipo"])
        out.append({"tipo": n["tipo"], "nome": name, "ic": ic_})
        if len(out) == MAX_NEW:
            break
    return out


def features_of(a):
    """O mapa `recursos` do correria.json ({id: true|false}), só as chaves [a-z0-9_] com true ou false (até 40)."""
    r = a.get("recursos")
    if not isinstance(r, dict):
        return {}
    return dict(list((k, v) for k, v in r.items() if isinstance(k, str) and FEATURE_RE.fullmatch(k) and isinstance(v, bool))[:MAX_RESOURCES])


def feature(item_list, key):
    """O recurso «app.id» (cronologia.recompensas) num app da lista: True ou False quando o app diz no recursos; None quando não diz (sem o
    mapa, sem a chave ou o app fora da lista). Quem chama decide o que vale sem resposta."""
    app, _, rid = str(key or "").partition(".")
    a = next((x for x in item_list or [] if x.get("app") == app), None)
    v = (a.get("recursos") or {}).get(rid) if a else None
    return v if isinstance(v, bool) else None


def feature_enabled(item_list, key):
    """Sem chave, ou o app sem dizer: ligado. Só o false do app desliga; com duas chaves (separadas por um espaço), o das duas."""
    return not key or any(feature(item_list, k) is not False for k in key.split())


# Num pedido da tela, os apps que a pessoa não abre (o Tela.permitido, no server.py): saem da lista e, com eles, as ferramentas, os quadros,
# os números e o Adicionar. Fora da tela (os laços, o WhatsApp, as IAs conectadas), ninguém fica de fora
_REQUEST = threading.local()


def outside():
    """Os ids dos apps que quem pede não abre: um frozenset, quase sempre vazio."""
    return getattr(_REQUEST, "outside", None) or frozenset()


def without_opening(ids):
    _REQUEST.outside = frozenset(ids)


def who_asks(login=None):
    """O login de quem fez este pedido da tela. None: lê; um texto: guarda ("": ninguém, como nos laços e no WhatsApp)."""
    if login is not None:
        _REQUEST.login = login
    return getattr(_REQUEST, "login", "")


@contextlib.contextmanager
def of_home():
    """Com todos os apps: o que fica guardado para a casa inteira, mesmo pedido por quem não abre algum."""
    before = outside()
    without_opening(())
    try:
        yield
    finally:
        without_opening(before)


class AppError(Exception):
    pass


class NoResponse(AppError):
    """O app não respondeu (parado, travado, sem rede). Guardado por um tempo, como a lista das ferramentas: quem
    pergunta de novo não espera outra vez."""


class ToolError(Exception):
    """O app recusou os argumentos (400): a mensagem diz o que vale, e a IA pode tentar de novo."""


class Apps:
    list_wait = staticmethod(lambda: number_options.chosen("modulo_espera"))  # segundos para o módulo dizer o que sabe fazer

    def __init__(self, share_dir, log, cache=60):
        self.share_dir, self.log, self.cache = share_dir, log, cache
        self._item_list, self._when = [], 0.0
        self._tool_def = {}  # app -> (quando, chave, {instrucoes, ferramentas})
        self._failures = {}  # app -> (quando, (chave, url), o NoResponse)
        self._locks = {}  # app -> a trava de quem lê as ferramentas dele

    def item_list(self, force=False):
        """Os apps que estão respondendo agora: [{app, nome, assunto, rota, url, ip_url, chave}], em ordem de nome. Num pedido da tela, só os que a
        pessoa abre."""
        all_items, no = self._all(force), outside()
        return [a for a in all_items if a["app"] not in no] if no else all_items

    def _all(self, force=False):
        if not force and time.time() - self._when < self.cache:
            return self._item_list
        out = []
        for file in sorted(glob.glob(os.path.join(self.share_dir, "*", ARCHIVE_FILE))):
            try:
                with open(file, encoding="utf-8") as f:
                    a = json.load(f)
            except (OSError, ValueError) as e:
                self.log("Não consegui ler", file, e)
                continue
            if not isinstance(a, dict) or not a.get("url") or not a.get("chave"):
                continue
            folder = os.path.basename(os.path.dirname(file))
            app = str(a.get("app") or folder).lower()
            if not APP_RE.match(app):
                self.log("Módulo com nome inválido em", file)
                continue
            if app != folder.lower() or app in RESERVED:
                # O id é o da pasta (share/<app>/correria.json), nunca o do arquivo: senão, share/x/correria.json com «casa» poria as
                # ferramentas dele no lugar das da casa (e o casa_comando, que faz na hora)
                self.log("Módulo com o nome de outro em", file)
                continue
            route = str(a.get("rota") or "")
            out.append({"app": app, "nome": str(a.get("nome") or folder), "assunto": str(a.get("assunto") or ""),
                        "rota": route if route.startswith("/") else "", "url": str(a["url"]).rstrip("/"),
                        "ferramentas": str(a.get("ferramentas") or "") if str(a.get("ferramentas") or "").startswith("/") else "",
                        "ip_url": str(a.get("ip_url") or "").rstrip("/"), "chave": str(a["chave"]), "versao": str(a.get("versao") or ""),
                        "painel": panel_of(a), "tela": screen_of(a), "novos": new_of(a),  # O Adicionar pelo CorrerIA
                        "recursos": features_of(a),  # O que está ligado no app
                        # O preço do kWh da Conta de luz do GerencIA (o único lugar onde ele é escrito)
                        "kwh_preco": a.get("kwh_preco") if isinstance(a.get("kwh_preco"), (int, float)) and not isinstance(a.get("kwh_preco"), bool) else 0,
                        "anexos": [str(t).lower() for t in a.get("anexos") or [] if isinstance(t, str)] if route else [],
                        # Quantos arquivos a rota lê de uma vez (o GerencIA: 6); sem dizer, um só
                        "anexos_max": max(1, a["anexos_max"]) if route and isinstance(a.get("anexos_max"), int) and not isinstance(a.get("anexos_max"), bool) else 1})
        self._item_list, self._when = out, time.time()
        return out

    def disabled(self):
        """Os apps da família sem a opção CorrerIA ligada (sem o correria.json deles), para a tela mostrar todos."""
        enabled = {a["app"] for a in self.item_list()} | outside()
        return [{"app": k, "nome": name, "assunto": subject} for k, name, subject in FAMILY if k not in enabled]

    def closed(self):
        """Os nomes dos apps ligados que quem pede não abre."""
        return [a["nome"] for a in self._all() if a["app"] in outside()]

    def add(self):
        """O menu do Adicionar: os 7 apps da família, na ordem do FAMILIA, cada um com `ligado`, a `tela` (a janela de cadastro; "" sem ela:
        o clique leva ao app), o `painel` (/app/<slug>) e os `novos` (o que dá para criar). Desligado, sem nada disso."""
        by_app = {a["app"]: a for a in self.item_list()}
        out = []
        for k, name, _ in FAMILY:
            if k in outside():
                continue
            a = by_app.get(k)
            out.append({"app": k, "nome": name, "ligado": bool(a), "tela": a["tela"] if a else "",
                        "painel": a["painel"] if a else None, "novos": a["novos"] if a else []})
        return out

    def public_items(self):
        """O que a tela vê (sem a chave)."""
        return [dict({k: a[k] for k in ("app", "nome", "assunto", "versao", "anexos")}, conversa=bool(a["rota"]))
                for a in self.item_list(force=True)]

    def choose(self, text, last=None, kind=None):
        """O app da pergunta, entre os que respondem com a IA dele: o que tiver mais palavras do assunto; no empate ou sem nenhuma, o da
        última pergunta dessa pessoa; senão, o primeiro. Com um anexo (tipo), só os que leem esse tipo."""
        apps = [a for a in self.item_list() if a["rota"] and (not kind or kind in a["anexos"])]
        if not apps:
            return None
        if len(apps) == 1:
            return apps[0]
        def point_list(a):
            return self.point_list(a, text)
        notes_list = sorted(((point_list(a), a) for a in apps), key=lambda x: -x[0])
        if notes_list[0][0] > 0 and (len(notes_list) == 1 or notes_list[0][0] > notes_list[1][0]):
            return notes_list[0][1]
        return next((a for a in apps if a["app"] == last), apps[0])

    @staticmethod
    def point_list(app, text):
        """Quantas palavras do assunto do app há no texto. As palavras que qualquer frase tem («para», «casa») não contam, e o nome do app na frase
        vale VALID_NAME (também com a última letra trocada: «inventaria», «inventário»)."""
        t = fold_keep_spaces(text)
        words = set(re.findall(r"[a-z]+", t))
        whole_list, beginnings = _vocab(app["app"])
        whole_list = whole_list | (set(re.findall(r"[a-z]{4,}", fold_keep_spaces(app.get("assunto")))) - COMMON_ONES)
        names = {app["app"], fold_keep_spaces(app.get("nome") or "")} - {""} - COMMON_ONES  # A «casa» de «em casa» não é o app Casa
        named = any(p in names or (len(p) >= 7 and any(len(n) == len(p) and p[:-1] == n[:-1] for n in names)) for p in words)
        account = sum(1 for p in words if p in whole_list or (beginnings and p.startswith(beginnings)))
        sentences = len(SENTENCES[app["app"]].findall(t)) if app["app"] in SENTENCES else 0
        named = named or bool(app.get("mcp")) and bool(re.search(rf"\b{re.escape(fold_keep_spaces(app['nome']))}\b", t))  # «Home Assistant», duas palavras
        return account + VALID_SENTENCE * sentences + (VALID_NAME if named else 0)

    def _ask_for(self, app, route, body=None, timeout=60, tool=False):
        """GET (sem corpo) ou POST no app, com a chave, pelo nome na rede interna e depois pelo IP. Com ferramenta, um 400 vira
        ToolError (a IA vê o erro e tenta de novo). O POST só vai ao IP quando não chegou ao app: o que chegou e demorou não vai de
        novo, porque gravaria duas vezes."""
        data = json.dumps(body).encode() if body is not None else None
        for base in [app["url"]] + ([app["ip_url"]] if app.get("ip_url") else []):
            req = urllib.request.Request(base + route, data=data, method="POST" if data is not None else "GET",
                                         headers={"Authorization": f"Bearer {app['chave']}", "X-App": "CorrerIA", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    v = json.loads(r.read() or b"{}")
                self._failures.pop(app["app"], None)
                return v if isinstance(v, dict) else {}
            except urllib.error.HTTPError as e:
                try:
                    msg = json.loads(e.read() or b"{}").get("erro")
                except (ValueError, AttributeError, http.client.HTTPException, OSError):
                    msg = None
                if e.code == 401:
                    self._when = 0  # a chave mudou: lê os arquivos de novo na próxima
                    self._tool_def.pop(app["app"], None)
                    raise AppError(f"O {app['nome']} recusou a chave. Confira se a opção do CorrerIA está ligada nele.") from None
                if tool and e.code in (400, 404) and msg:
                    raise ToolError(str(msg)[:2000]) from None
                if not msg:  # O código e o erro técnico ficam no registro; a pessoa lê só o que aconteceu
                    self.log(f"{app['nome']}: respondeu {e.code} em {route}")
                raise AppError(msg or f"O {app['nome']} não respondeu agora.") from None
            except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as e:
                self.log(f"{app['nome']}: sem resposta de {base}{route} ({getattr(e, 'reason', e) or type(e).__name__})")
                if data is not None and not isinstance(e, urllib.error.URLError):
                    raise AppError(f"O {app['nome']} não respondeu a tempo. Confira no módulo se foi feito antes de pedir de novo.") from None
                if isinstance(e, TimeoutError):  # chegou ao app e ele não respondeu: pelo IP, seria a mesma espera
                    break
        raise NoResponse(f"O {app['nome']} não respondeu agora.")

    def ask(self, app, text, history_log, person, timeout=150, attachment=None, channel="whatsapp", attachments=None):
        """Pergunta ao app, pela rota, com a IA dele, e devolve o texto. anexo: {tipo, nome, b64}, para os apps que leem esse tipo; anexos:
        todos os arquivos, só para o app que lê mais de um de uma vez (anexos_max). canal: de onde veio (whatsapp ou correria)."""
        if not app.get("rota"):
            raise AppError(f"O {app['nome']} não responde perguntas, só pelas ferramentas.")
        several = attachments[:app.get("anexos_max") or 1] if isinstance(attachments, list) and len(attachments) > 1 and (app.get("anexos_max") or 1) > 1 else []
        body = {"texto": text, "historico": history_log, "pessoa": person, "canal": channel, **({"anexo": attachment} if attachment else {}),
                 **({"anexos": several} if several else {})}
        resp = self._ask_for(app, app["rota"], body, timeout=number_options.patience(timeout) + 30)  # o módulo espera a IA, e a folga é para ele responder
        txt = str(resp.get("resposta") or "").strip() or "Não entendi. Pode dizer de outro jeito?"
        # O erro cru da IA do app ({"error": {"code": 503, "status": "UNAVAILABLE"}}) não vai para a conversa
        if raw_error(txt):
            self.log(f"{app['nome']}: a IA dele não respondeu: {txt[:300]}")
            return ai_sentence(txt)
        return txt

    def kept(self, app, cache=60):
        """As ferramentas do app lidas há menos de cache segundos, ou o NoResponse dele; None: precisa perguntar."""
        r, f = self._tool_def.get(app["app"]), self._failures.get(app["app"])
        if r and r[1] == app["chave"] and time.time() - r[0] < cache:
            return r[2]
        return f[2] if f and f[1] == (app["chave"], app["url"]) and time.time() - f[0] < cache else None

    def tools(self, app, cache=60):
        """As ferramentas do app: {instrucoes, ferramentas: [{nome, titulo, descricao, entrada, grava, apaga}]}, só as bem formadas. Guarda por um
        tempo (a lista muda só quando o app atualiza), e a falta de resposta também."""
        if not app.get("ferramentas"):
            return {"instrucoes": "", "ferramentas": []}
        v = self.kept(app, cache)
        if v is None:
            with self._locks.setdefault(app["app"], threading.Lock()):  # quem chega junto espera a mesma resposta
                v = self.kept(app, cache)
                if v is None:
                    try:
                        return self._read_tools(app)
                    except NoResponse as e:
                        self._failures[app["app"]] = (time.time(), (app["chave"], app["url"]), e)
                        raise
        if isinstance(v, NoResponse):
            raise NoResponse(str(v))
        return v

    def _read_tools(self, app):
        r = self._ask_for(app, app["ferramentas"], timeout=self.list_wait())  # um travado seguraria a tela toda
        item_list, seen_items = [], set()
        for f in r.get("ferramentas") or []:
            if not isinstance(f, dict) or not NAME_RE.match(str(f.get("nome") or "")) or f["nome"] in seen_items:
                continue
            input_data = f.get("entrada") if isinstance(f.get("entrada"), dict) and f["entrada"].get("type") == "object" else {"type": "object", "properties": {}}
            seen_items.add(f["nome"])
            item_list.append({"nome": f["nome"], "titulo": str(f.get("titulo") or f["nome"])[:80], "descricao": str(f.get("descricao") or "")[:1500],
                          "entrada": input_data, "grava": f.get("grava") is True, "apaga": f.get("apaga") is True,
                          "age": not isinstance(f.get("grava"), bool),  # A que não diz se grava fica fora do Só ver (mcp.muda)
                          # Os tipos de arquivo que a ferramenta recebe junto (a foto que a pessoa mandou)
                          "anexo": [str(t).lower() for t in f["anexo"] if isinstance(t, str)][:8] if isinstance(f.get("anexo"), list) else [],
                          # As fotos vão junto se houver, e a ferramenta também serve sem elas (criar uma tarefa)
                          "anexo_opcional": f.get("anexo_opcional") is True and isinstance(f.get("anexo"), list) and bool(f["anexo"]),
                          # O recurso do app de que a ferramenta depende (o app pode dizer; senão, o ONLY_WITH do ferramentas.py)
                          "so_com": f["so_com"] if isinstance(f.get("so_com"), str) and FEATURE_RE.fullmatch(f["so_com"]) else ""})
        if len(item_list) > MAX_TOOLS:
            self.log(f"O {app['nome']} ofereceu {len(item_list)} ferramentas à IA, e só as {MAX_TOOLS} primeiras entraram.")
        v = {"instrucoes": str(r.get("instrucoes") or "")[:1500], "ferramentas": item_list[:MAX_TOOLS]}
        self._tool_def[app["app"]] = (time.time(), app["chave"], v)
        return v

    def use(self, app, name, arguments, person, client, timeout=60, attachment=None, attachments=None, maximum=MAX_TEXT):
        """Chama uma ferramenta do app e devolve o texto (ToolError: argumento inválido). anexo: a foto que a pessoa mandou, {tipo,
        nome, b64}; anexos: todas as desta chamada (a última também é o anexo), para quem guarda mais de uma. maximo: até quantas letras; None,
        inteira (as listas que viram planilha)."""
        r = self._ask_for(app, app["ferramentas"], {"nome": name, "argumentos": arguments if isinstance(arguments, dict) else {},
                                                  "pessoa": person or {}, "cliente": client, **({"anexo": attachment} if attachment else {}),
                                                  **({"anexos": attachments} if attachments and len(attachments) > 1 else {})},
                        timeout=max(timeout, 150) if attachments and len(attachments) > 1 else timeout, tool=True)  # O app lê cada foto
        text = str(r.get("texto") if r.get("texto") is not None else json.dumps(r, ensure_ascii=False))
        return text if maximum is None or len(text) <= maximum else text[:maximum] + TOO_LONG
