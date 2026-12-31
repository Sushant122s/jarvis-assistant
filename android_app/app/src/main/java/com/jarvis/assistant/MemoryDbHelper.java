package com.jarvis.assistant;

import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.database.sqlite.SQLiteOpenHelper;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

public final class MemoryDbHelper extends SQLiteOpenHelper {
    private static final String DB_NAME = "jarvis_memory.db";
    private static final int DB_VERSION = 1;
    private static final int MAX_STYLE_TOKENS = 20;
    private static final int MAX_TURNS = 200;

    private static final Pattern TOKEN_PAT = Pattern.compile("[a-zA-Z][a-zA-Z0-9']{1,20}");
    private static final Set<String> STOP = new HashSet<>(Arrays.asList(
            "the", "is", "am", "are", "to", "of", "in", "on", "at", "for", "and", "or",
            "ka", "ki", "ke", "ko", "se", "me", "mein", "par", "pe", "ek", "ye", "wo", "ho", "hai", "kya", "karo"));

    public MemoryDbHelper(Context ctx) {
        super(ctx, DB_NAME, null, DB_VERSION);
    }

    @Override
    public void onCreate(SQLiteDatabase db) {
        db.execSQL("CREATE TABLE IF NOT EXISTS style_tokens (token TEXT PRIMARY KEY, count INTEGER NOT NULL, updated_at INTEGER NOT NULL)");
        db.execSQL("CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY AUTOINCREMENT, k TEXT UNIQUE NOT NULL, v TEXT NOT NULL, updated_at INTEGER NOT NULL)");
        db.execSQL("CREATE TABLE IF NOT EXISTS turns (id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL, text TEXT NOT NULL, mood TEXT NOT NULL, intent TEXT NOT NULL, created_at INTEGER NOT NULL)");
        db.execSQL("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, created_at INTEGER NOT NULL)");
        db.execSQL("CREATE TABLE IF NOT EXISTS todos (id INTEGER PRIMARY KEY AUTOINCREMENT, text TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 0, created_at INTEGER NOT NULL)");
    }

    @Override
    public void onUpgrade(SQLiteDatabase db, int oldVersion, int newVersion) {
        onCreate(db);
    }

    public synchronized void learnFromText(String text) {
        if (text == null || text.trim().isEmpty()) return;
        SQLiteDatabase db = getWritableDatabase();
        long now = System.currentTimeMillis();
        Matcher m = TOKEN_PAT.matcher(text);
        int added = 0;
        while (m.find() && added < 15) {
            String tok = m.group().toLowerCase(Locale.ROOT);
            if (STOP.contains(tok)) continue;
            db.execSQL("INSERT INTO style_tokens(token, count, updated_at) VALUES(?, 1, ?) "
                    + "ON CONFLICT(token) DO UPDATE SET count = count + 1, updated_at = excluded.updated_at",
                    new Object[]{tok, now});
            added++;
        }
        db.execSQL("DELETE FROM style_tokens WHERE token NOT IN ("
                + "SELECT token FROM style_tokens ORDER BY count DESC, updated_at DESC LIMIT ?)",
                new Object[]{MAX_STYLE_TOKENS});
    }

    public synchronized JSONObject getStyleSnapshot() {
        JSONObject out = new JSONObject();
        JSONArray top = new JSONArray();
        try (Cursor c = getReadableDatabase().rawQuery(
                "SELECT token FROM style_tokens ORDER BY count DESC, updated_at DESC LIMIT ?",
                new String[]{String.valueOf(MAX_STYLE_TOKENS)})) {
            while (c.moveToNext()) top.put(c.getString(0));
            out.put("top_tokens", top);
        } catch (JSONException ignored) {}
        return out;
    }

    public synchronized void addFact(String key, String value) {
        if (key == null || value == null || key.trim().isEmpty() || value.trim().isEmpty()) return;
        getWritableDatabase().execSQL(
                "INSERT INTO facts(k, v, updated_at) VALUES(?, ?, ?) "
                        + "ON CONFLICT(k) DO UPDATE SET v = excluded.v, updated_at = excluded.updated_at",
                new Object[]{key.trim(), value.trim(), System.currentTimeMillis()});
    }

