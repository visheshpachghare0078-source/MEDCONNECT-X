import 'package:cached_network_image/cached_network_image.dart';
import 'package:flutter/material.dart';

import '../services/profile_photo_cache.dart';

class ProfilePhotoAvatar extends StatelessWidget {
  const ProfilePhotoAvatar({
    required this.userId,
    required this.imageUrl,
    required this.radius,
    required this.fallbackLabel,
    super.key,
  });

  final String userId;
  final String? imageUrl;
  final double radius;
  final String fallbackLabel;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;

    CircleAvatar fallback() => CircleAvatar(
      radius: radius,
      backgroundColor: colors.primaryContainer,
      foregroundColor: colors.primary,
      child: fallbackLabel.isEmpty
          ? Icon(Icons.person_outline, size: radius)
          : Text(
              fallbackLabel,
              maxLines: 1,
              style: const TextStyle(fontWeight: FontWeight.w800),
            ),
    );

    if (imageUrl == null || imageUrl!.isEmpty) return fallback();

    return CachedNetworkImage(
      imageUrl: imageUrl!,
      cacheKey: ProfilePhotoCache.keyFor(userId),
      cacheManager: ProfilePhotoCache.manager,
      imageBuilder: (context, imageProvider) => CircleAvatar(
        radius: radius,
        backgroundColor: colors.primaryContainer,
        backgroundImage: imageProvider,
      ),
      placeholder: (context, url) => fallback(),
      errorWidget: (context, url, error) => fallback(),
    );
  }
}
