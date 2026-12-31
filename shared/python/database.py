"""O banco SQLite do app (o database.js é o mesmo combinado, nos apps em Node).

Cada arquivo JSON de antigamente é um «documento» com nome. As listas e os mapas dele que o app indica viram tabelas (uma linha por
registro, com o registro inteiro em JSON na coluna dados); o resto fica na tabela geral. Ler devolve o mesmo objeto que foi gravado, e
gravar só mexe nas linhas que mudaram. As visões (v_...) abrem os campos em colunas, para o Excel e o Power BI.

Na primeira abertura, os arquivos passam para o banco: monta ao lado, relê, compara e só então vale. Os arquivos vão para
antes-do-sqlite/, e o app nunca os apaga. Se algo não bate, o app continua nos arquivos e tenta de novo ao reiniciar.

O arquivo abre e fecha a cada vez, sem WAL: é um arquivo só, e o backup do Home Assistant copia a pasta com o app ligado."""
import contextlib
import hashlib
import json
import os
import pathlib
import re
import secrets
import shutil
import sqlite3
import threading
import time
from datetime import datetime

FORMAT = "1"
NAME = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
THEIRS = {"meta", "docs", "geral"}


class DatabaseDamaged(ValueError):
    """O banco existe e não abre, ou o que está nele não é o que devia."""


def _text(v):
    t = json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    try:
        t.encode("utf-8")
        return t
    except UnicodeEncodeError:  # meio emoji, de um texto cortado: vai escrito como \ud83d, e volta igual
        return json.dumps(v, separators=(",", ":"))


def _without_cut(d):
    """O que o app grava não pode ter meio emoji: a tela e o Exportar escrevem em UTF-8, e a casa inteira não abriria mais. Quem grava
    recebe o UnicodeEncodeError, e nada muda."""
    json.dumps(d, ensure_ascii=False).encode("utf-8")


def _brand(t):
    return hashlib.blake2b(t.encode("utf-8"), digest_size=16).digest()


