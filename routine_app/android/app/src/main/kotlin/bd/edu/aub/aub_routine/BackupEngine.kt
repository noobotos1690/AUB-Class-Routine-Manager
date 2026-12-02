package bd.edu.aub.aub_routine

import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteException
import android.database.sqlite.SQLiteFullException
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.util.Base64
import androidx.work.BackoffPolicy
import androidx.work.Constraints
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.NetworkType
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import com.google.android.gms.auth.api.identity.AuthorizationRequest
import com.google.android.gms.auth.api.identity.ClearTokenRequest
import com.google.android.gms.auth.api.identity.Identity
import com.google.android.gms.common.api.ApiException
import com.google.android.gms.common.api.Scope
import com.google.android.gms.tasks.Task
import java.io.File
import java.net.ConnectException
import java.net.HttpURLConnection
import java.net.SocketTimeoutException
import java.net.URL
import java.net.URLEncoder
import java.net.UnknownHostException
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.concurrent.TimeUnit
import javax.crypto.AEADBadTagException
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.GCMParameterSpec
import javax.crypto.spec.SecretKeySpec
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject

/**
 * WhatsApp-style backup: one encrypted copy of the SQLite database, stored as backup.db in
 * the hidden appDataFolder of the signed-in user's Google Drive (Drive REST API v3).
 *
 * The file is the database sealed with AES-256-GCM under the app's data key; the data key is
 * wrapped once per active account with a key derived from that account's PBKDF2 password
 * digest, so restoring needs a username and password from the backup.
 */
object BackupEngine {
    const val DB_NAME = "aub_routine.db"
    private const val DRIVE_FILE = "backup.db"
    private const val SCOPE = "https://www.googleapis.com/auth/drive.appdata"
    private const val FORMAT = "aub-routine-backup"
    private const val API = "https://www.googleapis.com/drive/v3"
    private const val UPLOAD = "https://www.googleapis.com/upload/drive/v3"
    private const val PERIODIC_WORK = "aub-drive-backup"
    private const val PREFS = "drive_backup"

    /** [code] is one of: no-network, sign-in, cancelled, drive-full, phone-full, no-backup, damaged, no-data, drive. */
    class BackupException(val code: String, message: String) : Exception(message)

    private class Unauthorized : Exception()

    data class Remote(val id: String, val modifiedTime: String, val size: Long)

