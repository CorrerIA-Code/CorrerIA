"""Os dados no banco: gravar, ler e o que fazer com o que não abre."""
from shared import database
import contextlib
import json
import os
import threading
from shared import usage_estimate

from services import data_panel as backups
from data import backup, conversation_store, message_log, row_database
import settings
from shared import safe_files
from shared.late_call import after


class _UsageInDatabase(usage_estimate.Usage):
    """O Uso da IA do usage_estimate.py, no banco."""

    def read(self):
        return read_json(self.file)

    def _store(self, u):
        _store_account(self.file, u)


USAGE = _UsageInDatabase(os.path.join(settings.DATA_DIR, "uso_ia.json"))  # Uso da IA: as chamadas da IA do WhatsApp e da tela
USAGE.options = after("services.config", "load_config")


def _of_data(full_path):
    """Um dos arquivos que vão no backup (copias.ARQUIVOS), na pasta dos dados."""
    return os.path.basename(full_path) in backups.FILES and os.path.dirname(os.path.abspath(full_path)) == os.path.abspath(settings.DATA_DIR)


# As conversas, as rondas e o Uso da IA moram no banco SQLite (database.py). O resto do código continua pedindo pelo nome do arquivo: o
# ler_json e o gravar_arquivo mandam para o banco os que estão aqui. As configurações e as IAs conectadas, com as chaves, ficam em arquivos
DOCS = {
    "conversas": {"arquivo": "conversas.json", "mapas": {"tela": "conversas_da_tela", "conversas": "conversas_do_whatsapp", "telegram": "conversas_do_telegram"}, "listas": {"registro": "registro"}, "principal": True},
    "conversas_da_tela": {"arquivo": "conversas_da_tela.json", "mapas": {"abertas": "conversas_abertas", "conversas": "conversas_guardadas", "mensagens": "conversas_mensagens"}},  # conversation_store.py
    "registro": {"arquivo": "registro.json", "mapas": {"linhas": "registro_linhas"}},  # message_log.py
    "rondas": {"arquivo": "rondas.json", "listas": {"historico": "rondas_feitas"}},
    "rondas_minhas": {"arquivo": "rondas_minhas.json", "mapas": {"rondas": "rondas_minhas"}},
    "ronda_pulos": {"arquivo": "ronda_pulos.json"},
    "uso_ia": {"arquivo": "uso_ia.json", "mapas": {"dias": "uso_ia_dias"}, "listas": {"ultimas": "uso_ia_ultimas"}},
    "custo_ia": {"arquivo": "custo_ia.json", "mapas": {"dias": "custo_ia_dias"}},
    "radio": {"arquivo": "radio.json", "listas": {"favoritas": "radios_favoritas"}},
    "rastreio": {"arquivo": "rastreio.json", "listas": {"encomendas": "encomendas_pelo_codigo"}},
    "paginas": {"arquivo": "paginas.json", "listas": {"paginas": "paginas_vigiadas"}},
    "assuntos": {"arquivo": "assuntos.json", "listas": {"assuntos": "assuntos_acompanhados", "novidades": "assuntos_novidades"}},
}
OF_BANK = {d["arquivo"]: n for n, d in DOCS.items()}
ROW_DOCS = {"conversas_da_tela", "registro"}  # os que crescem sem parar: lidos e gravados linha a linha (read_rows, change_rows)
VIEW_MODES = {
    "v_conversas": "SELECT json_extract(dados, '$.quem') AS quem, json_extract(dados, '$.id') AS conversa, json_extract(dados, '$.titulo') AS titulo, json_extract(dados, '$.criada') AS criada_em, "
                   "json_extract(dados, '$.atualizada') AS mudou_em, json_extract(dados, '$.quantas') AS mensagens FROM conversas_guardadas ORDER BY mudou_em DESC",
    "v_mensagens": "SELECT json_extract(c.dados, '$.quem') AS quem, json_extract(c.dados, '$.id') AS conversa, json_extract(c.dados, '$.titulo') AS titulo, json_extract(m.dados, '$.papel') AS papel, "
                   "json_extract(m.dados, '$.texto') AS texto, json_extract(m.dados, '$.em') AS em FROM conversas_mensagens m "
                   "JOIN conversas_guardadas c ON c.id = substr(m.id, 1, length(m.id) - 7) ORDER BY em",
    "v_mensagens_do_whatsapp": "SELECT c.id AS numero, json_extract(m.value, '$.papel') AS papel, json_extract(m.value, '$.texto') AS texto, json_extract(m.value, '$.em') AS em "
                               "FROM conversas_do_whatsapp c, json_each(c.dados) m ORDER BY em",
    "v_mensagens_do_telegram": "SELECT c.id AS conta, json_extract(m.value, '$.papel') AS papel, json_extract(m.value, '$.texto') AS texto, json_extract(m.value, '$.em') AS em "
                               "FROM conversas_do_telegram c, json_each(c.dados) m ORDER BY em",
    "v_registro": database.columns("registro_linhas", [("em", "$.em"), ("tipo", "$.tipo"), ("quem", "$.quem"), ("texto", "$.texto"), ("app", "$.app"), ("canal", "$.canal")]),
    "v_rondas": database.columns("rondas_feitas", [("em", "$.em"), ("ronda", "$.ronda"), ("comodo", "$.onde"), ("pessoa", "$.pessoa"), ("perguntas", "$.perguntas")]),
    "v_uso_ia": database.columns("uso_ia_dias", [("dia", "id"), ("pedidos", "$.chamadas"), ("tokens", "$.tokens"), ("segundos", "$.segundos"), ("erros", "$.erros"), ("sem_limite", "$.cota")]),
    "v_encomendas": database.columns("encomendas_pelo_codigo", [("encomenda", "$.produto"), ("codigo", "$.codigo"), ("transportadora", "$.transportadora"), ("situacao", "$.situacao"),
                                                             ("desde", "$.desde"), ("prevista", "$.data"), ("chegou", "$.chegou")], "WHERE json_extract(dados, '$.tirada') IS NOT 1"),
    "v_paginas": database.columns("paginas_vigiadas", [("pagina", "$.nome"), ("link", "$.link"), ("olha", "$.olhar"), ("desde", "$.desde"), ("mudou_em", "$.mudancas[#-1].em"),
                                                    ("mudanca", "$.mudancas[#-1].frase"), ("antes", "$.mudancas[#-1].antes"), ("agora", "$.mudancas[#-1].agora")],
                                  "WHERE json_extract(dados, '$.apagada') IS 0"),
    "v_assuntos": database.columns("assuntos_acompanhados", [("assunto", "$.assunto"), ("interessa", "$.interessa"), ("a_cada_dias", "$.cada"), ("hora", "$.hora"), ("desde", "$.desde"),
                                                             ("pausado", "$.pausado")], "WHERE json_extract(dados, '$.apagada') IS 0"),
    "v_novidades": "SELECT a.assunto, json_extract(n.dados, '$.nome') AS novidade, json_extract(n.dados, '$.porque') AS porque, json_extract(n.dados, '$.link') AS link, "
                   "json_extract(n.dados, '$.em') AS contada_em, json_extract(n.dados, '$.gosto') AS gosto FROM assuntos_novidades n "
                   "JOIN (SELECT id, json_extract(dados, '$.assunto') AS assunto FROM assuntos_acompanhados) a ON a.id = json_extract(n.dados, '$.assunto') ORDER BY contada_em",
    "v_radios": database.columns("radios_favoritas", [("radio", "$.name"), ("pais", "$.country"), ("lugar", "$.state"), ("endereco", "$.url")]),
    "v_custo_ia": "SELECT d.id AS dia, t.key AS tipo, json_extract(t.value, '$.ia') AS ia, json_extract(t.value, '$.chamadas') AS pedidos, json_extract(t.value, '$.entrada') AS tokens_de_ida, "
                  "json_extract(t.value, '$.saida') AS tokens_de_volta, json_extract(t.value, '$.usd') AS custo_dolar FROM custo_ia_dias d, json_each(d.dados) t ORDER BY dia, tipo",
}


