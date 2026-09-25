# Mobile

This directory contains the Flutter and Dart mobile application for doctors and patients.

Run the foundation with `flutter pub get` followed by `flutter run`. The generated
platform folders are intentionally kept in this repository so local development can
start before feature work begins.

## Structure

- `lib/core/`: shared foundations and cross-cutting concerns
- `lib/config/`: environment and application configuration
- `lib/models/`: client-side data models
- `lib/services/`: integrations such as auth, notifications, and realtime
- `lib/repositories/`: data access abstractions
- `lib/features/`: feature-oriented screens and workflows
- `lib/widgets/`: reusable presentation components
- `test/`: mobile unit, widget, and integration tests

Keep feature code cohesive and use the shared layers only for genuinely reusable concerns. This scaffold intentionally contains no application behavior yet.