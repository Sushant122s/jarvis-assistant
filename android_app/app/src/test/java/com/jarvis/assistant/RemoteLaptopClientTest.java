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
}
