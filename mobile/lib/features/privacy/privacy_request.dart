class PrivacyRequest {
  const PrivacyRequest({
    required this.id,
    required this.requestType,
    required this.status,
    required this.createdAt,
    required this.updatedAt,
    this.resolvedAt,
    this.exportCompletedAt,
    this.description,
    this.adminNotes,
  });

  final String id;
  final String requestType;
  final String status;
  final DateTime createdAt;
  final DateTime updatedAt;
  final DateTime? resolvedAt;
  final DateTime? exportCompletedAt;
  final String? description;
  final String? adminNotes;

  bool get isCompleted => status == 'completed';
  bool get hasExportReady =>
      requestType == 'access' && exportCompletedAt != null && isCompleted;

  factory PrivacyRequest.fromJson(Map<String, dynamic> json) => PrivacyRequest(
    id: json['id'] as String,
    requestType: json['request_type'] as String,
    status: json['status'] as String,
    createdAt: DateTime.parse(json['created_at'] as String),
    updatedAt: DateTime.parse(json['updated_at'] as String),
    resolvedAt: json['resolved_at'] == null
        ? null
        : DateTime.parse(json['resolved_at'] as String),
    exportCompletedAt: json['export_completed_at'] == null
        ? null
        : DateTime.parse(json['export_completed_at'] as String),
    description: json['description'] as String?,
    adminNotes: json['admin_notes'] as String?,
  );
}
