"""O banco com leitura e gravação linha a linha, para o que cresce sem parar (as conversas da tela): o resto do documento nem é aberto."""
import contextlib
import json
import os
import shutil

from shared import database

BIG_FILE = 10_000_000


def _after(prefix):
    """O primeiro texto depois de todos os que começam assim; sem prefixo, depois de todos."""
    return prefix[:-1] + chr(ord(prefix[-1]) + 1) if prefix else chr(0x10ffff)


class RowDatabase(database.Database):
    """Só para as chaves em `mapas`: {id: registro}. Sem o banco (os arquivos de antes), o arquivo inteiro é lido e gravado."""

    def _table(self, doc, key):
        return self.docs[doc]["mapas"][key]

    def _whole_map(self, doc, key):
        try:
            records = self._read_old(doc).get(key)
        except FileNotFoundError:
            return {}
        return records if isinstance(records, dict) else {}

    def rows(self, doc, key, prefix, last=0, until="", path=""):
        """[(id, registro)] dos ids que começam com prefix, na ordem deles. last: só os últimos; until: antes deste id; path: só este campo ($.texto)."""
        with self.lock:
            if not self._is_valid():
                found = sorted((k, v) for k, v in self._whole_map(doc, key).items() if k.startswith(prefix) and (not until or k < until))
                return [(k, v.get(path[2:]) if path else v) for k, v in (found[-last:] if last else found)]
            if not os.path.exists(self.file):
                return []
            column = "json_extract(dados, ?)" if path else "dados"
            sql = f"SELECT id, {column} FROM {self._table(doc, key)} WHERE id >= ? AND id < ? ORDER BY id DESC{' LIMIT ?' if last else ''}"
            with self._open() as c:
                found = c.execute(sql, (*((path,) if path else ()), prefix, until or _after(prefix), *((last,) if last else ()))).fetchall()
            return [(k, v if path else json.loads(v)) for k, v in reversed(found)]

    def fields(self, doc, key, prefixes, path):
        """Um de cada vez, na ordem de prefixes, (prefixo, [o campo de cada linha dele]): a busca para no meio sem ler o resto."""
        with self.lock:
            if not self._is_valid():
                whole = self._whole_map(doc, key)
                for prefix in prefixes:
                    yield prefix, [v.get(path[2:]) for k, v in sorted(whole.items()) if k.startswith(prefix)]
            elif os.path.exists(self.file):
                with self._open() as c:
                    for prefix in prefixes:
                        yield prefix, [v for (v,) in c.execute(f"SELECT json_extract(dados, ?) FROM {self._table(doc, key)} WHERE id >= ? AND id < ? ORDER BY id", (path, prefix, _after(prefix)))]

    def count(self, doc, key, prefix, until=""):
        """Quantos ids começam com prefix (e vêm antes de until)."""
        with self.lock:
            if not self._is_valid():
                return sum(k.startswith(prefix) and (not until or k < until) for k in self._whole_map(doc, key))
            if not os.path.exists(self.file):
                return 0
            with self._open() as c:
                return c.execute(f"SELECT count(*) FROM {self._table(doc, key)} WHERE id >= ? AND id < ?", (prefix, until or _after(prefix))).fetchone()[0]

    def change(self, doc, put=None, drop=None):
        """Numa transação só: tira os ids que começam com cada prefixo de drop ({chave: [prefixo ou (de, até antes de)]}) e grava os registros de put ({chave: {id:
        registro}})."""
        put, drop = put or {}, {key: [(p, _after(p)) if isinstance(p, str) else p for p in ranges] for key, ranges in (drop or {}).items()}
        database._without_cut(put)
        with self.lock:
            self._writes += 1
            if not self._is_valid():
                self._change_old(doc, put, drop)
                return
            if not os.path.exists(self.file):
                self._create_initial()
                self._looked_once = True
            with self._open() as c:
                c.execute("BEGIN IMMEDIATE")
                try:
                    self._change_rows(c, doc, put, drop)
                    c.execute("COMMIT")
                finally:
                    self._marks.pop(doc, None)
                    if c.in_transaction:
                        c.execute("ROLLBACK")

    def _change_rows(self, c, doc, put, drop):
        for order, (key, table) in enumerate(self.docs[doc]["mapas"].items()):
            c.execute("INSERT OR IGNORE INTO geral VALUES (?, ?, ?, ?)", (doc, "@" + key, order, database._text({"tabela": table})))
        for key, ranges in drop.items():
            c.executemany(f"DELETE FROM {self._table(doc, key)} WHERE id >= ? AND id < ?", ranges)
        for key, records in put.items():
            table = self._table(doc, key)
            c.executemany(f"INSERT INTO {table} VALUES (?, (SELECT COALESCE(MAX(rowid), 0) + 1 FROM {table}), ?) ON CONFLICT(id) DO UPDATE SET dados = excluded.dados",
                          [(k, database._text(v)) for k, v in records.items()])
        occasion = c.execute("SELECT vez FROM docs WHERE doc = ?", (doc,)).fetchone()
        c.execute("INSERT OR REPLACE INTO docs VALUES (?, ?, ?)", (doc, database._now(), (occasion[0] if occasion else 0) + 1))

    def _change_old(self, doc, put, drop):
        try:
            d = self._read_old(doc)
        except FileNotFoundError:
            d = {}
        for key in self.docs[doc]["mapas"]:
            d[key] = {**{k: v for k, v in (d.get(key) or {}).items() if not any(start <= k < end for start, end in drop.get(key, ()))}, **put.get(key, {})}
        self._write_old(doc, d)

    def replace_all(self, doc, d):
        """O documento inteiro no lugar do que havia, sem comparar linha com linha: o backup de anos de conversa volta em segundos."""
        maps = self.docs[doc]["mapas"]
        self.change(doc, {key: d[key] for key in maps if isinstance(d.get(key), dict)}, {key: [""] for key in maps})

    def _copy(self, to):
        """A cópia do banco grande é o arquivo como está, com quem grava esperando: refazer tudo, como o SQLite faria, para a casa por muito tempo."""
        if os.path.getsize(self.file) < BIG_FILE:
            super()._copy(to)
            return
        tmp = to + ".tmp"
        try:
            self._remove(tmp)
            with self._open() as c:
                c.execute("BEGIN")
                c.execute("SELECT count(*) FROM docs").fetchone()  # daqui até fechar, ninguém grava no arquivo
                shutil.copyfile(self.file, tmp)
            with contextlib.suppress(OSError):
                os.chmod(tmp, 0o600)
            self._replace(tmp, to)
        finally:
            with contextlib.suppress(OSError):
                self._remove(tmp)

    def check_rows(self, doc):
        """ValueError quando uma linha do documento não é um registro inteiro (o cartão com defeito). Quem confere é o SQLite, sem montar nada."""
        with self.lock:
            if not self._is_valid():
                self._read_old(doc)
            elif os.path.exists(self.file):
                with self._open() as c:
                    for table in self.docs[doc]["mapas"].values():
                        if c.execute(f"SELECT 1 FROM {table} WHERE NOT json_valid(dados) LIMIT 1").fetchone():
                            raise database.DatabaseDamaged(f"uma linha de {table} não abre")

    def raw_text(self, doc):
        """O documento em JSON sem montar os registros: para o Exportar e o backup de um documento grande."""
        with self.lock:
            if not self._is_valid() or not os.path.exists(self.file):
                return self.text(doc)
            with self._open() as c:
                c.execute("BEGIN")
                if not c.execute("SELECT 1 FROM docs WHERE doc = ?", (doc,)).fetchone():
                    raise FileNotFoundError(f"{doc} em {self.file}")
                return "{" + ",\n".join(f"{json.dumps(key)}: {{" + ",\n".join(f"{json.dumps(k)}: {data}" for k, data in c.execute(f"SELECT id, dados FROM {table}")) + "}"
                                        for key, table in self.docs[doc]["mapas"].items()) + "}"
