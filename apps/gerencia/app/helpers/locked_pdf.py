"""Abrir PDF com senha (as faturas dos bancos) só com a biblioteca padrão do Python, para a leitura por IA.

O conteúdo vem cifrado (o "Standard Security Handler" do formato PDF): RC4 de 40 ou 128 bits, AES de 128 ou de 256 bits (o mais comum nas
faturas de hoje). Com a senha certa, este módulo decifra cada texto e cada fluxo e grava um PDF novo, sem senha. Os objetos guardados
dentro de "object streams" viram objetos comuns, e a tabela de posições (xref) é refeita.

O Python não traz AES: a cifra está aqui, feita à mão (FIPS-197, conferida com os vetores dele nos testes). É lenta para arquivos
grandes, mas uma fatura de algumas centenas de KB abre em poucos segundos."""
import hashlib
import re
import struct
import time
import zlib
import contextlib


class WrongPassword(Exception):
    """Nenhuma das senhas abre o PDF."""


class InvalidPdf(Exception):
    """Não é um PDF que este módulo entende (estrutura quebrada ou cifra que não é a do padrão)."""


class TimedOut(InvalidPdf):
    """Passou do PRAZO: o leitor para, e não pula para o objeto seguinte."""


# ---------------------------------------------------------------------------------------------- AES (FIPS-197)

def _tables():
    exp, log = [0] * 512, [0] * 256
    x = 1
    for i in range(255):  # 3 gera o grupo multiplicativo de GF(2^8)
        exp[i] = x
        log[x] = i
        x ^= (x << 1) ^ (0x11B if x & 0x80 else 0)
        x &= 0xFF
    for i in range(255, 512):
        exp[i] = exp[i - 255]

    def mul(a, b):
        return exp[log[a] + log[b]] if a and b else 0

    sbox, inv = [0] * 256, [0] * 256
    for a in range(256):
        b = exp[255 - log[a]] if a else 0  # o inverso multiplicativo
        s = b
        for _ in range(4):
            b = ((b << 1) | (b >> 7)) & 0xFF
            s ^= b
        s ^= 0x63
        sbox[a], inv[s] = s, a
    te = [[0] * 256 for _ in range(4)]
    td = [[0] * 256 for _ in range(4)]
    for a in range(256):
        s, i = sbox[a], inv[a]
        w = (mul(s, 2) << 24) | (s << 16) | (s << 8) | mul(s, 3)
        v = (mul(i, 14) << 24) | (mul(i, 9) << 16) | (mul(i, 13) << 8) | mul(i, 11)
        for k in range(4):
            te[k][a] = ((w >> (8 * k)) | (w << (32 - 8 * k))) & 0xFFFFFFFF
            td[k][a] = ((v >> (8 * k)) | (v << (32 - 8 * k))) & 0xFFFFFFFF
    return sbox, inv, te, td


_SBOX, _INV, _TE, _TD = _tables()


