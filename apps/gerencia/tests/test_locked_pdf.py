"""PDF com senha (locked_pdf.py e as senhas no server.py): as faturas dos bancos vêm cifradas (AES de 256 bits, AES de 128,
RC4); com a senha de abrir ou a do dono, o PDF sai sem senha para a IA. A cifra AES feita à mão confere com os vetores
do FIPS-197 e do NIST. As faturas de teste são inventadas (tests/fixtures/locked_pdf, feitas com o qpdf)."""
import base64
import io
import os
import re
import shutil
import subprocess
import unittest
import zipfile
import zlib
import unittest.mock as mock

from tests.base import import_server, temp_folder, Server
S = import_server()
from shared import safe_files  # noqa: E402
from helpers import locked_pdf as P  # noqa: E402  (o import_server põe app no caminho)

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "locked_pdf")
ENCRYPTED_ONES = ["fatura-aes256.pdf", "fatura-aes128-objstm.pdf", "fatura-rc4-128.pdf", "fatura-rc4-40.pdf"]


def file(name):
    with open(os.path.join(FIX, name), "rb") as f:
        return f.read()


def content(pdf_bytes):
    """Todo o conteúdo das páginas (os fluxos descompactados), para achar os textos da fatura."""
    out = b""
    for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.S):
        try:
            out += zlib.decompress(m.group(1))
        except zlib.error:
            out += m.group(1)
    return out


# ---------------------------------------------------------------------------------------------------------------
class TestCiphers(unittest.TestCase):
    PT = bytes.fromhex("00112233445566778899aabbccddeeff")

    def test_aes_fips_197(self):
        for key, awaited in ((bytes(range(16)), "69c4e0d86a7b0430d8cdb78070b4c55a"),
                                (bytes(range(24)), "dda97ca4864cdfe06eaf70a0ec0d7191"),
                                (bytes(range(32)), "8ea2b7ca516745bfeafc49904b496089")):
            a = P.AES(key)
            self.assertEqual(a.encrypt_block(self.PT).hex(), awaited)
            self.assertEqual(a.decrypt_block(bytes.fromhex(awaited)), self.PT)

    def test_aes_cbc_nist(self):
        """NIST SP 800-38A, F.2.1 (CBC-AES128)."""
        key = bytes.fromhex("2b7e151628aed2a6abf7158809cf4f3c")
        iv = bytes.fromhex("000102030405060708090a0b0c0d0e0f")
        light = bytes.fromhex("6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e51")
        encrypted = bytes.fromhex("7649abac8119b246cee98e9b12e9197d5086cb9b507219ee95db113a917678b2")
        self.assertEqual(P.AES(key).encrypt_cbc(light, iv), encrypted)
        self.assertEqual(P.AES(key).decrypt_cbc(encrypted, iv), light)

    def test_chave_de_tamanho_errado(self):
        with self.assertRaises(ValueError):
            P.AES(b"curta")

    def test_rc4(self):
        self.assertEqual(P.rc4(b"Key", b"Plaintext").hex(), "bbf316e8d940af0ad3")
        self.assertEqual(P.rc4(b"Wiki", b"pedia").hex(), "1021bf0420")

    def test_aes_do_pdf_tira_o_preenchimento(self):
        key, iv = bytes(range(16)), bytes(16)
        encrypted = iv + P.AES(key).encrypt_cbc(b"Mercado Bom" + bytes([5]) * 5, iv)
        self.assertEqual(P._aes_text(key, encrypted), b"Mercado Bom")
        self.assertEqual(P._aes_text(key, b"curto"), b"", "menos que o vetor e um bloco: nada")


