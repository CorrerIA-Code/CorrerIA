"""O relatório em PDF (o Baixar PDF):

- **Mostrar itens**: desligado, o relatório sai sem as tabelas de cada cômodo; ficam o cabeçalho, os números e os
  gráficos.
- Os gráficos no **mosaico**: cada cartão entra na coluna mais curta, na ordem; nenhum fica cortado entre duas páginas (o que não cabe
  vai para a página seguinte, e um mais alto que uma página vai em partes); no fim de cada página, o último de cada coluna
  estica até o fim do mais comprido.
A casa de teste e gráficos inventados."""
import importlib
import re
import unittest
import zlib

importlib.import_module("_boot")  # o caminho do app, também com este arquivo sozinho
from shared import pdf
from reports import report_inventaria as report
from test_u_report import NOW, HOME, CATS, texts, thumb
import contextlib

M, TOP_EDGE = 40, pdf.A4[1]
END, START = TOP_EDGE - 64, M + 26  # o pé e o começo de uma página nova, como no generate_pdf
# onde começa o título do cartão em cada coluna (depois do ícone num quadrado, desde os ícones no PDF: 24 a mais)
LEFT, DIR = M + 12 + 24, M + 12 + (pdf.A4[0] - 2 * M - 12) / 2 + 12 + 24


def pages(raw):
    """O conteúdo de cada página, na ordem (as fotos não abrem com o zlib)."""
    out = []
    for m in re.finditer(rb"stream\n(.*?)\nendstream", raw, re.S):
        with contextlib.suppress(zlib.error):
            out.append(zlib.decompress(m.group(1)).decode("latin-1"))
    return out


def title_list(raw):
    """Os títulos dos cartões dos gráficos (12,5 pt, negrito): {título: (página, x, y de cima para baixo)}."""
    out = {}
    for k, pg in enumerate(pages(raw)):
        for m in re.finditer(r"BT /F2 12\.50 Tf [\d. ]+ rg ([\d.]+) ([\d.]+) Td \((.*?)\) Tj ET", pg):
            out[m.group(3).replace(r"\(", "(").replace(r"\)", ")")] =(k, float(m.group(1)), round(TOP_EDGE - float(m.group(2)), 2))
    return out


def rows(n, name="Coisa"):
    return [{"nome": f"{name} {k}", "sub": "", "v": 1000 - k} for k in range(n)]


def with_charts(charts, value=()):
    """O relatório da casa de teste com estes gráficos (e, 1.182.0, estas partes do Onde está o valor)."""
    d = report.data(HOME["rooms"], HOME["items"], CATS, now=NOW)
    d["graficos"], d["valor"] = [{"id": "acaba", **g} for g in charts], list(value)
    return d


def series(n=24):
    return [{"v": 1000 + k, "rotulo": f"m{k}"} for k in range(n)]


