package br.com.correria.app

import android.Manifest
import android.app.Activity
import android.app.Instrumentation
import android.content.ClipData
import android.content.ContentValues
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import android.net.Uri
import android.provider.MediaStore
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith

/** As fotos, a câmera, o microfone, a tela cheia, imprimir e compartilhar: no site e na demonstração. */
@RunWith(AndroidJUnit4::class)
class FotosTest : NoEmulador() {
    private val monitores = mutableListOf<Instrumentation.ActivityMonitor>()
    private val criadas = mutableListOf<Uri>()

    @After
    fun arrumar() {
        monitores.forEach(inst::removeMonitor)
        criadas.forEach { ctx.contentResolver.delete(it, null, null) }
    }

    /** No lugar da tela do Android que abriria, a resposta que ela daria. */
    private fun quandoAbrir(acao: String, resposta: (Intent) -> Intent?) {
        monitores += object : Instrumentation.ActivityMonitor() {
            override fun onStartActivity(i: Intent) = if (i.action == acao) Instrumentation.ActivityResult(Activity.RESULT_OK, resposta(i)) else null
        }.also(inst::addMonitor)
    }

    private fun jpeg(onde: Uri) = ctx.contentResolver.openOutputStream(onde)!!.use { Bitmap.createBitmap(40, 40, Bitmap.Config.ARGB_8888).apply { eraseColor(Color.GREEN) }.compress(Bitmap.CompressFormat.JPEG, 90, it) }

