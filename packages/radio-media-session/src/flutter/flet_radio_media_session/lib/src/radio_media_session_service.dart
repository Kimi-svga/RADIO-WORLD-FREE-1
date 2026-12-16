import 'dart:io';

import 'package:flet/flet.dart';
import 'package:flutter/services.dart';

class RadioMediaSessionService extends FletService {
  RadioMediaSessionService({required super.control});

  static const MethodChannel _channel = MethodChannel('radio_media_session');

  @override
  void init() {
    super.init();
    control.addInvokeMethodListener(_onInvokeMethod);
    // Native -> Dart: clicks on NEXT / PREVIOUS in the notification shade.
    _channel.setMethodCallHandler(_onNativeCall);
  }

  Future<dynamic> _onNativeCall(MethodCall call) async {
    if (call.method == 'onMediaCommand') {
      final dynamic args = call.arguments;
      final String command =
          args is Map ? (args['command'] ?? '').toString() : '';
      if (command.isNotEmpty) {
        control.triggerEvent('media_command', <String, dynamic>{
          'command': command,
        });
      }
    }
    return null;
  }

  Future<dynamic> _onInvokeMethod(String name, dynamic args) async {
    if (!Platform.isAndroid) {
      throw PlatformException(
        code: 'unsupported_platform',
        message: 'RadioMediaSession is available only on Android.',
      );
    }

    switch (name) {
      case 'play':
        final Map<dynamic, dynamic> data = args as Map<dynamic, dynamic>;
        final String url = (data['url'] ?? '').toString();
        final String title = (data['title'] ?? 'RADIO-WORLD-FREE').toString();
        final String country = (data['country'] ?? '').toString();
        if (url.isEmpty) {
          throw PlatformException(code: 'invalid_url', message: 'Stream URL is empty.');
        }
        await _channel.invokeMethod<void>('play', <String, dynamic>{
          'url': url,
          'title': title,
          'country': country,
        });
        return null;
      case 'pause':
        await _channel.invokeMethod<void>('pause');
        return null;
      case 'stop':
        await _channel.invokeMethod<void>('stop');
        return null;
      case 'request_notification_permission':
        return await _channel.invokeMethod<String>('request_notification_permission');
      case 'notifications_enabled':
        return await _channel.invokeMethod<bool>('notifications_enabled');
      case 'open_notification_settings':
        await _channel.invokeMethod<void>('open_notification_settings');
        return null;
      default:
        throw PlatformException(
          code: 'unknown_method',
          message: 'Unknown RadioMediaSession method: $name',
        );
    }
  }

  @override
  void dispose() {
    control.removeInvokeMethodListener(_onInvokeMethod);
    _channel.setMethodCallHandler(null);
    super.dispose();
  }
}
