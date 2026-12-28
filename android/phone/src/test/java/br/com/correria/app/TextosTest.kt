package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TextosTest {
    @Test
    fun `o nome do arquivo baixado`() {
        val url = "https://casa.exemplo/api/hassio_ingress/abc/api/relatorio.pdf?periodo=mes"
        assertEquals("relatorio.pdf", Baixar.nomeDe(null, "", url, "application/pdf"))
        assertEquals("correria-rondas.pdf", Baixar.nomeDe(null, "correria-rondas.pdf", url, "application/pdf"))
        assertEquals("contas de março.pdf", Baixar.nomeDe("attachment; filename=\"contas.pdf\"; filename*=UTF-8''contas%20de%20mar%C3%A7o.pdf", "x.pdf", url, ""))
        assertEquals("nota 1.pdf", Baixar.nomeDe("attachment; filename=\"nota 1.pdf\"", "", url, ""))
        assertEquals("backup.zip", Baixar.nomeDe("attachment; filename=backup.zip", "", url, ""))
        assertEquals("a+b.txt", Baixar.nomeDe(null, "", "https://casa.exemplo/a+b.txt", ""))
        assertEquals("_.._etc_hosts", Baixar.nomeDe("attachment; filename=\"/../etc/hosts\"", "", url, ""))
        assertEquals("arquivo.pdf", Baixar.nomeDe(null, "", "https://casa.exemplo/", "application/pdf"))
        assertEquals("arquivo", Baixar.nomeDe(null, "...", "", ""))
        assertEquals(120, Baixar.nomeDe(null, "x".repeat(300) + ".pdf", "", "").length)
    }

    @Test
    fun `a resposta comprida é falada em pedaços, no fim das frases`() {
        assertEquals(listOf("Oi, Ana."), Voz.partir("  Oi, Ana. ", 20))
        assertEquals(emptyList<String>(), Voz.partir("  \n ", 20))
        assertEquals(listOf("O leite acabou.", "Compre mais dois", "hoje."), Voz.partir("O leite acabou. Compre mais dois hoje.", 20))
        assertEquals(listOf("x".repeat(20), "x".repeat(5)), Voz.partir("x".repeat(25), 20))
        val texto = "Hoje tem consulta às dez. ".repeat(400)
        val partes = Voz.partir(texto, 4000)
        assertTrue(partes.all { it.length <= 4000 && it.endsWith(".") })
        assertEquals(texto.trim(), partes.joinToString(" "))
    }
}