    private fun naGaleria(nome: String): Uri = ctx.contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, ContentValues().apply {
        put(MediaStore.Images.Media.DISPLAY_NAME, nome)
        put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg")
    })!!.also { criadas += it; jpeg(it) }

    @Suppress("DEPRECATION")
    @Test
    fun asFotosEosArquivos() {
        pode(Manifest.permission.CAMERA)
        entrar()
        // o campo que pede a câmera: abre direto nela, e a foto tirada vai para o app
        quandoAbrir(MediaStore.ACTION_IMAGE_CAPTURE) { i ->
            jpeg(i.getParcelableExtra(MediaStore.EXTRA_OUTPUT)!!)
            null
        }
        acha(By.text("Tirar foto")).click()
        ateDizer("tirar: foto-")
        // o campo de uma foto: a galeria, com a câmera ao lado
        val pedidos = mutableListOf<Intent>()
        var resposta = Intent()
        quandoAbrir(Intent.ACTION_CHOOSER) {
            pedidos += it
            resposta
        }
        resposta = Intent().setData(naGaleria("festa.jpg"))
        acha(By.text("Uma foto")).click()
        ateDizer("foto: festa.jpg image/jpeg")
        val um = pedidos.last()
        assertEquals("image/*", um.getParcelableExtra<Intent>(Intent.EXTRA_INTENT)!!.type)
        assertEquals(MediaStore.ACTION_IMAGE_CAPTURE, (um.getParcelableArrayExtra(Intent.EXTRA_INITIAL_INTENTS)!!.single() as Intent).action)
        // várias de uma vez
        val duas = listOf(naGaleria("nota-1.jpg"), naGaleria("nota-2.jpg"))
        resposta = Intent().apply { clipData = ClipData.newUri(ctx.contentResolver, "fotos", duas[0]).apply { addItem(ClipData.Item(duas[1])) } }
        acha(By.text("Várias fotos")).click()
        ateDizer("nota-1.jpg image/jpeg")
        ateDizer("nota-2.jpg image/jpeg")
        assertTrue(pedidos.last().getParcelableExtra<Intent>(Intent.EXTRA_INTENT)!!.getBooleanExtra(Intent.EXTRA_ALLOW_MULTIPLE, false))
        // um arquivo que não é foto: sem a câmera
        resposta = Intent().setData(duas[0])
        acha(By.text("Anexar arquivo")).click()
        ateDizer("anexo: ")
        assertNull(pedidos.last().getParcelableArrayExtra(Intent.EXTRA_INITIAL_INTENTS))
        assertEquals("application/zip application/json", pedidos.last().getParcelableExtra<Intent>(Intent.EXTRA_INTENT)!!.getStringArrayExtra(Intent.EXTRA_MIME_TYPES)!!.joinToString(" "))
    }

    @Test
    fun aCameraAoVivoOMicrofoneEaTela() {
        soComWebViewNovo()
        pode(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO)
        entrar()
        acha(By.text("Ler com a câmera")).click()
        ateDizer("câmera true")
        acha(By.text("Falar agora")).click()
        ateDizer("microfone 1")
        // o que este WebView tem, para o registro do teste
        js("((self.BarcodeDetector ? BarcodeDetector.getSupportedFormats() : Promise.resolve(['não tem'])).then((l) => (window.formatos = l.join()), (e) => (window.formatos = String(e))), true)")
        ateJs("!!window.formatos")
        controle("anota", JSONObject(js("({ ua: navigator.userAgent.replace(/.*(Chrome.*)/, '$1'), codigos: window.formatos, voz: typeof speechSynthesis, vibra: typeof navigator.vibrate, copia: typeof navigator.clipboard })")))
        assertEquals("\"false\"", js("String(/; wv/.test(navigator.userAgent))"))
        acha(By.text("Tela cheia")).click()
        ateDizer("cheia")
        foto("16-tela-cheia")
        ui.pressBack()
        ateDizer("saiu da cheia")
        val pedidos = mutableListOf<Intent>()
        quandoAbrir(Intent.ACTION_CHOOSER) {
            pedidos += it
            null
        }
        rolarAte("Mandar a lista").click()
        ateDizer("mandou")
        ate("o Compartilhar do Android") { pedidos.isNotEmpty() }
        @Suppress("DEPRECATION")
        assertEquals("Leite", pedidos[0].getParcelableExtra<Intent>(Intent.EXTRA_INTENT)!!.getStringExtra(Intent.EXTRA_TEXT))
        // a tela acesa, enquanto o app pede
        val acesa = { tela!!.window.attributes.flags and android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON != 0 }
        js("(navigator.wakeLock.request('screen').then((t) => (window.trava = t)), true)")
        ate("a tela ficar acesa") { acesa() || js("!!window.trava") == "true" }
        js("(window.trava.release(), true)")
        ate("a tela voltar a apagar") { !acesa() }
        rolarAte("Imprimir etiqueta").click()
        ate("a impressão do Android") { ui.currentPackageName == "com.android.printspooler" }
        foto("17-imprimir")
        ui.pressBack()
        ate("voltar ao aplicativo") { ui.currentPackageName == ctx.packageName }
    }

    @Test
    fun aDemonstracao() {
        pode(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO)
        ui.executeShellCommand("cmd connectivity airplane-mode enable") // sem internet nenhuma
        try {
            abrir()
            foto("18-primeira-tela")
            acha(By.desc("Ver a demonstração")).click()
            acha(By.text("Demonstração, com dados inventados"))
            ateJs(NO_COMECO)
            foto("19-demonstracao")
            soComWebViewNovo() // os apps também precisam dele
            // com a página de verdade dentro, os 8 apps abrem; sem ela (antes da primeira release), só o recado
            if (js("!!document.querySelector('#dados')") == "true") for ((app, cheia) in listOf(
                // a palavra que só aparece com os dados na tela: sem ela, a foto saía pela metade
                "cronologia" to "Hoje · \\d", "resolvia" to "pendentes", "memoria" to "Gratidão|Hoje", "gerencia" to "Patrimônio",
                "inventario" to "itens em", "economia" to "Economia possível", "odisseia" to "Continuar vendo", "correria" to "Dentista")) {
                js("(window.correriaSite.abrir('$app'), true)")
                ateJs("((d) => !!d && !!d.body && [d.body, ...[...d.querySelectorAll('*')].map((e) => e.shadowRoot)].some((e) => e && /$cheia/i.test(e.textContent)))(document.querySelector('iframe')?.contentDocument)", 60_000)
                Thread.sleep(1500)
                foto("20-demo-$app")
            }
            js("(location.href = '/teste/', true)")
            acha(By.text("Abrir a câmera")).click()
            ateJs("document.querySelector('#veio').textContent.startsWith('Câmera aberta')")
            acha(By.text("Usar o microfone")).click()
            ateJs("document.querySelector('#veio').textContent === 'Microfone aberto'")
            quandoAbrir(Intent.ACTION_CHOOSER) { Intent().setData(naGaleria("planta.jpg")) }
            acha(By.text("Tirar ou escolher fotos")).click()
            ateJs("document.querySelector('#veio').textContent.startsWith('planta.jpg')")
            quandoAbrir(Intent.ACTION_VIEW) { null }
            acha(By.text("Baixar a lista")).click()
            ate("o arquivo da demonstração") { ctx.contentResolver.query(MediaStore.Downloads.EXTERNAL_CONTENT_URI, null, "${MediaStore.Downloads.DISPLAY_NAME} LIKE 'lista-da-ana%'", null, null)!!.use { it.count } > 0 }
            // nada vai para fora, e o que é da casa não existe aqui
            js("(fetch('http://localhost:8124/anota', { mode: 'no-cors' }).then(() => (window.foi = 'foi'), () => (window.foi = 'não foi')), true)")
            ateJs("window.foi === 'não foi'")
            js("(window.correriaCanal.addEventListener('message', (e) => (window.disse = JSON.parse(e.data).erro)), window.correriaCanal.postMessage(JSON.stringify({ n: 1, fazer: 'escolher' })), true)")
            ateJs("window.disse === 'Isto não funciona na demonstração.'")
            assertEquals("", guarda.endereco)
            // sair apaga o que ela guardou
            assertEquals("a fala da demonstração é a dela", "\"undefined\"", js("typeof window.CorreriaApp"))
            js("(localStorage.setItem('x', '1'), document.cookie = 'y=1; path=/', true)")
            acha(By.desc("Sair")).click()
            acha(By.desc("Entrar"))
            acha(By.desc("Ver a demonstração")).click()
            ateJs(NO_COMECO)
            assertEquals("\"null \"", js("localStorage.getItem('x') + ' ' + document.cookie"))
            acha(By.desc("Sair")).click()
            assertNotNull(acha(By.desc("Entrar")))
            assertNull(tela!!.web)
        } finally {
            ui.executeShellCommand("cmd connectivity airplane-mode disable")
        }
        // a casa de verdade não vê nada da demonstração, e voltar dela não tira a pessoa do site
        escreverEndereco("localhost:8123")
        senha()
        assertEquals("null", js("localStorage.getItem('x')"))
        inst.runOnMainSync { tela!!.startActivity(Intent(ctx, Principal::class.java).setAction(Principal.TROCAR)) }
        acha(By.desc("Ver a demonstração")).click()
        ateJs(NO_COMECO)
        acha(By.desc("Sair")).click()
        acha(By.desc("Cancelar")).click()
        ateApp("CorrerIA")
    }

    private companion object {
        const val NO_COMECO = "location.origin === '${Demonstracao.ORIGEM}' && location.pathname === '/' && document.readyState === 'complete'"
    }
}
