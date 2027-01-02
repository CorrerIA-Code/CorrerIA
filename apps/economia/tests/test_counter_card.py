"""O Mostrar no balcão e o Leve a receita do Roteiro, na tela do exemplo: o que aparece, e que sem certeza do remédio nada aparece."""
import unittest

from page_functions import on_screen

WRITTEN = "function said(t){ return t && t.strings ? t.strings.map((s, i) => s + said(t.values[i])).join('') : Array.isArray(t) ? t.map(said).join('') : t == null ? '' : String(t); }"
MEDICINE = "Losartana 50 mg 30 comprimidos"
HOUSE = {"repor": {"generico": True}, "lista": [{"produto": MEDICINE}, {"produto": "Arroz 5 kg"}]}


def shown(run, cfg=HOUSE):
    return on_screen({"cfg": cfg, "run": f"({WRITTEN})({run})"})[0].replace("\xa0", " ")


class CounterCard(unittest.TestCase):
    def test_o_que_o_farmaceutico_le(self):
        said = shown(f"counterHtml('{MEDICINE}', genericOf('{MEDICINE}'))")
        for t in (MEDICINE, "6 genéricos iguais", "Preço máximo por lei", "R$ 38,20", "Leve a receita", "reclame no Procon da sua cidade e na Anvisa", "não substitui o farmacêutico"):
            self.assertIn(t, said)

    def test_sem_certeza_nada_aparece(self):
        self.assertEqual(shown("genericRow({it: state.lista[1], i: 1})"), "")
        self.assertIn("Mostrar no balcão", shown("genericRow({it: state.lista[0], i: 0})"))
        self.assertEqual(shown("genericRow({it: state.lista[0], i: 0})", dict(HOUSE, repor={"sem_generico": True})), "")

    def test_a_receita_antes_de_sair(self):
        self.assertIn(f"Leve a receita: {MEDICINE}.", shown(f"recipeRow(['{MEDICINE}', 'Arroz 5 kg'])"))
        self.assertEqual(shown("recipeRow(['Arroz 5 kg'])"), "")


if __name__ == "__main__":
    unittest.main()
