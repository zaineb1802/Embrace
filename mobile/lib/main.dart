import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app.dart';
import 'services/storage.dart';
import 'state/providers.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final prefs = PrefsStore(await SharedPreferences.getInstance());
  const tokens = SecureTokenStore();
  final initial = SessionState(
    caregiverToken: await tokens.read('caregiver_token'),
    childToken: await tokens.read('child_token'),
    childId: await tokens.read('child_id'),
  );
  runApp(ProviderScope(
    // Do not silently retry failed network calls; screens show a retry button instead.
    retry: (retryCount, error) => null,
    overrides: [
      prefsStoreProvider.overrideWithValue(prefs),
      tokenStoreProvider.overrideWithValue(tokens),
      initialSessionProvider.overrideWithValue(initial),
    ],
    child: const EmbraceApp(),
  ));
}
