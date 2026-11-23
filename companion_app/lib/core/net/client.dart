import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';

import 'package:crypto/crypto.dart';

import 'protocol.dart';

enum ConnectionPhase { idle, connecting, connected, error }

class PairResult {
  PairResult({
    required this.clientId,
    required this.token,
    required this.desktopName,
    required this.fingerprint,
  });

  final String clientId;
  final String token;
  final String desktopName;
  final String fingerprint;
}

/// One TLS session with the desktop agent.
///
/// The client never accepts a certificate other than the pinned one: the callback compares
/// SHA-256 of the DER certificate against the value recorded at pairing time.
class CompanionClient {
  CompanionClient({
    required this.incomingDirectory,
    required this.fingerprint,
    required this.onPhase,
    required this.onEvent,
  });

  final Directory incomingDirectory;
  String fingerprint;
  String? seenFingerprint;
  final void Function(ConnectionPhase phase, String? detail) onPhase;
  final void Function(Map<String, dynamic> event) onEvent;

  SecureSocket? _socket;
  StreamIterator<Uint8List>? _iterator;
  final FrameParser _parser = FrameParser();
  final Map<String, Completer<bool>> _acks = <String, Completer<bool>>{};
  final Map<String, Completer<bool>> _accepts = <String, Completer<bool>>{};
  final Map<String, _Inbound> _inbound = <String, _Inbound>{};
  Completer<Map<String, dynamic>>? _handshake;
  final Set<String> _cancelled = <String>{};
  Timer? _heartbeat;
  int _nextId = 0;
  bool _closed = false;

  ConnectionPhase get phaseValue => _phase;
  ConnectionPhase _phase = ConnectionPhase.idle;

  Future<PairResult> pair({
    required String host,
    required int port,
    required String code,
    required String deviceName,
  }) async {
    final socket = await _open(host, port);
    _startReading(socket);
    final reply = await _handshakeRequest(<String, Object?>{
      'type': 'pair.request',
      'code': code,
      'device_name': deviceName,
      'platform': 'android',
    });

    if (reply['type'] == 'pair.rejected') {
      await disconnect();
      throw ProtocolError(reply['reason']?.toString() ?? 'Pairing was refused');
    }
    if (reply['type'] != 'pair.ok') {
      await disconnect();
      throw ProtocolError('Unexpected reply: ${reply['type']}');
    }

    final desktop = Map<String, dynamic>.from(reply['desktop'] as Map? ?? const {});
    _setPhase(ConnectionPhase.connected, null);
    _startHeartbeat();
    return PairResult(
      clientId: reply['client_id']?.toString() ?? '',
      token: reply['token']?.toString() ?? '',
      desktopName: desktop['name']?.toString() ?? 'Windows PC',
      fingerprint: desktop['fingerprint']?.toString() ?? fingerprint,
    );
  }

  Future<void> connect({
    required String host,
    required int port,
    required String token,
  }) async {
    final socket = await _open(host, port);
    _startReading(socket);
    final reply = await _handshakeRequest(<String, Object?>{
      'type': 'hello',
      'token': token,
      'protocol': protocolVersion,
    });

    if (reply['type'] != 'hello.ok') {
      await disconnect();
      throw ProtocolError(
        reply['message']?.toString() ?? 'The desktop rejected this device',
      );
    }
    _setPhase(ConnectionPhase.connected, null);
    _startHeartbeat();
  }

  Future<SecureSocket> _open(String host, int port) async {
    _setPhase(ConnectionPhase.connecting, null);
    try {
      final socket = await SecureSocket.connect(
        host,
        port,
        timeout: const Duration(seconds: 8),
        onBadCertificate: (certificate) {
          final observed = sha256Hex(certificate.der);
          seenFingerprint = observed;
          if (fingerprint.isEmpty) return true;
          return observed == fingerprint.toLowerCase();
        },
      );
      _socket = socket;
      _closed = false;
      return socket;
    } on HandshakeException {
      _setPhase(ConnectionPhase.error,
          'The desktop certificate does not match the one saved at pairing.');
      rethrow;
    } on SocketException {
      _setPhase(ConnectionPhase.error,
          'Could not reach $host:$port. Check Wi-Fi and the desktop agent.');
      rethrow;
    } on TimeoutException {
      _setPhase(ConnectionPhase.error, 'The desktop did not answer in time.');
      rethrow;
    }
  }

