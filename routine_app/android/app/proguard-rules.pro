# WorkManager builds its Room database by reflection at app start; R8 full mode otherwise
# strips the generated constructor and the release app crashes on launch.
-keep class * extends androidx.room.RoomDatabase { <init>(); }