class AES:
    """AES de 128 ou 256 bits, bloco a bloco (com tabelas de 32 bits)."""

    def __init__(self, key):
        nk = len(key) // 4
        if len(key) not in (16, 24, 32):
            raise ValueError("chave AES de 16, 24 ou 32 bytes")
        self.nr = nk + 6
        w = list(struct.unpack(f">{nk}I", key))
        rcon = 1
        for i in range(nk, 4 * (self.nr + 1)):
            t = w[i - 1]
            if i % nk == 0:
                t = ((t << 8) | (t >> 24)) & 0xFFFFFFFF
                t = (_SBOX[t >> 24] << 24) | (_SBOX[(t >> 16) & 255] << 16) | (_SBOX[(t >> 8) & 255] << 8) | _SBOX[t & 255]
                t ^= rcon << 24
                rcon = ((rcon << 1) ^ (0x11B if rcon & 0x80 else 0)) & 0xFF
            elif nk > 6 and i % nk == 4:
                t = (_SBOX[t >> 24] << 24) | (_SBOX[(t >> 16) & 255] << 16) | (_SBOX[(t >> 8) & 255] << 8) | _SBOX[t & 255]
            w.append(w[i - nk] ^ t)
        self.ek = w
        # a chave da volta (decifrar) é a mesma, de trás para frente, com InvMixColumns nas voltas do meio
        dk = []
        for r in range(self.nr, -1, -1):
            block = w[4 * r:4 * r + 4]
            if 0 < r < self.nr:
                block = [_TD[0][_SBOX[x >> 24]] ^ _TD[1][_SBOX[(x >> 16) & 255]] ^ _TD[2][_SBOX[(x >> 8) & 255]] ^ _TD[3][_SBOX[x & 255]]
                         for x in block]
            dk.extend(block)
        self.dk = dk

    def encrypt_block(self, b):
        k, (t0, t1, t2, t3) = self.ek, _TE
        s0, s1, s2, s3 = struct.unpack(">4I", b)
        s0 ^= k[0]
        s1 ^= k[1]
        s2 ^= k[2]
        s3 ^= k[3]
        for r in range(1, self.nr):
            j = 4 * r
            s0, s1, s2, s3 = (t0[s0 >> 24] ^ t1[(s1 >> 16) & 255] ^ t2[(s2 >> 8) & 255] ^ t3[s3 & 255] ^ k[j],
                              t0[s1 >> 24] ^ t1[(s2 >> 16) & 255] ^ t2[(s3 >> 8) & 255] ^ t3[s0 & 255] ^ k[j + 1],
                              t0[s2 >> 24] ^ t1[(s3 >> 16) & 255] ^ t2[(s0 >> 8) & 255] ^ t3[s1 & 255] ^ k[j + 2],
                              t0[s3 >> 24] ^ t1[(s0 >> 16) & 255] ^ t2[(s1 >> 8) & 255] ^ t3[s2 & 255] ^ k[j + 3])
        S, j = _SBOX, 4 * self.nr
        return struct.pack(">4I",
                           ((S[s0 >> 24] << 24) | (S[(s1 >> 16) & 255] << 16) | (S[(s2 >> 8) & 255] << 8) | S[s3 & 255]) ^ k[j],
                           ((S[s1 >> 24] << 24) | (S[(s2 >> 16) & 255] << 16) | (S[(s3 >> 8) & 255] << 8) | S[s0 & 255]) ^ k[j + 1],
                           ((S[s2 >> 24] << 24) | (S[(s3 >> 16) & 255] << 16) | (S[(s0 >> 8) & 255] << 8) | S[s1 & 255]) ^ k[j + 2],
                           ((S[s3 >> 24] << 24) | (S[(s0 >> 16) & 255] << 16) | (S[(s1 >> 8) & 255] << 8) | S[s2 & 255]) ^ k[j + 3])

    def decrypt_block(self, b):
        k, (t0, t1, t2, t3) = self.dk, _TD
        s0, s1, s2, s3 = struct.unpack(">4I", b)
        s0 ^= k[0]
        s1 ^= k[1]
        s2 ^= k[2]
        s3 ^= k[3]
        for r in range(1, self.nr):
            j = 4 * r
            s0, s1, s2, s3 = (t0[s0 >> 24] ^ t1[(s3 >> 16) & 255] ^ t2[(s2 >> 8) & 255] ^ t3[s1 & 255] ^ k[j],
                              t0[s1 >> 24] ^ t1[(s0 >> 16) & 255] ^ t2[(s3 >> 8) & 255] ^ t3[s2 & 255] ^ k[j + 1],
                              t0[s2 >> 24] ^ t1[(s1 >> 16) & 255] ^ t2[(s0 >> 8) & 255] ^ t3[s3 & 255] ^ k[j + 2],
                              t0[s3 >> 24] ^ t1[(s2 >> 16) & 255] ^ t2[(s1 >> 8) & 255] ^ t3[s0 & 255] ^ k[j + 3])
        S, j = _INV, 4 * self.nr
        return struct.pack(">4I",
                           ((S[s0 >> 24] << 24) | (S[(s3 >> 16) & 255] << 16) | (S[(s2 >> 8) & 255] << 8) | S[s1 & 255]) ^ k[j],
                           ((S[s1 >> 24] << 24) | (S[(s0 >> 16) & 255] << 16) | (S[(s3 >> 8) & 255] << 8) | S[s2 & 255]) ^ k[j + 1],
                           ((S[s2 >> 24] << 24) | (S[(s1 >> 16) & 255] << 16) | (S[(s0 >> 8) & 255] << 8) | S[s3 & 255]) ^ k[j + 2],
                           ((S[s3 >> 24] << 24) | (S[(s2 >> 16) & 255] << 16) | (S[(s1 >> 8) & 255] << 8) | S[s0 & 255]) ^ k[j + 3])

    def encrypt_cbc(self, data, iv):
        """Sem preenchimento (o tamanho já vem múltiplo de 16)."""
        out, ant = bytearray(), iv
        for i in range(0, len(data), 16):
            ant = self.encrypt_block(bytes(a ^ b for a, b in zip(data[i:i + 16], ant)))
            out += ant
        return bytes(out)

    def decrypt_cbc(self, data, iv):
        out, ant = bytearray(), iv
        for i in range(0, len(data) - len(data) % 16, 16):
            block = data[i:i + 16]
            out += bytes(a ^ b for a, b in zip(self.decrypt_block(block), ant))
            ant = block
        return bytes(out)


def rc4(key, data):
    s = list(range(256))
    j = 0
    n = len(key)
    for i in range(256):
        j = (j + s[i] + key[i % n]) & 255
        s[i], s[j] = s[j], s[i]
    out = bytearray(len(data))
    i = j = 0
    for k, c in enumerate(data):
        i = (i + 1) & 255
        j = (j + s[i]) & 255
        s[i], s[j] = s[j], s[i]
        out[k] = c ^ s[(s[i] + s[j]) & 255]
    return bytes(out)