  void _startReading(SecureSocket socket) {
    _iterator = StreamIterator<Uint8List>(socket);
    unawaited(_readLoop());
  }

  Future<void> _readLoop() async {
    try {
      final iterator = _iterator;
      if (iterator == null) return;
      while (!_closed && await iterator.moveNext()) {
        _parser.add(iterator.current);
        Frame? frame = _parser.next();
        while (frame != null) {
          await _handleFrame(frame);
          frame = _parser.next();
        }
      }
      if (!_closed) {
        _setPhase(ConnectionPhase.error, 'The desktop closed the connection.');
      }
    } catch (error) {
      if (!_closed) {
        _setPhase(ConnectionPhase.error, _describe(error));
      }
    } finally {
      _failPending('Connection closed');
    }
  }

  String _describe(Object error) {
    if (error is ProtocolError) return error.message;
    if (error is SocketException) return 'Connection lost.';
    return 'Connection error: $error';
  }

  Future<void> _handleFrame(Frame frame) async {
    if (frame.kind == frameBinary) {
      await _handleChunk(parseChunk(frame.body));
      return;
    }
    final decoded = jsonDecode(utf8.decode(frame.body));
    if (decoded is! Map) throw ProtocolError('Malformed message');
    final message = Map<String, dynamic>.from(decoded);
    final type = message['type'];

    switch (type) {
      case 'pair.ok':
      case 'pair.rejected':
      case 'hello.ok':
        _completeHandshake(message);
      case 'ack':
        _acks.remove(message['id']?.toString())?.complete(message['ok'] == true);
      case 'error':
        final id = message['id']?.toString();
        final waiter = id == null ? null : _acks.remove(id);
        if (waiter != null) {
          waiter.complete(false);
        } else if (_handshake != null && !(_handshake?.isCompleted ?? true)) {
          _completeHandshake(message);
        } else {
          onEvent(message);
        }
      case 'clip.set':
      case 'url.set':
      case 'file.saved':
      case 'file.failed':
      case 'notif.reply.request':
        onEvent(message);
      case 'file.accept':
        _accepts
            .remove(message['transfer_id']?.toString())
            ?.complete(true);
      case 'pong':
        break;
      case 'file.offer':
        await _beginInbound(message);
      default:
        onEvent(message);
    }
  }

  void _completeHandshake(Map<String, dynamic> message) {
    final completer = _handshake;
    if (completer != null && !completer.isCompleted) {
      completer.complete(message);
    }
  }

  Future<Map<String, dynamic>> _handshakeRequest(Map<String, Object?> message) {
    final completer = Completer<Map<String, dynamic>>();
    _handshake = completer;
    _sendJson(message);
    return completer.future.timeout(
      requestTimeout,
      onTimeout: () {
        _handshake = null;
        throw ProtocolError('The desktop did not answer in time');
      },
    );
  }

  // -- sending -----------------------------------------------------------

  void _sendJson(Map<String, Object?> message) {
    final socket = _socket;
    if (socket == null || _closed) {
      throw StateError('Not connected');
    }
    socket.add(encodeJsonFrame(message));
  }

  Future<bool> _sendWithAck(Map<String, Object?> message) async {
    final id = (++_nextId).toString();
    message['id'] = id;
    final completer = Completer<bool>();
    _acks[id] = completer;
    try {
      _sendJson(message);
      return await completer.future.timeout(requestTimeout, onTimeout: () => false);
    } finally {
      _acks.remove(id);
    }
  }

