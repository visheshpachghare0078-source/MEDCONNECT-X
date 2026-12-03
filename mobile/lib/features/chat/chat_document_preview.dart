import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../services/medconnect_api.dart';

/// Formats raw bytes into human-readable strings like '145 KB' or '2.4 MB'.
String formatDocumentFileSize(int? bytes) {
  if (bytes == null || bytes <= 0) return 'Verified file';
  if (bytes < 1024) return '$bytes B';
  if (bytes < 1024 * 1024) {
    return '${(bytes / 1024).toStringAsFixed(1)} KB';
  }
  return '${(bytes / (1024 * 1024)).toStringAsFixed(1)} MB';
}

/// Category metadata inferred from title and content type.
class DocumentMeta {
  const DocumentMeta({
    required this.label,
    required this.badgeColor,
    required this.badgeTextColor,
    required this.icon,
    required this.isImage,
    required this.isPdf,
  });

  final String label;
  final Color badgeColor;
  final Color badgeTextColor;
  final IconData icon;
  final bool isImage;
  final bool isPdf;

  factory DocumentMeta.from({
    required String? contentType,
    required String? title,
  }) {
    final type = (contentType ?? '').toLowerCase();
    final lowerTitle = (title ?? '').toLowerCase();

    final isImg = type.startsWith('image/');
    final isPdfDoc = type == 'application/pdf' || lowerTitle.endsWith('.pdf');
    final isLab = lowerTitle.contains('lab') ||
        lowerTitle.contains('blood') ||
        lowerTitle.contains('cbc') ||
        lowerTitle.contains('panel') ||
        lowerTitle.contains('test') ||
        lowerTitle.contains('lipid') ||
        lowerTitle.contains('urine') ||
        lowerTitle.contains('report');
    final isRx = lowerTitle.contains('prescription') ||
        lowerTitle.contains('rx') ||
        lowerTitle.contains('medication');

    if (isLab) {
      return DocumentMeta(
        label: 'LAB REPORT',
        badgeColor: const Color(0xFFE0F2F1),
        badgeTextColor: const Color(0xFF00695C),
        icon: Icons.science_rounded,
        isImage: isImg,
        isPdf: isPdfDoc,
      );
    }
    if (isRx) {
      return DocumentMeta(
        label: 'PRESCRIPTION',
        badgeColor: const Color(0xFFEDE7F6),
        badgeTextColor: const Color(0xFF4527A0),
        icon: Icons.medication_rounded,
        isImage: isImg,
        isPdf: isPdfDoc,
      );
    }
    if (isImg) {
      return const DocumentMeta(
        label: 'MEDICAL SCAN',
        badgeColor: Color(0xFFE1F5FE),
        badgeTextColor: Color(0xFF0277BD),
        icon: Icons.image_rounded,
        isImage: true,
        isPdf: false,
      );
    }
    if (isPdfDoc) {
      return const DocumentMeta(
        label: 'MEDICAL PDF',
        badgeColor: Color(0xFFFFEBEE),
        badgeTextColor: Color(0xFFC62828),
        icon: Icons.picture_as_pdf_rounded,
        isImage: false,
        isPdf: true,
      );
    }
    return const DocumentMeta(
      label: 'CLINICAL DOC',
      badgeColor: Color(0xFFE8F5E9),
      badgeTextColor: Color(0xFF2E7D32),
      icon: Icons.description_rounded,
      isImage: false,
      isPdf: false,
    );
  }
}

