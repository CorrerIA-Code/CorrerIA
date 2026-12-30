"""A lista que a casa monta e o CorrerIA confere sozinho: ligar e desligar, achar, anotar e apagar com o Desfazer. É a base das Páginas vigiadas
(watched_pages.py) e dos Assuntos acompanhados (followed_topics.py)."""
import threading
import time

UNDO_DAY = 86400  # o que foi apagado ainda volta pelo Desfazer


class KeptList:
    """read, write e keep: o documento com as escolhas e a lista (keep: o que muda sozinho, sem uma versão anterior a cada vez). Quem herda diz o LIST, o nome da
    lista no documento, o NOT_THERE, a frase de quando não acha, e o _clean, que confere cada item guardado."""

    LIST = NOT_THERE = ""

    def __init__(self, read, write, keep, log=print, now=time.time):
        self._read, self._write, self._keep, self.log, self.now = read, write, keep, log, now
        self.lock, self.asking = threading.RLock(), set()

    def _clean(self, item):
        """O item com todos os campos, ou None quando não serve."""
        raise NotImplementedError

    def _saved_choices(self, d):
        return {"ligado": d.get("ligado") is True}

    def _document(self):
        d = self._read()
        return d if isinstance(d, dict) else {}

    def _data(self):
        d = self._document()
        items = [self._clean(x) for x in d.get(self.LIST) or [] if isinstance(x, dict) and x.get("id")]
        return {**self._saved_choices(d), self.LIST: [x for x in items if x and (not x["apagada"] or self.now() - x["apagada"] < UNDO_DAY)]}

    def choices(self):
        return self._saved_choices(self._document())

    def _choose(self, **changes):
        with self.lock:
            self._write({**self._data(), **changes})

    def is_on(self):
        return self.choices()["ligado"]

    def items(self):
        return [x for x in self._data()[self.LIST] if not x["apagada"]]

    def find(self, item_id):
        item = next((x for x in self.items() if x["id"] == item_id), None)
        if not item:
            raise ValueError(self.NOT_THERE)
        return item

    def _update(self, item_id, save, fields):
        with self.lock:
            d = self._data()
            found = [x for x in d[self.LIST] if x["id"] == item_id]
            for x in found:
                x.update(fields)
            if found:
                save(d)
        return bool(found)

    def mark(self, item_id, **fields):
        """O que o próprio CorrerIA anota, como o aviso que já foi."""
        self._update(item_id, self._keep, fields)

    def erase(self, item_id):
        self.find(item_id)
        self._update(item_id, self._write, {"apagada": self.now()})

    def bring_back(self, item_id):
        """O Desfazer do apagar, por um dia."""
        if not self._update(item_id, self._write, {"apagada": 0}):
            raise ValueError(self.NOT_THERE)
