part of '../../main.dart';

class AuthScreen extends StatefulWidget {
  const AuthScreen({
    required this.api,
    required this.onAuthenticated,
    super.key,
  });

  final MedConnectApi api;
  final void Function(String token, Map<String, dynamic> user) onAuthenticated;

  @override
  State<AuthScreen> createState() => _AuthScreenState();
}

class _AuthScreenState extends State<AuthScreen> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  final _name = TextEditingController();
  bool _register = false;
  bool _busy = false;
  bool _obscurePassword = true;
  String _role = 'patient';
  String? _error;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    _name.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final result = _register
          ? await widget.api.post(
              'register',
              body: {
                'email': _email.text.trim(),
                'password': _password.text,
                'full_name': _name.text.trim(),
                'role': _role,
              },
            )
          : await widget.api.post(
              'login',
              body: {'email': _email.text.trim(), 'password': _password.text},
            );
      final response = Map<String, dynamic>.from(result as Map);
      final user = Map<String, dynamic>.from(response['user'] as Map);
      if (user['role'] == 'admin') {
        throw const ApiException(
          'Use the MEDCONNECT X Admin dashboard to review credentials.',
        );
      }
      widget.onAuthenticated(response['access_token'] as String, user);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Something went wrong. Please try again.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _showPasswordRecovery() async {
    final email = TextEditingController(text: _email.text.trim());
    final code = TextEditingController();
    final newPassword = TextEditingController();
    final formKey = GlobalKey<FormState>();
    var codeRequested = false;
    var busy = false;
    var message = '';
    String? error;

    final completed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setDialogState) => AlertDialog(
          title: const Text('Reset your password'),
          content: Form(
            key: formKey,
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                Text(
                  codeRequested
                      ? 'If an account matches this address, a reset code will arrive by email.'
                      : 'We will email a one-time reset code to your account address.',
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: email,
                  keyboardType: TextInputType.emailAddress,
                  autocorrect: false,
                  decoration: const InputDecoration(labelText: 'Email address'),
                  validator: (value) => value == null || !value.contains('@')
                      ? 'Enter a valid email address.'
                      : null,
                ),
                if (codeRequested) ...[
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: code,
                    obscureText: true,
                    autocorrect: false,
                    decoration: const InputDecoration(
                      labelText: 'One-time code',
                    ),
                    validator: (value) =>
                        value == null || value.trim().length < 32
                        ? 'Enter the code from your email.'
                        : null,
                  ),
                  const SizedBox(height: 12),
                  TextFormField(
                    controller: newPassword,
                    obscureText: true,
                    decoration: const InputDecoration(
                      labelText: 'New password',
                    ),
                    validator: (value) => value == null || value.length < 12
                        ? 'Use at least 12 characters.'
                        : null,
                  ),
                ],
                if (message.isNotEmpty || error != null) ...[
                  const SizedBox(height: 12),
                  _Notice(message: error ?? message, isError: error != null),
                ],
              ],
            ),
          ),
          actions: [
            TextButton(
              onPressed: busy
                  ? null
                  : () => Navigator.of(dialogContext).pop(false),
              child: const Text('Cancel'),
            ),
            FilledButton(
              onPressed: busy
                  ? null
                  : () async {
                      if (!formKey.currentState!.validate()) return;
                      setDialogState(() {
                        busy = true;
                        error = null;
                        message = '';
                      });
                      try {
                        if (!codeRequested) {
                          final response = await widget.api.post(
                            'password-reset/request',
                            body: {'email': email.text.trim()},
                          );
                          setDialogState(() {
                            codeRequested = true;
                            message = (response as Map)['message'] as String;
                          });
                        } else {
                          await widget.api.post(
                            'password-reset/confirm',
                            body: {
                              'token': code.text.trim(),
                              'new_password': newPassword.text,
                            },
                          );
                          if (dialogContext.mounted) {
                            Navigator.of(dialogContext).pop(true);
                          }
                        }
                      } on ApiException catch (reason) {
                        if (dialogContext.mounted) {
                          setDialogState(() => error = reason.message);
                        }
                      } catch (_) {
                        if (dialogContext.mounted) {
                          setDialogState(
                            () =>
                                error = 'Unable to complete password recovery.',
                          );
                        }
                      } finally {
                        if (dialogContext.mounted) {
                          setDialogState(() => busy = false);
                        }
                      }
                    },
              child: Text(
                busy
                    ? 'Please wait…'
                    : codeRequested
                    ? 'Reset password'
                    : 'Send code',
              ),
            ),
          ],
        ),
      ),
    );
    email.dispose();
    code.dispose();
    newPassword.dispose();
    if (completed == true && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text('Password updated. Sign in with your new password.'),
        ),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: DecoratedBox(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [Color(0xffedf7f6), Color(0xfff6f9fa), Color(0xffeef3f7)],
            stops: [0, .48, 1],
          ),
        ),
        child: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 24),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 440),
                child: Card(
                  elevation: 8,
                  shadowColor: const Color(0xff173b52).withValues(alpha: .10),
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(26),
                    side: const BorderSide(color: Color(0xffe3ecee)),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.all(26),
                    child: Form(
                      key: _formKey,
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.stretch,
                        children: [
                          Container(
                            padding: const EdgeInsets.all(14),
                            decoration: BoxDecoration(
                              gradient: const LinearGradient(
                                colors: [Color(0xff087e78), Color(0xff116b70)],
                                begin: Alignment.topLeft,
                                end: Alignment.bottomRight,
                              ),
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                Container(
                                  padding: const EdgeInsets.symmetric(
                                    horizontal: 8,
                                    vertical: 5,
                                  ),
                                  decoration: BoxDecoration(
                                    color: Colors.white,
                                    borderRadius: BorderRadius.circular(13),
                                  ),
                                  child: Image.asset(
                                    'assets/branding/medconnect_logo.png',
                                    height: 54,
                                    fit: BoxFit.contain,
                                    semanticLabel: 'MEDCONNECT X',
                                  ),
                                ),
                                const SizedBox(height: 10),
                                const Text(
                                  'Care, connected.',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(
                                    color: Color(0xffe0f1ee),
                                    fontSize: 12,
                                    fontWeight: FontWeight.w600,
                                    letterSpacing: .2,
                                  ),
                                ),
                              ],
                            ),
                          ),
                          const SizedBox(height: 25),
                          Align(
                            alignment: Alignment.centerLeft,
                            child: Container(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 10,
                                vertical: 6,
                              ),
                              decoration: BoxDecoration(
                                color: const Color(0xffe9f5f2),
                                borderRadius: BorderRadius.circular(30),
                              ),
                              child: const Row(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Icon(
                                    Icons.verified_user_outlined,
                                    size: 14,
                                    color: Color(0xff087e78),
                                  ),
                                  SizedBox(width: 6),
                                  Text(
                                    'SECURE CARE ACCESS',
                                    style: TextStyle(
                                      color: Color(0xff087e78),
                                      fontSize: 10,
                                      letterSpacing: .8,
                                      fontWeight: FontWeight.w800,
                                    ),
                                  ),
                                ],
                              ),
                            ),
                          ),
                          const SizedBox(height: 15),
                          Text(
                            _register ? 'Create your account' : 'Welcome back',
                            style: Theme.of(context).textTheme.headlineSmall
                                ?.copyWith(
                                  color: const Color(0xff173b52),
                                  fontWeight: FontWeight.w800,
                                  letterSpacing: -.5,
                                ),
                          ),
                          const SizedBox(height: 7),
                          Text(
                            'Secure care coordination for patients and doctors.',
                            style: TextStyle(
                              color: Colors.blueGrey.shade700,
                              height: 1.45,
                            ),
                          ),
                          const SizedBox(height: 26),
                          if (_register) ...[
                            TextFormField(
                              controller: _name,
                              decoration: const InputDecoration(
                                labelText: 'Full name',
                                prefixIcon: Icon(Icons.person_outline_rounded),
                              ),
                              textCapitalization: TextCapitalization.words,
                              textInputAction: TextInputAction.next,
                              autofillHints: const [AutofillHints.name],
                              validator: (value) =>
                                  value == null || value.trim().isEmpty
                                  ? 'Enter your name.'
                                  : null,
                            ),
                            const SizedBox(height: 14),
                            DropdownButtonFormField<String>(
                              initialValue: _role,
                              decoration: const InputDecoration(
                                labelText: 'I am a',
                                prefixIcon: Icon(Icons.badge_outlined),
                              ),
                              items: const [
                                DropdownMenuItem(
                                  value: 'patient',
                                  child: Text('Patient'),
                                ),
                                DropdownMenuItem(
                                  value: 'doctor',
                                  child: Text('Doctor'),
                                ),
                              ],
                              onChanged: (value) =>
                                  setState(() => _role = value ?? 'patient'),
                            ),
                            const SizedBox(height: 14),
                          ],
                          TextFormField(
                            controller: _email,
                            decoration: const InputDecoration(
                              labelText: 'Email address',
                              prefixIcon: Icon(Icons.alternate_email_rounded),
                            ),
                            keyboardType: TextInputType.emailAddress,
                            autocorrect: false,
                            textInputAction: TextInputAction.next,
                            autofillHints: const [AutofillHints.email],
                            validator: (value) =>
                                value == null || !value.contains('@')
                                ? 'Enter a valid email.'
                                : null,
                          ),
                          const SizedBox(height: 14),
                          TextFormField(
                            controller: _password,
                            decoration: InputDecoration(
                              labelText: 'Password',
                              prefixIcon: const Icon(
                                Icons.lock_outline_rounded,
                              ),
                              suffixIcon: IconButton(
                                tooltip: _obscurePassword
                                    ? 'Show password'
                                    : 'Hide password',
                                onPressed: () => setState(
                                  () => _obscurePassword = !_obscurePassword,
                                ),
                                icon: Icon(
                                  _obscurePassword
                                      ? Icons.visibility_outlined
                                      : Icons.visibility_off_outlined,
                                ),
                              ),
                            ),
                            obscureText: _obscurePassword,
                            textInputAction: TextInputAction.done,
                            autofillHints: const [AutofillHints.password],
                            validator: (value) =>
                                value == null || value.length < 8
                                ? 'Use at least 8 characters.'
                                : null,
                          ),
                          if (_error != null) ...[
                            const SizedBox(height: 14),
                            _Notice(message: _error!, isError: true),
                          ],
                          const SizedBox(height: 22),
                          FilledButton(
                            onPressed: _busy ? null : _submit,
                            child: _ButtonLabel(
                              label: _register ? 'Create account' : 'Sign in',
                              busy: _busy,
                            ),
                          ),
                          if (!_register)
                            TextButton(
                              onPressed: _busy ? null : _showPasswordRecovery,
                              child: const Text('Forgot password?'),
                            ),
                          TextButton(
                            onPressed: _busy
                                ? null
                                : () => setState(() {
                                    _register = !_register;
                                    _error = null;
                                  }),
                            child: Text(
                              _register
                                  ? 'Already have an account? Sign in'
                                  : 'New to MEDCONNECT X? Create an account',
                              textAlign: TextAlign.center,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
