"""O leitor de PDF com senha nos cantos do formato: o arquivo que acaba no meio, o octal, a tabela de posições de qualquer jeito, o preditor, a chave de cada cifra. Os valores
esperados são os do padrão (FIPS-197 para o AES, ISO 32000-2 para a senha), feitos à mão; os PDFs são inventados."""
import hashlib
import itertools
import time
import unittest
import zlib
from unittest import mock

from tests.base import import_server
import_server()
from helpers import locked_pdf as P  # noqa: E402
from tests.test_locked_pdf import build  # noqa: E402

NOTHING = type("Nothing", (), {"metadata": True, "decrypt": lambda self, data, num, gen, flux: data})


def reader(data=b"", **fields):
    """Um leitor já aberto, sem passar pela tabela de posições."""
    r = object.__new__(P._Reader)
    r.d, r.remains, r.rows, r.end, r.xref, r.trailer = data, P.MAX_OPEN, P.MAX_OBJECTS, time.monotonic() + 60, {}, {}
    vars(r).update(fields)
    return r


class Ciphers(unittest.TestCase):
    def test_the_tables_of_the_aes(self):
        """As tabelas feitas de novo são as do padrão: o vetor da FIPS-197 cifra e decifra com elas."""
        sbox, inv, te, td = P._tables()
        self.assertEqual((sbox[0], sbox[1], sbox[0x53], sbox[255], inv[0x63], inv[0], len(sbox), len(inv), [len(t) for t in te + td]), (0x63, 0x7C, 0xED, 0x16, 0, 0x52, 256, 256, [256] * 8))
        self.assertEqual(sorted(sbox), list(range(256)))
        self.assertEqual((te[0][1], te[1][1], td[0][0]), (0xF87C7C84, 0x84F87C7C, 0x51F4A750))
        with mock.patch.multiple(P, _SBOX=sbox, _INV=inv, _TE=te, _TD=td):
            for size, cipher in ((16, "69c4e0d86a7b0430d8cdb78070b4c55a"), (24, "dda97ca4864cdfe06eaf70a0ec0d7191"), (32, "8ea2b7ca516745bfeafc49904b496089")):
                a, plain = P.AES(bytes(range(size))), bytes.fromhex("00112233445566778899aabbccddeeff")
                self.assertEqual((a.encrypt_block(plain).hex(), a.decrypt_block(bytes.fromhex(cipher))), (cipher, plain))

    def test_what_is_left_over_a_block(self):
        key, iv = bytes(16), bytes(16)
        ciphered = P.AES(key).encrypt_cbc(b"a" * 32, iv)
        self.assertEqual(P.AES(key).decrypt_cbc(ciphered + b"resto", iv), b"a" * 32)

    def test_the_padding(self):
        """De 1 a 16 bytes iguais ao número deles; o que não é isso fica como está."""
        key, iv = bytes(16), bytes(16)
        for end, want in ((b"a" * 15 + b"\x01", b"a" * 15), (b"\x10" * 16, b""), (b"a" * 15 + b"\x02", None), (b"a" * 15 + b"\x00", None), (b"a" * 15 + b"\x11", None), (b"\x11" * 32, None)):
            got = P._aes_text(key, iv + P.AES(key).encrypt_cbc(end, iv))
            self.assertEqual(got, end if want is None else want, end)

    def hash_by_the_book(self, password, salt, user):
        """ISO 32000-2, algoritmo 2.B, escrito à parte: 64 voltas, e mais enquanto o último byte passar do número da volta menos 32."""
        k = hashlib.sha256(password + salt + user).digest()
        for n in itertools.count(1):
            e = P.AES(k[:16]).encrypt_cbc((password + k + user) * 64, k[16:32])
            k = [hashlib.sha256, hashlib.sha384, hashlib.sha512][int.from_bytes(e[:16], "big") % 3](e).digest()
            if n >= 64 and not e[-1] > n - 32:
                return k[:32]

    def test_the_hash_by_the_book(self):
        for k in range(2):
            self.assertEqual(P._hash_r6(b"12345", b"%08d" % k, b"", 6), self.hash_by_the_book(b"12345", b"%08d" % k, b""))

    def test_the_turn_it_stops(self):
        """O último byte diz quando para: 32 na volta 64 já para; 33 vai à 65; 255 vai à 287."""
        for byte, turns in ((0, 64), (32, 64), (33, 65), (34, 66), (255, 287)):
            count = []
            with mock.patch.object(P, "AES", lambda key, byte=byte, count=count: mock.Mock(encrypt_cbc=lambda data, iv: count.append(1) or bytes(15) + bytes([byte]))):
                P._hash_r6(b"1", b"2", b"", 6)
            self.assertEqual(len(count), turns, byte)

    def test_the_key_of_the_fifth_revision(self):
        """R5: a senha confere pelo SHA-256 e a chave do arquivo está cifrada em UE (quem abre) e em OE (o dono)."""
        sha = lambda *parts: hashlib.sha256(b"".join(parts)).digest()  # noqa: E731
        file_key = bytes(range(32))
        u = sha(b"12345", b"validaru") + b"validaru" + b"chaveusu"
        o = sha(b"dono789", b"validaro", u) + b"validaro" + b"chavedon"
        enc = {"Filter": "Standard", "V": 5, "R": 5, "O": o, "U": u, "UE": P.AES(sha(b"12345", b"chaveusu")).encrypt_cbc(file_key, bytes(16)), "OE": P.AES(sha(b"dono789", b"chavedon", u)).encrypt_cbc(file_key, bytes(16))}
        c = P._Cipher(enc, b"")
        self.assertEqual([c.attempt_to(p) and c.key for p in ("12345", "dono789", "outra")], [file_key, file_key, False])

    def test_the_size_of_the_key(self):
        """Sem dizer o tamanho: 128 bits da versão 4 em diante, 40 antes."""
        size = lambda **enc: P._Cipher({"Filter": "Standard", "R": 3, **enc}, b"").n  # noqa: E731
        self.assertEqual([size(V=1), size(V=2), size(V=3), size(V=4), size(V=5), size(V=2, Length=128)], [5, 5, 5, 16, 16, 16])