class TestPdfReading(unittest.TestCase):
    def test_valores(self):
        v, _ = P._value(b"<< /Type /Page /Kids [1 0 R 2 0 R] /N 3 /F 1.5 /T (a\\(b\\)c) /H <414243> /B true /X null /Nome#20Esp 1 >>", 0)
        self.assertEqual(v["Type"], "Page")
        self.assertEqual(v["Kids"], [(1, 0), (2, 0)])
        self.assertIsInstance(v["Kids"][0], P.Ref)
        self.assertEqual((v["N"], v["F"], v["T"], v["H"], v["B"], v["X"]), (3, 1.5, b"a(b)c", b"ABC", True, None))
        self.assertIn("Nome Esp", v)

    def test_texto_literal(self):
        self.assertEqual(P._literal_text(b"(um (dois) \\101\\n\\\nfim)", 0)[0], b"um (dois) A\nfim")
        with self.assertRaises(P.InvalidPdf):
            P._literal_text(b"(sem fim", 0)

    def test_trocar_textos(self):
        self.assertEqual(P._replace_texts(b"<< /T (ab) /H <6364> /D << /X (e) >> >>", lambda t: t.upper()),
                         b"<< /T <4142> /H <4344> /D << /X <45> >> >>")

    def test_preditor_png(self):
        # duas linhas de 2 colunas com o filtro Up (2): a segunda soma a de cima
        self.assertEqual(P._png(bytes([2, 1, 2, 2, 1, 1]), 2), bytes([1, 2, 2, 3]))
        self.assertEqual(P._png(bytes([1, 1, 2]), 2), bytes([1, 3]), "Sub")

    def test_filtro_que_nao_entende(self):
        with self.assertRaises(P.InvalidPdf):
            P._decode({"Filter": P.Name("DCTDecode")}, b"x")


def with_xref(flux, w="[1 4 1]", more="/Size 9"):
    """Um PDF só com a tabela de posições em fluxo, do jeito que quem quer travar o leitor faria."""
    c = b"%PDF-1.7\n"
    return c + f"1 0 obj\n<</Type/XRef/W{w}{more}/Root 2 0 R/Filter/FlateDecode/Length {len(flux)}>>\nstream\n".encode() + flux \
        + b"\nendstream\nendobj\nstartxref\n%d\n%%%%EOF\n" % len(c)


class TestLimits(unittest.TestCase):
    """O PDF de um e-mail qualquer chega aqui sozinho. O feito para encher a memória ou travar o app para logo."""

    def refusal(self, data, why):
        with self.assertRaisesRegex(P.InvalidPdf, why):
            P._Reader(data)
        self.assertFalse(P.has_password(data))
        self.assertIn("não li a proteção", P.protection(data))

    def test_abre_muito_maior(self):
        z = zlib.compressobj(9)
        pump = b"".join(z.compress(bytes(1 << 20)) for _ in range(40)) + z.flush()
        self.assertLess(len(pump), 64 << 10)
        self.refusal(with_xref(pump), "passa de 32 MB")
        self.assertEqual(P.text(b"%PDF-1.4\nstream\n" + pump + b"\nendstream"), "")
        self.assertEqual(P.unzip(zlib.compress(b"a" * 10), 10), b"a" * 10, "no limite ainda vale")
        self.assertEqual(P.unzip(zlib.compress(b"fatura " * 90)[:-4]), b"fatura " * 90, "o cortado no fim abre até onde deu")

    def test_tabela_estranha(self):
        for w in ("[0 0 0]", "[1 -1 0]", "[1 4]", "[1 4 99]"):
            self.refusal(with_xref(zlib.compress(bytes(60)), w), "colunas estranhas")
        self.refusal(with_xref(zlib.compress(b"\1" * (P.MAX_OBJECTS + 1)), "[1 0 0]", f"/Size {P.MAX_OBJECTS + 1}"), "objetos demais")
        self.refusal(with_xref(zlib.compress(bytes(60)), more="/Size 9/DecodeParms<</Predictor 12/Columns 99999999>>"), "preditor estranho")
        self.refusal(with_xref(zlib.compress(bytes(5 << 20)), more="/Size 9/DecodeParms<</Predictor 12/Columns 5>>"), "tabela grande demais")
        with self.assertRaisesRegex(P.InvalidPdf, "filtros demais"):
            P._decode({"Filter": [P.Name("Fl")] * 5}, b"x")

    def test_um_dentro_do_outro_sem_fim(self):
        background = b"%PDF-1.7\n1 0 obj\n" + b"[" * 100000 + b"\nstartxref\n9\n%%EOF"
        self.assertFalse(P.has_password(background))
        with self.assertRaises(P.InvalidPdf):
            P.open_(background, ["1"])

    def test_demora_demais(self):
        no_end = b"%PDF-1.7\n" + b"".join(b"%d 0 obj<<>>stream\n" % i for i in range(1, 50))
        with mock.patch.object(P, "DUE_DATE", -1), self.assertRaises(P.TimedOut):
            P._Reader(no_end)
        read_data = P._Reader(file("fatura-azul.pdf"))
        read_data.end = 0
        with self.assertRaises(P.TimedOut):
            P._rewrite(read_data, None, None)

    def test_texto(self):
        body = b"BT (Mercado \\(Bom\\)) Tj [(R$ ) -20 (12) 3 (3,45)] TJ (outra coisa) Tf [1 2] 0 d ET"
        for inside in (body, zlib.compress(body)):
            self.assertEqual(P.text(b"%PDF-1.4\nstream\r\n" + inside + b"\r\nendstream\nstream\n(P\xe1gina 2) Tj\nendstream").split("\n"),
                             ["Mercado (Bom) R$ 123,45", "Página 2", ""])
        for no_end in (b"(" * 200000, b"\\(" * 100000, b"[" * 200000, b"[(a)"):
            self.assertEqual(P.text(b"stream\n" + no_end + b"\nendstream").strip(), "")
        self.assertEqual(P.text(b"stream\n" * 200000), "", "sem o fim do fluxo")
        self.assertEqual(len(P.text((b"stream\n(" + b"a" * 300000 + b") Tj\nendstream\n") * 6)), 600002, "para quando já tem letras de sobra")


