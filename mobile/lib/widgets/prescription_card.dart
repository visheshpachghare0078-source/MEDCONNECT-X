import 'package:flutter/material.dart';

import 'shared_widgets.dart';

class PrescriptionCard extends StatelessWidget {
  const PrescriptionCard({required this.prescription, super.key});

  final Map<String, dynamic> prescription;

  @override
  Widget build(BuildContext context) {
    final endDate = prescription['end_date'] as String?;
    final durationDays = prescription['duration_days'] as int?;
    final reminderTime = prescription['reminder_time'] as String?;
    final instructions = prescription['instructions'] as String?;
    final prescribedBy = prescription['doctor_name'] as String?;
    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Container(
              width: 44,
              height: 44,
              decoration: BoxDecoration(
                color: Theme.of(context).colorScheme.primaryContainer,
                borderRadius: BorderRadius.circular(15),
              ),
              child: Icon(
                Icons.medication_outlined,
                color: Theme.of(context).colorScheme.primary,
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    prescription['medication_name'] as String? ?? 'Medication',
                    style: Theme.of(context).textTheme.titleSmall,
                  ),
                  const SizedBox(height: 8),
                  Text(
                    '${prescription['dosage']} · ${prescription['route']} · ${prescription['frequency']}',
                    style: TextStyle(
                      color: Theme.of(context).colorScheme.onSurfaceVariant,
                      height: 1.4,
                    ),
                  ),
                  const SizedBox(height: 6),
                  Text(
                    'From ${formatDateLabel(prescription['start_date'])}'
                    '${endDate == null ? '' : ' to ${formatDateLabel(endDate)}'}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
                  if (reminderTime != null && reminderTime.isNotEmpty) ...[
                    const SizedBox(height: 6),
                    Row(
                      children: [
                        Icon(
                          Icons.alarm_on_outlined,
                          size: 16,
                          color: Theme.of(context).colorScheme.primary,
                        ),
                        const SizedBox(width: 6),
                        Expanded(
                          child: Text(
                            'Daily reminder at $reminderTime'
                            '${durationDays == null ? '' : ' · $durationDays days'}',
                            style: Theme.of(context).textTheme.bodySmall?.copyWith(
                              color: Theme.of(context).colorScheme.primary,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                      ],
                    ),
                  ],
                  if (prescribedBy != null) ...[
                    const SizedBox(height: 4),
                    Text(
                      'Prescribed by $prescribedBy',
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                  if (instructions?.isNotEmpty ?? false) ...[
                    const SizedBox(height: 10),
                    Text(
                      instructions!,
                      style: Theme.of(context).textTheme.bodyMedium?.copyWith(
                        color: Theme.of(context).colorScheme.onSurfaceVariant,
                      ),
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
