import 'package:flet/flet.dart';
import 'package:flutter/widgets.dart';

import 'radio_media_session_service.dart';

class Extension extends FletExtension {
  @override
  void ensureInitialized() {}

  @override
  FletService? createService(Control control) {
    if (control.type == 'RadioMediaSession') {
      return RadioMediaSessionService(control: control);
    }
    return null;
  }

  @override
  Widget? createWidget(Key? key, Control control) => null;
}
