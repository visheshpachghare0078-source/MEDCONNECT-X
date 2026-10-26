import 'package:flutter/material.dart';

import '../../models/account_user.dart';
import '../../repositories/auth_repository.dart';
import '../../services/medconnect_api.dart';
import '../../theme/medconnect_design_system.dart';
import '../../widgets/glass_components.dart';
import '../../widgets/shared_widgets.dart';

class AuthScreen extends StatefulWidget {
  const AuthScreen({
    required this.api,
    required this.onAuthenticated,
    super.key,
  });

  final MedConnectApi api;
  final ValueChanged<AuthSession> onAuthenticated;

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

  AuthRepository get _authRepository => AuthRepository(widget.api);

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
      final session = _register
          ? await _authRepository.register(
              email: _email.text,
              password: _password.text,
              fullName: _name.text,
              role: _role,
            )
          : await _authRepository.signIn(
              email: _email.text,
              password: _password.text,
            );
      if (session.user.role == 'admin') {
        throw const ApiException(
          'Use the MEDCONNECT X Admin dashboard to review credentials.',
        );
      }
      widget.onAuthenticated(session);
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
          scrollable: true,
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
                  Notice(message: error ?? message, isError: error != null),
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
    final reduceMotion = MediaQuery.disableAnimationsOf(context);
    return Scaffold(
      backgroundColor: Colors.transparent,
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.symmetric(
              horizontal: MedConnectTokens.space5,
              vertical: MedConnectTokens.space6,
            ),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 440),
              child: GlassCard(
                blur: true,
                borderRadius: MedConnectTokens.radiusHero,
                padding: const EdgeInsets.all(MedConnectTokens.space6),
                child: Form(
                  key: _formKey,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Container(
                        padding: const EdgeInsets.all(14),
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            colors: [
                              Theme.of(context).colorScheme.primary,
                              Theme.of(context).colorScheme.secondary,
                            ],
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
                                color: Theme.of(context).colorScheme.surface,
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
                            Text(
                              'Care, connected.',
                              textAlign: TextAlign.center,
                              style: TextStyle(
                                color: Theme.of(context)
                                    .colorScheme
                                    .onSecondary,
                                fontSize: 12,
                                fontWeight: FontWeight.w600,
                                letterSpacing: .2,
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: MedConnectTokens.space6),
                      Align(
                        alignment: Alignment.centerLeft,
                        child: Container(
                          padding: const EdgeInsets.symmetric(
                            horizontal: 10,
                            vertical: 6,
                          ),
                          decoration: BoxDecoration(
                            color: Theme.of(context)
                                .colorScheme
                                .primaryContainer,
                            borderRadius: BorderRadius.circular(30),
                          ),
                          child: Row(
                            mainAxisSize: MainAxisSize.min,
                            children: [
                              Icon(
                                Icons.verified_user_outlined,
                                size: 14,
                                color: Theme.of(context).colorScheme.primary,
                              ),
                              const SizedBox(width: 6),
                              Flexible(
                                child: Text(
                                  'SECURE CARE ACCESS',
                                  softWrap: true,
                                  style: TextStyle(
                                    color: Theme.of(context)
                                        .colorScheme
                                        .primary,
                                    fontSize: 10,
                                    letterSpacing: .8,
                                    fontWeight: FontWeight.w800,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: MedConnectTokens.space3),
                      AnimatedSwitcher(
                        duration: reduceMotion
                            ? Duration.zero
                            : MedConnectTokens.normal,
                        switchInCurve: MedConnectTokens.easeOut,
                        switchOutCurve: MedConnectTokens.easeInOut,
                        transitionBuilder: (child, animation) => FadeTransition(
                          opacity: animation,
                          child: SlideTransition(
                            position: animation.drive(
                              Tween<Offset>(
                                begin: const Offset(0, .08),
                                end: Offset.zero,
                              ),
                            ),
                            child: child,
                          ),
                        ),
                        child: Text(
                          _register ? 'Create your account' : 'Welcome back',
                          key: ValueKey(_register),
                          style: Theme.of(context).textTheme.headlineSmall
                              ?.copyWith(
                                color: Theme.of(context).colorScheme.onSurface,
                                fontWeight: FontWeight.w800,
                                letterSpacing: -.5,
                              ),
                        ),
                      ),
                      const SizedBox(height: 7),
                      Text(
                        'Secure care coordination for patients and doctors.',
                        style: TextStyle(
                          color: Theme.of(context).colorScheme.onSurfaceVariant,
                          height: 1.45,
                        ),
                      ),
                      const SizedBox(height: 26),
                      AnimatedSize(
                        duration: reduceMotion
                            ? Duration.zero
                            : MedConnectTokens.normal,
                        curve: MedConnectTokens.easeInOut,
                        alignment: Alignment.topCenter,
                        child: _register
                            ? Column(
                                children: [
                                  TextFormField(
                                    controller: _name,
                                    decoration: const InputDecoration(
                                      labelText: 'Full name',
                                      prefixIcon: Icon(
                                        Icons.person_outline_rounded,
                                      ),
                                    ),
                                    textCapitalization:
                                        TextCapitalization.words,
                                    textInputAction: TextInputAction.next,
                                    autofillHints: const [AutofillHints.name],
                                    validator: (value) =>
                                        value == null || value.trim().isEmpty
                                        ? 'Enter your name.'
                                        : null,
                                  ),
                                  const SizedBox(
                                    height: MedConnectTokens.space3,
                                  ),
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
                                    onChanged: (value) => setState(
                                      () => _role = value ?? 'patient',
                                    ),
                                  ),
                                  const SizedBox(
                                    height: MedConnectTokens.space3,
                                  ),
                                ],
                              )
                            : const SizedBox.shrink(),
                      ),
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
                          prefixIcon: const Icon(Icons.lock_outline_rounded),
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
                        validator: (value) => value == null || value.length < 8
                            ? 'Use at least 8 characters.'
                            : null,
                      ),
                      if (_error != null) ...[
                        const SizedBox(height: MedConnectTokens.space3),
                        AnimatedSwitcher(
                          duration: reduceMotion
                              ? Duration.zero
                              : MedConnectTokens.fast,
                          child: Notice(
                            key: ValueKey(_error),
                            message: _error!,
                            isError: true,
                          ),
                        ),
                      ],
                      const SizedBox(height: MedConnectTokens.space5),
                      FilledButton(
                        onPressed: _busy ? null : _submit,
                        child: ButtonLabel(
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
    );
  }
}
