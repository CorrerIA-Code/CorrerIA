package br.com.correria.app

import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.net.InetAddress

class HomeNetworkTest {
    @Test
    fun `o endereço de dentro de casa e o da internet`() {
        for (ip in listOf("10.0.2.2", "172.16.0.1", "172.31.255.254", "192.168.0.10", "169.254.1.1", "100.64.0.1", "100.127.255.254", "fe80::1")) assertTrue(ip, HomeNetwork.isPrivate(InetAddress.getByName(ip)))
        for (ip in listOf("127.0.0.1", "::1", "172.15.0.1", "172.32.0.1", "192.169.0.1", "100.63.255.255", "100.128.0.1", "203.0.113.7", "2001:db8::1")) assertFalse(ip, HomeNetwork.isPrivate(InetAddress.getByName(ip)))
    }
}
