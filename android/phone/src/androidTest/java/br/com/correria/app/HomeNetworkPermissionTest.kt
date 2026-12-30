package br.com.correria.app

import android.Manifest
import android.app.Notification
import android.os.Build
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.uiautomator.By
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.net.InetSocketAddress
import java.net.Socket

/** O site na rede da casa. Para o emulador, o computador é o 10.0.2.2, um endereço de dentro de casa; o localhost dos outros testes não é, e nunca pede nada. */
@RunWith(AndroidJUnit4::class)
class HomeNetworkPermissionTest : PhoneTestBase() {
    private val address = "10.0.2.2:8123"

    /** A ligação crua, sem o aplicativo no meio: o que o Android deixa. */
    private fun canReach() = runCatching { Socket().use { it.connect(InetSocketAddress("10.0.2.2", 8123), 5_000) } }.isSuccess

    private fun button(which: String) = find(By.res("com.android.permissioncontroller:id/permission_${which}_button"))

    /** Uma casa só, num caminho só: a permissão, uma vez dada, vale até o fim. */
    @Test
    fun asksOnlyWhenTheSiteIsAtHome() {
        if (Build.VERSION.SDK_INT < 37) {
            assertTrue("antes do Android 17, nada barra", canReach() && HomeNetwork.isOpen(ctx) && !HomeNetwork.isBlocked(ctx, "https://$address"))
            openApp()
            typeAddress(address)
            find(By.textStartsWith("Não consegui abrir este endereço.")) // sem perguntar nada: o computador do teste não tem https
            return
        }
        assertFalse(HomeNetwork.isOpen(ctx))
        assertTrue(HomeNetwork.isBlocked(ctx, "https://$address"))
        for (away in listOf("http://localhost:8123", "https://203.0.113.7", "https://nao-existe.invalid")) assertFalse(away, HomeNetwork.isBlocked(ctx, away))
        assertFalse("o Android 17 barra a rede da casa", canReach())

        // com o aplicativo fechado, um aviso só
        grant(Manifest.permission.POST_NOTIFICATIONS)
        store.address = "https://$address"
        store.reported = setOf(Item.BATTERY.id)
        assertFalse(DeviceData.send(ctx))
        waitUntil("o aviso da permissão") { shownNotices()["rede"] != null }
        assertEquals("O Android pede uma permissão", shownNotices().getValue("rede").notification.extras.getCharSequence(Notification.EXTRA_TITLE).toString())
        nm.cancelAll()
        assertFalse(DeviceData.send(ctx))
        Thread.sleep(1_000)
        assertNull(shownNotices()["rede"])

        // quem já usava: ao abrir, o Android pergunta. O não tem saída na tela
        openApp()
        button("deny")
        shot("17-home-network-question")
        button("deny").click()
        find(By.text(MainActivity.HOME_NETWORK))
        find(By.desc("Informações do app"))
        shot("18-home-network-denied")

        // quem escreve o endereço agora: a pergunta vem antes de procurar o site
        find(By.desc("Trocar o endereço")).click()
        typeAddress(address)
        button("allow").click()
        find(By.textStartsWith("Não consegui abrir este endereço."))
        assertTrue("com a permissão, a ligação passa", canReach())
        assertFalse(HomeNetwork.isBlocked(ctx, "https://$address"))
    }
}
