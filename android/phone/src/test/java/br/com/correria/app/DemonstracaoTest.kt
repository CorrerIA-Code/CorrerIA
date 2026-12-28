package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Test

class DemonstracaoTest {
    @Test
    fun `o endereço de uma tela leva ao index mais perto dela`() {
        assertEquals(listOf("correria/economia/index.html", "correria/index.html", "index.html"), Demonstracao.telas("correria/economia"))
        assertEquals(listOf("index.html"), Demonstracao.telas(""))
        assertEquals("um arquivo que falta é um arquivo que falta", emptyList<String>(), Demonstracao.telas("apps/correria/app.js"))
        assertEquals("text/javascript", Demonstracao.tipo("a/b.min.js"))
    }
}