class Values(unittest.TestCase):
    def test_to_the_end_of_the_file(self):
        self.assertEqual([P._skip(b"  ", 0), P._skip(b"% comentario", 0), P._skip(b"%x\n 1", 0)], [2, 12, 4])
        for text in (b"(\\1", b"(\\", b"(\\\r", b"(abc"):
            with self.assertRaises(P.InvalidPdf, msg=text):
                P._literal_text(text, 0)
        self.assertEqual(P._value(b"/Nome", 0), ("Nome", 5))
        self.assertEqual(P._value(b"/ 1", 0)[0], "", "um nome vazio")

    def test_the_octal(self):
        """Até três algarismos, de 0 a 7."""
        for text, want in ((b"(\\0)", b"\0"), (b"(\\7)", b"\7"), (b"(\\101)", b"A"), (b"(\\1011)", b"A1"), (b"(\\18)", b"\x018"), (b"(\\8)", b"8"), (b"(\\053)", b"+")):
            self.assertEqual(P._literal_text(text, 0)[0], want, text)

    def test_the_line_that_goes_on(self):
        self.assertEqual([P._literal_text(t, 0)[0] for t in (b"(a\\\r\nb)", b"(a\\\rb)", b"(a\\\nb)", b"(a\\\r\rb)")], [b"ab", b"ab", b"ab", b"a\rb"])

    def test_the_texts_changed(self):
        say = lambda body: P._replace_texts(body, lambda t: t.upper())  # noqa: E731
        self.assertEqual(say(b"<6162>"), P._hex(b"AB"))
        self.assertEqual(say(b"<</T<6162>/N(c)>>"), b"<</T" + P._hex(b"AB") + b"/N" + P._hex(b"C") + b">>")
        self.assertEqual(say(b"[1]% (fim)"), b"[1]% (fim)", "o comentário até o fim do arquivo")


