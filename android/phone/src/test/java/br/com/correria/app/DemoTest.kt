package br.com.correria.app

import org.junit.Assert.assertEquals
import org.junit.Test

class DemoTest {
    @Test
    fun `o endereço de uma tela leva ao index mais perto dela`() {
        assertEquals(listOf("correria/economia/index.html", "correria/index.html", "index.html"), Demo.pagesFor("correria/economia"))
        assertEquals(listOf("index.html"), Demo.pagesFor(""))
        assertEquals("um arquivo que falta é um arquivo que falta", emptyList<String>(), Demo.pagesFor("apps/correria/app.js"))
        assertEquals("text/javascript", Demo.typeOf("a/b.min.js"))
    }
}