class TestOpen(unittest.TestCase):
    def test_tem_senha(self):
        for name in ENCRYPTED_ONES + ["fatura-so-dono.pdf"]:
            self.assertTrue(P.has_password(file(name)), name)
        self.assertFalse(P.has_password(file("fatura-azul.pdf")))
        self.assertFalse(P.has_password(b"\xff\xd8 uma imagem"))
        self.assertFalse(P.has_password(b"%PDF-1.4 quebrado"))

    def test_abre_com_a_senha_de_abrir_e_com_a_do_dono(self):
        for name in ENCRYPTED_ONES:
            for password in ("12345", "dono789"):
                with self.subTest(nome=name, senha=password):
                    is_open = P.open_(file(name), ["errada", password])
                    self.assertFalse(P.has_password(is_open))
                    self.assertTrue(is_open.startswith(b"%PDF-1.7"))
                    c = content(is_open)
                    self.assertIn(b"Mercado Bom", c)
                    self.assertIn(b"Total R$ 169,35", c)
                    self.assertIn(b"(P\xe1gina 2", c, "a segunda página, com acento")

    def test_senha_errada(self):
        for name in ENCRYPTED_ONES:
            with self.subTest(nome=name), self.assertRaises(P.WrongPassword):
                P.open_(file(name), ["00000", "123456", None])

    def test_so_com_a_senha_do_dono_abre_sem_digitar(self):
        self.assertIn(b"Mercado Bom", content(P.open_(file("fatura-so-dono.pdf"), [])))

    def test_sem_senha_volta_igual(self):
        b = file("fatura-azul.pdf")
        self.assertIs(P.open_(b, ["12345"]), b)

    def test_metadados_do_arquivo_decifrados(self):
        """O título (no /Info) também vem cifrado; sai legível (em hexadecimal, ou como estava dentro do object stream)."""
        self.assertIn(b"Fatura Banco Azul".hex().encode(), P.open_(file("fatura-aes256.pdf"), ["12345"]))
        self.assertIn(b"(Fatura Banco Azul)", P.open_(file("fatura-aes128-objstm.pdf"), ["12345"]))

    def test_arquivo_quebrado(self):
        with self.assertRaises(P.InvalidPdf):
            P.open_(b"%PDF-1.4\n1 0 obj << /Encrypt 2 0 R >> endobj\ntrailer << /Encrypt 9 0 R >>\n%%EOF", ["x"])

    def test_cifra_que_nao_e_a_do_padrao(self):
        b = file("fatura-rc4-40.pdf").replace(b"/Filter /Standard", b"/Filter /PubSec00")
        with self.assertRaises(P.InvalidPdf):
            P.open_(b, ["12345"])

    def test_tipo_de_protecao_para_o_registro(self):
        self.assertEqual([P.protection(file(n)) for n in ENCRYPTED_ONES],
                         ["Standard V5 R6 AESV3 256 bits", "Standard V4 R4 AESV2 128 bits", "Standard V2 R3 128 bits", "Standard V1 R2 40 bits"])
        self.assertEqual(P.protection(b"lixo"), "não li a proteção (InvalidPdf)", "nunca levanta erro")
        self.assertTrue(P.protection(file("fatura-azul.pdf")).startswith("não li"))

    @unittest.skipUnless(shutil.which("qpdf"), "precisa do qpdf")
    def test_qpdf_nao_acha_erro_no_aberto(self):
        for name in ENCRYPTED_ONES:
            full_path = os.path.join(temp_folder(), "aberto.pdf")
            with open(full_path, "wb") as f:
                f.write(P.open_(file(name), ["12345"]))
            r = subprocess.run(["qpdf", "--check", full_path], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, name + ": " + r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which("pdftotext"), "precisa do pdftotext (poppler)")
    def test_um_leitor_de_verdade_le_o_aberto(self):
        full_path = os.path.join(temp_folder(), "aberto.pdf")
        with open(full_path, "wb") as f:
            f.write(P.open_(file("fatura-aes256.pdf"), ["12345"]))
        txt = subprocess.run(["pdftotext", "-enc", "UTF-8", full_path, "-"], capture_output=True).stdout.decode("utf-8")
        self.assertIn("Mercado Bom", txt)
        self.assertIn("Vencimento 10/12/2026", txt)