class Positions(unittest.TestCase):
    """A tabela de posições, de qualquer jeito."""

    def test_the_trailer_right_after_the_word(self):
        pdf, _ = build({1: b"<</Type/Catalog>>"})
        self.assertEqual(P._Reader(pdf.replace(b"trailer\n<<", b"trailer<<")).trailer["Root"], P.Ref((1, 0)))

    def test_what_is_free_stays_free(self):
        """A atualização que apagou o objeto 8 vale mais que a tabela de antes."""
        r = reader(b"xref\n0 1\n0000000000 65535 f \n7 2\n0000000099 00000 n \n0000000000 00001 f \ntrailer<</Root 1 0 R>>", xref={})
        self.assertEqual(r._table(0)["Root"], P.Ref((1, 0)))
        self.assertEqual(r.xref, {0: ("f",), 7: ("n", 99, 0), 8: ("f",)})
        body = zlib.compress(b"\1\0\x63" + b"\0\0\0" + b"\2\x05\2")
        flux = b"3 0 obj\n<</Type/XRef/W[1 1 1]/Index[7 3]/Filter/FlateDecode/Length %d>>\nstream\n" % len(body) + body + b"\nendstream\nendobj\n"
        r = reader(flux)
        r._flow_xref(0)
        self.assertEqual(r.xref, {7: ("n", 0, 99), 8: ("f",), 9: ("c", 5, 2)})

    def test_the_width_of_the_columns(self):
        def flow(w):
            body = b"\1" * (sum(w) * 1)
            r = reader(b"3 0 obj\n<</Type/XRef/W[%d %d %d]/Index[7 1]/Length %d>>\nstream\n" % (*w, len(body)) + body + b"\nendstream\nendobj\n")
            r._flow_xref(0)
            return r.xref
        self.assertEqual(list(flow((1, 8, 2))), [7])
        with self.assertRaises(P.InvalidPdf):
            flow((1, 9, 2))

    def test_without_a_table_or_without_a_root(self):
        """Falta uma das duas coisas, e o arquivo é lido objeto por objeto."""
        pdf, pos = build({1: b"<</Type/Catalog>>", 2: b"12"})
        no_root = pdf.replace(b"/Root 1 0 R", b"/Other 1 0 R") + b"\ntrailer\n<</Root 1 0 R>>\n"
        empty = pdf[:pdf.index(b"xref\n0")] + b"trailer\n<</Root 1 0 R>>\nxref\n0 0\ntrailer\n<</Root 1 0 R>>\nstartxref\n"
        empty += b"%d\n" % empty.rindex(b"xref\n0 0")
        for data in (no_root, empty):
            self.assertEqual((P._Reader(data).trailer["Root"], P._Reader(data).xref[2][:2]), (P.Ref((1, 0)), ("n", pos[2])))

    def test_only_objects_with_a_number_in_the_middle(self):
        """Sem trailer nenhum: o objeto que é só um número não atrapalha achar o que diz onde está a raiz."""
        r = P._Reader(b"%PDF-1.4\n1 0 obj\n12\nendobj\n2 0 obj\n<</Type/XRef/Root 1 0 R>>\nendobj\n")
        self.assertEqual(r.trailer["Root"], P.Ref((1, 0)))

    def test_how_many_objects(self):
        r = reader(rows=2)
        r._spend(2)
        with self.assertRaises(P.InvalidPdf):
            r._spend(1)
        r = reader(rows=10)
        r._spend(9)

    def test_the_stream(self):
        """O fluxo com o tamanho certo, com o errado, com um que está noutro objeto e com um que não existe."""
        flux = lambda length, body=b"abc": b"1 0 obj\n<</Length %s>>\nstream\n" % length + body + b"\nendstream\nendobj\n"  # noqa: E731
        for length in (b"3", b"2", b"99", b"9 0 R", b"8 0 R", b"(x)"):
            data = flux(length)
            r = reader(data, xref={8: ("c", 1, 1)})
            self.assertEqual(r._object_at(0)[3], b"abc", length)
            self.assertEqual(data[slice(*r._last[2])], b"abc", "onde ele começa e acaba")
        data = flux(b"5 0 R", b"a\nendstream") + b"5 0 obj\n11\nendobj\n"
        self.assertEqual(reader(data, xref={5: ("n", data.index(b"5 0 obj"), 0)})._object_at(0)[3], b"a\nendstream"[:11], "o tamanho de outro objeto")
        self.assertEqual(reader(flux(b"99", b""))._object_at(0)[3], b"")
        self.assertEqual(reader(flux(b"99", b"\n\r\n"))._object_at(0)[3], b"")
        with self.assertRaises(P.InvalidPdf):
            reader(b"1 0 obj\n<</Length 3>>\nstream\nabc")._object_at(0)