def _left_out(text):
    """O banco e um conversas.json de uma versão antiga, os dois com dados: o que não vale mais vai para as Versões anteriores."""
    z = backups.build_zip(settings.DATA_DIR, settings.VERSION, settings.now_iso(), read=lambda c: text if os.path.basename(c) == "conversas.json" else _datum_text(c))
    backups.stash(backup.VERSIONS_DIR, z, backup._keep("versoes_guardar", backup.VERSIONS_DIR), reason="antiga")


DATABASE = row_database.RowDatabase(settings.DATA_DIR, "correria", DOCS, VIEW_MODES, settings.VERSION, settings.log, _left_out)


def _doc(full_path):
    """O documento do banco que era este arquivo, ou None."""
    return OF_BANK.get(os.path.basename(full_path)) if _of_data(full_path) else None


def _where(full_path):
    """O arquivo em que este dado está agora: o banco ou ele mesmo."""
    return DATABASE.file if _doc(full_path) and os.path.exists(DATABASE.file) else full_path


def _datum_text(full_path):
    """Um dos dados, como o arquivo de antes, para o .zip. OSError: não há, ou não abre."""
    doc = _doc(full_path)
    if not doc:
        with open(full_path, encoding="utf-8") as f:
            return f.read()
    try:
        return DATABASE.raw_text(doc) if doc in ROW_DOCS else DATABASE.text(doc)
    except ValueError as e:
        raise OSError(str(e)) from e


