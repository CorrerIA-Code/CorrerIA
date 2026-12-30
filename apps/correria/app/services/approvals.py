"""Aprovar no celular o que uma IA conectada (o conector MCP) pede para abrir. O pedido que a casa.precisa_sim segura (abrir, destrancar, o
alarme) vira um aviso do app Home Assistant com Sim e Não, e só com o Sim é feito. Com a chave desligada, que é o de início, vale a
recusa (mcp.SO_NA_CONVERSA).

As travas, cada uma com o teste dela em tests/test_approvals.py:
- o segredo de cada aviso (128 bits, um por celular) só existe nesta memória e nos dois botões dele; a IA nunca o recebe;
- só vale o toque de quem aprova: o login do evento (o context.user_id, posto pelo Home Assistant) tem de ser o da pessoa daquele
celular;
- um pedido vale uma vez, por 5 minutos, para aquele texto e aquela IA: o toque repetido e o velho não fazem nada, e outro texto é outro
pedido;
- o texto do aviso é, letra por letra, o que vai ser feito, e cabe inteiro nele;
- na hora do Sim, tudo é conferido de novo: a chave, a IA conectada, quem aprova;
- cada IA tem um pedido aberto por vez, PER_HOUR por hora, e nenhum aviso novo por 5 minutos depois de um Não.

Os pedidos ficam só na memória: se o app reinicia, eles acabam, e nada acontece."""
import re
import secrets
import threading
import time
import unicodedata
from datetime import datetime, timedelta

from integrations import notify_correria as notices
from integrations import house_assist
from shared.text import fold_keep_spaces

EVENT = "mobile_app_notification_action"  # o toque num botão de aviso, no Android e no iPhone
IS_VALID = 300        # segundos: quanto um pedido vale; e a pausa depois de um Não
WAITING = 45       # segundos que a chamada da IA espera pela resposta: o programa dela desiste em 60, e a Cloudflare, em 100
MAX_REQUEST = 80   # letras: o pedido inteiro à vista no aviso, sem precisar abri-lo
PER_HOUR = 6      # avisos por hora, de cada IA
MAX_WAITING = 4        # chamadas do mesmo pedido que esperam juntas; as outras recebem a situação na hora
ACTION = re.compile(r"CORRERIA_(SIM|NAO)_([0-9a-f]{32})")
WHITE_ONES = re.compile("[\u115f\u1160\u2800\u3164\uffa0]")  # letras coreanas e braile que não desenham nada: viram espaço

IN_CONVERSATION = "Diga para a pessoa pedir na Conversa do CorrerIA."
EXPIRED = "Não fiz: ninguém respondeu no celular em 5 minutos."
NO_PHONE = "Não fiz: falta um celular para aprovar. Diga para a pessoa conferir Quem aprova no CorrerIA, em Configurações › Opções."
NO_HOME = "Não fiz: não consegui falar com o Home Assistant para mandar o aviso. Diga isso e tente de novo mais tarde."
DID_NOT_GO = "Não fiz: o aviso não chegou a nenhum celular. " + IN_CONVERSATION
TEST_TITLE = "🔐 Aprovar no celular"


def clear(text):
    """O pedido como vai no aviso e, igual, para o Assist: sem o que esconderia uma parte dele (letra invisível, quebra de
    linha, texto da direita para a esquerda, HTML, acento solto por cima da letra, fila de letras em branco) e sem as aspas
    do aviso."""
    t = unicodedata.normalize("NFC", WHITE_ONES.sub(" ", str(text or "")))
    return house_assist.cash_price("".join(c for c in t if c not in "<>&«»" and unicodedata.category(c) not in ("Mn", "Me")))


def body(title, message, tag, url=None, secret=None):
    """O aviso, com os dois botões quando há segredo. O Sim pede o celular desbloqueado (authenticationRequired); no Android, o
    toque no texto abre o app sem dispensar o aviso (sticky), que sai sozinho quando o pedido vence (timeout)."""
    c = notices.body(title, message, tag, url, group="correria-aprovar", channel="Aprovar no celular")
    c["data"].update(importance="high", priority="high", ttl=0, push={"interruption-level": "time-sensitive"})
    if secret:
        c["data"].update(sticky="true", timeout=IS_VALID, actions=[{"action": f"CORRERIA_SIM_{secret}", "title": "Sim", "authenticationRequired": True},
                                                               {"action": f"CORRERIA_NAO_{secret}", "title": "Não"}])
    return c


def remove(tag):
    """O pedido acabou: o aviso sai do celular."""
    return {"message": "clear_notification", "data": {"tag": tag}}