class Streams(unittest.TestCase):
    def test_the_limit_once_open(self):
        self.assertEqual(P.unzip(zlib.compress(b"a" * 100), 100), b"a" * 100)
        raw = bytes(range(256))
        self.assertEqual(P.unzip(zlib.compress(raw, 0), 256), raw, "no limite exato, só a conferência do fim sobra")
        with self.assertRaisesRegex(P.InvalidPdf, "MB"):
            P.unzip(zlib.compress(b"a" * 101), 100)
        self.assertEqual((P.MAX_OPEN, P.MAX_OBJECTS), (33_554_432, 300_000), "32 MB")

    def test_the_predictor(self):
        """Três colunas: cada linha com o jeito dela. O de média divide por dois; o Paeth escolhe o vizinho mais perto."""
        self.assertEqual(P._png(b"\0\1\2\3" + b"\2\1\1\1", 3), b"\1\2\3\2\3\4", "a de cima")
        self.assertEqual(P._png(b"\1\1\1\1", 3), b"\1\2\3", "a da esquerda")
        self.assertEqual(P._png(b"\0\x0a\x14\x1e" + b"\3\1\1\1", 3), bytes([10, 20, 30, 6, 14, 23]), "a média das duas")
        self.assertEqual(P._png(b"\0\x0a\x14\x1e" + b"\4\1\1\1", 3), bytes([10, 20, 30, 11, 21, 31]), "o Paeth: a de cima")
        self.assertEqual(P._png(b"\0\x64\x0a\x0a" + b"\4\1\1\1", 3), bytes([100, 10, 10, 101, 11, 12]), "o de cima à esquerda e o da esquerda")
        self.assertEqual(P._png(b"\0\x0a\x14" + b"\4\0\0", 2), bytes([10, 20, 10, 20]))
        self.assertEqual(P._png(b"\0\5\5" + b"\4\7\xff", 2), bytes([5, 5, 12, 11]), "no empate, o da esquerda vem antes do de cima")
        self.assertEqual(P._png(b"\1" + bytes([1, 2, 3, 4, 5, 6]), 2, 3), bytes([1, 2, 3, 5, 7, 9]), "três cores: o vizinho é o da mesma cor")
        self.assertEqual(P._png(b"\1" + bytes([0, 1, 0, 2]), 2, 1, 16), bytes([0, 1, 0, 3]), "dezesseis bits: dois bytes cada um")
        self.assertEqual(P._png(b"\1" + bytes([1, 1]), 4, 1, 4), bytes([1, 2]), "quatro bits: o vizinho é o byte de antes")

    def test_the_neighbor_that_is_nearest(self):
        """O Paeth de dois pontos: a é o da esquerda, b o de cima, c o de cima à esquerda; vale o mais perto de a + b - c e, no empate, a, depois b."""
        def chosen(a, b, c):
            return P._png(bytes([0, c, b, 4, (a - c) % 256, 0]), 2)[3]
        for a, b, c, want in ((10, 20, 15, 15), (10, 20, 12, 20), (20, 10, 12, 20), (0, 3, 2, 0), (3, 0, 2, 0), (10, 20, 20, 10), (100, 20, 20, 100)):
            self.assertEqual(chosen(a, b, c), want, (a, b, c))

    def test_the_rows_that_end_short(self):
        self.assertEqual(P._png(b"\0\1\2\3", 3), b"\1\2\3")
        self.assertEqual(P._png(b"\0\1\2\3\0", 3), b"\1\2\3", "só o começo da linha seguinte não é uma linha")
        self.assertEqual(P._png(b"\0\1\2\3\0\4", 3), b"\1\2\3", "faltam duas colunas: a linha fica de fora")
        self.assertEqual(P._png(b"", 3), b"")

    def test_the_size_of_the_predictor(self):
        big = 1 << 16
        self.assertEqual(len(P._png(b"\0" * (big + 1), big)), big)
        for bad in ((big + 1, 1, 8), (0, 1, 8), (1, 33, 8), (1, 1, 17), ("x", 1, 8)):
            with self.assertRaises(P.InvalidPdf, msg=bad):
                P._png(b"\0" * 9, *bad)
        zlib_rows = b"\0" * (4 << 20)
        self.assertEqual(len(P._png(zlib_rows, big)), (4 << 20) // (big + 1) * big)
        with self.assertRaises(P.InvalidPdf):
            P._png(zlib_rows + b"\0", big)

    def test_the_filters(self):
        raw = b"\0\1\2\3"
        for n, ok in ((4, True), (5, False)):
            data = raw
            for _ in range(n):
                data = zlib.compress(data)
            if ok:
                self.assertEqual(P._decode({"Filter": ["FlateDecode"] * n}, data), raw)
            else:
                with self.assertRaises(P.InvalidPdf):
                    P._decode({"Filter": ["Fl"] * n}, data)
        for predictor, want in ((1, raw), (2, raw), (10, b"\1\2\3"), (15, b"\1\2\3")):
            self.assertEqual(P._decode({"Filter": "FlateDecode", "DecodeParms": {"Predictor": predictor, "Columns": 3}}, zlib.compress(raw)), want, predictor)


class Whole(unittest.TestCase):
    def test_the_text_stops_where_it_has_to(self):
        flow = b"stream\n(abcd) Tj\nendstream\n"
        self.assertEqual(P.text(flow * 2).split(), ["abcd", "abcd"])
        self.assertEqual(P.text(flow + b"stream\n(sem fim) Tj").split(), ["abcd"])
        with mock.patch.object(P, "MAX_TEXT", 4):
            self.assertEqual(P.text(flow * 2).split(), ["abcd"], "com as letras que bastam, para")

    def test_a_broken_file_still_says_it_is_locked(self):
        far = b" " * 5000
        for data, yes in ((b"%PDF torto /Encrypt", True), (b"%PDF torto /Encrypt 5 0 R" + far, True), (b"%PDF torto /Encrypt" + far, False), (b"%PDF torto", False)):
            self.assertEqual(P.has_password(data), yes, data[:30])

    def test_the_identity_of_the_file(self):
        """O /ID que não é um texto vale como vazio, e o erro é o da senha."""
        enc = b"<</Filter/Standard/V 1/R 2/O(%s)/U(%s)/P -4>>" % (b"o" * 32, b"u" * 32)
        for ident in (b"[1 2]", b"[(abc)(abc)]"):
            pdf, _ = build({1: b"<</Type/Catalog>>", 2: enc}, lambda pos, i=ident: b"/Root 1 0 R /Encrypt 2 0 R /ID " + i)
            with self.assertRaises(P.WrongPassword):
                P.open_(pdf, ["12345"])

    def test_the_metadata_that_was_not_ciphered(self):
        pdf, _ = build({1: b"<</Type/Catalog>>", 2: b"<</Type/Metadata/Length 3>>\nstream\nabc\nendstream", 3: b"<</Length 3>>\nstream\nabc\nendstream"})
        for metadata, want in ((True, (b"ABC", b"ABC")), (False, (b"abc", b"ABC"))):
            c = type("Upper", (), {"metadata": metadata, "decrypt": lambda self, data, num, gen, flux: data.upper() if flux else data})()
            out = P._Reader(P._rewrite(P._Reader(pdf), c, None))
            self.assertEqual(tuple(out._object_at(out.xref[n][1])[3] for n in (2, 3)), want)

    def test_the_objects_kept_inside_another(self):
        """Dos três que a caixa guarda, sai o 5; o 6 tem uma versão mais nova fora dela, o 7 não está na tabela, e o 8 passa do que ela diz ter (N)."""
        inside = b"<</A 5>> <</A 6>> <</A 7>> <</A 8>>"
        head = b"5 0 6 9 7 18 8 27 "
        flow = head + inside
        pdf, pos = build({1: b"<</Type/Catalog>>", 3: b"<</Type/ObjStm/N 3/First %d/Length %d>>\nstream\n" % (len(head), len(flow)) + flow + b"\nendstream", 6: b"<</A 66>>"})
        r = P._Reader(pdf)
        r.xref.update({5: ("c", 3, 0), 8: ("c", 3, 3)})
        r.xref.pop(7, None)
        out = P._rewrite(r, NOTHING(), None)
        new = P._Reader(out)
        self.assertEqual({n: new._object_at(e[1])[2]["A"] for n, e in new.xref.items() if e[0] == "n" and n > 3}, {5: 5, 6: 66})
        self.assertEqual((new.trailer["Size"], out.count(b" n \n") + out.count(b" f \n")), (7, 7), "um a mais que o maior número")


if __name__ == "__main__":
    unittest.main()
