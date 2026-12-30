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
import unicodedata
import urllib.error
import urllib.request

from shared import ai_errors

ARQUIVO = "correria.json"
APP_RE = re.compile(r"^[a-z0-9]{1,20}$")
RESERVADOS = {"casa", "correria", "internet"}  # os apps daqui (a casa, as ferramentas próprias e a pesquisa)
NOME_RE = re.compile(r"^[a-z0-9_]{1,40}$")
MAX_FERRAMENTAS = 100  # de cada app; o GerencIA tem mais de 60, e o que passa do limite se perde
# O que está ligado em cada app (o recursos do correria.json): {"<id>": true|false}; sem o mapa ou sem a chave, ligado
RECURSO_RE = re.compile(r"^[a-z][a-z0-9_]{0,30}$")
MAX_RECURSOS = 40
MAX_TEXTO = 60000      # o resultado de uma ferramenta
ESPERA_LISTA = 4  # quanto esperar o app dizer as ferramentas dele: um travado seguraria a tela toda

# As palavras de cada app, para escolher quando há mais de um (o "assunto" do arquivo também conta) e para achar as ferramentas que vão para
# a IA (tool_scope.py). A que termina em * vale como começo (gast*: gasto, gastei, gastando), e as FRASES valem FRASE_VALE
PALAVRAS = {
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
    # O extra MCP Brasil (extras/mcp-brasil), quando quem administra o ligou: o id é o do cadastro (mcp_fora.montar)
    "mcpbrasil": "cep ddd cnpj isbn feriado* selic cdi ipca inflacao dolar euro cotac* dengue zika chikungunya hospita* upa upas ubs mare mares queimada* "
                 "noticia* populacao habitantes",
}
# O jeito de perguntar que diz o app sem uma palavra dele («onde está a furadeira?», «tenho leite em casa?»)
FRASES = {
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
FRASE_VALE = 2


def _vocab(app_id):
    """As palavras de um app: (as inteiras, os começos das que terminam em *)."""
    ws = PALAVRAS.get(app_id, "").split()
    return {w for w in ws if not w.endswith("*")}, tuple(w[:-1] for w in ws if w.endswith("*"))


# Palavras do assunto de um app que qualquer frase tem: não dizem de que app é o pedido
COMUNS = frozenset("para pela pelo pelas pelos casa como cada mais menos onde quando quem qual quais isso esse essa esses essas este esta "
                   "estes estas tudo todo toda todos todas outro outra outros outras entre sobre seus suas dele dela deles delas fica ficam "
                   "chegam chega pode podem cada".split())
NOME_VALE = 3  # o nome do app na frase («põe no inventário») vale mais que uma palavra do assunto


def _sem_acento(t):
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower()


# Os apps da família, na ordem da tela (a do nome): a tela mostra todos, e diz qual está com a integração desligada
FAMILIA = (
    ("cronologia", "CronologIA", "agenda da família: compromissos, rotinas da casa, remédios, contas, manutenção e recompensas"),
    ("economia", "EconomIA", "compras da casa: a lista de compras, os preços das lojas do bairro e online, ofertas e cupons"),
    ("gerencia", "GerencIA", "finanças da casa: caixa, gastos, contas a pagar, cartões, investimentos, patrimônio, metas, benefícios e milhas"),
    ("inventario", "InventarIA", "inventário da casa: cômodos, itens com valor, garantias, notas fiscais, manuais, consertos, consumíveis e os bens"),
    ("memoria", "MemorIA", "anotações em blocos (cadernos): folhas, categorias e links"),
    ("odisseia", "OdisseIA", "filmes, séries, jogos e livros da casa: o que cada um quer ver (jogar, ler) ou já viu (jogou, leu), episódios, categorias e onde assistir"),
    ("resolvia", "ResolvIA", "listas de tarefas da casa: o que fazer, prazos, compras, repetição e pontos"),
)


# o que a pessoa lê quando a IA falha (shared/ai_errors.py); o texto inteiro do provedor fica no registro e no Uso da IA
LIMITE = ai_errors.PHRASES[ai_errors.LIMIT]
FORA_DO_AR = ai_errors.NO_ANSWER


def erro_cru(texto) -> bool:
    """O texto é o erro do provedor da IA como ele veio (JSON com status e code, ou UNAVAILABLE), e não uma resposta."""
    t = str(texto or "")
    return (ai_errors.has_code(t) or ai_errors.kind(t) == ai_errors.DOWN) and ("{" in t or len(t) < 400)


def frase_da_ia(erro) -> str:
    """A frase para a pessoa, pelo texto do erro da IA."""
    return ai_errors.phrase(erro)


PAINEL_APP_RE = re.compile(r"^/app/[a-z0-9_]{3,80}$")


def painel_de(a):
    """O endereço do app dentro do Home Assistant (/app/<slug>), para os links das Rondas: o `painel` do arquivo ou o nome da máquina do
    `url` (http://a1b2c3d4-inventario:8099 → /app/a1b2c3d4_inventario). Fora do Home Assistant (um IP, localhost), None: sem link."""
    p = str(a.get("painel") or "")
    if PAINEL_APP_RE.match(p):
        return p
    m = re.match(r"^https?://([a-z0-9]+-[a-z0-9-]+)(:\d+)?$", str(a.get("url") or "").rstrip("/"))
    p = "/app/" + m.group(1).replace("-", "_") if m else ""
    return p if PAINEL_APP_RE.match(p) else None


# O endereço da tela de cada app e o que dá para criar nela
TELA_RE = re.compile(r"^/api/hassio_ingress/[A-Za-z0-9_-]+$")
TIPO_RE = re.compile(r"^[a-z_]{1,20}$")
IC_RE = re.compile(r"^[a-z0-9-]{1,30}$")
MAX_NOVOS = 12
MAX_NOME_NOVO = 30


def tela_de(a):
    """O endereço da tela do app no navegador (/api/hassio_ingress/<token>), sem a barra do fim; o que não for isso, ""."""
    t = a.get("tela").rstrip("/") if isinstance(a.get("tela"), str) else ""
    return t if TELA_RE.fullmatch(t) else ""


def novos_de(a):
    """O que dá para criar no app ([{tipo, nome, ic}], na ordem dele): o tipo em [a-z_] (até 20), o nome curto (até 30, sem
    quebras de linha), o ícone em [a-z0-9-] (até 30; outro vira "", e a tela usa o do app). Sem tipo ou sem nome, ou o tipo
    repetido, fica de fora; até 12."""
    out, vistos = [], set()
    for n in a.get("novos") if isinstance(a.get("novos"), list) else []:
        if not isinstance(n, dict) or not isinstance(n.get("tipo"), str) or not TIPO_RE.fullmatch(n["tipo"]) or n["tipo"] in vistos:
            continue
        nome = " ".join(n["nome"].split())[:MAX_NOME_NOVO].strip() if isinstance(n.get("nome"), str) else ""
        if not nome:
            continue
        ic_ = n.get("ic") if isinstance(n.get("ic"), str) and IC_RE.fullmatch(n["ic"]) else ""
        vistos.add(n["tipo"])
        out.append({"tipo": n["tipo"], "nome": nome, "ic": ic_})
        if len(out) == MAX_NOVOS:
            break
    return out


def recursos_de(a):
    """O mapa `recursos` do correria.json ({id: true|false}), só as chaves [a-z0-9_] com true ou false (até 40)."""
    r = a.get("recursos")
    if not isinstance(r, dict):
        return {}
    return dict(list((k, v) for k, v in r.items() if isinstance(k, str) and RECURSO_RE.fullmatch(k) and isinstance(v, bool))[:MAX_RECURSOS])


def recurso(lista, chave):
    """O recurso «app.id» (cronologia.recompensas) num app da lista: True ou False quando o app diz no recursos; None quando não diz (sem o
    mapa, sem a chave ou o app fora da lista). Quem chama decide o que vale sem resposta."""
    app, _, rid = str(chave or "").partition(".")
    a = next((x for x in lista or [] if x.get("app") == app), None)
    v = (a.get("recursos") or {}).get(rid) if a else None
    return v if isinstance(v, bool) else None


def recurso_ligado(lista, chave):
    """Sem chave, ou o app sem dizer: ligado. Só o false do app desliga."""
    return not chave or recurso(lista, chave) is not False


# Num pedido da tela, os apps que a pessoa não abre (o Tela.permitido, no server.py): saem da lista e, com eles, as ferramentas, os quadros,
# os números e o Adicionar. Fora da tela (os laços, o WhatsApp, as IAs conectadas), ninguém fica de fora
_PEDIDO = threading.local()


def fora():
    """Os ids dos apps que quem pede não abre: um frozenset, quase sempre vazio."""
    return getattr(_PEDIDO, "fora", None) or frozenset()


def sem_abrir(ids):
    _PEDIDO.fora = frozenset(ids)


def quem_pede(login=None):
    """O login de quem fez este pedido da tela. None: lê; um texto: guarda ("": ninguém, como nos laços e no WhatsApp)."""
    if login is not None:
        _PEDIDO.login = login
    return getattr(_PEDIDO, "login", "")


@contextlib.contextmanager
def da_casa():
    """Com todos os apps: o que fica guardado para a casa inteira, mesmo pedido por quem não abre algum."""
    antes = fora()
    sem_abrir(())
    try:
        yield
    finally:
        sem_abrir(antes)


class ErroApp(Exception):
    pass


class SemResposta(ErroApp):
    """O app não respondeu (parado, travado, sem rede). Guardado por um tempo, como a lista das ferramentas: quem
    pergunta de novo não espera outra vez."""


class ErroFerramenta(Exception):
    """O app recusou os argumentos (400): a mensagem diz o que vale, e a IA pode tentar de novo."""


class Apps:
    def __init__(self, share_dir, log, cache=60):
        self.share_dir, self.log, self.cache = share_dir, log, cache
        self._lista, self._quando = [], 0.0
        self._ferr = {}  # app -> (quando, chave, {instrucoes, ferramentas})
        self._falhas = {}  # app -> (quando, (chave, url), o SemResposta)
        self._travas = {}  # app -> a trava de quem lê as ferramentas dele

    def lista(self, forcar=False):
        """Os apps que estão respondendo agora: [{app, nome, assunto, rota, url, ip_url, chave}], em ordem de nome. Num pedido da tela, só os que a
        pessoa abre."""
        todos, nao = self._todos(forcar), fora()
        return [a for a in todos if a["app"] not in nao] if nao else todos

    def _todos(self, forcar=False):
        if not forcar and time.time() - self._quando < self.cache:
            return self._lista
        out = []
        for arq in sorted(glob.glob(os.path.join(self.share_dir, "*", ARQUIVO))):
            try:
                with open(arq, encoding="utf-8") as f:
                    a = json.load(f)
            except (OSError, ValueError) as e:
                self.log("Não consegui ler", arq, e)
                continue
            if not isinstance(a, dict) or not a.get("url") or not a.get("chave"):
                continue
            pasta = os.path.basename(os.path.dirname(arq))
            app = str(a.get("app") or pasta).lower()
            if not APP_RE.match(app):
                self.log("Módulo com nome inválido em", arq)
                continue
            if app != pasta.lower() or app in RESERVADOS:
                # O id é o da pasta (share/<app>/correria.json), nunca o do arquivo: senão, share/x/correria.json com «casa» poria as
                # ferramentas dele no lugar das da casa (e o casa_comando, que faz na hora)
                self.log("Módulo com o nome de outro em", arq)
                continue
            rota = str(a.get("rota") or "")
            out.append({"app": app, "nome": str(a.get("nome") or pasta), "assunto": str(a.get("assunto") or ""),
                        "rota": rota if rota.startswith("/") else "", "url": str(a["url"]).rstrip("/"),
                        "ferramentas": str(a.get("ferramentas") or "") if str(a.get("ferramentas") or "").startswith("/") else "",
                        "ip_url": str(a.get("ip_url") or "").rstrip("/"), "chave": str(a["chave"]), "versao": str(a.get("versao") or ""),
                        "painel": painel_de(a), "tela": tela_de(a), "novos": novos_de(a),  # O Adicionar pelo CorrerIA
                        "recursos": recursos_de(a),  # O que está ligado no app
                        # O preço do kWh da Conta de luz do GerencIA (o único lugar onde ele é escrito)
                        "kwh_preco": a.get("kwh_preco") if isinstance(a.get("kwh_preco"), (int, float)) and not isinstance(a.get("kwh_preco"), bool) else 0,
                        "anexos": [str(t).lower() for t in a.get("anexos") or [] if isinstance(t, str)] if rota else [],
                        # Quantos arquivos a rota lê de uma vez (o GerencIA: 6); sem dizer, um só
                        "anexos_max": max(1, min(6, a["anexos_max"])) if rota and isinstance(a.get("anexos_max"), int) and not isinstance(a.get("anexos_max"), bool) else 1})
        self._lista, self._quando = out, time.time()
        return out

    def desligados(self):
        """Os apps da família sem a opção CorrerIA ligada (sem o correria.json deles), para a tela mostrar todos."""
        ligados = {a["app"] for a in self.lista()} | fora()
        return [{"app": k, "nome": nome, "assunto": assunto} for k, nome, assunto in FAMILIA if k not in ligados]

    def fechados(self):
        """Os nomes dos apps ligados que quem pede não abre."""
        return [a["nome"] for a in self._todos() if a["app"] in fora()]

    def adicionar(self):
        """O menu do Adicionar: os 7 apps da família, na ordem do FAMILIA, cada um com `ligado`, a `tela` (a janela de cadastro; "" sem ela:
        o clique leva ao app), o `painel` (/app/<slug>) e os `novos` (o que dá para criar). Desligado, sem nada disso."""
        por_app = {a["app"]: a for a in self.lista()}
        out = []
        for k, nome, _ in FAMILIA:
            if k in fora():
                continue
            a = por_app.get(k)
            out.append({"app": k, "nome": nome, "ligado": bool(a), "tela": a["tela"] if a else "",
                        "painel": a["painel"] if a else None, "novos": a["novos"] if a else []})
        return out

    def publicos(self):
        """O que a tela vê (sem a chave)."""
        return [dict({k: a[k] for k in ("app", "nome", "assunto", "versao", "anexos")}, conversa=bool(a["rota"]))
                for a in self.lista(forcar=True)]

    def escolher(self, texto, ultimo=None, tipo=None):
        """O app da pergunta, entre os que respondem com a IA dele: o que tiver mais palavras do assunto; no empate ou sem nenhuma, o da
        última pergunta dessa pessoa; senão, o primeiro. Com um anexo (tipo), só os que leem esse tipo."""
        apps = [a for a in self.lista() if a["rota"] and (not tipo or tipo in a["anexos"])]
        if not apps:
            return None
        if len(apps) == 1:
            return apps[0]
        def pontos(a):
            return self.pontos(a, texto)
        notas = sorted(((pontos(a), a) for a in apps), key=lambda x: -x[0])
        if notas[0][0] > 0 and (len(notas) == 1 or notas[0][0] > notas[1][0]):
            return notas[0][1]
        return next((a for a in apps if a["app"] == ultimo), apps[0])

    @staticmethod
    def pontos(app, texto):
        """Quantas palavras do assunto do app há no texto. As palavras que qualquer frase tem («para», «casa») não contam, e o nome do app na frase
        vale NOME_VALE (também com a última letra trocada: «inventaria», «inventário»)."""
        t = _sem_acento(texto)
        palavras = set(re.findall(r"[a-z]+", t))
        inteiras, comecos = _vocab(app["app"])
        inteiras = inteiras | (set(re.findall(r"[a-z]{4,}", _sem_acento(app.get("assunto")))) - COMUNS)
        nomes = {app["app"], _sem_acento(app.get("nome") or "")} - {""} - COMUNS  # A «casa» de «em casa» não é o app Casa
        nomeado = any(p in nomes or (len(p) >= 7 and any(len(n) == len(p) and p[:-1] == n[:-1] for n in nomes)) for p in palavras)
        conta = sum(1 for p in palavras if p in inteiras or (comecos and p.startswith(comecos)))
        frases = len(FRASES[app["app"]].findall(t)) if app["app"] in FRASES else 0
        nomeado = nomeado or bool(app.get("mcp")) and bool(re.search(rf"\b{re.escape(_sem_acento(app['nome']))}\b", t))  # «Home Assistant», duas palavras
        return conta + FRASE_VALE * frases + (NOME_VALE if nomeado else 0)

    def _pedir(self, app, rota, corpo=None, timeout=60, ferramenta=False):
        """GET (sem corpo) ou POST no app, com a chave, pelo nome na rede interna e depois pelo IP. Com ferramenta, um 400 vira
        ErroFerramenta (a IA vê o erro e tenta de novo). O POST só vai ao IP quando não chegou ao app: o que chegou e demorou não vai de
        novo, porque gravaria duas vezes."""
        dados = json.dumps(corpo).encode() if corpo is not None else None
        for base in [app["url"]] + ([app["ip_url"]] if app.get("ip_url") else []):
            req = urllib.request.Request(base + rota, data=dados, method="POST" if dados is not None else "GET",
                                         headers={"Authorization": f"Bearer {app['chave']}", "X-App": "CorrerIA", "Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    v = json.loads(r.read() or b"{}")
                self._falhas.pop(app["app"], None)
                return v if isinstance(v, dict) else {}
            except urllib.error.HTTPError as e:
                try:
                    msg = json.loads(e.read() or b"{}").get("erro")
                except (ValueError, AttributeError, http.client.HTTPException, OSError):
                    msg = None
                if e.code == 401:
                    self._quando = 0  # a chave mudou: lê os arquivos de novo na próxima
                    self._ferr.pop(app["app"], None)
                    raise ErroApp(f"O {app['nome']} recusou a chave. Confira se a opção do CorrerIA está ligada nele.") from None
                if ferramenta and e.code in (400, 404) and msg:
                    raise ErroFerramenta(str(msg)[:2000]) from None
                if not msg:  # O código e o erro técnico ficam no registro; a pessoa lê só o que aconteceu
                    self.log(f"{app['nome']}: respondeu {e.code} em {rota}")
                raise ErroApp(msg or f"O {app['nome']} não respondeu agora.") from None
            except (urllib.error.URLError, OSError, ValueError, http.client.HTTPException) as e:
                self.log(f"{app['nome']}: sem resposta de {base}{rota} ({getattr(e, 'reason', e) or type(e).__name__})")
                if dados is not None and not isinstance(e, urllib.error.URLError):
                    raise ErroApp(f"O {app['nome']} não respondeu a tempo. Confira no módulo se foi feito antes de pedir de novo.") from None
                if isinstance(e, TimeoutError):  # chegou ao app e ele não respondeu: pelo IP, seria a mesma espera
                    break
        raise SemResposta(f"O {app['nome']} não respondeu agora.")

    def perguntar(self, app, texto, historico, pessoa, timeout=150, anexo=None, canal="whatsapp", anexos=None):
        """Pergunta ao app, pela rota, com a IA dele, e devolve o texto. anexo: {tipo, nome, b64}, para os apps que leem esse tipo; anexos:
        todos os arquivos, só para o app que lê mais de um de uma vez (anexos_max). canal: de onde veio (whatsapp ou correria)."""
        if not app.get("rota"):
            raise ErroApp(f"O {app['nome']} não responde perguntas, só pelas ferramentas.")
        varios = anexos[:app.get("anexos_max") or 1] if isinstance(anexos, list) and len(anexos) > 1 and (app.get("anexos_max") or 1) > 1 else []
        corpo = {"texto": texto, "historico": historico, "pessoa": pessoa, "canal": canal, **({"anexo": anexo} if anexo else {}),
                 **({"anexos": varios} if varios else {})}
        resp = self._pedir(app, app["rota"], corpo, timeout=timeout)
        txt = str(resp.get("resposta") or "").strip() or "Não entendi. Pode dizer de outro jeito?"
        # O erro cru da IA do app ({"error": {"code": 503, "status": "UNAVAILABLE"}}) não vai para a conversa
        if erro_cru(txt):
            self.log(f"{app['nome']}: a IA dele não respondeu: {txt[:300]}")
            return frase_da_ia(txt)
        return txt

    def guardado(self, app, cache=60):
        """As ferramentas do app lidas há menos de cache segundos, ou o SemResposta dele; None: precisa perguntar."""
        r, f = self._ferr.get(app["app"]), self._falhas.get(app["app"])
        if r and r[1] == app["chave"] and time.time() - r[0] < cache:
            return r[2]
        return f[2] if f and f[1] == (app["chave"], app["url"]) and time.time() - f[0] < cache else None

    def ferramentas(self, app, cache=60):
        """As ferramentas do app: {instrucoes, ferramentas: [{nome, titulo, descricao, entrada, grava, apaga}]}, só as bem formadas. Guarda por um
        tempo (a lista muda só quando o app atualiza), e a falta de resposta também."""
        if not app.get("ferramentas"):
            return {"instrucoes": "", "ferramentas": []}
        v = self.guardado(app, cache)
        if v is None:
            with self._travas.setdefault(app["app"], threading.Lock()):  # quem chega junto espera a mesma resposta
                v = self.guardado(app, cache)
                if v is None:
                    try:
                        return self._ler_ferramentas(app)
                    except SemResposta as e:
                        self._falhas[app["app"]] = (time.time(), (app["chave"], app["url"]), e)
                        raise
        if isinstance(v, SemResposta):
            raise SemResposta(str(v))
        return v

    def _ler_ferramentas(self, app):
        r = self._pedir(app, app["ferramentas"], timeout=ESPERA_LISTA)
        lista, vistos = [], set()
        for f in r.get("ferramentas") or []:
            if not isinstance(f, dict) or not NOME_RE.match(str(f.get("nome") or "")) or f["nome"] in vistos:
                continue
            entrada = f.get("entrada") if isinstance(f.get("entrada"), dict) and f["entrada"].get("type") == "object" else {"type": "object", "properties": {}}
            vistos.add(f["nome"])
            lista.append({"nome": f["nome"], "titulo": str(f.get("titulo") or f["nome"])[:80], "descricao": str(f.get("descricao") or "")[:1500],
                          "entrada": entrada, "grava": f.get("grava") is True, "apaga": f.get("apaga") is True,
                          "age": not isinstance(f.get("grava"), bool),  # A que não diz se grava fica fora do Só ver (mcp.muda)
                          # Os tipos de arquivo que a ferramenta recebe junto (a foto que a pessoa mandou)
                          "anexo": [str(t).lower() for t in f["anexo"] if isinstance(t, str)][:8] if isinstance(f.get("anexo"), list) else [],
                          # As fotos vão junto se houver, e a ferramenta também serve sem elas (criar uma tarefa)
                          "anexo_opcional": f.get("anexo_opcional") is True and isinstance(f.get("anexo"), list) and bool(f["anexo"]),
                          # O recurso do app de que a ferramenta depende (o app pode dizer; senão, o SO_COM do ferramentas.py)
                          "so_com": f["so_com"] if isinstance(f.get("so_com"), str) and RECURSO_RE.fullmatch(f["so_com"]) else ""})
        v = {"instrucoes": str(r.get("instrucoes") or "")[:1500], "ferramentas": lista[:MAX_FERRAMENTAS]}
        self._ferr[app["app"]] = (time.time(), app["chave"], v)
        return v

    def usar(self, app, nome, argumentos, pessoa, cliente, timeout=60, anexo=None, anexos=None, maximo=MAX_TEXTO):
        """Chama uma ferramenta do app e devolve o texto (ErroFerramenta: argumento inválido). anexo: a foto que a pessoa mandou, {tipo,
        nome, b64}; anexos: todas (até 6, a última também é o anexo), para quem guarda mais de uma. maximo: até quantas letras; None,
        inteira (as listas que viram planilha)."""
        r = self._pedir(app, app["ferramentas"], {"nome": nome, "argumentos": argumentos if isinstance(argumentos, dict) else {},
                                                  "pessoa": pessoa or {}, "cliente": cliente, **({"anexo": anexo} if anexo else {}),
                                                  **({"anexos": anexos} if anexos and len(anexos) > 1 else {})},
                        timeout=max(timeout, 150) if anexos and len(anexos) > 1 else timeout, ferramenta=True)  # O app lê cada foto
        return str(r.get("texto") if r.get("texto") is not None else json.dumps(r, ensure_ascii=False))[:maximo]
