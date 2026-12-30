package com.jarvis.assistant;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.KeyFactory;
import java.security.MessageDigest;
import java.security.PublicKey;
import java.security.Signature;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONObject;

public final class OtaUpdater {
    private static final Pattern SEMVER = Pattern.compile("^v?(\\d+)\\.(\\d+)\\.(\\d+)");

    public static int compareSemver(String localV, String remoteV) {
        int[] l = parseSemver(localV);
        int[] r = parseSemver(remoteV);
        if (l == null || r == null) return -1;
        for (int i = 0; i < 3; i++) {
            if (r[i] > l[i]) return 1;
            if (r[i] < l[i]) return -1;
        }
        return 0;
    }

    private static int[] parseSemver(String v) {
        if (v == null) return null;
        Matcher m = SEMVER.matcher(v.trim());
        if (!m.find()) return null;
        return new int[]{Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2)), Integer.parseInt(m.group(3))};
    }

    public static boolean isHttpsUrl(String url) {
        return url != null && url.trim().toLowerCase().startsWith("https://");
    }

    /**
     * Validate OTA manifest structure, HTTPS download URL, 64-hex SHA-256,
     * anti-rollback semver floor, and optional source_commit hex string.
     * Returns empty string when valid, otherwise a concise error code.
     */
    public static String verifyManifestIntegrity(JSONObject manifest, String currentVersion, String platform) {
        if (manifest == null) return "invalid_manifest";
        JSONObject entry = manifest.optJSONObject(platform);
        if (entry == null) return "missing_platform_" + platform;
        String latest = entry.optString("version", "").trim();
        if (parseSemver(latest) == null) return "invalid_semver";
        if (compareSemver(currentVersion, latest) < 0) return "rollback_rejected";
        String dlUrl = entry.optString("url", "").trim();
        if (!isHttpsUrl(dlUrl)) return "insecure_url";
        String sha = entry.optString("sha256", "").trim().toLowerCase();
        if (!sha.matches("[0-9a-f]{64}")) return "invalid_sha256_format";
        String commit = manifest.optString("source_commit", "").trim();
        if (!commit.isEmpty() && !commit.matches("[0-9a-fA-F]{7,40}")) return "invalid_source_commit";
        return "";
    }

    /**
     * Verify a detached SHA256withECDSA signature (Base64 DER) against a Base64 X.509 SPKI public key.
     * Uses only standard java.security APIs available natively on Android API 26+.
     */
    public static boolean verifyEcdsaSignature(byte[] payload, String sigBase64, String spkiPublicKeyBase64) {
        if (payload == null || sigBase64 == null || spkiPublicKeyBase64 == null) return false;
        String sigClean = sigBase64.trim();
        String keyClean = spkiPublicKeyBase64.trim();
        if (sigClean.isEmpty() || keyClean.isEmpty()) return false;
        try {
            byte[] keyBytes = Base64.getDecoder().decode(keyClean);
            byte[] sigBytes = Base64.getDecoder().decode(sigClean);
            PublicKey pub = KeyFactory.getInstance("EC").generatePublic(new X509EncodedKeySpec(keyBytes));
            Signature verifier = Signature.getInstance("SHA256withECDSA");
            verifier.initVerify(pub);
            verifier.update(payload);
            return verifier.verify(sigBytes);
        } catch (Exception ignored) {
            return false;
        }
    }

    public static boolean verifySha256(File file, String expectedHex) {
        if (file == null || !file.exists() || expectedHex == null) return false;
        String exp = expectedHex.trim().toLowerCase();
        if (exp.length() != 64) return false;
        try {
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            try (InputStream is = new FileInputStream(file)) {
                byte[] buf = new byte[65536];
                int n;
                while ((n = is.read(buf)) > 0) md.update(buf, 0, n);
            }
            byte[] dig = md.digest();
            StringBuilder sb = new StringBuilder();
            for (byte b : dig) sb.append(String.format("%02x", b));
            return sb.toString().equals(exp);
        } catch (Exception ignored) {
            return false;
        }
    }

    public static JSONObject check(String currentVersion, String otaRepo) {
        JSONObject out = new JSONObject();
        try {
            String repo = otaRepo == null ? "" : otaRepo.trim().replaceAll("^/+|/+$", "");
            if (repo.isEmpty()) {
                return out.put("status", "dev_mode").put("current_version", currentVersion)
                        .put("changelog", "Dev mode — GitHub OTA repo not linked yet.");
            }
            URL url = new URL("https://github.com/" + repo + "/releases/latest/download/latest.json");
            HttpURLConnection conn = (HttpURLConnection) url.openConnection();
            conn.setConnectTimeout(6000);
            conn.setReadTimeout(6000);
            StringBuilder sb = new StringBuilder();
            try (BufferedReader br = new BufferedReader(new InputStreamReader(conn.getInputStream(), StandardCharsets.UTF_8))) {
                String line;
                while ((line = br.readLine()) != null) sb.append(line);
            }
            conn.disconnect();
            JSONObject manifest = new JSONObject(sb.toString());
            String integrityErr = verifyManifestIntegrity(manifest, currentVersion, "android");
            if (!integrityErr.isEmpty()) {
                return out.put("status", "error").put("error", integrityErr);
            }
            JSONObject entry = manifest.optJSONObject("android");
            String latest = entry.optString("version", "");
            String dlUrl = entry.optString("url", "");
            String sha = entry.optString("sha256", "");
            String changelog = manifest.optString("changelog", "");

            if (compareSemver(currentVersion, latest) == 1) {
                return out.put("status", "update_available")
                        .put("current_version", currentVersion)
                        .put("latest_version", latest)
                        .put("download_url", dlUrl)
                        .put("sha256", sha)
                        .put("changelog", changelog);
            }
            return out.put("status", "up_to_date").put("current_version", currentVersion);
        } catch (Exception exc) {
            try { return out.put("status", "error").put("error", exc.getMessage()); }
            catch (Exception ignored) { return out; }
        }
    }

    public static JSONObject downloadAndVerify(String dlUrl, String expectedSha256, File dest) {
        JSONObject out = new JSONObject();
        try {
            if (!isHttpsUrl(dlUrl)) return out.put("ok", false).put("error", "insecure_url");
            File parent = dest.getParentFile();
            if (parent != null) parent.mkdirs();
            HttpURLConnection conn = (HttpURLConnection) new URL(dlUrl).openConnection();
            conn.setConnectTimeout(10000);
            conn.setReadTimeout(30000);
            try (InputStream is = conn.getInputStream(); FileOutputStream fos = new FileOutputStream(dest)) {
                byte[] buf = new byte[65536];
                int n;
                while ((n = is.read(buf)) > 0) fos.write(buf, 0, n);
            }
            conn.disconnect();
            if (!verifySha256(dest, expectedSha256)) {
                //noinspection ResultOfMethodCallIgnored
                dest.delete();
                return out.put("ok", false).put("error", "sha256_mismatch");
            }
            return out.put("ok", true).put("path", dest.getAbsolutePath());
        } catch (Exception exc) {
            if (dest.exists()) //noinspection ResultOfMethodCallIgnored
                dest.delete();
            try { return out.put("ok", false).put("error", "download_failed"); }
            catch (Exception ignored) { return out; }
        }
    }
}