def build(objs, trailer=lambda pos: b"/Root 1 0 R", before=b""):
    """Um PDF pequeno com a tabela xref clássica: objs = {número: corpo}; trailer recebe as posições dos objetos."""
    out = bytearray(b"%PDF-1.4\n" + before)
    pos = {}
    for n in sorted(objs):
        pos[n] = len(out)
        out += b"%d 0 obj\n" % n + objs[n] + b"\nendobj\n"
    x, size = len(out), max(pos) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % size
    for k in range(1, size):
        out += (b"%010d 00000 n \n" % pos[k]) if k in pos else b"0000000000 00000 f \n"
    out += b"trailer\n<< /Size %d " % size + trailer(pos) + b" >>\nstartxref\n%d\n%%%%EOF\n" % x
    return bytes(out), pos


class _NoCipher:
    """Uma cifra que não muda nada, para reescrever um PDF sem senha pelos mesmos caminhos."""
    metadata = True

    def decrypt(self, data, num, gen, flux):
        return data


class TestPdfMadeAnyWay(unittest.TestCase):
    """Os PDFs dos bancos nem sempre seguem o padrão à risca: comentários, escapes raros, xref quebrada ou híbrida,
    fluxos sem o tamanho certo. O que dá para entender é lido; o resto é InvalidPdf, nunca outro erro."""

    def test_valores_raros(self):
        self.assertEqual(P._value(b"% um comentario\n  7", 0)[0], 7, "comentário antes do valor")
        self.assertEqual(P._value(b"<414>", 0)[0], b"A@", "hexadecimal com número ímpar de dígitos: completa com 0")
        self.assertEqual(P._literal_text(b"(a\\\r\nb)", 0)[0], b"ab", "barra no fim da linha (\\r\\n) continua")
        self.assertEqual(P._literal_text(b"(\\q)", 0)[0], b"q", "escape que não existe: fica a letra")
        with self.assertRaises(P.InvalidPdf):
            P._literal_text(b"(a\\", 0)
        with self.assertRaises(P.InvalidPdf):
            P._value(b"@", 0)

    def test_preditor_png_media_e_paeth(self):
        # linha 1 com Média (3), linha 2 com Paeth (4), 2 colunas
        self.assertEqual(P._png(bytes([3, 10, 20, 4, 1, 1]), 2), bytes([10, 25, 11, 26]))

    def test_fluxo_compactado_cortado(self):
        self.assertEqual(P._decode({"Filter": P.Name("FlateDecode")}, zlib.compress(b"Mercado Bom")[:-4]), b"Mercado Bom",
                         "sem o fim (a soma de conferência), o que veio vale")

    def test_xref_quebrada(self):
        for xref in (b"xref\nlixo\ntrailer << >>\n", b"xref\n0 2\n0000000000 65535 f \nlixo\ntrailer << >>\n"):
            with self.subTest(xref=xref):
                d = b"%PDF-1.4\n" + xref
                with self.assertRaises(P.InvalidPdf):
                    P._Reader(d + b"startxref\n9\n%%EOF")
        with self.assertRaises(P.InvalidPdf, msg="startxref no meio do nada"):
            P._Reader(b"%PDF-1.4\n1 0 obj 5 endobj\nlixo\nstartxref\n29\n%%EOF")
        with self.assertRaises(P.InvalidPdf, msg="startxref num objeto que não é xref"):
            P._Reader(b"%PDF-1.4\n1 0 obj 5 endobj\nstartxref\n9\n%%EOF")

    def test_xref_hibrida(self):
        """Tabela clássica com /XRefStm (PDFs 1.5 "híbridos"): os objetos do fluxo também entram."""
        flux = b"<< /Type /XRef /W [1 1 1] /Index [5 2] /Size 7 /Length 5 >>\nstream\n\x01\x00\x00\x01\x00\nendstream"
        d, _ = build({1: b"<< /Type /Catalog >>", 3: flux}, trailer=lambda pos: b"/Root 1 0 R /XRefStm %d" % pos[3])
        read_data = P._Reader(d)
        self.assertEqual(read_data.xref[5], ("n", 0, 0))
        self.assertNotIn(6, read_data.xref, "a linha incompleta do fluxo fica de fora")
        self.assertEqual(read_data.trailer["Root"], (1, 0))

    def test_so_com_fluxos_xref_e_sem_startxref(self):
        """Sem startxref nem trailer: procura os objetos e usa o dicionário do fluxo xref como trailer."""
        d = (b"%PDF-1.5\n1 0 obj << /Type /Catalog >> endobj\n3 0 obj @ endobj\n"
             b"2 0 obj << /Type /XRef /Root 1 0 R /W [1 1 1] /Size 1 /Length 0 >>\nstream\n\nendstream\nendobj\n"
             b"trailer << /Quebrado @ >>\n%%EOF")
        read_data = P._Reader(d)
        self.assertEqual(read_data.trailer["Root"], (1, 0))
        self.assertFalse(P.has_password(d))

    def test_fluxos(self):
        d, pos = build({
            1: b"<< /Type /Catalog >>",
            2: b"3",
            3: b"<< /Length 2 0 R >>\nstream\r\nabc\r\nendstream",
            4: b"<< /Length 9 0 R >>\nstream\nabcd\n\nendstream",
            5: b"<< /Length 99 >>\nstream\nxyz\nendstream",
        })
        read_data = P._Reader(d)
        self.assertEqual(read_data._object_at(pos[3])[3], b"abc", "o tamanho em outro objeto, depois de \\r\\n")
        self.assertEqual(read_data._object_at(pos[4])[3], b"abcd", "tamanho que não existe: até o endstream")
        self.assertEqual(read_data._object_at(pos[5])[3], b"xyz", "tamanho errado: até o endstream")
        with self.assertRaises(P.InvalidPdf, msg="no meio de um objeto"):
            read_data._object_at(pos[3] + 1)
        with self.assertRaises(P.InvalidPdf):
            read_data.value(P.Ref((99, 0)))
        self.assertEqual(read_data.value(5), 5, "um valor direto volta igual")
        read_data.xref[8] = ("n", pos[2] + 1, 0)
        self.assertIsNone(read_data._is_int(P.Ref((8, 0))), "a posição não é de um objeto")
        self.assertIsNone(read_data._is_int(P.Ref((1, 0))), "não é um número")
        with self.assertRaises(P.InvalidPdf, msg="sem xref nem trailer, e o único objeto sem fim"):
            P._Reader(b"%PDF-1.4\n1 0 obj << /Length 3 >>\nstream\nabc")
        no_end = build({1: b"<< /Type /Catalog >>", 2: b"<< /Length 3 >>\nstream\nabc"})
        with self.assertRaises(P.InvalidPdf):
            P._Reader(no_end[0])._object_at(no_end[1][2])

    def test_reescrever_pula_o_que_nao_entende_e_fica_com_a_versao_nova(self):
        objstm = b"<< /Type /ObjStm /N 2 /First 8 /Length 19 >>\nstream\n5 0 6 7 (velho)(seis)\nendstream"
        d, pos = build({1: b"<< /Type /Catalog /Pages 2 0 R >>", 2: b"<< /Type /Pages /Kids [] /Count 0 >>", 4: objstm, 5: b"(novo)"})
        read_data = P._Reader(d)
        read_data.xref[6] = ("c", 4, 1)
        read_data.xref[7] = ("n", pos[5] + 1, 0)  # aponta para o meio de um objeto
        new_item = P._rewrite(read_data, _NoCipher(), None)
        self.assertIn(b"6 0 obj\n(seis)", new_item, "o objeto guardado no ObjStm vira um objeto comum")
        self.assertIn(b"5 0 obj\n<6e6f766f>", new_item, "o 5 de fora é o mais novo")
        self.assertNotIn(b"velho", new_item)
        self.assertNotIn(b"7 0 obj", new_item)
        self.assertEqual(P._Reader(new_item).trailer["Root"], (1, 0))

    def test_trocar_textos_sem_mexer_nos_comentarios(self):
        self.assertEqual(P._replace_texts(b"% (ab)\n(ab)", lambda t: t.upper()), b"% (ab)\n<4142>")

    def test_serializar(self):
        self.assertEqual(P._serialize({"A": True, "B": False, "C": None, "D": {"E": 1}, "F": [P.Name("G"), b"h"]}),
                         b"<</A true /B false /C null /D <</E 1>> /F [/G <68>]>>")

    def test_length_que_nao_existe(self):
        self.assertEqual(P._without_length(b"<< /Type /X >>", 5), b"<< /Type /X /Length 5>>")
        self.assertEqual(P._without_length(b"lixo", 5), b"lixo")
        self.assertEqual(P._without_length(b"<< /Length 9 0 R /Filter /FlateDecode >>", 5), b"<< /Length 5 /Filter /FlateDecode >>")


