"""As versões anteriores do inventário."""
import os
import time
from datetime import datetime

from data import files, store
from helpers import dates
import settings
from shared import arquivos


class Historico:
    def snapshot_if_due(self, force=False, reason="auto"):
        if self.ruim or not store.BANCO.existe("inventario"):  # o que não abre não vira versão
            return
        now = time.time()
        if not force and now - self.last_snapshot < settings.HISTORY_EVERY:
            return
        # a cópia de agora há pouco já tem tudo (ex. o backup de segurança logo antes de importar)
        if force and now - self.last_snapshot < 5 and self.snap_rev is not None and self.snap_rev == self.data.get("rev"):
            return
        try:
            texto = store.BANCO.texto("inventario")  # em JSON, como as versões de sempre
        except ValueError:  # o que não abre não vira versão
            return
        name = store.nome_da_versao()
        tmp = os.path.join(settings.HISTORY_DIR, f".{name}.tmp")
        try:
            with open(tmp, "w", encoding="utf-8") as f:  # grava e só depois dá o nome: desligar no meio não deixa uma versão cortada
                f.write(texto)
            os.replace(tmp, os.path.join(settings.HISTORY_DIR, name))
        except OSError:  # o disco cheio: a cópia pela metade não fica
            arquivos.apagar(tmp)
            raise
        self.last_snapshot = now
        self.snap_rev = self.data.get("rev")  # fora do save, o rev da memória é o do arquivo (o save sobe e grava junto)
        if reason != "auto":
            reasons = files.read_json_ok(os.path.join(settings.HISTORY_DIR, settings.HISTORY_REASONS), {}) or {}
            reasons[name] = reason
            files.write_json_atomic(os.path.join(settings.HISTORY_DIR, settings.HISTORY_REASONS), reasons)
        self.prune_history()

    def prune_history(self):
        # As automáticas e as de antes de uma mudança (com o motivo em motivos.json) contam à parte, HISTORY_KEEP de cada: as automáticas nunca tiram
        # a de antes de importar
        path = os.path.join(settings.HISTORY_DIR, settings.HISTORY_REASONS)
        reasons = files.read_json_ok(path, {}) or {}
        todas = self.history_list(details=False)
        for antes in (False, True):
            grupo = [s for s in todas if (reasons.get(s["name"], "auto") != "auto") == antes]
            for old in grupo[settings.HISTORY_KEEP:]:
                try:
                    os.unlink(os.path.join(settings.HISTORY_DIR, old["name"]))
                except OSError:
                    pass
        keep = {k: v for k, v in reasons.items() if os.path.exists(os.path.join(settings.HISTORY_DIR, k))}
        if keep != reasons:
            try:
                files.write_json_atomic(path, keep)
            except OSError:  # o disco cheio: a lista se arruma na próxima vez (e o app abre)
                pass

    def history_list(self, details=True):
        try:
            names = [n for n in os.listdir(settings.HISTORY_DIR) if settings.HISTORY_NAME.fullmatch(n)]
        except FileNotFoundError:
            return []
        reasons = (files.read_json_ok(os.path.join(settings.HISTORY_DIR, settings.HISTORY_REASONS), {}) or {}) if details else {}
        out = []
        for n in sorted(names, key=dates.history_order, reverse=True):
            p = os.path.join(settings.HISTORY_DIR, n)
            info = {"name": n, "size": os.path.getsize(p), "date": datetime.fromtimestamp(os.path.getmtime(p)).astimezone().isoformat(timespec="seconds")}
            if details:  # só as 3 últimas existem: dá para abrir cada uma e contar
                try:
                    snap = files.read_json(p, {}) or {}
                except (ValueError, OSError):
                    snap = None  # cópia cortada: aparece na lista, sem a contagem
                ok = isinstance(snap, dict)
                info.update(items=len(snap.get("items") or []) if ok else None, rooms=len(snap.get("rooms") or []) if ok else None,
                            reason=reasons.get(n, "auto"))
            out.append(info)
        return out
