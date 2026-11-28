import 'package:flutter/material.dart';
import 'package:video_player/video_player.dart';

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

  Future<void> _showServerConfigDialog() async {
    final controller = TextEditingController(text: widget.api.baseUrl);
    String? testResult;
    bool testing = false;

    await showDialog<void>(
      context: context,
      builder: (dialogContext) => StatefulBuilder(
        builder: (context, setDialogState) {
          final colors = Theme.of(context).colorScheme;
          return AlertDialog(
            title: const Row(
              children: [
                Icon(Icons.dns_outlined),
                SizedBox(width: 8),
                Text('Server Configuration', style: TextStyle(fontSize: 18)),
              ],
            ),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text(
                    'Select a target API host or enter your computer\'s Wi-Fi LAN IP address:',
                    style: TextStyle(fontSize: 13),
                  ),
                  const SizedBox(height: 12),
                  Wrap(
                    spacing: 8,
                    runSpacing: 6,
                    children: [
                      ActionChip(
                        avatar: const Icon(Icons.wifi_rounded, size: 16),
                        label: const Text('Local Mac (10.19.231.137)'),
                        onPressed: () {
                          setDialogState(() {
                            controller.text =
                                'http://10.19.231.137:8000/api/v1';
                            testResult = null;
                          });
                        },
                      ),
                      ActionChip(
                        avatar:
                            const Icon(Icons.phone_android_rounded, size: 16),
                        label: const Text('Android Emulator (10.0.2.2)'),
                        onPressed: () {
                          setDialogState(() {
                            controller.text = 'http://10.0.2.2:8000/api/v1';
                            testResult = null;
                          });
                        },
                      ),
                      ActionChip(
                        avatar: const Icon(Icons.cloud_outlined, size: 16),
                        label: const Text('Render Cloud Staging'),
                        onPressed: () {
                          setDialogState(() {
                            controller.text =
                                'https://medconnect-x-staging-api.onrender.com/api/v1';
                            testResult = null;
                          });
                        },
                      ),
                    ],
                  ),
                  const SizedBox(height: 14),
                  TextField(
                    controller: controller,
                    decoration: const InputDecoration(
                      labelText: 'API Base URL',
                      hintText: 'http://<ip>:8000/api/v1',
                      border: OutlineInputBorder(),
                    ),
                    keyboardType: TextInputType.url,
                  ),
                  if (testResult != null) ...[
                    const SizedBox(height: 10),
                    Text(
                      testResult!,
                      style: TextStyle(
                        fontSize: 12,
                        fontWeight: FontWeight.w600,
                        color: testResult!.startsWith('Connected')
                            ? Colors.green[700]
                            : colors.error,
                      ),
                    ),
                  ],
                ],
              ),
            ),
            actions: [
              TextButton(
                onPressed: testing
                    ? null
                    : () async {
                        setDialogState(() {
                          testing = true;
                          testResult = 'Testing connection...';
                        });
                        try {
                          final testApi = MedConnectApi(
                            baseUrl: controller.text.trim(),
                          );
                          final health = await testApi.get('health') as Map;
                          setDialogState(() {
                            testing = false;
                            testResult =
                                'Connected! API: ${health['status'] ?? 'ok'}';
                          });
                        } catch (e) {
                          setDialogState(() {
                            testing = false;
                            testResult =
                                'Failed to reach API. Ensure server is running.';
                          });
                        }
                      },
                child: testing
                    ? const SizedBox(
                        width: 14,
                        height: 14,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Test Connection'),
              ),
              FilledButton(
                onPressed: () {
                  final newUrl = controller.text.trim();
                  if (newUrl.isNotEmpty) {
                    widget.api.setBaseUrl(newUrl);
                    if (mounted) setState(() => _error = null);
                  }
                  Navigator.pop(dialogContext);
                },
                child: const Text('Apply'),
              ),
            ],
          );
        },
      ),
    );
  }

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
    return Theme(
      data: buildMedConnectTheme(brightness: Brightness.light),
      child: Scaffold(
        backgroundColor: const Color(0xffeaf3f7),
        body: _LoginBackground(
          reduceMotion: reduceMotion,
          child: SafeArea(
            child: Center(
              child: SingleChildScrollView(
                padding: const EdgeInsets.symmetric(
                  horizontal: MedConnectTokens.space5,
                  vertical: MedConnectTokens.space6,
                ),
                child: ConstrainedBox(
                  constraints: const BoxConstraints(maxWidth: 440),
                  child: GlassCard(
                    blur: false,
                    tint: Colors.white,
                    borderRadius: 32,
                    padding: const EdgeInsets.fromLTRB(24, 28, 24, 22),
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
                              crossAxisAlignment: CrossAxisAlignment.center,
                              children: [
                                FittedBox(
                                  fit: BoxFit.scaleDown,
                                  child: Row(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Image.asset(
                                        'assets/branding/medconnect_app_icon.png',
                                        height: 44,
                                        width: 44,
                                        semanticLabel: 'MEDCONNECT X',
                                      ),
                                      const SizedBox(width: 10),
                                      Text(
                                        'MEDCONNECT X',
                                        style: TextStyle(
                                          color: Colors.white,
                                          fontSize: 20,
                                          fontWeight: FontWeight.w800,
                                          letterSpacing: -.4,
                                        ),
                                      ),
                                    ],
                                  ),
                                ),
                                const SizedBox(height: 10),
                                Text(
                                  'Care, connected.',
                                  textAlign: TextAlign.center,
                                  style: TextStyle(
                                    color: Colors.white.withValues(alpha: .9),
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
                            alignment: Alignment.center,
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
                                    color: Theme.of(context)
                                        .colorScheme
                                        .primary,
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
                            transitionBuilder: (child, animation) =>
                                FadeTransition(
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
                              _register
                                  ? 'Create your account'
                                  : 'Welcome back',
                              key: ValueKey(_register),
                              textAlign: TextAlign.center,
                              style: Theme.of(context).textTheme.headlineSmall
                                  ?.copyWith(
                                    color: const Color(0xff163b4b),
                                    fontWeight: FontWeight.w800,
                                    letterSpacing: -.5,
                                  ),
                            ),
                          ),
                          const SizedBox(height: 7),
                          Text(
                            'Secure care coordination for patients and doctors.',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              color: const Color(0xff55717b),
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
                                        autofillHints: const [
                                          AutofillHints.name,
                                        ],
                                        validator: (value) =>
                                            value == null ||
                                                value.trim().isEmpty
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
                                          prefixIcon: Icon(
                                            Icons.badge_outlined,
                                          ),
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
                            if (_error!.contains('MEDCONNECT X API'))
                              Padding(
                                padding: const EdgeInsets.only(top: 6),
                                child: TextButton.icon(
                                  onPressed: _showServerConfigDialog,
                                  icon: const Icon(
                                    Icons.settings_ethernet_rounded,
                                    size: 16,
                                  ),
                                  label: const Text(
                                    'Change server address / LAN IP',
                                    style: TextStyle(fontSize: 12),
                                  ),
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
                          TextButton.icon(
                            onPressed: _showServerConfigDialog,
                            icon: const Icon(Icons.dns_outlined, size: 14),
                            label: const Text(
                              'Server settings',
                              style: TextStyle(fontSize: 12),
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

class _LoginBackground extends StatefulWidget {
  const _LoginBackground({required this.child, required this.reduceMotion});

  final Widget child;
  final bool reduceMotion;

  @override
  State<_LoginBackground> createState() => _LoginBackgroundState();
}

class _LoginBackgroundState extends State<_LoginBackground> {
  static const _videoUrl =
      'https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260423_084718_72a17915-4964-4059-afcd-22d59399b72e.mp4';

  VideoPlayerController? _controller;

  @override
  void initState() {
    super.initState();
    if (!widget.reduceMotion) _initialize();
  }

  Future<void> _initialize() async {
    final controller = VideoPlayerController.networkUrl(Uri.parse(_videoUrl));
    try {
      await controller.initialize();
      await controller.setLooping(true);
      await controller.setVolume(0);
      if (!mounted) {
        await controller.dispose();
        return;
      }
      setState(() => _controller = controller);
      await controller.play();
    } catch (_) {
      await controller.dispose();
    }
  }

  @override
  void dispose() {
    _controller?.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final controller = _controller;
    final background = controller == null || !controller.value.isInitialized
        ? const _LoginPoster()
        : FittedBox(
            fit: BoxFit.cover,
            child: SizedBox(
              width: controller.value.size.width,
              height: controller.value.size.height,
              child: VideoPlayer(controller),
            ),
          );
    return Stack(
      fit: StackFit.expand,
      children: [background, const _LoginBackgroundScrim(), widget.child],
    );
  }
}

class _LoginPoster extends StatelessWidget {
  const _LoginPoster();

  @override
  Widget build(BuildContext context) => Image.asset(
    'assets/branding/medconnect_app_icon.png',
    fit: BoxFit.cover,
    color: const Color(0xff153e50).withValues(alpha: .72),
    colorBlendMode: BlendMode.multiply,
  );
}

class _LoginBackgroundScrim extends StatelessWidget {
  const _LoginBackgroundScrim();

  @override
  Widget build(BuildContext context) => DecoratedBox(
    decoration: BoxDecoration(
      gradient: LinearGradient(
        begin: Alignment.topCenter,
        end: Alignment.bottomCenter,
        colors: [
          const Color(0xff23b8c2).withValues(alpha: .76),
          const Color(0xffdff7f8).withValues(alpha: .88),
        ],
      ),
    ),
  );
}
