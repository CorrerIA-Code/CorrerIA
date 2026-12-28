"""O banco SQLite do app: os dados que antes ficavam em arquivos JSON no /data. Igual nos apps em Python (tools/iguais.py); o
banco.js é o mesmo combinado, nos apps em Node.

Cada arquivo de antes é um «documento» com nome. As listas e os mapas dele que o app indica viram tabelas (uma linha por
registro, com o registro inteiro em JSON na coluna dados); o resto fica na tabela geral. Ler devolve o mesmo objeto que foi
gravado, e gravar só mexe nas linhas que mudaram. As visões (v_...) abrem os campos em colunas, para o Excel e o Power BI.

Na primeira abertura, os arquivos de antes passam para o banco: monta ao lado, relê, compara e só então vale. Os arquivos vão
para antes-do-sqlite/, e o app nunca os apaga. Se algo não bate, o app continua nos arquivos e tenta de novo ao reiniciar.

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

FORMATO = "1"
NOME = re.compile(r"^[a-z][a-z0-9_]{0,40}$")
DELES = {"meta", "docs", "geral"}


class Estragou(ValueError):
    """O banco existe e não abre, ou o que está nele não é o que devia."""


def _texto(v):
    t = json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    try:
        t.encode("utf-8")
        return t
    except UnicodeEncodeError:  # meio emoji, de um texto cortado: vai escrito como \ud83d, e volta igual
        return json.dumps(v, separators=(",", ":"))


def _sem_corte(d):
    """O que o app grava não pode ter meio emoji: a tela e o Exportar escrevem em UTF-8, e a casa inteira não abriria mais. Como nos arquivos
    de antes, quem grava recebe o UnicodeEncodeError, e nada muda."""
    json.dumps(d, ensure_ascii=False).encode("utf-8")


def _marca(t):
    return hashlib.blake2b(t.encode("utf-8"), digest_size=16).digest()


def _sha(arq):
    with open(arq, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _agora():
    return datetime.now().isoformat(timespec="seconds")


def _carimbo():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def colunas(tabela, campos, extra=""):
    """O SELECT de uma visão: campos é uma lista de (nome da coluna, caminho no registro), como ("nome", "$.nome"). Um caminho que não
    começa com $ é uma conta do SQL."""
    pedacos = [f"json_extract(dados, '{c}') AS \"{n}\"" if c.startswith("$") else f'{c} AS "{n}"' for n, c in campos]
    return f"SELECT {', '.join(pedacos)} FROM {tabela} {extra} ORDER BY ordem"


class Banco:
    def __init__(self, pasta, app, docs, visoes=None, versao="", log=print, perdeu=None):
        """docs: {nome: {"arquivo": "x.json", "listas": {chave: tabela}, "mapas": {chave: tabela}, "principal": True, "nova": função}}. nova(d): no
        documento principal, diz se ele é o de uma casa que ninguém usou (só com o que já vem pronto). visoes: {"v_nome": "SELECT..."}.
        perdeu(texto): recebe o documento principal que ficou de fora quando havia dois."""
        self.pasta, self.app, self.docs, self.visoes = pasta, app, docs, visoes or {}
        self.versao, self.log, self.perdeu = str(versao), log, perdeu
        self.arquivo = os.path.join(pasta, app + ".db")
        self.copia = os.path.join(pasta, app + "-copia.db")
        self.antes = os.path.join(pasta, "antes-do-sqlite")
        self.principal = next(n for n, d in docs.items() if d.get("principal"))
        self.trava = threading.RLock()
        tabelas = [t for d in docs.values() for t in self._tabelas(d).values()]
        if len(set(tabelas)) != len(tabelas) or any(not NOME.match(t) or t in DELES for t in tabelas) or any(not re.match(r"^v_[a-z0-9_]+$", v) for v in self.visoes):
            raise ValueError("banco: nome de tabela ou de visão repetido ou inválido")
        self.esquecer()

    @staticmethod
    def _tabelas(d):
        """{chave do topo: tabela}, as listas e os mapas juntos."""
        return {**d.get("listas", {}), **d.get("mapas", {})}

    def esquecer(self):
        """O que está só na memória: usado nos testes e quando o arquivo é trocado por outro."""
        self._marcas, self._olhou, self._desistiu, self.falhou = {}, False, False, ""

    # ---------------------------------------------------------------- abrir

    @contextlib.contextmanager
    def _abrir(self, arq=None, cria=False):
        """Uma ligação só para esta operação. Os erros do SQLite saem como os de um arquivo: ValueError, o conteúdo não presta; OSError, o
        disco não deixou. Só o _criar cria o arquivo: sem isso, um que sumiu nesse instante viraria um banco vazio."""
        c = None
        try:
            c = sqlite3.connect(f"{pathlib.Path(arq or self.arquivo).absolute().as_uri()}?mode={'rwc' if cria else 'rw'}", uri=True, timeout=5, isolation_level=None)
            c.execute("PRAGMA synchronous=FULL")
            c.execute("PRAGMA temp_store=MEMORY")  # pôr em ordem uma lista de mais de uns 2 MB pede um arquivo numa pasta que o app não pode usar
            yield c
        except sqlite3.OperationalError as e:
            if re.search(r"no such (table|column)|malformed", str(e)):
                raise Estragou(f"o banco não tem o que devia: {e}") from e
            raise OSError(f"o banco não abriu: {e}") from e
        except sqlite3.Error as e:
            raise Estragou(f"o banco estragou: {e}") from e
        finally:
            if c:
                c.close()

    def _criar(self, arq):
        """Um banco vazio neste caminho, com as tabelas e as visões."""
        with self._abrir(arq, cria=True) as c:
            c.execute("PRAGMA journal_mode=DELETE")
            c.execute("BEGIN IMMEDIATE")
            c.execute("CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT NOT NULL) WITHOUT ROWID")
            c.execute("CREATE TABLE docs (doc TEXT PRIMARY KEY, gravado_em TEXT NOT NULL, vez INTEGER NOT NULL) WITHOUT ROWID")
            c.execute("CREATE TABLE geral (doc TEXT NOT NULL, chave TEXT NOT NULL, ordem INTEGER NOT NULL, dados TEXT NOT NULL, PRIMARY KEY (doc, chave)) WITHOUT ROWID")
            c.executemany("INSERT INTO meta VALUES (?, ?)", [("formato", FORMATO), ("app", self.app), ("id", secrets.token_hex(8)), ("criado_em", _agora())])
            c.execute("COMMIT")
            self._desenho(c)
        with contextlib.suppress(OSError):
            os.chmod(arq, 0o600)

    def _desenho(self, c):
        """As tabelas que faltam e as visões, quando esta versão do app tem outras."""
        tabelas = sorted(t for d in self.docs.values() for t in self._tabelas(d).values())
        quer = hashlib.sha256(json.dumps([tabelas, sorted(self.visoes.items())]).encode()).hexdigest()
        tem = dict(c.execute("SELECT chave, valor FROM meta WHERE chave IN ('visoes', 'versao', 'formato')"))
        if tem.get("formato") != FORMATO:
            raise Estragou(f"o banco é do formato {tem.get('formato')}, e este app lê o {FORMATO}")
        if tem.get("visoes") == quer and tem.get("versao") == self.versao:
            return
        c.execute("BEGIN IMMEDIATE")
        for t in tabelas:
            c.execute(f"CREATE TABLE IF NOT EXISTS {t} (id TEXT PRIMARY KEY, ordem INTEGER NOT NULL, dados TEXT NOT NULL)")
        for (v,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'view' AND name LIKE 'v\\_%' ESCAPE '\\'").fetchall():
            c.execute(f'DROP VIEW "{v}"')
        for v, sql in self.visoes.items():
            c.execute(f"CREATE VIEW {v} AS {sql}")
        c.executemany("INSERT OR REPLACE INTO meta VALUES (?, ?)", [("visoes", quer), ("versao", self.versao)])
        c.execute("COMMIT")

    def _nascer(self):
        """Uma casa nova: o banco vazio, montado ao lado e trocado de nome (nunca um arquivo pela metade)."""
        os.makedirs(self.pasta, exist_ok=True)
        novo = self.arquivo + ".montando"
        self._tirar(novo)
        self._criar(novo)
        self._trocar(novo, self.arquivo)

    @staticmethod
    def _tirar(arq):
        for a in (arq, arq + "-journal"):
            with contextlib.suppress(FileNotFoundError):
                os.remove(a)

    def _trocar(self, de, para):
        with open(de, "rb+") as f:
            os.fsync(f.fileno())
        with contextlib.suppress(FileNotFoundError):  # o diário do que sai: o SQLite o aplicaria no que entra
            os.remove(para + "-journal")
        os.replace(de, para)
        self._firmar(os.path.dirname(para))

    @staticmethod
    def _firmar(pasta):
        """A troca de nome gravada no disco: sem isto, faltar luz logo depois pode desfazê-la."""
        with contextlib.suppress(OSError):  # o Windows não abre uma pasta assim
            fd = os.open(pasta, os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)

    # ---------------------------------------------------------------- os arquivos de antes

    def _antigo(self, doc):
        return os.path.join(self.pasta, self.docs[doc]["arquivo"])

    def _antigos(self):
        return [n for n in self.docs if os.path.exists(self._antigo(n))]

    def _ler_antigo(self, doc):
        with open(self._antigo(doc), encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            raise ValueError(f"o {self.docs[doc]['arquivo']} não tem os dados do app")
        return d

    def _gravar_antigo(self, doc, d):
        arq = self._antigo(doc)
        os.makedirs(self.pasta, exist_ok=True)
        tmp = f"{arq}.{secrets.token_hex(4)}.tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(_texto(d))
                f.flush()
                os.fsync(f.fileno())
            with contextlib.suppress(OSError):
                os.chmod(tmp, 0o600)
            os.replace(tmp, arq)
        except BaseException:
            with contextlib.suppress(OSError):
                os.remove(tmp)
            raise
        self._firmar(self.pasta)

    def _guardar_antigo(self, doc):
        """O arquivo de antes vai para antes-do-sqlite/, com a data no nome quando já há um lá."""
        arq = self._antigo(doc)
        os.makedirs(self.antes, exist_ok=True)
        nome, fim = os.path.splitext(self.docs[doc]["arquivo"])
        para = os.path.join(self.antes, nome + fim)
        n = 0
        while os.path.exists(para):
            n += 1
            para = os.path.join(self.antes, f"{nome}-{_carimbo()}{'-' + str(n) if n > 1 else ''}{fim}")
        os.replace(arq, para)
        self._firmar(self.antes)

    def _vale(self):
        """True: o banco vale (ou é uma casa nova). False: por agora, valem os arquivos de antes."""
        if os.path.exists(self.arquivo):
            if not self._olhou:
                try:
                    with self._abrir() as c:
                        self._desenho(c)
                except OSError as e:  # sem espaço para as visões desta versão: o que está guardado se lê assim mesmo, e a próxima vez tenta de novo
                    self.log("Banco: as visões ficam como estavam:", e)
                    return True
                self._olhou = True
                self._sobras()
            return True
        if self._desistiu:
            return False
        if self._antigos():
            return self._passar()
        if self.copia_boa():  # o banco sumiu, e não é uma casa nova
            self.log("Banco: o arquivo sumiu, e a cópia do dia entrou no lugar, a de", self.refazer())
        return True

    def _passar(self):
        """A primeira abertura: os arquivos de antes viram o banco. Devolve se passou."""
        lidos, ruins, novo = {}, [], self.arquivo + ".montando"
        for doc in self._antigos():
            try:
                lidos[doc] = self._ler_antigo(doc)
            except OSError:  # o cartão não leu desta vez: nada muda
                return False
            except ValueError as e:
                if doc == self.principal:  # quem sabe voltar a uma versão boa é o app; depois disso, passa
                    return False
                ruins.append(doc)
                self.log(f"Banco: o {self.docs[doc]['arquivo']} não abriu e fica guardado como está:", e)
        try:
            self._tirar(novo)
            self._criar(novo)
            with self._abrir(novo) as c:
                for doc, d in lidos.items():
                    self._por(c, doc, d)
                    c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", ("antes:" + doc, _sha(self._antigo(doc))))
            with self._abrir(novo) as c:
                for doc, d in lidos.items():
                    self._conferir_igual(c, doc, d)
                if c.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                    raise Estragou("o banco novo não passou na conferência")
            self._trocar(novo, self.arquivo)
        except (OSError, ValueError, sqlite3.Error) as e:
            self._marcas.clear()
            with contextlib.suppress(OSError):
                self._tirar(novo)
            self._desistiu, self.falhou = True, str(e)[:200]
            self.log("Banco: os dados não passaram, e o app segue nos arquivos de antes:", e)
            return False
        self._olhou = True
        for doc in [*lidos, *ruins]:
            try:
                self._guardar_antigo(doc)
            except OSError as e:  # o banco já vale; na próxima abertura, o arquivo sai dali
                self.log("Banco: um arquivo de antes ficou no lugar:", e)
        self.log(f"Banco: os dados passaram para o {os.path.basename(self.arquivo)} ({', '.join(lidos) or 'vazio'}); os arquivos de antes estão em antes-do-sqlite.")
        return True

    def _conferir_igual(self, c, doc, d):
        if _texto(self._montar(c, doc)) != _texto(d):
            raise Estragou(f"o que está no banco não é igual ao {self.docs[doc]['arquivo']}")

    def _quantos(self, d):
        """Quantos registros há nas listas e nos mapas do documento principal."""
        return sum(len(d[k]) for k in self._tabelas(self.docs[self.principal]) if isinstance(d.get(k), (list, dict)))

    def _sobras(self):
        """O banco e um arquivo de antes ao mesmo tempo. O mesmo que já passou: faltou só tirar dali (faltou luz). Um documento que o banco não
        tem: entra. Outro: a pessoa usou uma versão antiga do app depois; vale o mais novo, se alguém mexeu nele e ele tem ao menos metade
        dos registros (uma casa vazia não toma o lugar da cheia). O que perde fica em antes-do-sqlite/, e o app o põe nas Versões anteriores."""
        antigos = self._antigos()
        if not antigos:
            return
        try:
            with self._abrir() as c:
                shas = dict(c.execute("SELECT chave, valor FROM meta WHERE chave LIKE 'antes:%'"))
                quando = dict(c.execute("SELECT doc, gravado_em FROM docs"))
            novos = [n for n in antigos if shas.get("antes:" + n) != _sha(self._antigo(n))]
            vale, perdido = False, None
            if self.principal in novos and self.principal in quando:
                try:
                    velho, atual = self._ler_antigo(self.principal), self.ler(self.principal)
                    nova = self.docs[self.principal].get("nova") or (lambda d: False)
                    vale = (not nova(velho)
                            and datetime.fromtimestamp(os.path.getmtime(self._antigo(self.principal))).isoformat(timespec="seconds") > quando[self.principal]
                            and self._quantos(velho) * 2 >= self._quantos(atual))
                    perdido = atual if vale else velho
                except Estragou:
                    raise
                except ValueError:
                    vale = False
            entram = {}
            for doc in novos:
                if doc not in quando or vale:
                    try:
                        entram[doc] = self._ler_antigo(doc)
                    except ValueError as e:
                        self.log(f"Banco: o {self.docs[doc]['arquivo']} não abriu e fica guardado como está:", e)
            if entram:  # todos de uma vez, numa cópia que troca de nome: faltar luz no meio não deixa metade de cada um
                if vale:
                    os.makedirs(self.antes, exist_ok=True)
                    self._copiar(os.path.join(self.antes, f"{self.app}-{_carimbo()}.db"))
                novo = self.arquivo + ".montando"
                self._copiar(novo)
                self._marcas.clear()
                with self._abrir(novo) as c:
                    for doc, d in entram.items():
                        self._por(c, doc, d, confere=True)
                        c.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", ("antes:" + doc, _sha(self._antigo(doc))))
                self._trocar(novo, self.arquivo)
                self.log(f"Banco: entrou no banco o que estava em {', '.join(self.docs[n]['arquivo'] for n in entram)}.")
            if perdido is not None and self.perdeu:
                self.perdeu(json.dumps(perdido, ensure_ascii=False, indent=1))
            for doc in antigos:
                self._guardar_antigo(doc)
        except OSError as e:
            self._olhou = False  # tenta de novo na próxima vez
            self.log("Banco: um arquivo de antes ficou no lugar:", e)

    # ---------------------------------------------------------------- ler e gravar

    def existe(self, doc):
        """O documento está guardado (também quando o arquivo dele não abre)."""
        with self.trava:
            try:
                if not self._vale():
                    return os.path.exists(self._antigo(doc))
                if not os.path.exists(self.arquivo):
                    return False
                with self._abrir() as c:
                    return bool(c.execute("SELECT 1 FROM docs WHERE doc = ?", (doc,)).fetchone())
            except (ValueError, OSError):
                return True

    def caminho(self):
        """O arquivo em que o documento principal está agora."""
        return self.arquivo if os.path.exists(self.arquivo) else self._antigo(self.principal)

    def vez(self, doc):
        """Um número que muda a cada gravação do documento; 0 sem ele."""
        with self.trava:
            try:
                if not self._vale():
                    return os.stat(self._antigo(doc)).st_mtime_ns
                if not os.path.exists(self.arquivo):
                    return 0
                with self._abrir() as c:
                    r = c.execute("SELECT vez FROM docs WHERE doc = ?", (doc,)).fetchone()
                return r[0] if r else 0
            except (ValueError, OSError):
                return 0

    def ler(self, doc):
        """O documento inteiro, um objeto novo a cada vez. FileNotFoundError: não há; ValueError: estragou; OSError: o disco não leu."""
        with self.trava:
            if not self._vale():
                return self._ler_antigo(doc)
            if not os.path.exists(self.arquivo):
                raise FileNotFoundError(self.arquivo)
            with self._abrir() as c:
                c.execute("BEGIN")
                return self._montar(c, doc)

    def _montar(self, c, doc):
        if not c.execute("SELECT 1 FROM docs WHERE doc = ?", (doc,)).fetchone():
            raise FileNotFoundError(f"{doc} em {self.arquivo}")
        out, listas = {}, self.docs[doc].get("listas", {})
        tabelas = self._tabelas(self.docs[doc])
        for chave, dados in c.execute("SELECT chave, dados FROM geral WHERE doc = ? ORDER BY ordem", (doc,)).fetchall():
            nome = chave[1:]
            if chave[:1] != "@" or nome[:1] == "@":
                out[nome if chave[:1] == "@" else chave] = json.loads(dados)
            elif nome not in tabelas:
                raise Estragou(f"o banco guarda «{nome}» de um jeito que este app não conhece")
            elif nome in listas:
                out[nome] = json.loads("[" + ",".join(x for (x,) in c.execute(f"SELECT dados FROM {tabelas[nome]} ORDER BY ordem")) + "]")
            else:
                out[nome] = {k: json.loads(x) for k, x in c.execute(f"SELECT id, dados FROM {tabelas[nome]} ORDER BY ordem")}
        return out

    def _linhas(self, doc, d):
        """{tabela: {id: (ordem, texto)}} do documento; "geral" é o resto do topo."""
        out, listas, tabelas = {"geral": {}}, self.docs[doc].get("listas", {}), self._tabelas(self.docs[doc])
        for t in tabelas.values():
            out[t] = {}
        for i, (k, v) in enumerate(d.items()):
            tab = tabelas.get(k)
            if not tab or not isinstance(v, list if k in listas else dict):
                out["geral"]["@" + k if k[:1] == "@" else k] = (i, _texto(v))
                continue
            out["geral"]["@" + k] = (i, _texto({"tabela": tab}))
            if k in listas:
                for n, x in enumerate(v):
                    i_d = x.get("id") if isinstance(x, dict) else None
                    i_d = str(i_d) if isinstance(i_d, (str, int)) and not isinstance(i_d, bool) and i_d != "" else ""
                    if not i_d or i_d in out[tab]:
                        i_d = f"#{n}"
                        while i_d in out[tab]:
                            i_d += "#"
                    out[tab][i_d] = (n, _texto(x))
            else:
                for n, (ch, x) in enumerate(v.items()):
                    out[tab][ch if isinstance(ch, str) else _texto(ch)] = (n, _texto(x))
        return out

    def _por(self, c, doc, d, confere=False):
        """As linhas que mudaram, numa transação só. Devolve quantas mexeu."""
        linhas, mexeu = self._linhas(doc, d), 0
        c.execute("BEGIN IMMEDIATE")
        try:
            i_d = c.execute("SELECT valor FROM meta WHERE chave = 'id'").fetchone()[0]
            r = c.execute("SELECT vez FROM docs WHERE doc = ?", (doc,)).fetchone()
            vez = r[0] if r else 0
            m = self._marcas.get(doc)
            antes = m[1] if m and m[0] == (i_d, vez) else self._reler(c, doc, linhas)
            for t, novas in linhas.items():
                velhas, onde = antes.get(t, {}), ("doc = ? AND chave = ?" if t == "geral" else "id = ?")
                pre = (doc,) if t == "geral" else ()
                for k in [k for k in velhas if k not in novas]:
                    c.execute(f"DELETE FROM {t} WHERE {onde}", (*pre, k))
                    mexeu += 1
                for k, (ordem, texto) in novas.items():
                    v, h = velhas.get(k), _marca(texto)
                    if v == (ordem, h):
                        continue
                    if v and v[1] == h:
                        c.execute(f"UPDATE {t} SET ordem = ? WHERE {onde}", (ordem, *pre, k))
                    else:
                        c.execute(f"INSERT OR REPLACE INTO {t} VALUES ({', '.join('?' * (len(pre) + 3))})", (*pre, k, ordem, texto))
                    mexeu += 1
            c.execute("INSERT OR REPLACE INTO docs VALUES (?, ?, ?)", (doc, _agora(), vez + 1))
            if confere:
                self._conferir_igual(c, doc, d)
            c.execute("COMMIT")
        except BaseException:
            self._marcas.pop(doc, None)
            if c.in_transaction:
                c.execute("ROLLBACK")
            raise
        self._marcas[doc] = ((i_d, vez + 1), {t: {k: (o, _marca(x)) for k, (o, x) in ls.items()} for t, ls in linhas.items()})
        return mexeu

    @staticmethod
    def _reler(c, doc, linhas):
        """O que está no banco agora, como as marcas da memória."""
        out = {}
        for t in linhas:
            sql = "SELECT chave, ordem, dados FROM geral WHERE doc = ?" if t == "geral" else f"SELECT id, ordem, dados FROM {t}"
            out[t] = {k: (o, _marca(x)) for k, o, x in c.execute(sql, (doc,) if t == "geral" else ())}
        return out

    def gravar(self, doc, d):
        """Guarda o documento. Devolve quantas linhas mudaram."""
        _sem_corte(d)
        with self.trava:
            if not self._vale():
                self._gravar_antigo(doc, d)
                return 1
            if not os.path.exists(self.arquivo):
                self._nascer()
                self._olhou = True
            with self._abrir() as c:
                return self._por(c, doc, d)

    def apagar(self, doc):
        """O documento sai: as linhas dele, não o arquivo."""
        with self.trava:
            if not self._vale():
                with contextlib.suppress(FileNotFoundError):
                    os.remove(self._antigo(doc))
            elif os.path.exists(self.arquivo):
                self._marcas.pop(doc, None)
                with self._abrir() as c:
                    c.execute("BEGIN IMMEDIATE")
                    for t in self._tabelas(self.docs[doc]).values():
                        c.execute(f"DELETE FROM {t}")
                    c.execute("DELETE FROM geral WHERE doc = ?", (doc,))
                    c.execute("DELETE FROM docs WHERE doc = ?", (doc,))
                    c.execute("COMMIT")

    def texto(self, doc):
        """O documento em JSON, como o arquivo de antes: para as Versões anteriores e o Exportar."""
        d = self.ler(doc)
        try:
            _sem_corte(d)
        except UnicodeEncodeError:  # de um arquivo de antes
            return json.dumps(d, indent=1)
        return json.dumps(d, ensure_ascii=False, indent=1)

    # ---------------------------------------------------------------- conferir, voltar e copiar

    def conferir(self, arq=None):
        """Vazio quando o banco está inteiro (ou não há banco); senão, o que há de errado. OSError: não deu para olhar agora (ocupado, o cartão
        que não leu desta vez), e isso não é um banco estragado."""
        with self.trava:
            if not arq and not os.path.exists(self.arquivo):
                return ""
            try:
                with self._abrir(arq) as c:
                    r = c.execute("PRAGMA quick_check").fetchone()[0]
                    c.execute("SELECT count(*) FROM docs").fetchone()
                return "" if r == "ok" else str(r)[:200]
            except ValueError as e:
                return str(e)[:200] or "não abre"

    def copia_boa(self):
        """De quando é a cópia do dia, se ela está inteira; senão, ""."""
        with self.trava:
            try:
                if not os.path.exists(self.copia) or self.conferir(self.copia):
                    return ""
            except OSError:
                return ""
            return datetime.fromtimestamp(os.path.getmtime(self.copia)).isoformat(timespec="seconds")

    def da_copia(self, doc):
        """O documento como está na cópia do dia. FileNotFoundError: não estava lá."""
        with self.trava, self._abrir(self.copia) as c:
            return self._montar(c, doc)

    def ordem_da_volta(self, versoes):
        """Onde procurar os dados bons quando os de agora não abrem, do mais novo para o mais velho: [(quando, a versão, ou None na cópia do
        dia)]. versoes: [(quando, a versão, ficou de fora?)]; a que ficou de fora leva a hora de agora, mas é de uma versão antiga: só por último."""
        em = self.copia_boa() if os.path.exists(self.arquivo) else ""
        tudo = [(q or "", v, f) for q, v, f in versoes] + ([(em, None, False)] if em else [])
        return [(q, v) for q, v, f in sorted(tudo, key=lambda x: (not x[2], x[0][:19]), reverse=True)]

    def refazer(self, docs=None):
        """O banco não abre, e a cópia do ruim já ficou ao lado (quem guarda é o app): o lugar dele recebe a cópia do dia, quando ela está
        inteira, ou um banco vazio. docs: os documentos que entram no novo antes da troca (sem conseguir, o ruim continua no lugar, e o app
        não abre como uma casa nova). Devolve de quando é a cópia do dia, ou ""."""
        with self.trava:
            self._marcas.clear()
            novo, em = self.arquivo + ".montando", self.copia_boa()
            self._tirar(novo)
            if em:
                shutil.copyfile(self.copia, novo)
                with contextlib.suppress(OSError):
                    os.chmod(novo, 0o600)
                with self._abrir(novo) as c:  # outro banco, para nenhuma marca da memória servir por engano
                    c.execute("UPDATE meta SET valor = ? WHERE chave = 'id'", (secrets.token_hex(8),))
                    self._desenho(c)
            else:
                self._criar(novo)
            if docs:
                with self._abrir(novo) as c:
                    for n, d in docs.items():
                        self._por(c, n, d, confere=True)
            self._tirar(self.arquivo + "-journal")  # o do banco ruim não pode mexer no novo
            self._trocar(novo, self.arquivo)
            self._olhou = True
            return em

    def repor(self, doc, d):
        """O documento que veio de outro lugar (uma versão anterior, um backup), quando o de agora não abriu. O banco só é refeito se estiver
        mesmo ruim: o disco que falhou uma vez não pode trocar a Conversa de hoje pela da cópia do dia. Os outros documentos que ainda abrem
        passam para o novo; os que não abrem ficam como na cópia do dia."""
        _sem_corte(d)
        with self.trava:
            if os.path.exists(self.arquivo):
                try:
                    self.ler(doc)
                    ruim = self.conferir()
                except FileNotFoundError:
                    ruim = self.conferir()
                except ValueError as e:
                    ruim = str(e) or "não abre"
                if ruim:
                    outros = {}
                    for n in self.docs:
                        with contextlib.suppress(OSError, ValueError):
                            if n != doc:
                                outros[n] = self.ler(n)
                    self.refazer({**outros, doc: d})
                    return
            self.gravar(doc, d)

    def _copiar(self, para):
        """Uma cópia inteira do banco, feita pelo próprio SQLite."""
        tmp = para + ".tmp"
        try:
            self._tirar(tmp)  # o de uma cópia que a falta de luz cortou
            with self._abrir() as c:
                c.execute("VACUUM INTO ?", (tmp,))
            with contextlib.suppress(OSError):
                os.chmod(tmp, 0o600)
            self._trocar(tmp, para)
        finally:
            with contextlib.suppress(OSError):
                self._tirar(tmp)

    def copia_do_dia(self, horas=24):
        """Uma vez por dia, o <app>-copia.db. Só com o banco inteiro: a cópia boa nunca é trocada por uma ruim. Devolve se copiou."""
        with self.trava:
            if not self._vale() or not os.path.exists(self.arquivo):
                return False
            with contextlib.suppress(OSError):
                if time.time() - os.path.getmtime(self.copia) < horas * 3600:
                    return False
            ruim = self.conferir()
            if ruim:
                self.log("Banco: sem a cópia do dia:", ruim)
                return False
            self._copiar(self.copia)
            return True

    def baixar(self):
        """Os bytes de uma cópia do banco, para abrir em outro programa."""
        with self.trava:
            if not self._vale() or not os.path.exists(self.arquivo):
                raise ValueError("O banco de dados aparece depois da primeira gravação.")
            arq = os.path.join(self.pasta, f"{self.app}-baixar.db")
            try:
                self._copiar(arq)
                with open(arq, "rb") as f:
                    return f.read()
            finally:
                with contextlib.suppress(OSError):
                    self._tirar(arq)
