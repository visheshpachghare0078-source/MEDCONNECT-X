import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:record/record.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:video_player/video_player.dart';

import '../../services/medconnect_api.dart';
import '../../widgets/shared_widgets.dart';
import 'chat_document_preview.dart';

class ChatScreen extends StatefulWidget {
  const ChatScreen({
    required this.api,
    required this.token,
    required this.connectionId,
    required this.peerName,
    required this.userId,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String connectionId;
  final String peerName;
  final String userId;

  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  static const _maxRecordingDuration = Duration(minutes: 3);
  final _composer = TextEditingController();
  final _audioRecorder = AudioRecorder();
  final List<Map<String, dynamic>> _messages = [];
  Timer? _refreshTimer;
  Timer? _reconnectTimer;
  WebSocket? _socket;
  StreamSubscription<dynamic>? _socketSubscription;
  bool _loading = true;
  bool _fetching = false;
  bool _sending = false;
  bool _connectingRealtime = false;
  bool _peerTyping = false;
  Timer? _typingTimer;
  Timer? _recordingTimer;
  DateTime? _recordingStartedAt;
  String? _recordingPath;
  Duration _recordingDuration = Duration.zero;
  bool _recording = false;
  String? _error;

  String get _messagesPath => 'connections/${widget.connectionId}/messages';

  Future<void> _toggleRecording() async {
    if (_sending) return;
    if (_recording) {
      await _finishRecording(send: true);
      return;
    }
    try {
      final permission = await Permission.microphone.request();
      if (!permission.isGranted) {
        if (mounted) {
          setState(
            () => _error = permission.isPermanentlyDenied
                ? 'Microphone access is disabled. Enable it in Settings to record a voice message.'
                : 'Microphone access is needed to record a voice message.',
          );
        }
        return;
      }
      final path =
          '${Directory.systemTemp.path}/medconnect_voice_${DateTime.now().microsecondsSinceEpoch}.m4a';
      await _audioRecorder.start(
        const RecordConfig(
          encoder: AudioEncoder.aacLc,
          bitRate: 64000,
          sampleRate: 24000,
        ),
        path: path,
      );
      if (!mounted) return;
      setState(() {
        _recording = true;
        _recordingPath = path;
        _recordingStartedAt = DateTime.now();
        _recordingDuration = Duration.zero;
        _error = null;
      });
      _recordingTimer = Timer.periodic(const Duration(seconds: 1), (_) {
        if (!mounted || _recordingStartedAt == null) return;
        final elapsed = DateTime.now().difference(_recordingStartedAt!);
        setState(() => _recordingDuration = elapsed);
        if (elapsed >= _maxRecordingDuration) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(
              content: Text(
                'Three-minute limit reached. Sending voice message…',
              ),
            ),
          );
          unawaited(_finishRecording(send: true));
        }
      });
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to start voice recording.');
    }
  }

