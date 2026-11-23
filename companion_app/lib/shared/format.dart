String formatBytes(int bytes) {
  if (bytes < 1024) return '$bytes B';
  const units = <String>['KB', 'MB', 'GB', 'TB'];
  var value = bytes / 1024;
  var unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit++;
  }
  final digits = value >= 10 ? 0 : 1;
  return '${value.toStringAsFixed(digits)} ${units[unit]}';
}

String formatRelative(DateTime time) {
  final difference = DateTime.now().difference(time);
  if (difference.inSeconds < 60) return 'just now';
  if (difference.inMinutes < 60) return '${difference.inMinutes} min ago';
  if (difference.inHours < 24) return '${difference.inHours} h ago';
  return '${difference.inDays} d ago';
}

String shortFingerprint(String fingerprint) {
  if (fingerprint.length <= 16) return fingerprint.toUpperCase();
  return '${fingerprint.substring(0, 8).toUpperCase()}…${fingerprint.substring(fingerprint.length - 4).toUpperCase()}';
}

String previewOf(String text, {int max = 120}) {
  final single = text.replaceAll('\n', ' ⏎ ').trim();
  return single.length <= max ? single : '${single.substring(0, max)}…';
}
