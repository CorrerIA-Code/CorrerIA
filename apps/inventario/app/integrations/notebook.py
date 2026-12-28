"""Mandar um anexo para o Gemini Notebook, pelo CorrerIA."""
import os
import shutil

from data import backup, clean, files, restore, store
from helpers import dates
from integrations import apps as integrations_apps
from services import attachments as services_attachments
import settings

# -- Mandar ao Gemini Notebook: o CorrerIA, conectado (o estado.json dele), leva o que fica na pasta de entrada daqui
NB_ESTADO_ARQ = os.environ.get("INV_NOTEBOOK") or os.path.join(os.path.dirname(settings.SHARE_DIR.rstrip("/")), "correria", "notebook", "estado.json")
NB_ENTRADA = os.path.join(settings.SHARE_DIR, "notebook", "entrada")
_nb_cache = {"mtime": None, "valor": {}}


def nb_estado() -> dict:
    """O estado.json do CorrerIA, lido de novo só quando muda; sem ele (ou estragado), {}."""
    try:
        mt = os.path.getmtime(NB_ESTADO_ARQ)
    except OSError:
        _nb_cache.update(mtime=None, valor={})
        return {}
    if mt != _nb_cache["mtime"]:
        v = files.read_json_ok(NB_ESTADO_ARQ, {})
        _nb_cache.update(mtime=mt, valor=v if isinstance(v, dict) else {})
    return _nb_cache["valor"]


def nb_conectado() -> bool:
    return integrations_apps.correria_enabled() and nb_estado().get("conectado") is True


def nb_status(file: str) -> dict | None:
    """Como foi o envio do anexo: {estado: fila|enviado|repetido|erro, em, motivo}; None: nunca mandado."""
    slug = file.rsplit(".", 1)[0]
    if os.path.exists(os.path.join(NB_ENTRADA, file)):
        return {"estado": "fila"}
    u = (nb_estado().get("ultimo") or {}) if isinstance(nb_estado().get("ultimo"), dict) else {}
    st = u.get(f"inventario/{slug}")
    if isinstance(st, dict) and st.get("estado") in ("enviado", "repetido", "erro"):
        return {"estado": st["estado"], "em": str(st.get("em") or "")[:40], "motivo": " ".join(str(st.get("motivo") or "").split())[:200]}
    return None


def nb_info() -> dict:
    """Para a tela: conectado e o status de cada anexo já mandado."""
    if not services_attachments.anexos_enabled():
        return {"conectado": False, "envios": {}}
    with store.STORE.lock:
        mandados = [a["file"] for i in store.STORE.data["items"] + store.STORE.sold() for a in clean.clean_anexos(i.get("anexos")) if a.get("nb")]
    return {"conectado": nb_conectado(), "envios": {f: s for f in mandados if (s := nb_status(f))}}


def nb_mandar(iid: str, file: str) -> dict:
    """POST /api/items/<id>/anexos/<file>/notebook: copia o anexo para share/inventario/notebook/entrada/<slug>.<ext> com o
    <slug>.json ({titulo, app, pedido_em}); o CorrerIA manda, apaga e diz como foi no estado.json dele."""
    if not services_attachments.anexos_enabled():
        raise settings.ApiError(409, "Os anexos estão desligados. Para usar, ligue Anexos em Mais › Configurações › Opções.")
    if not nb_conectado():
        raise settings.ApiError(409, "O Gemini Notebook não está conectado: ligue o CorrerIA aqui e conecte em CorrerIA › Integrações › Gemini Notebook.")
    it, a = services_attachments.anexo_achar(iid, file)
    if not backup.share_available():
        raise settings.ApiError(500, restore.SEM_SHARE)
    os.makedirs(NB_ENTRADA, exist_ok=True)
    slug = file.rsplit(".", 1)[0]
    quando = dates.now_iso()
    titulo = f"{' '.join(str(it.get('name') or '').split())[:120]} — {a['nome']}"
    files.write_json_atomic(os.path.join(NB_ENTRADA, f"{slug}.json"), {"titulo": titulo, "app": "inventario", "pedido_em": quando})
    alvo = os.path.join(NB_ENTRADA, file)  # o .json antes do arquivo: quando ele aparece, o título já está lá
    shutil.copyfile(os.path.join(settings.ANEXOS_DIR, file), alvo + ".tmp")
    os.replace(alvo + ".tmp", alvo)
    store.STORE.marca_nb(iid, file, quando)
    return {"status": {"estado": "fila"}, "rev": store.STORE.data["rev"]}