def _remove_datum(full_path):
    doc = _doc(full_path)
    if doc:
        DATABASE.delete(doc)
    else:
        safe_files.delete(full_path)


def _store_account(full_path, d):
    """O Uso da IA e o custo, sem a versão automática de antes de cada mudança. OSError: não gravou, e quem chama segue com a resposta."""
    if did_not_open(full_path):
        raise OSError(DID_NOT_OPEN_TXT)
    try:
        _write(full_path, d)
    except ValueError as e:
        raise OSError(str(e)) from e


def download_database():
    """Dados › Exportar › Banco de dados (SQLite): uma cópia do correria.db. As chaves nunca ficam nele."""
    check_data()
    if DID_NOT_OPEN_LIST:
        raise backups.DataError(DID_NOT_OPEN_TXT)
    return DATABASE.download()


def write_file(full_path, content):
    """conteudo: o texto do arquivo; nos do banco, também o dicionário."""
    if _of_data(full_path):
        if did_not_open(full_path):
            raise backups.DataError(DID_NOT_OPEN_TXT)  # Nunca por cima do que não abriu
        backup.automatic_version()  # A cópia de antes desta mudança, de 10 em 10 minutos de uso
    _write(full_path, content)


def _write(full_path, content):
    doc = _doc(full_path)
    if doc:
        data = json.loads(content) if isinstance(content, str) else content
        _write_to_database(full_path, lambda: (DATABASE.replace_all if doc in ROW_DOCS else DATABASE.write)(doc, data))
    else:
        safe_files.write(full_path, content, 0o600)


def _write_to_database(full_path, write):
    try:
        try:
            write()
        except database.DatabaseDamaged as e:  # estragou desde a última leitura
            _redo_database(e)
            if did_not_open(full_path):
                raise backups.DataError(DID_NOT_OPEN_TXT) from e
            write()
    except database.DatabaseDamaged as e:  # para quem grava, é o disco com defeito
        raise OSError(str(e)) from e


def read_rows(full_path, key, prefix, last=0, until="", path=""):
    """Só as linhas de um documento de ROW_DOCS cujo id começa com prefix (row_database.py); [] sem elas. O banco que não abre: o _rollback_version."""
    def read():
        return DATABASE.rows(_doc(full_path), key, prefix, last, until, path)
    try:
        found = read()
    except (OSError, ValueError):
        _rollback_version(full_path)
        if did_not_open(full_path):
            return []
        try:
            return read()
        except (OSError, ValueError) as e:
            settings.log(f"Dados: não consegui ler o {os.path.basename(full_path)} ({e}).")
            return []
    if DID_NOT_OPEN_LIST:
        DID_NOT_OPEN_LIST.discard(os.path.basename(full_path))
    return found


def read_fields(full_path, key, prefixes, path):
    """Um campo das linhas de cada prefixo, um prefixo de cada vez (row_database.py)."""
    try:
        yield from DATABASE.fields(_doc(full_path), key, prefixes, path)
    except (OSError, ValueError) as e:  # quem cuida do banco que não abre é o read_rows
        settings.log(f"Dados: a busca parou no meio ({e}).")


