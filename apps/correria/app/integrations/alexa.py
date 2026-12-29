"""A Alexa da casa: falar, anunciar, tocar um MP3, a lista de compras, a de tarefas e os alarmes.

Não é um caminho oficial da Amazon: são as rotas do aplicativo da Alexa, as mesmas do aioamazondevices e do alexapy (Apache-2.0),
conferidas no alexa-remote (MIT); as licenças estão no THIRD_PARTY_NOTICES.md. O código e as versões do aplicativo vêm da
tabela amazon-app (shared/python/amazon_app.py). A senha nunca passa por aqui: a pessoa entra no site da
Amazon, no navegador dela, e cola o endereço da página final. Os códigos da conta ficam num arquivo só, com permissão 600, e nunca vão
para o registro, para um erro nem para a tela."""
import base64
import datetime
import hashlib
import html
import http.client
import ipaddress
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import contextlib

from data import tables
from shared import amazon_app

APP = "CorrerIA"                 # o nome do aparelho na conta da Amazon e o título do anúncio na Echo Show
ENTRADA, CONTA = "https://www.amazon.com", "https://api.amazon.com"
PAISES = {  # o país: o site, o idioma, o número da loja nas listas e a região dos alarmes
    "br": ("amazon.com.br", "pt-BR", "A2Q3Y263D00KWC", "na"),
    "us": ("amazon.com", "en-US", "ATVPDKIKX0DER", "na"),
    "ca": ("amazon.ca", "en-CA", "A2EUQ1WTGCTBG2", "na"),
    "mx": ("amazon.com.mx", "es-MX", "A1AM78C64UM0Y8", "na"),
    "es": ("amazon.es", "es-ES", "A1RKKUPIHCS9HS", "eu"),
    "uk": ("amazon.co.uk", "en-GB", "A1F83G8C2ARO7P", "eu"),
    "de": ("amazon.de", "de-DE", "A1PA6795UKMFR9", "eu"),
    "fr": ("amazon.fr", "fr-FR", "A13V1IB3VIYZZH", "eu"),
    "it": ("amazon.it", "it-IT", "APJ6JRA9NG5V4", "eu"),
}
DO_SITE = {v[0]: v for v in PAISES.values()}
HOST_RE = re.compile(r"(?:[a-z0-9-]+\.)*(?:" + "|".join(re.escape(d) for d in DO_SITE) + r"|amazonalexa\.com)")
CODIGO_RE = re.compile(r"[\x21-\x7e]+")               # um código da conta que cabe num cabeçalho
COOKIE_RE = re.compile(r"[\x20-\x3a\x3c-\x7e]*")  # e o valor de um cookie (sem;)
MORTAS = ("invalid_grant", "invalid_token", "unauthorized_client")  # a entrada acabou; o resto é passageiro

MAX = 8 * 1024 * 1024
PEDIDO_VALE = 3600               # para entrar no site e colar o endereço (o código da Amazon, depois de pronto, dura uns 5 minutos)
COOKIES_VALEM = 4 * 24 * 3600
FOLGA = 60                       # troca o código de acesso um pouco antes de ele vencer
CAIXAS_VALEM = 60                # a lista de aparelhos serve para falas seguidas
MAX_PAGINAS = 30                 # 100 itens em cada
DIAS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
TIPOS = {"WHA": "grupo", "ECHO": "caixa", "KNIGHT": "tela", "ROOK": "tela", "FIRE_TV": "tv", "TABLET": "tablet"}
AVISOS = {"Alarm": "alarme", "MusicAlarm": "alarme", "Reminder": "lembrete", "Timer": "timer"}
LISTAS = {"SHOP": ("compras", "Lista de compras"), "TODO": ("tarefas", "Lista de tarefas")}
MODELO = "com.amazon.alexa.behaviors.model."

DESLIGADA = "Para usar a Alexa, entre na conta da Amazon."
ENTRAR_DE_NOVO = "A entrada na conta da Amazon venceu. Entre de novo."
PAIS_TXT = "Escolha o país da conta da Amazon."
COLE = ("Esse não é o endereço da página final da Amazon. Entre na conta e, quando a página não abrir, "
        "copie o endereço inteiro do navegador e cole aqui.")
EXPIROU = "O tempo para entrar na Amazon acabou. Comece de novo."
NAO_ENTROU = "A Amazon não aceitou o endereço colado. Comece de novo e cole o endereço assim que a página final aparecer."
SEM_RESPOSTA = "A Amazon não respondeu. Tente de novo daqui a pouco."
MUITOS = "A Amazon recebeu pedidos demais. Tente de novo daqui a alguns minutos."
RECUSOU = "A Amazon recusou o pedido. Se acontecer de novo, saia da conta e entre outra vez."
NAO_FEZ = "A Amazon não fez o que foi pedido. Tente de novo."
NAO_ENTENDI = "Não entendi a resposta da Amazon. Tente de novo mais tarde."
NAO_GUARDOU = "Não consegui guardar a entrada na Amazon. Confira se há espaço livre no servidor e tente de novo."
ESCOLHA = "Escolha uma Alexa."
SUMIU = "Essa Alexa não está mais na conta. Escolha outra."
NENHUMA = "Nenhuma Alexa está com internet. Confira a tomada e o Wi-Fi."
SEM_TEXTO = "Escreva o que a Alexa vai falar."
FALA_LONGA = "O texto é grande demais para a Alexa falar. Escreva um mais curto."
AUDIO_FORA = "A Alexa só toca um áudio com endereço da internet, que começa com https://."
AUDIO_LONGO = "O endereço do áudio é comprido demais para a Alexa. Use um mais curto."
SEM_LISTA = "Essa lista não está mais na Alexa. Escolha outra."
SEM_ITEM = "Esse item não está mais na lista da Alexa."
MUDOU = "Esse item acabou de mudar na Alexa. Abra a lista de novo e repita."
ITEM_VAZIO = "Escreva o item."
ITEM_LONGO = "O item é grande demais para a lista da Alexa. Escreva um mais curto."
SEM_AVISO = "Esse alarme, lembrete ou timer não está mais na Alexa."
HORA_RUIM = "Escolha o dia e a hora do alarme."
JA_PASSOU = "Esse horário já passou. Escolha outro."
SO_UMA = "O alarme toca numa Alexa só. Escolha uma, não um grupo."