    fun prefs(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

    fun status(context: Context): Map<String, Any?> {
        val p = prefs(context)
        return mapOf(
            "email" to p.getString("email", null),
            "frequency" to p.getString("frequency", "off"),
            "wifiOnly" to p.getBoolean("wifi_only", true),
            "lastBackupAt" to p.getLong("last_backup_at", 0L),
            "lastBackupSize" to p.getLong("last_backup_size", 0L),
            "lastError" to p.getString("last_error", null),
        )
    }

    fun recordError(context: Context, message: String?) =
        prefs(context).edit().putString("last_error", message).apply()

    // -- authorization ----------------------------------------------------------------------

    fun authorizationRequest(): AuthorizationRequest =
        AuthorizationRequest.builder().setRequestedScopes(listOf(Scope(SCOPE))).build()

    /** Token without any UI, for the background worker. Fails if the user must consent again. */
    suspend fun silentToken(context: Context): String {
        val result = Identity.getAuthorizationClient(context).authorize(authorizationRequest()).await()
        if (result.hasResolution() || result.accessToken == null) {
            throw BackupException("sign-in", "Google sign-in expired. Open the app and sign in again.")
        }
        return result.accessToken!!
    }

    /** Runs [call] with a token; on 401 clears the cached token and tries once more. */
    private suspend fun <T> withToken(context: Context, token: suspend () -> String, call: (String) -> T): T {
        val first = token()
        return try {
            call(first)
        } catch (_: Unauthorized) {
            runCatching {
                Identity.getAuthorizationClient(context)
                    .clearToken(ClearTokenRequest.builder().setToken(first).build()).await()
            }
            try {
                call(token())
            } catch (_: Unauthorized) {
                throw BackupException("sign-in", "Google sign-in expired. Sign in again.")
            }
        }
    }

    // -- backup -----------------------------------------------------------------------------

    /** Checkpoints and snapshots the database, seals it and uploads it, keeping one copy. */
    suspend fun backup(
        context: Context,
        token: suspend () -> String,
        progress: (String, Long, Long) -> Unit,
    ): Map<String, Long> = guarded(context) {
        requireNetwork(context)
        progress("preparing", 0, 0)
        val sealed = sealDatabase(context)
        withToken(context, token) { auth ->
            val existing = list(auth)
            val session = startUpload(auth, existing.firstOrNull()?.id, sealed.size.toLong())
            send("PUT", session, auth, sealed, "application/octet-stream") { done, total ->
                progress("uploading", done, total)
            }.disconnect()
            existing.drop(1).forEach { send("DELETE", "$API/files/${it.id}", auth).disconnect() }
        }
        val now = System.currentTimeMillis()
        prefs(context).edit()
            .putLong("last_backup_at", now)
            .putLong("last_backup_size", sealed.size.toLong())
            .remove("last_error")
            .apply()
        mapOf("at" to now, "size" to sealed.size.toLong())
    }

    /** The newest backup in appDataFolder, or null. */
    suspend fun find(context: Context, token: suspend () -> String): Remote? = guarded(context) {
        requireNetwork(context)
        withToken(context, token) { list(it).firstOrNull() }
    }

    /** Downloads the newest backup to the cache; [unlockAndReplace] then installs it. */
    suspend fun download(
        context: Context,
        token: suspend () -> String,
        progress: (String, Long, Long) -> Unit,
    ): File = guarded(context) {
        requireNetwork(context)
        withToken(context, token) { auth ->
            val remote = list(auth).firstOrNull()
                ?: throw BackupException("no-backup", "There is no backup in this Google account.")
            requireSpace(context.cacheDir, remote.size * 2)
            val target = File(context.cacheDir, "restore.aubbackup")
            val conn = send("GET", "$API/files/${remote.id}?alt=media", auth)
            conn.inputStream.use { input ->
                target.outputStream().use { output ->
                    val buffer = ByteArray(64 * 1024)
                    var done = 0L
                    while (true) {
                        val n = input.read(buffer)
                        if (n < 0) break
                        output.write(buffer, 0, n)
                        done += n
                        progress("downloading", done, remote.size)
                    }
                }
            }
            conn.disconnect()
            target
        }
    }

    /**
     * Opens a downloaded backup with an account's credentials and replaces the database file
     * (and its -wal/-shm). Returns false if the username or password is wrong. The caller must
     * have closed every connection to the database and restarts the app afterwards.
     */
    fun unlockAndReplace(context: Context, file: File, username: String, password: String): Boolean {
        val json = try {
            JSONObject(file.readText())
        } catch (_: Exception) {
            throw BackupException("damaged", "The backup file is damaged.")
        }
        if (json.optString("format") != FORMAT || json.optInt("version") != 1) {
            throw BackupException("damaged", "This backup needs a newer version of the app.")
        }
        val slot = json.getJSONObject("keys").optJSONObject(keyId(username)) ?: return false
        val iterations = slot.getInt("i")
        if (iterations !in 10_000..5_000_000) throw BackupException("damaged", "The backup file is damaged.")
        val digest = pbkdf2Sha256(
            password.toByteArray(Charsets.UTF_8),
            Base64.decode(slot.getString("s"), Base64.DEFAULT),
            iterations,
        )
        val dataKey = try {
            gcmOpen(wrapKey(digest), slot.getString("k"))
        } catch (_: AEADBadTagException) {
            return false
        }
        replaceDatabase(context, gcmOpen(dataKey, json.getString("db")))
        file.delete()
        return true
    }

    private fun replaceDatabase(context: Context, bytes: ByteArray) {
        val db = context.getDatabasePath(DB_NAME)
        db.parentFile?.mkdirs()
        val incoming = File(db.parentFile, "$DB_NAME.restore")
        requireSpace(db.parentFile!!, bytes.size * 2L)
        incoming.writeBytes(bytes)
        val ok = runCatching {
            SQLiteDatabase.openDatabase(incoming.path, null, SQLiteDatabase.OPEN_READWRITE).use { check ->
                quickCheck(check) && check.rawQuery(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'users'", null,
                ).use { it.moveToFirst() }
            }
        }.getOrDefault(false)
        if (!ok) {
            deleteWithSidecars(incoming)
            throw BackupException("damaged", "The backup does not contain a valid database.")
        }
        for (suffix in listOf("-wal", "-shm", "-journal")) File(incoming.path + suffix).delete()
        deleteWithSidecars(db)
        if (!incoming.renameTo(db)) {
            incoming.copyTo(db, overwrite = true)
            incoming.delete()
        }
    }

    private fun sealDatabase(context: Context): ByteArray {
        val db = context.getDatabasePath(DB_NAME)
        if (!db.exists()) throw BackupException("no-data", "There is nothing to back up yet.")
        requireSpace(context.cacheDir, db.length() * 3)
        // Fold the write-ahead log into the main file, then close before copying it.
        SQLiteDatabase.openDatabase(db.path, null, SQLiteDatabase.OPEN_READWRITE).use { live ->
            live.rawQuery("PRAGMA wal_checkpoint(FULL)", null).use { it.moveToFirst() }
        }
        val copy = File(context.cacheDir, "backup-snapshot.db")
        deleteWithSidecars(copy)
        db.copyTo(copy, overwrite = true)
        try {
            var dataKey: String? = null
            val users = mutableListOf<Pair<String, String>>()
            SQLiteDatabase.openDatabase(copy.path, null, SQLiteDatabase.OPEN_READWRITE).use { snap ->
                // A write that slipped in during the copy shows up here; the next run retries.
                if (!quickCheck(snap)) {
                    throw BackupException("damaged", "The data changed during the backup. Try again.")
                }
                snap.rawQuery("SELECT value FROM settings WHERE key = 'data_key'", null).use {
                    if (it.moveToFirst()) dataKey = it.getString(0)
                }
                snap.rawQuery("SELECT username, password_hash FROM users WHERE active = 1", null).use {
                    while (it.moveToNext()) users += it.getString(0) to it.getString(1)
                }
            }
            if (users.isEmpty()) throw BackupException("no-data", "Create an account before backing up.")
            val key = dataKey?.takeIf { it.isNotEmpty() }
                ?: throw BackupException("no-data", "Open the app once so it can create its backup key.")
            for (suffix in listOf("-wal", "-shm", "-journal")) File(copy.path + suffix).delete()
            return seal(copy.readBytes(), Base64.decode(key, Base64.DEFAULT), users)
        } finally {
            deleteWithSidecars(copy)
        }
    }

    private fun seal(db: ByteArray, dataKey: ByteArray, users: List<Pair<String, String>>): ByteArray {
        val slots = JSONObject()
        for ((username, hash) in users) {
            val parts = hash.split('$')
            if (parts.size != 4 || parts[0] != "pbkdf2_sha256") continue
            val digest = Base64.decode(parts[3], Base64.DEFAULT)
            slots.put(
                keyId(username),
                JSONObject().put("i", parts[1].toInt()).put("s", parts[2]).put("k", gcmSeal(wrapKey(digest), dataKey)),
            )
        }
        return JSONObject()
            .put("format", FORMAT)
            .put("version", 1)
            .put("keys", slots)
            .put("db", gcmSeal(dataKey, db))
            .toString()
            .toByteArray(Charsets.UTF_8)
    }

    // -- schedule ---------------------------------------------------------------------------

    fun schedule(context: Context, frequency: String, wifiOnly: Boolean) {
        prefs(context).edit().putString("frequency", frequency).putBoolean("wifi_only", wifiOnly).apply()
        val work = WorkManager.getInstance(context)
        if (frequency != "daily" && frequency != "weekly") {
            work.cancelUniqueWork(PERIODIC_WORK)
            return
        }
        val constraints = Constraints.Builder()
            .setRequiredNetworkType(if (wifiOnly) NetworkType.UNMETERED else NetworkType.CONNECTED)
            .setRequiresBatteryNotLow(true)
            .setRequiresStorageNotLow(true)
            .build()
        val request = PeriodicWorkRequestBuilder<BackupWorker>(
            if (frequency == "weekly") 7L else 1L,
            TimeUnit.DAYS,
        ).setConstraints(constraints)
            .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.MINUTES)
            .build()
        work.enqueueUniquePeriodicWork(PERIODIC_WORK, ExistingPeriodicWorkPolicy.UPDATE, request)
    }