def count_rows(full_path, key, prefix, until=""):
    try:
        return DATABASE.count(_doc(full_path), key, prefix, until)
    except (OSError, ValueError):  # quem cuida do banco que não abre é o read_rows
        return 0


def change_rows(full_path, put=None, drop=None):
    """Grava e tira linhas de um documento de ROW_DOCS, numa transação só (row_database.py)."""
    if did_not_open(full_path):
        raise backups.DataError(DID_NOT_OPEN_TXT)
    backup.automatic_version()
    _write_to_database(full_path, lambda: DATABASE.change(_doc(full_path), put, drop))


def _open_json(full_path):
    """O que há no arquivo (ou no banco); ValueError quando não é um objeto JSON inteiro (cortado, vazio, outra coisa)."""
    if _doc(full_path):
        return DATABASE.read(_doc(full_path))
    with open(full_path, encoding="utf-8") as f:
        v = json.load(f)
    if not isinstance(v, dict):
        raise ValueError("não tem os dados do CorrerIA")
    return v


def read_json(full_path):
    """O arquivo num dicionário; {} quando ele não existe. Um dos dados que existe e não abre: o _rollback_version."""
    try:
        v = _open_json(full_path)
    except FileNotFoundError:
        v = {}
    except (OSError, ValueError):
        return _rollback_version(full_path) if _of_data(full_path) else {}
    if DID_NOT_OPEN_LIST and _of_data(full_path):
        DID_NOT_OPEN_LIST.discard(os.path.basename(full_path))
    return v


# Um arquivo que existe e não abre (a luz que caiu no meio, o cartão com defeito) não pode ser lido como vazio: a gravação seguinte apagaria
# o WhatsApp, as chaves e as conversas. A cópia dele fica ao lado (<arquivo>.ruim-AAAAMMDD-HHMMSS, que nada apaga), o da versão anterior
# mais nova que abre vira o de agora, e a tela conta (voltou.json, até alguém tocar em Entendi). Sem nenhuma versão boa, o nome dele fica em
# DID_NOT_OPEN_LIST: nada é gravado por cima até importar, restaurar ou começar do zero.
CAME_BACK_PATH = os.path.join(settings.DATA_DIR, "voltou.json")
DID_NOT_OPEN_LIST = set()
DID_NOT_OPEN_TXT = "Não consegui abrir os dados guardados, e nada foi gravado. Restaure um backup em Mais › Configurações › Dados."
_BAD_ONES = {}  # o arquivo ruim que já foi copiado e procurado nas versões: {nome: (data, tamanho)}
BILLS_ONLY = ("registro.json", "uso_ia.json", "custo_ia.json", "youtube.json", "ronda_pulos.json", "planilhas.json", "emails_gov.json", "agendas.json", "rastreio.json", "paginas.json", "assuntos.json")  # sem versão boa, recomeçam (a cópia fica ao lado)
OF_WHAT = {"config.json": "das configurações", "conversas.json": "das conversas", "conversas_da_tela.json": "das conversas", "registro.json": "das últimas mensagens", "rondas.json": "das rondas", "rondas_minhas.json": "das rondas", "ronda_pulos.json": "das rondas",
          "mcp.json": "das IAs conectadas", "uso_ia.json": "do Uso da IA", "custo_ia.json": "do Uso da IA",
          "planilhas.json": "das planilhas do Google", "emails_gov.json": "dos e-mails do governo", "agendas.json": "das agendas do Google e do Outlook",
          "rastreio.json": "das encomendas acompanhadas pelo código", "paginas.json": "das páginas vigiadas", "assuntos.json": "dos assuntos acompanhados"}


def did_not_open(full_path):
    return os.path.basename(full_path) in DID_NOT_OPEN_LIST


def _store_bad(full_path, error):
    return bool(safe_files.store_bad(_where(full_path), f"não abriu ({error})", settings.log))


