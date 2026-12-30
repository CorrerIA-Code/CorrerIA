"""Os botões dos avisos no celular que esperam a resposta por horas ou dias (o «Pôr na agenda?» dos e-mails). São as travas do approvals.py,
mas o botão continua valendo depois de o app reiniciar:

- cada botão tem um segredo (128 bits), diferente em cada celular, que só existe no aviso e em /data/botoes.json (fora do backup);
- só vale o toque do login da pessoa daquele celular (o context.user_id, que o Home Assistant põe);
- uma resposta por aviso: o primeiro toque que vale desliga os outros botões dele, em todos os celulares; o vencido não faz nada.

Quem usa registra em fazer[assunto] a função(dado, qual botão, a pessoa) e pede os botões com novos. A escuta do Home Assistant só fica
aberta enquanto há um botão que vale."""
import json
import re
import secrets
import threading
import time

from integrations import notebook
from shared import safe_files

ACTION = re.compile(r"CORRERIA_BOTAO_([0-9a-f]{32})")


class Buttons:
    """listen(pronto, chegou, segue): o ws_ha.ouvir do evento dos botões."""

    def __init__(self, file, *, listen, log=print, now=time.time, snooze=time.sleep):
        self.file, self.listen, self.log, self.now, self.snooze = file, listen, log, now, snooze
        self.make, self.d = {}, None
        self.lock, self.is_ready, self.row = threading.RLock(), threading.Event(), None

    # ---- o arquivo: {segredo: {assunto, dado, qual, ate, logins: {login: {id, nome}}}}
    def data(self):
        """Os que ainda valem."""
        with self.lock:
            if self.d is None:
                self.d = safe_files.read_dict(self.file)
            d, now = self.d, self.now()
        return {s: b for s, b in d.items() if isinstance(b, dict) and isinstance(b.get("ate"), (int, float)) and now < b["ate"]
                and isinstance(b.get("logins"), dict) and b.get("assunto") in self.make}

    def _write(self, d):
        self.d = d
        try:
            notebook.write_owner_only(self.file, json.dumps(d, ensure_ascii=False))
        except OSError as e:
            self.log("Botões do celular: não consegui guardar:", e)

    def new_ones(self, subject, datum, names, logins, until):
        """Os botões de um aviso para um celular (o actions dele), na ordem de nomes ({qual: o que está escrito}). logins: {o login do Home
        Assistant: {id, nome}} de quem usa o celular; sem nenhum, nenhum botão."""
        if not logins:
            return []
        secs_list = {q: secrets.token_hex(16) for q in names}
        with self.lock:
            self._write({**self.data(), **{s: {"assunto": subject, "dado": datum, "qual": q, "ate": until, "logins": logins} for q, s in secs_list.items()}})
        self._listening()
        return [{"action": f"CORRERIA_BOTAO_{secs_list[q]}", "title": t} for q, t in names.items()]

    def remove(self, subject, datum):
        """Esse aviso já teve a resposta: nenhum botão dele vale mais."""
        with self.lock:
            d = self.data()
            stays = {s: b for s, b in d.items() if (b["assunto"], b["dado"]) != (subject, datum)}
            if stays != d:
                self._write(stays)

    def forget(self):
        """O Começar do zero."""
        with self.lock:
            self._write({})

    # ---- a escuta
    def _listening(self, limit=8):
        """De pé antes de o aviso sair: sem ela, o toque se perderia."""
        with self.lock:
            if not self.row or not self.row.is_alive():
                self.row = threading.Thread(target=self._loop_run, daemon=True)
                self.row.start()
        return self.is_ready.wait(limit)

    def resume(self):
        """O app abriu de novo com um botão que ainda vale."""
        if self.data() and not (self.row and self.row.is_alive()):
            self._listening(0)

    def _loop_run(self):
        silenced = False
        while True:
            try:
                self.listen(self.is_ready.set, self.answer, lambda: bool(self.data()))
                silenced = False
            except Exception as e:  # noqa: BLE001 (o Home Assistant reiniciou: liga de novo)
                if not silenced:
                    self.log("Botões do celular: a conexão com o Home Assistant caiu:", repr(e))
                silenced = True
                self.snooze(4)
            self.is_ready.clear()
            with self.lock:
                if not self.data():
                    self.row = None
                    return
            self.snooze(1)

    def answer(self, event):
        """Um toque num botão de aviso (o evento do Home Assistant). True quando ele valeu; qualquer outro não faz nada."""
        data, context = (event.get(k) if isinstance(event.get(k), dict) else {} for k in ("data", "context"))
        action = ACTION.fullmatch(str(data.get("action") or ""))
        if not action:
            return False
        with self.lock:
            b = self.data().get(action[1])
            if not b:
                return False
            who = b["logins"].get(str(context.get("user_id") or ""))
            if not isinstance(who, dict):
                self.log("Botões do celular: o toque veio de outro login do Home Assistant e não vale.")
                return False
            self.remove(b["assunto"], b["dado"])
        threading.Thread(target=self._make, args=(b, who), daemon=True).start()  # quem ouve o Home Assistant segue ouvindo
        return True

    def _make(self, b, who):
        try:
            self.make[b["assunto"]](b["dado"], b["qual"], who)
        except Exception as e:  # noqa: BLE001
            self.log(f"Botões do celular ({b['assunto']}):", repr(e))