    fun signOut(context: Context) {
        schedule(context, "off", prefs(context).getBoolean("wifi_only", true))
        prefs(context).edit().remove("email").remove("last_error").apply()
    }

    // -- Drive REST -------------------------------------------------------------------------

    private fun list(token: String): List<Remote> {
        val query = URLEncoder.encode("name = '$DRIVE_FILE' and trashed = false", "UTF-8")
        val conn = send(
            "GET",
            "$API/files?spaces=appDataFolder&q=$query&orderBy=modifiedTime%20desc" +
                "&fields=files(id,size,modifiedTime)",
            token,
        )
        val files = JSONObject(conn.inputStream.bufferedReader().use { it.readText() }).optJSONArray("files")
            ?: JSONArray()
        conn.disconnect()
        return (0 until files.length()).map {
            val file = files.getJSONObject(it)
            Remote(file.getString("id"), file.optString("modifiedTime"), file.optString("size", "0").toLong())
        }
    }

    /** Starts a resumable upload: a new file in appDataFolder, or new content for [fileId]. */
    private fun startUpload(token: String, fileId: String?, size: Long): String {
        val metadata = if (fileId == null) {
            JSONObject().put("name", DRIVE_FILE).put("parents", JSONArray().put("appDataFolder"))
        } else {
            JSONObject()
        }
        val conn = send(
            if (fileId == null) "POST" else "PATCH",
            if (fileId == null) "$UPLOAD/files?uploadType=resumable" else "$UPLOAD/files/$fileId?uploadType=resumable",
            token,
            metadata.toString().toByteArray(),
            "application/json; charset=UTF-8",
            mapOf("X-Upload-Content-Type" to "application/octet-stream", "X-Upload-Content-Length" to "$size"),
        )
        val location = conn.getHeaderField("Location")
        conn.disconnect()
        return location ?: throw BackupException("drive", "Google Drive did not accept the upload.")
    }