    public synchronized JSONArray listFacts() {
        JSONArray arr = new JSONArray();
        try (Cursor c = getReadableDatabase().rawQuery(
                "SELECT id, k, v FROM facts ORDER BY updated_at DESC", null)) {
            while (c.moveToNext()) {
                JSONObject o = new JSONObject();
                o.put("id", c.getInt(0));
                o.put("key", c.getString(1));
                o.put("value", c.getString(2));
                arr.put(o);
            }
        } catch (JSONException ignored) {}
        return arr;
    }

    public synchronized boolean updateFact(int id, String key, String value) {
        if (key == null || value == null || key.trim().isEmpty() || value.trim().isEmpty()) return false;
        ContentValues cv = new ContentValues();
        cv.put("k", key.trim());
        cv.put("v", value.trim());
        cv.put("updated_at", System.currentTimeMillis());
        try {
            return getWritableDatabase().update("facts", cv, "id = ?", new String[]{String.valueOf(id)}) > 0;
        } catch (Exception ignored) {
            return false;
        }
    }

    public synchronized void deleteFact(int id) {
        getWritableDatabase().delete("facts", "id = ?", new String[]{String.valueOf(id)});
    }

    public synchronized void addTurn(String role, String text, String mood, String intent) {
        if (text == null || text.trim().isEmpty()) return;
        ContentValues cv = new ContentValues();
        cv.put("role", role);
        cv.put("text", text.trim());
        cv.put("mood", mood);
        cv.put("intent", intent);
        cv.put("created_at", System.currentTimeMillis());
        SQLiteDatabase db = getWritableDatabase();
        db.insert("turns", null, cv);
        db.execSQL("DELETE FROM turns WHERE id NOT IN (SELECT id FROM turns ORDER BY id DESC LIMIT ?)",
                new Object[]{MAX_TURNS});
    }

    public synchronized int clearTurns() {
        return getWritableDatabase().delete("turns", null, null);
    }

    public synchronized JSONArray recentTurns(int limit) {
        JSONArray rev = new JSONArray();
        try (Cursor c = getReadableDatabase().rawQuery(
                "SELECT role, text, mood FROM turns ORDER BY id DESC LIMIT ?",
                new String[]{String.valueOf(Math.max(1, Math.min(limit, MAX_TURNS)))})) {
            while (c.moveToNext()) {
                JSONObject o = new JSONObject();
                o.put("role", c.getString(0));
                o.put("text", c.getString(1));
                o.put("mood", c.getString(2));
                rev.put(o);
            }
        } catch (JSONException ignored) {}
        JSONArray out = new JSONArray();
        for (int i = rev.length() - 1; i >= 0; i--) out.put(rev.optJSONObject(i));
        return out;
    }

    public synchronized void addNote(String text) {
        if (text == null || text.trim().isEmpty()) return;
        ContentValues cv = new ContentValues();
        cv.put("text", text.trim());
        cv.put("created_at", System.currentTimeMillis());
        getWritableDatabase().insert("notes", null, cv);
    }

    public synchronized JSONArray listNotes() {
        JSONArray arr = new JSONArray();
        try (Cursor c = getReadableDatabase().rawQuery("SELECT id, text FROM notes ORDER BY id DESC", null)) {
            while (c.moveToNext()) {
                JSONObject o = new JSONObject();
                o.put("id", c.getInt(0));
                o.put("text", c.getString(1));
                arr.put(o);
            }
        } catch (JSONException ignored) {}
        return arr;
    }

    public synchronized void deleteNote(int id) {
        getWritableDatabase().delete("notes", "id = ?", new String[]{String.valueOf(id)});
    }

    public synchronized void addTodo(String text) {
        if (text == null || text.trim().isEmpty()) return;
        ContentValues cv = new ContentValues();
        cv.put("text", text.trim());
        cv.put("done", 0);
        cv.put("created_at", System.currentTimeMillis());
        getWritableDatabase().insert("todos", null, cv);
    }

    public synchronized JSONArray listTodos() {
        JSONArray arr = new JSONArray();
        try (Cursor c = getReadableDatabase().rawQuery("SELECT id, text, done FROM todos ORDER BY done ASC, id DESC", null)) {
            while (c.moveToNext()) {
                JSONObject o = new JSONObject();
                o.put("id", c.getInt(0));
                o.put("text", c.getString(1));
                o.put("done", c.getInt(2) != 0);
                arr.put(o);
            }
        } catch (JSONException ignored) {}
        return arr;
    }

    public synchronized void toggleTodo(int id) {
        getWritableDatabase().execSQL("UPDATE todos SET done = CASE WHEN done = 0 THEN 1 ELSE 0 END WHERE id = ?",
                new Object[]{id});
    }

