"""A conta da Microsoft da casa, para a agenda do Outlook no site próprio (agendas.py). Só biblioteca padrão.

O login é o do código: o CorrerIA pede um código à Microsoft, a pessoa o cola na página dela, escolhe a conta e aceita, e daqui se pergunta de tempos
em tempos se já entrou. https://learn.microsoft.com/entra/identity-platform/v2-oauth2-device-code O aplicativo é um registro do próprio dono no
Microsoft Entra, sem chave secreta (cliente público): só o ID dele fica aqui. Quem o registrou só para contas pessoais precisa do endereço
/consumers; os outros usam o /common.

A permissão é uma só, a de ler e mudar os compromissos (Calendars.ReadWrite), com a de renovar o acesso (offline_access) e as que dizem quem entrou
(openid e email; na tela, só o começo). O acesso duradouro vale 90 dias sem uso, e cada renovação traz outro no lugar.

Tudo fica em /data/microsoft.json (600), fora do Exportar e do backup do app. O código do login só fica na memória. Um login que venceu (vencido) não
tenta mais nada até a pessoa entrar de novo. Os erros saem como ErroGoogle, com a frase para a pessoa: os mesmos campos."""
import hashlib
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from integrations import notebook
from integrations.google_conta import SEM_RESPOSTA, ErroGoogle, _miolo, mascarar

LOGIN = "https://login.microsoftonline.com"
GRAPH = "https://graph.microsoft.com/v1.0"
AGENDA = "Calendars.ReadWrite"
ESCOPO = f"offline_access openid email https://graph.microsoft.com/{AGENDA}"
PAGINA = "https://www.microsoft.com/link"
VENCEU = "O login do Outlook venceu. Entre com o Outlook de novo."
FALTOU = "Faltou permitir a agenda. Entre com o Outlook de novo e toque em Aceitar."
FORA_DO_AR = "A Microsoft não respondeu agora. Tente de novo."
PUBLICO = "No registro do aplicativo, em Autenticação, ligue Permitir fluxos de clientes públicos e tente de novo."
NAO_ACHOU = "A Microsoft não achou este aplicativo. Confira o ID e se o registro aceita as contas pessoais."
NAO_E_ID = "Esse não é o ID do aplicativo: ele tem 36 letras e números, com traços."


def _frase(d):
    """O que dizer de uma recusa. Os números podem mudar (a documentação avisa): o que não se conhece vira a frase geral."""
    texto = str(d.get("error_description") or "")
    if "AADSTS7000218" in texto:
        return PUBLICO
    if "AADSTS700016" in texto or d.get("error") == "unauthorized_client":
        return NAO_ACHOU
    if "AADSTS50194" in texto or "AADSTS650059" in texto:
        return "O registro só aceita as contas da organização dele. Nos tipos de conta, escolha a opção com as contas pessoais."
    return "A Microsoft recusou o login. Confira o registro do aplicativo e tente de novo."


