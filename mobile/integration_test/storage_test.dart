import 'package:embrace_app/services/storage.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  test('secure token store works on this platform', () async {
    const s = SecureTokenStore();
    final jwt = 'eyJ' * 120;
    await s.write('zz_test_missing', null); // delete of a key that never existed
    await s.write('zz_test_a', jwt);
    expect(await s.read('zz_test_a'), jwt);
    await s.write('zz_test_a', 'second');
    expect(await s.read('zz_test_a'), 'second');
    await s.write('zz_test_a', null);
    expect(await s.read('zz_test_a'), isNull);
    await s.write('zz_test_a', null); // second delete
  });
}
