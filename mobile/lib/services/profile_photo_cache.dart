import 'package:flutter_cache_manager/flutter_cache_manager.dart';

/// Private, bounded on-device cache for non-clinical profile photos.
class ProfilePhotoCache {
  ProfilePhotoCache._();

  static final CacheManager manager = CacheManager(
    Config(
      'medconnect-profile-photos',
      stalePeriod: const Duration(days: 7),
      maxNrOfCacheObjects: 200,
    ),
  );

  static String keyFor(String userId) => 'profile-photo-$userId';

  static Future<void> evict(String userId) async {
    try {
      await manager.removeFile(keyFor(userId));
    } catch (_) {
      // Cache cleanup must not make profile changes fail.
    }
  }

  static Future<void> clear() async {
    try {
      await manager.emptyCache();
    } catch (_) {
      // Cache cleanup must not block sign-out.
    }
  }
}
