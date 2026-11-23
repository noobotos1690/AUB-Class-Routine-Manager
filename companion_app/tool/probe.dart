// Cross-language interoperability probe.
//
// Pairs with a running desktop agent, sends clipboard text, a URL and a file, then
// prints one JSON line with the results. Used by tools/interop_check.py.
import 'dart:convert';
import 'dart:io';

import 'package:aub_companion/core/net/client.dart';
import 'package:aub_companion/core/net/protocol.dart';

Future<void> main(List<String> arguments) async {
  if (arguments.length < 4) {
    stderr.writeln('usage: probe.dart host port code file');
    exit(2);
  }
  final host = arguments[0];
  final port = int.parse(arguments[1]);
  final code = arguments[2];
  final path = arguments[3];

  final directory = await Directory.systemTemp.createTemp('aub_probe');
  final phases = <String>[];
  final events = <String>[];
  final client = CompanionClient(
    incomingDirectory: directory,
    fingerprint: '',
    onPhase: (phase, detail) => phases.add('${phase.name}:${detail ?? ''}'),
    onEvent: (event) {
      events.add(event['type']?.toString() ?? '?');
      stderr.writeln('event ${jsonEncode(event)}');
    },
  );

  final result = <String, Object?>{};
  try {
    final pairing = await client.pair(
      host: host,
      port: port,
      code: code,
      deviceName: 'Interop probe',
    );
    result['paired'] = true;
    result['desktop'] = pairing.desktopName;
    result['fingerprint_length'] = pairing.fingerprint.length;

    result['clipboard'] = await client.sendClipboard('interop ✓ line one\nline two');
    result['url'] = await client.sendUrl('https://aub.edu.bd/notice');

    final file = File(path);
    result['file'] = await client.sendFile(file, transferId: newTransferIdHex());
    result['file_size'] = await file.length();
  } catch (error) {
    result['error'] = error.toString();
  } finally {
    await client.disconnect();
    await directory.delete(recursive: true);
  }

  result['phases'] = phases;
  result['events'] = events;
  stdout.writeln(jsonEncode(result));
  exit(result['error'] == null ? 0 : 1);
}
