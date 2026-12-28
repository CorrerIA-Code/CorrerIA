"""As versões anteriores."""
from shared import banco
import os
import re
import time
from datetime import datetime

from data import config, documents, files as data_files
import settings
import state

# ---------- versões anteriores do config.json ----------
_versao = {"ultima": 0.0}
MOTIVOS_VERSAO = {"auto": "automática", "importar": "antes de importar", "restaurar": "antes de restaurar", "limpar": "antes de limpar a lista",
                  "zerar": "antes de começar do zero", "antiga": "de quando o app estava numa versão antiga"}


# a revisão completa: os arquivos que o Começar do zero e o restaurar apagam ou trocam vão junto na versão feita antes deles, em "_dados"
DADOS_COPIA = ("ofertas.json", "comparacoes.json", "precos_dia.json", "pagos.json", "gastos.json", "combustivel_mes.json", "baixou.json")
# A nota das lojas e as que não respondem saem junto, sem ir na cópia: o app volta a saber sozinho 1.153.6: e o que o InventarIA disse por último,
# com o que espera por ele; E desde quando existe o site de cada loja
SAI_NO_ZERO = ("reclame_aqui.json", "sites_desde.json", "mudas.json", "inventario-lido.json", "inventario-fila.json", "inventario-feitos.json", "alergenos.json", "cmed.db", "cmed.json")


def guardar_versao(motivo="auto", forcar=False):
    if not documents.BANCO.existe("config") or (not forcar and time.time() - _versao["ultima"] < settings.INTERVALO_VERSAO):
        return None
    if config.dados_nao_abriram():  # a cópia do que não abre já está ao lado dele; aqui, ela seria uma versão que também não abre
        for arq in (["economia.db"] if os.path.exists(documents.BANCO.arquivo) else DADOS_COPIA) if motivo in ("zerar", "restaurar") else ():
            if os.path.exists(os.path.join(settings.DATA, arq)):  # os outros, que vão ser trocados, também ao lado
                config._guardar_ruim(os.path.join(settings.DATA, arq), "vai ser trocado, sem uma versão de antes")
        return None
    motivo = motivo if motivo in MOTIVOS_VERSAO else "auto"
    os.makedirs(settings.VERSOES, exist_ok=True)
    nome = f"config-{datetime.now().strftime('%Y%m%d-%H%M%S')}-{motivo}.json"
    cfg = config._abrir_config()
    if motivo in ("zerar", "restaurar"):
        cfg["_dados"] = {arq: data_files.ler_json(os.path.join(settings.DATA, arq)) for arq in DADOS_COPIA}
    data_files.gravar_json(os.path.join(settings.VERSOES, nome), cfg)
    _versao["ultima"] = time.time()
    # a revisão completa de 9/12 (PADROES.md, Versões anteriores): as automáticas e as de antes de uma mudança contam à
    # parte, MAX_VERSOES de cada; uma automática nunca tira a de antes de importar, restaurar ou começar do zero
    # 1.173.5: e as de antes de limpar a lista também à parte. Limpar a lista não pede quem administra, e três seguidas tiravam as
    # de antes de importar, restaurar ou começar do zero
    grupo = next((g for g in ("-auto.json", "-limpar.json") if nome.endswith(g)), "")
    for velho in sorted(f for f in os.listdir(settings.VERSOES) if f.endswith(".json")
                        and (f.endswith(grupo) if grupo else not f.endswith(("-auto.json", "-limpar.json"))))[:-settings.MAX_VERSOES]:
        try:
            os.remove(os.path.join(settings.VERSOES, velho))
        except OSError:
            pass
    return nome


def listar_versoes():
    if not os.path.isdir(settings.VERSOES):
        return []
    out = []
    for nome in sorted((f for f in os.listdir(settings.VERSOES) if re.match(r"^config-\d{8}-\d{6}-[a-z]+\.json$", f)), reverse=True):
        d = data_files.ler_json(os.path.join(settings.VERSOES, nome))
        if not isinstance(d, dict):  # a que não abre não serve para voltar
            continue
        m = re.match(r"^config-(\d{8})-(\d{6})-([a-z]+)\.json$", nome)
        quando = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S").isoformat()
        out.append({"nome": nome, "quando": quando, "motivo": MOTIVOS_VERSAO.get(m.group(3), m.group(3)),
                    "itens": len([i for i in (d.get("lista") or []) if config.nome_item(i)]), "cep": d.get("cep")})
    return out


def restaurar_versao(nome):
    if not re.match(r"^config-\d{8}-\d{6}-[a-z]+\.json$", str(nome or "")):
        raise settings.ErroBusca("Versão não encontrada.")
    d = data_files.ler_json(os.path.join(settings.VERSOES, nome))
    if not isinstance(d, dict):
        raise settings.ErroBusca("Versão não encontrada.")
    dados = d.pop("_dados", None)  # a versão de antes do Começar do zero ou de restaurar: os outros dados voltam como eram
    with state._cfg_trava:
        guardar_versao("restaurar", forcar=True)
        d["rev"] = config._rev_atual()
        novo = _restaurar(d, {arq: dados.get(arq) for arq in DADOS_COPIA} if isinstance(dados, dict) else None)
    settings.log(f"versão restaurada: {nome}")
    return novo


def _restaurar(cfg, dados):
    try:
        return config.gravar_config(cfg, troca=True, dados=dados)
    except (OSError, banco.Estragou) as e:
        raise settings.ErroBusca(settings.com_motivo(settings.SEM_RESTAURAR, e)) from e
