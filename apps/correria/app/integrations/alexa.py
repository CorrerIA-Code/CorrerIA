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
INPUT, ACCOUNT = "https://www.amazon.com", "https://api.amazon.com"
COUNTRIES = {  # o país: o site, o idioma, o número da loja nas listas e a região dos alarmes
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
DO_SITE = {v[0]: v for v in COUNTRIES.values()}
HOST_RE = re.compile(r"(?:[a-z0-9-]+\.)*(?:" + "|".join(re.escape(d) for d in DO_SITE) + r"|amazonalexa\.com)")
CODE_RE = re.compile(r"[\x21-\x7e]+")               # um código da conta que cabe num cabeçalho
COOKIE_RE = re.compile(r"[\x20-\x3a\x3c-\x7e]*")  # e o valor de um cookie (sem;)
DEAD = ("invalid_grant", "invalid_token", "unauthorized_client")  # a entrada acabou; o resto é passageiro

MAX = 8 * 1024 * 1024
REQUEST_VALID = 3600               # para entrar no site e colar o endereço (o código da Amazon, depois de pronto, dura uns 5 minutos)
COOKIES_VALID = 4 * 24 * 3600
SLACK = 60                       # troca o código de acesso um pouco antes de ele vencer
VALID_SPEAKERS = 60                # a lista de aparelhos serve para falas seguidas
MAX_PAGES = 30                 # 100 itens em cada
DAYS = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
KINDS = {"WHA": "grupo", "ECHO": "caixa", "KNIGHT": "tela", "ROOK": "tela", "FIRE_TV": "tv", "TABLET": "tablet"}
NOTICES = {"Alarm": "alarme", "MusicAlarm": "alarme", "Reminder": "lembrete", "Timer": "timer"}
ALL_LISTS = {"SHOP": ("compras", "Lista de compras"), "TODO": ("tarefas", "Lista de tarefas")}
MODEL = "com.amazon.alexa.behaviors.model."

DISABLED_ONE = "Para usar a Alexa, entre na conta da Amazon."
ENTER_AGAIN = "A entrada na conta da Amazon venceu. Entre de novo."
COUNTRY_TXT = "Escolha o país da conta da Amazon."
PASTE_IT = ("Esse não é o endereço da página final da Amazon. Entre na conta e, quando a página não abrir, "
        "copie o endereço inteiro do navegador e cole aqui.")
EXPIRED = "O tempo para entrar na Amazon acabou. Comece de novo."
DID_NOT_ENTER = "A Amazon não aceitou o endereço colado. Comece de novo e cole o endereço assim que a página final aparecer."
NO_ANSWER = "A Amazon não respondeu. Tente de novo daqui a pouco."
MANY = "A Amazon recebeu pedidos demais. Tente de novo daqui a alguns minutos."
REFUSED = "A Amazon recusou o pedido. Se acontecer de novo, saia da conta e entre outra vez."
DID_NOT_DO = "A Amazon não fez o que foi pedido. Tente de novo."
NOT_UNDERSTOOD = "Não entendi a resposta da Amazon. Tente de novo mais tarde."
DID_NOT_STORE = "Não consegui guardar a entrada na Amazon. Confira se há espaço livre no servidor e tente de novo."
CHOICE = "Escolha uma Alexa."
GONE = "Essa Alexa não está mais na conta. Escolha outra."
NONE_OF_THEM = "Nenhuma Alexa está com internet. Confira a tomada e o Wi-Fi."
NO_TEXT = "Escreva o que a Alexa vai falar."
LONG_SPEECH = "O texto é grande demais para a Alexa falar. Escreva um mais curto."
AUDIO_EXCLUDED = "A Alexa só toca um áudio com endereço da internet, que começa com https://."
LONG_AUDIO = "O endereço do áudio é comprido demais para a Alexa. Use um mais curto."
NO_LIST = "Essa lista não está mais na Alexa. Escolha outra."
NO_ITEM = "Esse item não está mais na lista da Alexa."
CHANGED = "Esse item acabou de mudar na Alexa. Abra a lista de novo e repita."
EMPTY_ITEM = "Escreva o item."
LONG_ITEM = "O item é grande demais para a lista da Alexa. Escreva um mais curto."
NO_NOTICE = "Esse alarme, lembrete ou timer não está mais na Alexa."
BAD_HOUR = "Escolha o dia e a hora do alarme."
ALREADY_PASSED = "Esse horário já passou. Escolha outro."
ONE_ONLY = "O alarme toca numa Alexa só. Escolha uma, não um grupo."


class AlexaError(ValueError):
    """A mensagem serve para a tela."""


class NeedsSignIn(AlexaError):
    """Só entrando de novo na conta da Amazon."""


class _NeverRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # os códigos da conta não vão atrás de um redirecionamento
        return None


_opener = urllib.request.build_opener(_NeverRedirect)


def _open(req, maximum):
    """(o código, [(cabeçalho, valor)], o corpo) de um pedido à Amazon; AlexaError quando ela não responde."""
    try:
        try:
            r = _opener.open(req, timeout=20)
        except urllib.error.HTTPError as e:
            r = e
        with r:
            return r.status, list(r.headers.items()), r.read(maximum + 1)
    except (OSError, http.client.HTTPException):
        raise AlexaError(NO_ANSWER) from None


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _json(body):
    """O objeto JSON de uma resposta, ou {}."""
    try:
        v = json.loads(body)
    except (ValueError, RecursionError):
        return {}
    return v if isinstance(v, dict) else {}


def _inside(v, *full_path):
    """v[a][b]… sem cair quando a resposta não é a esperada ({} no lugar do que falta)."""
    for c in full_path:
        v = v.get(c) if isinstance(v, dict) else None
    return {} if v is None else v


def _code(v):
    v = v if isinstance(v, str) else ""
    return v if CODE_RE.fullmatch(v) else ""


def _from_address(pasted):
    """O código de entrada do endereço colado; AlexaError se não for o da página final da Amazon."""
    try:
        u = urllib.parse.urlsplit("".join(str(pasted or "").split()))  # o celular às vezes quebra o endereço em linhas
        host = (u.hostname or "").lower()
        code_id = _code((urllib.parse.parse_qs(u.query).get("openid.oa2.authorization_code") or [""])[0])
    except ValueError:
        raise AlexaError(PASTE_IT) from None
    if u.scheme != "https" or not host.startswith("www.") or host[4:] not in DO_SITE or u.path.rstrip("/") != "/ap/maplanding" or not code_id:
        raise AlexaError(PASTE_IT)
    return code_id


def _cleaned(text):
    """O texto como ele é falado: a Alexa lê < e & como marcação, então eles saem."""
    t = re.sub(r"\s*&\s*", " e ", str(text or ""))
    return re.sub(r"[\s\x00-\x1f\x7f<>]+", " ", t).strip()


def _parts(text):
    """O texto em falas do tamanho que ela aceita, uma depois da outra, cortado no fim de uma frase ou entre palavras."""
    parts, most = [], tables.service_limit("alexa", "letras_por_fala")
    while len(text) > most:
        end = max(text.rfind(p, 0, most) for p in (". ", "! ", "? ", "; ")) + 1
        end = end if end > most // 3 else text.rfind(" ", 0, most + 1)
        end = end if end > 0 else most
        parts.append(text[:end].strip())
        text = text[end:].strip()
    return [*parts, text] if text else parts


def _of_audio(url):
    """O endereço do áudio conferido: https e da internet (quem busca o arquivo é a Amazon, não a caixa)."""
    url = str(url or "").strip()
    try:
        u = urllib.parse.urlsplit(url)
        host, _ = (u.hostname or "").lower().rstrip("."), u.port
    except ValueError:
        raise AlexaError(AUDIO_EXCLUDED) from None
    try:
        outside = not ipaddress.ip_address(host).is_global
    except ValueError:
        outside = "." not in host or host.endswith((".local", ".lan", ".home", ".internal", ".intranet", ".localhost", ".home.arpa"))
    if u.scheme != "https" or outside or u.username is not None or not re.fullmatch(r"[\x21-\x7e]+", url):
        raise AlexaError(AUDIO_EXCLUDED)
    return url


def _days(v):
    """Os dias em que um aviso repete: [] uma vez só, [0…6] de segunda a domingo, None uma repetição que não sei ler."""
    rule_def, default_value = v.get("rRuleData") if isinstance(v.get("rRuleData"), dict) else {}, v.get("recurringPattern") or ""
    texts = [r for r in rule_def.get("recurrenceRules") or [] if isinstance(r, str)]
    if not texts and rule_def.get("byWeekDays"):
        return sorted({DAYS.index(d) for d in rule_def["byWeekDays"] if d in DAYS})
    findings = set()
    for t in texts or ([default_value] if isinstance(default_value, str) and default_value else []):
        by_day = re.search(r"BYDAY=([A-Z,]+)", t)
        number = re.fullmatch(r"XXXX-WXX-([1-7])", t)
        if t == "P1D" or "FREQ=DAILY" in t:
            findings |= set(range(7))
        elif t in ("XXXX-WD", "XXXX-WE"):
            findings |= {0, 1, 2, 3, 4} if t == "XXXX-WD" else {5, 6}
        elif number:
            findings.add(int(number.group(1)) - 1)
        elif "FREQ=WEEKLY" in t and by_day:
            findings |= {DAYS.index(d) for d in by_day.group(1).split(",") if d in DAYS}
        else:
            return None
    return sorted(findings)


def _next(days, hour, src, now):
    """A próxima vez, num destes dias da semana, a partir do dia «de»."""
    day = max(src, now.date())
    for n in range(8):
        d = datetime.datetime.combine(day + datetime.timedelta(days=n), hour)
        if d.weekday() in days and d > now:
            return d
    return None


class Alexa:
    """Uma conta da Amazon. Pode ser chamada por vários pedidos ao mesmo tempo."""

    def __init__(self, file, log=lambda *a: None, open_=_open, now=time.time):
        self.file, self.log, self.open_, self.now = file, log, open_, now
        self._lock = threading.RLock()  # a conta: ler, trocar e gravar; duas renovações juntas viram uma
        self._turn = 0                    # sobe a cada código novo: quem levou um não sabe se outro já renovou
        self._forget_views()
        self._error = ""
        self._d = self._read()            # nunca muda por dentro: cada mudança é um dicionário novo (o estado lê sem esperar)

    def _forget_views(self):
        self._csrf, self._sights, self._of_lists = "", (0, {}), {}

    # ---------- o arquivo
    def _read(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
            os.chmod(self.file, 0o600)  # um backup de volta pode ter trazido outra permissão
            whole = isinstance(d, dict) and (not d.get("refresh") or d.get("pais") in COUNTRIES and d.get("site") in DO_SITE)
            return d if whole else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            self.log("Alexa: não li a entrada guardada:", type(e).__name__)
            return {}

    def _do_change(self, d, i_need=False):
        """Troca e grava. Sem disco, a ligação segue até o app reiniciar; com preciso, é um erro."""
        self._d = d
        tmp = f"{self.file}.{secrets.token_hex(4)}.tmp"
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.file)), exist_ok=True)
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
                json.dump(d, f)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, self.file)
        except OSError as e:
            with contextlib.suppress(OSError):
                os.remove(tmp)
            self.log("Alexa: não gravei a entrada:", type(e).__name__)
            if i_need:
                raise AlexaError(DID_NOT_STORE) from None

    # ---------- entrar e sair
    def inbound_address(self, country="br"):
        """O endereço da Amazon para a pessoa abrir no navegador dela. Pedido de novo, é o mesmo até entrar ou vencer."""
        country = str(country or "").strip().lower()
        if country not in COUNTRIES:
            raise AlexaError(COUNTRY_TXT)
        with self._lock:
            p = self._request()
            if p.get("pais") != country:
                p = {"pais": country, "verificador": _b64(secrets.token_bytes(32)), "serie": self._d.get("serie") or secrets.token_hex(16).upper()}
            p = {**p, "em": self.now()}
            self._do_change({**self._d, "pedido": p}, i_need=True)
        species = "http://specs.openid.net/auth/2.0"
        return f"{INPUT}/ap/signin?" + urllib.parse.urlencode({
            "openid.return_to": f"{INPUT}/ap/maplanding",
            "openid.assoc_handle": "amzn_dp_project_dee_ios",
            "openid.identity": f"{species}/identifier_select",
            "openid.claimed_id": f"{species}/identifier_select",
            "openid.mode": "checkid_setup",
            "openid.ns": species,
            "openid.ns.oa2": "http://www.amazon.com/ap/ext/oauth/2",
            "openid.ns.pape": "http://specs.openid.net/extensions/pape/1.0",
            "openid.pape.max_auth_age": "0",
            "openid.oa2.client_id": "device:" + self._client_of(p["serie"]),
            "openid.oa2.response_type": "code",
            "openid.oa2.scope": "device_auth_access offline_access",
            "openid.oa2.code_challenge_method": "S256",
            "openid.oa2.code_challenge": _b64(hashlib.sha256(p["verificador"].encode()).digest()),
            "pageId": "amzn_dp_project_dee_ios",
            "accountStatusPolicy": "P1",
            "language": COUNTRIES[country][1].replace("-", "_"),
        })

    @staticmethod
    def _client_of(series):
        return f"{series}#{tables.amazon()['aparelho']}".encode().hex()

    def _request(self):
        """A entrada que começou e ainda vale, ou {}."""
        p = self._d.get("pedido")
        return p if isinstance(p, dict) and 0 <= self.now() - (p.get("em") or 0) < REQUEST_VALID else {}

    def enter(self, pasted_address):
        """Troca o endereço colado pelos códigos da conta. Devolve o estado."""
        code_id = _from_address(pasted_address)
        with self._lock:
            p = self._request()
            if not p:
                raise AlexaError(EXPIRED)
            app = tables.amazon()
            frc = base64.b64encode(secrets.token_bytes(313)).decode().rstrip("=")
            map_data = {"device_user_dictionary": [], "device_registration_data": {"software_version": "1"},
                    "app_identifier": {"app_version": amazon_app.bundle_version(app), "bundle_id": "com.amazon.echo"}}
            st, _, body = self._do_send("POST", f"{ACCOUNT}/auth/register", {
                "requested_extensions": ["device_info", "customer_info"],
                "cookies": {"website_cookies": [], "domain": ".amazon.com"},
                "registration_data": {
                    "domain": "Device", "app_version": app["versao"], "device_type": app["aparelho"], "device_name": f"%FIRST_NAME%'s%DUPE_STRATEGY_1ST%{APP}",
                    "os_version": app["ios"], "device_serial": p["serie"], "device_model": "iPhone", "app_name": APP, "software_version": "1"},
                "auth_data": {
                    "use_global_authentication": "true", "client_id": self._client_of(p["serie"]), "authorization_code": code_id,
                    "code_verifier": p["verificador"], "code_algorithm": "SHA-256", "client_domain": "DeviceLegacy"},
                "user_context_map": {"frc": frc},
                "requested_token_type": ["bearer", "mac_dms", "website_cookies", "store_authentication_cookie"],
            }, {"User-Agent": amazon_app.phone_agent(app), "Cookie": f"frc={frc}; map-md={base64.b64encode(json.dumps(map_data).encode()).decode().rstrip('=')}"})
            if st == 429 or st >= 500:  # o endereço colado ainda pode valer
                self._failed("entrar", st, NO_ANSWER)
            r = _inside(_json(body), "response", "success")
            refresh, access = (_code(_inside(r, "tokens", "bearer", c)) for c in ("refresh_token", "access_token"))
            if not refresh or not access:
                self._do_change({k: v for k, v in self._d.items() if k != "pedido"})
                self._failed("entrar", st, NOT_UNDERSTOOD if st == 200 and r else DID_NOT_ENTER)
            person = _inside(r, "extensions", "customer_info")
            name = _inside(person, "given_name") or _inside(person, "name")
            self._forget_views()
            self._turn += 1
            self._do_change({  # do que veio, só o que o app usa; o resto (as chaves do aparelho) não é guardado
                "serie": p["serie"], "pais": p["pais"], "site": COUNTRIES[p["pais"]][0], "conta": name if isinstance(name, str) else "",
                "refresh": refresh, "acesso": access, "vence": self._due_date(_inside(r, "tokens", "bearer")),
                "cookies": self._cookies_of({".amazon.com": _inside(r, "tokens", "website_cookies")}), "cookies_em": 0,
            }, i_need=True)
            self._error = ""
            self.log("Alexa: entrou na conta da Amazon.")
            for step in (self._find_site, self._client):
                try:
                    step()
                except AlexaError:
                    pass  # já está ligada: o que faltou é pedido de novo no primeiro uso, e o estado conta o erro
        return self.state()

    def _find_site(self):
        """O site da conta (amazon.com.br…), que pode não ser o do país escolhido."""
        st, _, body = self._do_send("GET", "https://alexa.amazon.com/api/welcome", None, self._headers("site", "alexa.amazon.com"))
        site = str(_inside(_json(body), "alexaHostName") or "").lower().removeprefix("alexa.")
        if st == 200 and site in DO_SITE and site != self._d["site"]:
            self._do_change({**self._d, "site": site})

    def leave(self):
        """Tira o app da conta e apaga a entrada. {"na_amazon": False}: o aparelho ficou na lista da Amazon, para a pessoa tirar lá."""
        with self._lock:
            in_amazon = False
            if self._d.get("refresh") and not self._d.get("negada"):
                with contextlib.suppress(AlexaError):
                    self._ready("alarme")
                    st, _, _ = self._do_send("POST", f"{ACCOUNT}/auth/deregister", {"requested_deregister_type": "deregister_device"},
                                            {"User-Agent": amazon_app.phone_agent(tables.amazon()), "Authorization": f"Bearer {self._d['acesso']}"})
                    in_amazon = st == 200
            self._d, self._error = {}, ""
            self._turn += 1
            self._forget_views()
            try:
                os.remove(self.file)
            except FileNotFoundError:
                pass  # já não havia nada guardado
            except OSError:
                self._do_change({}, i_need=True)
            self.log("Alexa: saiu da conta da Amazon.")
        return {"na_amazon": in_amazon}

    def state(self):
        """Para a tela, sem nenhum código da conta e sem falar com a Amazon."""
        d = self._d
        denied = bool(d.get("negada"))
        return {"ligada": bool(d.get("refresh")) and not denied, "conta": d.get("conta") or "", "pais": d.get("pais") or "",
                "site": d.get("site") or "", "entrando": bool(self._request()), "erro": ENTER_AGAIN if denied else self._error}

    # ---------- os códigos da conta
    def _due_date(self, r):
        try:
            return self.now() + max(0, int(r.get("expires_in") or 0))
        except (TypeError, ValueError, AttributeError):
            return self.now()  # sem o prazo, serve uma vez e troca

    @staticmethod
    def _cookies_of(by_site):
        """{site: {nome: valor}} de uma resposta da Amazon, só com o que cabe num cabeçalho."""
        exit_ = {}
        for site, item_list in by_site.items() if isinstance(by_site, dict) else ():
            for c in item_list if isinstance(item_list, list) else ():
                name, value = _code(_inside(c, "Name")), _inside(c, "Value")
                if name and isinstance(value, str) and HOST_RE.fullmatch(site.lower().lstrip(".")):
                    value = value.replace('"', "")
                    if COOKIE_RE.fullmatch(value):
                        exit_.setdefault("." + site.lower().lstrip("."), {})[name] = value
        return exit_

    def _request_code(self, url, kind, **more):
        app = tables.amazon()
        return self._do_send("POST", url, urllib.parse.urlencode({
            "app_name": "Amazon Alexa", "app_version": app["versao"], "di.sdk.version": app["mapa"], "source_token": self._d["refresh"],
            "package_name": "com.amazon.echo", "di.hw.version": "iPhone", "platform": "iOS", "requested_token_type": kind,
            "source_token_type": "refresh_token", "di.os.name": "iOS", "di.os.version": app["ios"], "current_version": app["mapa"],
            "previous_version": app["mapa"], **more}), {"User-Agent": amazon_app.phone_agent(app)})

    def _new_access(self):
        st, _, body = self._request_code(f"{ACCOUNT}/auth/token", "access_token")
        r = _json(body)
        access = _code(r.get("access_token"))
        if st == 200 and access:
            self._turn += 1
            self._do_change({**self._d, "acesso": access, "vence": self._due_date(r)})
            return
        if st in (400, 401) and r.get("error") in DEAD:
            self._do_change({**self._d, "negada": True})
            self._failed("renovar a entrada", st, ENTER_AGAIN, NeedsSignIn)
        self._failed("renovar a entrada", st, NO_ANSWER)

    def _new_cookies(self):
        site = self._d["site"]
        for url, domain in ((f"{ACCOUNT}/auth/token", f"www.{site}"), (f"https://www.{site}/ap/exchangetoken/cookies", f".{site}")):
            st, _, body = self._request_code(url, "auth_cookies", domain=domain)
            new_ones = self._cookies_of(_inside(_json(body), "response", "tokens", "cookies"))
            if st == 200 and new_ones.get(f".{site}"):
                self._turn += 1
                self._csrf = ""
                self._do_change({**self._d, "cookies": {**self._d.get("cookies", {}), **new_ones}, "cookies_em": self.now()})
                return
        self._new_access()  # diz se a entrada acabou (NeedsSignIn) ou se foi só isto que falhou
        self._failed("renovar os cookies", st, NO_ANSWER)

    def _ready(self, mode):
        """Deixa a conta pronta para o pedido e devolve a vez dos códigos. site: cookies; alarme: o acesso; lista: os dois."""
        with self._lock:
            if not self._d.get("refresh"):
                raise NeedsSignIn(DISABLED_ONE)
            if self._d.get("negada"):
                raise NeedsSignIn(ENTER_AGAIN)
            if mode != "site" and self._d.get("vence", 0) - SLACK <= self.now():
                self._new_access()
            if mode != "alarme" and not 0 <= self.now() - self._d.get("cookies_em", 0) < COOKIES_VALID:
                try:
                    self._new_cookies()
                except NeedsSignIn:
                    raise
                except AlexaError:
                    if not self._d.get("cookies", {}).get("." + self._d["site"]):
                        raise
                    self._do_change({**self._d, "cookies_em": self.now() - COOKIES_VALID + 3600})  # os de antes ainda servem: tenta em 1 hora
            return self._turn

    def _renew(self, occasion, mode):
        """Depois de um não: códigos novos, a não ser que outro pedido já os tenha trocado enquanto este esperava."""
        with self._lock:
            if self._turn != occasion or not self._d.get("refresh"):
                return
            if mode != "site":
                self._new_access()
            if mode != "alarme":
                self._new_cookies()

    # ---------- a rede
    def _do_send(self, method, url, body, header_map):
        """Um pedido, só para a Amazon e só por https: (o código, os cabeçalhos, o corpo)."""
        u = urllib.parse.urlsplit(url)
        if u.scheme != "https" or not HOST_RE.fullmatch(u.hostname or ""):
            raise AlexaError(NOT_UNDERSTOOD)
        hdr = dict(header_map)
        if body is not None:
            hdr["Content-Type"] = "application/x-www-form-urlencoded" if isinstance(body, str) else "application/json; charset=utf-8"
            body = (body if isinstance(body, str) else json.dumps(body)).encode()
        try:
            return self.open_(urllib.request.Request(url, data=body, headers=hdr, method=method), MAX)
        except Exception as e:  # noqa: BLE001  (o texto do erro pode trazer um cabeçalho: só o nome dele vai ao registro)
            self.log("Alexa: a Amazon não respondeu:", type(e).__name__)
            self._error = NO_ANSWER
        raise AlexaError(NO_ANSWER)

    def _headers(self, mode, host):
        d = self._d
        if not d.get("refresh"):  # saiu da conta no meio do pedido
            raise NeedsSignIn(DISABLED_ONE)
        if mode == "alarme":
            return {"User-Agent": amazon_app.phone_agent(tables.amazon()), "Accept": "application/json", "Authorization": d.get("acesso", "")}
        pairs = {}
        for domain, values in d.get("cookies", {}).items():
            if ("." + host).endswith(domain):
                pairs.update(values)
        hdr = {"User-Agent": amazon_app.browser_agent(tables.amazon()), "Accept": "application/json", "Accept-Language": COUNTRIES[d["pais"]][1]}
        if mode == "lista":
            store = DO_SITE[d["site"]]
            hdr.update({"User-Agent": amazon_app.phone_agent(tables.amazon()), "x-amz-access-token": d.get("acesso", ""), "x-amzn-as-metadata": json.dumps({
                "requestType": "ALEXA_APP", "applicationName": "AlexaApp", "localeInfo": {
                    "marketplaceId": store[1][3:], "localeId": store[1].replace("-", "_"), "marketplaceObfuscatedId": store[2]}})})
        elif self._csrf:
            pairs["csrf"] = hdr["csrf"] = self._csrf
        hdr["Cookie"] = "; ".join(f"{k}={v}" for k, v in pairs.items())
        return hdr

    def _view_csrf(self, header_map):
        """O código contra pedido falso vem num cookie da resposta e volta em quem muda alguma coisa."""
        for name, value in header_map:
            m = re.match(r'\s*csrf="?([^;"\s]+)', value) if name.lower() == "set-cookie" else None
            if m and _code(m.group(1)):
                self._csrf = m.group(1)

    def _api(self, name, method, url, body=None, mode="site", read=True, was_missing=DID_NOT_DO):
        """Um pedido da conta. Com um não da Amazon, renova e tenta mais uma vez, só uma. Devolve o objeto da resposta; com
        ler, uma resposta que não é a esperada é um erro."""
        host = urllib.parse.urlsplit(url).hostname
        for back in (0, 1):
            occasion = self._ready(mode)
            if mode == "site" and method != "GET" and not self._csrf:
                for full_path in ("/api/language", "/spa/index.html", "/api/devices-v2/device?cached=false"):
                    self._view_csrf(self._do_send("GET", f"https://{host}{full_path}", None, self._headers("site", host))[1])
                    if self._csrf:
                        break
            st, hdr, data = self._do_send(method, url, body, self._headers(mode, host))
            self._view_csrf(hdr)
            no = st in (401, 403) or 300 <= st < 400  # sem a entrada, o site manda para a página de entrar
            if not no or back:
                break
            self._renew(occasion, mode)
        if not 200 <= st < 300:
            self._failed(name, st, REFUSED if no else was_missing if st == 404 else CHANGED if st == 409 else NO_ANSWER if st >= 500
                         else MANY if st == 429 or b"hrottl" in data else DID_NOT_DO)
        r = _json(data) if len(data) <= MAX else {}
        if read and not r:
            self._failed(name, st, NOT_UNDERSTOOD)
        self._error = ""
        return r

    def _failed(self, name, st, text, class_name=AlexaError):
        self.log(f"Alexa: {name}: a Amazon respondeu {st}.")
        self._error = text
        raise class_name(text)

    def _from_alexa(self, full_path):
        self._ready("site")
        return f"https://alexa.{self._d.get('site')}{full_path}"

    def _client(self):
        """O número da conta na Alexa, que vai em cada fala."""
        if not self._d.get("cliente"):
            r = self._api("a conta", "GET", self._from_alexa("/api/users/me"))
            if not _code(r.get("id")):
                self._failed("a conta", 200, NOT_UNDERSTOOD)
            name = self._d.get("conta") or r.get("fullName")
            with self._lock:
                if self._d.get("refresh"):
                    self._do_change({**self._d, "cliente": r["id"], "conta": name if isinstance(name, str) else ""})
            return r["id"]
        return self._d["cliente"]

    def _language(self):
        return COUNTRIES.get(self._d.get("pais"), COUNTRIES["br"])[1]

    # ---------- as caixas
    def _speakers(self, is_valid=VALID_SPEAKERS):
        """{id: a caixa ou o grupo}; o modelo é o que a Amazon pede junto do número de série."""
        when, speakers = self._sights
        if speakers and 0 <= self.now() - when < is_valid:
            return speakers
        r = self._api("os aparelhos", "GET", self._from_alexa("/api/devices-v2/device?cached=false"))
        if not isinstance(r.get("devices"), list):
            self._failed("os aparelhos", 200, NOT_UNDERSTOOD)
        speakers, apps = {}, {tables.amazon()["aparelho"], *tables.amazon()["outros_aparelhos"]}  # os aplicativos da Alexa (iPhone, Android, PC) não são caixas
        for a in r["devices"]:
            series, model, family = (_inside(a, c) for c in ("serialNumber", "deviceType", "deviceFamily"))
            if not series or not isinstance(series, str) or not isinstance(model, str) or model in apps:
                continue
            if family != "WHA" and "MICROPHONE" not in (a.get("capabilities") or []):  # a lâmpada, a tomada…
                continue
            speakers[series] = {"id": series, "nome": str(a.get("accountName") or "Alexa"), "tipo": KINDS.get(str(family), "outro"),
                             "online": a.get("online") is not False, "grupos": [], "modelo": model,
                             "membros": [m for m in a.get("clusterMembers") or [] if isinstance(m, str)]}
        for g in speakers.values():
            g["membros"] = [m for m in g["membros"] if m in speakers and speakers[m]["tipo"] != "grupo"] if g["tipo"] == "grupo" else []
            for m in g["membros"]:
                speakers[m]["grupos"].append(g["id"])
        self._sights = (self.now(), speakers)
        return speakers

    def devices(self):
        """[{id, nome, tipo (caixa, tela, tv, tablet, grupo, outro), online, grupos: [id], membros: [id]}], na ordem do nome, os grupos no fim."""
        every_one = [{k: v for k, v in c.items() if k != "modelo"} for c in self._speakers(0).values()]
        return sorted(every_one, key=lambda c: (c["tipo"] == "grupo", c["nome"].casefold()))

    def _targets(self, ids):
        """(as caixas que vão receber, as que estão sem internet). Sem ids, todas as caixas e telas; um grupo vira as caixas dele."""
        ids = [ids] if isinstance(ids, str) else None if ids is None else list(ids)
        if ids == []:
            raise AlexaError(CHOICE)
        speakers = self._speakers()
        if ids and any(i not in speakers or not speakers[i]["online"] for i in ids):
            speakers = self._speakers(2)  # a de agora mesmo: ela pode ter voltado
        if ids is None:
            chosen_list = [c for c in speakers.values() if c["tipo"] in ("caixa", "tela")]
        elif any(i not in speakers for i in ids):
            raise AlexaError(GONE)
        else:
            series_list = [m for i in ids for m in (speakers[i]["membros"] if speakers[i]["tipo"] == "grupo" else [i])]
            chosen_list = [speakers[m] for m in dict.fromkeys(series_list)]
        gap, outside = [c for c in chosen_list if c["online"]], [c for c in chosen_list if not c["online"]]
        if not gap:
            raise AlexaError(f"«{outside[0]['nome']}» está sem internet. Confira a tomada e o Wi-Fi." if len(outside) == 1 and ids else NONE_OF_THEM)
        return gap, outside

    # ---------- falar, anunciar e tocar
    def _play_on(self, nos):
        seq = {"@type": MODEL + "Sequence", "startNode": {"@type": MODEL + "SerialNode", "nodesToExecute": nos}}
        self._api("falar", "POST", self._from_alexa("/api/behaviors/preview"),
                  {"behaviorId": "PREVIEW", "sequenceJson": json.dumps(seq), "status": "ENABLED"}, read=False)

    @staticmethod
    def _no(kind, workload):
        return {"@type": MODEL + "OpaquePayloadOperationNode", "type": kind, "operationPayload": workload}

    def _speeches(self, texts, ids):
        """Cada texto é uma fala, uma depois da outra; em várias caixas, todas ao mesmo tempo."""
        gap, outside = self._targets(ids)
        client, nos = self._client(), []
        for t in texts:
            merged_list = [self._no("Alexa.Speak", {
                "deviceType": c["modelo"], "deviceSerialNumber": c["id"], "locale": self._language(), "customerId": client, "textToSpeak": t,
                "target": {"customerId": client, "devices": [{"deviceSerialNumber": c["id"], "deviceTypeId": c["modelo"]}]},
                "skillId": "amzn1.ask.1p.saysomething"}) for c in gap]
            nos.append(merged_list[0] if len(merged_list) == 1 else {"@type": MODEL + "ParallelNode", "nodesToExecute": merged_list})
        self._play_on(nos)
        return {"para": [c["id"] for c in gap], "fora": [c["id"] for c in outside]}

    @staticmethod
    def _speech(text):
        t = _cleaned(text)
        if not t:
            raise AlexaError(NO_TEXT)
        if len(t) > tables.service_limit("alexa", "letras"):
            raise AlexaError(LONG_SPEECH)
        return t

    def speak(self, text, ids=None):
        """A Alexa fala o texto, sem aviso antes. Devolve {"para": [id], "fora": [id das que estão sem internet]}."""
        return self._speeches(_parts(self._speech(text)), ids)

    def announce(self, text, ids=None):
        """O anúncio: o som de aviso, a fala e o texto na tela das Echo Show. Só toca com as Comunicações da caixa ligadas."""
        t = self._speech(text)
        gap, outside = self._targets(ids)
        client = self._client()
        self._play_on([self._no("AlexaAnnouncement", {
            "customerId": client, "expireAfter": "PT5S", "skillId": "amzn1.ask.1p.routines.messaging",
            "content": [{"locale": self._language(), "display": {"title": APP, "body": t}, "speak": {"type": "text", "value": t}}],
            "target": {"customerId": client, "devices": [{"deviceSerialNumber": c["id"], "deviceTypeId": c["modelo"]} for c in gap]}})])
        return {"para": [c["id"] for c in gap], "fora": [c["id"] for c in outside]}

    def play(self, mp3_url, ids=None):
        """Toca um MP3 da internet nas caixas. O formato que a Alexa aceita está no README; ela não conta ao app quando não consegue tocar."""
        speech = f"<audio src='{html.escape(_of_audio(mp3_url))}' />"
        if len(speech) > tables.service_limit("alexa", "letras_por_fala"):
            raise AlexaError(LONG_AUDIO)
        return self._speeches([speech], ids)

    # ---------- as listas
    def _list_api(self, name, method, full_path, body=None, was_missing=NO_LIST, read=True):
        self._ready("lista")
        return self._api(name, method, f"https://www.{self._d.get('site')}/alexashoppinglists/api/v2/lists{full_path}", body, "lista", read, was_missing)

    def _list_id(self, item_list):
        """O id no endereço: «compras» e «tarefas» servem no lugar do id."""
        if item_list in ("compras", "tarefas"):
            if item_list not in self._of_lists:
                self.all_lists()
            item_list = self._of_lists.get(item_list)
        if not item_list:
            raise AlexaError(NO_LIST)
        return urllib.parse.quote(str(item_list), safe="")

    def all_lists(self):
        """[{id, nome, tipo (compras, tarefas, outra), abertos (quantos por fazer, ou None)}]."""
        body = {"listAttributesToAggregate": [{"type": "totalActiveItemsCount"}], "listOwnershipType": None}
        r = self._list_api("as listas", "POST", "/fetch", body)
        if not isinstance(r.get("listInfoList"), list):
            self._failed("as listas", 200, NOT_UNDERSTOOD)
        exit_ = []
        for x in r["listInfoList"]:
            i, open_items = _inside(x, "listId"), _inside(x, "aggregatedAttributes", "totalActiveItemsCount")
            if not i or not isinstance(i, str) or x.get("listStatus") == "ARCHIVED":
                continue
            kind, name = ALL_LISTS.get(x.get("listType"), ("outra", "Lista"))
            exit_.append({"id": i, "nome": str(x.get("listName") or name), "tipo": kind, "abertos": int(open_items) if str(open_items).isdigit() else None})
        self._of_lists = {x["tipo"]: x["id"] for x in reversed(exit_)}
        return exit_

    @staticmethod
    def _item(x):
        if not isinstance(x, dict) or not isinstance(x.get("itemId"), str):
            return None
        return {"id": x["itemId"], "texto": str(x.get("itemName") or ""), "feito": x.get("itemStatus") == "COMPLETE", "versao": x.get("version")}

    def items(self, item_list):
        """[{id, texto, feito, versao}] da lista (o id dela, «compras» ou «tarefas»)."""
        full_path, exit_, nxt, sights = f"/{self._list_id(item_list)}/items/fetch?limit=100", [], None, set()
        for _ in range(MAX_PAGES):
            body = {"itemAttributesToProject": ["quantity", "note"], **({"nextToken": nxt} if nxt else {})}
            r = self._list_api("a lista", "POST", full_path, body)
            if not isinstance(r.get("itemInfoList", []), list):
                self._failed("a lista", 200, NOT_UNDERSTOOD)
            exit_ += [i for i in map(self._item, r.get("itemInfoList", [])) if i]
            nxt = r.get("nextToken")
            if not isinstance(nxt, str) or not nxt or nxt in sights:
                break
            sights.add(nxt)
        return exit_

    @staticmethod
    def _item_text(text):
        t = re.sub(r"[\s\x00-\x1f\x7f]+", " ", str(text or "")).strip()
        if not t or len(t) > tables.service_limit("alexa", "letras_do_item"):
            raise AlexaError(LONG_ITEM if t else EMPTY_ITEM)
        return t

    def by(self, item_list, text):
        """Põe um item. Devolve o item posto (None se a Amazon não disser qual foi)."""
        body = {"items": [{"itemType": "KEYWORD", "itemName": self._item_text(text)}]}
        r = self._list_api("pôr na lista", "POST", f"/{self._list_id(item_list)}/items", body, read=False)
        gas_stations = [i for i in map(self._item, r["itemInfoList"] if isinstance(r.get("itemInfoList"), list) else []) if i]
        if r.get("failures") and not gas_stations:
            self._failed("pôr na lista", 200, DID_NOT_DO)
        return gas_stations[0] if gas_stations else None  # sem o item na resposta ele pode ter entrado: um erro faria a pessoa pôr de novo

    def _change_item(self, name, method, item_list, item, changes=None):
        """A Amazon só muda um item junto da versão dele: a de agora é lida na hora."""
        current = next((i for i in self.items(item_list) if i["id"] == item), None)
        if not current or current["versao"] is None:
            raise AlexaError(NO_ITEM)
        body = {"itemAttributesToUpdate": changes, "itemAttributesToRemove": []} if changes else None
        where = f"/{self._list_id(item_list)}/items/{urllib.parse.quote(item, safe='')}?version={urllib.parse.quote(str(current['versao']))}"
        self._list_api(name, method, where, body, NO_ITEM, read=False)

    def mark(self, item_list, item, done=True):
        self._change_item("marcar o item", "PUT", item_list, item, [{"type": "itemStatus", "value": "COMPLETE" if done else "ACTIVE"}])

    def rename(self, item_list, item, text):
        self._change_item("mudar o item", "PUT", item_list, item, [{"type": "itemName", "value": self._item_text(text)}])

    def delete(self, item_list, item):
        self._change_item("apagar o item", "DELETE", item_list, item)

    # ---------- alarmes, lembretes e timers
    def _notifications(self):
        r = self._api("os alarmes", "GET", self._from_alexa("/api/notifications"))
        if not isinstance(r.get("notifications"), list):
            self._failed("os alarmes", 200, NOT_UNDERSTOOD)
        return [n for n in r["notifications"] if isinstance(n, dict) and n.get("type") in NOTICES and n.get("id")]

    def notices(self):
        """[{id, tipo (alarme, lembrete, timer), nome, aparelho (id), quando, hora, repete, ligado, restam}], os ligados primeiro. quando: a
        próxima vez ("2026-12-28T07:00:00"), ou None se já passou ou não dá para saber; repete: [] uma vez só, [0…6] de segunda a
        domingo, None uma repetição que o app não sabe ler; restam: os segundos de um timer parado."""
        now = datetime.datetime.fromtimestamp(self.now())
        exit_ = [self._notice(n, now) for n in self._notifications()]
        return sorted(exit_, key=lambda a: (not a["ligado"], a["quando"] or "9"))

    @staticmethod
    def _notice(n, now):
        kind, days, when, hour = NOTICES[n["type"]], _days(n), None, None
        brand = n.get("triggerTime") if kind == "timer" else n.get("alarmTime") if kind == "lembrete" else None
        with contextlib.suppress(TypeError, ValueError, OverflowError, OSError):
            if kind != "timer" and n.get("originalTime"):
                hour = datetime.time.fromisoformat(n["originalTime"][:8])
                src = datetime.date.fromisoformat(n["originalDate"][:10]) if n.get("originalDate") else now.date()
                when = _next(days, hour, src, now) if days else datetime.datetime.combine(src, hour) if days == [] else None
            if brand:
                when = datetime.datetime.fromtimestamp(brand / 1000)
        when = when.replace(microsecond=0) if when and when > now else None
        hour = hour or (when.time() if when else None)
        remains = n.get("remainingTime")
        name = n.get({"alarme": "alarmLabel", "lembrete": "reminderLabel", "timer": "timerLabel"}[kind])
        return {"id": str(n["id"]), "tipo": kind, "nome": str(name or ""), "aparelho": str(n.get("deviceSerialNumber") or ""),
                "quando": when.isoformat() if when else None, "hora": hour.strftime("%H:%M") if hour else None, "repete": days,
                "ligado": n.get("status") == "ON",
                "restam": int(remains // 1000) if n.get("status") == "PAUSED" and isinstance(remains, (int, float)) else None}

    def _alarm_site(self):
        if not self._d.get("alarmes"):
            try:
                url = str(self._api("os endereços", "GET", self._from_alexa("/api/endpoints")).get("alexaApiUrl") or "").rstrip("/")
            except NeedsSignIn:
                raise
            except AlexaError:
                url = ""
            u = urllib.parse.urlsplit(url)
            if u.scheme != "https" or not HOST_RE.fullmatch(u.hostname or "") or u.path:
                return f"https://{DO_SITE.get(self._d.get('site'), COUNTRIES['br'])[3]}-api-alexa.amazon.com"
            with self._lock:
                if self._d.get("refresh"):
                    self._do_change({**self._d, "alarmes": f"https://{u.hostname}"})
            return f"https://{u.hostname}"
        return self._d["alarmes"]

    def create_alarm(self, device, when, repeats=()):
        """Um alarme numa caixa. quando: um datetime ou "2026-12-28T07:00", na hora da casa; repete: os dias, 0 (segunda) a 6 (domingo)."""
        try:
            q = when if isinstance(when, datetime.datetime) else datetime.datetime.fromisoformat(str(when))
            q = (q.astimezone().replace(tzinfo=None) if q.tzinfo else q).replace(microsecond=0)
            days = sorted({int(d) for d in repeats or ()})
            if any(not 0 <= d <= 6 for d in days):
                raise ValueError
        except (TypeError, ValueError):
            raise AlexaError(BAD_HOUR) from None
        now = datetime.datetime.fromtimestamp(self.now())
        q = _next(days, q.time(), q.date(), now) if days else q
        if q <= now:
            raise AlexaError(ALREADY_PASSED)
        c = self._speakers().get(device)
        if not c or c["tipo"] == "grupo":
            raise AlexaError(ONE_ONLY if c else GONE)
        occasion = {"scheduledTime": q.isoformat()}
        if days:
            week = {"freq": "WEEKLY", "byDay": [DAYS[d] for d in days]}
            occasion["recurrence"] = {**({"freq": "DAILY"} if len(days) == 7 else week), "interval": 1}
        self._api("criar o alarme", "POST", self._alarm_site() + "/v1/alerts/alarms",
                  {"trigger": occasion, "extensions": [], "endpointId": f"{c['id']}@{c['modelo']}"}, "alarme", read=False)

    def delete_notice(self, notice):
        """Apaga um alarme, um lembrete ou um timer (o id que veio em avisos). A Amazon pede o aviso inteiro de volta."""
        n = next((n for n in self._notifications() if str(n["id"]) == notice), None)
        if not n:
            raise AlexaError(NO_NOTICE)
        where = self._from_alexa("/api/notifications/" + urllib.parse.quote(str(n["id"]), safe=""))
        self._api("apagar o alarme", "DELETE", where, n, was_missing=NO_NOTICE, read=False)