    private fun send(
        method: String,
        url: String,
        token: String,
        body: ByteArray? = null,
        contentType: String? = null,
        headers: Map<String, String> = emptyMap(),
        progress: ((Long, Long) -> Unit)? = null,
    ): HttpURLConnection {
        val conn = URL(url).openConnection() as HttpURLConnection
        // HttpURLConnection has no PATCH; Google APIs accept the override header.
        conn.requestMethod = if (method == "PATCH") "POST" else method
        if (method == "PATCH") conn.setRequestProperty("X-HTTP-Method-Override", "PATCH")
        conn.connectTimeout = 20_000
        conn.readTimeout = 60_000
        conn.setRequestProperty("Authorization", "Bearer $token")
        headers.forEach { (name, value) -> conn.setRequestProperty(name, value) }
        if (body != null) {
            conn.doOutput = true
            contentType?.let { conn.setRequestProperty("Content-Type", it) }
            conn.setFixedLengthStreamingMode(body.size)
            conn.outputStream.use { out ->
                var sent = 0
                while (sent < body.size) {
                    val n = minOf(64 * 1024, body.size - sent)
                    out.write(body, sent, n)
                    sent += n
                    progress?.invoke(sent.toLong(), body.size.toLong())
                }
            }
        }
        val code = conn.responseCode
        if (code == 401) {
            conn.disconnect()
            throw Unauthorized()
        }
        if (code !in 200..299) {
            val text = conn.errorStream?.bufferedReader()?.use { it.readText() }.orEmpty()
            conn.disconnect()
            throw driveError(code, text)
        }
        return conn
    }

    private fun driveError(code: Int, body: String): BackupException {
        val error = runCatching { JSONObject(body).getJSONObject("error") }.getOrNull()
        val reason = error?.optJSONArray("errors")?.optJSONObject(0)?.optString("reason").orEmpty()
        return when {
            reason == "storageQuotaExceeded" ->
                BackupException("drive-full", "Your Google Drive storage is full. Free up space and try again.")
            reason == "insufficientPermissions" || reason == "insufficientScopes" || code == 403 && reason.isEmpty() ->
                BackupException("sign-in", "Google Drive access was not granted. Sign in again.")
            else -> BackupException("drive", "Google Drive error $code: ${error?.optString("message") ?: body.take(120)}")
        }
    }

