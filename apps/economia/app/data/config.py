"""A configuração da casa: abrir, voltar de um arquivo que não abre e gravar com a revisão nova."""
import contextlib
import os
import time

from data import documents, files as data_files, versions
from helpers import dates
from integrations import correria_economia as correria, inventory, purchases
from services import price_history, restock
import settings
from shared import safe_files
from stores import home_mark

# ---------- configuração com revisão ----------
def normalize_default_lists(cfg):
    """Havendo listas prontas, exatamente uma fica marcada como padrão, e o item sem lista nenhuma vai para ela. Sem nenhuma, a lista da casa é uma só: a
    antiga chave Listas (opcoes.listas) só repete isso, para quem ainda a lê."""
    if not isinstance(cfg, dict):
        return
    all_lists = cfg.get("listas")
    if not isinstance(all_lists, list):
        return
    valid = [x for x in all_lists if isinstance(x, dict) and x.get("id") and x.get("nome")]
    if not valid:
        if isinstance(cfg.get("opcoes"), dict):
            cfg["opcoes"].pop("listas", None)
        return
    chosen = next((x for x in valid if x.get("padrao") is True), None) or valid[0]
    for x in valid:
        if x is chosen:
            x["padrao"] = True
        else:
            x.pop("padrao", None)
    for item in cfg.get("lista") or []:
        if isinstance(item, dict) and not any(x in {v["id"] for v in valid} for x in item.get("listas") or []):
            item["listas"] = [chosen["id"]]
    if not isinstance(cfg.get("opcoes"), dict):
        cfg["opcoes"] = {}
    cfg["opcoes"]["listas"] = True


def default_list(cfg):
    """Devolve a lista pronta padrão (ou a primeira, para nunca ficar sem padrão)."""
    all_lists = [x for x in (cfg or {}).get("listas") or [] if isinstance(x, dict) and x.get("id") and x.get("nome")]
    if not all_lists:
        return None
    return next((x for x in all_lists if x.get("padrao") is True), None) or all_lists[0]


# Os dados que existem e não abrem (a luz que caiu, o cartão com defeito) não podem ser lidos como uma casa vazia: a gravação seguinte
# apagaria a lista, a Reposição, os cupons e o CEP. A cópia deles fica ao lado (.ruim-AAAAMMDD-HHMMSS, que nada apaga), a versão anterior
# mais nova que abre vira a de agora, e a tela conta (o voltou.json, até alguém tocar em Entendi). Sem nenhuma versão boa, DID_NOT_OPEN fica
# marcado: nada é gravado por cima até restaurar, importar ou começar do zero, e os outros apps recebem o erro, não uma lista vazia.
CAME_BACK_PATH = os.path.join(settings.DATA, "voltou.json")
DID_NOT_OPEN = {}  # {"visto": (data, tamanho)} do config.json que não abriu e já foi procurado nas versões
DID_NOT_OPEN_TXT = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."
# O mesmo com o banco (economia.db.ruim-…): o config volta ao mais novo entre as versões anteriores e a cópia do dia (economia-copia.db); os outros
# dados que não abrem, à cópia do dia ou, sem ela, recomeçam vazios


class UnreadableData(settings.SearchError):
    """Gravar por cima de um config.json que não abriu."""

    def __init__(self):
        super().__init__(DID_NOT_OPEN_TXT)


def _store_bad(full_path, why):
    return bool(safe_files.store_bad(full_path, why, settings.log))


def _open_config():
    """O config.json num dicionário; ValueError quando ele não é um objeto JSON inteiro (cortado, vazio, outra coisa)."""
    for k in range(5):
        try:
            return documents.DATABASE.read("config")
        except FileNotFoundError:
            raise
        except OSError:  # outro programa com o arquivo na mão (o antivírus do Windows): de novo, por um instante
            if k == 4:
                raise
            time.sleep(0.05)
    return None