def _rollback_version(full_path):
    """O arquivo dos dados que existe e não abriu: o da última versão boa, já gravado, ou {} (e aí nada é gravado por cima)."""
    name = os.path.basename(full_path)
    with safe_files.lock(full_path):
        try:
            v = _open_json(full_path)  # outro pedido, ao mesmo tempo, já voltou
            DID_NOT_OPEN_LIST.discard(name)
            return v
        except FileNotFoundError:
            DID_NOT_OPEN_LIST.discard(name)
            return {}
        except OSError as e:  # o cartão não leu desta vez: não é um arquivo estragado
            if name not in DID_NOT_OPEN_LIST:
                settings.log(f"Dados: não consegui ler o {name} ({e}).")
            DID_NOT_OPEN_LIST.add(name)
            return {}
        except ValueError as e:
            error = e
        st = os.stat(_where(full_path))
        if name in DID_NOT_OPEN_LIST and _BAD_ONES.get(name) in ("banco", (st.st_mtime_ns, st.st_size)):
            return {}  # já procurou
        if _where(full_path) != full_path:
            _redo_database(error)
            _BAD_ONES[name] = "banco"  # os outros documentos seguem gravando nele: a data não diz se este mudou
            try:
                return _open_json(full_path)
            except (OSError, ValueError):
                return {}
        DID_NOT_OPEN_LIST.add(name)
        if not _store_bad(full_path, error):
            return {}
        _BAD_ONES[name] = (st.st_mtime_ns, st.st_size)
        for x in backups.list_items(backup.VERSIONS_DIR):
            try:
                text = backups.one_file(backups.open_(backup.VERSIONS_DIR, x["nome"]), name)
                if text is None:
                    continue
                _write(full_path, text)
                before = read_json(CAME_BACK_PATH)
                _write(CAME_BACK_PATH, json.dumps({"em": x["em"], "arquivos": sorted({name, *(before.get("arquivos") or [] if before.get("em") == x["em"] else [])})}))
            except (OSError, backups.DataError) as e:
                settings.log(f"Dados: não consegui voltar o {name} à versão {x['nome']} ({e}).")
                continue
            DID_NOT_OPEN_LIST.discard(name)
            settings.log(f"Dados: o {name} voltou à versão {x['nome']}.")
            return json.loads(text)
        if name in BILLS_ONLY:
            DID_NOT_OPEN_LIST.discard(name)
            safe_files.delete(full_path)
        else:
            settings.log(f"Dados: nenhuma versão anterior do {name} abre. Nada é gravado por cima até restaurar, importar ou começar do zero.")
        return {}


def _redo_database(error):
    """O banco que não abre, ou um pedaço dele. Cada documento ruim volta ao mais novo que há dele, numa versão anterior ou na cópia
    do dia, e os bons continuam; o que nenhuma delas tem não existia. Sem versão nem cópia que abra, nada muda, e os ruins ficam em
    DID_NOT_OPEN_LIST; só as contas (BILLS_ONLY) recomeçam."""
    with DATABASE.lock:
        good_items, bad = {}, []
        for n in DOCS:
            try:
                good_items[n] = DATABASE.read(n)
            except FileNotFoundError:
                pass  # este nunca foi gravado
            except OSError as e:  # o cartão não leu desta vez
                settings.log(f"Dados: não consegui ler o banco ({e}).")
                return
            except ValueError:
                bad.append(n)
        names = {n: DOCS[n]["arquivo"] for n in bad}
        DID_NOT_OPEN_LIST.update(names.values())
        if not _store_bad(DATABASE.file, error):
            return
        come_back, src, did_open = {}, {}, ""
        versions = [(x["em"], x["nome"], x["motivo"] == backups.REASONS["antiga"]) for x in backups.list_items(backup.VERSIONS_DIR)] if bad else []
        for at, v in DATABASE.return_order(versions) if bad else ():
            try:
                z = backups.open_(backup.VERSIONS_DIR, v) if v else b""
                for n in [n for n in bad if n not in come_back]:
                    with contextlib.suppress(FileNotFoundError):
                        text = backups.one_file(z, names[n]) if v else json.dumps(DATABASE.from_backup(n))
                        if text is not None:
                            come_back[n], src[n], did_open = json.loads(text), at, did_open or at
            except (OSError, ValueError) as e:
                settings.log(f"Dados: não consegui voltar à {v or 'cópia do dia'} ({e}).")
        for n in [n for n in bad if n not in come_back]:
            if names[n] not in BILLS_ONLY:
                if not did_open:
                    settings.log("Dados: nenhuma versão anterior abre. Nada é gravado por cima até restaurar, importar ou começar do zero.")
                    return
                src[n] = did_open
            come_back[n] = {}
        at = min(src.values()) if src else ""
        try:
            if at:  # antes de refazer: desligar no meio não tira o aviso
                before = read_json(CAME_BACK_PATH)
                other_items = before.get("arquivos") or [] if before.get("em") == at else []
                _write(CAME_BACK_PATH, json.dumps({"em": at, "arquivos": sorted({*other_items, *(names[n] for n in src)})}))
            DATABASE.redo({**good_items, **come_back})
        except (OSError, ValueError) as e:
            settings.log(f"Dados: não consegui refazer o banco ({e}).")
            forget_return()
            return
        DID_NOT_OPEN_LIST.difference_update(names.values())
        settings.log(f"Dados: o banco foi refeito ({error})" + (f", de volta ao de {at}." if at else "."))


