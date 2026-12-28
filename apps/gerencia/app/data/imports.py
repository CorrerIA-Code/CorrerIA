"""Importar: o .zip ou o .json do Exportar, e as fotos dos investimentos."""
import base64
import io
import json
import os
import secrets
import time
import zipfile
import zlib
from datetime import datetime

from data import house, store
from integrations import apps
import settings
from shared import seguranca

# ---------------------------------------------------------------- importar

def _ler_zip(corpo):
    """O gerencia.json de um .zip do Exportar ou de um backup, com as fotos gravadas em /data/fotos.
    Os erros da família, como o ler_pacote do OdisseIA: sem o fim do .zip, INCOMPLETO; o que abre e não lê (o CRC,
    o deflate, o JSON), DANIFICADO; sem o .json, NAO_E_BACKUP; a senha e a compressão que o zipfile não lê, os delas."""
    try:
        z = zipfile.ZipFile(io.BytesIO(corpo))
    except (zipfile.BadZipFile, OSError) as e:
        raise ValueError(settings.INCOMPLETO) from e
    try:
        with z:
            alvo = next((n for n in z.namelist() if n.endswith("gerencia.json")), None)
            alvo = alvo or next((n for n in z.namelist() if n.endswith(".json")), None)
            if not alvo:
                raise ValueError(settings.NAO_E_BACKUP)
            fotos = [n for n in dict.fromkeys(z.namelist()) if n.startswith("fotos/") and settings.RE_FOTO.fullmatch(os.path.basename(n))]
            # o tamanho de tudo aberto, antes de ler: o zipfile nunca lê além do que o arquivo diz, e o que diz menos falha no CRC
            if sum(z.getinfo(n).file_size for n in [alvo, *fotos]) > settings.MAX_ABERTO:
                raise ValueError(f"O arquivo passa de {settings.MAX_ABERTO // 1048576} MB depois de aberto, o máximo para importar.")
            novo = seguranca.json_de_fora(z.read(alvo).decode("utf-8-sig"))
            os.makedirs(settings.FOTOS, exist_ok=True)
            for n in fotos:
                with open(os.path.join(settings.FOTOS, os.path.basename(n)), "wb") as f:
                    f.write(z.read(n))
    except NotImplementedError as e:  # antes do RuntimeError, que é a classe dele
        raise ValueError(settings.COMPACTADO) from e
    except RuntimeError as e:  # o zipfile pede a senha
        raise ValueError(settings.COM_SENHA) from e
    except (zipfile.BadZipFile, zlib.error, EOFError, KeyError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise ValueError(settings.DANIFICADO) from e
    return novo


def importar(corpo, nome):
    nome = (nome or "").lower()
    if corpo[:2] == b"PK" or nome.endswith(".zip"):
        novo = _ler_zip(corpo)
    else:
        try:
            novo = seguranca.json_de_fora(corpo.decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValueError(settings.NAO_E_BACKUP) from e
    if not isinstance(novo, dict) or not isinstance(novo.get("investimentos"), list):
        raise ValueError(settings.NAO_E_BACKUP)
    with store.TRAVA:
        atual = store.ler()
        antes = apps.publicado_antes(atual)
        store.guardar_versao("antes-de-importar", forcar=True)
        d = house.normalizar(novo)
        d["rev"] = atual["rev"] + 1
        store.salvar(d, versao=False, por_cima=True)
    apps.publicar_se_mudou(antes, d)
    return d


# ---------------------------------------------------------------- fotos dos investimentos

def fotos_usadas(d):
    usadas = set()
    for inv in d.get("investimentos", []):
        for f in inv.get("fotos") or []:
            if isinstance(f, str) and settings.RE_FOTO.fullmatch(f):
                usadas.add(f)
    return usadas


def salvar_foto(corpo):
    b64 = str(corpo.get("jpg") or "")
    if b64.startswith("data:"):
        b64 = b64.split(",", 1)[-1]
    try:
        raw = base64.b64decode(b64, validate=True)
    except (ValueError, TypeError):
        raise ValueError("Imagem inválida.") from None
    if len(raw) < 200 or raw[:2] != b"\xff\xd8":
        raise ValueError("Envie a imagem em JPG.")
    if len(raw) > 8 * 1024 * 1024:
        raise ValueError("Imagem grande demais.")
    os.makedirs(settings.FOTOS, exist_ok=True)
    nome = f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(3)}.jpg"
    tmp = os.path.join(settings.FOTOS, nome + ".tmp")
    with open(tmp, "wb") as f:
        f.write(raw)
    os.replace(tmp, os.path.join(settings.FOTOS, nome))
    return {"arquivo": nome}


def limpar_fotos(d, dias=7):
    """Apaga imagens que nenhum investimento usa há mais de uma semana (as versões anteriores podem voltar a usar)."""
    if not os.path.isdir(settings.FOTOS):
        return
    usadas = fotos_usadas(d)
    for n in os.listdir(settings.FOTOS):
        p = os.path.join(settings.FOTOS, n)
        if settings.RE_FOTO.fullmatch(n) and n not in usadas and time.time() - os.path.getmtime(p) > dias * 86400:
            try:
                os.remove(p)
            except OSError:
                pass
