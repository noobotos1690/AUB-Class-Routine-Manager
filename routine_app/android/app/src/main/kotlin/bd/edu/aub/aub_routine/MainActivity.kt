package bd.edu.aub.aub_routine

import android.content.Intent
import android.net.Uri
import android.print.PrintAttributes
import android.print.PrintManager
import android.provider.OpenableColumns
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.credentials.ClearCredentialStateRequest
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.NoCredentialException
import com.google.android.gms.auth.api.identity.Identity
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.EventChannel
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import java.io.File
import kotlin.concurrent.thread
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException
import kotlinx.coroutines.CancellableContinuation
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withContext

/**
 * Two channels: data files through the Storage Access Framework (export/import and PBKDF2),
 * and the Google Drive backup (sign-in, authorization, backup, restore, schedule).
 */
class MainActivity : FlutterActivity() {
    private var pending: MethodChannel.Result? = null
    private var authorization: CancellableContinuation<String>? = null
    private var progressSink: EventChannel.EventSink? = null

    // The print dialog keeps reading pages from this WebView after print() returns.
    private var printView: WebView? = null
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main)

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        val messenger = flutterEngine.dartExecutor.binaryMessenger
        MethodChannel(messenger, "bd.edu.aub.aub_routine/files").setMethodCallHandler(::files)
        MethodChannel(messenger, "bd.edu.aub.aub_routine/backup").setMethodCallHandler(::backup)
        EventChannel(messenger, "bd.edu.aub.aub_routine/backup_progress").setStreamHandler(
            object : EventChannel.StreamHandler {
                override fun onListen(arguments: Any?, events: EventChannel.EventSink) {
                    progressSink = events
                }

                override fun onCancel(arguments: Any?) {
                    progressSink = null
                }
            },
        )
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    private fun files(call: MethodCall, result: MethodChannel.Result) {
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
                Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*"),
                result,
            )
            // Providers such as Drive may fetch over the network, so file I/O stays off the UI thread.
            "read" -> io(result) { contentResolver.openInputStream(uri!!)!!.use { it.readBytes() } }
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
            "printHtml" -> {
                val name = call.argument<String>("name")!!
                val view = WebView(this).also { printView = it }
                view.webViewClient = object : WebViewClient() {
                    override fun onPageFinished(page: WebView, url: String?) {
                        page.webViewClient = WebViewClient() // print once
                        (getSystemService(PRINT_SERVICE) as PrintManager).print(
                            name,
                            page.createPrintDocumentAdapter(name),
                            PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build(),
                        )
                    }
                }
                view.loadDataWithBaseURL(null, call.argument<String>("html")!!, "text/html", "UTF-8", null)
                result.success(null)
            }
            else -> result.notImplemented()
        }
    }

    private fun backup(call: MethodCall, result: MethodChannel.Result) {
        val token: suspend () -> String = ::interactiveToken
        val progress = { phase: String, done: Long, total: Long ->
            runOnUiThread { progressSink?.success(mapOf("phase" to phase, "done" to done, "total" to total)) }
        }
        when (call.method) {
            "status" -> result.success(BackupEngine.status(this) + ("configured" to webClientId().isNotEmpty()))
            "signIn" -> launch(result) {
                try {
                    signIn()
                } catch (e: BackupEngine.BackupException) {
                    // Keep real failures on the backup card, not only in a snackbar.
                    if (e.code != "cancelled") BackupEngine.recordError(this, e.message)
                    throw e
                }
            }
            "signOut" -> launch(result) {
                runCatching { CredentialManager.create(this).clearCredentialState(ClearCredentialStateRequest()) }
                BackupEngine.signOut(this)
                null
            }
            "find" -> launch(result) {
                requireSignedIn()
                BackupEngine.find(this, token)?.let {
                    mapOf("modifiedTime" to it.modifiedTime, "size" to it.size)
                }
            }
            "backupNow" -> launch(result) {
                requireSignedIn()
                BackupEngine.backup(this, token, progress)
            }
            "download" -> launch(result) {
                requireSignedIn()
                BackupEngine.download(this, token, progress)
                true
            }
            "restore" -> launch(result) {
                val file = File(cacheDir, "restore.aubbackup")
                if (!file.exists()) throw BackupEngine.BackupException("no-backup", "Download the backup first.")
                val ok = withContext(Dispatchers.IO) {
                    BackupEngine.unlockAndReplace(
                        this@MainActivity,
                        file,
                        call.argument<String>("username").orEmpty(),
                        call.argument<String>("password").orEmpty(),
                    )
                }
                if (ok) restart()
                ok
            }
            "schedule" -> {
                BackupEngine.schedule(
                    this,
                    call.argument<String>("frequency") ?: "off",
                    call.argument<Boolean>("wifiOnly") ?: true,
                )
                result.success(null)
            }
            else -> result.notImplemented()
        }
    }

    private fun launch(result: MethodChannel.Result, work: suspend () -> Any?) {
        scope.launch {
            try {
                result.success(work())
            } catch (e: BackupEngine.BackupException) {
                result.error(e.code, e.message, null)
            } catch (e: Exception) {
                result.error("drive", e.message ?: e.javaClass.simpleName, null)
            }
        }
    }

    private fun webClientId(): String = getString(R.string.google_web_client_id).trim()

    private fun requireSignedIn() {
        if (BackupEngine.prefs(this).getString("email", null) == null) {
            throw BackupEngine.BackupException("sign-in", "Sign in with Google first.")
        }
    }

    /** Credential Manager sign-in, then Drive authorization. Returns the email. */
    private suspend fun signIn(): String {
        val clientId = webClientId()
        if (clientId.isEmpty()) {
            throw BackupEngine.BackupException(
                "sign-in",
                "Google sign-in is not set up in this build yet. See the README section on Google Drive backup.",
            )
        }
        val request = GetCredentialRequest.Builder()
            .addCredentialOption(GetSignInWithGoogleOption.Builder(clientId).build())
            .build()
        val email = try {
            val credential = CredentialManager.create(this).getCredential(this, request).credential
            if (credential !is CustomCredential ||
                credential.type != GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL
            ) {
                throw BackupEngine.BackupException("sign-in", "Google sign-in returned an unexpected credential.")
            }
            GoogleIdTokenCredential.createFrom(credential.data).id
        } catch (_: GetCredentialCancellationException) {
            // Google also reports an unregistered app (wrong package name or SHA-1) as a cancel.
            throw BackupEngine.BackupException(
                "cancelled",
                "Google sign-in was cancelled. If you did not cancel it, this build is not registered " +
                    "in Google Cloud yet (package name and SHA-1); see the README.",
            )
        } catch (_: NoCredentialException) {
            throw BackupEngine.BackupException("sign-in", "No Google account on this phone. Add one in Settings > Accounts.")
        } catch (e: GetCredentialException) {
            throw BackupEngine.BackupException("sign-in", "Google sign-in failed: ${e.message ?: e.type}")
        }
        interactiveToken()
        BackupEngine.prefs(this).edit().putString("email", email).remove("last_error").apply()
        return email
    }

    /** Drive token; shows Google's consent screen when the scope has not been granted yet. */
    private suspend fun interactiveToken(): String = withContext(Dispatchers.Main) {
        val result = Identity.getAuthorizationClient(this@MainActivity)
            .authorize(BackupEngine.authorizationRequest()).await()
        if (!result.hasResolution()) {
            return@withContext result.accessToken
                ?: throw BackupEngine.BackupException("sign-in", "Google Drive access was not granted.")
        }
        suspendCancellableCoroutine { continuation ->
            authorization = continuation
            startIntentSenderForResult(result.pendingIntent!!.intentSender, AUTH_REQUEST, null, 0, 0, 0)
        }
    }

    /** Relaunches the app so it opens the restored database from scratch. */
    private fun restart() {
        val launch = packageManager.getLaunchIntentForPackage(packageName)!!
        startActivity(Intent.makeRestartActivityTask(launch.component))
        Runtime.getRuntime().exit(0)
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
        if (requestCode == AUTH_REQUEST) {
            val continuation = authorization ?: return
            authorization = null
            try {
                val token = Identity.getAuthorizationClient(this).getAuthorizationResultFromIntent(data).accessToken
                    ?: throw IllegalStateException("no token")
                continuation.resume(token)
            } catch (_: Exception) {
                continuation.resumeWithException(
                    BackupEngine.BackupException("sign-in", "Google Drive access was not granted."),
                )
            }
            return
        }
        if (requestCode != PICK_REQUEST) return
        val uri = if (resultCode == RESULT_OK) data?.data else null
        if (uri != null) {
            // Keep access across restarts so the file can be read again without picking it.
            val both = Intent.FLAG_GRANT_READ_URI_PERMISSION or Intent.FLAG_GRANT_WRITE_URI_PERMISSION
            runCatching { contentResolver.takePersistableUriPermission(uri, both) }
                .recoverCatching {
                    contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
                }
        }
        pending?.success(uri?.toString())
        pending = null
    }

    private companion object {
        const val PICK_REQUEST = 7301
        const val AUTH_REQUEST = 7302
    }
}