def _whole_database():
    """Antes de trocar ou apagar os dados: um banco que não abre dá lugar a um novo, com o que ainda se lê (a cópia dele fica ao lado)."""
    with DATABASE.lock:
        good_items, bad = {}, DATABASE.check()
        for n in DOCS if os.path.exists(DATABASE.file) else ():
            try:
                good_items[n] = DATABASE.check_rows(n) if n in ROW_DOCS else DATABASE.read(n)
            except FileNotFoundError:
                pass  # este nunca foi gravado
            except ValueError as e:
                bad = bad or str(e) or "não abre"
        if bad and _store_bad(DATABASE.file, bad):
            for n in ROW_DOCS & set(good_items):
                try:
                    good_items[n] = DATABASE.read(n)
                except (FileNotFoundError, ValueError):
                    del good_items[n]
            DATABASE.redo(good_items)


def move_to_rows():
    """As conversas da tela e as últimas mensagens que ainda estão no conversas.json passam para a linha de cada uma."""
    try:
        conversation_store.migrate()
        message_log.migrate()
    except (OSError, ValueError) as e:  # ficam onde estão, e a próxima hora tenta de novo
        settings.log(f"Dados: as conversas não passaram para o lugar novo ({e}).")


def open_datastore():
    """Ao ligar: os arquivos de antes passam para o banco (na primeira vez), e um banco com um defeito que ainda deixa ler é refeito."""
    _open_datastore()
    move_to_rows()


def _open_datastore():
    check_data(outside={DOCS[n]["arquivo"] for n in ROW_DOCS})  # as linhas são conferidas ao ler e antes de cada backup
    try:
        bad = DATABASE.check()
    except OSError as e:  # não deu para olhar agora
        settings.log(f"Banco: sem a conferência ({e}).")
        return
    if bad and not DID_NOT_OPEN_LIST:
        _redo_database(bad)


def _check_rows(full_path):
    try:
        DATABASE.check_rows(_doc(full_path))
        DID_NOT_OPEN_LIST.discard(os.path.basename(full_path))
    except FileNotFoundError:
        pass
    except (OSError, ValueError):
        _rollback_version(full_path)


def check_data(outside=()):
    """Abre todos os arquivos dos dados: no começo, antes de qualquer gravação (os que outros módulos leem também), e antes de
    cada cópia, que assim só leva o que abre. outside: os que não vão nela."""
    for name in backups.FILES:
        full_path = os.path.join(settings.DATA_DIR, name)
        if _doc(full_path) not in ROW_DOCS:
            read_json(full_path)
        elif name not in outside:
            _check_rows(full_path)


def notice_data():
    """O que a tela conta de um arquivo dos dados que estragou: {nao_abriu}, {voltou: de quando é a versão, de: qual arquivo} ou {}."""
    if DID_NOT_OPEN_LIST:
        return {"nao_abriu": True}
    v = read_json(CAME_BACK_PATH)
    src = {OF_WHAT.get(n, "dos dados") for n in v.get("arquivos") or []}
    return {"voltou": str(v["em"]), "de": src.pop() if len(src) == 1 else "dos dados"} if v.get("em") else {}


def forget_return():
    """O Entendi do aviso, ou os dados trocados por outros (Importar, Restaurar, Começar do zero)."""
    safe_files.delete(CAME_BACK_PATH)


BACKUP_LOCK = threading.RLock()  # Um backup de cada vez