def _aes_text(key, data):
    """AES no PDF: os 16 primeiros bytes são o vetor inicial; no fim, o preenchimento PKCS#5."""
    if len(data) < 32:
        return b""
    out = AES(key).decrypt_cbc(data[16:], data[:16])
    n = out[-1] if out else 0
    return out[:-n] if 1 <= n <= 16 and out.endswith(bytes([n]) * n) else out


# ---------------------------------------------------------------------------------------------- leitura do PDF

class Name(str):
    """Um nome do PDF (/Root vira Nome("Root"))."""


class Ref(tuple):
    """Uma referência a outro objeto: 12 0 R."""


_SPACE = b"\x00\t\n\x0c\r "
_DELIM = b"()<>[]{}/%"
_ESC = {ord("n"): b"\n", ord("r"): b"\r", ord("t"): b"\t", ord("b"): b"\b", ord("f"): b"\f", ord("("): b"(", ord(")"): b")", ord("\\"): b"\\"}


def _skip(d, i):
    n = len(d)
    while i < n:
        c = d[i]
        if c in _SPACE:
            i += 1
        elif c == 0x25:  # % comentário até o fim da linha
            while i < n and d[i] not in b"\r\n":
                i += 1
        else:
            break
    return i


def _literal_text(d, i):
    """O texto entre parênteses que começa em d[i] == '(': (bytes, fim)."""
    out, level, i, n = bytearray(), 1, i + 1, len(d)
    while i < n:
        c = d[i]
        if c == 0x5C:  # \
            i += 1
            if i >= n:
                break
            c = d[i]
            if c in _ESC:
                out += _ESC[c]
            elif 0x30 <= c <= 0x37:  # \ddd octal
                j = i
                while j < n and j < i + 3 and 0x30 <= d[j] <= 0x37:
                    j += 1
                out.append(int(d[i:j], 8) & 0xFF)
                i = j - 1
            elif c == 0x0D:  # \ no fim da linha: continua na próxima
                if i + 1 < n and d[i + 1] == 0x0A:
                    i += 1
            elif c != 0x0A:
                out.append(c)
        elif c == 0x28:
            level += 1
            out.append(c)
        elif c == 0x29:
            level -= 1
            if level == 0:
                return bytes(out), i + 1
            out.append(c)
        else:
            out.append(c)
        i += 1
    raise InvalidPdf("texto sem fim")


def _hex_text(d, i):
    j = d.index(b">", i)
    h = re.sub(rb"[^0-9A-Fa-f]", b"", d[i + 1:j])
    if len(h) % 2:
        h += b"0"
    return bytes.fromhex(h.decode()), j + 1


def _value(d, i):
    """Lê um valor do PDF a partir de d[i]: (valor, fim). Números, nomes, textos, listas, dicionários, referências."""
    i = _skip(d, i)
    c = d[i:i + 1]
    if c == b"<":
        if d[i + 1:i + 2] == b"<":
            out, i = {}, i + 2
            while True:
                i = _skip(d, i)
                if d[i:i + 2] == b">>":
                    return out, i + 2
                k, i = _value(d, i)
                v, i = _value(d, i)
                out[str(k)] = v
        return _hex_text(d, i)
    if c == b"[":
        out, i = [], i + 1
        while True:
            i = _skip(d, i)
            if d[i:i + 1] == b"]":
                return out, i + 1
            v, i = _value(d, i)
            out.append(v)
    if c == b"(":
        return _literal_text(d, i)
    if c == b"/":
        j = i + 1
        while j < len(d) and d[j] not in _SPACE and d[j] not in _DELIM:
            j += 1
        name = re.sub(rb"#([0-9A-Fa-f]{2})", lambda m: bytes([int(m.group(1), 16)]), d[i + 1:j])
        return Name(name.decode("latin-1")), j
    m = re.compile(rb"(\d+)\s+(\d+)\s+R(?![A-Za-z])").match(d, i)
    if m:
        return Ref((int(m.group(1)), int(m.group(2)))), m.end()
    m = re.compile(rb"[+-]?(\d+\.?\d*|\.\d+)").match(d, i)
    if m:
        t = m.group(0)
        return (float(t) if b"." in t else int(t)), m.end()
    m = re.compile(rb"true|false|null").match(d, i)
    if m:
        return {b"true": True, b"false": False, b"null": None}[m.group(0)], m.end()
    raise InvalidPdf(f"valor estranho na posição {i}")


