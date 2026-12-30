package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class TextsTest {
    @Test
    fun `o nome do arquivo baixado`() {
        val url = "https://casa.exemplo/api/hassio_ingress/abc/api/relatorio.pdf?periodo=mes"
        assertEquals("relatorio.pdf", Downloader.fileName(null, "", url, "application/pdf"))
        assertEquals("correria-rondas.pdf", Downloader.fileName(null, "correria-rondas.pdf", url, "application/pdf"))
        assertEquals("contas de março.pdf", Downloader.fileName("attachment; filename=\"contas.pdf\"; filename*=UTF-8''contas%20de%20mar%C3%A7o.pdf", "x.pdf", url, ""))
        assertEquals("nota 1.pdf", Downloader.fileName("attachment; filename=\"nota 1.pdf\"", "", url, ""))
        assertEquals("backup.zip", Downloader.fileName("attachment; filename=backup.zip", "", url, ""))
        assertEquals("a+b.txt", Downloader.fileName(null, "", "https://casa.exemplo/a+b.txt", ""))
        assertEquals("_.._etc_hosts", Downloader.fileName("attachment; filename=\"/../etc/hosts\"", "", url, ""))
        assertEquals("arquivo.pdf", Downloader.fileName(null, "", "https://casa.exemplo/", "application/pdf"))
        assertEquals("arquivo", Downloader.fileName(null, "...", "", ""))
        assertEquals(120, Downloader.fileName(null, "x".repeat(300) + ".pdf", "", "").length)
    }

    @Test
    fun `o nome que o Android recusa ganha a hora`() {
        assertEquals("contas de março 7.pdf", Downloader.anotherName("contas de março.pdf", 7))
        assertEquals("backup.tar 7.gz", Downloader.anotherName("backup.tar.gz", 7))
        assertEquals("arquivo 7", Downloader.anotherName("arquivo", 7))
        assertEquals(".env 7", Downloader.anotherName(".env", 7))
    }

    @Test
    fun `a resposta comprida é falada em pedaços, no fim das frases`() {
        assertEquals(listOf("Oi, Ana."), Voice.split("  Oi, Ana. ", 20))
        assertEquals(emptyList<String>(), Voice.split("  \n ", 20))
        assertEquals(listOf("O leite acabou.", "Compre mais dois", "hoje."), Voice.split("O leite acabou. Compre mais dois hoje.", 20))
        assertEquals(listOf("x".repeat(20), "x".repeat(5)), Voice.split("x".repeat(25), 20))
        val text = "Hoje tem consulta às dez. ".repeat(400)
        val parts = Voice.split(text, 4000)
        assertTrue(parts.all { it.length <= 4000 && it.endsWith(".") })
        assertEquals(text.trim(), parts.joinToString(" "))
    }
}
