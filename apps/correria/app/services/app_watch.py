"""Meia hora seguida sem resposta de um app que respondia → um aviso no sino do Home Assistant, que sai sozinho quando o app volta. O
servidor pergunta a cada 5 minutos e entrega aqui quem respondeu.

Reiniciar, atualizar ou parar para o backup leva menos que isso, e abrir o CorrerIA recomeça a conta: nada disso avisa. O tempo é o do
relógio que só anda para a frente (o do Raspberry pula quando acerta a hora). O arquivo, fora do backup, guarda quem já respondeu e quem
já foi avisado: um app que não voltou depois de o aparelho reiniciar também avisa, e a mesma parada não avisa duas vezes."""
import threading
import time
from datetime import datetime

from ai import central as C
from shared import safe_files

STOPPED_SEC = 30 * 60


def text(name, since):
    """A frase do aviso; desde: a hora da primeira vez sem resposta (HH:MM)."""
    return f"O {name} não responde desde {'a' if since.startswith('01:') else 'as'} {since}. Abra Configurações › Aplicativos e veja se está ligado."


class AppWatcher:
    def __init__(self, file, log=print, clock=time.monotonic, now=datetime.now):
        self.file, self.log, self.clock, self.now = file, log, clock, now
        self.without = {}  # app -> (o relógio, a hora) da primeira vez sem resposta desta parada
        self.lock = threading.Lock()

    def _read(self):
        """{ligados: quem já respondeu, avisados: {app: desde}}, só com o que vale (o arquivo pode ter estragado)."""
        d = safe_files.read_dict(self.file)
        lig, av = d.get("ligados"), d.get("avisados")
        return {"ligados": sorted({x for x in lig if isinstance(x, str)}) if isinstance(lig, list) else [],
                "avisados": {str(k): str(v) for k, v in av.items()} if isinstance(av, dict) else {}}

    def _write(self, d, before):
        if d != before:
            try:
                C._write_json(self.file, d)
            except OSError as e:
                self.log("Módulos parados: não consegui guardar:", e)

    def check(self, responses, create, remove):
        """respostas: {app: (o nome, respondeu)} dos apps com a opção CorrerIA ligada. criar(app, texto) põe o aviso no sino e
        tirar(app) tira; cada um diz se o Home Assistant aceitou, e o que não foi aceito fica para a próxima volta."""
        with self.lock:
            before = self._read()
            enabled, notified_items = set(before["ligados"]), dict(before["avisados"])
            for app, (name, answered) in responses.items():
                if answered:
                    self.without.pop(app, None)
                    enabled.add(app)
                    if app in notified_items and remove(app):
                        self.log(f"{name}: voltou a responder")
                        del notified_items[app]
                    continue
                since, hour = self.without.setdefault(app, (self.clock(), self.now().strftime("%H:%M")))
                if app in enabled and app not in notified_items and self.clock() - since >= STOPPED_SEC and create(app, text(name, hour)):
                    self.log(f"{name}: sem resposta desde {hour}, avisado no sino")
                    notified_items[app] = hour
            for app in (set(self.without) | enabled | set(notified_items)) - set(responses):  # a opção CorrerIA foi desligada no app
                self.without.pop(app, None)
                enabled.discard(app)
                if app in notified_items and remove(app):
                    del notified_items[app]
            self._write({"ligados": sorted(enabled), "avisados": notified_items}, before)

    def stop(self, remove):
        """A chave foi desligada: os avisos saem do sino, e a conta recomeça quando ela voltar."""
        with self.lock:
            self.without.clear()
            before = self._read()
            self._write({"ligados": before["ligados"], "avisados": {a: h for a, h in before["avisados"].items() if not remove(a)}}, before)