    // -- helpers ----------------------------------------------------------------------------

    /** Maps I/O failures to the user-facing errors and records the outcome. */
    private suspend fun <T> guarded(context: Context, work: suspend () -> T): T = withContext(Dispatchers.IO) {
        try {
            work()
        } catch (e: BackupException) {
            recordError(context, e.message)
            throw e
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            val text = e.message.orEmpty()
            val mapped = when {
                e is UnknownHostException || e is ConnectException || e is SocketTimeoutException ->
                    BackupException("no-network", "No internet connection. Connect and try again.")
                text.contains("ENOSPC") || text.contains("No space left") || e is SQLiteFullException ->
                    BackupException("phone-full", "Not enough free space on this phone.")
                e is ApiException ->
                    BackupException("sign-in", "Google authorization failed (code ${e.statusCode}). Check the Google Cloud setup in the README.")
                e is SQLiteException ->
                    BackupException("damaged", "The database could not be read: $text")
                else -> BackupException("drive", "Backup failed: ${text.ifEmpty { e.javaClass.simpleName }}")
            }
            recordError(context, mapped.message)
            throw mapped
        }
    }

    private fun requireNetwork(context: Context) {
        val manager = context.getSystemService(ConnectivityManager::class.java)
        val caps = manager.getNetworkCapabilities(manager.activeNetwork)
        if (caps == null || !caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)) {
            throw BackupException("no-network", "No internet connection. Connect and try again.")
        }
    }

    private fun requireSpace(dir: File, bytes: Long) {
        if (dir.usableSpace < bytes + 1_000_000) {
            throw BackupException("phone-full", "Not enough free space on this phone.")
        }
    }

    private fun quickCheck(db: SQLiteDatabase): Boolean =
        db.rawQuery("PRAGMA quick_check", null).use { it.moveToFirst() && it.getString(0) == "ok" }

    private fun deleteWithSidecars(file: File) {
        for (suffix in listOf("", "-wal", "-shm", "-journal")) File(file.path + suffix).delete()
    }

    private fun keyId(username: String): String = MessageDigest.getInstance("SHA-256")
        .digest(username.trim().lowercase().toByteArray(Charsets.UTF_8))
        .joinToString("") { "%02x".format(it) }
        .substring(0, 24)

    private fun wrapKey(digest: ByteArray): ByteArray =
        MessageDigest.getInstance("SHA-256").digest("aub-routine-wrap".toByteArray() + digest)

    private fun gcmSeal(key: ByteArray, plain: ByteArray): String {
        val nonce = ByteArray(12).also { SecureRandom().nextBytes(it) }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE, SecretKeySpec(key, "AES"), GCMParameterSpec(128, nonce))
        return Base64.encodeToString(nonce + cipher.doFinal(plain), Base64.NO_WRAP)
    }

    private fun gcmOpen(key: ByteArray, sealed: String): ByteArray {
        val bytes = Base64.decode(sealed, Base64.DEFAULT)
        if (bytes.size < 28) throw BackupException("damaged", "The backup file is damaged.")
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, SecretKeySpec(key, "AES"), GCMParameterSpec(128, bytes, 0, 12))
        return cipher.doFinal(bytes, 12, bytes.size - 12)
    }
}

/**
 * PBKDF2-HMAC-SHA256, first 32-byte block (all the app uses). Same output as the Dart
 * version in lib/data/auth.dart, but the platform HMAC is about 25x faster.
 */
fun pbkdf2Sha256(password: ByteArray, salt: ByteArray, iterations: Int): ByteArray {
    val mac = Mac.getInstance("HmacSHA256")
    mac.init(SecretKeySpec(password, "HmacSHA256"))
    mac.update(salt)
    var block = mac.doFinal(byteArrayOf(0, 0, 0, 1))
    val out = block.copyOf()
    repeat(iterations - 1) {
        block = mac.doFinal(block)
        for (i in out.indices) out[i] = (out[i].toInt() xor block[i].toInt()).toByte()
    }
    return out
}

suspend fun <T> Task<T>.await(): T = suspendCancellableCoroutine { continuation ->
    addOnSuccessListener { continuation.resume(it) }
    addOnFailureListener { continuation.resumeWithException(it) }
    addOnCanceledListener { continuation.cancel() }
}
