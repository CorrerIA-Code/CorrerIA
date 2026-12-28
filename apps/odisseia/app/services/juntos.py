"""O Escolher juntos: os mesmos títulos do Quero ver passam em cada celular, na mesma ordem. O primeiro que todos querem é a resposta; se ninguém
concordar em nenhum, a do título com mais sim. Uma escolha de cada vez, só na memória: ela dura a noite, não a lista.

Uma escolha: {id, de, quem: [person.*], ids: [títulos, na ordem], votos: {person: {título: bool}}, em, achou, viram}. O achou é None ou {id, todos,
sims} (id "": ninguém quis nenhum); viram, quem já fechou o resultado."""
import secrets
import threading
import time

VALE_S = 3 * 3600  # 3 horas sem ninguém responder: acabou
MIN_TITULOS, MAX_TITULOS = 2, 30


def conferir(s):
    """Põe o achou quando dá: o primeiro título (na ordem) que todos querem; com todos os votos dados, o que tem mais sim."""
    if s["achou"]:
        return
    votos = [s["votos"].get(p, {}) for p in s["quem"]]
    todos = next((t for t in s["ids"] if all(v.get(t) for v in votos)), None)
    if todos:
        s["achou"] = {"id": todos, "todos": True, "sims": len(votos)}
    elif all(t in v for v in votos for t in s["ids"]):
        s["achou"] = mais_votado(s)


def mais_votado(s):
    """O título com mais sim (o primeiro da ordem, no empate); sem nenhum sim, o id vazio."""
    sims = {t: sum(1 for p in s["quem"] if s["votos"].get(p, {}).get(t)) for t in s["ids"]}
    melhor = max(s["ids"], key=lambda t: sims[t], default="")
    n = sims.get(melhor, 0)
    return {"id": melhor if n else "", "todos": False, "sims": n}


class Juntos:
    def __init__(self, agora=time.time):
        self.agora, self.trava, self.s = agora, threading.RLock(), None

    def _da_vez(self, valem):
        """A escolha aberta (None sem nenhuma). valem: os títulos que ainda estão no Quero ver; os outros saem dela."""
        s = self.s
        if s and self.agora() - s["em"] > VALE_S:
            s = self.s = None
        if s and not s["achou"] and any(t not in valem for t in s["ids"]):
            s["ids"] = [t for t in s["ids"] if t in valem]
            conferir(s)
        return s

    def _minha(self, eu, valem):
        s = self._da_vez(valem)
        if not s or eu not in s["quem"]:
            raise ValueError("Esta escolha terminou.")
        return s

    def ver(self, eu, valem):
        """A escolha como quem está na tela vê: os votos dele e quantos cada um já deu. None: não há nada para ele."""
        with self.trava:
            s = self._da_vez(valem)
            if not s or eu not in s["quem"] or eu in s["viram"]:
                return None
            return {"id": s["id"], "de": s["de"], "ids": list(s["ids"]), "meus": dict(s["votos"].get(eu, {})), "achou": s["achou"],
                    "quem": [{"id": p, "n": sum(1 for t in s["ids"] if t in s["votos"].get(p, {}))} for p in s["quem"]]}

    def comecar(self, eu, quem, ids, podem, valem):
        """Começa uma escolha; devolve quem chamar. podem: as pessoas com login."""
        quem = list(dict.fromkeys([eu, *(quem if isinstance(quem, list) else [])]))
        if eu not in podem:
            raise ValueError("O seu login do Home Assistant não é de uma pessoa da casa.")
        if len(quem) < 2 or any(p not in podem for p in quem):
            raise ValueError("Escolha com quem você vai escolher.")
        ids = list(dict.fromkeys(ids)) if isinstance(ids, list) and all(isinstance(t, str) for t in ids) else []
        if not MIN_TITULOS <= len(ids) <= MAX_TITULOS or any(t not in valem for t in ids):
            raise ValueError("Os títulos do Quero ver mudaram. Abra O que ver hoje de novo.")
        with self.trava:
            s = self._da_vez(valem)
            if s and not s["achou"] and eu in s["quem"]:
                return []  # alguém já chamou: entra na dele
            if s and not s["achou"]:
                raise ValueError("Outras pessoas estão escolhendo agora. Espere elas terminarem.")
            self.s = {"id": secrets.token_hex(4), "de": eu, "quem": quem, "ids": ids, "votos": {}, "em": self.agora(), "achou": None, "viram": set()}
            return quem[1:]

    def votar(self, eu, titulo, sim, valem):
        """sim: True, False ou None (tira o voto, para responder de novo)."""
        if sim is not None and not isinstance(sim, bool):
            raise ValueError("sim: verdadeiro, falso ou nada.")
        with self.trava:
            s = self._minha(eu, valem)
            if s["achou"] or titulo not in s["ids"]:
                return  # o resultado saiu enquanto a pessoa tocava: a tela já vai mostrar
            votos = s["votos"].setdefault(eu, {})
            if sim is None:
                votos.pop(titulo, None)
            else:
                votos[titulo] = sim
            s["em"] = self.agora()
            conferir(s)

    def seguir(self, eu, valem):
        """Depois do resultado: o título em que todos concordaram sai, e a escolha continua com os outros."""
        with self.trava:
            s = self._minha(eu, valem)
            if s["achou"] and s["achou"]["todos"]:
                s["ids"] = [t for t in s["ids"] if t != s["achou"]["id"]]
            s.update(achou=None, em=self.agora(), viram=set())
            conferir(s)

    def fechar(self, eu, valem):
        """Ver o mais votado agora, sem esperar os outros."""
        with self.trava:
            s = self._minha(eu, valem)
            s["achou"] = s["achou"] or mais_votado(s)

    def sair(self, eu, valem):
        """Com o resultado: já vi. Antes dele: sai da escolha (com menos de duas pessoas, ela acaba)."""
        with self.trava:
            s = self._da_vez(valem)
            if not s or eu not in s["quem"]:
                return
            if s["achou"]:
                s["viram"].add(eu)
                acabou = s["viram"] >= set(s["quem"])
            else:
                s["quem"].remove(eu)
                s["votos"].pop(eu, None)
                acabou = len(s["quem"]) < 2
                if not acabou:
                    conferir(s)
            if acabou:
                self.s = None
