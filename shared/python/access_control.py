"""Quem abre este app.

Vir pelo Home Assistant não basta: cada pedido da tela traz quem é a pessoa (X-Remote-User-Id), e o app confere se ela pode. Quem administra entra
sempre. O que foi escolhido fica em /data/acesso.json, fora do backup: os logins são desta casa. Os outros apps leem em share/<app>/acesso.json quem
pode (só o começo do sha256 de cada login), para não mostrar um caminho que a pessoa não abre."""
import contextlib
import hashlib
import html
import json
import os
import re
import threading
import time

SO = "Só quem administra escolhe quem abre o módulo."
DONT_KNOW = "Não consegui conferir quem administra. Espere um pouco e tente de novo."
CANNOT = "Este módulo não está liberado para você."
INGRESS = "172.30.32.2"
AGAIN = 20  # a lista de logins é lida de novo depois disto (s), para quem foi recusado e para a tela da escolha
NEWCOMER = 1  # e depois disto (s), para um login que a lista não tem: quem acabou de ser cadastrado entra logo


class AccessError(Exception):
    def __init__(self, status, sentence):
        super().__init__(sentence)
        self.status, self.sentence = status, sentence


def brand(login):
    return hashlib.sha256(str(login).encode()).hexdigest()[:16]


def opens(share, app, login):
    """A pessoa abre o outro app? share: a pasta share. Um app de antes não diz (sem o arquivo): sim."""
    try:
        with open(os.path.join(share, app, "acesso.json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return True
    if not isinstance(d, dict) or d.get("todos") is not False or not isinstance(d.get("quem"), list):
        return True
    return bool(login) and brand(login) in d["quem"]


def page(name, sentence=CANNOT):
    """A tela de quem não pode: só o nome do app e a frase, nenhum dado."""
    help_ = "Peça a quem administra para liberar, nas Opções do módulo." if sentence == CANNOT else ""
    return f"""<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark"><title>{html.escape(name)}</title><style>
body {{ margin: 0; min-height: 100vh; display: grid; place-items: center; font: 400 16px/1.45 system-ui, sans-serif; background: #fff; color: #1c1c1e; }}
main {{ max-width: 360px; padding: 24px; text-align: center; }} h1 {{ margin: 0 0 12px; font-size: 23px; }} p {{ margin: 0 0 8px; }}
@media (prefers-color-scheme: dark) {{ body {{ background: #111; color: #f2f2f2; }} }}
</style></head><body><main><h1>{html.escape(name)}</h1><p>{html.escape(sentence)}</p><p>{html.escape(help_)}</p></main></body></html>"""


class Access:
    """todos: como o app nasce (True, qualquer login da casa; False, só quem administra). ws(comando): o WebSocket do Home Assistant,
    que devolve o resultado ou levanta um erro. dev: a prévia e os testes, em que não há login."""

    def __init__(self, data, share, app, ws, all_items=True, dev=False, machine=None):
        self.file, self.share, self.folder, self.ws, self.dev = os.path.join(data, "acesso.json"), share, os.path.join(share, app), ws, dev
        self.slug = (machine or os.environ.get("HOSTNAME") or "").replace("-", "_")
        self.lock = threading.RLock()
        self._item_list, self._at, self._did_check = None, 0.0, 0.0
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = None
        d = d if isinstance(d, dict) else {}
        self.touched = isinstance(d.get("todos"), bool)  # alguém já escolheu
        self.all_items = d["todos"] if self.touched else bool(all_items or dev)
        self.who = [str(x) for x in d["quem"]] if isinstance(d.get("quem"), list) else []
        self.admins = [str(x) for x in d["admins"]] if isinstance(d.get("admins"), list) else []  # os últimos vistos, para o Home Assistant fora do ar

    # -- os logins da casa
    def logins(self, is_valid=None):
        """[{id, nome, admin}] dos logins ativos, com o nome da pessoa; None sem a resposta do Home Assistant. vale: a idade máxima da
        lista guardada (s); sem ele, qualquer uma (o conferir lê de novo de tempos em tempos)."""
        with self.lock:
            if self._item_list is not None and (is_valid is None or time.monotonic() - self._at < is_valid):
                return self._item_list
        try:
            us = self.ws({"type": "config/auth/list"})
        except Exception:
            us = None
        if not isinstance(us, list):
            return None
        try:
            ps = self.ws({"type": "person/list"})
            names = {p.get("user_id"): p.get("name") for k in ("storage", "config") for p in (ps.get(k) or []) if p.get("user_id") and p.get("name")}
        except Exception:
            names = {}
        item_list = [{"id": str(u["id"]), "nome": str(names.get(u["id"]) or u.get("name") or u.get("username") or "Sem nome")[:60],
                  "admin": bool(u.get("is_owner") or "system-admin" in (u.get("group_ids") or []))}
                 for u in us if isinstance(u, dict) and u.get("id") and u.get("is_active") is not False and not u.get("system_generated")]
        item_list.sort(key=lambda u: u["nome"].casefold())
        with self.lock:
            self._item_list, self._at = item_list, time.monotonic()
            admins = sorted(u["id"] for u in item_list if u["admin"])
            if admins != self.admins:
                self.admins = admins
                if not self.all_items:
                    self._write()
        return item_list

    def manages(self, login):
        """True, False ou, sem a resposta do Home Assistant, None."""
        if not login:
            return self.dev
        item_list = self.logins()
        if item_list is None:
            return True if login in self.admins else None
        return any(u["id"] == login and u["admin"] for u in item_list)

    def can(self, login):
        """A pessoa abre o app? True, False ou, sem dar para saber, None."""
        if self.all_items:
            return True
        login = str(login or "")
        if login and login in self.who:
            return True
        yes = self.manages(login)
        if yes is False and login:  # passou a administrar agora há pouco, ou acabou de ser cadastrado?
            self.logins(is_valid=AGAIN if any(u["id"] == login for u in self.logins() or []) else NEWCOMER)
            yes = self.manages(login)
        return yes

    def bar(self, headers, ip):
        """Um pedido da tela: None (entra) ou (status, frase). O próprio aparelho, sem passar pelo Ingress, não tem login."""
        login = str(headers.get("X-Remote-User-Id") or "")
        if not login and str(ip).replace("::ffff:", "") != INGRESS:
            return None
        yes = self.can(login)
        return None if yes else (503, DONT_KNOW) if yes is None else (403, CANNOT)

    # -- a escolha
    def state(self, login):
        """O que a tela mostra a quem administra; aos outros, só que não administram."""
        item_list = self.logins(is_valid=AGAIN)
        yes = self.manages(str(login or ""))
        if yes is None:
            raise AccessError(503, DONT_KNOW)
        if not yes:
            return {"administra": False}
        if item_list is None and not self.dev:
            raise AccessError(503, DONT_KNOW)
        return {"administra": True, "todos": self.all_items, "logins": [{**u, "pode": u["admin"] or u["id"] in self.who} for u in item_list or []]}

    def do_change(self, login, body):
        """{todos: true|false, quem: [ids]}. Só quem administra."""
        before = self.state(login)
        if not before["administra"]:
            raise AccessError(403, SO)
        body = body if isinstance(body, dict) else {}
        all_items, who = body.get("todos", self.all_items), body.get("quem", self.who)
        has = {u["id"] for u in before["logins"]}
        if not isinstance(all_items, bool) or not isinstance(who, list) or not all(isinstance(x, str) for x in who) or not set(who) <= has | set(self.who):
            raise AccessError(400, "Escolha entre os logins da casa.")
        with self.lock:
            self.all_items, self.who, self.touched = all_items, [x for x in dict.fromkeys(who) if x in has], True
            self._write()
        self.dashboard()
        return self.state(login)

    def _write(self):
        new_item = {"quem": self.who, "admins": self.admins, **({"todos": self.all_items} if self.touched else {})}
        with open(self.file + ".novo", "w", encoding="utf-8") as f:
            json.dump(new_item, f)
        os.replace(self.file + ".novo", self.file)
        self.publish()

    def publish(self):
        """share/<app>/acesso.json, para os outros apps. Sem a pasta share, nada."""
        new_item = {"versao": 1, "todos": self.all_items, "quem": [] if self.all_items else sorted({brand(x) for x in self.who + self.admins})}
        file = os.path.join(self.folder, "acesso.json")
        with contextlib.suppress(OSError):
            with contextlib.suppress(OSError, ValueError):
                with open(file, encoding="utf-8") as f:
                    if json.load(f) == new_item:
                        return
            os.makedirs(self.folder, exist_ok=True)
            with open(file + ".novo", "w", encoding="utf-8") as f:
                json.dump(new_item, f)
            os.replace(file + ".novo", file)

    def dashboard(self):
        """O nome do app no menu do Home Assistant: só para quem administra quando ninguém mais abre. Se ninguém mexeu num app de todos,
        fica como está no Home Assistant."""
        if self.dev or not re.fullmatch(r"[a-z0-9]+_[a-z0-9_]+", self.slug) or (self.all_items and not self.touched):
            return
        admin_only = not self.all_items and not set(self.who) - set(self.admins)
        try:
            p = (self.ws({"type": "get_panels"}) or {}).get(self.slug)
            if isinstance(p, dict) and bool(p.get("require_admin")) != admin_only:
                self.ws({"type": "frontend/update_panel", "url_path": self.slug, "require_admin": True if admin_only else None})
        except Exception:  # um Home Assistant de antes não esconde o nome; o app confere quem abre do mesmo jeito
            pass

    def check(self, each=600):
        """De tempos em tempos (o laço do app chama): quem administra pode ter mudado, e o menu também."""
        if self._did_check and time.monotonic() - self._did_check < each:
            return
        self._did_check = time.monotonic()
        if not self.all_items:
            self.logins(is_valid=0)
        self.publish()
        self.dashboard()

    def loop(self):
        """Num fio à parte: confere de minuto em minuto, e publica quem abre para os outros apps e o menu do Home Assistant."""
        while True:
            self.check()
            time.sleep(60)
