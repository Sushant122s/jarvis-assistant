package com.jarvis.assistant;

import static org.junit.Assert.*;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.MessageDigest;
import java.security.Signature;
import java.security.spec.ECGenParameterSpec;
import java.util.Base64;
import org.json.JSONObject;
import org.junit.Test;

public class OtaUpdaterTest {
    @Test
    public void devModeWhenRepoEmpty() {
        assertEquals("dev_mode", OtaUpdater.check("2.4.0", "").optString("status"));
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

    @Test
    public void manifestIntegrityAndAntiRollbackEnforced() throws Exception {
        String validSha = "a".repeat(64);
        JSONObject good = new JSONObject()
                .put("source_commit", "9c568c9")
                .put("android", new JSONObject()
                        .put("version", "2.5.0")
                        .put("url", "https://github.com/u/r/releases/download/v2.5.0/app.apk")
                        .put("sha256", validSha));
        assertEquals("", OtaUpdater.verifyManifestIntegrity(good, "2.4.0", "android"));

        JSONObject rollback = new JSONObject(good.toString());
        rollback.getJSONObject("android").put("version", "2.0.0");
        assertEquals("rollback_rejected", OtaUpdater.verifyManifestIntegrity(rollback, "2.4.0", "android"));

        JSONObject httpBad = new JSONObject(good.toString());
        httpBad.getJSONObject("android").put("url", "http://evil.example/app.apk");
        assertEquals("insecure_url", OtaUpdater.verifyManifestIntegrity(httpBad, "2.4.0", "android"));

        JSONObject shaBad = new JSONObject(good.toString());
        shaBad.getJSONObject("android").put("sha256", "not-hex");
        assertEquals("invalid_sha256_format", OtaUpdater.verifyManifestIntegrity(shaBad, "2.4.0", "android"));
    }

    @Test
    public void ecdsaManifestSignatureVerificationWorks() throws Exception {
        KeyPairGenerator kpg = KeyPairGenerator.getInstance("EC");
        kpg.initialize(new ECGenParameterSpec("secp256r1"));
        KeyPair kp = kpg.generateKeyPair();

        byte[] payload = "{\"version\":\"2.5.0\"}".getBytes(StandardCharsets.UTF_8);
        Signature signer = Signature.getInstance("SHA256withECDSA");
        signer.initSign(kp.getPrivate());
        signer.update(payload);
        String sigB64 = Base64.getEncoder().encodeToString(signer.sign());
        String pubB64 = Base64.getEncoder().encodeToString(kp.getPublic().getEncoded());

        assertTrue(OtaUpdater.verifyEcdsaSignature(payload, sigB64, pubB64));
        assertFalse(OtaUpdater.verifyEcdsaSignature("tampered".getBytes(StandardCharsets.UTF_8), sigB64, pubB64));
        assertFalse(OtaUpdater.verifyEcdsaSignature(payload, "not-base64!!!", pubB64));
        assertFalse(OtaUpdater.verifyEcdsaSignature(payload, "", pubB64));
    }
}
