import 'package:flutter/material.dart';

/// Opens the appointment cancellation confirmation modal and returns the cancellation reason.
Future<String?> showAppointmentCancellationModal({
  required BuildContext context,
  required String doctorOrPatientName,
  required String appointmentTime,
}) {
  return showModalBottomSheet<String>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
    ),
    builder: (modalContext) => AppointmentCancellationModal(
      doctorOrPatientName: doctorOrPatientName,
      appointmentTime: appointmentTime,
    ),
  );
}

class AppointmentCancellationModal extends StatefulWidget {
  const AppointmentCancellationModal({
    required this.doctorOrPatientName,
    required this.appointmentTime,
    super.key,
  });

  final String doctorOrPatientName;
  final String appointmentTime;

  @override
  State<AppointmentCancellationModal> createState() =>
      _AppointmentCancellationModalState();
}

class _AppointmentCancellationModalState
    extends State<AppointmentCancellationModal> {
  String _selectedReason = 'Schedule conflict';
  final _customReasonController = TextEditingController();

  static const List<String> _reasons = [
    'Schedule conflict',
    'Personal emergency',
    'Health issue resolved',
    'Doctor asked to reschedule',
    'Other reason',
  ];

  @override
  void dispose() {
    _customReasonController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final isOther = _selectedReason == 'Other reason';

    return SafeArea(
      child: Padding(
        padding: EdgeInsets.only(
          left: 20,
          right: 20,
          top: 16,
          bottom: MediaQuery.of(context).viewInsets.bottom + 20,
        ),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Center(
                child: Container(
                  width: 44,
                  height: 4,
                  decoration: BoxDecoration(
                    color: colors.onSurfaceVariant.withValues(alpha: 0.4),
                    borderRadius: BorderRadius.circular(2),
                  ),
                ),
              ),
              const SizedBox(height: 16),
              Row(
                children: [
                  CircleAvatar(
                    backgroundColor: colors.errorContainer,
                    foregroundColor: colors.error,
                    child: const Icon(Icons.event_busy_rounded),
                  ),
                  const SizedBox(width: 14),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          'Cancel Appointment',
                          style: theme.textTheme.titleMedium?.copyWith(
                            fontWeight: FontWeight.bold,
                          ),
                        ),
                        Text(
                          '${widget.doctorOrPatientName} · ${widget.appointmentTime}',
                          style: theme.textTheme.bodySmall?.copyWith(
                            color: colors.onSurfaceVariant,
                          ),
                        ),
                      ],
                    ),
                  ),
                ],
              ),
              const SizedBox(height: 18),
              Text(
                'Please select a reason for cancellation:',
                style: theme.textTheme.labelMedium?.copyWith(
                  fontWeight: FontWeight.w600,
                ),
              ),
              const SizedBox(height: 8),
              ..._reasons.map((reason) {
                final isSelected = _selectedReason == reason;
                return InkWell(
                  onTap: () => setState(() => _selectedReason = reason),
                  borderRadius: BorderRadius.circular(8),
                  child: Padding(
                    padding:
                        const EdgeInsets.symmetric(vertical: 8, horizontal: 4),
                    child: Row(
                      children: [
                        Icon(
                          isSelected
                              ? Icons.radio_button_checked_rounded
                              : Icons.radio_button_off_rounded,
                          size: 20,
                          color: isSelected
                              ? colors.error
                              : colors.onSurfaceVariant,
                        ),
                        const SizedBox(width: 12),
                        Text(
                          reason,
                          style: TextStyle(
                            fontSize: 14,
                            fontWeight: isSelected
                                ? FontWeight.w600
                                : FontWeight.normal,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              }),
              if (isOther) ...[
                const SizedBox(height: 8),
                TextField(
                  controller: _customReasonController,
                  decoration: const InputDecoration(
                    labelText: 'Specify reason',
                    hintText: 'Enter more details (optional)',
                    border: OutlineInputBorder(),
                  ),
                  maxLines: 2,
                ),
              ],
              const SizedBox(height: 24),
              SizedBox(
                width: double.infinity,
                child: Wrap(
                  alignment: WrapAlignment.end,
                  crossAxisAlignment: WrapCrossAlignment.center,
                  spacing: 10,
                  runSpacing: 8,
                  children: [
                    TextButton(
                      onPressed: () => Navigator.pop(context),
                      child: const Text('Keep Appointment'),
                    ),
                    FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: colors.error,
                        foregroundColor: colors.onError,
                      ),
                      onPressed: () {
                        final reason = isOther &&
                                _customReasonController.text.trim().isNotEmpty
                            ? _customReasonController.text.trim()
                            : _selectedReason;
                        Navigator.pop(context, reason);
                      },
                      child: const Text('Confirm Cancellation'),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