def _sha(file):
    with open(file, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _now():
    return datetime.now().isoformat(timespec="seconds")


def _stamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def columns(table, fields, extra=""):
    """O SELECT de uma visão: campos é uma lista de (nome da coluna, caminho no registro), como ("nome", "$.nome"). Um caminho que não
    começa com $ é uma conta do SQL."""
    chunks = [f"json_extract(dados, '{c}') AS \"{n}\"" if c.startswith("$") else f'{c} AS "{n}"' for n, c in fields]
    return f"SELECT {', '.join(chunks)} FROM {table} {extra} ORDER BY ordem"


class Database:
    def __init__(self, folder, app, docs, overviews=None, version="", log=print, lost=None):
        """docs: {nome: {"arquivo": "x.json", "listas": {chave: tabela}, "mapas": {chave: tabela}, "principal": True, "nova": função}}. nova(d): no
        documento principal, diz se ele é o de uma casa que ninguém usou (só com o que já vem pronto). visoes: {"v_nome": "SELECT..."}.
        perdeu(texto): recebe o documento principal que ficou de fora quando havia dois."""
        self.folder, self.app, self.docs, self.overviews = folder, app, docs, overviews or {}
        self.version, self.log, self.lost = str(version), log, lost
        self.file = os.path.join(folder, app + ".db")
        self.backup = os.path.join(folder, app + "-copia.db")
        self.before = os.path.join(folder, "antes-do-sqlite")
        self.main = next(n for n, d in docs.items() if d.get("principal"))
        self.lock, self._writes = threading.RLock(), 0
        tables = [t for d in docs.values() for t in self._tables(d).values()]
        if len(set(tables)) != len(tables) or any(not NAME.match(t) or t in THEIRS for t in tables) or any(not re.match(r"^v_[a-z0-9_]+$", v) for v in self.overviews):
            raise ValueError("banco: nome de tabela ou de visão repetido ou inválido")
        self.forget()

    @staticmethod
    def _tables(d):
        """{chave do topo: tabela}, as listas e os mapas juntos."""
        return {**d.get("listas", {}), **d.get("mapas", {})}

    def forget(self):
        """O que está só na memória: usado nos testes e quando o arquivo é trocado por outro."""
        self._marks, self._looked_once, self._gave_up, self.failed = {}, False, False, ""
        self._writes += 1

    # ---------------------------------------------------------------- abrir

    @contextlib.contextmanager
    def _open(self, file=None, creates=False):
        """Uma ligação só para esta operação. Os erros do SQLite saem como os de um arquivo: ValueError, o conteúdo não presta; OSError, o
        disco não deixou. Só o _create cria o arquivo: sem isso, um que sumiu nesse instante viraria um banco vazio."""
        c = None
        try:
            c = sqlite3.connect(f"{pathlib.Path(file or self.file).absolute().as_uri()}?mode={'rwc' if creates else 'rw'}", uri=True, timeout=5, isolation_level=None)
            c.execute("PRAGMA synchronous=FULL")
            c.execute("PRAGMA temp_store=MEMORY")  # pôr em ordem uma lista de mais de uns 2 MB pede um arquivo numa pasta que o app não pode usar
            yield c
        except sqlite3.OperationalError as e:
            if re.search(r"no such (table|column)|malformed", str(e)):
                raise DatabaseDamaged(f"o banco não tem o que devia: {e}") from e
            raise OSError(f"o banco não abriu: {e}") from e
        except sqlite3.Error as e:
            raise DatabaseDamaged(f"o banco estragou: {e}") from e
        finally:
            if c:
                c.close()

    def _create(self, file):
        """Um banco vazio neste caminho, com as tabelas e as visões."""
        with self._open(file, creates=True) as c:
            c.execute("PRAGMA journal_mode=DELETE")
            c.execute("BEGIN IMMEDIATE")
            c.execute("CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL) WITHOUT ROWID")
            c.execute("CREATE TABLE docs (doc TEXT PRIMARY KEY, gravado_em TEXT NOT NULL, vez INTEGER NOT NULL) WITHOUT ROWID")
            c.execute("CREATE TABLE geral (doc TEXT NOT NULL, chave TEXT NOT NULL, ordem INTEGER NOT NULL, dados TEXT NOT NULL, PRIMARY KEY (doc, chave)) WITHOUT ROWID")
            c.executemany("INSERT INTO meta VALUES (?, ?)", [("formato", FORMAT), ("app", self.app), ("id", secrets.token_hex(8)), ("criado_em", _now())])
            c.execute("COMMIT")
            self._drawing(c)
        with contextlib.suppress(OSError):
            os.chmod(file, 0o600)

    def _drawing(self, c):
        """As tabelas que faltam e as visões, quando esta versão do app tem outras."""
        tables = sorted(t for d in self.docs.values() for t in self._tables(d).values())
        wants = hashlib.sha256(json.dumps([tables, sorted(self.overviews.items())]).encode()).hexdigest()
        has = dict(c.execute("SELECT chave, valor FROM meta WHERE chave IN ('visoes', 'versao', 'formato')"))
        if has.get("formato") != FORMAT:
            raise DatabaseDamaged(f"o banco é do formato {has.get('formato')}, e este módulo lê o {FORMAT}")
        if has.get("visoes") == wants and has.get("versao") == self.version:
            return
        c.execute("BEGIN IMMEDIATE")
        for t in tables:
            c.execute(f"CREATE TABLE IF NOT EXISTS {t} (id TEXT PRIMARY KEY, ordem INTEGER NOT NULL, dados TEXT NOT NULL)")
        for (v,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'view' AND name LIKE 'v\\_%' ESCAPE '\\'").fetchall():
            c.execute(f'DROP VIEW "{v}"')
        for v, sql in self.overviews.items():
            c.execute(f"CREATE VIEW {v} AS {sql}")
        c.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", [("visoes", wants), ("versao", self.version)])
        c.execute("COMMIT")

    def _create_initial(self):
        """Uma casa nova: o banco vazio, montado ao lado e trocado de nome (nunca um arquivo pela metade)."""
        os.makedirs(self.folder, exist_ok=True)
        new_item = self.file + ".montando"
        self._remove(new_item)
        self._create(new_item)
        self._replace(new_item, self.file)

    @staticmethod
    def _remove(file):
        for a in (file, file + "-journal"):
            with contextlib.suppress(FileNotFoundError):
                os.remove(a)

    def _replace(self, src, to):
        with open(src, "rb+") as f:
            os.fsync(f.fileno())
        with contextlib.suppress(FileNotFoundError):  # o diário do que sai: o SQLite o aplicaria no que entra
            os.remove(to + "-journal")
        os.replace(src, to)
        self._persist(os.path.dirname(to))

    @staticmethod
    def _persist(folder):
        """A troca de nome gravada no disco: sem isto, faltar luz logo depois pode desfazê-la."""
        with contextlib.suppress(OSError):  # o Windows não abre uma pasta assim
            fd = os.open(folder, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)

    # ---------------------------------------------------------------- os arquivos de antes

    def _old(self, doc):
        return os.path.join(self.folder, self.docs[doc]["arquivo"])

    def _olds(self):
        return [n for n in self.docs if os.path.exists(self._old(n))]

    def _read_old(self, doc):
        with open(self._old(doc), encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            raise ValueError(f"o {self.docs[doc]['arquivo']} não tem os dados do módulo")
        return d

    def _write_old(self, doc, d):
        file = self._old(doc)
        os.makedirs(self.folder, exist_ok=True)
        tmp = f"{file}.{secrets.token_hex(4)}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(_text(d))
                f.flush()
                os.fsync(f.fileno())
            with contextlib.suppress(OSError):
                os.chmod(tmp, 0o600)
            os.replace(tmp, file)
        except BaseException:
            with contextlib.suppress(OSError):
                os.remove(tmp)
            raise
        self._persist(self.folder)

    def _store_old(self, doc):
        """O arquivo de antes vai para antes-do-sqlite/, com a data no nome quando já há um lá."""
        file = self._old(doc)
        os.makedirs(self.before, exist_ok=True)
        name, end = os.path.splitext(self.docs[doc]["arquivo"])
        to = os.path.join(self.before, name + end)
        n = 0
        while os.path.exists(to):
            n += 1
            to = os.path.join(self.before, f"{name}-{_stamp()}{'-' + str(n) if n > 1 else ''}{end}")
        os.replace(file, to)
        self._persist(self.before)

    def _is_valid(self):
        """True: o banco vale (ou é uma casa nova). False: por agora, valem os arquivos de antes."""
        if os.path.exists(self.file):
            if not self._looked_once:
                try:
                    with self._open() as c:
                        self._drawing(c)
                except OSError as e:  # sem espaço para as visões desta versão: o que está guardado se lê assim mesmo, e a próxima vez tenta de novo
                    self.log("Banco: as visões ficam como estavam:", e)
                    return True
                self._looked_once = True
                self._leftovers()
            return True
        if self._gave_up:
            return False
        if self._olds():
            return self._pass()
        if self.good_backup():  # o banco sumiu, e não é uma casa nova
            self.log("Banco: o arquivo sumiu, e a cópia do dia entrou no lugar, a de", self.redo())
        return True

    def _pass(self):
        """A primeira abertura: os arquivos de antes viram o banco. Devolve se passou."""
        read_set, bad, new_item = {}, [], self.file + ".montando"
        for doc in self._olds():
            try:
                read_set[doc] = self._read_old(doc)
            except OSError:  # o cartão não leu desta vez: nada muda
                return False
            except ValueError as e:
                if doc == self.main:  # quem sabe voltar a uma versão boa é o app; depois disso, passa
                    return False
                bad.append(doc)
                self.log(f"Banco: o {self.docs[doc]['arquivo']} não abriu e fica guardado como está:", e)
        try:
            self._remove(new_item)
            self._create(new_item)
            with self._open(new_item) as c:
                for doc, d in read_set.items():
                    self._by(c, doc, d)
                    c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", ("antes:" + doc, _sha(self._old(doc))))
            with self._open(new_item) as c:
                for doc, d in read_set.items():
                    self._check_same(c, doc, d)
                if c.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise DatabaseDamaged("o banco novo não passou na conferência")
            self._replace(new_item, self.file)
        except (OSError, ValueError, sqlite3.Error) as e:
            self._marks.clear()
            with contextlib.suppress(OSError):
                self._remove(new_item)
            self._gave_up, self.failed = True, str(e)[:200]
            self.log("Banco: os dados não passaram, e o módulo segue nos arquivos de antes:", e)
            return False
        self._looked_once = True
        for doc in [*read_set, *bad]:
            try:
                self._store_old(doc)
            except OSError as e:  # o banco já vale; na próxima abertura, o arquivo sai dali
                self.log("Banco: um arquivo de antes ficou no lugar:", e)
        self.log(f"Banco: os dados passaram para o {os.path.basename(self.file)} ({', '.join(read_set) or 'vazio'}); os arquivos de antes estão em antes-do-sqlite.")
        return True

    def _check_same(self, c, doc, d):
        if _text(self._build(c, doc)) != _text(d):
            raise DatabaseDamaged(f"o que está no banco não é igual ao {self.docs[doc]['arquivo']}")

    def _how_many(self, d):
        """Quantos registros há nas listas e nos mapas do documento principal."""
        return sum(len(d[k]) for k in self._tables(self.docs[self.main]) if isinstance(d.get(k), (list, dict)))

    def _leftovers(self):
        """O banco e um arquivo antigo ao mesmo tempo. O mesmo que já passou: faltou só tirar dali (faltou luz). Um documento que o banco
        não tem: entra. Outro: a pessoa usou uma versão antiga do app depois; vale o mais novo, se alguém mexeu nele e ele tem ao menos
        metade dos registros (uma casa vazia não toma o lugar da cheia). O que perde fica em antes-do-sqlite/, e o app o põe nas Versões
        anteriores."""
        olds = self._olds()
        if not olds:
            return
        try:
            with self._open() as c:
                shas = dict(c.execute("SELECT chave, valor FROM meta WHERE chave LIKE 'antes:%'"))
                when = dict(c.execute("SELECT doc, gravado_em FROM docs"))
            new_ones = [n for n in olds if shas.get("antes:" + n) != _sha(self._old(n))]
            is_valid, lost = False, None
            if self.main in new_ones and self.main in when:
                try:
                    stale, current = self._read_old(self.main), self.read(self.main)
                    new_one = self.docs[self.main].get("nova") or (lambda d: False)
                    is_valid = (not new_one(stale)
                            and datetime.fromtimestamp(os.path.getmtime(self._old(self.main))).isoformat(timespec="seconds") > when[self.main]
                            and self._how_many(stale) * 2 >= self._how_many(current))
                    lost = current if is_valid else stale
                except DatabaseDamaged:
                    raise
                except ValueError:
                    is_valid = False
            enter_all = {}
            for doc in new_ones:
                if doc not in when or is_valid:
                    try:
                        enter_all[doc] = self._read_old(doc)
                    except ValueError as e:
                        self.log(f"Banco: o {self.docs[doc]['arquivo']} não abriu e fica guardado como está:", e)
            if enter_all:  # todos de uma vez, numa cópia que troca de nome: faltar luz no meio não deixa metade de cada um
                if is_valid:
                    os.makedirs(self.before, exist_ok=True)
                    self._copy(os.path.join(self.before, f"{self.app}-{_stamp()}.db"))
                new_item = self.file + ".montando"
                self._copy(new_item)
                self._marks.clear()
                with self._open(new_item) as c:
                    for doc, d in enter_all.items():
                        self._by(c, doc, d, checks=True)
                        c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", ("antes:" + doc, _sha(self._old(doc))))
                self._replace(new_item, self.file)
                self.log(f"Banco: entrou no banco o que estava em {', '.join(self.docs[n]['arquivo'] for n in enter_all)}.")
            if lost is not None and self.lost:
                self.lost(json.dumps(lost, ensure_ascii=False, indent=1))
            for doc in olds:
                self._store_old(doc)
        except OSError as e:
            self._looked_once = False  # tenta de novo na próxima vez
            self.log("Banco: um arquivo de antes ficou no lugar:", e)

    # ---------------------------------------------------------------- ler e gravar

    def exists(self, doc):
        """O documento está guardado (também quando o arquivo dele não abre)."""
        with self.lock:
            try:
                if not self._is_valid():
                    return os.path.exists(self._old(doc))
                if not os.path.exists(self.file):
                    return False
                with self._open() as c:
                    return bool(c.execute("SELECT 1 FROM docs WHERE doc = ?", (doc,)).fetchone())
            except (ValueError, OSError):
                return True

    def full_path(self):
        """O arquivo em que o documento principal está agora."""
        return self.file if os.path.exists(self.file) else self._old(self.main)

    def stamp(self):
        """O arquivo como está agora, sem abri-lo: o mesmo de antes quer dizer que nada foi gravado, por aqui nem por fora. None sem ele. Peça antes de ler."""
        try:
            file = self.full_path()
            st = os.stat(file)
        except OSError:
            return None
        return file, st.st_ino, st.st_mtime_ns, st.st_size, self._writes  # duas gravações seguidas podem ficar com a mesma data e o mesmo tamanho

    def occasion(self, doc):
        """Um número que muda a cada gravação do documento; 0 sem ele."""
        with self.lock:
            try:
                if not self._is_valid():
                    return os.stat(self._old(doc)).st_mtime_ns
                if not os.path.exists(self.file):
                    return 0
                with self._open() as c:
                    r = c.execute("SELECT vez FROM docs WHERE doc = ?", (doc,)).fetchone()
                return r[0] if r else 0
            except (ValueError, OSError):
                return 0

    def read(self, doc):
        """O documento inteiro, um objeto novo a cada vez. FileNotFoundError: não há; ValueError: estragou; OSError: o disco não leu."""
        with self.lock:
            if not self._is_valid():
                return self._read_old(doc)
            if not os.path.exists(self.file):
                raise FileNotFoundError(self.file)
            with self._open() as c:
                c.execute("BEGIN")
                return self._build(c, doc)

    def _build(self, c, doc):
        if not c.execute("SELECT 1 FROM docs WHERE doc = ?", (doc,)).fetchone():
            raise FileNotFoundError(f"{doc} em {self.file}")
        out, all_lists = {}, self.docs[doc].get("listas", {})
        tables = self._tables(self.docs[doc])
        for key, data in c.execute("SELECT chave, dados FROM geral WHERE doc = ? ORDER BY ordem", (doc,)).fetchall():
            name = key[1:]
            if key[:1] != "@" or name[:1] == "@":
                out[name if key[:1] == "@" else key] = json.loads(data)
            elif name not in tables:
                raise DatabaseDamaged(f"o banco guarda «{name}» de um jeito que este módulo não conhece")
            elif name in all_lists:
                out[name] = json.loads("[" + ",".join(x for (x,) in c.execute(f"SELECT dados FROM {tables[name]} ORDER BY ordem")) + "]")
            else:
                out[name] = {k: json.loads(x) for k, x in c.execute(f"SELECT id, dados FROM {tables[name]} ORDER BY ordem")}
        return out

    def _rows(self, doc, d):
        """{tabela: {id: (ordem, texto)}} do documento; "geral" é o resto do topo."""
        out, all_lists, tables = {"geral": {}}, self.docs[doc].get("listas", {}), self._tables(self.docs[doc])
        for t in tables.values():
            out[t] = {}
        for i, (k, v) in enumerate(d.items()):
            tab = tables.get(k)
            if not tab or not isinstance(v, list if k in all_lists else dict):
                out["geral"]["@" + k if k[:1] == "@" else k] = (i, _text(v))
                continue
            out["geral"]["@" + k] = (i, _text({"tabela": tab}))
            if k in all_lists:
                for n, x in enumerate(v):
                    i_d = x.get("id") if isinstance(x, dict) else None
                    i_d = str(i_d) if isinstance(i_d, (str, int)) and not isinstance(i_d, bool) and i_d != "" else ""
                    if not i_d or i_d in out[tab]:
                        i_d = f"#{n}"
                        while i_d in out[tab]:
                            i_d += "#"
                    out[tab][i_d] = (n, _text(x))
            else:
                for n, (ch, x) in enumerate(v.items()):
                    out[tab][ch if isinstance(ch, str) else _text(ch)] = (n, _text(x))
        return out

    def _by(self, c, doc, d, checks=False):
        """As linhas que mudaram, numa transação só. Devolve quantas mexeu."""
        rows, has_touched = self._rows(doc, d), 0
        c.execute("BEGIN IMMEDIATE")
        try:
            i_d = c.execute("SELECT valor FROM meta WHERE chave = 'id'").fetchone()[0]
            r = c.execute("SELECT vez FROM docs WHERE doc = ?", (doc,)).fetchone()
            occasion = r[0] if r else 0
            m = self._marks.get(doc)
            before = m[1] if m and m[0] == (i_d, occasion) else self._reread(c, doc, rows)
            for t, new_list in rows.items():
                stale_items, where = before.get(t, {}), ("doc = ? AND chave = ?" if t == "geral" else "id = ?")
                pre = (doc,) if t == "geral" else ()
                for k in [k for k in stale_items if k not in new_list]:
                    c.execute(f"DELETE FROM {t} WHERE {where}", (*pre, k))
                    has_touched += 1
                for k, (order, text) in new_list.items():
                    v, h = stale_items.get(k), _brand(text)
                    if v == (order, h):
                        continue
                    if v and v[1] == h:
                        c.execute(f"UPDATE {t} SET ordem = ? WHERE {where}", (order, *pre, k))
                    else:
                        c.execute(f"INSERT OR REPLACE INTO {t} VALUES ({', '.join('?' * (len(pre) + 3))})", (*pre, k, order, text))
                    has_touched += 1
            c.execute("INSERT OR REPLACE INTO docs VALUES (?, ?, ?)", (doc, _now(), occasion + 1))
            if checks:
                self._check_same(c, doc, d)
            c.execute("COMMIT")
        except BaseException:
            self._marks.pop(doc, None)
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise
        self._marks[doc] = ((i_d, occasion + 1), {t: {k: (o, _brand(x)) for k, (o, x) in ls.items()} for t, ls in rows.items()})
        return has_touched

    @staticmethod
    def _reread(c, doc, rows):
        """O que está no banco agora, como as marcas da memória."""
        out = {}
        for t in rows:
            sql = "SELECT chave, ordem, dados FROM geral WHERE doc = ?" if t == "geral" else f"SELECT id, ordem, dados FROM {t}"
            out[t] = {k: (o, _brand(x)) for k, o, x in c.execute(sql, (doc,) if t == "geral" else ())}
        return out

    def write(self, doc, d):
        """Guarda o documento. Devolve quantas linhas mudaram."""
        _without_cut(d)
        with self.lock:
            self._writes += 1
            if not self._is_valid():
                self._write_old(doc, d)
                return 1
            if not os.path.exists(self.file):
                self._create_initial()
                self._looked_once = True
            with self._open() as c:
                return self._by(c, doc, d)

    def delete(self, doc):
        """O documento sai: as linhas dele, não o arquivo."""
        with self.lock:
            self._writes += 1
            if not self._is_valid():
                with contextlib.suppress(FileNotFoundError):
                    os.remove(self._old(doc))
            elif os.path.exists(self.file):
                self._marks.pop(doc, None)
                with self._open() as c:
                    c.execute("BEGIN IMMEDIATE")
                    for t in self._tables(self.docs[doc]).values():
                        c.execute(f"DELETE FROM {t}")
                    c.execute("DELETE FROM geral WHERE doc = ?", (doc,))
                    c.execute("DELETE FROM docs WHERE doc = ?", (doc,))
                    c.execute("COMMIT")

    def text(self, doc):
        """O documento em JSON: para as Versões anteriores e o Exportar."""
        d = self.read(doc)
        try:
            _without_cut(d)
        except UnicodeEncodeError:  # de um arquivo de antes
            return json.dumps(d, indent=1)
        return json.dumps(d, ensure_ascii=False, indent=1)

    # ---------------------------------------------------------------- conferir, voltar e copiar

    def check(self, file=None):
        """Vazio quando o banco está inteiro (ou não há banco); senão, o que há de errado. OSError: não deu para olhar agora (ocupado, o cartão
        que não leu desta vez), e isso não é um banco estragado."""
        with self.lock:
            if not file and not os.path.exists(self.file):
                return ""
            try:
                with self._open(file) as c:
                    r = c.execute("PRAGMA quick_check").fetchone()[0]
                    c.execute("SELECT count(*) FROM docs").fetchone()
                return "" if r == "ok" else str(r)[:200]
            except ValueError as e:
                return str(e)[:200] or "não abre"

    def good_backup(self):
        """De quando é a cópia do dia, se ela está inteira; senão, ""."""
        with self.lock:
            try:
                if not os.path.exists(self.backup) or self.check(self.backup):
                    return ""
            except OSError:
                return ""
            return datetime.fromtimestamp(os.path.getmtime(self.backup)).isoformat(timespec="seconds")

    def from_backup(self, doc):
        """O documento como está na cópia do dia. FileNotFoundError: não estava lá."""
        with self.lock, self._open(self.backup) as c:
            return self._build(c, doc)

    def return_order(self, versions):
        """Onde procurar os dados bons quando os de agora não abrem, do mais novo para o mais velho: [(quando, a versão, ou None na cópia do
        dia)]. versoes: [(quando, a versão, ficou de fora?)]; a que ficou de fora leva a hora de agora, mas é de uma versão antiga: só por último."""
        at = self.good_backup() if os.path.exists(self.file) else ""
        everything = [(q or "", v, f) for q, v, f in versions] + ([(at, None, False)] if at else [])
        return [(q, v) for q, v, f in sorted(everything, key=lambda x: (not x[2], x[0][:19]), reverse=True)]

    def redo(self, docs=None):
        """O banco não abre, e a cópia do ruim já ficou ao lado (quem guarda é o app): o lugar dele recebe a cópia do dia, quando ela está
        inteira, ou um banco vazio. docs: os documentos que entram no novo antes da troca (sem conseguir, o ruim continua no lugar, e o app
        não abre como uma casa nova). Devolve de quando é a cópia do dia, ou ""."""
        with self.lock:
            self._marks.clear()
            new_item, at = self.file + ".montando", self.good_backup()
            self._remove(new_item)
            if at:
                shutil.copyfile(self.backup, new_item)
                with contextlib.suppress(OSError):
                    os.chmod(new_item, 0o600)
                with self._open(new_item) as c:  # outro banco, para nenhuma marca da memória servir por engano
                    c.execute("UPDATE meta SET valor = ? WHERE chave = 'id'", (secrets.token_hex(8),))
                    self._drawing(c)
            else:
                self._create(new_item)
            if docs:
                with self._open(new_item) as c:
                    for n, d in docs.items():
                        self._by(c, n, d, checks=True)
            self._remove(self.file + "-journal")  # o do banco ruim não pode mexer no novo
            self._replace(new_item, self.file)
            self._looked_once = True
            return at

    def restock(self, doc, d):
        """O documento que veio de outro lugar (uma versão anterior, um backup), quando o de agora não abriu. O banco só é refeito se estiver
        mesmo ruim: o disco que falhou uma vez não pode trocar a Conversa de hoje pela da cópia do dia. Os outros documentos que ainda abrem
        passam para o novo; os que não abrem ficam como na cópia do dia."""
        _without_cut(d)
        with self.lock:
            if os.path.exists(self.file):
                try:
                    self.read(doc)
                    bad = self.check()
                except FileNotFoundError:
                    bad = self.check()
                except ValueError as e:
                    bad = str(e) or "não abre"
                if bad:
                    other_items = {}
                    for n in self.docs:
                        with contextlib.suppress(OSError, ValueError):
                            if n != doc:
                                other_items[n] = self.read(n)
                    self.redo({**other_items, doc: d})
                    return
            self.write(doc, d)

    def _copy(self, to):
        """Uma cópia inteira do banco, feita pelo próprio SQLite."""
        tmp = to + ".tmp"
        try:
            self._remove(tmp)  # o de uma cópia que a falta de luz cortou
            with self._open() as c:
                c.execute("VACUUM INTO ?", (tmp,))
            with contextlib.suppress(OSError):
                os.chmod(tmp, 0o600)
            self._replace(tmp, to)
        finally:
            with contextlib.suppress(OSError):
                self._remove(tmp)

    def daily_backup(self, hour_list=24):
        """Uma vez por dia, o <app>-copia.db. Só com o banco inteiro: a cópia boa nunca é trocada por uma ruim. Devolve se copiou."""
        with self.lock:
            if not self._is_valid() or not os.path.exists(self.file):
                return False
            with contextlib.suppress(OSError):
                if abs(time.time() - os.path.getmtime(self.backup)) < hour_list * 3600:  # a de data no futuro (o relógio que voltou) não segura a de hoje
                    return False
            bad = self.check()
            if bad:
                self.log("Banco: sem a cópia do dia:", bad)
                return False
            self._copy(self.backup)
            return True

    def download(self):
        """Os bytes de uma cópia do banco, para abrir em outro programa."""
        with self.lock:
            if not self._is_valid() or not os.path.exists(self.file):
                raise ValueError("O banco de dados aparece depois da primeira gravação.")
            file = os.path.join(self.folder, f"{self.app}-baixar.db")
            try:
                self._copy(file)
                with open(file, "rb") as f:
                    return f.read()
            finally:
                with contextlib.suppress(OSError):
                    self._remove(file)