class ShowItems(unittest.TestCase):
    def test_desligado_sai_sem_as_tabelas_dos_comodos(self):
        d = report.data(HOME["rooms"], HOME["items"], CATS, now=NOW, entries=False)
        self.assertEqual(d["secoes"], [], "sem as seções dos cômodos")
        self.assertFalse(d["vazio"], "a casa tem itens")
        all_items = report.data(HOME["rooms"], HOME["items"], CATS, now=NOW)
        self.assertEqual((d["contagem"], d["numeros"], d["graficos"], d["valor"]), (all_items["contagem"], all_items["numeros"], all_items["graficos"], all_items["valor"]),
                         "o cabeçalho, os números e os gráficos ficam iguais")
        raw = report.generate_pdf(d, read_photo=thumb)
        t = texts(raw)
        for s in ("(Relat\xf3rio) Tj", "(38 itens em 6 c\xf4modos \xb7 07/11/2026 \xe0s 17:05) Tj", "(Patrim\xf4nio) Tj",
                  "(Onde est\xe1 o valor) Tj", "(C\xf4modos) Tj", "(Categorias) Tj", "(Itens mais valiosos) Tj", "(DESENVOLVIMENTO DE SOFTWARES) Tj"):
            self.assertIn(s, t)
        # 14 pt: o nome de cada cômodo no alto da tabela dele
        for s in ("(SAL-001) Tj", "(Subtotal) Tj", "(C\xd3DIGO) Tj", "(ITEM) Tj", "(Nenhum item cadastrado.) Tj", "BT /F2 14.00 Tf"):
            self.assertFalse(s in t, f"sem {s}")
        self.assertFalse(b"/Subtype /Image" in raw, "sem as tabelas, sem as fotos dos itens")
        self.assertEqual(int(re.search(rb"/Count (\d+)", raw).group(1)), 1, "uma página só: os números e os gráficos")
        self.assertNotIn("(p\xe1gina 1 de 1) Tj", t)

    def test_ligado_continua_com_as_tabelas(self):
        d = report.data(HOME["rooms"], HOME["items"], CATS, now=NOW)
        self.assertEqual(len(d["secoes"]), 6)
        t = texts(report.generate_pdf(d, read_photo=thumb))
        self.assertIn("(SAL-001) Tj", t)
        self.assertIn("(Subtotal) Tj", t)

    def test_a_casa_vazia_diz_que_nao_ha_itens_com_ou_sem_a_opcao(self):
        for items in (True, False):
            d = report.data([], [], CATS, now=NOW, entries=items)
            self.assertTrue(d["vazio"])
            self.assertIn("(Nenhum item cadastrado.) Tj", texts(report.generate_pdf(d)))


class Mosaic(unittest.TestCase):
    def test_cada_um_na_coluna_mais_curta(self):
        """À esquerda as Faixas, curtas; à direita os Mais valiosos, longos; os Bens entram embaixo das Faixas."""
        alt = [110, 110, 144, 278, 86]  # Cômodos, Categorias, Faixas, Mais valiosos, Bens
        pos = report.pdf_parts.mosaic(alt, 216, END, START)
        self.assertEqual([c for _, c, _, _ in pos], [0, 1, 0, 1, 0], "os Bens na coluna da esquerda, a mais curta")
        self.assertEqual([p for p, _, _, _ in pos], [0] * 5, "tudo na mesma página")
        self.assertEqual([y for _, _, y, _ in pos], [216, 216, 338, 338, 494], "cada um logo embaixo do anterior da coluna, com o vão")
        self.assertEqual([h for _, _, _, h in pos[:4]], [110, 110, 144, 278], "os do meio com a altura deles")
        self.assertEqual(pos[4][2] + pos[4][3], pos[3][2] + pos[3][3], "no fim, o último de cada coluna termina na mesma linha")

    def test_no_empate_a_esquerda_e_a_ordem_de_leitura(self):
        pos = report.pdf_parts.mosaic([100, 100, 100, 100], 216, END, START)
        self.assertEqual([(c, y) for _, c, y, _ in pos], [(0, 216), (1, 216), (0, 328), (1, 328)], "dois a dois, como antes")

    def test_o_que_nao_cabe_vai_para_a_pagina_seguinte(self):
        pos = report.pdf_parts.mosaic([300, 280, 250, 260], 216, END, START)
        # 216+300+12 = 528 (esquerda) e 216+280+12 = 508 (direita): o terceiro, 250, cabe na direita (até 758 ≤ 777,89)
        self.assertEqual(pos[2][:3], (0, 1, 508))
        # o quarto (260) não cabe na esquerda (528+260 = 788 > 777,89): página nova, no alto, à esquerda
        self.assertEqual(pos[3][:3], (1, 0, START))
        for p, _, y, h in pos:
            self.assertLessEqual(y + h, END, "nenhum cartão passa do pé da página")
        self.assertEqual(pos[0][2] + pos[0][3], pos[2][2] + pos[2][3], "na primeira página, o último de cada coluna estica até o mais comprido")
        self.assertEqual(pos[3][3], 260, "sozinho na página, fica com a altura dele")

    def test_um_mais_alto_que_a_pagina_vai_em_partes(self):
        g = {"titulo": "Cômodos", "linhas": rows(70, "Cômodo"), "total": 70000}
        ps = report.parts(g, END - START)
        self.assertGreater(len(ps), 2)
        self.assertEqual([l["nome"] for p in ps for l in p["linhas"]], [l["nome"] for l in g["linhas"]], "todas as linhas, na ordem")
        self.assertEqual([p["titulo"] for p in ps[:2]], ["Cômodos", "Cômodos (continuação)"])
        self.assertTrue(all(report.height(p) <= END - START for p in ps), "cada parte cabe numa página")
        self.assertTrue(all(p["mx"] == 1000 for p in ps), "as barras na escala do gráfico todo")
        self.assertEqual(report.parts({"titulo": "Valor no tempo", "serie": []}, 10), [{"titulo": "Valor no tempo", "serie": []}], "sem linhas, inteiro")
        short = {"titulo": "Bens", "linhas": rows(3)}
        self.assertEqual(report.parts(short, END - START), [short])


