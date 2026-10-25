import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/models/care_models.dart';

void main() {
  test('appointment summaries preserve pending reschedule fields', () {
    final appointment = AppointmentSummary.fromJson({
      'id': 'appointment-1',
      'status': 'confirmed',
      'starts_at': '2026-11-02T10:00:00Z',
      'ends_at': '2026-11-02T11:00:00Z',
      'created_at': '2026-10-25T10:00:00Z',
      'doctor_id': 'doctor-1',
      'patient_id': 'patient-1',
      'proposed_starts_at': '2026-11-03T10:00:00Z',
      'proposed_ends_at': '2026-11-03T11:00:00Z',
      'reschedule_requested_by_user_id': 'patient-1',
      'schedule_version': 2,
    });

    final serialized = appointment.toJson();
    expect(serialized['proposed_starts_at'], '2026-11-03T10:00:00Z');
    expect(serialized['proposed_ends_at'], '2026-11-03T11:00:00Z');
    expect(serialized['reschedule_requested_by_user_id'], 'patient-1');
    expect(serialized['schedule_version'], 2);
  });
}