class ErroAlexa(ValueError):
    """A mensagem serve para a tela."""


class PrecisaEntrar(ErroAlexa):
    """Só entrando de novo na conta da Amazon."""


class _NaoSegue(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # os códigos da conta não vão atrás de um redirecionamento
        return None


_abridor = urllib.request.build_opener(_NaoSegue)


def _abrir(req, maximo):
    """(o código, [(cabeçalho, valor)], o corpo) de um pedido à Amazon; ErroAlexa quando ela não responde."""
    try:
        try:
            r = _abridor.open(req, timeout=20)
        except urllib.error.HTTPError as e:
            r = e
        with r:
            return r.status, list(r.headers.items()), r.read(maximo + 1)
    except (OSError, http.client.HTTPException):
        raise ErroAlexa(SEM_RESPOSTA) from None


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _json(corpo):
    """O objeto JSON de uma resposta, ou {}."""
    try:
        v = json.loads(corpo)
    except (ValueError, RecursionError):
        return {}
    return v if isinstance(v, dict) else {}


def _dentro(v, *caminho):
    """v[a][b]… sem cair quando a resposta não é a esperada ({} no lugar do que falta)."""
    for c in caminho:
        v = v.get(c) if isinstance(v, dict) else None
    return {} if v is None else v


def _codigo(v):
    v = v if isinstance(v, str) else ""
    return v if CODIGO_RE.fullmatch(v) else ""


def _do_endereco(colado):
    """O código de entrada do endereço colado; ErroAlexa se não for o da página final da Amazon."""
    try:
        u = urllib.parse.urlsplit("".join(str(colado or "").split()))  # o celular às vezes quebra o endereço em linhas
        host = (u.hostname or "").lower()
        cod = _codigo((urllib.parse.parse_qs(u.query).get("openid.oa2.authorization_code") or [""])[0])
    except ValueError:
        raise ErroAlexa(COLE) from None
    if u.scheme != "https" or not host.startswith("www.") or host[4:] not in DO_SITE or u.path.rstrip("/") != "/ap/maplanding" or not cod:
        raise ErroAlexa(COLE)
    return cod


def _limpo(texto):
    """O texto como ele é falado: a Alexa lê < e & como marcação, então eles saem."""
    t = re.sub(r"\s*&\s*", " e ", str(texto or ""))
    return re.sub(r"[\s\x00-\x1f\x7f<>]+", " ", t).strip()


def _partes(texto):
    """O texto em falas do tamanho que ela aceita, uma depois da outra, cortado no fim de uma frase ou entre palavras."""
    partes, most = [], tables.service_limit("alexa", "letras_por_fala")
    while len(texto) > most:
        fim = max(texto.rfind(p, 0, most) for p in (". ", "! ", "? ", "; ")) + 1
        fim = fim if fim > most // 3 else texto.rfind(" ", 0, most + 1)
        fim = fim if fim > 0 else most
        partes.append(texto[:fim].strip())
        texto = texto[fim:].strip()
    return [*partes, texto] if texto else partes


def _do_audio(url):
    """O endereço do áudio conferido: https e da internet (quem busca o arquivo é a Amazon, não a caixa)."""
    url = str(url or "").strip()
    try:
        u = urllib.parse.urlsplit(url)
        host, _ = (u.hostname or "").lower().rstrip("."), u.port
    except ValueError:
        raise ErroAlexa(AUDIO_FORA) from None
    try:
        fora = not ipaddress.ip_address(host).is_global
    except ValueError:
        fora = "." not in host or host.endswith((".local", ".lan", ".home", ".internal", ".intranet", ".localhost", ".home.arpa"))
    if u.scheme != "https" or fora or u.username is not None or not re.fullmatch(r"[\x21-\x7e]+", url):
        raise ErroAlexa(AUDIO_FORA)
    return url


def _dias(v):
    """Os dias em que um aviso repete: [] uma vez só, [0…6] de segunda a domingo, None uma repetição que não sei ler."""
    regra, padrao = v.get("rRuleData") if isinstance(v.get("rRuleData"), dict) else {}, v.get("recurringPattern") or ""
    textos = [r for r in regra.get("recurrenceRules") or [] if isinstance(r, str)]
    if not textos and regra.get("byWeekDays"):
        return sorted({DIAS.index(d) for d in regra["byWeekDays"] if d in DIAS})
    achados = set()
    for t in textos or ([padrao] if isinstance(padrao, str) and padrao else []):
        por_dia = re.search(r"BYDAY=([A-Z,]+)", t)
        numero = re.fullmatch(r"XXXX-WXX-([1-7])", t)
        if t == "P1D" or "FREQ=DAILY" in t:
            achados |= set(range(7))
        elif t in ("XXXX-WD", "XXXX-WE"):
            achados |= {0, 1, 2, 3, 4} if t == "XXXX-WD" else {5, 6}
        elif numero:
            achados.add(int(numero.group(1)) - 1)
        elif "FREQ=WEEKLY" in t and por_dia:
            achados |= {DIAS.index(d) for d in por_dia.group(1).split(",") if d in DIAS}
        else:
            return None
    return sorted(achados)


def _proxima(dias, hora, de, agora):
    """A próxima vez, num destes dias da semana, a partir do dia «de»."""
    dia = max(de, agora.date())
    for n in range(8):
        d = datetime.datetime.combine(dia + datetime.timedelta(days=n), hora)
        if d.weekday() in dias and d > agora:
            return d
    return None


class Alexa:
    """Uma conta da Amazon. Pode ser chamada por vários pedidos ao mesmo tempo."""

    def __init__(self, arquivo, log=lambda *a: None, abrir=_abrir, agora=time.time):
        self.arquivo, self.log, self.abrir, self.agora = arquivo, log, abrir, agora
        self._trava = threading.RLock()  # a conta: ler, trocar e gravar; duas renovações juntas viram uma
        self._vez = 0                    # sobe a cada código novo: quem levou um não sabe se outro já renovou
        self._esquecer_vistas()
        self._erro = ""
        self._d = self._ler()            # nunca muda por dentro: cada mudança é um dicionário novo (o estado lê sem esperar)

    def _esquecer_vistas(self):
        self._csrf, self._vistas, self._das_listas = "", (0, {}), {}

    # ---------- o arquivo
    def _ler(self):
        try:
            with open(self.arquivo, encoding="utf-8") as f:
                d = json.load(f)
            os.chmod(self.arquivo, 0o600)  # um backup de volta pode ter trazido outra permissão
            inteira = isinstance(d, dict) and (not d.get("refresh") or d.get("pais") in PAISES and d.get("site") in DO_SITE)
            return d if inteira else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            self.log("Alexa: não li a entrada guardada:", type(e).__name__)
            return {}

    def _mudar(self, d, preciso=False):
        """Troca e grava. Sem disco, a ligação segue até o app reiniciar; com preciso, é um erro."""
        self._d = d
        tmp = f"{self.arquivo}.{secrets.token_hex(4)}.tmp"
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.arquivo)), exist_ok=True)
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
                json.dump(d, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.arquivo)
        except OSError as e:
            with contextlib.suppress(OSError):
                os.remove(tmp)
            self.log("Alexa: não gravei a entrada:", type(e).__name__)
            if preciso:
                raise ErroAlexa(NAO_GUARDOU) from None

    # ---------- entrar e sair
    def endereco_de_entrada(self, pais="br"):
        """O endereço da Amazon para a pessoa abrir no navegador dela. Pedido de novo, é o mesmo até entrar ou vencer."""
        pais = str(pais or "").strip().lower()
        if pais not in PAISES:
            raise ErroAlexa(PAIS_TXT)
        with self._trava:
            p = self._pedido()
            if p.get("pais") != pais:
                p = {"pais": pais, "verificador": _b64(secrets.token_bytes(32)), "serie": self._d.get("serie") or secrets.token_hex(16).upper()}
            p = {**p, "em": self.agora()}
            self._mudar({**self._d, "pedido": p}, preciso=True)
        especie = "http://specs.openid.net/auth/2.0"
        return f"{ENTRADA}/ap/signin?" + urllib.parse.urlencode({
            "openid.return_to": f"{ENTRADA}/ap/maplanding",
            "openid.assoc_handle": "amzn_dp_project_dee_ios",
            "openid.identity": f"{especie}/identifier_select",
            "openid.claimed_id": f"{especie}/identifier_select",
            "openid.mode": "checkid_setup",
            "openid.ns": especie,
            "openid.ns.oa2": "http://www.amazon.com/ap/ext/oauth/2",
            "openid.ns.pape": "http://specs.openid.net/extensions/pape/1.0",
            "openid.pape.max_auth_age": "0",
            "openid.oa2.client_id": "device:" + self._cliente_de(p["serie"]),
            "openid.oa2.response_type": "code",
            "openid.oa2.scope": "device_auth_access offline_access",
            "openid.oa2.code_challenge_method": "S256",
            "openid.oa2.code_challenge": _b64(hashlib.sha256(p["verificador"].encode()).digest()),
            "pageId": "amzn_dp_project_dee_ios",
            "accountStatusPolicy": "P1",
            "language": PAISES[pais][1].replace("-", "_"),
        })

    @staticmethod
    def _cliente_de(serie):
        return f"{serie}#{tables.amazon()['aparelho']}".encode().hex()

    def _pedido(self):
        """A entrada que começou e ainda vale, ou {}."""
        p = self._d.get("pedido")
        return p if isinstance(p, dict) and 0 <= self.agora() - (p.get("em") or 0) < PEDIDO_VALE else {}

    def entrar(self, endereco_colado):
        """Troca o endereço colado pelos códigos da conta. Devolve o estado."""
        cod = _do_endereco(endereco_colado)
        with self._trava:
            p = self._pedido()
            if not p:
                raise ErroAlexa(EXPIROU)
            app = tables.amazon()
            frc = base64.b64encode(secrets.token_bytes(313)).decode().rstrip("=")
            mapa = {"device_user_dictionary": [], "device_registration_data": {"software_version": "1"},
                    "app_identifier": {"app_version": amazon_app.bundle_version(app), "bundle_id": "com.amazon.echo"}}
            st, _, corpo = self._mandar("POST", f"{CONTA}/auth/register", {
                "requested_extensions": ["device_info", "customer_info"],
                "cookies": {"website_cookies": [], "domain": ".amazon.com"},
                "registration_data": {
                    "domain": "Device", "app_version": app["versao"], "device_type": app["aparelho"], "device_name": f"%FIRST_NAME%'s%DUPE_STRATEGY_1ST%{APP}",
                    "os_version": app["ios"], "device_serial": p["serie"], "device_model": "iPhone", "app_name": APP, "software_version": "1"},
                "auth_data": {
                    "use_global_authentication": "true", "client_id": self._cliente_de(p["serie"]), "authorization_code": cod,
                    "code_verifier": p["verificador"], "code_algorithm": "SHA-256", "client_domain": "DeviceLegacy"},
                "user_context_map": {"frc": frc},
                "requested_token_type": ["bearer", "mac_dms", "website_cookies", "store_authentication_cookie"],
            }, {"User-Agent": amazon_app.phone_agent(app), "Cookie": f"frc={frc}; map-md={base64.b64encode(json.dumps(mapa).encode()).decode().rstrip('=')}"})
            if st == 429 or st >= 500:  # o endereço colado ainda pode valer
                self._falhou("entrar", st, SEM_RESPOSTA)
            r = _dentro(_json(corpo), "response", "success")
            refresh, acesso = (_codigo(_dentro(r, "tokens", "bearer", c)) for c in ("refresh_token", "access_token"))
            if not refresh or not acesso:
                self._mudar({k: v for k, v in self._d.items() if k != "pedido"})
                self._falhou("entrar", st, NAO_ENTENDI if st == 200 and r else NAO_ENTROU)
            pessoa = _dentro(r, "extensions", "customer_info")
            nome = _dentro(pessoa, "given_name") or _dentro(pessoa, "name")
            self._esquecer_vistas()
            self._vez += 1
            self._mudar({  # do que veio, só o que o app usa; o resto (as chaves do aparelho) não é guardado
                "serie": p["serie"], "pais": p["pais"], "site": PAISES[p["pais"]][0], "conta": nome if isinstance(nome, str) else "",
                "refresh": refresh, "acesso": acesso, "vence": self._vencimento(_dentro(r, "tokens", "bearer")),
                "cookies": self._cookies_de({".amazon.com": _dentro(r, "tokens", "website_cookies")}), "cookies_em": 0,
            }, preciso=True)
            self._erro = ""
            self.log("Alexa: entrou na conta da Amazon.")
            for passo in (self._achar_site, self._cliente):
                try:
                    passo()
                except ErroAlexa:
                    pass  # já está ligada: o que faltou é pedido de novo no primeiro uso, e o estado conta o erro
        return self.estado()

    def _achar_site(self):
        """O site da conta (amazon.com.br…), que pode não ser o do país escolhido."""
        st, _, corpo = self._mandar("GET", "https://alexa.amazon.com/api/welcome", None, self._cabecalhos("site", "alexa.amazon.com"))
        site = str(_dentro(_json(corpo), "alexaHostName") or "").lower().removeprefix("alexa.")
        if st == 200 and site in DO_SITE and site != self._d["site"]:
            self._mudar({**self._d, "site": site})

    def sair(self):
        """Tira o app da conta e apaga a entrada. {"na_amazon": False}: o aparelho ficou na lista da Amazon, para a pessoa tirar lá."""
        with self._trava:
            na_amazon = False
            if self._d.get("refresh") and not self._d.get("negada"):
                with contextlib.suppress(ErroAlexa):
                    self._pronta("alarme")
                    st, _, _ = self._mandar("POST", f"{CONTA}/auth/deregister", {"requested_deregister_type": "deregister_device"},
                                            {"User-Agent": amazon_app.phone_agent(tables.amazon()), "Authorization": f"Bearer {self._d['acesso']}"})
                    na_amazon = st == 200
            self._d, self._erro = {}, ""
            self._vez += 1
            self._esquecer_vistas()
            try:
                os.remove(self.arquivo)
            except FileNotFoundError:
                pass  # já não havia nada guardado
            except OSError:
                self._mudar({}, preciso=True)
            self.log("Alexa: saiu da conta da Amazon.")
        return {"na_amazon": na_amazon}

    def estado(self):
        """Para a tela, sem nenhum código da conta e sem falar com a Amazon."""
        d = self._d
        negada = bool(d.get("negada"))
        return {"ligada": bool(d.get("refresh")) and not negada, "conta": d.get("conta") or "", "pais": d.get("pais") or "",
                "site": d.get("site") or "", "entrando": bool(self._pedido()), "erro": ENTRAR_DE_NOVO if negada else self._erro}

    # ---------- os códigos da conta
    def _vencimento(self, r):
        try:
            return self.agora() + max(0, int(r.get("expires_in") or 0))
        except (TypeError, ValueError, AttributeError):
            return self.agora()  # sem o prazo, serve uma vez e troca

    @staticmethod
    def _cookies_de(por_site):
        """{site: {nome: valor}} de uma resposta da Amazon, só com o que cabe num cabeçalho."""
        saida = {}
        for site, lista in por_site.items() if isinstance(por_site, dict) else ():
            for c in lista if isinstance(lista, list) else ():
                nome, valor = _codigo(_dentro(c, "Name")), _dentro(c, "Value")
                if nome and isinstance(valor, str) and HOST_RE.fullmatch(site.lower().lstrip(".")):
                    valor = valor.replace('"', "")
                    if COOKIE_RE.fullmatch(valor):
                        saida.setdefault("." + site.lower().lstrip("."), {})[nome] = valor
        return saida

    def _pedir_codigo(self, url, tipo, **mais):
        app = tables.amazon()
        return self._mandar("POST", url, urllib.parse.urlencode({
            "app_name": "Amazon Alexa", "app_version": app["versao"], "di.sdk.version": app["mapa"], "source_token": self._d["refresh"],
            "package_name": "com.amazon.echo", "di.hw.version": "iPhone", "platform": "iOS", "requested_token_type": tipo,
            "source_token_type": "refresh_token", "di.os.name": "iOS", "di.os.version": app["ios"], "current_version": app["mapa"],
            "previous_version": app["mapa"], **mais}), {"User-Agent": amazon_app.phone_agent(app)})

    def _novo_acesso(self):
        st, _, corpo = self._pedir_codigo(f"{CONTA}/auth/token", "access_token")
        r = _json(corpo)
        acesso = _codigo(r.get("access_token"))
        if st == 200 and acesso:
            self._vez += 1
            self._mudar({**self._d, "acesso": acesso, "vence": self._vencimento(r)})
            return
        if st in (400, 401) and r.get("error") in MORTAS:
            self._mudar({**self._d, "negada": True})
            self._falhou("renovar a entrada", st, ENTRAR_DE_NOVO, PrecisaEntrar)
        self._falhou("renovar a entrada", st, SEM_RESPOSTA)

    def _novos_cookies(self):
        site = self._d["site"]
        for url, dominio in ((f"{CONTA}/auth/token", f"www.{site}"), (f"https://www.{site}/ap/exchangetoken/cookies", f".{site}")):
            st, _, corpo = self._pedir_codigo(url, "auth_cookies", domain=dominio)
            novos = self._cookies_de(_dentro(_json(corpo), "response", "tokens", "cookies"))
            if st == 200 and novos.get(f".{site}"):
                self._vez += 1
                self._csrf = ""
                self._mudar({**self._d, "cookies": {**self._d.get("cookies", {}), **novos}, "cookies_em": self.agora()})
                return
        self._novo_acesso()  # diz se a entrada acabou (PrecisaEntrar) ou se foi só isto que falhou
        self._falhou("renovar os cookies", st, SEM_RESPOSTA)

    def _pronta(self, modo):
        """Deixa a conta pronta para o pedido e devolve a vez dos códigos. site: cookies; alarme: o acesso; lista: os dois."""
        with self._trava:
            if not self._d.get("refresh"):
                raise PrecisaEntrar(DESLIGADA)
            if self._d.get("negada"):
                raise PrecisaEntrar(ENTRAR_DE_NOVO)
            if modo != "site" and self._d.get("vence", 0) - FOLGA <= self.agora():
                self._novo_acesso()
            if modo != "alarme" and not 0 <= self.agora() - self._d.get("cookies_em", 0) < COOKIES_VALEM:
                try:
                    self._novos_cookies()
                except PrecisaEntrar:
                    raise
                except ErroAlexa:
                    if not self._d.get("cookies", {}).get("." + self._d["site"]):
                        raise
                    self._mudar({**self._d, "cookies_em": self.agora() - COOKIES_VALEM + 3600})  # os de antes ainda servem: tenta em 1 hora
            return self._vez

    def _renovar(self, vez, modo):
        """Depois de um não: códigos novos, a não ser que outro pedido já os tenha trocado enquanto este esperava."""
        with self._trava:
            if self._vez != vez or not self._d.get("refresh"):
                return
            if modo != "site":
                self._novo_acesso()
            if modo != "alarme":
                self._novos_cookies()

    # ---------- a rede
    def _mandar(self, metodo, url, corpo, cabecalhos):
        """Um pedido, só para a Amazon e só por https: (o código, os cabeçalhos, o corpo)."""
        u = urllib.parse.urlsplit(url)
        if u.scheme != "https" or not HOST_RE.fullmatch(u.hostname or ""):
            raise ErroAlexa(NAO_ENTENDI)
        cab = dict(cabecalhos)
        if corpo is not None:
            cab["Content-Type"] = "application/x-www-form-urlencoded" if isinstance(corpo, str) else "application/json; charset=utf-8"
            corpo = (corpo if isinstance(corpo, str) else json.dumps(corpo)).encode()
        try:
            return self.abrir(urllib.request.Request(url, data=corpo, headers=cab, method=metodo), MAX)
        except Exception as e:  # noqa: BLE001  (o texto do erro pode trazer um cabeçalho: só o nome dele vai ao registro)
            self.log("Alexa: a Amazon não respondeu:", type(e).__name__)
            self._erro = SEM_RESPOSTA
        raise ErroAlexa(SEM_RESPOSTA)

    def _cabecalhos(self, modo, host):
        d = self._d
        if not d.get("refresh"):  # saiu da conta no meio do pedido
            raise PrecisaEntrar(DESLIGADA)
        if modo == "alarme":
            return {"User-Agent": amazon_app.phone_agent(tables.amazon()), "Accept": "application/json", "Authorization": d.get("acesso", "")}
        pares = {}
        for dominio, valores in d.get("cookies", {}).items():
            if ("." + host).endswith(dominio):
                pares.update(valores)
        cab = {"User-Agent": amazon_app.browser_agent(tables.amazon()), "Accept": "application/json", "Accept-Language": PAISES[d["pais"]][1]}
        if modo == "lista":
            loja = DO_SITE[d["site"]]
            cab.update({"User-Agent": amazon_app.phone_agent(tables.amazon()), "x-amz-access-token": d.get("acesso", ""), "x-amzn-as-metadata": json.dumps({
                "requestType": "ALEXA_APP", "applicationName": "AlexaApp", "localeInfo": {
                    "marketplaceId": loja[1][3:], "localeId": loja[1].replace("-", "_"), "marketplaceObfuscatedId": loja[2]}})})
        elif self._csrf:
            pares["csrf"] = cab["csrf"] = self._csrf
        cab["Cookie"] = "; ".join(f"{k}={v}" for k, v in pares.items())
        return cab

    def _ver_csrf(self, cabecalhos):
        """O código contra pedido falso vem num cookie da resposta e volta em quem muda alguma coisa."""
        for nome, valor in cabecalhos:
            m = re.match(r'\s*csrf="?([^;"\s]+)', valor) if nome.lower() == "set-cookie" else None
            if m and _codigo(m.group(1)):
                self._csrf = m.group(1)

    def _api(self, nome, metodo, url, corpo=None, modo="site", ler=True, faltou=NAO_FEZ):
        """Um pedido da conta. Com um não da Amazon, renova e tenta mais uma vez, só uma. Devolve o objeto da resposta; com
        ler, uma resposta que não é a esperada é um erro."""
        host = urllib.parse.urlsplit(url).hostname
        for volta in (0, 1):
            vez = self._pronta(modo)
            if modo == "site" and metodo != "GET" and not self._csrf:
                for caminho in ("/api/language", "/spa/index.html", "/api/devices-v2/device?cached=false"):
                    self._ver_csrf(self._mandar("GET", f"https://{host}{caminho}", None, self._cabecalhos("site", host))[1])
                    if self._csrf:
                        break
            st, cab, dados = self._mandar(metodo, url, corpo, self._cabecalhos(modo, host))
            self._ver_csrf(cab)
            nao = st in (401, 403) or 300 <= st < 400  # sem a entrada, o site manda para a página de entrar
            if not nao or volta:
                break
            self._renovar(vez, modo)
        if not 200 <= st < 300:
            self._falhou(nome, st, RECUSOU if nao else faltou if st == 404 else MUDOU if st == 409 else SEM_RESPOSTA if st >= 500
                         else MUITOS if st == 429 or b"hrottl" in dados else NAO_FEZ)
        r = _json(dados) if len(dados) <= MAX else {}
        if ler and not r:
            self._falhou(nome, st, NAO_ENTENDI)
        self._erro = ""
        return r

    def _falhou(self, nome, st, texto, classe=ErroAlexa):
        self.log(f"Alexa: {nome}: a Amazon respondeu {st}.")
        self._erro = texto
        raise classe(texto)

    def _da_alexa(self, caminho):
        self._pronta("site")
        return f"https://alexa.{self._d.get('site')}{caminho}"

    def _cliente(self):
        """O número da conta na Alexa, que vai em cada fala."""
        if not self._d.get("cliente"):
            r = self._api("a conta", "GET", self._da_alexa("/api/users/me"))
            if not _codigo(r.get("id")):
                self._falhou("a conta", 200, NAO_ENTENDI)
            nome = self._d.get("conta") or r.get("fullName")
            with self._trava:
                if self._d.get("refresh"):
                    self._mudar({**self._d, "cliente": r["id"], "conta": nome if isinstance(nome, str) else ""})
            return r["id"]
        return self._d["cliente"]

    def _idioma(self):
        return PAISES.get(self._d.get("pais"), PAISES["br"])[1]

    # ---------- as caixas
    def _caixas(self, vale=CAIXAS_VALEM):
        """{id: a caixa ou o grupo}; o modelo é o que a Amazon pede junto do número de série."""
        quando, caixas = self._vistas
        if caixas and 0 <= self.agora() - quando < vale:
            return caixas
        r = self._api("os aparelhos", "GET", self._da_alexa("/api/devices-v2/device?cached=false"))
        if not isinstance(r.get("devices"), list):
            self._falhou("os aparelhos", 200, NAO_ENTENDI)
        caixas, apps = {}, {tables.amazon()["aparelho"], *tables.amazon()["outros_aparelhos"]}  # os aplicativos da Alexa (iPhone, Android, PC) não são caixas
        for a in r["devices"]:
            serie, modelo, familia = (_dentro(a, c) for c in ("serialNumber", "deviceType", "deviceFamily"))
            if not serie or not isinstance(serie, str) or not isinstance(modelo, str) or modelo in apps:
                continue
            if familia != "WHA" and "MICROPHONE" not in (a.get("capabilities") or []):  # a lâmpada, a tomada…
                continue
            caixas[serie] = {"id": serie, "nome": str(a.get("accountName") or "Alexa"), "tipo": TIPOS.get(str(familia), "outro"),
                             "online": a.get("online") is not False, "grupos": [], "modelo": modelo,
                             "membros": [m for m in a.get("clusterMembers") or [] if isinstance(m, str)]}
        for g in caixas.values():
            g["membros"] = [m for m in g["membros"] if m in caixas and caixas[m]["tipo"] != "grupo"] if g["tipo"] == "grupo" else []
            for m in g["membros"]:
                caixas[m]["grupos"].append(g["id"])
        self._vistas = (self.agora(), caixas)
        return caixas

    def aparelhos(self):
        """[{id, nome, tipo (caixa, tela, tv, tablet, grupo, outro), online, grupos: [id], membros: [id]}], na ordem do nome, os grupos no fim."""
        todas = [{k: v for k, v in c.items() if k != "modelo"} for c in self._caixas(0).values()]
        return sorted(todas, key=lambda c: (c["tipo"] == "grupo", c["nome"].casefold()))

    def _alvos(self, ids):
        """(as caixas que vão receber, as que estão sem internet). Sem ids, todas as caixas e telas; um grupo vira as caixas dele."""
        ids = [ids] if isinstance(ids, str) else None if ids is None else list(ids)
        if ids == []:
            raise ErroAlexa(ESCOLHA)
        caixas = self._caixas()
        if ids and any(i not in caixas or not caixas[i]["online"] for i in ids):
            caixas = self._caixas(2)  # a de agora mesmo: ela pode ter voltado
        if ids is None:
            escolhidas = [c for c in caixas.values() if c["tipo"] in ("caixa", "tela")]
        elif any(i not in caixas for i in ids):
            raise ErroAlexa(SUMIU)
        else:
            series = [m for i in ids for m in (caixas[i]["membros"] if caixas[i]["tipo"] == "grupo" else [i])]
            escolhidas = [caixas[m] for m in dict.fromkeys(series)]
        vao, fora = [c for c in escolhidas if c["online"]], [c for c in escolhidas if not c["online"]]
        if not vao:
            raise ErroAlexa(f"«{fora[0]['nome']}» está sem internet. Confira a tomada e o Wi-Fi." if len(fora) == 1 and ids else NENHUMA)
        return vao, fora

    # ---------- falar, anunciar e tocar
    def _tocar_nos(self, nos):
        seq = {"@type": MODELO + "Sequence", "startNode": {"@type": MODELO + "SerialNode", "nodesToExecute": nos}}
        self._api("falar", "POST", self._da_alexa("/api/behaviors/preview"),
                  {"behaviorId": "PREVIEW", "sequenceJson": json.dumps(seq), "status": "ENABLED"}, ler=False)

    @staticmethod
    def _no(tipo, carga):
        return {"@type": MODELO + "OpaquePayloadOperationNode", "type": tipo, "operationPayload": carga}

    def _falas(self, textos, ids):
        """Cada texto é uma fala, uma depois da outra; em várias caixas, todas ao mesmo tempo."""
        vao, fora = self._alvos(ids)
        cliente, nos = self._cliente(), []
        for t in textos:
            juntas = [self._no("Alexa.Speak", {
                "deviceType": c["modelo"], "deviceSerialNumber": c["id"], "locale": self._idioma(), "customerId": cliente, "textToSpeak": t,
                "target": {"customerId": cliente, "devices": [{"deviceSerialNumber": c["id"], "deviceTypeId": c["modelo"]}]},
                "skillId": "amzn1.ask.1p.saysomething"}) for c in vao]
            nos.append(juntas[0] if len(juntas) == 1 else {"@type": MODELO + "ParallelNode", "nodesToExecute": juntas})
        self._tocar_nos(nos)
        return {"para": [c["id"] for c in vao], "fora": [c["id"] for c in fora]}

    @staticmethod
    def _fala(texto):
        t = _limpo(texto)
        if not t:
            raise ErroAlexa(SEM_TEXTO)
        if len(t) > tables.service_limit("alexa", "letras"):
            raise ErroAlexa(FALA_LONGA)
        return t

    def falar(self, texto, ids=None):
        """A Alexa fala o texto, sem aviso antes. Devolve {"para": [id], "fora": [id das que estão sem internet]}."""
        return self._falas(_partes(self._fala(texto)), ids)

    def anunciar(self, texto, ids=None):
        """O anúncio: o som de aviso, a fala e o texto na tela das Echo Show. Só toca com as Comunicações da caixa ligadas."""
        t = self._fala(texto)
        vao, fora = self._alvos(ids)
        cliente = self._cliente()
        self._tocar_nos([self._no("AlexaAnnouncement", {
            "customerId": cliente, "expireAfter": "PT5S", "skillId": "amzn1.ask.1p.routines.messaging",
            "content": [{"locale": self._idioma(), "display": {"title": APP, "body": t}, "speak": {"type": "text", "value": t}}],
            "target": {"customerId": cliente, "devices": [{"deviceSerialNumber": c["id"], "deviceTypeId": c["modelo"]} for c in vao]}})])
        return {"para": [c["id"] for c in vao], "fora": [c["id"] for c in fora]}

    def tocar(self, url_mp3, ids=None):
        """Toca um MP3 da internet nas caixas. O formato que a Alexa aceita está no README; ela não conta ao app quando não consegue tocar."""
        fala = f"<audio src='{html.escape(_do_audio(url_mp3))}' />"
        if len(fala) > tables.service_limit("alexa", "letras_por_fala"):
            raise ErroAlexa(AUDIO_LONGO)
        return self._falas([fala], ids)

    # ---------- as listas
    def _lista_api(self, nome, metodo, caminho, corpo=None, faltou=SEM_LISTA, ler=True):
        self._pronta("lista")
        return self._api(nome, metodo, f"https://www.{self._d.get('site')}/alexashoppinglists/api/v2/lists{caminho}", corpo, "lista", ler, faltou)

    def _id_da_lista(self, lista):
        """O id no endereço: «compras» e «tarefas» servem no lugar do id."""
        if lista in ("compras", "tarefas"):
            if lista not in self._das_listas:
                self.listas()
            lista = self._das_listas.get(lista)
        if not lista:
            raise ErroAlexa(SEM_LISTA)
        return urllib.parse.quote(str(lista), safe="")

    def listas(self):
        """[{id, nome, tipo (compras, tarefas, outra), abertos (quantos por fazer, ou None)}]."""
        corpo = {"listAttributesToAggregate": [{"type": "totalActiveItemsCount"}], "listOwnershipType": None}
        r = self._lista_api("as listas", "POST", "/fetch", corpo)
        if not isinstance(r.get("listInfoList"), list):
            self._falhou("as listas", 200, NAO_ENTENDI)
        saida = []
        for x in r["listInfoList"]:
            i, abertos = _dentro(x, "listId"), _dentro(x, "aggregatedAttributes", "totalActiveItemsCount")
            if not i or not isinstance(i, str) or x.get("listStatus") == "ARCHIVED":
                continue
            tipo, nome = LISTAS.get(x.get("listType"), ("outra", "Lista"))
            saida.append({"id": i, "nome": str(x.get("listName") or nome), "tipo": tipo, "abertos": int(abertos) if str(abertos).isdigit() else None})
        self._das_listas = {x["tipo"]: x["id"] for x in reversed(saida)}
        return saida

    @staticmethod
    def _item(x):
        if not isinstance(x, dict) or not isinstance(x.get("itemId"), str):
            return None
        return {"id": x["itemId"], "texto": str(x.get("itemName") or ""), "feito": x.get("itemStatus") == "COMPLETE", "versao": x.get("version")}

    def itens(self, lista):
        """[{id, texto, feito, versao}] da lista (o id dela, «compras» ou «tarefas»)."""
        caminho, saida, prox, vistas = f"/{self._id_da_lista(lista)}/items/fetch?limit=100", [], None, set()
        for _ in range(MAX_PAGINAS):
            corpo = {"itemAttributesToProject": ["quantity", "note"], **({"nextToken": prox} if prox else {})}
            r = self._lista_api("a lista", "POST", caminho, corpo)
            if not isinstance(r.get("itemInfoList", []), list):
                self._falhou("a lista", 200, NAO_ENTENDI)
            saida += [i for i in map(self._item, r.get("itemInfoList", [])) if i]
            prox = r.get("nextToken")
            if not isinstance(prox, str) or not prox or prox in vistas:
                break
            vistas.add(prox)
        return saida

    @staticmethod
    def _texto_do_item(texto):
        t = re.sub(r"[\s\x00-\x1f\x7f]+", " ", str(texto or "")).strip()
        if not t or len(t) > tables.service_limit("alexa", "letras_do_item"):
            raise ErroAlexa(ITEM_LONGO if t else ITEM_VAZIO)
        return t

    def por(self, lista, texto):
        """Põe um item. Devolve o item posto (None se a Amazon não disser qual foi)."""
        corpo = {"items": [{"itemType": "KEYWORD", "itemName": self._texto_do_item(texto)}]}
        r = self._lista_api("pôr na lista", "POST", f"/{self._id_da_lista(lista)}/items", corpo, ler=False)
        postos = [i for i in map(self._item, r["itemInfoList"] if isinstance(r.get("itemInfoList"), list) else []) if i]
        if r.get("failures") and not postos:
            self._falhou("pôr na lista", 200, NAO_FEZ)
        return postos[0] if postos else None  # sem o item na resposta ele pode ter entrado: um erro faria a pessoa pôr de novo

    def _mudar_item(self, nome, metodo, lista, item, mudancas=None):
        """A Amazon só muda um item junto da versão dele: a de agora é lida na hora."""
        atual = next((i for i in self.itens(lista) if i["id"] == item), None)
        if not atual or atual["versao"] is None:
            raise ErroAlexa(SEM_ITEM)
        corpo = {"itemAttributesToUpdate": mudancas, "itemAttributesToRemove": []} if mudancas else None
        onde = f"/{self._id_da_lista(lista)}/items/{urllib.parse.quote(item, safe='')}?version={urllib.parse.quote(str(atual['versao']))}"
        self._lista_api(nome, metodo, onde, corpo, SEM_ITEM, ler=False)

    def marcar(self, lista, item, feito=True):
        self._mudar_item("marcar o item", "PUT", lista, item, [{"type": "itemStatus", "value": "COMPLETE" if feito else "ACTIVE"}])

    def renomear(self, lista, item, texto):
        self._mudar_item("mudar o item", "PUT", lista, item, [{"type": "itemName", "value": self._texto_do_item(texto)}])

    def apagar(self, lista, item):
        self._mudar_item("apagar o item", "DELETE", lista, item)

    # ---------- alarmes, lembretes e timers
    def _notificacoes(self):
        r = self._api("os alarmes", "GET", self._da_alexa("/api/notifications"))
        if not isinstance(r.get("notifications"), list):
            self._falhou("os alarmes", 200, NAO_ENTENDI)
        return [n for n in r["notifications"] if isinstance(n, dict) and n.get("type") in AVISOS and n.get("id")]

    def avisos(self):
        """[{id, tipo (alarme, lembrete, timer), nome, aparelho (id), quando, hora, repete, ligado, restam}], os ligados primeiro. quando: a
        próxima vez ("2026-12-28T07:00:00"), ou None se já passou ou não dá para saber; repete: [] uma vez só, [0…6] de segunda a
        domingo, None uma repetição que o app não sabe ler; restam: os segundos de um timer parado."""
        agora = datetime.datetime.fromtimestamp(self.agora())
        saida = [self._aviso(n, agora) for n in self._notificacoes()]
        return sorted(saida, key=lambda a: (not a["ligado"], a["quando"] or "9"))

    @staticmethod
    def _aviso(n, agora):
        tipo, dias, quando, hora = AVISOS[n["type"]], _dias(n), None, None
        marca = n.get("triggerTime") if tipo == "timer" else n.get("alarmTime") if tipo == "lembrete" else None
        with contextlib.suppress(TypeError, ValueError, OverflowError, OSError):
            if tipo != "timer" and n.get("originalTime"):
                hora = datetime.time.fromisoformat(n["originalTime"][:8])
                de = datetime.date.fromisoformat(n["originalDate"][:10]) if n.get("originalDate") else agora.date()
                quando = _proxima(dias, hora, de, agora) if dias else datetime.datetime.combine(de, hora) if dias == [] else None
            if marca:
                quando = datetime.datetime.fromtimestamp(marca / 1000)
        quando = quando.replace(microsecond=0) if quando and quando > agora else None
        hora = hora or (quando.time() if quando else None)
        resta = n.get("remainingTime")
        nome = n.get({"alarme": "alarmLabel", "lembrete": "reminderLabel", "timer": "timerLabel"}[tipo])
        return {"id": str(n["id"]), "tipo": tipo, "nome": str(nome or ""), "aparelho": str(n.get("deviceSerialNumber") or ""),
                "quando": quando.isoformat() if quando else None, "hora": hora.strftime("%H:%M") if hora else None, "repete": dias,
                "ligado": n.get("status") == "ON",
                "restam": int(resta // 1000) if n.get("status") == "PAUSED" and isinstance(resta, (int, float)) else None}

    def _site_dos_alarmes(self):
        if not self._d.get("alarmes"):
            try:
                url = str(self._api("os endereços", "GET", self._da_alexa("/api/endpoints")).get("alexaApiUrl") or "").rstrip("/")
            except PrecisaEntrar:
                raise
            except ErroAlexa:
                url = ""
            u = urllib.parse.urlsplit(url)
            if u.scheme != "https" or not HOST_RE.fullmatch(u.hostname or "") or u.path:
                return f"https://{DO_SITE.get(self._d.get('site'), PAISES['br'])[3]}-api-alexa.amazon.com"
            with self._trava:
                if self._d.get("refresh"):
                    self._mudar({**self._d, "alarmes": f"https://{u.hostname}"})
            return f"https://{u.hostname}"
        return self._d["alarmes"]

    def criar_alarme(self, aparelho, quando, repete=()):
        """Um alarme numa caixa. quando: um datetime ou "2026-12-28T07:00", na hora da casa; repete: os dias, 0 (segunda) a 6 (domingo)."""
        try:
            q = quando if isinstance(quando, datetime.datetime) else datetime.datetime.fromisoformat(str(quando))
            q = (q.astimezone().replace(tzinfo=None) if q.tzinfo else q).replace(microsecond=0)
            dias = sorted({int(d) for d in repete or ()})
            if any(not 0 <= d <= 6 for d in dias):
                raise ValueError
        except (TypeError, ValueError):
            raise ErroAlexa(HORA_RUIM) from None
        agora = datetime.datetime.fromtimestamp(self.agora())
        q = _proxima(dias, q.time(), q.date(), agora) if dias else q
        if q <= agora:
            raise ErroAlexa(JA_PASSOU)
        c = self._caixas().get(aparelho)
        if not c or c["tipo"] == "grupo":
            raise ErroAlexa(SO_UMA if c else SUMIU)
        vez = {"scheduledTime": q.isoformat()}
        if dias:
            semana = {"freq": "WEEKLY", "byDay": [DIAS[d] for d in dias]}
            vez["recurrence"] = {**({"freq": "DAILY"} if len(dias) == 7 else semana), "interval": 1}
        self._api("criar o alarme", "POST", self._site_dos_alarmes() + "/v1/alerts/alarms",
                  {"trigger": vez, "extensions": [], "endpointId": f"{c['id']}@{c['modelo']}"}, "alarme", ler=False)

    def apagar_aviso(self, aviso):
        """Apaga um alarme, um lembrete ou um timer (o id que veio em avisos). A Amazon pede o aviso inteiro de volta."""
        n = next((n for n in self._notificacoes() if str(n["id"]) == aviso), None)
        if not n:
            raise ErroAlexa(SEM_AVISO)
        onde = self._da_alexa("/api/notifications/" + urllib.parse.quote(str(n["id"]), safe=""))
        self._api("apagar o alarme", "DELETE", onde, n, faltou=SEM_AVISO, ler=False)
