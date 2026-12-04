import 'package:flutter/material.dart';

import '../../widgets/shared_widgets.dart';

/// An interactive banner highlighting the user's next upcoming appointment.
class UpcomingAppointmentBanner extends StatelessWidget {
  const UpcomingAppointmentBanner({
    required this.appointment,
    required this.onJoinVideoCall,
    required this.onReschedule,
    this.isDoctor = false,
    super.key,
  });

  final Map<String, dynamic> appointment;
  final VoidCallback onJoinVideoCall;
  final VoidCallback onReschedule;
  final bool isDoctor;

  String _formatCountdown(DateTime startsAt) {
    final now = DateTime.now();
    final difference = startsAt.difference(now);

    if (difference.isNegative) {
      return 'Happening now';
    }
    if (difference.inDays == 0) {
      if (difference.inHours == 0) {
        return 'In ${difference.inMinutes} mins';
      }
      return 'Today in ${difference.inHours}h';
    }
    if (difference.inDays == 1) {
      return 'Tomorrow';
    }
    return 'In ${difference.inDays} days';
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final startsAtStr = appointment['starts_at'] as String?;
    final startsAt = startsAtStr != null ? DateTime.tryParse(startsAtStr)?.toLocal() : null;
    final otherName = (isDoctor
            ? appointment['patient_name']
            : appointment['doctor_name']) as String? ??
        (isDoctor ? 'Patient' : 'Doctor');
    final specialty = appointment['specialty'] as String?;

    return Container(
      margin: const EdgeInsets.only(bottom: 16),
      decoration: BoxDecoration(
        gradient: LinearGradient(
          colors: [
            colors.primaryContainer.withValues(alpha: 0.7),
            colors.primaryContainer.withValues(alpha: 0.3),
          ],
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(16),
        border: Border.all(color: colors.primary.withValues(alpha: 0.3)),
      ),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                  decoration: BoxDecoration(
                    color: colors.primary,
                    borderRadius: BorderRadius.circular(8),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(Icons.event_available_rounded, size: 14, color: Colors.white),
                      const SizedBox(width: 4),
                      Text(
                        startsAt != null ? _formatCountdown(startsAt) : 'Upcoming',
                        style: const TextStyle(
                          color: Colors.white,
                          fontSize: 11,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                    ],
                  ),
                ),
                const Spacer(),
                Text(
                  startsAtStr != null ? formatAppointmentTime(startsAtStr) : '',
                  style: theme.textTheme.bodySmall?.copyWith(
                    fontWeight: FontWeight.w600,
                    color: colors.onSurfaceVariant,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Row(
              children: [
                CircleAvatar(
                  radius: 20,
                  backgroundColor: colors.primary.withValues(alpha: 0.15),
                  foregroundColor: colors.primary,
                  child: Icon(
                    isDoctor ? Icons.person_rounded : Icons.medical_services_rounded,
                    size: 20,
                  ),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        otherName,
                        style: theme.textTheme.titleMedium?.copyWith(
                          fontWeight: FontWeight.bold,
                        ),
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                      ),
                      if (specialty != null && specialty.isNotEmpty)
                        Text(
                          specialty,
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: colors.onSurfaceVariant,
                          ),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                        ),
                    ],
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Wrap(
              alignment: WrapAlignment.end,
              spacing: 8,
              runSpacing: 4,
              children: [
                TextButton.icon(
                  onPressed: onReschedule,
                  icon: const Icon(Icons.calendar_month_outlined, size: 16),
                  label: const Text('Change time'),
                ),
                FilledButton.icon(
                  onPressed: onJoinVideoCall,
                  icon: const Icon(Icons.video_call_rounded, size: 18),
                  label: const Text('Join Call'),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}
