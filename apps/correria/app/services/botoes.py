"""Os botões dos avisos no celular que esperam a resposta por horas ou dias (o «Pôr na agenda?» dos e-mails). Segue as travas
do aprovar.py, que só guarda na memória o que vale por 5 minutos; aqui o botão continua valendo depois de o app reiniciar:
- cada botão tem um segredo (128 bits), diferente em cada celular, que só existe no aviso e em /data/botoes.json (fora do backup);
- só vale o toque do login da pessoa daquele celular (o context.user_id, que o Home Assistant põe);
- uma resposta por aviso: o primeiro toque que vale desliga os outros botões dele, em todos os celulares; o vencido não faz nada.

Quem usa registra em fazer[assunto] a função(dado, qual botão, a pessoa) e pede os botões com novos. A escuta do Home Assistant só fica aberta
enquanto há um botão que vale. Só biblioteca padrão."""
import json
import re
import secrets
import threading
import time

from ai import central as C
from integrations import notebook

ACAO = re.compile(r"CORRERIA_BOTAO_([0-9a-f]{32})")


class Botoes:
    """ouvir(pronto, chegou, segue): o ws_ha.ouvir do evento dos botões."""

    def __init__(self, arq, *, ouvir, log=print, agora=time.time, dormir=time.sleep):
        self.arq, self.ouvir, self.log, self.agora, self.dormir = arq, ouvir, log, agora, dormir
        self.fazer, self.d = {}, None
        self.trava, self.pronto, self.linha = threading.RLock(), threading.Event(), None

    # ---- o arquivo: {segredo: {assunto, dado, qual, ate, logins: {login: {id, nome}}}}
    def dados(self):
        """Os que ainda valem."""
        with self.trava:
            if self.d is None:
                self.d = C._ler_json(self.arq)
            d, agora = self.d, self.agora()
        return {s: b for s, b in d.items() if isinstance(b, dict) and isinstance(b.get("ate"), (int, float)) and agora < b["ate"]
                and isinstance(b.get("logins"), dict) and b.get("assunto") in self.fazer}

    def _gravar(self, d):
        self.d = d
        try:
            notebook.gravar_so_dono(self.arq, json.dumps(d, ensure_ascii=False))
        except OSError as e:
            self.log("Botões do celular: não consegui guardar:", e)

    def novos(self, assunto, dado, nomes, logins, ate):
        """Os botões de um aviso para um celular (o actions dele), na ordem de nomes ({qual: o que está escrito}). logins: {o login do Home
        Assistant: {id, nome}} de quem usa o celular; sem nenhum, nenhum botão."""
        if not logins:
            return []
        segs = {q: secrets.token_hex(16) for q in nomes}
        with self.trava:
            self._gravar({**self.dados(), **{s: {"assunto": assunto, "dado": dado, "qual": q, "ate": ate, "logins": logins} for q, s in segs.items()}})
        self._ouvindo()
        return [{"action": f"CORRERIA_BOTAO_{segs[q]}", "title": t} for q, t in nomes.items()]

    def tirar(self, assunto, dado):
        """Esse aviso já teve a resposta: nenhum botão dele vale mais."""
        with self.trava:
            d = self.dados()
            fica = {s: b for s, b in d.items() if (b["assunto"], b["dado"]) != (assunto, dado)}
            if fica != d:
                self._gravar(fica)

    def esquecer(self):
        """O Começar do zero."""
        with self.trava:
            self._gravar({})

    # ---- a escuta
    def _ouvindo(self, limite=8):
        """De pé antes de o aviso sair: sem ela, o toque se perderia."""
        with self.trava:
            if not self.linha or not self.linha.is_alive():
                self.linha = threading.Thread(target=self._laco, daemon=True)
                self.linha.start()
        return self.pronto.wait(limite)

    def retomar(self):
        """O app abriu de novo com um botão que ainda vale."""
        if self.dados() and not (self.linha and self.linha.is_alive()):
            self._ouvindo(0)

    def _laco(self):
        calado = False
        while True:
            try:
                self.ouvir(self.pronto.set, self.responder, lambda: bool(self.dados()))
                calado = False
            except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciou: liga de novo)
                if not calado:
                    self.log("Botões do celular: a conexão com o Home Assistant caiu:", repr(e))
                calado = True
                self.dormir(4)
            self.pronto.clear()
            with self.trava:
                if not self.dados():
                    self.linha = None
                    return
            self.dormir(1)

    def responder(self, evento):
        """Um toque num botão de aviso (o evento do Home Assistant). True quando ele valeu; qualquer outro não faz nada."""
        dados, contexto = (evento.get(k) if isinstance(evento.get(k), dict) else {} for k in ("data", "context"))
        acao = ACAO.fullmatch(str(dados.get("action") or ""))
        if not acao:
            return False
        with self.trava:
            b = self.dados().get(acao[1])
            if not b:
                return False
            quem = b["logins"].get(str(contexto.get("user_id") or ""))
            if not isinstance(quem, dict):
                self.log("Botões do celular: o toque veio de outro login do Home Assistant e não vale.")
                return False
            self.tirar(b["assunto"], b["dado"])
        threading.Thread(target=self._fazer, args=(b, quem), daemon=True).start()  # quem ouve o Home Assistant segue ouvindo
        return True

    def _fazer(self, b, quem):
        try:
            self.fazer[b["assunto"]](b["dado"], b["qual"], quem)
        except Exception as e:  # noqa: BLE001
            self.log(f"Botões do celular ({b['assunto']}):", repr(e))
