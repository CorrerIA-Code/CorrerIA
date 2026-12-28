"""O Kindle de cada pessoa da casa, por cima do kindle.py: guarda a entrada de cada uma (kindle.json, 600: os códigos nunca vão
para a tela, o Registro, o Exportar nem outra pessoa), lê de meia em meia hora e anda a página dos livros da lista. Quem sabe dos
títulos é o server.py: livros(pid) devolve os que valem para a pessoa e mover(tid, página, pid) muda."""
import json
import os
import secrets
import threading
import time
from datetime import datetime, timezone

from integrations import kindle as K

CADA = 30 * 60


class KindleCasa:
    def __init__(self, arquivo, livros, mover, log=lambda *_: None, relogio=time.time):
        self.arquivo, self.livros, self.mover, self.log, self.relogio = arquivo, livros, mover, log, relogio
        self._trava, self._lendo = threading.RLock(), set()

    # ---------- o arquivo
    def _tudo(self):
        try:
            with open(self.arquivo, encoding="utf-8") as f:
                d = json.load(f)
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            self.log("Kindle: não li as entradas guardadas:", type(e).__name__)
            return {}
        return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}

    def _guardar(self, pid, v):
        """Troca (ou, com None, tira) o que é dessa pessoa."""
        with self._trava:
            d = self._tudo()
            d.pop(pid, None)
            if v is not None:
                d[pid] = v
            tmp = f"{self.arquivo}.{secrets.token_hex(4)}.tmp"
            with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False)
            os.replace(tmp, self.arquivo)

    # ---------- o que a tela pede
    def estado(self, pid):
        """O que a pessoa vê do Kindle dela, sem nenhum código da conta."""
        if not pid:
            return {"pessoa": False, "conectada": False}
        x = self._tudo().get(pid) or {}
        s = x.get("sessao") or {}
        return {"pessoa": True, "conectada": bool(s.get("renovar")), "conta": s.get("conta") or "", "pais": s.get("pais") or "br", "entrando": bool(x.get("pendente")),
                "erro": x.get("erro") or "", "em": x.get("em") or "", "lendo": pid in self._lendo, "livro": x.get("livro")}

    def entrar(self, pid, pais):
        self._precisa(pid)
        url, p = K.entrar(pais, agora=self.relogio())
        with self._trava:
            self._guardar(pid, {**(self._tudo().get(pid) or {}), "pendente": p})
        return {"url": url}

    def conectar(self, pid, colado):
        self._precisa(pid)
        s = K.conectar((self._tudo().get(pid) or {}).get("pendente"), colado, agora=self.relogio())
        self._guardar(pid, {"sessao": s, "visto": {}})
        self.log("Kindle: uma pessoa entrou na conta da Amazon.")
        self.atualizar(pid)
        return self.estado(pid)

    def sair(self, pid):
        """Esquece a conta. na_amazon False: o aparelho ficou na lista da Amazon."""
        s = (self._tudo().get(pid) or {}).get("sessao")
        self._guardar(pid, None)
        return {**self.estado(pid), "na_amazon": K.sair(s) if s else True}

    @staticmethod
    def _precisa(pid):
        if not pid:
            raise ValueError("O app não sabe quem é você. Abra pelo seu usuário.")

    # ---------- ler
    def atualizar(self, pid, espera=False):
        """Lê numa thread; False se já está lendo ou se a pessoa não entrou."""
        with self._trava:
            if pid in self._lendo or not ((self._tudo().get(pid) or {}).get("sessao") or {}).get("renovar"):
                return False
            self._lendo.add(pid)
        if espera:
            self._ler_seguro(pid)
        else:
            threading.Thread(target=self._ler_seguro, args=(pid,), daemon=True).start()
        return True

    def volta(self):
        """Uma vez por tique do laço: lê o Kindle de quem não é lido há meia hora."""
        for pid, x in self._tudo().items():
            if (x.get("sessao") or {}).get("renovar") and not 0 <= self.relogio() - (x.get("tentou") or 0) < CADA:
                self.atualizar(pid, espera=True)

    def _ler_seguro(self, pid):
        try:
            self._ler(pid)
        except Exception as e:  # noqa: BLE001 (a thread nunca cai sem dizer; o texto do erro não vai, para não levar um código junto)
            self.log("Kindle: não terminei a leitura:", type(e).__name__)
        finally:
            with self._trava:
                self._lendo.discard(pid)

    def _ler(self, pid):
        x = self._tudo().get(pid) or {}
        chave = x["sessao"]["renovar"]
        meus = self.livros(pid)
        casa = lambda livro: next((t for t in meus if K.mesmo(livro, t)), None)
        try:
            lidos, s = K.ler(x["sessao"], lambda livro: casa(livro) is not None, agora=self.relogio())
        except K.ErroKindle as e:
            muda = {"erro": str(e), "tentou": self.relogio()}
            if e.tipo == "sessao":  # a entrada acabou: fica só o nome da conta, e a tela pede para entrar de novo
                muda["sessao"] = {"conta": x["sessao"].get("conta") or "", "pais": x["sessao"].get("pais") or "br"}
            self._se_ainda(pid, chave, muda)
            self.log("Kindle:", e)
            return
        visto, livro = dict(x.get("visto") or {}), None
        for lido in lidos:
            t = casa(lido)
            if not t or lido["pct"] is None:
                continue
            n = K.pagina(lido["pct"], t.get("paginas"))
            antes = visto.get(lido["asin"]) or {}
            if n and antes.get("pct") != lido["pct"]:
                # a página da casa só anda para a frente; se quem a pôs foi este Kindle, ela o segue também para trás
                atual = t.get("pagina") or 0
                if n > atual or n != atual and atual == antes.get("pagina"):
                    self.mover(t["id"], n, pid)
            visto[lido["asin"]] = {"pct": lido["pct"], "pagina": n if n and n != antes.get("pagina") else antes.get("pagina")}
            if not livro or lido["em"] > livro["em"]:
                livro = {"nome": t["nome"], "pct": lido["pct"], "pagina": n, "paginas": t.get("paginas"), "em": lido["em"]}
        visto = {k: v for k, v in visto.items() if k in {b["asin"] for b in lidos}}
        self._se_ainda(pid, chave, {"sessao": s, "visto": visto, "livro": livro, "erro": "", "tentou": self.relogio(),
                                   "em": datetime.fromtimestamp(self.relogio(), timezone.utc).isoformat(timespec="seconds")})

    def _se_ainda(self, pid, chave, muda):
        """Grava só se a pessoa não saiu nem entrou de novo enquanto lia."""
        with self._trava:
            x = self._tudo().get(pid) or {}
            if (x.get("sessao") or {}).get("renovar") == chave:
                self._guardar(pid, {**x, **muda})