class TestRareCiphers(unittest.TestCase):
    def test_r5_e_so_o_sha256(self):
        import hashlib
        self.assertEqual(P._hash_r6(b"12345", b"salsalsa", b"", 5), hashlib.sha256(b"12345salsalsa").digest())

    def test_identity_nao_decifra(self):
        c = P._Cipher({"Filter": "Standard", "V": 4, "R": 4, "CF": {"StdCF": {"CFM": "AESV2"}}, "StmF": "StdCF", "StrF": "Identity"}, b"")
        self.assertEqual((c.stream_method, c.text_method), ("aes", None))
        self.assertEqual(c.decrypt(b"Mercado Bom", 3, 0, False), b"Mercado Bom")
        c2 = P._Cipher({"Filter": "Standard", "V": 4, "R": 4, "CF": {"X": {"CFM": "None"}}, "StmF": "X"}, b"")
        self.assertEqual((c2.stream_method, c2.text_method), (None, None), "StrF faltando é Identity")

    @unittest.skipUnless(shutil.which("qpdf"), "precisa do qpdf")
    def test_aes128_com_metadados_sem_cifra(self):
        """--cleartext-metadata (/EncryptMetadata false): a chave muda e o fluxo de metadados fica como está."""
        folder = temp_folder()
        exit_ = os.path.join(folder, "fatura.pdf")
        r = subprocess.run(["qpdf", "--encrypt", "12345", "dono789", "128", "--use-aes=y", "--cleartext-metadata", "--",
                            os.path.join(FIX, "fatura-azul.pdf"), exit_], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(exit_, "rb") as f:
            data = f.read()
        self.assertIn(b"/EncryptMetadata false", data)
        is_open = P.open_(data, ["12345"])
        self.assertFalse(P.has_password(is_open))
        self.assertIn(b"Mercado Bom", content(is_open))
        with self.assertRaises(P.WrongPassword):
            P.open_(data, ["errada"])


# ---------------------------------------------------------------------------------------------------------------
class TestPasswordsOnServer(unittest.TestCase):
    def setUp(self):
        if os.path.exists(S.PASSWORDS_PATH):
            os.remove(S.PASSWORDS_PATH)

    def test_cadastrar_listar_apagar(self):
        self.assertEqual(S.list_passwords(), [])
        l = S.new_password("CPF da Ana", " 12345 ")
        self.assertEqual([(x["nome"], x["fim"]) for x in l], [("CPF da Ana", "••••45")], "a tela só vê o fim")
        self.assertNotIn("senha", l[0])
        self.assertEqual(S.pdf_passwords()[0]["senha"], "12345", "guardada sem os espaços")
        l = S.new_password("", "987")
        self.assertEqual([(x["nome"], x["fim"]) for x in l], [("CPF da Ana", "••••45"), ("Senha 2", "••••")], "curta: nada à mostra")
        l = S.new_password("CPF do Beto", "12345")
        self.assertEqual(len(l), 2, "a mesma senha só troca o nome")
        self.assertEqual(l[0]["nome"], "CPF do Beto")
        l = S.delete_password(l[1]["id"])
        self.assertEqual([x["nome"] for x in l], ["CPF do Beto"])

    def test_so_o_app_le_o_arquivo_das_senhas(self):
        """As senhas (quase sempre pedaços do CPF) ficam num arquivo 0o600, como as chaves; a proteção entra com o arquivo ainda vazio, e não depois
        de escrito."""
        import unittest.mock as mock
        seen_items = []
        for_real = os.chmod

        def chmod(file, mode):
            seen_items.append((os.path.basename(file).split(".json")[0], mode, os.path.getsize(file)))
            for_real(file, mode)
        with mock.patch.object(S.os, "chmod", chmod):
            l = S.new_password("CPF da Ana", "12345")
            S.delete_password(l[0]["id"])
            S._brapi_write({"token": "x"})
        self.assertEqual(seen_items, [("senhas_pdf", 0o600, 0), ("senhas_pdf", 0o600, 0), ("brapi", 0o600, 0)])
        if os.name == "posix":  # no Windows não há essa permissão
            self.assertEqual(os.stat(S.PASSWORDS_PATH).st_mode & 0o777, 0o600)

    def test_o_arquivo_de_antes_ganha_a_protecao_ao_abrir_o_app(self):
        import unittest.mock as mock
        safe_files.write(S.PASSWORDS_PATH, "{}")  # como a 1.191.0 gravava
        seen_items = []
        with mock.patch.object(S.os, "chmod", lambda file, mode: seen_items.append((file, mode))), \
                mock.patch.object(S.threading, "Thread"), mock.patch.object(S, "LISTENING", None), mock.patch.object(S, "Server"), \
                mock.patch.object(S, "publish_integration"), mock.patch.object(S, "publish_to_correria"):
            S.main()
        self.assertIn((S.PASSWORDS_PATH, 0o600), seen_items)

    def test_senha_vazia_e_limite(self):
        with self.assertRaisesRegex(ValueError, "Digite a senha"):
            S.new_password("Nada", "  ")
        for k in range(20):
            S.new_password("", f"senha{k}")
        with self.assertRaisesRegex(ValueError, "20 senhas"):
            S.new_password("", "mais uma")

    def test_arquivo_estragado(self):
        safe_files.write(S.PASSWORDS_PATH, "não é json")
        self.assertEqual(S.list_passwords(), [])
        safe_files.write(S.PASSWORDS_PATH, '{"senhas": [{"id": "a", "senha": 5}, "x", {"id": "b", "senha": "ok"}]}')
        self.assertEqual([x["id"] for x in S.list_passwords()], ["b"])

    def test_abre_com_as_cadastradas(self):
        S.new_password("Outra", "000")
        S.new_password("CPF da Ana", "12345")
        self.assertIn(b"Mercado Bom", content(S.open_pdf(file("fatura-aes256.pdf"))))
        b = file("fatura-azul.pdf")
        self.assertIs(S.open_pdf(b), b, "sem senha: nem tenta")

    def test_pede_a_senha(self):
        with self.assertRaises(S.PdfPasswordError) as e:
            S.open_pdf(file("fatura-aes256.pdf"))
        self.assertEqual((str(e.exception), e.exception.code), ("Este PDF tem senha.", "senha_pdf"))
        S.new_password("Outra", "000")
        with self.assertRaisesRegex(S.PdfPasswordError, "Nenhuma das senhas cadastradas abre este PDF."):
            S.open_pdf(file("fatura-aes256.pdf"))
        with self.assertRaisesRegex(S.PdfPasswordError, "Senha errada para este PDF."):
            S.open_pdf(file("fatura-aes256.pdf"), "111")

    def test_digitada_e_guardada_para_as_proximas(self):
        S.open_pdf(file("fatura-aes256.pdf"), "12345", stash=True, file_name="fatura-novembro.pdf")
        self.assertEqual([(x["nome"], x["fim"]) for x in S.list_passwords()], [("Da fatura fatura-novembro", "••••45")])
        S.open_pdf(file("fatura-rc4-40.pdf"))  # agora abre sozinha
        S.open_pdf(file("fatura-rc4-40.pdf"), "dono789", stash=False)
        self.assertEqual(len(S.list_passwords()), 1, "sem guardar: não guarda")

    def test_nao_guarda_a_digitada_que_nao_abriu(self):
        S.new_password("CPF da Ana", "12345")
        S.open_pdf(file("fatura-aes256.pdf"), "999", stash=True)  # abriu com a cadastrada
        self.assertEqual(len(S.list_passwords()), 1)

    def test_pdf_que_nao_entende(self):
        b = file("fatura-rc4-40.pdf").replace(b"/Filter /Standard", b"/Filter /PubSec00")
        with self.assertRaisesRegex(ValueError, "Não consegui abrir este PDF com senha. Tente um print da fatura."):
            S.open_pdf(b, "12345")

    def test_registro_so_com_o_tipo_de_protecao(self):
        log = []
        with mock.patch.object(S, "log", lambda *a: log.append(" ".join(map(str, a)))):
            with self.assertRaises(S.PdfPasswordError):
                S.open_pdf(file("fatura-aes256.pdf"))
            self.assertEqual(log, [], "sem senha nenhuma: só pede, nada no registro")
            S.new_password("Outra", "00077")
            with self.assertRaises(S.PdfPasswordError):
                S.open_pdf(file("fatura-aes256.pdf"), "11166")
            with self.assertRaises(ValueError):
                S.open_pdf(file("fatura-rc4-40.pdf").replace(b"/Filter /Standard", b"/Filter /PubSec00"), "12345")
        self.assertEqual(log[0], "PDF com senha: nenhuma senha serviu · Standard V5 R6 AESV3 256 bits")
        self.assertTrue(log[1].startswith("PDF com senha: não consegui abrir · PubSec00 V1 R2 40 bits"), log[1])
        for password in ("00077", "11166", "12345", "Mercado"):
            self.assertNotIn(password, " ".join(log), "nem a senha nem o conteúdo vão para o registro")

    def test_leitura_por_ia_com_pdf_com_senha(self):
        body = {"modo": "auto", "anexo": {"b64": "data:application/pdf;base64," + base64.b64encode(file("fatura-aes256.pdf")).decode()}}
        sent = []
        with mock.patch.object(S.time, "sleep"), mock.patch.object(S, "IA_MOCK", True), \
                mock.patch.object(S, "record_usage", side_effect=lambda *a, **k: sent.append(a)):
            with self.assertRaises(S.PdfPasswordError):
                S.ai_read(dict(body))
            r = S.ai_read(dict(body, senha="12345", guardar_senha=True, nome_arquivo="azul.pdf"))
        self.assertEqual(r["entidade"], "ai_task.simulada")
        self.assertEqual(S.list_passwords()[0]["nome"], "Da fatura azul")

    def test_pdf_aberto_e_o_que_vai_para_a_ia(self):
        S.new_password("CPF da Ana", "12345")
        seen = {}
        real = S.open_pdf

        def spy(*a, **k):
            seen["aberto"] = real(*a, **k)
            return seen["aberto"]
        body = {"modo": "auto", "anexo": {"b64": base64.b64encode(file("fatura-rc4-128.pdf")).decode()}}
        with mock.patch.object(S.time, "sleep"), mock.patch.object(S, "IA_MOCK", True), mock.patch.object(S, "open_pdf", side_effect=spy):
            S.ai_read(body)
        self.assertFalse(P.has_password(seen["aberto"]))


class TestRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s = Server()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def test_senhas_pela_api(self):
        for x in self.s.get("/api/senhas")[2]["senhas"]:  # começa sem nenhuma (os testes dividem o servidor)
            self.s.post("/api/senhas/apagar", {"id": x["id"]})
        st, _, r = self.s.post("/api/senhas", {"nome": "CPF da Ana", "senha": "12345"})
        self.assertEqual((st, [x["fim"] for x in r["senhas"]]), (200, ["••••45"]))
        st, _, r = self.s.get("/api/senhas")
        self.assertEqual(r["senhas"][0]["nome"], "CPF da Ana")
        self.assertNotIn("12345", str(r), "a senha nunca vai para a tela")
        st, _, r = self.s.post("/api/senhas", {"nome": "x", "senha": ""})
        self.assertEqual((st, r["erro"]), (400, "Digite a senha."))
        st, _, r = self.s.post("/api/senhas/apagar", {"id": self.s.get("/api/senhas")[2]["senhas"][0]["id"]})
        self.assertEqual(r["senhas"], [])

    def test_fora_das_exportacoes(self):
        self.s.post("/api/senhas", {"nome": "CPF", "senha": "senha-secreta-77"})
        for route in ("/api/export/json", "/api/export/zip", "/api/state"):
            st, _, body = self.s.get(route, uncooked=True)
            self.assertEqual(st, 200, route)
            self.assertNotIn(b"senha-secreta-77", body, route)
            if route.endswith("zip"):
                with zipfile.ZipFile(io.BytesIO(body)) as z:
                    self.assertFalse(any(b"senha-secreta-77" in z.read(n) for n in z.namelist()), "nem dentro do zip")

    def test_ler_pdf_com_senha_pede_a_senha(self):
        b64 = base64.b64encode(file("fatura-aes256.pdf")).decode()
        st, _, r = self.s.post("/api/ia/ler", {"modo": "auto", "anexo": {"b64": b64}})
        self.assertEqual((st, r.get("codigo")), (400, "senha_pdf"))
        st, _, r = self.s.post("/api/ia/ler", {"modo": "auto", "anexo": {"b64": b64}, "senha": "12345"})
        self.assertEqual(st, 200)


if __name__ == "__main__":
    unittest.main()