    public synchronized void deleteTodo(int id) {
        getWritableDatabase().delete("todos", "id = ?", new String[]{String.valueOf(id)});
    }

    public synchronized String buildCompactSummary(String userName) {
        StringBuilder sb = new StringBuilder();
        if (userName != null && !userName.isEmpty()) sb.append("Name: ").append(userName).append("\n");
        JSONArray facts = listFacts();
        if (facts.length() > 0) {
            sb.append("Facts: ");
            for (int i = 0; i < Math.min(facts.length(), 12); i++) {
                JSONObject f = facts.optJSONObject(i);
                if (f != null) sb.append(f.optString("key")).append("=").append(f.optString("value")).append("; ");
            }
            sb.append("\n");
        }
        JSONArray toks = getStyleSnapshot().optJSONArray("top_tokens");
        if (toks != null && toks.length() > 0) {
            sb.append("User slang: ");
            for (int i = 0; i < Math.min(toks.length(), 10); i++) {
                sb.append(toks.optString(i)).append(", ");
            }
        }
        return sb.toString().trim();
    }

    public synchronized JSONObject exportAll() {
        JSONObject out = new JSONObject();
        try {
            out.put("facts", listFacts());
            out.put("notes", listNotes());
            out.put("todos", listTodos());
            out.put("style", getStyleSnapshot());
        } catch (JSONException ignored) {}
        return out;
    }

    public synchronized void mergeSyncPayload(JSONObject merged) {
        if (merged == null) return;
        java.util.Set<String> existingNotes = new HashSet<>();
        JSONArray curNotes = listNotes();
        for (int i = 0; i < curNotes.length(); i++) {
            JSONObject n = curNotes.optJSONObject(i);
            if (n != null) existingNotes.add(n.optString("text").trim().toLowerCase(Locale.ROOT));
        }
        JSONArray inNotes = merged.optJSONArray("notes");
        if (inNotes != null) {
            for (int i = 0; i < inNotes.length(); i++) {
                JSONObject n = inNotes.optJSONObject(i);
                if (n == null) continue;
                String txt = n.optString("text").trim();
                if (!txt.isEmpty() && !existingNotes.contains(txt.toLowerCase(Locale.ROOT))) {
                    addNote(txt);
                    existingNotes.add(txt.toLowerCase(Locale.ROOT));
                }
            }
        }

        java.util.Map<String, JSONObject> existingTodos = new java.util.HashMap<>();
        JSONArray curTodos = listTodos();
        for (int i = 0; i < curTodos.length(); i++) {
            JSONObject t = curTodos.optJSONObject(i);
            if (t != null) existingTodos.put(t.optString("text").trim().toLowerCase(Locale.ROOT), t);
        }
        JSONArray inTodos = merged.optJSONArray("todos");
        if (inTodos != null) {
            for (int i = 0; i < inTodos.length(); i++) {
                JSONObject t = inTodos.optJSONObject(i);
                if (t == null) continue;
                String txt = t.optString("text").trim();
                if (txt.isEmpty()) continue;
                String key = txt.toLowerCase(Locale.ROOT);
                boolean done = t.optBoolean("done", false);
                if (!existingTodos.containsKey(key)) {
                    addTodo(txt);
                    if (done) {
                        JSONArray after = listTodos();
                        for (int j = 0; j < after.length(); j++) {
                            JSONObject a = after.optJSONObject(j);
                            if (a != null && a.optString("text").trim().equalsIgnoreCase(txt)) {
                                toggleTodo(a.optInt("id"));
                                break;
                            }
                        }
                    }
                } else if (done && !existingTodos.get(key).optBoolean("done", false)) {
                    toggleTodo(existingTodos.get(key).optInt("id"));
                }
            }
        }

        JSONArray inFacts = merged.optJSONArray("facts");
        if (inFacts != null) {
            for (int i = 0; i < inFacts.length(); i++) {
                JSONObject f = inFacts.optJSONObject(i);
                if (f != null) addFact(f.optString("key"), f.optString("value"));
            }
        }
    }

    public synchronized void wipeAll() {
        SQLiteDatabase db = getWritableDatabase();
        db.delete("style_tokens", null, null);
        db.delete("facts", null, null);
        db.delete("turns", null, null);
        db.delete("notes", null, null);
        db.delete("todos", null, null);
    }
}