def raw_config():
    """O config como está gravado; {} quando ele não existe. O que existe e não abre: o _rollback_version."""
    stamp = documents.DATABASE.stamp()
    try:
        v = _open_config()
    except FileNotFoundError:
        v = {}
    except (OSError, ValueError):
        return _rollback_version()
    _CEP.update(carimbo=stamp, cep=v.get("cep"))
    if DID_NOT_OPEN:
        DID_NOT_OPEN.clear()
    return v


# O que a tela aberta pergunta de 45 em 45 segundos, do config da última leitura boa: (o carimbo do banco, a revisão, o CorrerIA ligado)
_GLANCE = {"last": (None, 0, False)}


_CEP = {"carimbo": None, "cep": None}  # o da última leitura boa


def home_cep():
    """O CEP gravado agora, sem ler o config quando o banco é o mesmo da última vez."""
    stamp = documents.DATABASE.stamp()
    return _CEP["cep"] if stamp is not None and stamp == _CEP["carimbo"] else raw_config().get("cep")


def uses_correria(cfg):
    """Usar com o CorrerIA: o que a casa escolheu ou, sem escolha, ligado quando há um CorrerIA na casa."""
    chosen = (cfg or {}).get("correria")
    return chosen if isinstance(chosen, bool) else os.path.exists(os.path.join(settings.SHARE_HOME, "correria", "central.json"))


def glance():
    """(a revisão, o CorrerIA ligado), sem ler o config quando o banco é o mesmo da última vez. O que mudou é lido inteiro, e é assim que a tela fica
    sabendo que ele não abriu."""
    stamp, last = documents.DATABASE.stamp(), _GLANCE["last"]  # antes de ler: o que mudar no meio é lido de novo
    if stamp is None or stamp != last[0] or DID_NOT_OPEN:
        cfg = raw_config()
        last = _GLANCE["last"] = (None if DID_NOT_OPEN else stamp, int(cfg.get("rev") or 0), uses_correria(cfg))
    return last[1:]


def data_did_not_open():
    raw_config()
    return bool(DID_NOT_OPEN)


def _rollback_version():
    """O config.json que existe e não abriu: a versão anterior mais nova que abre, já gravada no lugar dele, ou {} (e aí nada
    é gravado por cima)."""
    with safe_files.lock(settings.CONFIG):
        try:
            v = _open_config()  # outro pedido, ao mesmo tempo, já voltou
            DID_NOT_OPEN.clear()
            return v
        except FileNotFoundError:
            DID_NOT_OPEN.clear()
            return {}
        except OSError as e:  # o cartão não leu desta vez: não é um arquivo estragado
            if not DID_NOT_OPEN:
                settings.log(f"dados: não consegui ler o config.json ({e})")
            DID_NOT_OPEN.setdefault("visto", None)
            return {}
        except ValueError as e:
            error = e
        if os.path.exists(documents.DATABASE.file):
            if DID_NOT_OPEN.get("visto") != "banco":  # uma procura só; os outros dados seguem gravando nele, e a data não diz se este mudou
                _redo_database(error)
            try:
                v = _open_config()
            except (OSError, ValueError):
                return {}
            DID_NOT_OPEN.clear()
            return v
        st = os.stat(settings.CONFIG)
        seen = (st.st_mtime_ns, st.st_size)
        if DID_NOT_OPEN.get("visto") == seen:
            return {}  # já procurou
        DID_NOT_OPEN["visto"] = seen
        if not _store_bad(settings.CONFIG, f"não abriu ({error})"):
            return {}
        for x in versions.list_versions():
            try:
                d = data_files.read_json(os.path.join(settings.VERSIONS, x["nome"]))
                if not isinstance(d, dict):
                    continue
                d.pop("_dados", None)
                d["rev"] = _new_rev()
                data_files.write_json(settings.CONFIG, d)
                data_files.write_json(CAME_BACK_PATH, {"em": x["quando"], "versao": x["nome"]})
            except OSError as e:
                settings.log(f"dados: não consegui voltar à versão {x['nome']} ({e})")
                continue
            DID_NOT_OPEN.clear()
            # com a lista do Home Assistant, como na primeira vez: o que está lá e a versão não tem volta para a lista, em vez de
            # sair de lá como se alguém tivesse tirado
            safe_files.delete(settings.SYNC_FILE)
            settings.log(f"dados: o config.json voltou à versão {x['nome']}")
            return d
        settings.log("dados: nenhuma versão anterior do config.json abre; nada é gravado por cima até restaurar, importar ou começar do zero")
        return {}


