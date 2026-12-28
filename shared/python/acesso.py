"""Quem abre este app.

Vir pelo Home Assistant não basta: cada pedido da tela traz quem é a pessoa (X-Remote-User-Id), e o app confere se ela pode. Quem administra entra
sempre. O que foi escolhido fica em /data/acesso.json, fora do backup: os logins são desta casa. Os outros apps leem em share/<app>/acesso.json quem
pode (só o começo do sha256 de cada login), para não mostrar um caminho que a pessoa não abre."""
import hashlib
import html
import json
import os
import re
import threading
import time

SO = "Só quem administra escolhe quem abre o app."
NAO_SEI = "Não consegui conferir quem administra. Espere um pouco e tente de novo."
NAO_PODE = "Este app não está liberado para você."
INGRESS = "172.30.32.2"
DE_NOVO = 20  # a lista de logins é lida de novo depois disto (s), para quem foi recusado e para a tela da escolha
NOVATO = 1  # e depois disto (s), para um login que a lista não tem: quem acabou de ser cadastrado entra logo


class ErroAcesso(Exception):
    def __init__(self, status, frase):
        super().__init__(frase)
        self.status, self.frase = status, frase


def marca(login):
    return hashlib.sha256(str(login).encode()).hexdigest()[:16]


def abre(share, app, login):
    """A pessoa abre o outro app? share: a pasta share. Um app de antes não diz (sem o arquivo): sim."""
    try:
        with open(os.path.join(share, app, "acesso.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return True
    if not isinstance(d, dict) or d.get("todos") is not False or not isinstance(d.get("quem"), list):
        return True
    return bool(login) and marca(login) in d["quem"]


def pagina(nome, frase=NAO_PODE):
    """A tela de quem não pode: só o nome do app e a frase, nenhum dado."""
    ajuda = "Peça a quem administra para liberar, nas Opções do app." if frase == NAO_PODE else ""
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark"><title>{html.escape(nome)}</title><style>
body {{ margin: 0; min-height: 100vh; display: grid; place-items: center; font: 400 16px/1.45 system-ui, sans-serif; background: #fff; color: #1c1c1e; }}
main {{ max-width: 360px; padding: 24px; text-align: center; }} h1 {{ margin: 0 0 12px; font-size: 23px; }} p {{ margin: 0 0 8px; }}
@media (prefers-color-scheme: dark) {{ body {{ background: #111; color: #f2f2f2; }} }}
</style></head><body><main><h1>{html.escape(nome)}</h1><p>{html.escape(frase)}</p><p>{html.escape(ajuda)}</p></main></body></html>"""


class Acesso:
    """todos: como o app nasce (True, qualquer login da casa; False, só quem administra). ws(comando): o WebSocket do Home Assistant,
    que devolve o resultado ou levanta um erro. dev: a prévia e os testes, em que não há login."""

    def __init__(self, dados, share, app, ws, todos=True, dev=False, maquina=None):
        self.arq, self.share, self.pasta, self.ws, self.dev = os.path.join(dados, "acesso.json"), share, os.path.join(share, app), ws, dev
        self.slug = (maquina or os.environ.get("HOSTNAME") or "").replace("-", "_")
        self.trava = threading.RLock()
        self._lista, self._em, self._conferiu = None, 0.0, 0.0
        try:
            with open(self.arq, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = None
        d = d if isinstance(d, dict) else {}
        self.mexido = isinstance(d.get("todos"), bool)  # alguém já escolheu
        self.todos = d["todos"] if self.mexido else bool(todos or dev)
        self.quem = [str(x) for x in d["quem"]] if isinstance(d.get("quem"), list) else []
        self.admins = [str(x) for x in d["admins"]] if isinstance(d.get("admins"), list) else []  # os últimos vistos, para o Home Assistant fora do ar

    # -- os logins da casa
    def logins(self, vale=None):
        """[{id, nome, admin}] dos logins ativos, com o nome da pessoa; None sem a resposta do Home Assistant. vale: a idade máxima da
        lista guardada (s); sem ele, qualquer uma (o conferir lê de novo de tempos em tempos)."""
        with self.trava:
            if self._lista is not None and (vale is None or time.monotonic() - self._em < vale):
                return self._lista
        try:
            us = self.ws({"type": "config/auth/list"})
        except Exception:
            us = None
        if not isinstance(us, list):
            return None
        try:
            ps = self.ws({"type": "person/list"})
            nomes = {p.get("user_id"): p.get("name") for k in ("storage", "config") for p in (ps.get(k) or []) if p.get("user_id") and p.get("name")}
        except Exception:
            nomes = {}
        lista = [{"id": str(u["id"]), "nome": str(nomes.get(u["id"]) or u.get("name") or u.get("username") or "Sem nome")[:60],
                  "admin": bool(u.get("is_owner") or "system-admin" in (u.get("group_ids") or []))}
                 for u in us if isinstance(u, dict) and u.get("id") and u.get("is_active") is not False and not u.get("system_generated")]
        lista.sort(key=lambda u: u["nome"].casefold())
        with self.trava:
            self._lista, self._em = lista, time.monotonic()
            admins = sorted(u["id"] for u in lista if u["admin"])
            if admins != self.admins:
                self.admins = admins
                if not self.todos:
                    self._gravar()
        return lista

    def administra(self, login):
        """True, False ou, sem a resposta do Home Assistant, None."""
        if not login:
            return self.dev
        lista = self.logins()
        if lista is None:
            return True if login in self.admins else None
        return any(u["id"] == login and u["admin"] for u in lista)

    def pode(self, login):
        """A pessoa abre o app? True, False ou, sem dar para saber, None."""
        if self.todos:
            return True
        login = str(login or "")
        if login and login in self.quem:
            return True
        sim = self.administra(login)
        if sim is False and login:  # passou a administrar agora há pouco, ou acabou de ser cadastrado?
            self.logins(vale=DE_NOVO if any(u["id"] == login for u in self.logins() or []) else NOVATO)
            sim = self.administra(login)
        return sim

    def barra(self, headers, ip):
        """Um pedido da tela: None (entra) ou (status, frase). O próprio aparelho, sem passar pelo Ingress, não tem login."""
        login = str(headers.get("X-Remote-User-Id") or "")
        if not login and str(ip).replace("::ffff:", "") != INGRESS:
            return None
        sim = self.pode(login)
        return None if sim else (503, NAO_SEI) if sim is None else (403, NAO_PODE)

    # -- a escolha
    def estado(self, login):
        """O que a tela mostra a quem administra; aos outros, só que não administram."""
        lista = self.logins(vale=DE_NOVO)
        sim = self.administra(str(login or ""))
        if sim is None:
            raise ErroAcesso(503, NAO_SEI)
        if not sim:
            return {"administra": False}
        if lista is None and not self.dev:
            raise ErroAcesso(503, NAO_SEI)
        return {"administra": True, "todos": self.todos, "logins": [{**u, "pode": u["admin"] or u["id"] in self.quem} for u in lista or []]}

    def mudar(self, login, corpo):
        """{todos: true|false, quem: [ids]}. Só quem administra."""
        antes = self.estado(login)
        if not antes["administra"]:
            raise ErroAcesso(403, SO)
        corpo = corpo if isinstance(corpo, dict) else {}
        todos, quem = corpo.get("todos", self.todos), corpo.get("quem", self.quem)
        tem = {u["id"] for u in antes["logins"]}
        if not isinstance(todos, bool) or not isinstance(quem, list) or not all(isinstance(x, str) for x in quem) or not set(quem) <= tem | set(self.quem):
            raise ErroAcesso(400, "Escolha entre os logins da casa.")
        with self.trava:
            self.todos, self.quem, self.mexido = todos, [x for x in dict.fromkeys(quem) if x in tem], True
            self._gravar()
        self.painel()
        return self.estado(login)

    def _gravar(self):
        novo = {"quem": self.quem, "admins": self.admins, **({"todos": self.todos} if self.mexido else {})}
        with open(self.arq + ".novo", "w", encoding="utf-8") as f:
            json.dump(novo, f)
        os.replace(self.arq + ".novo", self.arq)
        self.publicar()

    def publicar(self):
        """share/<app>/acesso.json, para os outros apps. Sem a pasta share, nada."""
        novo = {"versao": 1, "todos": self.todos, "quem": [] if self.todos else sorted({marca(x) for x in self.quem + self.admins})}
        arq = os.path.join(self.pasta, "acesso.json")
        try:
            try:
                with open(arq, encoding="utf-8") as f:
                    if json.load(f) == novo:
                        return
            except (OSError, ValueError):
                pass
            os.makedirs(self.pasta, exist_ok=True)
            with open(arq + ".novo", "w", encoding="utf-8") as f:
                json.dump(novo, f)
            os.replace(arq + ".novo", arq)
        except OSError:
            pass

    def painel(self):
        """O nome do app no menu do Home Assistant: só para quem administra quando ninguém mais abre. Se ninguém mexeu num app de todos,
        fica como está no Home Assistant."""
        if self.dev or not re.fullmatch(r"[a-z0-9]+_[a-z0-9_]+", self.slug) or (self.todos and not self.mexido):
            return
        so_admin = not self.todos and not set(self.quem) - set(self.admins)
        try:
            p = (self.ws({"type": "get_panels"}) or {}).get(self.slug)
            if isinstance(p, dict) and bool(p.get("require_admin")) != so_admin:
                self.ws({"type": "frontend/update_panel", "url_path": self.slug, "require_admin": True if so_admin else None})
        except Exception:  # um Home Assistant de antes não esconde o nome; o app confere quem abre do mesmo jeito
            pass

    def conferir(self, cada=600):
        """De tempos em tempos (o laço do app chama): quem administra pode ter mudado, e o menu também."""
        if self._conferiu and time.monotonic() - self._conferiu < cada:
            return
        self._conferiu = time.monotonic()
        if not self.todos:
            self.logins(vale=0)
        self.publicar()
        self.painel()

    def laco(self):
        """Num fio à parte: confere de minuto em minuto, e publica quem abre para os outros apps e o menu do Home Assistant."""
        while True:
            self.conferir()
            time.sleep(60)
