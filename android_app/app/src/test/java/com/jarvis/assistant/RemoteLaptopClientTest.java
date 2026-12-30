package com.jarvis.assistant;

import static org.junit.Assert.*;
import org.junit.Test;

public class RemoteLaptopClientTest {
    @Test
    public void allowsOnlyLocalOrHttpsLanHosts() {
        assertTrue(RemoteLaptopClient.isAllowedLanHost("192.168.1.12:8765"));
        assertTrue(RemoteLaptopClient.isAllowedLanHost("10.0.0.5:8765"));
        assertTrue(RemoteLaptopClient.isAllowedLanHost("172.16.0.10:8765"));
        assertTrue(RemoteLaptopClient.isAllowedLanHost("localhost:8765"));
        assertTrue(RemoteLaptopClient.isAllowedLanHost("https://my-laptop.example.com"));

        assertFalse(RemoteLaptopClient.isAllowedLanHost("http://evil.example.com:8765"));
        assertFalse(RemoteLaptopClient.isAllowedLanHost("172.32.0.1:8765"));
        assertFalse(RemoteLaptopClient.isAllowedLanHost("8.8.8.8:8765"));
        assertFalse(RemoteLaptopClient.isAllowedLanHost(""));
    }

    @Test
    public void generateNonceIsUnique32CharHex() {
        String n1 = RemoteLaptopClient.generateNonce();
        String n2 = RemoteLaptopClient.generateNonce();
        assertEquals(32, n1.length());
        assertEquals(32, n2.length());
        assertTrue(n1.matches("^[0-9a-f]{32}$"));
        assertNotEquals(n1, n2);
    }

    @Test
    public void pingRejectsEmptyAndDisallowedHostSafely() {
        assertFalse(RemoteLaptopClient.ping("", "tok").optBoolean("ok", true));
        assertFalse(RemoteLaptopClient.ping("http://evil.example.com:8765", "tok").optBoolean("ok", true));
    }
}