  Future<void> _finishRecording({required bool send}) async {
    final path = _recordingPath;
    _recordingTimer?.cancel();
    _recordingTimer = null;
    try {
      await _audioRecorder.stop();
      if (mounted) setState(() => _recording = false);
      if (!send || path == null) {
        if (path != null) {
          await File(path).delete().catchError((_) => File(path));
        }
        if (mounted) {
          setState(() {
            _recordingPath = null;
            _recordingStartedAt = null;
          });
        }
        return;
      }
      final file = File(path);
      final bytes = await file.readAsBytes();
      if (bytes.length > 2 * 1024 * 1024) {
        if (mounted) {
          setState(() => _error = 'Voice message must be 2 MiB or smaller.');
        }
        await file.delete().catchError((_) => file);
        if (mounted) {
          setState(() {
            _recordingPath = null;
            _recordingStartedAt = null;
          });
        }
        return;
      }
      if (bytes.isEmpty) {
        if (mounted) {
          setState(() => _error = 'The recording was empty. Try again.');
        }
        await file.delete().catchError((_) => file);
        if (mounted) {
          setState(() {
            _recordingPath = null;
            _recordingStartedAt = null;
          });
        }
        return;
      }
      if (mounted) {
        setState(() {
          _sending = true;
          _error = null;
        });
      }
      final sent = await widget.api.postMultipart(
        path: 'connections/${widget.connectionId}/audio-messages',
        token: widget.token,
        bytes: bytes,
        filename: 'voice-message.m4a',
        contentType: 'audio/mp4',
        fields: {'duration_seconds': '${_recordingDuration.inSeconds}'},
      );
      if (mounted && sent is Map) {
        setState(() => _mergeMessages([Map<String, dynamic>.from(sent)]));
      }
      await file.delete().catchError((_) => file);
      if (mounted) {
        setState(() {
          _recordingPath = null;
          _recordingStartedAt = null;
        });
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to send audio message.');
    } finally {
      if (path != null) await File(path).delete().catchError((_) => File(path));
      if (mounted) {
        setState(() {
          _sending = false;
          _recording = false;
          _recordingPath = null;
          _recordingStartedAt = null;
        });
      }
    }
  }

  String get _recordingTime {
    final seconds = _recordingDuration.inSeconds;
    return '${(seconds ~/ 60).toString().padLeft(2, '0')}:${(seconds % 60).toString().padLeft(2, '0')}';
  }

  @override
  void initState() {
    super.initState();
    _loadMessages();
    _connectRealtime();
  }

  @override
  void dispose() {
    _refreshTimer?.cancel();
    _reconnectTimer?.cancel();
    _typingTimer?.cancel();
    _recordingTimer?.cancel();
    _audioRecorder.dispose();
    _socketSubscription?.cancel();
    _socket?.close(WebSocketStatus.normalClosure);
    _composer.dispose();
    super.dispose();
  }

  Future<void> _loadMessages({bool silent = false}) async {
    if (_fetching) return;
    _fetching = true;
    if (!silent && mounted) {
      setState(() {
        _loading = true;
        _error = null;
      });
    }
    try {
      final result = await widget.api.get(
        _messagesPath,
        token: widget.token,
        query: const {'limit': 100},
      );
      if (!mounted) return;
      final incoming = (result as List)
          .map((item) => Map<String, dynamic>.from(item as Map))
          .toList();
      setState(() {
        _mergeMessages(incoming);
        _error = null;
      });
      await widget.api.post(
        'connections/${widget.connectionId}/messages/read',
        token: widget.token,
        body: const {},
      );
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to load this conversation.');
    } finally {
      _fetching = false;
      if (mounted && _loading) setState(() => _loading = false);
    }
  }

  void _mergeMessages(Iterable<Map<String, dynamic>> incoming) {
    final byId = <String, Map<String, dynamic>>{
      for (final message in _messages) message['id'] as String: message,
    };
    for (final message in incoming) {
      byId[message['id'] as String] = message;
    }
    final merged = byId.values.toList()
      ..sort(
        (left, right) => (left['created_at'] as String).compareTo(
          right['created_at'] as String,
        ),
      );
    _messages
      ..clear()
      ..addAll(
        merged.length > 500 ? merged.sublist(merged.length - 500) : merged,
      );
  }

  Future<void> _connectRealtime() async {
    if (_connectingRealtime || _socket?.readyState == WebSocket.open) return;
    _connectingRealtime = true;
    try {
      final socket = await widget.api.connectChatRealtime(
        connectionId: widget.connectionId,
        token: widget.token,
      );
      if (!mounted) {
        await socket.close(WebSocketStatus.normalClosure);
        return;
      }
      _reconnectTimer?.cancel();
      _reconnectTimer = null;
      _socket = socket;
      _refreshTimer?.cancel();
      _refreshTimer = null;
      _socketSubscription = socket.listen(
        _handleRealtimeEvent,
        onError: (_) => _handleRealtimeDisconnect(socket),
        onDone: () => _handleRealtimeDisconnect(socket),
        cancelOnError: true,
      );
      await _loadMessages(silent: true);
    } catch (_) {
      _startPollingFallback();
      _scheduleReconnect();
    } finally {
      _connectingRealtime = false;
    }
  }

  void _handleRealtimeEvent(dynamic event) {
    try {
      final decoded = jsonDecode(event as String);
      if (decoded is! Map) return;
      if (decoded['type'] == 'typing' && decoded['user_id'] != widget.userId) {
        if (!mounted) return;
        setState(() => _peerTyping = true);
        _typingTimer?.cancel();
        _typingTimer = Timer(const Duration(seconds: 3), () {
          if (mounted) setState(() => _peerTyping = false);
        });
        return;
      }
      final message = Map<String, dynamic>.from(decoded);
      if (message['connection_id'] != widget.connectionId ||
          message['id'] is! String) {
        return;
      }
      if (!mounted) return;
      setState(() => _mergeMessages([message]));
    } on FormatException {
      // Ignore malformed frames; the authenticated HTTP history remains the source of truth.
    }
  }

  void _handleRealtimeDisconnect(WebSocket socket) {
    if (!identical(_socket, socket)) return;
    _socket = null;
    _socketSubscription = null;
    if (!mounted) return;
    _startPollingFallback();
    _scheduleReconnect();
  }

  void _startPollingFallback() {
    if (_refreshTimer != null || !mounted) return;
    _refreshTimer = Timer.periodic(
      const Duration(seconds: 5),
      (_) => _loadMessages(silent: true),
    );
  }

  void _scheduleReconnect() {
    if (_reconnectTimer != null || !mounted) return;
    _reconnectTimer = Timer(const Duration(seconds: 5), () {
      _reconnectTimer = null;
      _connectRealtime();
    });
  }

  Future<void> _sendMessage() async {
    final body = _composer.text.trim();
    if (body.isEmpty || _sending) return;
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      await widget.api.post(
        _messagesPath,
        token: widget.token,
        body: {'body': body},
      );
      _composer.clear();
      await _loadMessages(silent: true);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to send this message.');
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  static String? _sniffDocumentMime(List<int> bytes, String? extension) {
    if (bytes.length >= 4 &&
        bytes[0] == 0x25 &&
        bytes[1] == 0x50 &&
        bytes[2] == 0x44 &&
        bytes[3] == 0x46) {
      return 'application/pdf';
    }
    if (bytes.length >= 3 && bytes[0] == 0xFF && bytes[1] == 0xD8 && bytes[2] == 0xFF) {
      return 'image/jpeg';
    }
    if (bytes.length >= 8 &&
        bytes[0] == 0x89 &&
        bytes[1] == 0x50 &&
        bytes[2] == 0x4E &&
        bytes[3] == 0x47) {
      return 'image/png';
    }
    final ext = extension?.toLowerCase();
    if (ext == 'pdf') return 'application/pdf';
    if (ext == 'jpg' || ext == 'jpeg') return 'image/jpeg';
    if (ext == 'png') return 'image/png';
    return null;
  }

  Future<void> _pickAndShareFromDeviceStorage({bool galleryOnly = false}) async {
    final picked = await FilePicker.platform.pickFiles(
      type: galleryOnly ? FileType.image : FileType.custom,
      allowedExtensions: galleryOnly ? null : const ['pdf', 'jpg', 'jpeg', 'png'],
      withData: true,
    );
    if (picked == null || picked.files.isEmpty) return;
    final file = picked.files.first;
    var bytes = file.bytes;
    if (bytes == null && file.path != null) {
      try {
        bytes = await File(file.path!).readAsBytes();
      } catch (_) {
        bytes = null;
      }
    }
    if (bytes == null || bytes.isEmpty) {
      if (mounted) setState(() => _error = 'Choose a readable PDF, JPEG, or PNG file.');
      return;
    }
    final mime = _sniffDocumentMime(bytes, file.extension);
    if (mime == null) {
      if (mounted) {
        setState(() => _error = 'Only PDF, JPEG, and PNG documents are supported.');
      }
      return;
    }
    if (mounted) {
      setState(() {
        _sending = true;
        _error = null;
      });
    }
    try {
      String? recordId;
      try {
        final created = await widget.api.post(
          'medical-records',
          token: widget.token,
          body: {
            'title': file.name.trim().isEmpty
                ? 'Shared document'
                : file.name.trim().substring(
                    0,
                    file.name.trim().length > 120 ? 120 : file.name.trim().length,
                  ),
            'category': 'other',
            'notes': 'Shared directly in care chat from phone storage.',
          },
        );
        if (created is Map) recordId = created['id']?.toString();
      } on ApiException catch (e) {
        // Doctors cannot call POST /medical-records directly; attach to an existing
        // record in this connection when available.
        if (e.statusCode != 403) rethrow;
        final existing = await widget.api.get(
          'connections/${widget.connectionId}/medical-records',
          token: widget.token,
          query: {'limit': 1},
        );
        if (existing is List && existing.isNotEmpty && existing.first is Map) {
          recordId = (existing.first as Map)['id']?.toString();
        }
      }
      if (recordId == null || recordId.isEmpty) {
        if (mounted) {
          setState(
            () => _error =
                'Ask the patient to create at least one record first before uploading from phone storage.',
          );
        }
        return;
      }
      final uploaded = await widget.api.uploadMedicalDocument(
        medicalRecordId: recordId,
        token: widget.token,
        bytes: bytes,
        filename: file.name,
        contentType: mime,
      );
      if (uploaded is Map && uploaded['id'] != null) {
        await widget.api.post(
          _messagesPath,
          token: widget.token,
          body: {'attachment_document_id': uploaded['id'].toString()},
        );
        await _loadMessages(silent: true);
      }
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Unable to upload and share this document.');
      }
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _attachMedicalDocument() async {
    try {
      final result = await widget.api.get(
        'connections/${widget.connectionId}/documents',
        token: widget.token,
      );
      final documents = (result as List)
          .map((item) => Map<String, dynamic>.from(item as Map))
          .toList();
      if (!mounted) return;
      final selected = await showModalBottomSheet<Map<String, dynamic>>(
        context: context,
        showDragHandle: true,
        builder: (context) => SafeArea(
          child: ListView(
            shrinkWrap: true,
            children: [
              const ListTile(
                leading: Icon(Icons.attachment_rounded),
                title: Text(
                  'Share a document',
                  style: TextStyle(fontWeight: FontWeight.bold),
                ),
                subtitle: Text(
                  'Pick from your phone storage or share an existing app record.',
                ),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const CircleAvatar(
                  child: Icon(Icons.photo_library_outlined, size: 20),
                ),
                title: const Text(
                  'Choose photo from gallery',
                  style: TextStyle(fontWeight: FontWeight.w600),
                ),
                subtitle: const Text('Select JPEG or PNG from Photos / Gallery'),
                trailing: const Icon(Icons.image_outlined, size: 18),
                onTap: () => Navigator.pop(context, const {'_pick_gallery': true}),
              ),
              ListTile(
                leading: const CircleAvatar(
                  child: Icon(Icons.folder_open_rounded, size: 20),
                ),
                title: const Text(
                  'Choose from phone storage',
                  style: TextStyle(fontWeight: FontWeight.w600),
                ),
                subtitle: const Text('Upload PDF, JPEG, or PNG directly'),
                trailing: const Icon(Icons.upload_file_rounded, size: 18),
                onTap: () => Navigator.pop(context, const {'_pick_device': true}),
              ),
              if (documents.isNotEmpty) ...[
                const Divider(height: 1),
                const Padding(
                  padding: EdgeInsets.fromLTRB(16, 10, 16, 4),
                  child: Text(
                    'Existing app records',
                    style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold),
                  ),
                ),
              ],
              ...documents.map((document) {
                final title =
                    document['record_title'] as String? ?? 'Medical document';
                final contentType = document['content_type'] as String?;
                final sizeBytes = document['size_bytes'] as int?;
                final meta = DocumentMeta.from(
                  contentType: contentType,
                  title: title,
                );
                final ext = (contentType ?? '').split('/').last.toUpperCase();
                return ListTile(
                  leading: CircleAvatar(
                    backgroundColor: meta.badgeColor,
                    foregroundColor: meta.badgeTextColor,
                    child: Icon(meta.icon, size: 20),
                  ),
                  title: Text(
                    title,
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                  subtitle: Text(
                    '${meta.label} · ${ext.isEmpty ? 'FILE' : ext} · ${formatDocumentFileSize(sizeBytes)}',
                  ),
                  trailing: const Icon(Icons.send_rounded, size: 18),
                  onTap: () => Navigator.pop(context, document),
                );
              }),
            ],
          ),
        ),
      );
      if (selected == null) return;
      if (selected['_pick_gallery'] == true) {
        await _pickAndShareFromDeviceStorage(galleryOnly: true);
        return;
      }
      if (selected['_pick_device'] == true) {
        await _pickAndShareFromDeviceStorage();
        return;
      }
      await widget.api.post(
        _messagesPath,
        token: widget.token,
        body: {'attachment_document_id': selected['document_id']},
      );
      await _loadMessages(silent: true);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Unable to share this document.');
    }
  }

  Future<void> _openSharedDocument(Map<String, dynamic> message) async {
    final recordId = message['attachment_medical_record_id'] as String?;
    final documentId = message['attachment_document_id'] as String?;
    if (recordId == null || documentId == null) return;
    try {
      final response = await widget.api.post(
        'medical-records/$recordId/documents/$documentId/download-link',
        token: widget.token,
      ) as Map;
      final uri = Uri.tryParse(response['url'] as String? ?? '');
      if (uri == null || uri.scheme != 'https') {
        throw const ApiException('Invalid secure download link.');
      }
      await launchUrl(uri, mode: LaunchMode.externalApplication);
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) {
        setState(() => _error = 'Unable to open the shared document.');
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            CircleAvatar(
              radius: 18,
              backgroundColor: colors.primaryContainer,
              foregroundColor: colors.primary,
              child: Icon(Icons.person_outline_rounded, size: 20),
            ),
            const SizedBox(width: 10),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    widget.peerName,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: const TextStyle(
                      fontSize: 16,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                  Text(
                    'Secure care conversation',
                    style: TextStyle(
                      color: colors.onSurfaceVariant,
                      fontSize: 11,
                      fontWeight: FontWeight.w500,
                    ),
                  ),
                ],
              ),
            ),
          ],
        ),
        actions: [
          IconButton.filledTonal(
            tooltip: 'Refresh messages',
            onPressed: () => _loadMessages(),
            icon: const Icon(Icons.refresh_rounded),
            style: IconButton.styleFrom(
              backgroundColor: colors.primaryContainer,
              foregroundColor: colors.primary,
            ),
          ),
          const SizedBox(width: 8),
        ],
      ),
      body: SafeArea(
        child: Column(
          children: [
            if (_error != null)
              ErrorBanner(message: _error!, onRetry: _loadMessages),
            Expanded(
              child: _loading
                  ? const LoadingState(message: 'Loading conversation')
                  : _messages.isEmpty
                  ? const Center(
                      child: Padding(
                        padding: EdgeInsets.all(24),
                        child: EmptyCard(
                          icon: Icons.forum_outlined,
                          title: 'Start a conversation',
                          subtitle: 'Send a secure message to keep your care team connected.',
                        ),
                      ),
                    )
                  : ListView.builder(
                      reverse: true,
                      padding: const EdgeInsets.fromLTRB(16, 16, 16, 12),
                      itemCount: _messages.length,
                      itemBuilder: (context, index) {
                        final message = _messages[_messages.length - index - 1];
                        final isMine = message['sender_id'] == widget.userId;
                        return _ChatMessageBubble(
                          api: widget.api,
                          token: widget.token,
                          connectionId: widget.connectionId,
                          messageId: message['id'] as String?,
                          isAudioMessage: message['is_audio_message'] == true,
                          body: message['body'] as String? ?? '',
                          hasAttachment:
                              message['attachment_document_id'] != null,
                          attachmentDocumentId:
                              message['attachment_document_id'] as String?,
                          attachmentRecordId:
                              message['attachment_medical_record_id']
                                  as String?,
                          attachmentType:
                              message['attachment_content_type'] as String?,
                          attachmentTitle:
                              message['attachment_record_title'] as String?,
                          attachmentSizeBytes:
                              message['attachment_size_bytes'] as int?,
                          isRead: isMine && message['read_at'] != null,
                          onOpenAttachment:
                              message['attachment_document_id'] == null
                              ? null
                              : () => _openSharedDocument(message),
                          onError: (err) {
                            if (mounted) setState(() => _error = err);
                          },
                          sender: isMine
                              ? 'You'
                              : message['sender_name'] as String? ??
                                    widget.peerName,
                          time: _chatTime(message['created_at']),
                          isMine: isMine,
                          primary: colors.primary,
                        );
                      },
                    ),
            ),
            if (_peerTyping)
              Container(
                alignment: Alignment.centerLeft,
                padding: const EdgeInsets.symmetric(
                  horizontal: 16,
                  vertical: 4,
                ),
                color: colors.surfaceContainerLow,
                child: Row(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    SizedBox(
                      width: 10,
                      height: 10,
                      child: CircularProgressIndicator(
                        strokeWidth: 1.5,
                        color: colors.primary,
                      ),
                    ),
                    const SizedBox(width: 8),
                    Text(
                      '${widget.peerName} is typing…',
                      style: TextStyle(
                        fontSize: 11,
                        color: colors.onSurfaceVariant,
                        fontStyle: FontStyle.italic,
                      ),
                    ),
                  ],
                ),
              ),
            Container(
              padding: const EdgeInsets.fromLTRB(12, 10, 12, 8),
              decoration: BoxDecoration(
                color: colors.surface,
                border: Border(top: BorderSide(color: colors.outlineVariant)),
              ),
              child: _recording
                  ? _buildRecordingComposer(colors)
                  : _buildMessageComposer(colors),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildMessageComposer(ColorScheme colors) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.end,
      children: [
        IconButton.filledTonal(
          tooltip: 'Attach medical record',
          onPressed: _sending ? null : _attachMedicalDocument,
          icon: const Icon(Icons.attach_file_rounded),
        ),
        const SizedBox(width: 4),
        IconButton.filledTonal(
          tooltip: 'Record voice message',
          onPressed: _sending ? null : _toggleRecording,
          icon: const Icon(Icons.mic_rounded),
        ),
        const SizedBox(width: 6),
        Expanded(
          child: TextField(
            controller: _composer,
            minLines: 1,
            maxLines: 4,
            maxLength: 4000,
            textCapitalization: TextCapitalization.sentences,
            decoration: InputDecoration(
              hintText: 'Write a message',
              counterText: '',
              contentPadding: const EdgeInsets.symmetric(
                horizontal: 16,
                vertical: 12,
              ),
              filled: true,
              fillColor: colors.surfaceContainerLow,
              border: OutlineInputBorder(
                borderRadius: BorderRadius.circular(24),
                borderSide: BorderSide.none,
              ),
              enabledBorder: OutlineInputBorder(
                borderRadius: BorderRadius.circular(24),
                borderSide: BorderSide(color: colors.outlineVariant),
              ),
            ),
            onSubmitted: (_) => _sendMessage(),
          ),
        ),
        const SizedBox(width: 8),
        Padding(
          padding: const EdgeInsets.only(bottom: 4),
          child: IconButton.filled(
            tooltip: 'Send message',
            onPressed: _sending ? null : _sendMessage,
            icon: _sending
                ? const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(
                      strokeWidth: 2,
                      color: Colors.white,
                    ),
                  )
                : const Icon(Icons.send_rounded),
          ),
        ),
      ],
    );
  }

