/// Verified provider entry returned by the directory API.
class DoctorDirectoryEntry {
  const DoctorDirectoryEntry({
    required this.doctorId,
    required this.name,
    required this.specialty,
    this.bio,
    this.averageRating,
    this.reviewCount = 0,
  });

  final String doctorId;
  final String name;
  final String specialty;
  final String? bio;
  final double? averageRating;
  final int reviewCount;

  factory DoctorDirectoryEntry.fromJson(Map<String, dynamic> json) =>
      DoctorDirectoryEntry(
        doctorId: json['doctor_id'] as String,
        name: json['name'] as String,
        specialty: json['specialty'] as String,
        bio: json['bio'] as String?,
        averageRating: (json['average_rating'] as num?)?.toDouble(),
        reviewCount: json['review_count'] as int? ?? 0,
      );

  Map<String, dynamic> toJson() => {
    'doctor_id': doctorId,
    'name': name,
    'specialty': specialty,
    'bio': bio,
    'average_rating': averageRating,
    'review_count': reviewCount,
  };
}

/// Care connection data consumed by patient and doctor dashboards.
class CareConnection {
  const CareConnection({
    required this.id,
    required this.patientId,
    required this.doctorId,
    required this.status,
    required this.requestedAt,
    this.respondedAt,
    this.patientName,
    this.doctorName,
    this.specialty,
  });

  final String id;
  final String patientId;
  final String doctorId;
  final String status;
  final String requestedAt;
  final String? respondedAt;
  final String? patientName;
  final String? doctorName;
  final String? specialty;

  factory CareConnection.fromJson(Map<String, dynamic> json) => CareConnection(
    id: json['id'] as String,
    patientId: json['patient_id'] as String,
    doctorId: json['doctor_id'] as String,
    status: json['status'] as String,
    requestedAt: json['requested_at'] as String,
    respondedAt: json['responded_at'] as String?,
    patientName: json['patient_name'] as String?,
    doctorName: json['doctor_name'] as String?,
    specialty: json['specialty'] as String?,
  );

  Map<String, dynamic> toJson() => {
    'id': id,
    'patient_id': patientId,
    'doctor_id': doctorId,
    'status': status,
    'requested_at': requestedAt,
    'responded_at': respondedAt,
    'patient_name': patientName,
    'doctor_name': doctorName,
    'specialty': specialty,
  };
}

/// Appointment list item with stable-pagination cursor fields.
class AppointmentSummary {
  const AppointmentSummary({
    required this.id,
    required this.status,
    required this.startsAt,
    required this.createdAt,
    required this.doctorId,
    required this.patientId,
    this.connectionId,
    this.endsAt,
    this.doctorName,
    this.patientName,
    this.specialty,
    this.proposedStartsAt,
    this.proposedEndsAt,
    this.rescheduleRequestedByUserId,
    this.scheduleVersion = 0,
  });

  final String id;
  final String status;
  final String startsAt;
  final String createdAt;
  final String doctorId;
  final String patientId;
  final String? connectionId;
  final String? endsAt;
  final String? doctorName;
  final String? patientName;
  final String? specialty;
  final String? proposedStartsAt;
  final String? proposedEndsAt;
  final String? rescheduleRequestedByUserId;
  final int scheduleVersion;

  factory AppointmentSummary.fromJson(Map<String, dynamic> json) =>
      AppointmentSummary(
        id: json['id'] as String,
        status: json['status'] as String,
        startsAt: json['starts_at'] as String,
        createdAt: json['created_at'] as String,
        doctorId: json['doctor_id'] as String,
        patientId: json['patient_id'] as String,
        connectionId: json['connection_id'] as String?,
        endsAt: json['ends_at'] as String?,
        doctorName: json['doctor_name'] as String?,
        patientName: json['patient_name'] as String?,
        specialty: json['specialty'] as String?,
        proposedStartsAt: json['proposed_starts_at'] as String?,
        proposedEndsAt: json['proposed_ends_at'] as String?,
        rescheduleRequestedByUserId:
            json['reschedule_requested_by_user_id'] as String?,
        scheduleVersion: json['schedule_version'] as int? ?? 0,
      );

  Map<String, dynamic> toJson() => {
    'id': id,
    'status': status,
    'starts_at': startsAt,
    'created_at': createdAt,
    'doctor_id': doctorId,
    'patient_id': patientId,
    'connection_id': connectionId,
    'ends_at': endsAt,
    'doctor_name': doctorName,
    'patient_name': patientName,
    'specialty': specialty,
    'proposed_starts_at': proposedStartsAt,
    'proposed_ends_at': proposedEndsAt,
    'reschedule_requested_by_user_id': rescheduleRequestedByUserId,
    'schedule_version': scheduleVersion,
  };
}
