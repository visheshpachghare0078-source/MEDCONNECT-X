import 'package:flutter/material.dart';

import '../../widgets/profile_photo_avatar.dart';
import '../../widgets/shared_widgets.dart';

/// Opens the doctor profile preview bottom sheet.
Future<void> showDoctorProfileModal({
  required BuildContext context,
  required Map<String, dynamic> doctor,
  String? connectionStatus,
  VoidCallback? onRequestConnection,
  VoidCallback? onBookAppointment,
  VoidCallback? onOpenChat,
}) {
  return showModalBottomSheet<void>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
    ),
    builder: (modalContext) => DoctorProfileModal(
      doctor: doctor,
      connectionStatus: connectionStatus,
      onRequestConnection: onRequestConnection,
      onBookAppointment: onBookAppointment,
      onOpenChat: onOpenChat,
    ),
  );
}

class DoctorProfileModal extends StatelessWidget {
  const DoctorProfileModal({
    required this.doctor,
    this.connectionStatus,
    this.onRequestConnection,
    this.onBookAppointment,
    this.onOpenChat,
    super.key,
  });

  final Map<String, dynamic> doctor;
  final String? connectionStatus;
  final VoidCallback? onRequestConnection;
  final VoidCallback? onBookAppointment;
  final VoidCallback? onOpenChat;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final id = (doctor['doctor_id'] as String?) ?? '';
    final name = (doctor['name'] as String?) ?? 'Doctor';
    final specialty = (doctor['specialty'] as String?) ?? 'Verified Specialist';
    final bio = (doctor['bio'] as String?)?.trim();
    final photoUrl = doctor['photo_url'] as String?;
    final rating = doctor['average_rating'] as num?;
    final reviewCount = doctor['review_count'] as int? ?? 0;
    final isConnected = connectionStatus == 'accepted';
    final isPending = connectionStatus == 'pending';

    return DraggableScrollableSheet(
      initialChildSize: 0.65,
      minChildSize: 0.4,
      maxChildSize: 0.9,
      expand: false,
      builder: (context, scrollController) {
        return Container(
          decoration: BoxDecoration(
            color: colors.surface,
            borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
          ),
          child: Column(
            children: [
              // Handle
              Container(
                margin: const EdgeInsets.only(top: 12, bottom: 8),
                width: 44,
                height: 4,
                decoration: BoxDecoration(
                  color: colors.onSurfaceVariant.withValues(alpha: 0.4),
                  borderRadius: BorderRadius.circular(2),
                ),
              ),

              // Content
              Expanded(
                child: ListView(
                  controller: scrollController,
                  padding: const EdgeInsets.fromLTRB(20, 8, 20, 24),
                  children: [
                    // Header Card
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        ProfilePhotoAvatar(
                          userId: id,
                          imageUrl: photoUrl,
                          radius: 36,
                          fallbackLabel: firstCharacter(name),
                        ),
                        const SizedBox(width: 16),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                name,
                                style: theme.textTheme.titleLarge?.copyWith(
                                  fontWeight: FontWeight.bold,
                                ),
                              ),
                              const SizedBox(height: 4),
                              Text(
                                specialty,
                                style: theme.textTheme.titleSmall?.copyWith(
                                  color: colors.primary,
                                  fontWeight: FontWeight.w600,
                                ),
                              ),
                              const SizedBox(height: 6),
                              Row(
                                children: [
                                  const VerifiedLabel(),
                                  if (rating != null && reviewCount > 0) ...[
                                    const SizedBox(width: 8),
                                    Text(
                                      '★ ${rating.toStringAsFixed(1)} ($reviewCount)',
                                      style: TextStyle(
                                        fontSize: 12,
                                        fontWeight: FontWeight.w600,
                                        color: colors.onSurfaceVariant,
                                      ),
                                    ),
                                  ],
                                ],
                              ),
                            ],
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 20),

                    // Feature highlights row
                    Row(
                      children: [
                        Expanded(
                          child: _buildInfoTile(
                            icon: Icons.timer_outlined,
                            title: '60 Min',
                            subtitle: 'Consultation',
                            context: context,
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: _buildInfoTile(
                            icon: Icons.video_camera_front_outlined,
                            title: 'HD Video',
                            subtitle: 'ZEGO Encrypted',
                            context: context,
                          ),
                        ),
                        const SizedBox(width: 10),
                        Expanded(
                          child: _buildInfoTile(
                            icon: Icons.verified_user_outlined,
                            title: 'Verified',
                            subtitle: 'Medical Board',
                            context: context,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: 20),

                    // Bio section
                    if (bio != null && bio.isNotEmpty) ...[
                      Text(
                        'About Doctor',
                        style: theme.textTheme.titleSmall?.copyWith(
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      const SizedBox(height: 8),
                      Text(
                        bio,
                        style: theme.textTheme.bodyMedium?.copyWith(
                          color: colors.onSurfaceVariant,
                          height: 1.5,
                        ),
                      ),
                      const SizedBox(height: 20),
                    ],

                    // Care Privacy Notice
                    Container(
                      padding: const EdgeInsets.all(12),
                      decoration: BoxDecoration(
                        color: colors.surfaceContainerHighest.withValues(alpha: 0.5),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(color: colors.outlineVariant.withValues(alpha: 0.5)),
                      ),
                      child: Row(
                        children: [
                          Icon(Icons.shield_outlined, size: 20, color: colors.primary),
                          const SizedBox(width: 10),
                          Expanded(
                            child: Text(
                              'Care connections require doctor confirmation. Medical records and messaging remain private and encrypted.',
                              style: TextStyle(
                                fontSize: 11,
                                color: colors.onSurfaceVariant,
                                height: 1.4,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 24),

                    // Actions
                    if (isConnected) ...[
                      FilledButton.icon(
                        icon: const Icon(Icons.calendar_today_rounded),
                        label: const Text('Schedule Appointment'),
                        onPressed: () {
                          Navigator.pop(context);
                          onBookAppointment?.call();
                        },
                      ),
                      const SizedBox(height: 10),
                      OutlinedButton.icon(
                        icon: const Icon(Icons.chat_bubble_outline_rounded),
                        label: const Text('Send Message'),
                        onPressed: () {
                          Navigator.pop(context);
                          onOpenChat?.call();
                        },
                      ),
                    ] else if (isPending) ...[
                      FilledButton.tonalIcon(
                        icon: const Icon(Icons.hourglass_top_rounded),
                        label: const Text('Connection Request Pending'),
                        onPressed: null,
                      ),
                    ] else ...[
                      FilledButton.icon(
                        icon: const Icon(Icons.person_add_rounded),
                        label: const Text('Request Care Connection'),
                        onPressed: () {
                          Navigator.pop(context);
                          onRequestConnection?.call();
                        },
                      ),
                    ],
                  ],
                ),
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _buildInfoTile({
    required IconData icon,
    required String title,
    required String subtitle,
    required BuildContext context,
  }) {
    final colors = Theme.of(context).colorScheme;
    return Container(
      padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 8),
      decoration: BoxDecoration(
        color: colors.surfaceContainerLowest,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: colors.outlineVariant.withValues(alpha: 0.5)),
      ),
      child: Column(
        children: [
          Icon(icon, size: 22, color: colors.primary),
          const SizedBox(height: 6),
          Text(
            title,
            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 13),
          ),
          const SizedBox(height: 2),
          Text(
            subtitle,
            style: TextStyle(fontSize: 10, color: colors.onSurfaceVariant),
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
          ),
        ],
      ),
    );
  }
}