def _redo(docs):
    """Um banco novo no lugar do de agora, com estes documentos; {}: não havia, e a cópia do dia não o traz de volta."""
    documents.DATABASE.redo(docs)
    price_history._WRITE_OFFS.update(m=None, de={})
    for n in [n for n, d in docs.items() if not d]:
        with contextlib.suppress(OSError, ValueError):
            documents.DATABASE.delete(n)


def _redo_database(error):
    """O banco que não abre, ou um pedaço dele. O que ainda se lê continua. O config volta ao mais novo que há dele, numa versão
    anterior ou na cópia do dia; sem nenhum que abra, nada muda, e o DID_NOT_OPEN fica marcado. Os outros ficam como na cópia do dia."""
    with documents.DATABASE.lock:
        good_items, bad, back = {}, [], None
        for n in documents.DOCS:
            try:
                good_items[n] = documents.DATABASE.read(n)
            except FileNotFoundError:
                good_items[n] = {}
            except OSError as e:  # o cartão não leu desta vez
                settings.log(f"dados: não consegui ler o banco ({e})")
                return
            except ValueError:
                bad.append(n)
        if "config" in bad:
            DID_NOT_OPEN["visto"] = "banco"
        if not _store_bad(documents.DATABASE.file, f"não abriu ({error})"):
            return None
        if "config" in bad:
            for at, v in documents.DATABASE.return_order([(x["quando"], x["nome"], x["motivo"] == versions.VERSION_REASONS["antiga"]) for x in versions.list_versions()]):
                try:
                    d = data_files.read_json(os.path.join(settings.VERSIONS, v)) if v else documents.DATABASE.from_backup("config")
                except (OSError, ValueError) as e:
                    settings.log(f"dados: não consegui voltar à {v or 'cópia do dia'} ({e})")
                    continue
                if isinstance(d, dict):
                    d.pop("_dados", None)
                    d["rev"] = _new_rev()
                    good_items["config"], back = d, {"em": at, "versao": v or "a cópia do dia"}
                    break
            if not back:
                settings.log("dados: nenhuma versão anterior abre; nada é gravado por cima até restaurar, importar ou começar do zero")
                return
        try:
            if back:
                data_files.write_json(CAME_BACK_PATH, back)  # antes de refazer: desligar no meio não tira o aviso
            _redo(good_items)
        except (OSError, ValueError) as e:
            if back:
                forget_return()
            settings.log(f"dados: não consegui refazer o banco ({e})")
            return
        if back:
            DID_NOT_OPEN.clear()
            safe_files.delete(settings.SYNC_FILE)  # como no _rollback_version
        settings.log(f"dados: o banco foi refeito ({error})" + (f", de volta ao de {back['em']}" if back else ""))
    return None


def open_datastore():
    """Ao ligar, os arquivos de antes passam para o banco (na primeira vez), e um banco com um defeito que ainda deixa ler é refeito."""
    if data_did_not_open():
        return None
    try:
        bad = documents.DATABASE.check()
    except OSError as e:  # não deu para olhar agora
        settings.log(f"Banco: sem a conferência ({e})")
        return
    if bad:
        _redo_database(bad)
    return None


def download_database():
    """Dados › Exportar › Banco de dados (SQLite): uma cópia do economia.db, sem as chaves (que nunca ficam nele)."""
    if data_did_not_open():
        raise UnreadableData()
    return documents.DATABASE.download()


def _new_rev():
    """Uma revisão maior que a de qualquer página aberta (a do arquivo que não abriu não se sabe): os segundos de agora."""
    return int(time.time())


def _current_rev():
    cfg = load_config()
    return _new_rev() if DID_NOT_OPEN else int(cfg.get("rev") or 0)