class MosaicInPdf(unittest.TestCase):
    def test_os_bens_embaixo_do_curto(self):
        short = {"titulo": "Valor no tempo", "serie": series()}
        self.assertEqual(report.height(short), 152)
        d = with_charts([{"titulo": "Cômodos", "linhas": rows(3, "Cômodo"), "total": 3000},
                          {"titulo": "Categorias", "linhas": rows(3, "Categoria"), "total": 3000},
                          short,
                          {"titulo": "Itens mais valiosos", "linhas": rows(10, "Item"), "total": 10000},
                          {"titulo": "Bens", "linhas": rows(2, "Terreno"), "total": 2000}])
        t = title_list(report.generate_pdf(d, read_photo=thumb))
        x = {k: round(v[1]) for k, v in t.items()}
        self.assertEqual((x["C\xf4modos"], x["Valor no tempo"], x["Bens"]), (LEFT, LEFT, LEFT), "à esquerda: os Cômodos, o curto e os Bens")
        self.assertEqual((x["Categorias"], x["Itens mais valiosos"]), (round(DIR),) * 2, "à direita: as Categorias e os Mais valiosos")
        self.assertEqual({v[0] for v in t.values()}, {0}, "os cinco na primeira página")
        y = {k: v[2] for k, v in t.items()}
        self.assertLess(y["Bens"], y["Itens mais valiosos"] + 278, "os Bens começam antes do fim dos Mais valiosos, sem o vão")
        self.assertAlmostEqual(y["Bens"] - y["Valor no tempo"], 152 + 12, delta=0.05, msg="logo embaixo do curto, com o vão de sempre")

    def test_onde_esta_o_valor_depois_dos_graficos(self):
        """O título na largura toda, depois dos gráficos que levam a uma ação, e as partes no mosaico, embaixo; sem espaço para o título e a primeira
        parte, os dois vão juntos para a página seguinte."""
        parts_ = [{"titulo": "Cômodos", "linhas": rows(3, "Cômodo"), "total": 3000}, {"titulo": "Bens", "linhas": rows(2, "Terreno"), "total": 2000}]
        d = with_charts([{"titulo": "Valor no tempo", "serie": series()}], parts_)
        raw = report.generate_pdf(d, read_photo=thumb)
        t, pg = title_list(raw), pages(raw)
        hdr = re.search(r"BT /F2 15\.00 Tf [\d. ]+ rg ([\d.]+) ([\d.]+) Td \(Onde est\xe1 o valor\) Tj ET", pg[0])
        self.assertTrue(hdr, "o título, 15 pt")
        y_header = TOP_EDGE - float(hdr.group(2))
        self.assertLess(t["Valor no tempo"][2], y_header, "depois dos gráficos")
        self.assertEqual((t["C\xf4modos"][1], round(t["Bens"][1])), (LEFT, round(DIR)), "as partes lado a lado, no mosaico")
        self.assertGreater(min(t["C\xf4modos"][2], t["Bens"][2]), y_header, "embaixo do título")
        top_edge = with_charts([{"titulo": "Comprido", "linhas": rows(21, "Linha"), "total": 21000}], parts_)
        raw = report.generate_pdf(top_edge, read_photo=thumb)
        t, pg = title_list(raw), pages(raw)
        hdr = [k for k, p in enumerate(pg) if "(Onde est\xe1 o valor) Tj" in p]
        self.assertEqual((hdr, t["C\xf4modos"][0]), ([1], 1), "sem lugar no fim da página: o título e as partes na seguinte")
        self.assertNotIn("(Onde est\xe1 o valor) Tj", texts(report.generate_pdf(with_charts([]), read_photo=thumb)), "sem partes, sem o título")

    def test_nenhum_cartao_cortado_entre_paginas(self):
        d = with_charts([{"titulo": "Cômodos", "linhas": rows(70, "Cômodo"), "total": 70000},
                          {"titulo": "Categorias", "linhas": rows(12, "Categoria"), "total": 12000}])
        raw = report.generate_pdf(d, read_photo=thumb)
        ps = pages(raw)
        self.assertGreaterEqual(int(re.search(rb"/Count (\d+)", raw).group(1)), 4, "os gráficos e os cômodos em várias páginas")
        t = title_list(raw)
        self.assertIn("C\xf4modos (continua\xe7\xe3o)", t)
        names = re.findall(r"\((C\xf4modo \d+)\) Tj", "\n".join(ps))
        self.assertEqual(names, [f"C\xf4modo {k}" for k in range(70)], "cada linha uma vez, na ordem")
        for k, pg in enumerate(ps):
            for m in re.finditer(r"BT /F2 9\.50 Tf [\d. ]+ rg [\d.]+ ([\d.]+) Td \((C\xf4modo \d+)\) Tj", pg):
                self.assertLess(TOP_EDGE - float(m.group(1)), END, f"{m.group(2)} acima do pé da página {k + 1}")


