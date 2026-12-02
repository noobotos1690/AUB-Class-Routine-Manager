package bd.edu.aub.aub_routine

import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import kotlin.concurrent.thread

/**
 * Data files go through the Storage Access Framework, so Google Drive (or any other
 * document provider) appears in the system picker. The app needs no network permission
 * and no OAuth client: the Drive app does the upload and download.
 */
class MainActivity : FlutterActivity() {
    private var pending: MethodChannel.Result? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "bd.edu.aub.aub_routine/files")
            .setMethodCallHandler { call, result ->
                val uri = call.argument<String>("uri")?.let(Uri::parse)
                when (call.method) {
                    "create" -> pick(
                        Intent(Intent.ACTION_CREATE_DOCUMENT)
                            .addCategory(Intent.CATEGORY_OPENABLE)
                            .setType("application/octet-stream")
                            .putExtra(Intent.EXTRA_TITLE, call.argument<String>("name")),
                        result,
                    )
                    "open" -> pick(
                        Intent(Intent.ACTION_OPEN_DOCUMENT)
                            .addCategory(Intent.CATEGORY_OPENABLE)
                            .setType("*/*"),
                        result,
                    )
                    // Drive may fetch over the network, so file I/O stays off the UI thread.
                    "read" -> io(result) {
                        contentResolver.openInputStream(uri!!)!!.use { it.readBytes() }
                    }
                    "write" -> io(result) {
                        val bytes = call.argument<ByteArray>("bytes")!!
                        contentResolver.openOutputStream(uri!!, "wt")!!.use { it.write(bytes) }
                        null
                    }
                    "name" -> io(result) {
                        contentResolver.query(uri!!, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
                            ?.use { if (it.moveToFirst()) it.getString(0) else null }
                    }
                    "pbkdf2" -> io(result) {
                        pbkdf2Sha256(
                            call.argument<ByteArray>("password")!!,
                            call.argument<ByteArray>("salt")!!,
                            call.argument<Int>("iterations")!!,
                        )
                    }
                    "release" -> io(result) {
                        runCatching {
                            contentResolver.releasePersistableUriPermission(
                                uri!!,
                                Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION,
                            )
                        }
                        null
                    }
                    else -> result.notImplemented()
                }
            }
    }

    private fun io(result: MethodChannel.Result, work: () -> Any?) {
        thread {
            try {
                val value = work()
                runOnUiThread { result.success(value) }
            } catch (error: Exception) {
                runOnUiThread { result.error("io", error.message ?: error.javaClass.simpleName, null) }
            }
        }
    }

    private fun pick(intent: Intent, result: MethodChannel.Result) {
        pending?.success(null)
        pending = result
        startActivityForResult(intent, PICK_REQUEST)
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode != PICK_REQUEST) return
        val uri = if (resultCode == RESULT_OK) data?.data else null
        if (uri != null) {
            // Keep access across restarts so sync works without picking the file again.
            val both = Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            runCatching { contentResolver.takePersistableUriPermission(uri, both) }
                .recoverCatching {
                    contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
        }
        pending?.success(uri?.toString())
        pending = null
    }

    /**
     * PBKDF2-HMAC-SHA256, first 32-byte block (all the app uses). Same output as the
     * Dart version in lib/data/auth.dart, but the platform HMAC is about 25x faster.
     * The password arrives as UTF-8 bytes, so there is no char encoding ambiguity.
     */
    private fun pbkdf2Sha256(password: ByteArray, salt: ByteArray, iterations: Int): ByteArray {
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

    private companion object {
        const val PICK_REQUEST = 7301
    }
}