  Future<bool> sendClipboard(String text) {
    if (text.isEmpty || text.length > maxClipboardChars) return Future.value(false);
    return _sendWithAck(<String, Object?>{
      'type': 'clip.set',
      'text': text,
      'hash': textDigest(text),
      'origin': 'android',
    });
  }

  Future<bool> sendUrl(String url) {
    if (!isValidUrl(url)) return Future.value(false);
    return _sendWithAck(<String, Object?>{'type': 'url.set', 'url': url});
  }

  void sendNotification(Map<String, Object?> payload) {
    if (_closed) return;
    try {
      _sendJson(<String, Object?>{'type': 'notif.post', ...payload});
    } on StateError {
      // Disconnected: notification state stays on the phone.
    }
  }

  void sendNotificationRemoved(String key) {
    if (_closed) return;
    try {
      _sendJson(<String, Object?>{'type': 'notif.remove', 'key': key});
    } on StateError {
      // Ignored while offline.
    }
  }

  void sendReplyResult(String requestId, bool ok, {String? reason}) {
    if (_closed) return;
    try {
      final payload = <String, Object?>{
        'type': 'notif.reply.result',
        'id': requestId,
        'ok': ok,
      };
      if (reason != null) payload['reason'] = reason;
      _sendJson(payload);
    } on StateError {
      // Ignored while offline.
    }
  }

  Future<bool> sendFile(
    File file, {
    required String transferId,
    void Function(int sent, int total)? onProgress,
  }) async {
    final total = await file.length();
    if (total > 4 * 1024 * 1024 * 1024) {
      throw ProtocolError('Files are limited to 4 GiB');
    }
    final digest = (await sha256.bind(file.openRead()).first).toString();
    _cancelled.remove(transferId);
    final accepted = Completer<bool>();
    _accepts[transferId] = accepted;

    _sendJson(<String, Object?>{
      'type': 'file.offer',
      'transfer_id': transferId,
      'name': file.uri.pathSegments.last,
      'size': total,
      'sha256': digest,
    });

    final ok = await accepted.future.timeout(
      const Duration(seconds: 30),
      onTimeout: () => false,
    );
    if (!ok) return false;

    final handle = await file.open();
    var sequence = 0;
    var sent = 0;
    try {
      while (sent < total) {
        if (_cancelled.contains(transferId)) return false;
        final chunk = await handle.read(min(chunkBytes, total - sent));
        if (chunk.isEmpty) break;
        _socket?.add(encodeChunkFrame(transferId, sequence++, chunk));
        sent += chunk.length;
        onProgress?.call(sent, total);
      }
    } finally {
      await handle.close();
    }
    if (_cancelled.remove(transferId)) return false;
    _sendJson(<String, Object?>{'type': 'file.done', 'transfer_id': transferId});
    return true;
  }

  // -- receiving files ---------------------------------------------------

  Future<void> _beginInbound(Map<String, dynamic> message) async {
    final transferId = requireString(message, 'transfer_id');
    final name = safeFileName(message['name']?.toString() ?? 'shared-file');
    final size = (message['size'] as num?)?.toInt() ?? -1;
    final digest = message['sha256']?.toString() ?? '';
    if (size < 0 || size > 4 * 1024 * 1024 * 1024) {
      _sendJson(<String, Object?>{
        'type': 'file.abort',
        'transfer_id': transferId,
      });
      return;
    }

    await incomingDirectory.create(recursive: true);
    final part = File('${incomingDirectory.path}/$transferId.part');
    final handle = await part.open(mode: FileMode.write);
    _inbound[transferId] = _Inbound(name, size, digest, part, handle);
    _sendJson(<String, Object?>{'type': 'file.accept', 'transfer_id': transferId});
  }

