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
class MediaTest : PhoneTestBase() {
    private val monitors = mutableListOf<Instrumentation.ActivityMonitor>()
    private val created = mutableListOf<Uri>()

    @After
    fun cleanUp() {
        monitors.forEach(inst::removeMonitor)
        created.forEach { ctx.contentResolver.delete(it, null, null) }
    }

    /** No lugar da tela do Android que abriria, a resposta que ela daria. */
    private fun whenOpening(action: String, answer: (Intent) -> Intent?) {
        monitors += object : Instrumentation.ActivityMonitor() {
            override fun onStartActivity(i: Intent) = if (i.action == action) Instrumentation.ActivityResult(Activity.RESULT_OK, answer(i)) else null
        }.also(inst::addMonitor)
    }

    private fun jpeg(uri: Uri) = ctx.contentResolver.openOutputStream(uri)!!.use { Bitmap.createBitmap(40, 40, Bitmap.Config.ARGB_8888).apply { eraseColor(Color.GREEN) }.compress(Bitmap.CompressFormat.JPEG, 90, it) }

    private fun addToGallery(name: String): Uri = ctx.contentResolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, ContentValues().apply {
        put(MediaStore.Images.Media.DISPLAY_NAME, name)
        put(MediaStore.Images.Media.MIME_TYPE, "image/jpeg")
    })!!.also { created += it; jpeg(it) }

    @Suppress("DEPRECATION")
    @Test
    fun photosAndFiles() {
        grant(Manifest.permission.CAMERA)
        signIn()
        // o campo que pede a câmera: abre direto nela, e a foto tirada vai para o app
        whenOpening(MediaStore.ACTION_IMAGE_CAPTURE) { i ->
            jpeg(i.getParcelableExtra(MediaStore.EXTRA_OUTPUT)!!)
            null
        }
        find(By.text("Tirar foto")).click()
        waitForOutput("take: foto-")
        // o campo de uma foto: a galeria, com a câmera ao lado
        val requests = mutableListOf<Intent>()
        var answer = Intent()
        whenOpening(Intent.ACTION_CHOOSER) {
            requests += it
            answer
        }
        answer = Intent().setData(addToGallery("festa.jpg"))
        find(By.text("Uma foto")).click()
        waitForOutput("photo: festa.jpg image/jpeg")
        val single = requests.last()
        assertEquals("image/*", single.getParcelableExtra<Intent>(Intent.EXTRA_INTENT)!!.type)
        assertEquals(MediaStore.ACTION_IMAGE_CAPTURE, (single.getParcelableArrayExtra(Intent.EXTRA_INITIAL_INTENTS)!!.single() as Intent).action)
        // várias de uma vez
        val two = listOf(addToGallery("nota-1.jpg"), addToGallery("nota-2.jpg"))
        answer = Intent().apply { clipData = ClipData.newUri(ctx.contentResolver, "fotos", two[0]).apply { addItem(ClipData.Item(two[1])) } }
        find(By.text("Várias fotos")).click()
        waitForOutput("nota-1.jpg image/jpeg")
        waitForOutput("nota-2.jpg image/jpeg")
        assertTrue(requests.last().getParcelableExtra<Intent>(Intent.EXTRA_INTENT)!!.getBooleanExtra(Intent.EXTRA_ALLOW_MULTIPLE, false))
        // um arquivo que não é foto: sem a câmera
        answer = Intent().setData(two[0])
        find(By.text("Anexar arquivo")).click()
        waitForOutput("attachment: ")
        assertNull(requests.last().getParcelableArrayExtra(Intent.EXTRA_INITIAL_INTENTS))
        assertEquals("application/zip application/json", requests.last().getParcelableExtra<Intent>(Intent.EXTRA_INTENT)!!.getStringArrayExtra(Intent.EXTRA_MIME_TYPES)!!.joinToString(" "))
    }

    @Test
    fun liveCameraMicrophoneAndScreen() {
        requireModernWebView()
        grant(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO)
        signIn()
        find(By.text("Ler com a câmera")).click()
        waitForOutput("câmera true")
        find(By.text("Falar agora")).click()
        waitForOutput("microfone 1")
        // o que este WebView tem, para o registro do teste
        js("((self.BarcodeDetector ? BarcodeDetector.getSupportedFormats() : Promise.resolve(['não tem'])).then((l) => (window.formats = l.join()), (e) => (window.formats = String(e))), true)")
        waitForJs("!!window.formats")
        control("note", JSONObject(js("({ ua: navigator.userAgent.replace(/.*(Chrome.*)/, '$1'), codes: window.formats, voice: typeof speechSynthesis, vibrate: typeof navigator.vibrate, clipboard: typeof navigator.clipboard })")))
        assertEquals("\"false\"", js("String(/; wv/.test(navigator.userAgent))"))
        find(By.text("Tela cheia")).click()
        waitForOutput("cheia")
        shot("16-full-screen")
        ui.pressBack()
        waitForOutput("saiu da cheia")
        val requests = mutableListOf<Intent>()
        whenOpening(Intent.ACTION_CHOOSER) {
            requests += it
            null
        }
        scrollTo("Mandar a lista").click()
        waitForOutput("mandou")
        waitUntil("o Compartilhar do Android") { requests.isNotEmpty() }
        @Suppress("DEPRECATION")
        assertEquals("Leite", requests[0].getParcelableExtra<Intent>(Intent.EXTRA_INTENT)!!.getStringExtra(Intent.EXTRA_TEXT))
        // a tela acesa, enquanto o app pede
        val isAwake = { activity!!.window.attributes.flags and android.view.WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON != 0 }
        js("(navigator.wakeLock.request('screen').then((t) => (window.lock = t)), true)")
        waitUntil("a tela ficar acesa") { isAwake() || js("!!window.lock") == "true" }
        js("(window.lock.release(), true)")
        waitUntil("a tela voltar a apagar") { !isAwake() }
        scrollTo("Imprimir etiqueta").click()
        waitUntil("a impressão do Android") { ui.currentPackageName == "com.android.printspooler" }
        shot("17-print")
        ui.pressBack()
        waitUntil("voltar ao aplicativo") { ui.currentPackageName == ctx.packageName }
    }

    @Test
    fun demo() {
        grant(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO)
        ui.executeShellCommand("cmd connectivity airplane-mode enable") // sem internet nenhuma
        try {
            openApp()
            shot("18-first-screen")
            find(By.desc("Ver a demonstração")).click()
            find(By.text("Demonstração, com dados inventados"))
            waitForJs(AT_START)
            shot("19-demo")
            requireModernWebView() // os apps também precisam dele
            // com a página de verdade dentro, os 8 apps abrem; sem ela (antes da primeira release), só o recado
            if (js("!!document.querySelector('#dados')") == "true") for ((app, word) in listOf(
                // a palavra que só aparece com os dados na tela: sem ela, a foto saía pela metade
                "cronologia" to "Hoje · \\d", "resolvia" to "pendentes", "memoria" to "Gratidão|Hoje", "gerencia" to "Patrimônio",
                "inventario" to "itens em", "economia" to "Economia possível", "odisseia" to "Continuar vendo", "correria" to "Dentista")) {
                js("(window.correriaSite.abrir('$app'), true)")
                waitForJs("((d) => !!d && !!d.body && [d.body, ...[...d.querySelectorAll('*')].map((e) => e.shadowRoot)].some((e) => e && /$word/i.test(e.textContent)))(document.querySelector('iframe')?.contentDocument)", 60_000)
                Thread.sleep(1500)
                shot("20-demo-$app")
            }
            js("(location.href = '/test/', true)")
            find(By.text("Abrir a câmera")).click()
            waitForJs("document.querySelector('#output').textContent.startsWith('Câmera aberta')")
            find(By.text("Usar o microfone")).click()
            waitForJs("document.querySelector('#output').textContent === 'Microfone aberto'")
            whenOpening(Intent.ACTION_CHOOSER) { Intent().setData(addToGallery("planta.jpg")) }
            find(By.text("Tirar ou escolher fotos")).click()
            waitForJs("document.querySelector('#output').textContent.startsWith('planta.jpg')")
            whenOpening(Intent.ACTION_VIEW) { null }
            find(By.text("Baixar a lista")).click()
            waitUntil("o arquivo da demonstração") { ctx.contentResolver.query(MediaStore.Downloads.EXTERNAL_CONTENT_URI, null, "${MediaStore.Downloads.DISPLAY_NAME} LIKE 'lista-da-ana%'", null, null)!!.use { it.count } > 0 }
            // nada vai para fora, e o que é da casa não existe aqui
            js("(fetch('http://localhost:8124/note', { mode: 'no-cors' }).then(() => (window.sent = 'foi'), () => (window.sent = 'não foi')), true)")
            waitForJs("window.sent === 'não foi'")
            js("(window.correriaCanal.addEventListener('message', (e) => (window.said = JSON.parse(e.data).erro)), window.correriaCanal.postMessage(JSON.stringify({ n: 1, fazer: 'escolher' })), true)")
            waitForJs("window.said === 'Isto não funciona na demonstração.'")
            assertEquals("", store.address)
            // sair apaga o que ela guardou
            assertEquals("a fala da demonstração é a dela", "\"undefined\"", js("typeof window.CorreriaApp"))
            js("(localStorage.setItem('x', '1'), document.cookie = 'y=1; path=/', true)")
            find(By.desc("Sair")).click()
            find(By.desc("Entrar"))
            find(By.desc("Ver a demonstração")).click()
            waitForJs(AT_START)
            assertEquals("\"null \"", js("localStorage.getItem('x') + ' ' + document.cookie"))
            find(By.desc("Sair")).click()
            assertNotNull(find(By.desc("Entrar")))
            assertNull(activity!!.web)
        } finally {
            ui.executeShellCommand("cmd connectivity airplane-mode disable")
        }
        // a casa de verdade não vê nada da demonstração, e voltar dela não tira a pessoa do site
        typeAddress("localhost:8123")
        typePassword()
        assertEquals("null", js("localStorage.getItem('x')"))
        inst.runOnMainSync { activity!!.startActivity(Intent(ctx, MainActivity::class.java).setAction(MainActivity.CHANGE_ADDRESS)) }
        find(By.desc("Ver a demonstração")).click()
        waitForJs(AT_START)
        find(By.desc("Sair")).click()
        find(By.desc("Cancelar")).click()
        waitForModule("CorrerIA")
    }

    private companion object {
        const val AT_START = "location.origin === '${Demo.ORIGIN}' && location.pathname === '/' && document.readyState === 'complete'"
    }
}
