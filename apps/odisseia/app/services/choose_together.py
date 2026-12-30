"""O Escolher juntos: os mesmos títulos do Quero ver passam em cada celular, na mesma ordem. O primeiro que todos querem é a resposta; se
ninguém concordar em nenhum, a do título com mais sim. Uma escolha de cada vez, só na memória: ela dura a noite, não a lista.

Uma escolha: {id, de, quem: [person.*], ids: [títulos, na ordem], votos: {person: {título: bool}}, em, achou, viram}. achou: None ou {id,
todos, sims} (id "": ninguém quis nenhum); viram: quem já fechou o resultado."""
import secrets
import threading
import time

VALID_S = 3 * 3600  # 3 horas sem ninguém responder: acabou
MIN_TITLES, MAX_TITLES = 2, 30


def check(s):
    """Põe o achou quando dá: o primeiro título (na ordem) que todos querem; com todos os votos dados, o que tem mais sim."""
    if s["achou"]:
        return
    vote_list = [s["votos"].get(p, {}) for p in s["quem"]]
    all_items = next((t for t in s["ids"] if all(v.get(t) for v in vote_list)), None)
    if all_items:
        s["achou"] = {"id": all_items, "todos": True, "sims": len(vote_list)}
    elif all(t in v for v in vote_list for t in s["ids"]):
        s["achou"] = most_voted(s)


def most_voted(s):
    """O título com mais sim (o primeiro da ordem, no empate); sem nenhum sim, o id vazio."""
    yeses = {t: sum(1 for p in s["quem"] if s["votos"].get(p, {}).get(t)) for t in s["ids"]}
    best = max(s["ids"], key=lambda t: yeses[t], default="")
    n = yeses.get(best, 0)
    return {"id": best if n else "", "todos": False, "sims": n}


class TogetherSession:
    def __init__(self, now=time.time):
        self.now, self.lock, self.s = now, threading.RLock(), None

    def _of_turn(self, are_valid):
        """A escolha aberta (None sem nenhuma). valem: os títulos que ainda estão no Quero ver; os outros saem dela."""
        s = self.s
        if s and self.now() - s["em"] > VALID_S:
            s = self.s = None
        if s and not s["achou"] and any(t not in are_valid for t in s["ids"]):
            s["ids"] = [t for t in s["ids"] if t in are_valid]
            check(s)
        return s

    def _my_item(self, me, are_valid):
        s = self._of_turn(are_valid)
        if not s or me not in s["quem"]:
            raise ValueError("Esta escolha terminou.")
        return s

    def view(self, me, are_valid):
        """A escolha como quem está na tela vê: os votos dele e quantos cada um já deu. None: não há nada para ele."""
        with self.lock:
            s = self._of_turn(are_valid)
            if not s or me not in s["quem"] or me in s["viram"]:
                return None
            return {"id": s["id"], "de": s["de"], "ids": list(s["ids"]), "meus": dict(s["votos"].get(me, {})), "achou": s["achou"],
                    "quem": [{"id": p, "n": sum(1 for t in s["ids"] if t in s["votos"].get(p, {}))} for p in s["quem"]]}

    def start(self, me, who, ids, they_can, are_valid):
        """Começa uma escolha; devolve quem chamar. podem: as pessoas com login."""
        who = list(dict.fromkeys([me, *(who if isinstance(who, list) else [])]))
        if me not in they_can:
            raise ValueError("O seu login do Home Assistant não é de uma pessoa da casa.")
        if len(who) < 2 or any(p not in they_can for p in who):
            raise ValueError("Escolha com quem você vai escolher.")
        ids = list(dict.fromkeys(ids)) if isinstance(ids, list) and all(isinstance(t, str) for t in ids) else []
        if not MIN_TITLES <= len(ids) <= MAX_TITLES or any(t not in are_valid for t in ids):
            raise ValueError("Os títulos do Quero ver mudaram. Abra O que ver hoje de novo.")
        with self.lock:
            s = self._of_turn(are_valid)
            if s and not s["achou"] and me in s["quem"]:
                return []  # alguém já chamou: entra na dele
            if s and not s["achou"]:
                raise ValueError("Outras pessoas estão escolhendo agora. Espere elas terminarem.")
            self.s = {"id": secrets.token_hex(4), "de": me, "quem": who, "ids": ids, "votos": {}, "em": self.now(), "achou": None, "viram": set()}
            return who[1:]

    def vote(self, me, title, yes, are_valid):
        """sim: True, False ou None (tira o voto, para responder de novo)."""
        if yes is not None and not isinstance(yes, bool):
            raise ValueError("sim: verdadeiro, falso ou nada.")
        with self.lock:
            s = self._my_item(me, are_valid)
            if s["achou"] or title not in s["ids"]:
                return  # o resultado saiu enquanto a pessoa tocava: a tela já vai mostrar
            vote_list = s["votos"].setdefault(me, {})
            if yes is None:
                vote_list.pop(title, None)
            else:
                vote_list[title] = yes
            s["em"] = self.now()
            check(s)

    def follow(self, me, are_valid):
        """Depois do resultado: o título em que todos concordaram sai, e a escolha continua com os outros."""
        with self.lock:
            s = self._my_item(me, are_valid)
            if s["achou"] and s["achou"]["todos"]:
                s["ids"] = [t for t in s["ids"] if t != s["achou"]["id"]]
            s.update(achou=None, em=self.now(), viram=set())
            check(s)

    def close(self, me, are_valid):
        """Ver o mais votado agora, sem esperar os outros."""
        with self.lock:
            s = self._my_item(me, are_valid)
            s["achou"] = s["achou"] or most_voted(s)

    def leave(self, me, are_valid):
        """Com o resultado: já vi. Antes dele: sai da escolha (com menos de duas pessoas, ela acaba)."""
        with self.lock:
            s = self._of_turn(are_valid)
            if not s or me not in s["quem"]:
                return
            if s["achou"]:
                s["viram"].add(me)
                ran_out = s["viram"] >= set(s["quem"])
            else:
                s["quem"].remove(me)
                s["votos"].pop(me, None)
                ran_out = len(s["quem"]) < 2
                if not ran_out:
                    check(s)
            if ran_out:
                self.s = None