  Future<void> _handleChunk(Chunk chunk) async {
    final state = _inbound[chunk.transferId];
    if (state == null) return;
    if (!state.lengthMatches(state.written + chunk.data.length)) {
      await state.handle.close();
      await state.part.delete();
      _inbound.remove(chunk.transferId);
      onEvent(<String, dynamic>{
        'type': 'file.failed',
        'transfer_id': chunk.transferId,
        'reason': 'The transfer exceeded its declared size',
      });
      return;
    }
    await state.handle.writeFrom(chunk.data);
    state.written += chunk.data.length;
    onEvent(<String, dynamic>{
      'type': 'transfer.progress',
      'transfer_id': chunk.transferId,
      'written': state.written,
      'size': state.size,
    });
    if (state.written >= state.size) {
      await _finishInbound(chunk.transferId, state);
    }
  }

  Future<void> _finishInbound(String transferId, _Inbound state) async {
    await state.handle.close();
    _inbound.remove(transferId);
    final actual = (await sha256.bind(state.part.openRead()).first).toString();
    if (actual != state.digest.toLowerCase() || state.written != state.size) {
      await state.part.delete();
      _sendJson(<String, Object?>{
        'type': 'file.abort',
        'transfer_id': transferId,
      });
      onEvent(<String, dynamic>{
        'type': 'file.failed',
        'transfer_id': transferId,
        'reason': 'Checksum mismatch',
      });
      return;
    }

    var target = File('${incomingDirectory.path}/${state.name}');
    var counter = 2;
    while (target.existsSync()) {
      final dot = state.name.lastIndexOf('.');
      final suffix = dot > 0 ? state.name.substring(dot) : '';
      final stem = dot > 0 ? state.name.substring(0, dot) : state.name;
      target = File('${incomingDirectory.path}/$stem ($counter)$suffix');
      counter++;
    }
    await state.part.rename(target.path);
    _sendJson(<String, Object?>{'type': 'file.saved', 'transfer_id': transferId});
    onEvent(<String, dynamic>{
      'type': 'file.received',
      'name': target.uri.pathSegments.last,
      'path': target.path,
      'size': state.written,
    });
  }

  void cancelTransfer(String transferId) {
    _cancelled.add(transferId);
    if (_closed) return;
    try {
      _sendJson(<String, Object?>{'type': 'file.abort', 'transfer_id': transferId});
    } on StateError {
      // Already disconnected; the desktop drops the partial file with the session.
    }
  }

  // -- lifecycle ---------------------------------------------------------

  void _startHeartbeat() {
    _heartbeat?.cancel();
    _heartbeat = Timer.periodic(heartbeatInterval, (_) {
      if (_closed) return;
      try {
        _sendJson(<String, Object?>{'type': 'ping', 'id': 'hb'});
      } on StateError {
        _heartbeat?.cancel();
      }
    });
  }

  void _setPhase(ConnectionPhase phase, String? detail) {
    _phase = phase;
    onPhase(phase, detail);
  }

  void _failPending(String reason) {
    for (final completer in _acks.values) {
      if (!completer.isCompleted) completer.complete(false);
    }
    _acks.clear();
    for (final completer in _accepts.values) {
      if (!completer.isCompleted) completer.complete(false);
    }
    _accepts.clear();
    final handshake = _handshake;
    if (handshake != null && !handshake.isCompleted) {
      handshake.complete(<String, dynamic>{'type': 'error', 'message': reason});
    }
    _handshake = null;
  }

  Future<void> disconnect() async {
    if (_closed) return;
    _closed = true;
    _heartbeat?.cancel();
    _heartbeat = null;
    _failPending('Disconnected');

    for (final state in _inbound.values) {
      await state.handle.close().catchError((_) => state.handle);
      await state.part.delete().catchError((_) => state.part);
    }
    _inbound.clear();

    final iterator = _iterator;
    _iterator = null;
    await iterator?.cancel();
    _socket?.destroy();
    _socket = null;
    _setPhase(ConnectionPhase.idle, null);
  }
}

class _Inbound {
  _Inbound(this.name, this.size, this.digest, this.part, this.handle);

  final String name;
  final int size;
  final String digest;
  final File part;
  final RandomAccessFile handle;
  int written = 0;

  bool lengthMatches(int projected) => projected <= size;
}