  Widget _buildRecordingComposer(ColorScheme colors) {
    final progress =
        (_recordingDuration.inMilliseconds /
                _maxRecordingDuration.inMilliseconds)
            .clamp(0.0, 1.0);

    return Container(
      padding: const EdgeInsets.fromLTRB(6, 8, 8, 8),
      decoration: BoxDecoration(
        color: colors.surfaceContainerLow,
        borderRadius: BorderRadius.circular(24),
        border: Border.all(color: colors.outlineVariant),
      ),
      child: Row(
        children: [
          IconButton(
            tooltip: 'Discard recording',
            onPressed: _sending ? null : () => _finishRecording(send: false),
            style: IconButton.styleFrom(
              foregroundColor: colors.error,
              backgroundColor: colors.errorContainer.withValues(alpha: 0.55),
            ),
            icon: const Icon(Icons.delete_outline_rounded),
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Container(
                      width: 9,
                      height: 9,
                      decoration: BoxDecoration(
                        color: colors.error,
                        shape: BoxShape.circle,
                      ),
                    ),
                    const SizedBox(width: 8),
                    Expanded(
                      child: Text(
                        'Recording voice message',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(
                          color: colors.onSurface,
                          fontWeight: FontWeight.w600,
                          fontSize: 13,
                        ),
                      ),
                    ),
                    const SizedBox(width: 8),
                    Text(
                      _recordingTime,
                      style: TextStyle(
                        color: colors.error,
                        fontFeatures: const [FontFeature.tabularFigures()],
                        fontWeight: FontWeight.w700,
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 9),
                Semantics(
                  label: 'Recording limit progress',
                  child: ClipRRect(
                    borderRadius: BorderRadius.circular(99),
                    child: LinearProgressIndicator(
                      value: progress,
                      minHeight: 4,
                      backgroundColor: colors.outlineVariant,
                      valueColor: AlwaysStoppedAnimation<Color>(colors.error),
                    ),
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  'Up to 3 minutes',
                  style: TextStyle(
                    color: colors.onSurfaceVariant,
                    fontSize: 10,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 10),
          IconButton.filled(
            tooltip: 'Send voice message',
            onPressed: _sending ? null : () => _finishRecording(send: true),
            icon: _sending
                ? const SizedBox(
                    width: 18,
                    height: 18,
                    child: CircularProgressIndicator(
                      strokeWidth: 2,
                      color: Colors.white,
                    ),
                  )
                : const Icon(Icons.send_rounded),
          ),
        ],
      ),
    );
  }
}

class _ChatMessageBubble extends StatelessWidget {
  const _ChatMessageBubble({
    required this.api,
    required this.token,
    this.connectionId,
    this.messageId,
    this.isAudioMessage = false,
    required this.body,
    required this.hasAttachment,
    this.attachmentDocumentId,
    this.attachmentRecordId,
    this.attachmentType,
    this.attachmentTitle,
    this.attachmentSizeBytes,
    required this.isRead,
    this.onOpenAttachment,
    this.onError,
    required this.sender,
    required this.time,
    required this.isMine,
    required this.primary,
  });

  final MedConnectApi api;
  final String token;
  final String? connectionId;
  final String? messageId;
  final bool isAudioMessage;
  final String body;
  final bool hasAttachment;
  final String? attachmentDocumentId;
  final String? attachmentRecordId;
  final String? attachmentType;
  final String? attachmentTitle;
  final int? attachmentSizeBytes;
  final bool isRead;
  final VoidCallback? onOpenAttachment;
  final ValueChanged<String>? onError;
  final String sender;
  final String time;
  final bool isMine;
  final Color primary;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final color = isMine ? primary : scheme.surfaceContainerHighest;
    final textColor = isMine ? scheme.onPrimary : scheme.onSurface;
    return Align(
      alignment: isMine ? Alignment.centerRight : Alignment.centerLeft,
      child: Container(
        constraints: BoxConstraints(
          maxWidth: MediaQuery.sizeOf(context).width * .78,
        ),
        margin: const EdgeInsets.only(bottom: 10),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: color,
          borderRadius: BorderRadius.only(
            topLeft: const Radius.circular(18),
            topRight: const Radius.circular(18),
            bottomLeft: Radius.circular(isMine ? 18 : 4),
            bottomRight: Radius.circular(isMine ? 4 : 18),
          ),
          border: isMine ? null : Border.all(color: scheme.outline),
          boxShadow: [
            BoxShadow(
              color: scheme.shadow.withValues(alpha: .06),
              blurRadius: 8,
              offset: const Offset(0, 3),
            ),
          ],
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              sender,
              style: TextStyle(
                color: textColor.withValues(alpha: .78),
                fontSize: 11,
                fontWeight: FontWeight.w700,
              ),
            ),
            const SizedBox(height: 3),
            if (isAudioMessage && connectionId != null && messageId != null)
              _AudioMessagePlayer(
                api: api,
                token: token,
                connectionId: connectionId!,
                messageId: messageId!,
                label: body.isNotEmpty ? body : 'Voice message',
                textColor: textColor,
                onError: onError,
              )
            else if (body.isNotEmpty)
              Text(body, style: TextStyle(color: textColor, height: 1.35)),
            if (hasAttachment && attachmentDocumentId != null) ...[
              ChatDocumentPreviewTile(
                api: api,
                token: token,
                recordId: attachmentRecordId,
                documentId: attachmentDocumentId!,
                contentType: attachmentType,
                title: attachmentTitle,
                sizeBytes: attachmentSizeBytes,
                isMine: isMine,
                onError: onError,
              ),
            ] else if (hasAttachment) ...[
              if (body.isNotEmpty) const SizedBox(height: 6),
              InkWell(
                onTap: onOpenAttachment,
                borderRadius: BorderRadius.circular(8),
                child: Padding(
                  padding: const EdgeInsets.symmetric(vertical: 3),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(
                        Icons.attach_file_rounded,
                        size: 16,
                        color: textColor,
                      ),
                      const SizedBox(width: 4),
                      Text(
                        'Open medical document${attachmentType == null ? '' : ' · $attachmentType'}',
                        style: TextStyle(color: textColor, fontSize: 12),
                      ),
                    ],
                  ),
                ),
              ),
            ],
            const SizedBox(height: 4),
            Align(
              alignment: Alignment.bottomRight,
              child: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(
                    time,
                    style: TextStyle(
                      color: textColor.withValues(alpha: .72),
                      fontSize: 10,
                    ),
                  ),
                  if (isMine) ...[
                    const SizedBox(width: 4),
                    Icon(
                      isRead ? Icons.done_all_rounded : Icons.check_rounded,
                      size: 14,
                      color: isRead
                          ? Colors.lightBlueAccent
                          : textColor.withValues(alpha: .65),
                    ),
                  ],
                ],
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _AudioMessagePlayer extends StatefulWidget {
  const _AudioMessagePlayer({
    required this.api,
    required this.token,
    required this.connectionId,
    required this.messageId,
    required this.label,
    required this.textColor,
    this.onError,
  });

  final MedConnectApi api;
  final String token;
  final String connectionId;
  final String messageId;
  final String label;
  final Color textColor;
  final ValueChanged<String>? onError;

  @override
  State<_AudioMessagePlayer> createState() => _AudioMessagePlayerState();
}

class _AudioMessagePlayerState extends State<_AudioMessagePlayer> {
  VideoPlayerController? _controller;
  bool _loading = false;
  bool _playing = false;

  @override
  void dispose() {
    _controller?.dispose();
    super.dispose();
  }

  Future<void> _togglePlay() async {
    if (_loading) return;
    if (_controller == null) {
      setState(() => _loading = true);
      try {
        final uri = Uri.parse(
          '${widget.api.baseUrl}connections/${Uri.encodeComponent(widget.connectionId)}/audio-messages/${Uri.encodeComponent(widget.messageId)}',
        );
        final ctrl = VideoPlayerController.networkUrl(
          uri,
          httpHeaders: {'Authorization': 'Bearer ${widget.token}'},
        );
        await ctrl.initialize();
        ctrl.addListener(() {
          if (!mounted) return;
          final playing = ctrl.value.isPlaying;
          if (playing != _playing) {
            setState(() => _playing = playing);
          }
        });
        _controller = ctrl;
        await ctrl.play();
      } catch (_) {
        widget.onError?.call('Unable to play audio message.');
      } finally {
        if (mounted) setState(() => _loading = false);
      }
      return;
    }

    if (_controller!.value.isPlaying) {
      await _controller!.pause();
    } else {
      await _controller!.play();
    }
  }

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: _togglePlay,
      borderRadius: BorderRadius.circular(10),
      child: Padding(
        padding: const EdgeInsets.symmetric(vertical: 4),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            _loading
                ? SizedBox.square(
                    dimension: 20,
                    child: CircularProgressIndicator(
                      strokeWidth: 2,
                      color: widget.textColor,
                    ),
                  )
                : Icon(
                    _playing
                        ? Icons.pause_circle_filled_rounded
                        : Icons.play_circle_filled_rounded,
                    size: 28,
                    color: widget.textColor,
                  ),
            const SizedBox(width: 8),
            Icon(
              Icons.graphic_eq_rounded,
              size: 18,
              color: widget.textColor.withValues(alpha: 0.8),
            ),
            const SizedBox(width: 6),
            Flexible(
              child: Text(
                widget.label,
                style: TextStyle(
                  color: widget.textColor,
                  fontWeight: FontWeight.w600,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }
}

String _chatTime(dynamic value) {
  if (value is! String) return '';
  final parsed = DateTime.tryParse(value)?.toLocal();
  if (parsed == null) return '';
  final hour = parsed.hour.toString().padLeft(2, '0');
  final minute = parsed.minute.toString().padLeft(2, '0');
  return '$hour:$minute';
}
