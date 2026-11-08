import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:medconnect_mobile/features/chat/chat_document_preview.dart';
import 'package:medconnect_mobile/services/medconnect_api.dart';

void main() {
  group('formatDocumentFileSize', () {
    test('handles empty or zero bytes', () {
      expect(formatDocumentFileSize(null), 'Verified file');
      expect(formatDocumentFileSize(0), 'Verified file');
      expect(formatDocumentFileSize(-10), 'Verified file');
    });

    test('formats bytes, kilobytes, and megabytes', () {
      expect(formatDocumentFileSize(512), '512 B');
      expect(formatDocumentFileSize(1024), '1.0 KB');
      expect(formatDocumentFileSize(204800), '200.0 KB');
      expect(formatDocumentFileSize(5242880), '5.0 MB');
    });
  });

  group('DocumentMeta.from', () {
    test('identifies lab reports by keyword', () {
      final meta = DocumentMeta.from(
        contentType: 'application/pdf',
        title: 'Comprehensive Metabolic Blood Panel',
      );
      expect(meta.label, 'LAB REPORT');
      expect(meta.isPdf, true);
      expect(meta.isImage, false);
      expect(meta.icon, Icons.science_rounded);
    });

    test('identifies prescriptions by keyword', () {
      final meta = DocumentMeta.from(
        contentType: 'image/png',
        title: 'Prescription for Amoxicillin 500mg',
      );
      expect(meta.label, 'PRESCRIPTION');
      expect(meta.isImage, true);
      expect(meta.icon, Icons.medication_rounded);
    });

    test('identifies medical scans and images', () {
      final meta = DocumentMeta.from(
        contentType: 'image/jpeg',
        title: 'Chest Radiograph Scan',
      );
      expect(meta.label, 'MEDICAL SCAN');
      expect(meta.isImage, true);
      expect(meta.icon, Icons.image_rounded);
    });

    test('identifies medical PDFs', () {
      final meta = DocumentMeta.from(
        contentType: 'application/pdf',
        title: 'Discharge Summary.pdf',
      );
      expect(meta.label, 'MEDICAL PDF');
      expect(meta.isPdf, true);
      expect(meta.icon, Icons.picture_as_pdf_rounded);
    });

    test('defaults to clinical document', () {
      final meta = DocumentMeta.from(
        contentType: 'text/plain',
        title: 'Doctor Notes',
      );
      expect(meta.label, 'CLINICAL DOC');
      expect(meta.icon, Icons.description_rounded);
    });
  });

  group('ChatDocumentPreviewTile widget', () {
    testWidgets('renders PDF document preview tile correctly', (tester) async {
      final api = MedConnectApi(baseUrl: 'https://example.com');
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: ChatDocumentPreviewTile(
              api: api,
              token: 'test-token',
              recordId: 'rec-123',
              documentId: 'doc-456',
              contentType: 'application/pdf',
              title: 'Comprehensive Lab Report',
              sizeBytes: 153600,
              isMine: false,
            ),
          ),
        ),
      );

      expect(find.text('LAB REPORT'), findsOneWidget);
      expect(find.text('Comprehensive Lab Report'), findsOneWidget);
      expect(find.text('PDF · 150.0 KB'), findsOneWidget);
      expect(find.text('Virus Scanned'), findsOneWidget);
      expect(find.text('Open PDF'), findsOneWidget);
    });

    testWidgets('renders image scan preview tile for sender', (tester) async {
      final api = MedConnectApi(baseUrl: 'https://example.com');
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: ChatDocumentPreviewTile(
              api: api,
              token: 'test-token',
              recordId: 'rec-789',
              documentId: 'doc-101',
              contentType: 'image/png',
              title: 'Spine MRI Scan',
              sizeBytes: 2097152,
              isMine: true,
            ),
          ),
        ),
      );

      expect(find.text('MEDICAL SCAN'), findsOneWidget);
      expect(find.text('Spine MRI Scan'), findsOneWidget);
      expect(find.text('PNG · 2.0 MB'), findsOneWidget);
      expect(find.text('Full Preview'), findsOneWidget);
    });
  });
}