class Conta:
    def __init__(self, arquivo, log=print, abrir=None, agora=time.time, dormir=time.sleep, login=LOGIN):
        self.arquivo, self.log, self.login = arquivo, log, login
        self.abrir = abrir or urllib.request.urlopen
        self.agora, self.dormir = agora, dormir
        self.trava = threading.RLock()
        self.pedido, self.erro = None, ""  # o código à espera da pessoa, e o que deu errado no último

    # ---- o arquivo (só no /data, 600)
    def ler(self):
        try:
            with open(self.arquivo, encoding="utf-8") as f:
                d = json.load(f)
            return d if isinstance(d, dict) else {}
        except (OSError, ValueError):
            return {}

    def gravar(self, d):
        notebook.gravar_so_dono(self.arquivo, json.dumps(d, ensure_ascii=False))

    def conectado(self):
        d = self.ler()
        return bool(d.get("refresh_token") and not d.get("vencido"))

    def permite(self, escopo):
        return self.conectado() and escopo in (self.ler().get("escopos") or [])

    def quem(self):
        """De quem é a conta: um código que só muda quando a conta muda."""
        d = self.ler()
        s = str(d.get("sub") or d.get("email") or "")
        return hashlib.sha256(s.encode()).hexdigest()[:16] if s else ""

    def publico(self):
        """O que a tela vê: o fim do ID, o começo do e-mail e o código que a pessoa cola na página da Microsoft."""
        d, p = self.ler(), self.pedido
        return {"cliente": notebook.fim(d.get("client_id")), "conectado": self.conectado(), "vencido": str(d.get("vencido") or ""), "email": mascarar(d.get("email")),
                "codigo": p["codigo"] if p else "", "pagina": p["pagina"] if p else "", "erro": self.erro}

    # ---- o login
    def salvar_cliente(self, client_id):
        cid = str(client_id or "").strip().lower()
        if not cid:
            raise ErroGoogle("Cole o ID do aplicativo.")
        if not re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", cid):
            raise ErroGoogle(NAO_E_ID)
        with self.trava:
            self.pedido, self.erro = None, ""
            if self.ler().get("client_id") != cid:  # outro aplicativo: o login de antes não vale
                self.gravar({"client_id": cid})

    def _falar(self, onde, caminho, campos):
        """(se deu certo, a resposta)."""
        req = urllib.request.Request(f"{self.login}/{onde}/oauth2/v2.0/{caminho}", data=urllib.parse.urlencode(campos).encode(), method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
        try:
            with self.abrir(req, timeout=20) as r:
                d = json.loads(r.read() or b"{}")
            return True, d if isinstance(d, dict) else {}
        except urllib.error.HTTPError as e:
            try:
                d = json.loads(e.read() or b"{}")
            except SEM_RESPOSTA:
                d = {}
            finally:
                e.close()
            if e.code == 429 or e.code >= 500:
                raise ErroGoogle(FORA_DO_AR, depois=True, codigo=e.code) from e
            d = d if isinstance(d, dict) else {}
            if d.get("error") != "authorization_pending":
                self.log(f"Conta do Outlook: {e.code} {str(d.get('error') or '')[:40]} {' '.join(re.findall(r'AADSTS[0-9]+', str(d.get('error_description') or ''))[:1])}".rstrip())
            return False, d
        except SEM_RESPOSTA as e:
            raise ErroGoogle("Não consegui falar com a Microsoft agora.", depois=True) from e

    def pedir_codigo(self):
        """Um código novo, que vale 15 minutos. Devolve o pedido, para o esperar."""
        cid = self.ler().get("client_id")
        if not cid:
            raise ErroGoogle("Primeiro o ID do aplicativo.")
        recusa = None
        for onde in ("common", "consumers"):  # o registro só para contas pessoais recusa o /common
            certo, r = self._falar(onde, "devicecode", {"client_id": cid, "scope": ESCOPO})
            if certo and r.get("device_code") and r.get("user_code"):
                break
            recusa = recusa or r
        else:
            raise ErroGoogle(_frase(recusa))
        u = urllib.parse.urlparse(str(r.get("verification_uri") or ""))
        pagina = u.geturl() if u.scheme == "https" and re.search(r"(^|\.)microsoft(online)?\.com$", u.hostname or "") else PAGINA
        p = {"onde": onde, "cliente": cid, "segredo": str(r["device_code"]), "codigo": str(r["user_code"]), "pagina": pagina, "ate": self.agora() + int(r.get("expires_in") or 900),
             "cada": max(1, int(r.get("interval") or 5))}
        with self.trava:
            self.pedido, self.erro = p, ""
        return p

    def cancelar(self):
        with self.trava:
            self.pedido, self.erro = None, ""

    def _acaba(self, p, erro=""):
        with self.trava:
            if self.pedido is p:
                self.pedido, self.erro = None, erro

    def esperar(self, p, entrou=lambda: None):
        """Pergunta de tempos em tempos se a pessoa já entrou. Acaba quando entra, quando o código vence ou quando ela pede outro."""
        while self.pedido is p:
            self.dormir(p["cada"])
            if self.pedido is p and self.conferir(p):
                entrou()

    def conferir(self, p):
        """Uma pergunta: True quando a pessoa entrou."""
        if self.agora() >= p["ate"]:
            return self._acaba(p, "O código venceu. Toque em Entrar com o Outlook de novo.")
        try:
            certo, r = self._falar(p["onde"], "token", {"grant_type": "urn:ietf:params:oauth:grant-type:device_code", "client_id": p["cliente"], "device_code": p["segredo"]})
        except ErroGoogle:  # a rede ou a Microsoft fora do ar por um instante: o código continua valendo
            return False
        if not certo:
            erro = r.get("error")
            if erro == "slow_down":
                p["cada"] += 5
            if erro not in ("authorization_pending", "slow_down"):
                self._acaba(p, {"authorization_declined": "A permissão não foi dada. Entre com o Outlook de novo e toque em Aceitar.", "access_denied": FALTOU,
                                "expired_token": "O código venceu. Toque em Entrar com o Outlook de novo."}.get(erro) or _frase(r))
            return False
        deu = [x.rsplit("/", 1)[-1] for x in str(r.get("scope") or "").split()]
        if AGENDA not in deu or not r.get("refresh_token"):
            return self._acaba(p, FALTOU)
        quem = _miolo(r.get("id_token"))
        with self.trava:
            if self.pedido is not p:  # cancelou, saiu ou trocou o ID no meio
                return False
            self.gravar({"client_id": p["cliente"], "onde": p["onde"], "refresh_token": r["refresh_token"], "access_token": r.get("access_token") or "", "escopos": sorted(deu),
                         "expira": self.agora() + int(r.get("expires_in") or 3600) - 60, "email": str(quem.get("email") or ""), "sub": str(quem.get("sub") or "")})
            self.pedido, self.erro = None, ""
        return True

    def sair(self):
        """Esquece o login e quem entrou. O ID do aplicativo fica, para entrar de novo."""
        with self.trava:
            self.pedido, self.erro = None, ""
            d = self.ler()
            self.gravar({"client_id": d["client_id"]} if d.get("client_id") else {})

    def esquecer(self):
        """Tudo, com o ID do aplicativo (o Começar do zero)."""
        with self.trava:
            self.pedido, self.erro = None, ""
            try:
                os.remove(self.arquivo)
            except OSError:
                pass

    def _venceu(self, texto=VENCEU):
        with self.trava:
            d = self.ler()
            for k in ("refresh_token", "access_token", "expira"):
                d.pop(k, None)
            d["vencido"] = texto
            self.gravar(d)
        self.log("Conta do Outlook: o login não vale mais; nada é lido nem gravado até entrar de novo.")
        return ErroGoogle(texto, login=True, codigo=401)

    def acesso(self, novo=False):
        """O acesso de agora (vale cerca de uma hora). novo: renova mesmo que pareça valer."""
        with self.trava:
            d = self.ler()
            if d.get("vencido"):
                raise ErroGoogle(d["vencido"], login=True, codigo=401)
            if not d.get("refresh_token"):
                raise ErroGoogle("Entre com o Outlook em Mais › Configurações › Integrações › Conta do Outlook.", login=True)
            if not novo and d.get("access_token") and float(d.get("expira") or 0) > self.agora():
                return d["access_token"]
            certo, r = self._falar(d.get("onde") or "common", "token", {"grant_type": "refresh_token", "client_id": d["client_id"], "refresh_token": d["refresh_token"], "scope": ESCOPO})
            if not certo:
                raise self._venceu(VENCEU if r.get("error") in ("invalid_grant", "interaction_required") else _frase(r))
            d.update(access_token=r.get("access_token") or "", expira=self.agora() + int(r.get("expires_in") or 3600) - 60, refresh_token=r.get("refresh_token") or d["refresh_token"])
            self.gravar(d)
            return d["access_token"]

    def acesso_ate(self, novo=False):
        """(o acesso, até quando vale, em segundos), para a ponte do site. Com menos de 5 minutos, outro."""
        with self.trava:
            acesso = self.acesso(novo or float(self.ler().get("expira") or 0) < self.agora() + 300)
            return acesso, float(self.ler().get("expira") or 0)

    def pedir(self, url):
        """Uma leitura no Microsoft Graph com o acesso da conta. O 401 renova o acesso uma vez."""
        for novo in (False, True):
            req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.acesso(novo)}"})
            try:
                with self.abrir(req, timeout=30) as r:
                    v = json.loads(r.read() or b"{}")
                return v if isinstance(v, dict) else {}
            except urllib.error.HTTPError as e:
                e.close()
                if e.code == 401 and not novo:
                    continue
                self.log(f"Conta do Outlook: o Graph voltou {e.code}")
                if e.code == 401:
                    raise self._venceu() from e
                if e.code == 429 or e.code >= 500:
                    raise ErroGoogle(FORA_DO_AR, depois=True, codigo=e.code) from e
                raise ErroGoogle("O Outlook não deixou ver as agendas. Toque em Atualizar agora para tentar de novo.", codigo=e.code) from e
            except SEM_RESPOSTA as e:
                raise ErroGoogle("Não consegui falar com a Microsoft agora.", depois=True) from e
        return None
