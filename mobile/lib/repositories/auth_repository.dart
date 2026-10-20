import '../models/account_user.dart';
import '../services/medconnect_api.dart';

/// Owns authentication API calls and converts wire JSON into domain objects.
class AuthRepository {
  const AuthRepository(this._api);

  final MedConnectApi _api;

  Future<AuthSession> signIn({
    required String email,
    required String password,
  }) async {
    final response = await _api.post(
      'login',
      body: {'email': email.trim(), 'password': password},
    );
    return AuthSession.fromJson(Map<String, dynamic>.from(response as Map));
  }

  Future<AuthSession> register({
    required String email,
    required String password,
    required String fullName,
    required String role,
  }) async {
    final response = await _api.post(
      'register',
      body: {
        'email': email.trim(),
        'password': password,
        'full_name': fullName.trim(),
        'role': role,
      },
    );
    return AuthSession.fromJson(Map<String, dynamic>.from(response as Map));
  }

  Future<void> signOut(String token) async {
    await _api.post('logout', token: token);
  }
}