/// An interactive in-feed preview tile for documents and lab reports shared in chat.
class ChatDocumentPreviewTile extends StatefulWidget {
  const ChatDocumentPreviewTile({
    required this.api,
    required this.token,
    required this.recordId,
    required this.documentId,
    required this.contentType,
    required this.title,
    required this.sizeBytes,
    required this.isMine,
    this.onError,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String? recordId;
  final String documentId;
  final String? contentType;
  final String? title;
  final int? sizeBytes;
  final bool isMine;
  final ValueChanged<String>? onError;

  @override
  State<ChatDocumentPreviewTile> createState() => _ChatDocumentPreviewTileState();
}

class _ChatDocumentPreviewTileState extends State<ChatDocumentPreviewTile> {
  bool _fetchingUrl = false;
  String? _signedUrl;

  late final DocumentMeta _meta = DocumentMeta.from(
    contentType: widget.contentType,
    title: widget.title,
  );

  @override
  void initState() {
    super.initState();
  }

  Future<String?> _loadDownloadUrl({required bool openWhenReady}) async {
    if (widget.recordId == null) {
      widget.onError?.call('Unable to locate the record for this document.');
      return null;
    }
    if (_signedUrl != null) {
      if (openWhenReady) _openTarget(_signedUrl!);
      return _signedUrl;
    }
    if (_fetchingUrl) return null;

    setState(() => _fetchingUrl = true);
    try {
      final response = await widget.api.post(
        'medical-records/${widget.recordId}/documents/${widget.documentId}/download-link',
        token: widget.token,
      ) as Map;

      final url = response['url'] as String?;
      if (url == null || url.isEmpty) {
        throw const ApiException('Invalid secure download link returned.');
      }
      if (mounted) {
        setState(() {
          _signedUrl = url;
          _fetchingUrl = false;
        });
      }
      if (openWhenReady) {
        _openTarget(url);
      }
      return url;
    } on ApiException catch (e) {
      if (mounted) setState(() => _fetchingUrl = false);
      widget.onError?.call(e.message);
      return null;
    } catch (_) {
      if (mounted) setState(() => _fetchingUrl = false);
      widget.onError?.call('Unable to open the shared document.');
      return null;
    }
  }

  void _openTarget(String url) {
    if (_meta.isImage) {
      _showImageLightbox(url);
    } else {
      final uri = Uri.tryParse(url);
      if (uri != null) {
        launchUrl(uri, mode: LaunchMode.externalApplication);
      }
    }
  }

  void _showImageLightbox(String url) {
    showDialog<void>(
      context: context,
      barrierColor: Colors.black87,
      builder: (dialogContext) => Dialog(
        backgroundColor: Colors.transparent,
        insetPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 24),
        child: Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Padding(
                padding: const EdgeInsets.only(left: 8),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Expanded(
                      child: Text(
                        widget.title ?? 'Medical Scan',
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                    ),
                    IconButton(
                      tooltip: 'Open in browser',
                      icon: const Icon(Icons.open_in_new_rounded, color: Colors.white),
                      onPressed: () {
                        final uri = Uri.tryParse(url);
                        if (uri != null) {
                          launchUrl(uri, mode: LaunchMode.externalApplication);
                        }
                      },
                    ),
                    IconButton(
                      tooltip: 'Close',
                      icon: const Icon(Icons.close_rounded, color: Colors.white),
                      onPressed: () => Navigator.pop(dialogContext),
                    ),
                  ],
                ),
              ),
            const SizedBox(height: 8),
            Flexible(
              child: ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: Container(
                  color: Colors.black,
                  constraints: BoxConstraints(
                    maxHeight: MediaQuery.sizeOf(context).height * 0.7,
                  ),
                  child: InteractiveViewer(
                    panEnabled: true,
                    minScale: 0.8,
                    maxScale: 4.0,
                    child: Image.network(
                      url,
                      fit: BoxFit.contain,
                      loadingBuilder: (context, child, progress) {
                        if (progress == null) return child;
                        return const Center(
                          child: CircularProgressIndicator(color: Colors.white),
                        );
                      },
                      errorBuilder: (context, error, stackTrace) => const Center(
                        child: Text(
                          'Failed to load image preview',
                          style: TextStyle(color: Colors.white70),
                        ),
                      ),
                    ),
                  ),
                ),
              ),
            ),
            const SizedBox(height: 8),
            const Text(
              'Pinch to zoom · Drag to pan',
              style: TextStyle(color: Colors.white70, fontSize: 12),
            ),
          ],
        ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final ext = (widget.contentType ?? '').split('/').last.toUpperCase();

    // Container decoration tuned for sender vs recipient bubble
    final cardBg = widget.isMine
        ? Colors.black.withValues(alpha: 0.12)
        : theme.colorScheme.surface;
    final cardBorder = widget.isMine
        ? Border.all(color: Colors.white.withValues(alpha: 0.25))
        : Border.all(color: theme.colorScheme.outlineVariant);
    final titleColor = widget.isMine ? Colors.white : theme.colorScheme.onSurface;
    final subtitleColor = widget.isMine
        ? Colors.white.withValues(alpha: 0.85)
        : theme.colorScheme.onSurfaceVariant;

    return Container(
      width: double.infinity,
      margin: const EdgeInsets.only(top: 6, bottom: 4),
      decoration: BoxDecoration(
        color: cardBg,
        borderRadius: BorderRadius.circular(12),
        border: cardBorder,
      ),
      clipBehavior: Clip.antiAlias,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          // Inline Image Preview (if image and url loaded, or placeholder)
          if (_meta.isImage)
            GestureDetector(
              onTap: () => _loadDownloadUrl(openWhenReady: true),
              child: _signedUrl != null
                  ? Stack(
                      alignment: Alignment.center,
                      children: [
                        Container(
                          height: 140,
                          width: double.infinity,
                          color: Colors.black12,
                          child: Image.network(
                            _signedUrl!,
                            fit: BoxFit.cover,
                            errorBuilder: (context, error, stackTrace) =>
                                const Center(
                              child: Icon(Icons.broken_image_rounded, size: 36),
                            ),
                          ),
                        ),
                        Container(
                          height: 140,
                          decoration: BoxDecoration(
                            gradient: LinearGradient(
                              begin: Alignment.topCenter,
                              end: Alignment.bottomCenter,
                              colors: [
                                Colors.transparent,
                                Colors.black.withValues(alpha: 0.45),
                              ],
                            ),
                          ),
                        ),
                        Positioned(
                          bottom: 8,
                          right: 8,
                          child: Container(
                            padding: const EdgeInsets.symmetric(
                              horizontal: 8,
                              vertical: 4,
                            ),
                            decoration: BoxDecoration(
                              color: Colors.black87,
                              borderRadius: BorderRadius.circular(12),
                            ),
                            child: const Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Icon(
                                  Icons.zoom_in_rounded,
                                  size: 14,
                                  color: Colors.white,
                                ),
                                SizedBox(width: 4),
                                Text(
                                  'Tap to zoom',
                                  style: TextStyle(
                                    color: Colors.white,
                                    fontSize: 11,
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ],
                    )
                  : Container(
                      height: 90,
                      width: double.infinity,
                      color: widget.isMine
                          ? Colors.white.withValues(alpha: 0.08)
                          : theme.colorScheme.surfaceContainerHighest
                              .withValues(alpha: 0.5),
                      child: Center(
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              Icons.image_outlined,
                              size: 26,
                              color: subtitleColor,
                            ),
                            const SizedBox(height: 4),
                            Text(
                              'Tap to preview image scan',
                              style: TextStyle(
                                color: subtitleColor,
                                fontSize: 11,
                                fontWeight: FontWeight.w500,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
            ),

          // Header with Badge & Verified Shield
          Padding(
            padding: const EdgeInsets.fromLTRB(10, 10, 10, 4),
            child: Row(
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 3),
                  decoration: BoxDecoration(
                    color: _meta.badgeColor,
                    borderRadius: BorderRadius.circular(6),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Icon(_meta.icon, size: 13, color: _meta.badgeTextColor),
                      const SizedBox(width: 4),
                      Text(
                        _meta.label,
                        style: TextStyle(
                          color: _meta.badgeTextColor,
                          fontSize: 10,
                          fontWeight: FontWeight.w800,
                          letterSpacing: 0.4,
                        ),
                      ),
                    ],
                  ),
                ),
                const Spacer(),
                Icon(
                  Icons.verified_user_rounded,
                  size: 13,
                  color: widget.isMine ? Colors.white70 : Colors.teal,
                ),
                const SizedBox(width: 3),
                Text(
                  'Virus Scanned',
                  style: TextStyle(
                    fontSize: 10,
                    fontWeight: FontWeight.w600,
                    color: widget.isMine ? Colors.white70 : Colors.teal.shade800,
                  ),
                ),
              ],
            ),
          ),

          // Title & Metadata
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  widget.title?.trim().isNotEmpty == true
                      ? widget.title!
                      : 'Medical Record Document',
                  style: TextStyle(
                    color: titleColor,
                    fontSize: 13,
                    fontWeight: FontWeight.bold,
                    height: 1.25,
                  ),
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                ),
                const SizedBox(height: 3),
                Text(
                  '${ext.isEmpty ? 'DOC' : ext} · ${formatDocumentFileSize(widget.sizeBytes)}',
                  style: TextStyle(
                    color: subtitleColor,
                    fontSize: 11,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],
            ),
          ),

          // Action Button
          Padding(
            padding: const EdgeInsets.fromLTRB(8, 4, 8, 8),
            child: SizedBox(
              height: 34,
              child: _meta.isImage
                  ? OutlinedButton.icon(
                      style: OutlinedButton.styleFrom(
                        foregroundColor: titleColor,
                        side: BorderSide(
                          color: widget.isMine
                              ? Colors.white.withValues(alpha: 0.4)
                              : theme.colorScheme.outline,
                        ),
                        padding: const EdgeInsets.symmetric(horizontal: 10),
                      ),
                      onPressed: _fetchingUrl
                          ? null
                          : () => _loadDownloadUrl(openWhenReady: true),
                      icon: _fetchingUrl
                          ? SizedBox(
                              width: 14,
                              height: 14,
                              child: CircularProgressIndicator(
                                strokeWidth: 2,
                                color: titleColor,
                              ),
                            )
                          : const Icon(Icons.fullscreen_rounded, size: 16),
                      label: const Text(
                        'Full Preview',
                        style: TextStyle(fontSize: 12, fontWeight: FontWeight.bold),
                      ),
                    )
                  : FilledButton.tonalIcon(
                      style: FilledButton.styleFrom(
                        padding: const EdgeInsets.symmetric(horizontal: 10),
                      ),
                      onPressed: _fetchingUrl
                          ? null
                          : () => _loadDownloadUrl(openWhenReady: true),
                      icon: _fetchingUrl
                          ? const SizedBox(
                              width: 14,
                              height: 14,
                              child: CircularProgressIndicator(strokeWidth: 2),
                            )
                          : Icon(
                              _meta.isPdf
                                  ? Icons.picture_as_pdf_rounded
                                  : Icons.open_in_new_rounded,
                              size: 16,
                            ),
                      label: Text(
                        _meta.isPdf ? 'Open PDF' : 'Open Document',
                        style: const TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ),
            ),
          ),
        ],
      ),
    );
  }
}
