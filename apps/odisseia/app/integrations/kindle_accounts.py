"""O Kindle de cada pessoa da casa, por cima do kindle.py: guarda a entrada de cada uma (kindle.json, 600: os códigos nunca vão para a tela,
o Registro, o Exportar nem outra pessoa), lê de meia em meia hora e anda a página dos livros da lista. livros(pid) devolve os títulos que
valem para a pessoa, e mover(tid, página, pid) muda."""
import json
import os
import secrets
import threading
import time
from datetime import datetime, timezone

from integrations import kindle as K

EACH = 30 * 60


class HomeKindle:
    def __init__(self, file, books, move, log=lambda *_: None, clock=time.time):
        self.file, self.books, self.move, self.log, self.clock = file, books, move, log, clock
        self._lock, self._is_reading = threading.RLock(), set()

    # ---------- o arquivo
    def _everything(self):
        try:
            with open(self.file, encoding="utf-8") as f:
                d = json.load(f)
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            self.log("Kindle: não li as entradas guardadas:", type(e).__name__)
            return {}
        return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}

    def _store(self, pid, v):
        """Troca (ou, com None, tira) o que é dessa pessoa."""
        with self._lock:
            d = self._everything()
            d.pop(pid, None)
            if v is not None:
                d[pid] = v
            tmp = f"{self.file}.{secrets.token_hex(4)}.tmp"
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(tmp, self.file)

    # ---------- o que a tela pede
    def state(self, pid):
        """O que a pessoa vê do Kindle dela, sem nenhum código da conta."""
        if not pid:
            return {"pessoa": False, "conectada": False}
        x = self._everything().get(pid) or {}
        s = x.get("sessao") or {}
        return {"pessoa": True, "conectada": bool(s.get("renovar")), "conta": s.get("conta") or "", "pais": s.get("pais") or "br", "entrando": bool(x.get("pendente")),
                "erro": x.get("erro") or "", "em": x.get("em") or "", "lendo": pid in self._is_reading, "livro": x.get("livro")}

    def enter(self, pid, country):
        self._needs(pid)
        url, p = K.enter(country, now=self.clock())
        with self._lock:
            self._store(pid, {**(self._everything().get(pid) or {}), "pendente": p})
        return {"url": url}

    def connect(self, pid, pasted):
        self._needs(pid)
        s = K.connect((self._everything().get(pid) or {}).get("pendente"), pasted, now=self.clock())
        self._store(pid, {"sessao": s, "visto": {}})
        self.log("Kindle: uma pessoa entrou na conta da Amazon.")
        self.refresh(pid)
        return self.state(pid)

    def leave(self, pid):
        """Esquece a conta. na_amazon False: o aparelho ficou na lista da Amazon."""
        s = (self._everything().get(pid) or {}).get("sessao")
        self._store(pid, None)
        return {**self.state(pid), "na_amazon": K.leave(s) if s else True}

    @staticmethod
    def _needs(pid):
        if not pid:
            raise ValueError("O OdisseIA não sabe quem é você. Entre com o seu login.")

    # ---------- ler
    def refresh(self, pid, waits=False):
        """Lê numa thread; False se já está lendo ou se a pessoa não entrou."""
        with self._lock:
            if pid in self._is_reading or not ((self._everything().get(pid) or {}).get("sessao") or {}).get("renovar"):
                return False
            self._is_reading.add(pid)
        if waits:
            self._read_safe(pid)
        else:
            threading.Thread(target=self._read_safe, args=(pid,), daemon=True).start()
        return True

    def back(self):
        """Uma vez por tique do laço: lê o Kindle de quem não é lido há meia hora."""
        for pid, x in self._everything().items():
            if (x.get("sessao") or {}).get("renovar") and not 0 <= self.clock() - (x.get("tentou") or 0) < EACH:
                self.refresh(pid, waits=True)

    def _read_safe(self, pid):
        try:
            self._read(pid)
        except Exception as e:  # noqa: BLE001 (a thread nunca cai sem dizer; o texto do erro não vai, para não levar um código junto)
            self.log("Kindle: não terminei a leitura:", type(e).__name__)
        finally:
            with self._lock:
                self._is_reading.discard(pid)

    def _read(self, pid):
        x = self._everything().get(pid) or {}
        key = x["sessao"]["renovar"]
        mine_list = self.books(pid)
        home = lambda book: next((t for t in mine_list if K.same(book, t)), None)
        try:
            read_set, s = K.read(x["sessao"], lambda book: home(book) is not None, now=self.clock())
        except K.KindleError as e:
            change = {"erro": str(e), "tentou": self.clock()}
            if e.kind == "sessao":  # a entrada acabou: fica só o nome da conta, e a tela pede para entrar de novo
                change["sessao"] = {"conta": x["sessao"].get("conta") or "", "pais": x["sessao"].get("pais") or "br"}
            self._if_still(pid, key, change)
            self.log("Kindle:", e)
            return
        seen, book = dict(x.get("visto") or {}), None
        for read_data in read_set:
            t = home(read_data)
            if not t or read_data["pct"] is None:
                continue
            n = K.page(read_data["pct"], t.get("paginas"))
            before = seen.get(read_data["asin"]) or {}
            if n and before.get("pct") != read_data["pct"]:
                # a página da casa só anda para a frente; se quem a pôs foi este Kindle, ela o segue também para trás
                current = t.get("pagina") or 0
                if n > current or n != current and current == before.get("pagina"):
                    self.move(t["id"], n, pid)
            seen[read_data["asin"]] = {"pct": read_data["pct"], "pagina": n if n and n != before.get("pagina") else before.get("pagina")}
            if not book or read_data["em"] > book["em"]:
                book = {"nome": t["nome"], "pct": read_data["pct"], "pagina": n, "paginas": t.get("paginas"), "em": read_data["em"]}
        seen = {k: v for k, v in seen.items() if k in {b["asin"] for b in read_set}}
        self._if_still(pid, key, {"sessao": s, "visto": seen, "livro": book, "erro": "", "tentou": self.clock(),
                                   "em": datetime.fromtimestamp(self.clock(), timezone.utc).isoformat(timespec="seconds")})

    def _if_still(self, pid, key, change):
        """Grava só se a pessoa não saiu nem entrou de novo enquanto lia."""
        with self._lock:
            x = self._everything().get(pid) or {}
            if (x.get("sessao") or {}).get("renovar") == key:
                self._store(pid, {**x, **change})
