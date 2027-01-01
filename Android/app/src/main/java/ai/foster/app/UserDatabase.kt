package ai.foster.app

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteConstraintException
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import at.favre.lib.crypto.bcrypt.BCrypt
import org.json.JSONArray
import org.json.JSONObject

class UserDatabase(context: Context) : SQLiteOpenHelper(context, "users.db", null, 1) {

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                image_predictions INTEGER DEFAULT 0,
                video_predictions INTEGER DEFAULT 0,
                total_predictions INTEGER DEFAULT 0
            )
            """.trimIndent()
        )
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        onCreate(db)
    }

    @Synchronized
    fun signup(username: String, password: String): Pair<Int, JSONObject> {
        val hash = BCrypt.withDefaults().hashToString(12, password.toCharArray())
        return try {
            val values = ContentValues().apply {
                put("username", username)
                put("password_hash", hash)
            }
            writableDatabase.insertOrThrow("users", null, values)
            200 to JSONObject()
                .put("success", true)
                .put("message", "User registered successfully.")
        } catch (_: SQLiteConstraintException) {
            409 to JSONObject()
                .put("success", false)
                .put("message", "Username already exists.")
        } catch (e: Exception) {
            500 to JSONObject()
                .put("success", false)
                .put("message", "Database error: ${e.message}")
        }
    }

    @Synchronized
    fun login(username: String, password: String): Pair<Int, JSONObject> {
        readableDatabase.rawQuery(
            "SELECT password_hash FROM users WHERE username = ?",
            arrayOf(username)
        ).use { cursor ->
            if (!cursor.moveToFirst()) {
                return 404 to JSONObject()
                    .put("success", false)
                    .put("message", "Username not found.")
            }
            val storedHash = cursor.getString(0)
            val result = BCrypt.verifyer().verify(password.toCharArray(), storedHash)
            return if (result.verified) {
                200 to JSONObject()
                    .put("success", true)
                    .put("message", "Login successful.")
                    .put("username", username)
            } else {
                401 to JSONObject()
                    .put("success", false)
                    .put("message", "Incorrect password.")
            }
        }
    }

    @Synchronized
    fun userCount(): Pair<Int, JSONObject> {
        return try {
            readableDatabase.rawQuery("SELECT COUNT(*) FROM users", null).use { cursor ->
                val count = if (cursor.moveToFirst()) cursor.getInt(0) else 0
                200 to JSONObject()
                    .put("success", true)
                    .put("user_count", count)
            }
        } catch (e: Exception) {
            500 to JSONObject()
                .put("success", false)
                .put("error", e.message ?: "Database error")
        }
    }

    @Synchronized
    fun userStats(username: String): Pair<Int, JSONObject> {
        return try {
            readableDatabase.rawQuery(
                "SELECT image_predictions, video_predictions, total_predictions FROM users WHERE username = ?",
                arrayOf(username)
            ).use { cursor ->
                if (!cursor.moveToFirst()) {
                    return 404 to JSONObject()
                        .put("success", false)
                        .put("message", "User not found")
                }
                200 to JSONObject()
                    .put("success", true)
                    .put("image_predictions", if (cursor.isNull(0)) 0 else cursor.getInt(0))
                    .put("video_predictions", if (cursor.isNull(1)) 0 else cursor.getInt(1))
                    .put("total_predictions", if (cursor.isNull(2)) 0 else cursor.getInt(2))
            }
        } catch (e: Exception) {
            500 to JSONObject()
                .put("success", false)
                .put("error", e.message ?: "Database error")
        }
    }

    @Synchronized
    fun allUsers(): Pair<Int, JSONObject> {
        return try {
            val arr = JSONArray()
            readableDatabase.rawQuery(
                """
                SELECT id, username,
                       COALESCE(image_predictions, 0) AS image_predictions,
                       COALESCE(video_predictions, 0) AS video_predictions,
                       COALESCE(total_predictions, 0) AS total_predictions
                FROM users
                ORDER BY total_predictions DESC, id ASC
                """.trimIndent(),
                null
            ).use { cursor ->
                while (cursor.moveToNext()) {
                    arr.put(
                        JSONObject()
                            .put("id", cursor.getInt(0))
                            .put("username", cursor.getString(1))
                            .put("image_predictions", cursor.getInt(2))
                            .put("video_predictions", cursor.getInt(3))
                            .put("total_predictions", cursor.getInt(4))
                    )
                }
            }
            200 to JSONObject()
                .put("success", true)
                .put("users", arr)
        } catch (e: Exception) {
            500 to JSONObject()
                .put("success", false)
                .put("error", e.message ?: "Database error")
        }
    }

    @Synchronized
    fun incrementStats(username: String, statType: String) {
        if (username.isEmpty()) return
        try {
            val sql = when (statType) {
                "image" -> "UPDATE users SET image_predictions = COALESCE(image_predictions, 0) + 1, total_predictions = COALESCE(total_predictions, 0) + 1 WHERE username = ?"
                "video" -> "UPDATE users SET video_predictions = COALESCE(video_predictions, 0) + 1, total_predictions = COALESCE(total_predictions, 0) + 1 WHERE username = ?"
                else -> return
            }
            writableDatabase.execSQL(sql, arrayOf(username))
        } catch (_: Exception) {
        }
    }
}