class Request:
    """estado: esperando (o toque), fazendo (alguém disse Sim) ou acabou (disse: o texto para a IA e se é erro)."""

    def __init__(self, who, text, due, until, teste=False):
        self.who, self.text, self.due, self.until, self.teste = who, text, due, until, teste
        self.tag = "correria-aprovar-" + secrets.token_hex(4)  # para tirar o aviso; não é segredo nem serve de resposta
        self.phones, self.names, self.state, self.said, self.merged_list, self.swap = [], "", "esperando", None, 0, None
        self.signal = threading.Event()


class Approvals:
    """O que vem do server.py: ligado -> a chave vale agora?; quem_aprova(quem) -> [{id, nome, usuario, celulares}]; mandar(celular, corpo) -> o Home
    Assistant aceitou?; fazer(texto, quem) -> (o que o Assist disse, erro); vale(quem, pessoa) -> "" ou o que mudou desde o pedido; note_down(quem,
    texto, resposta, erro); listen(pronto, chegou, segue) (ws_ha.ouvir); url -> a tela que o toque abre. quem: a conexão da IA, {id, cliente,
    pessoa}."""

    def __init__(self, *, is_enabled, who_approves, do_send, make, is_valid, note_down, listen, url, log, clock=time.monotonic, hour=datetime.now, waits=WAITING):
        self.is_enabled, self.who_approves, self.do_send, self.make, self.is_valid = is_enabled, who_approves, do_send, make, is_valid
        self.note_down, self.listen, self.url, self.log, self.clock, self.time, self.waits = note_down, listen, url, log, clock, hour, waits
        self.lock = threading.Lock()
        self.requests = {}  # a conexão (ou «teste» e o login) -> o Pedido dela
        self.notices = {}   # o segredo -> (o Pedido, as pessoas daquele celular)
        self.trips = {}     # a conexão -> quando cada aviso dela foi, na última hora
        self.no = {}      # a conexão -> (quando, quem) do último Não
        self.row, self.is_ready = None, threading.Event()  # quem ouve o Home Assistant; a escuta está de pé

    # ---- a IA pede

    def ask_for(self, who, text):
        """O pedido de uma IA conectada: (o texto para ela, erro, se quem chamou anota nas Últimas mudanças), ou None com a chave
        desligada. O mesmo pedido, chamado de novo, entra no que está aberto ou traz a resposta que ninguém tinha esperado."""
        if not self.is_enabled():
            return None
        until, con, text, new_item = self.clock() + self.waits, str(who.get("id") or ""), clear(text), False
        if not text or len(text) > MAX_REQUEST:
            return f"Não fiz: para o aviso no celular, o pedido tem até {MAX_REQUEST} letras. Peça de novo, mais curto.", True, True
        with self.lock:
            p, now = self.requests.get(con), self.clock()
            is_equal = bool(p) and fold_keep_spaces(p.text) == fold_keep_spaces(text)
            if p and p.state == "acabou":  # a resposta veio sem ninguém esperando por ela
                del self.requests[con]
                if is_equal and now < p.due:
                    said, error = p.said
                    return said, error, False
                p = None
            if p and not is_equal:
                return f"Não fiz: «{p.text}» está esperando a resposta no celular, até {p.until}. Um pedido de cada vez.", True, True
            if not p:
                deny = self._deny(con, now)
                if deny:
                    return deny, True, True
                p, new_item = self._new(con, who, text), True
        if new_item:
            failure = self._send_notice(p)
            if failure and self._finish_up(p, failure, True, no_touch=True):
                return failure, True, True
        return self._wait(con, p, until)

    def _deny(self, con, now):
        """A IA que insiste: a frase, ou None. O pedido repetido até alguém tocar em Sim por engano ou cansaço é o jeito mais
        velho de passar por um aviso destes."""
        when, name = self.no.get(con) or (None, "")
        if when is not None and now - when < IS_VALID:
            back = (self.time() + timedelta(seconds=IS_VALID - (now - when) + 59)).strftime("%H:%M")
            return f"Não fiz: {name} disse Não há pouco. Outro aviso, só depois das {back}. {IN_CONVERSATION}"
        self.trips[con] = [t for t in self.trips.get(con, []) if now - t < 3600]
        return f"Não fiz: já foram {PER_HOUR} avisos em uma hora. {IN_CONVERSATION}" if len(self.trips[con]) >= PER_HOUR else None

    def _new(self, key, who, text, teste=False):
        """Guarda o lugar do pedido (com a trava) antes de falar com o Home Assistant: dois ao mesmo tempo não mandam dois avisos."""
        p = self.requests[key] = Request(who, text, self.clock() + IS_VALID, (self.time() + timedelta(seconds=IS_VALID)).strftime("%H:%M"), teste)
        return p

    def _send_notice(self, p, folks=None):
        """Manda o aviso a cada celular de quem aprova, cada um com o segredo dele: None quando algum foi; senão, a frase."""
        try:
            folks = [x for x in (self.who_approves(p.who) if folks is None else folks) if x["usuario"] and x["celulares"]]
        except Exception as e:  # noqa: BLE001 - o que ninguém previu também tem de acabar o pedido
            self.log("Aprovar no celular: não consegui ver os celulares das pessoas:", repr(e))
            return NO_HOME
        if not folks:
            return NO_PHONE
        if not self._listening():
            return NO_HOME
        owners, were = {}, 0  # um celular ligado a duas pessoas recebe um aviso só, e vale o login de qualquer uma das duas
        for x in folks:
            for cel in x["celulares"]:
                owners.setdefault(cel, []).append(x)
        p.names = " ou ".join(x["nome"] for x in folks)
        title, text = self._text(p)
        for cel, people_list in owners.items():
            secret = secrets.token_hex(16)
            with self.lock:
                if p.state != "esperando":  # já responderam noutro celular
                    break
                self.notices[secret] = (p, people_list)
                p.phones.append(cel)
            were += bool(self.do_send(cel, body(title, text, p.tag, self.url(), secret)))
        with self.lock:
            if not were and p.state == "esperando":
                return DID_NOT_GO
            if not p.teste:
                self.trips.setdefault(str(p.who.get("id") or ""), []).append(self.clock())
            ran_out = p.state == "acabou"
        if ran_out:  # a resposta chegou antes de o último aviso sair daqui
            self._clear_phones(p)
        return None

    def _text(self, p):
        if p.teste:
            return TEST_TITLE, "Teste: toque em Sim ou em Não. Nada vai ser feito."
        ia, name = clear(p.who.get("cliente"))[:40] or "Uma IA", clear((p.who.get("pessoa") or {}).get("nome"))[:40]
        return f"🔐 {ia} pede o seu Sim", f"«{p.text}».{f' IA conectada por {name}.' if name else ''} Vale até {p.until}."

    def _wait(self, key, p, until):
        """Segura a chamada da IA até a resposta ou até a hora dela; aí, a situação, e a resposta fica guardada para a próxima."""
        with self.lock:
            together = p.state != "acabou" and p.merged_list < MAX_WAITING
            p.merged_list += together
        if together:
            p.signal.wait(max(0.0, until - self.clock()))
        with self.lock:
            p.merged_list -= together
            if p.state == "acabou":
                if self.requests.get(key) is p:
                    del self.requests[key]
                said, error = p.said
                return said, error, False
            how = (f"Esperando o Sim de {p.names or 'quem aprova'} no celular, até {p.until}. Nada foi feito." if p.state == "esperando" else
                    "Alguém disse Sim no celular, e o pedido está sendo feito.")
        return how + " Para saber a resposta, chame esta ferramenta de novo com o mesmo pedido.", False, False

    # ---- a pessoa responde

    def answer(self, event):
        """Um toque num botão de aviso (o evento do Home Assistant). True quando ele valeu; qualquer outro não faz nada."""
        data, context = (event.get(k) if isinstance(event.get(k), dict) else {} for k in ("data", "context"))
        action, user_id = ACTION.fullmatch(str(data.get("action") or "")), str(context.get("user_id") or "")
        if not action:
            return False
        yes = action[1] == "SIM"
        with self.lock:
            p, people_list = self.notices.get(action[2]) or (None, [])
            if not p or p.state != "esperando" or self.clock() >= p.due:
                return False
            who = next((x for x in people_list if user_id and x["usuario"] == user_id), None)
            if who:  # daqui em diante, nenhum outro toque deste pedido vale
                p.state = "fazendo"
                self._forget_notices(p)
                if not yes and not p.teste:
                    self.no[str(p.who.get("id") or "")] = (self.clock(), who["nome"])
        if not who:
            self.log("Aprovar no celular: o toque veio de outro login do Home Assistant e não vale.")
            if p.teste:
                self._loose(self._finish_up, p, "", True, None, (p.phones, TEST_TITLE, "Teste: este celular entrou no Home Assistant com outro login. A resposta não vale."))
            return False
        self._loose(self._answered, p, who, yes)  # quem ouve o Home Assistant segue ouvindo
        return True

    def _answered(self, p, who, yes):
        if p.teste:
            return self._finish_up(p, "", False, None, (p.phones, TEST_TITLE, f"Teste: recebi o {'Sim' if yes else 'Não'}. Está tudo certo."))
        name, hour = who["nome"], self.time().strftime("%H:%M")
        if not yes:
            return self._finish_up(p, f"Não fiz: {name} disse Não no celular às {hour}. Diga isso e não peça de novo.", True, f"{name} disse Não")
        try:
            changed = self.is_valid(p.who, who["id"])
            text, error = (f"Nada foi feito: {changed}.", True) if changed else self.make(p.text, p.who)
        except Exception as e:  # noqa: BLE001 - o que ninguém previu também tem de acabar o pedido
            self.log("Aprovar no celular: não deu certo:", repr(e))
            text, error = "Não deu certo agora.", True
        # quem tocou em Sim fica sabendo do que não deu certo, também quando a IA já não espera
        swap = ([c for c in p.phones if c in who["celulares"]], "🔐 Não deu certo", f"«{p.text}». {text}") if error else None
        self._finish_up(p, f"{name} disse Sim no celular às {hour}. {text}", error, f"{name} disse Sim" + (", e não deu certo" if error else ""), swap)
        return None

    def _finish_up(self, p, text, error, response=None, swap=None, no_touch=False):
        """O pedido acabou, uma vez só (True quando foi agora): a IA que espera recebe a resposta, o aviso sai dos celulares (ou muda, na
        troca: (os celulares, o título, a mensagem)) e as Últimas mudanças guardam quem pediu, o quê e a resposta. Sem a resposta (None),
        quem chamou é que anota. no_touch: só se ninguém respondeu neste instante."""
        with self.lock:
            if p.state == "acabou" or (no_touch and p.state != "esperando"):
                return False
            p.state, p.said, p.swap, p.due = "acabou", (text, error), swap, self.clock() + IS_VALID
            self._forget_notices(p)
            if p.merged_list or response is None:  # senão, a resposta fica para a próxima chamada do mesmo pedido
                self.requests = {k: x for k, x in self.requests.items() if x is not p}
        p.signal.set()
        if response:
            self.note_down(p.who, p.text, response, error)
        self._clear_phones(p)
        return True

    def _forget_notices(self, p):
        self.notices = {s: v for s, v in self.notices.items() if v[0] is not p}

    def _clear_phones(self, p):
        swapping, title, message = p.swap or ([], "", "")
        for cel in list(p.phones):
            self.do_send(cel, body(title, message, p.tag, self.url()) if cel in swapping else remove(p.tag))

    @staticmethod
    def _loose(fn, *args):
        threading.Thread(target=fn, args=args, daemon=True).start()

    # ---- quem ouve o Home Assistant, só enquanto há pedido aberto

    def _listening(self, limit=8):
        """A escuta de pé antes de o aviso sair: sem ela, o Sim da pessoa se perderia."""
        with self.lock:
            if not self.row or not self.row.is_alive():
                self.row = threading.Thread(target=self._loop_run, daemon=True)
                self.row.start()
        return self.is_ready.wait(limit)

    def _loop_run(self):
        fell = None
        while True:
            before, fell = fell, None
            try:
                self.listen(self.is_ready.set, self.answer, self._follows)
            except Exception as e:  # noqa: BLE001 - o Home Assistant reiniciou, a conexão caiu: liga de novo
                fell = repr(e)
            self.is_ready.clear()
            if fell:
                if not before:  # uma linha por queda, e não uma por tentativa
                    self.log("Aprovar no celular: a conexão com o Home Assistant caiu:", fell)
                time.sleep(0.5)
            self._follows()
            with self.lock:
                if not self._open_items():
                    self.row = None
                    return

    def _open_items(self):
        return [p for p in self.requests.values() if p.state == "esperando"]

    def _follows(self):
        """De segundo em segundo: o pedido que venceu acaba. False sem nenhum esperando: a escuta fecha, e quem pedir a partir
        daqui espera a próxima."""
        with self.lock:
            open_items, now = self._open_items(), self.clock()
            follows = any(now < p.due for p in open_items)
            if not follows:
                self.is_ready.clear()
        for p in open_items:
            if now >= p.due:
                self._finish_up(p, EXPIRED, True, None if p.teste else "Sem resposta no celular", no_touch=True)
        return follows

    # ---- o Testar no meu celular

    def testar(self, me):
        """Um aviso com os dois botões, sem nada para fazer, só para quem está na tela; a resposta volta para o mesmo celular.
        A frase quando não deu, ou None."""
        key = "teste " + me["usuario"]
        with self.lock:
            stale, p = self.requests.get(key), self._new(key, {"id": key}, "", teste=True)
        if stale:  # o teste novo toma o lugar do de antes
            self._finish_up(stale, "", False)
        failure = self._send_notice(p, [me])
        return failure if failure and self._finish_up(p, "", True, no_touch=True) else None