_OBJ = re.compile(rb"(\d+)\s+(\d+)\s+obj\b")
# O que um PDF pode pedir ao leitor. O de uma fatura fica muito abaixo; o feito para travar o app para aqui
MAX_OPEN = 32 << 20  # os fluxos de dentro dele, somados, depois de descompactados
MAX_OBJECTS = 300_000  # as linhas das tabelas de posições
DUE_DATE = 20  # segundos


class _Reader:
    def __init__(self, data):
        self.d = data
        self.remains, self.rows, self.end = MAX_OPEN, MAX_OBJECTS, time.monotonic() + DUE_DATE
        self.xref = {}  # número -> ("n", posição, geração) ou ("c", número do object stream, índice)
        self.trailer = {}
        self._read_xref()

    # --- a tabela de posições (xref): a última atualização vale; tabela clássica ou fluxo (PDF 1.5+)
    def _read_xref(self):
        m = list(re.finditer(rb"startxref\s+(\d+)", self.d))
        pos, seen_items = (int(m[-1].group(1)) if m else -1), set()
        while 0 <= pos < len(self.d) and pos not in seen_items:
            seen_items.add(pos)
            if self.d.startswith(b"xref", _skip(self.d, pos)):
                trailer = self._table(_skip(self.d, pos))
                if isinstance(trailer.get("XRefStm"), int):
                    self._flow_xref(trailer["XRefStm"])
            else:
                trailer = self._flow_xref(pos)
            for k, v in trailer.items():
                self.trailer.setdefault(k, v)
            pos = trailer.get("Prev", -1) if isinstance(trailer.get("Prev"), int) else -1
        if not self.xref or "Root" not in self.trailer:
            self._scan()

    def _table(self, i):
        i += 4
        while True:
            i = _skip(self.d, i)
            if self.d.startswith(b"trailer", i):
                return _value(self.d, i + 7)[0]
            m = re.compile(rb"(\d+)\s+(\d+)").match(self.d, i)
            if not m:
                raise InvalidPdf("tabela xref quebrada")
            ini, qty_count = int(m.group(1)), int(m.group(2))
            i = m.end()
            self._spend(min(qty_count, len(self.d) // 18))
            for k in range(qty_count):
                i = _skip(self.d, i)
                e = re.compile(rb"(\d{10})\s(\d{5})\s([nf])").match(self.d, i)
                if not e:
                    raise InvalidPdf("linha da xref quebrada")
                if e.group(3) == b"n":
                    self.xref.setdefault(ini + k, ("n", int(e.group(1)), int(e.group(2))))
                else:
                    self.xref.setdefault(ini + k, ("f",))
                i = e.end()

    def _flow_xref(self, pos):
        num, gen, dic, data = self._object_at(pos)
        if not isinstance(dic, dict) or dic.get("Type") != "XRef" or data is None:
            raise InvalidPdf("xref não encontrada")
        uncooked = self.is_open(dic, data)
        w = dic.get("W") or [1, 2, 1]
        if not (isinstance(w, list) and len(w) >= 3 and all(isinstance(x, int) and 0 <= x <= 8 for x in w) and sum(w)):
            raise InvalidPdf("xref com colunas estranhas")
        index = dic.get("Index") or [0, dic.get("Size", 0)]
        size, j = sum(w), 0
        self._spend(len(uncooked) // size)
        for ini, qty_count in zip(index[0::2], index[1::2]):
            for k in range(qty_count):
                row = uncooked[j:j + size]
                j += size
                if len(row) < size:
                    break
                c = [int.from_bytes(row[sum(w[:x]):sum(w[:x + 1])], "big") for x in range(3)]
                kind = c[0] if w[0] else 1
                if kind == 1:
                    self.xref.setdefault(ini + k, ("n", c[1], c[2]))
                elif kind == 2:
                    self.xref.setdefault(ini + k, ("c", c[1], c[2]))
                else:
                    self.xref.setdefault(ini + k, ("f",))
        return dic

    def _scan(self):
        """Sem xref que preste: procura os objetos no arquivo (o último de cada número vale)."""
        for m in re.finditer(rb"(?:^|[\r\n])[\x00\t\f ]*(\d+)\s+(\d+)\s+obj\b", self.d):
            self._spend(1)
            self.xref[int(m.group(1))] = ("n", m.start(1), int(m.group(2)))
        for m in re.finditer(rb"trailer\s*(<<)", self.d):
            with contextlib.suppress(InvalidPdf):
                self.trailer.update(_value(self.d, m.start(1))[0])
        if "Root" not in self.trailer:  # só fluxos xref: o dicionário deles é o trailer
            for _num, ent in self.xref.items():
                try:
                    _, _, dic, _ = self._object_at(ent[1])
                except TimedOut:
                    raise
                except (InvalidPdf, ValueError, IndexError):
                    continue
                if isinstance(dic, dict) and dic.get("Type") == "XRef":
                    self.trailer.update(dic)
        if "Root" not in self.trailer:
            raise InvalidPdf("sem /Root")

    def _spend(self, rows):
        self.rows -= rows
        if self.rows < 0:
            raise InvalidPdf("objetos demais")

    def is_open(self, dic, data):
        """O fluxo descompactado, dentro do que resta do limite do PDF todo."""
        uncooked = _decode(dic, data, self.remains)
        self.remains -= len(uncooked)
        return uncooked

    # --- os objetos
    def _object_at(self, pos):
        """O objeto que começa em pos: (número, geração, valor, dados do fluxo ou None), mais as posições."""
        if time.monotonic() > self.end:
            raise TimedOut("o PDF demora demais para abrir")
        m = _OBJ.match(self.d, _skip(self.d, pos))
        if not m:
            raise InvalidPdf(f"objeto não encontrado em {pos}")
        ini = m.end()
        val, end = _value(self.d, ini)
        self._last = (ini, end, None)
        data = None
        j = _skip(self.d, end)
        if isinstance(val, dict) and self.d.startswith(b"stream", j):
            j += 6
            if self.d[j:j + 2] == b"\r\n":
                j += 2
            elif self.d[j:j + 1] in (b"\n", b"\r"):
                j += 1
            n = val.get("Length")
            if isinstance(n, Ref):
                n = self._is_int(n)
            if not isinstance(n, int) or not self.d.startswith(b"endstream", _skip(self.d, j + n)):
                k = self.d.find(b"endstream", j)
                if k < 0:
                    raise InvalidPdf("fluxo sem fim")
                n = k - j
                while n > 0 and self.d[j + n - 1] in b"\r\n":
                    n -= 1
            data = self.d[j:j + n]
            self._last = (ini, end, (j, j + n))
        return int(m.group(1)), int(m.group(2)), val, data

    def _is_int(self, ref):
        ent = self.xref.get(ref[0])
        if not ent or ent[0] != "n":
            return None
        m = _OBJ.match(self.d, _skip(self.d, ent[1]))
        if not m:
            return None
        v, _ = _value(self.d, m.end())
        return v if isinstance(v, int) else None

    def value(self, ref):
        """O valor de um objeto comum (não de dentro de object stream), para o dicionário de cifra."""
        if not isinstance(ref, Ref):
            return ref
        ent = self.xref.get(ref[0])
        if not ent or ent[0] != "n":
            raise InvalidPdf("objeto não encontrado")
        return self._object_at(ent[1])[2]


def unzip(data, limit=MAX_OPEN):
    """O zlib com limite. Um PDF de poucos MB que abre em vários GB (o anexo de um e-mail qualquer chega aqui sozinho)
    enchia a memória. Devolve o que deu para abrir, também do fluxo cortado no meio; acima do limite, InvalidPdf."""
    z = zlib.decompressobj()
    is_open = z.decompress(data, max(1, limit))
    if z.unconsumed_tail and z.decompress(z.unconsumed_tail, 1):
        raise InvalidPdf(f"um pedaço do PDF passa de {limit >> 20} MB depois de aberto")
    return is_open


def _png(data, columns, colors=1, bits=8):
    """O preditor PNG (/Predictor 10 a 15) dos fluxos de xref."""
    if not all(isinstance(x, int) and 0 < x <= y for x, y in ((columns, 1 << 16), (colors, 32), (bits, 16))):
        raise InvalidPdf("preditor estranho")
    if len(data) > 4 << 20:  # é feito letra a letra: só as tabelas de posições usam, e são pequenas
        raise InvalidPdf("tabela grande demais")
    bpp = max(1, colors * bits // 8)
    lin = columns * colors * bits // 8
    out, ant, i = bytearray(), bytearray(lin), 0
    while i + lin < len(data) + 1 and i < len(data):
        kind, row = data[i], bytearray(data[i + 1:i + 1 + lin])
        i += lin + 1
        for k in range(len(row)):
            a = row[k - bpp] if k >= bpp else 0
            b = ant[k] if k < len(ant) else 0
            c = ant[k - bpp] if k >= bpp else 0
            if kind == 1:
                row[k] = (row[k] + a) & 255
            elif kind == 2:
                row[k] = (row[k] + b) & 255
            elif kind == 3:
                row[k] = (row[k] + (a + b) // 2) & 255
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[k] = (row[k] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        out += row
        ant = row
    return bytes(out)


def _decode(dic, data, limit=MAX_OPEN):
    """Os dados de um fluxo sem compressão (só FlateDecode, com ou sem preditor: o que xref e object streams usam)."""
    f = dic.get("Filter")
    filters = f if isinstance(f, list) else [f] if f else []
    p = dic.get("DecodeParms")
    parms = p if isinstance(p, list) else [p] * len(filters)
    if len(filters) > 4:
        raise InvalidPdf("filtros demais")
    for filter_sel, parm in zip(filters, parms):
        if filter_sel not in ("FlateDecode", "Fl"):
            raise InvalidPdf(f"filtro {filter_sel} não suportado")
        data = unzip(data, limit)
        if isinstance(parm, dict) and (parm.get("Predictor") or 1) >= 10:
            data = _png(data, parm.get("Columns") or 1, parm.get("Colors") or 1, parm.get("BitsPerComponent") or 8)
    return data


# ---------------------------------------------------------------------------------------------- a cifra do PDF

_PAD = bytes.fromhex("28bf4e5e4e758a4164004e56fffa01082e2e00b6d0683e802f0ca9fe6453697a")


def _hash_r6(password, salt, udata, r):
    """Algoritmo 2.B (PDF 2.0, R6); na R5, só o SHA-256."""
    k = hashlib.sha256(password + salt + udata).digest()
    if r == 5:
        return k
    iteration = 0
    while True:
        k1 = (password + k + udata) * 64
        e = AES(k[:16]).encrypt_cbc(k1, k[16:32])
        k = (hashlib.sha256, hashlib.sha384, hashlib.sha512)[sum(e[:16]) % 3](e).digest()
        iteration += 1
        if iteration >= 64 and e[-1] <= iteration - 32:
            return k[:32]


class _Cipher:
    """A chave do arquivo e como decifrar textos e fluxos de cada objeto."""

    def __init__(self, enc, ident):
        if enc.get("Filter") != "Standard":
            raise InvalidPdf(f"cifra {enc.get('Filter')} não suportada")
        self.enc, self.id0 = enc, ident
        self.v, self.r = int(enc.get("V") or 0), int(enc.get("R") or 2)
        self.o, self.u = bytes(enc.get("O") or b""), bytes(enc.get("U") or b"")
        self.p = struct.pack("<I", int(enc.get("P") or 0) & 0xFFFFFFFF)
        self.metadata = enc.get("EncryptMetadata") is not False
        self.n = 5 if self.v == 1 else max(5, min(16, int(enc.get("Length") or (128 if self.v >= 4 else 40)) // 8))
        self.stream_method = self.text_method = "rc4"
        if self.v >= 4:
            cf = enc.get("CF") or {}
            self.stream_method = self._method(cf, enc.get("StmF") or "Identity")
            self.text_method = self._method(cf, enc.get("StrF") or "Identity")
        self.key = None

    @staticmethod
    def _method(cf, name):
        if name == "Identity":
            return None
        cfm = (cf.get(name) or {}).get("CFM")
        return {"V2": "rc4", "AESV2": "aes", "AESV3": "aes256", "None": None, None: None}.get(cfm, "rc4")

    # --- as senhas
    def _r4_key(self, password):
        h = hashlib.md5((password + _PAD)[:32] + self.o + self.p + self.id0)
        if self.r >= 4 and not self.metadata:
            h.update(b"\xff\xff\xff\xff")
        k = h.digest()
        if self.r >= 3:
            for _ in range(50):
                k = hashlib.md5(k[:self.n]).digest()
        return k[:self.n]

    def _checks_user(self, key):
        if self.r == 2:
            return rc4(key, _PAD) == self.u[:32]
        x = rc4(key, hashlib.md5(_PAD + self.id0).digest())
        for i in range(1, 20):
            x = rc4(bytes(b ^ i for b in key), x)
        return x[:16] == self.u[:16]

    def attempt_to(self, password):
        """A senha abre o PDF? Guarda a chave."""
        if self.r >= 5:
            s = password.encode("utf-8")[:127]
            if _hash_r6(s, self.u[32:40], b"", self.r) == self.u[:32]:
                self.key = AES(_hash_r6(s, self.u[40:48], b"", self.r)).decrypt_cbc(bytes(self.enc.get("UE") or b""), b"\0" * 16)
                return True
            if _hash_r6(s, self.o[32:40], self.u[:48], self.r) == self.o[:32]:
                self.key = AES(_hash_r6(s, self.o[40:48], self.u[:48], self.r)).decrypt_cbc(bytes(self.enc.get("OE") or b""), b"\0" * 16)
                return True
            return False
        s = password.encode("latin-1", "ignore")[:32]
        k = self._r4_key(s)
        if self._checks_user(k):
            self.key = k
            return True
        # a do dono: tira a senha de abrir de dentro de /O
        k = hashlib.md5((s + _PAD)[:32]).digest()
        if self.r >= 3:
            for _ in range(50):
                k = hashlib.md5(k).digest()
        k = k[:self.n]
        if self.r == 2:
            user_id = rc4(k, self.o)
        else:
            user_id = self.o
            for i in range(19, -1, -1):
                user_id = rc4(bytes(b ^ i for b in k), user_id)
        k2 = self._r4_key(user_id)
        if self._checks_user(k2):
            self.key = k2
            return True
        return False

    # --- decifrar
    def _obj_key(self, num, gen, method):
        if method == "aes256":
            return self.key
        h = hashlib.md5(self.key + struct.pack("<I", num)[:3] + struct.pack("<I", gen)[:2] + (b"sAlT" if method == "aes" else b""))
        return h.digest()[:min(self.n + 5, 16)]

    def decrypt(self, data, num, gen, flux):
        method = self.stream_method if flux else self.text_method
        if not method:
            return data
        k = self._obj_key(num, gen, method)
        return rc4(k, data) if method == "rc4" else _aes_text(k, data)


# ---------------------------------------------------------------------------------------------- reescrever sem senha

def _hex(b):
    return b"<" + b.hex().encode() + b">"


def _replace_texts(body, swap):
    """O corpo de um objeto com cada texto (literal ou hexadecimal) trocado por troca(bytes) em hexadecimal."""
    out, i, n = bytearray(), 0, len(body)
    while i < n:
        c = body[i]
        if c == 0x28:
            t, i = _literal_text(body, i)
            out += _hex(swap(t))
        elif c == 0x3C and body[i + 1:i + 2] != b"<" and (i == 0 or body[i - 1] != 0x3C):
            t, i = _hex_text(body, i)
            out += _hex(swap(t))
        elif c == 0x3C:
            out += b"<<"
            i += 2
        elif c == 0x25:
            while i < n and body[i] not in b"\r\n":
                out.append(body[i])
                i += 1
        else:
            out.append(c)
            i += 1
    return bytes(out)


def _ref_txt(v):
    return f"{v[0]} {v[1]} R".encode() if isinstance(v, Ref) else None


def _serialize(v):
    if isinstance(v, Ref):
        return _ref_txt(v)
    if isinstance(v, bytes):
        return _hex(v)
    if isinstance(v, list):
        return b"[" + b" ".join(_serialize(x) for x in v) + b"]"
    if isinstance(v, Name):
        return b"/" + v.encode("latin-1")
    if isinstance(v, bool):
        return b"true" if v else b"false"
    if v is None:
        return b"null"
    if isinstance(v, dict):
        return b"<<" + b" ".join(b"/" + k.encode("latin-1") + b" " + _serialize(x) for k, x in v.items()) + b">>"
    return str(v).encode()


def _without_length(body, new_item):
    """O dicionário do fluxo com /Length direto (o novo tamanho), no nível de cima do dicionário."""
    m = re.compile(rb"/Length(?![A-Za-z0-9])\s*(\d+\s+\d+\s+R|\d+)").search(body)
    if not m:
        return body.rstrip()[:-2] + f"/Length {new_item}>>".encode() if body.rstrip().endswith(b">>") else body
    return body[:m.start(1)] + str(new_item).encode() + body[m.end(1):]


_FLOW, _OPENS, _IN_LIST, _SAMPLE = (re.compile(x) for x in (rb"stream\r?\n", rb"[(\[]", rb"[(\]]", rb"\s*T[jJ]"))
MAX_TEXT = 400_000  # as letras que bastam: quem pede o texto usa o começo dele


def _texts(flux):
    """O que um fluxo de página escreve (Tj e TJ), numa passada só, da esquerda para a direita."""
    out, i = [], 0
    while m := _OPENS.search(flux, i):
        i, did_find = m.start(), []
        if m.group() == b"(":
            t, i = _literal_text(flux, i)
            did_find.append(t)
        else:
            i += 1
            while (m := _IN_LIST.search(flux, i)) and m.group() == b"(":
                t, i = _literal_text(flux, m.start())
                did_find.append(t)
            if not m:
                break
            i = m.end()
        if _SAMPLE.match(flux, i):
            out.append(b"".join(did_find))
    return out


def text(data):
    """O texto de um PDF simples, sem senha, como ele está escrito nos fluxos."""
    parts, i, size, remains, end = [], 0, 0, MAX_OPEN, time.monotonic() + DUE_DATE
    while (m := _FLOW.search(data, i)) and size < MAX_TEXT and time.monotonic() < end:
        i = data.find(b"endstream", m.end())
        if i < 0:
            break
        block = data[m.end():i]
        i += len(b"endstream")
        try:
            block = unzip(block, remains)
            remains -= len(block)
        except zlib.error:
            pass  # o fluxo sem compressão
        except InvalidPdf:
            break
        try:
            new_ones = _texts(block)
        except InvalidPdf:  # um parêntese que não fecha: não é texto
            continue
        parts += [b" ".join(new_ones), b"\n"]
        size += len(parts[-2])
    return b"".join(parts).decode("latin-1")


def has_password(data):
    """O PDF tem cifra (/Encrypt no trailer)?"""
    if not data.startswith(b"%PDF"):
        return False
    try:
        return "Encrypt" in _Reader(data).trailer
    except (InvalidPdf, ValueError, IndexError, KeyError, TypeError, RecursionError, zlib.error):
        return b"/Encrypt" in data[-4096:] or bool(re.search(rb"/Encrypt\s+\d+\s+\d+\s+R", data))


def protection(data):
    """Só o tipo de proteção do PDF, para o registro (nada do conteúdo nem da senha). Nunca levanta erro."""
    try:
        read_data = _Reader(data)
        enc = read_data.value(read_data.trailer["Encrypt"])
        parts = [str(enc.get("Filter") or "?"), f"V{enc.get('V') or 0}", f"R{enc.get('R') or '?'}"]
        cf = enc.get("CF") or {}
        methods = sorted({str((cf.get(enc.get(k)) or {}).get("CFM")) for k in ("StmF", "StrF") if enc.get(k) not in (None, "Identity")})
        parts += methods + ([f"{enc.get('Length')} bits"] if enc.get("Length") else [])
        return " ".join(parts)
    except Exception as e:  # noqa: BLE001 (só para o registro)
        return f"não li a proteção ({type(e).__name__})"


def open_(data, passwords):
    """O PDF sem senha, aberto com a primeira senha que servir. Levanta WrongPassword se nenhuma servir e InvalidPdf se o arquivo não for entendido."""
    try:
        read_data = _Reader(data)
        if "Encrypt" not in read_data.trailer:
            return data
        ref_enc = read_data.trailer["Encrypt"]
        enc = read_data.value(ref_enc)
        ident = read_data.trailer.get("ID") or [b""]
        cipher = _Cipher(enc, bytes(ident[0]) if ident and isinstance(ident[0], bytes) else b"")
    except (ValueError, IndexError, KeyError, TypeError, RecursionError, zlib.error) as e:
        raise InvalidPdf(str(e)) from e
    if not any(cipher.attempt_to(s) for s in [""] + [str(s) for s in passwords if s is not None]):
        raise WrongPassword("Nenhuma senha abre este PDF.")
    try:
        return _rewrite(read_data, cipher, ref_enc)
    except (ValueError, IndexError, KeyError, TypeError, RecursionError, zlib.error) as e:
        raise InvalidPdf(str(e)) from e


def _rewrite(read_data, cipher, ref_enc):
    d = read_data.d
    objects = {}  # número -> (geração, corpo, dados do fluxo ou None)
    enc_num = ref_enc[0] if isinstance(ref_enc, Ref) else None
    for num, ent in sorted(read_data.xref.items()):
        if ent[0] != "n" or num == enc_num or num == 0:
            continue
        try:
            n, gen, val, data = read_data._object_at(ent[1])
        except TimedOut:
            raise
        except InvalidPdf:
            continue
        ini, end, fl = read_data._last
        body = d[ini:end].strip()
        if isinstance(val, dict) and val.get("Type") == "XRef":
            continue  # as tabelas de posições são refeitas no fim
        if data is not None:
            if not (val.get("Type") == "Metadata" and not cipher.metadata):
                data = cipher.decrypt(data, num, gen, True)
            if val.get("Type") == "ObjStm":
                # os objetos guardados aqui viram objetos comuns (os textos deles não são cifrados à parte)
                uncooked = read_data.is_open(val, data)
                first, qty_count = int(val.get("First") or 0), int(val.get("N") or 0)
                nums = [int(x) for x in uncooked[:first].split()[:2 * qty_count]]
                pairs = list(zip(nums[0::2], nums[1::2]))
                for k, (onum, pos) in enumerate(pairs):
                    ent2 = read_data.xref.get(onum)
                    if not ent2 or ent2[0] != "c" or ent2[1] != num:
                        continue  # uma versão mais nova vale
                    fimo = first + pairs[k + 1][1] if k + 1 < len(pairs) else len(uncooked)
                    objects[onum] = (0, uncooked[first + pos:fimo].strip(), None)
                continue
            body = _without_length(body, len(data))
        body = _replace_texts(body, lambda t, a=num, b=gen: cipher.decrypt(t, a, b, False))
        objects[num] = (gen, body, data)

    out = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    pos = {}
    for num in sorted(objects):
        gen, body, data = objects[num]
        pos[num] = (len(out), gen)
        out += f"{num} {gen} obj\n".encode() + body
        if data is not None:
            out += b"\nstream\n" + data + b"\nendstream"
        out += b"\nendobj\n"
    size = (max(pos) if pos else 0) + 1
    xref = len(out)
    out += f"xref\n0 {size}\n0000000000 65535 f \n".encode()
    for k in range(1, size):
        out += (b"%010d %05d n \n" % pos[k]) if k in pos else b"0000000000 00000 f \n"
    t = {"Size": size, "Root": read_data.trailer["Root"]}
    for k in ("Info", "ID"):
        if k in read_data.trailer:
            t[k] = read_data.trailer[k]
    out += b"trailer\n" + _serialize(t) + b"\nstartxref\n%d\n%%%%EOF\n" % xref
    return bytes(out)