def notice_data(read=True):
    """O que a tela conta do arquivo dos dados que estragou: {nao_abriu}, {voltou: de quando é a versão} ou {}. read=False: quem chama acabou de ler o config."""
    if data_did_not_open() if read else DID_NOT_OPEN:
        return {"nao_abriu": True}
    v = data_files.read_json(CAME_BACK_PATH)
    return {"voltou": str(v["em"])} if isinstance(v, dict) and v.get("em") else {}


def forget_return():
    """O Entendi do aviso, ou os dados trocados por outros (Importar, Restaurar, Começar do zero)."""
    safe_files.delete(CAME_BACK_PATH)


def load_config():
    cfg = raw_config()
    normalize_default_lists(cfg)
    return cfg


def _put_or_remove(doc, d):
    if d:
        documents.DATABASE.write(doc, d)
    else:
        documents.DATABASE.delete(doc)


def _replace_all(cfg, data=None):
    """O config e, no restaurar e no começar do zero, os outros dados ({arquivo: o que entra, ou None: sai}), tudo ou nada: num banco
    novo, que só então toma o lugar do de agora. O que não vem em dados continua como está."""
    new_ones = {**{documents.OF_BANK[a]: documents._cleaned(d) if isinstance(d, dict) else {} for a, d in (data or {}).items()}, "config": documents._cleaned(cfg)}
    with documents.DATABASE.lock:
        if os.path.exists(documents.DATABASE.file):
            for n in documents.DOCS:
                if n not in new_ones:
                    try:
                        new_ones[n] = documents.DATABASE.read(n)
                    except FileNotFoundError:
                        new_ones[n] = {}
                    except ValueError:  # fica como na cópia do dia
                        pass
            _redo(new_ones)
        else:  # uma casa nova, ou os dados que não passaram para o banco: um por um
            before = {}
            try:
                for n, d in new_ones.items():
                    if n != "config":  # por último: se ele não grava, os outros voltam
                        try:
                            before[n] = documents.DATABASE.read(n)
                        except (FileNotFoundError, ValueError):
                            before[n] = {}
                        _put_or_remove(n, d)
                documents.DATABASE.write("config", new_ones["config"])
            except BaseException:
                for n, d in before.items():
                    try:
                        _put_or_remove(n, d)
                    except (OSError, ValueError) as e:
                        settings.log(f"não deu para voltar o {documents.DOCS[n]['arquivo']}: {e}")
                raise
            price_history._WRITE_OFFS.update(m=None, de={})


def write_config(cfg, by=None, swap=False, data=None):
    """Grava com a revisão nova. por: quem mudou de fora da tela (o CorrerIA), para o aviso da página. troca: os dados inteiros
    vieram de outro lugar (restaurar, importar, começar do zero), o único jeito de gravar por cima de um que não abriu; dados: os
    outros que vão junto (o _replace_all)."""
    if not swap and data_did_not_open():
        raise UnreadableData()
    normalize_default_lists(cfg)
    home_mark.before_writing(cfg)
    if not restock.restock_enabled(cfg, "inventario"):
        inventory._inv_forget()
    cfg["rev"] = int(cfg.get("rev") or 0) + 1
    cfg.pop("mudou_por", None)
    if by:
        cfg["mudou_por"] = by
    cfg["atualizado_em"] = dates.now()
    if swap:
        _replace_all(cfg, data)
        home_mark.came_from_backup()
        forget_return()
    else:
        data_files.write_json(settings.CONFIG, cfg)
    DID_NOT_OPEN.clear()
    correria.correria_check(cfg)
    purchases.check_integration(cfg)
    return cfg


def name_of_item(i):
    return str((i.get("produto") if isinstance(i, dict) else i) or "").strip()


def item_qty(i):
    """Quantas unidades do item (Minha lista: o − e o + de cada item; 1 de começo, até 99)."""
    try:
        n = int(round(float(i.get("qtd")))) if isinstance(i, dict) and i.get("qtd") is not None else 1
    except (TypeError, ValueError):
        return 1
    return n if 1 <= n <= 99 else 1
