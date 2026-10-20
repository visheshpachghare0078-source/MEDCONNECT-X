/// Typed identity returned by the authentication API.
class AccountUser {
  const AccountUser({
    required this.id,
    required this.email,
    required this.fullName,
    required this.role,
  });

  final String id;
  final String email;
  final String fullName;
  final String role;

  factory AccountUser.fromJson(Map<String, dynamic> json) => AccountUser(
    id: json['id'] as String,
    email: json['email'] as String,
    fullName: json['full_name'] as String? ?? '',
    role: json['role'] as String,
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'email': email,
    'full_name': fullName,
    'role': role,
  };
}

/// Session token and identity returned after sign-in or registration.
class AuthSession {
  const AuthSession({required this.accessToken, required this.user});

  final String accessToken;
  final AccountUser user;

  factory AuthSession.fromJson(Map<String, dynamic> json) => AuthSession(
    accessToken: json['access_token'] as String,
    user: AccountUser.fromJson(Map<String, dynamic>.from(json['user'] as Map)),
  );
}
