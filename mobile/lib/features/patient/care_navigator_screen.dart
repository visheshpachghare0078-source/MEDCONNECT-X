import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';

class CareNavigatorScreen extends StatefulWidget {
  const CareNavigatorScreen({
    required this.api,
    required this.token,
    required this.onOpenTab,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final ValueChanged<int> onOpenTab;

  @override
  State<CareNavigatorScreen> createState() => _CareNavigatorScreenState();
}

class _CareNavigatorScreenState extends State<CareNavigatorScreen> {
  final _composer = TextEditingController();
  final _scrollController = ScrollController();
  final List<_NavigatorMessage> _messages = [];
  bool _sending = false;
  String? _error;

  static const _tabIndices = <String, int>{
    'find_care': 0,
    'requests': 1,
    'connected': 2,
    'visits': 3,
    'records': 4,
    'privacy': 5,
  };

  static const _suggestions = [
    'How do I find a doctor?',
    'How can I book a visit?',
    'Where are my health records?',
  ];

  @override
  void dispose() {
    _composer.dispose();
    _scrollController.dispose();
    super.dispose();
  }

  Future<void> _send([String? suggestedMessage]) async {
    final text = (suggestedMessage ?? _composer.text).trim();
    if (text.length < 2 || _sending) return;

    final history = _messages
        .where(
          (message) => message.role == 'user' || message.role == 'assistant',
        )
        .toList(growable: false)
        .reversed
        .take(6)
        .toList()
        .reversed
        .map((message) => {'role': message.role, 'content': message.text})
        .toList(growable: false);

    setState(() {
      _messages.add(_NavigatorMessage(role: 'user', text: text));
      _sending = true;
      _error = null;
    });
    _composer.clear();
    _scrollToBottom();

    try {
      final result = await widget.api.post(
        'ai/care-navigator/chat',
        token: widget.token,
        body: {'message': text, 'history': history},
      ) as Map;
      final sources = (result['sources'] as List? ?? const [])
          .whereType<Map>()
          .map((source) => Map<String, dynamic>.from(source))
          .toList(growable: false);
      if (!mounted) return;
      setState(() {
        _messages.add(
          _NavigatorMessage(
            role: 'assistant',
            text: result['answer'] as String? ?? 'I could not prepare a reply.',
            sources: sources,
          ),
        );
      });
      _scrollToBottom();
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(
          () => _error = 'Could not reach the assistant. Check your connection and try again.',
        );
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!_scrollController.hasClients) return;
      _scrollController.animateTo(
        _scrollController.position.maxScrollExtent,
        duration: const Duration(milliseconds: 220),
        curve: Curves.easeOut,
      );
    });
  }

