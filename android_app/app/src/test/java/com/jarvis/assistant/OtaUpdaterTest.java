package com.jarvis.assistant;

import static org.junit.Assert.*;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import org.junit.Test;

public class OtaUpdaterTest {
    @Test
    public void devModeWhenRepoEmpty() {
        assertEquals("dev_mode", OtaUpdater.check("1.3.0", "").optString("status"));
    }

    @Test
    public void semverCompareAndHttpsCheck() {
        assertEquals(1, OtaUpdater.compareSemver("0.2.0", "0.10.0"));
        assertEquals(0, OtaUpdater.compareSemver("0.2.0", "v0.2.0"));
        assertEquals(-1, OtaUpdater.compareSemver("1.0.0", "0.9.9"));
        assertTrue(OtaUpdater.isHttpsUrl("https://github.com/a/b/r.apk"));
        assertFalse(OtaUpdater.isHttpsUrl("http://example.com/r.apk"));
    }

    @Test
    public void sha256VerificationWorksAndRejectsTamper() throws Exception {
        File tmp = File.createTempFile("jarvis_ota", ".apk");
        tmp.deleteOnExit();
        byte[] data = "sample-apk-bytes".getBytes(StandardCharsets.UTF_8);
        Files.write(tmp.toPath(), data);

        byte[] dig = MessageDigest.getInstance("SHA-256").digest(data);
        StringBuilder hex = new StringBuilder();
        for (byte b : dig) hex.append(String.format("%02x", b));

        assertTrue(OtaUpdater.verifySha256(tmp, hex.toString()));
        assertFalse(OtaUpdater.verifySha256(tmp, "0".repeat(64)));
    }
}