class CardsOrder(unittest.TestCase):
    """O PDF na ordem da casa e sem os escondidos."""
    BRANDS = {"kpis": "(Na casa) Tj", "acaba": "(O que acaba e quando) Tj", "garantias": "(Garantias vencendo) Tj",
              "valiosos": "(Valiosos sem foto) Tj", "deprec": "(Valor dos bens daqui a um ano) Tj", "valor": "(Onde est\xe1 o valor) Tj",
              "comodos": "(SAL-001) Tj", "bens": "(BEN-001) Tj", "cons": "(CON-001) Tj"}
    TITLES = {"acaba": "O que acaba e quando", "garantias": "Garantias vencendo", "valiosos": "Valiosos sem foto", "deprec": "Valor dos bens daqui a um ano"}

    def home(self, card_list=None, **more):
        rooms = HOME["rooms"] + [{"id": "bens", "name": "Bens", "code": "BEN", "kind": "bens", "order": 90}]
        items = HOME["items"] + [{"id": "b1", "room": "bens", "seq": 1, "name": "Terreno na serra", "cat": "imoveis", "value": 90000, "qty": "1"}]
        cons = [{"id": "c1", "room": "cons", "seq": 1, "name": "Café em grãos", "cat": "c-alimentos", "dur": 30}]
        new_ones = [{"id": k, "titulo": t, "linhas": rows(2, t[:5]), "total": 2000} for k, t in self.TITLES.items()]
        return report.data(rooms, items, CATS, now=NOW, photos=False, new_ones=new_ones, consumables=cons,
                               cons_room={"id": "cons", "name": "Consumíveis", "code": "CON", "kind": "cons"}, cons_cats={"c-alimentos": "Alimentos"},
                               card_list=card_list, **more)

    def order(self, d):
        """Os cartões que saíram no PDF, na ordem em que aparecem."""
        t = texts(report.generate_pdf(d, read_photo=thumb))
        return [k for _, k in sorted((t.index(s), k) for k, s in self.BRANDS.items() if s in t)]

    def test_sem_nada_guardado_a_ordem_de_sempre(self):
        self.assertEqual(set(self.BRANDS), set(report.CARDS))
        self.assertEqual(self.order(self.home()), list(report.CARDS))

    def test_a_ordem_da_casa(self):
        for new_one in (list(reversed(report.CARDS)), ["comodos", "acaba", "kpis", "garantias", "cons", "valor", "valiosos", "deprec", "bens"]):
            self.assertEqual(self.order(self.home(new_one)), new_one)

    def test_os_escondidos_nao_saem(self):
        for outside in report.CARDS:
            stays = [k for k in report.CARDS if k != outside]
            self.assertEqual(self.order(self.home(stays)), stays, outside)

    def test_tudo_escondido_diz_como_mostrar(self):
        t = texts(report.generate_pdf(self.home([]), read_photo=thumb))
        self.assertIn("(Todos os cart\xf5es est\xe3o escondidos. Mostre algum em Ordem dos cart\xf5es.) Tj", t)
        self.assertIn("(Relat\xf3rio) Tj", t, "o cabeçalho fica")
        self.assertIn("(DESENVOLVIMENTO DE SOFTWARES) Tj", t, "e a marca do pé")
        self.assertFalse([k for k, s in self.BRANDS.items() if s in t])

    def test_so_a_vista_o_que_o_filtros_tirou_diz_como_mostrar(self):
        """Só os Itens por cômodo à vista, com o Mostrar itens desligado: a folha não sai sem nada."""
        sentence = "(Todos os cart\xf5es est\xe3o escondidos."
        self.assertIn(sentence, texts(report.generate_pdf(self.home(["comodos", "bens"], entries=False), read_photo=thumb)))
        self.assertNotIn(sentence, texts(report.generate_pdf(self.home(["comodos", "bens"]), read_photo=thumb)))
        self.assertNotIn(sentence, texts(report.generate_pdf(self.home(["comodos", "acaba"], entries=False), read_photo=thumb)))

    def test_os_graficos_seguidos_ficam_lado_a_lado(self):
        t = title_list(report.generate_pdf(self.home(["acaba", "garantias", "kpis", "valiosos", "deprec"]), read_photo=thumb))
        x = {k: round(t[v][1]) for k, v in self.TITLES.items()}
        self.assertEqual((x["acaba"], x["garantias"], x["valiosos"], x["deprec"]), (LEFT, round(DIR), LEFT, round(DIR)), "dois a dois, dos dois lados dos números")
        y = {k: t[v][2] for k, v in self.TITLES.items()}
        self.assertEqual((y["acaba"], y["valiosos"]), (y["garantias"], y["deprec"]))
        self.assertGreater(y["valiosos"] - y["acaba"], report.height({"linhas": rows(2)}) + 74, "entre os dois pares, os números")

    def test_um_cartao_sem_nada_nao_separa_os_graficos(self):
        """Os bens entre dois gráficos, numa casa sem bens: os dois continuam lado a lado, como na tela."""
        d = with_charts([{"id": "acaba", "titulo": "Um", "linhas": rows(2), "total": 2000}, {"id": "garantias", "titulo": "Dois", "linhas": rows(2), "total": 2000}])
        d["cartoes"] = ["acaba", "bens", "valor", "cons", "garantias"]
        t = title_list(report.generate_pdf(d, read_photo=thumb))
        self.assertEqual((round(t["Um"][1]), round(t["Dois"][1]), t["Um"][2]), (LEFT, round(DIR), t["Dois"][2]))

    def test_os_numeros_no_fim_da_pagina_vao_para_a_seguinte(self):
        d = with_charts([{"id": "acaba", "titulo": "Alto", "linhas": rows(23, "Linha"), "total": 23000}])
        d["cartoes"] = ["acaba", "kpis"]
        pg = pages(report.generate_pdf(d, read_photo=thumb))
        self.assertEqual([k for k, p in enumerate(pg) if "(Patrim\xf4nio) Tj" in p], [1], "inteiros, sem passar do pé da página")

    def test_a_casa_vazia_com_a_ordem_mudada(self):
        for card_list in (["comodos", "kpis"], []):
            t = texts(report.generate_pdf(report.data([], [], CATS, now=NOW, card_list=card_list)))
            self.assertIn("(Nenhum item cadastrado.) Tj", t)
            self.assertNotIn("est\xe3o escondidos", t)


if __name__ == "__main__":
    unittest.main()