  void _openSection(String? tab) {
    final index = _tabIndices[tab];
    if (index != null) widget.onOpenTab(index);
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: const Row(
          children: [
            Icon(Icons.auto_awesome_rounded),
            SizedBox(width: 10),
            Text('AI Care Navigator'),
          ],
        ),
      ),
      body: SafeArea(
        top: false,
        child: Column(
          children: [
            Container(
              width: double.infinity,
              margin: const EdgeInsets.fromLTRB(16, 4, 16, 8),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: colors.secondaryContainer.withValues(alpha: .55),
                borderRadius: BorderRadius.circular(16),
              ),
              child: const Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(Icons.info_outline_rounded, size: 19),
                  SizedBox(width: 9),
                  Expanded(
                    child: Text(
                      'Ask how to use the app. This assistant cannot give medical advice. '
                      'Do not enter symptoms, record details, or personal identifiers. '
                      'When a help guide matches, your question and recent turns go to the configured AI provider. '
                      'Recognizable email addresses and phone-like numbers are removed first, but this may miss details. '
                      'MEDCONNECT X does not save this chat.',
                      style: TextStyle(fontSize: 12, height: 1.35),
                    ),
                  ),
                ],
              ),
            ),
            Expanded(
              child: _messages.isEmpty
                  ? _buildWelcome(colors)
                  : _buildMessages(),
            ),
            if (_error != null)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
                child: Row(
                  children: [
                    Icon(Icons.error_outline, color: colors.error, size: 18),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        _error!,
                        style: TextStyle(color: colors.error, fontSize: 13),
                      ),
                    ),
                  ],
                ),
              ),
            _buildComposer(),
          ],
        ),
      ),
    );
  }

  Widget _buildWelcome(ColorScheme colors) => ListView(
    padding: const EdgeInsets.fromLTRB(18, 18, 18, 22),
    children: [
      Icon(Icons.support_agent_rounded, size: 48, color: colors.primary),
      const SizedBox(height: 10),
      Text(
        'How can I help you use MEDCONNECT X?',
        textAlign: TextAlign.center,
        style: Theme.of(context).textTheme.titleLarge,
      ),
      const SizedBox(height: 8),
      Text(
        'I can guide you to doctors, requests, visits, messages, records, and privacy settings.',
        textAlign: TextAlign.center,
        style: TextStyle(color: colors.onSurfaceVariant, height: 1.4),
      ),
      const SizedBox(height: 22),
      ..._suggestions.map(
        (suggestion) => Padding(
          padding: const EdgeInsets.only(bottom: 8),
          child: OutlinedButton.icon(
            onPressed: _sending ? null : () => _send(suggestion),
            icon: const Icon(Icons.chat_bubble_outline_rounded, size: 18),
            label: Text(suggestion),
            style: OutlinedButton.styleFrom(
              minimumSize: const Size.fromHeight(48),
              alignment: Alignment.centerLeft,
            ),
          ),
        ),
      ),
    ],
  );

  Widget _buildMessages() => ListView.builder(
    controller: _scrollController,
    padding: const EdgeInsets.fromLTRB(14, 12, 14, 16),
    itemCount: _messages.length + (_sending ? 1 : 0),
    itemBuilder: (context, index) {
      if (index == _messages.length) {
        return const Align(
          alignment: Alignment.centerLeft,
          child: Padding(
            padding: EdgeInsets.all(10),
            child: SizedBox(
              width: 20,
              height: 20,
              child: CircularProgressIndicator(strokeWidth: 2),
            ),
          ),
        );
      }
      return _buildMessage(_messages[index]);
    },
  );

  Widget _buildMessage(_NavigatorMessage message) {
    final isUser = message.role == 'user';
    final colors = Theme.of(context).colorScheme;
    return Align(
      alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
      child: ConstrainedBox(
        constraints: BoxConstraints(
          maxWidth: MediaQuery.sizeOf(context).width * .84,
        ),
        child: Padding(
          padding: const EdgeInsets.only(bottom: 10),
          child: Column(
            crossAxisAlignment: isUser
                ? CrossAxisAlignment.end
                : CrossAxisAlignment.start,
            children: [
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 14,
                  vertical: 11,
                ),
                decoration: BoxDecoration(
                  color: isUser
                      ? colors.primaryContainer
                      : colors.surfaceContainerHighest,
                  borderRadius: BorderRadius.only(
                    topLeft: const Radius.circular(18),
                    topRight: const Radius.circular(18),
                    bottomLeft: Radius.circular(isUser ? 18 : 4),
                    bottomRight: Radius.circular(isUser ? 4 : 18),
                  ),
                ),
                child: Text(message.text),
              ),
              if (!isUser && message.sources.isNotEmpty) ...[
                const SizedBox(height: 5),
                ...message.sources.map((source) {
                  final title = source['title'] as String?;
                  final actionLabel = source['action_label'] as String?;
                  final actionTab = source['action_tab'] as String?;
                  return Padding(
                    padding: const EdgeInsets.only(left: 4, top: 2),
                    child: Wrap(
                      crossAxisAlignment: WrapCrossAlignment.center,
                      spacing: 5,
                      children: [
                        if (title != null)
                          Text(
                            'Guide: $title',
                            style: TextStyle(
                              fontSize: 11,
                              color: colors.onSurfaceVariant,
                            ),
                          ),
                        if (actionLabel != null &&
                            _tabIndices.containsKey(actionTab))
                          TextButton.icon(
                            onPressed: () => _openSection(actionTab),
                            icon: const Icon(
                              Icons.open_in_new_rounded,
                              size: 15,
                            ),
                            label: Text(actionLabel),
                            style: TextButton.styleFrom(
                              padding: const EdgeInsets.symmetric(
                                horizontal: 8,
                              ),
                              visualDensity: VisualDensity.compact,
                            ),
                          ),
                      ],
                    ),
                  );
                }),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildComposer() => Padding(
    padding: const EdgeInsets.fromLTRB(14, 6, 14, 12),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        Expanded(
          child: TextField(
            controller: _composer,
            minLines: 1,
            maxLines: 4,
            maxLength: 1000,
            textInputAction: TextInputAction.send,
            onSubmitted: (_) => _send(),
            decoration: const InputDecoration(
              hintText: 'Ask about using the app…',
              counterText: '',
              border: OutlineInputBorder(),
            ),
          ),
        ),
        const SizedBox(width: 8),
        Padding(
          padding: const EdgeInsets.only(bottom: 4),
          child: IconButton.filled(
            tooltip: 'Send message',
            onPressed: _sending ? null : () => _send(),
            icon: _sending
                ? const SizedBox(
                    width: 19,
                    height: 19,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Icon(Icons.send_rounded),
          ),
        ),
      ],
    ),
  );
}

class _NavigatorMessage {
  const _NavigatorMessage({
    required this.role,
    required this.text,
    this.sources = const [],
  });

  final String role;
  final String text;
  final List<Map<String, dynamic>> sources;
}
