package bd.edu.aub.aub_routine

import android.content.Context
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters

/** Scheduled backup. Runs without UI, so it only works while Drive access is still granted. */
class BackupWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {
    override suspend fun doWork(): Result {
        if (BackupEngine.prefs(applicationContext).getString("email", null) == null) return Result.success()
        return try {
            BackupEngine.backup(applicationContext, { BackupEngine.silentToken(applicationContext) }) { _, _, _ -> }
            Result.success()
        } catch (e: BackupEngine.BackupException) {
            // Network and copy races are worth a retry; sign-in and full storage need the user.
            if (e.code == "no-network" || e.code == "damaged") Result.retry() else Result.failure()
        }
    }
}
