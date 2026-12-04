import 'dart:ui';

import 'package:flutter/material.dart';

import '../theme/medconnect_design_system.dart';
import 'glass_components.dart';
import 'profile_photo_avatar.dart';

class BrandMark extends StatelessWidget {
  const BrandMark({this.size = 42, super.key});

  final double size;

  @override
  Widget build(BuildContext context) => ClipRRect(
    borderRadius: BorderRadius.circular(size * .30),
    child: Image.asset(
      'assets/branding/medconnect_app_icon.png',
      width: size,
      height: size,
      fit: BoxFit.cover,
      semanticLabel: 'MEDCONNECT X icon',
    ),
  );
}

enum _DashboardAccountAction { preferences, signOut }

class DashboardAppBar extends StatelessWidget implements PreferredSizeWidget {
  const DashboardAppBar({
    required this.user,
    required this.onRefresh,
    required this.onSignOut,
    this.onSettings,
    super.key,
  });

  final Map<String, dynamic> user;
  final VoidCallback? onRefresh;
  final VoidCallback onSignOut;
  final VoidCallback? onSettings;

  @override
  Size get preferredSize => const Size.fromHeight(68);

  @override
  Widget build(BuildContext context) {
    final name = user['full_name'] as String? ?? 'there';
    final trimmedName = name.trim();
    final firstName = trimmedName.isEmpty
        ? 'there'
        : trimmedName.split(RegExp(r'\s+')).first;
    final userId = user['id'] as String? ?? '';
    final photoUrl = user['photo_url'] as String?;
    final initial = name.trim().isNotEmpty ? name.trim()[0].toUpperCase() : 'U';
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final reduceEffects =
        MediaQuery.highContrastOf(context) ||
        MediaQuery.disableAnimationsOf(context);
    final surface = Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [
            Theme.of(context).colorScheme.surface.withValues(
              alpha: reduceEffects ? 1 : (isDark ? .74 : .82),
            ),
            Theme.of(context).colorScheme.primaryContainer.withValues(
              alpha: reduceEffects ? 1 : (isDark ? .20 : .26),
            ),
          ],
        ),
        border: Border(
          bottom: BorderSide(
            color: (isDark ? Colors.white : Theme.of(context).colorScheme.outline)
                .withValues(alpha: isDark ? .14 : .42),
          ),
        ),
      ),
    );
    return AppBar(
      flexibleSpace: reduceEffects
          ? surface
          : ClipRect(
              child: BackdropFilter(
                filter: ImageFilter.blur(
                  sigmaX: MedConnectTokens.blurSoft,
                  sigmaY: MedConnectTokens.blurSoft,
                ),
                child: surface,
              ),
            ),
      titleSpacing: 18,
      title: Row(
        children: [
          const BrandMark(size: 38),
          const SizedBox(width: 11),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              mainAxisSize: MainAxisSize.min,
              children: [
                const Text(
                  'MEDCONNECT X',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w800,
                    letterSpacing: .55,
                  ),
                ),
                Text(
                  'Welcome back, $firstName',
                  maxLines: 1,
                  overflow: TextOverflow.ellipsis,
                  style: TextStyle(
                    fontSize: 12,
                    color: Theme.of(context).colorScheme.onSurfaceVariant,
                    fontWeight: FontWeight.w500,
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
      actions: [
        IconButton.filledTonal(
          tooltip: 'Refresh',
          onPressed: onRefresh,
          icon: const Icon(Icons.refresh_rounded),
          style: IconButton.styleFrom(
            backgroundColor: Theme.of(context).colorScheme.primaryContainer,
            foregroundColor: Theme.of(context).colorScheme.primary,
          ),
        ),
        const SizedBox(width: 2),
        PopupMenuButton<_DashboardAccountAction>(
          tooltip: 'Account options',
          onSelected: (action) {
            switch (action) {
              case _DashboardAccountAction.preferences:
                onSettings?.call();
              case _DashboardAccountAction.signOut:
                onSignOut();
            }
          },
          itemBuilder: (context) => [
            if (onSettings != null)
              const PopupMenuItem(
                value: _DashboardAccountAction.preferences,
                child: ListTile(
                  leading: Icon(Icons.tune_rounded),
                  title: Text('Preferences'),
                  contentPadding: EdgeInsets.zero,
                  dense: true,
                ),
              ),
            const PopupMenuItem(
              value: _DashboardAccountAction.signOut,
              child: ListTile(
                leading: Icon(Icons.logout_rounded),
                title: Text('Sign out'),
                contentPadding: EdgeInsets.zero,
                dense: true,
              ),
            ),
          ],
          child: Padding(
            padding: const EdgeInsets.symmetric(horizontal: 10),
            child: ProfilePhotoAvatar(
              userId: userId,
              imageUrl: photoUrl,
              radius: 18,
              fallbackLabel: initial,
            ),
          ),
        ),
        const SizedBox(width: 6),
      ],
    );
  }
}

class DashboardTabs extends StatelessWidget {
  const DashboardTabs({required this.tabs, this.controller, super.key});

  final List<Widget> tabs;
  final TabController? controller;

  @override
  Widget build(BuildContext context) {
    final reduceEffects =
        MediaQuery.highContrastOf(context) ||
        MediaQuery.disableAnimationsOf(context);
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final colors = Theme.of(context).colorScheme;
    const radius = BorderRadius.all(Radius.circular(28));
    final bar = Container(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [
            colors.surface.withValues(
              alpha: reduceEffects ? 1 : (isDark ? .70 : .80),
            ),
            Color.alphaBlend(
              colors.primaryContainer.withValues(alpha: .20),
              colors.surface,
            ).withValues(alpha: reduceEffects ? 1 : (isDark ? .56 : .68)),
          ],
        ),
        borderRadius: radius,
        border: Border.all(
          color: (isDark ? Colors.white : Colors.white).withValues(
            alpha: reduceEffects ? .45 : (isDark ? .18 : .76),
          ),
          width: 1,
        ),
      ),
      child: TabBar(
        controller: controller,
        tabs: tabs,
        isScrollable: false,
        dividerColor: Colors.transparent,
        indicatorSize: TabBarIndicatorSize.tab,
        indicatorPadding: const EdgeInsets.symmetric(
          horizontal: 2,
          vertical: 2,
        ),
        indicator: BoxDecoration(
          color: colors.primary.withValues(alpha: .15),
          borderRadius: BorderRadius.circular(22),
          border: Border.all(
            color: colors.primary.withValues(alpha: .22),
            width: 0.8,
          ),
        ),
        splashBorderRadius: BorderRadius.circular(22),
        padding: const EdgeInsets.fromLTRB(6, 5, 6, 5),
        labelPadding: const EdgeInsets.symmetric(horizontal: 0, vertical: 4),
        labelColor: colors.primary,
        unselectedLabelColor: colors.onSurfaceVariant,
        labelStyle: const TextStyle(fontSize: 10, fontWeight: FontWeight.w800),
        unselectedLabelStyle: const TextStyle(
          fontSize: 10,
          fontWeight: FontWeight.w600,
        ),
      ),
    );
    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(12, 0, 12, 10),
        child: RepaintBoundary(
          child: DecoratedBox(
            decoration: const BoxDecoration(
              borderRadius: radius,
              boxShadow: [
                BoxShadow(
                  color: MedConnectTokens.shadow,
                  blurRadius: 24,
                  spreadRadius: -4,
                  offset: Offset(0, 10),
                ),
              ],
            ),
            child: ClipRRect(
              borderRadius: radius,
              child: reduceEffects
                  ? bar
                  : BackdropFilter(
                      filter: ImageFilter.blur(
                        sigmaX: MedConnectTokens.blurSoft,
                        sigmaY: MedConnectTokens.blurSoft,
                      ),
                      child: bar,
                    ),
            ),
          ),
        ),
      ),
    );
  }
}

class IntroPanel extends StatelessWidget {
  const IntroPanel({
    required this.icon,
    required this.eyebrow,
    required this.title,
    required this.subtitle,
    super.key,
  });

  final IconData icon;
  final String eyebrow;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => GlassCard(
    blur: true,
    tint: Theme.of(context).colorScheme.primaryContainer,
    padding: const EdgeInsets.all(20),
    child: Row(
      children: [
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(
                eyebrow,
                style: TextStyle(
                  color: Theme.of(context).colorScheme.onPrimaryContainer
                      .withValues(alpha: .8),
                  fontSize: 10,
                  fontWeight: FontWeight.w800,
                  letterSpacing: 1.1,
                ),
              ),
              const SizedBox(height: 8),
              Text(
                title,
                style: TextStyle(
                  color: Theme.of(context).colorScheme.onPrimaryContainer,
                  fontSize: 21,
                  height: 1.15,
                  fontWeight: FontWeight.w800,
                  letterSpacing: -.3,
                ),
              ),
              const SizedBox(height: 7),
              Text(
                subtitle,
                style: TextStyle(
                  color: Theme.of(context).colorScheme.onPrimaryContainer
                      .withValues(alpha: .88),
                  fontSize: 12,
                  height: 1.4,
                ),
              ),
            ],
          ),
        ),
        const SizedBox(width: 12),
        Container(
          width: 54,
          height: 54,
          decoration: BoxDecoration(
            color: Theme.of(context).colorScheme.surface.withValues(alpha: .58),
            borderRadius: BorderRadius.circular(18),
          ),
          child: Icon(
            icon,
            color: Theme.of(context).colorScheme.primary,
            size: 30,
          ),
        ),
      ],
    ),
  );
}

class SectionHeading extends StatelessWidget {
  const SectionHeading({
    required this.title,
    required this.subtitle,
    super.key,
  });

  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Text(
        title,
        style: Theme.of(context).textTheme.titleLarge?.copyWith(
          color: Theme.of(context).colorScheme.onSurface,
          fontWeight: FontWeight.w800,
          letterSpacing: -.3,
        ),
      ),
      const SizedBox(height: 3),
      Text(
        subtitle,
        style: TextStyle(
          color: Theme.of(context).colorScheme.onSurfaceVariant,
          fontSize: 13,
        ),
      ),
    ],
  );
}

class RecordsHero extends StatelessWidget {
  const RecordsHero({super.key});

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return GlassCard(
      blur: true,
      tint: colors.primaryContainer,
      padding: const EdgeInsets.fromLTRB(20, 18, 18, 18),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  'YOUR HEALTH JOURNEY',
                  style: TextStyle(
                    color: colors.onPrimaryContainer.withValues(alpha: .72),
                    fontSize: 10,
                    fontWeight: FontWeight.w800,
                    letterSpacing: 1.15,
                  ),
                ),
                const SizedBox(height: 7),
                Text(
                  'Everything important,\nin one place.',
                  style: TextStyle(
                    color: colors.onPrimaryContainer,
                    fontSize: 21,
                    height: 1.12,
                    fontWeight: FontWeight.w800,
                    letterSpacing: -.4,
                  ),
                ),
                const SizedBox(height: 7),
                Text(
                  'Track visits, vitals, tests, and prescriptions securely.',
                  style: TextStyle(
                    color: colors.onPrimaryContainer.withValues(alpha: .82),
                    fontSize: 12,
                    height: 1.35,
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(width: 14),
          Container(
            width: 62,
            height: 62,
            decoration: BoxDecoration(
              color: colors.surface.withValues(alpha: .58),
              shape: BoxShape.circle,
            ),
            child: Icon(
              Icons.folder_shared_outlined,
              color: colors.primary,
              size: 31,
            ),
          ),
        ],
      ),
    );
  }
}

class VerifiedLabel extends StatelessWidget {
  const VerifiedLabel({super.key});

  @override
  Widget build(BuildContext context) => Semantics(
    label: 'Verified doctor',
    child: Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(
          Icons.verified_rounded,
          size: 14,
          color: Theme.of(context).colorScheme.primary,
        ),
        const SizedBox(width: 4),
        Flexible(
          child: Text(
            'Verified',
            maxLines: 1,
            overflow: TextOverflow.ellipsis,
            style: TextStyle(
              color: Theme.of(context).colorScheme.primary,
              fontSize: 11,
              fontWeight: FontWeight.w700,
            ),
          ),
        ),
      ],
    ),
  );
}

class StatusChip extends StatelessWidget {
  const StatusChip({required this.status, super.key});
  final String status;

  @override
  Widget build(BuildContext context) {
    final color = switch (status.toLowerCase()) {
      'accepted' || 'confirmed' => Theme.of(context).colorScheme.primary,
      'rejected' || 'declined' => Theme.of(context).colorScheme.error,
      'revoked' ||
      'cancelled' => Theme.of(context).colorScheme.onSurfaceVariant,
      _ => Theme.of(context).colorScheme.tertiary,
    };
    final label = switch (status.toLowerCase()) {
      'pending' => 'Pending',
      'accepted' => 'Accepted',
      'rejected' => 'Rejected',
      'revoked' => 'Revoked',
      'confirmed' => 'Confirmed',
      'declined' => 'Declined',
      'cancelled' => 'Cancelled',
      'received' => 'Received',
      'in_review' => 'In review',
      'completed' => 'Completed',
      _ =>
        status.isEmpty
            ? 'Unknown'
            : '${status[0].toUpperCase()}${status.substring(1)}',
    };
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 7),
      decoration: BoxDecoration(
        color: color.withValues(alpha: .1),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        label,
        style: TextStyle(
          color: color,
          fontSize: 11,
          fontWeight: FontWeight.w800,
        ),
      ),
    );
  }
}

class EmptyCard extends StatelessWidget {
  const EmptyCard({
    required this.icon,
    required this.title,
    required this.subtitle,
    super.key,
  });
  final IconData icon;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => GlassCard(
    blur: true,
    padding: const EdgeInsets.symmetric(horizontal: 22, vertical: 28),
    child: Column(
      children: [
        Container(
          width: 56,
          height: 56,
          decoration: BoxDecoration(
            color: Theme.of(context).colorScheme.primaryContainer,
            borderRadius: BorderRadius.circular(20),
          ),
          child: Icon(
            icon,
            size: 29,
            color: Theme.of(context).colorScheme.primary,
          ),
        ),
        const SizedBox(height: 14),
        Text(
          title,
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.titleSmall,
        ),
        const SizedBox(height: 5),
        Text(
          subtitle,
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodyMedium,
        ),
      ],
    ),
  );
}

class StatusCard extends StatelessWidget {
  const StatusCard({
    required this.icon,
    required this.title,
    required this.subtitle,
    super.key,
  });
  final IconData icon;
  final String title;
  final String subtitle;

  @override
  Widget build(BuildContext context) => GlassCard(
    blur: true,
    tint: Theme.of(context).colorScheme.primaryContainer,
    padding: const EdgeInsets.all(20),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Container(
          width: 42,
          height: 42,
          decoration: BoxDecoration(
            color: Theme.of(context).colorScheme.surface,
            borderRadius: BorderRadius.circular(14),
          ),
          child: Icon(icon, color: Theme.of(context).colorScheme.primary),
        ),
        const SizedBox(width: 14),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(title, style: Theme.of(context).textTheme.titleSmall),
              const SizedBox(height: 6),
              Text(subtitle, style: Theme.of(context).textTheme.bodyMedium),
            ],
          ),
        ),
      ],
    ),
  );
}

class ErrorBanner extends StatelessWidget {
  const ErrorBanner({required this.message, required this.onRetry, super.key});
  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) {
    final colors = Theme.of(context).colorScheme;
    return Semantics(
      liveRegion: true,
      child: Container(
        width: double.infinity,
        margin: const EdgeInsets.fromLTRB(16, 8, 16, 4),
        padding: const EdgeInsets.fromLTRB(14, 10, 8, 10),
        decoration: BoxDecoration(
          color: colors.errorContainer,
          borderRadius: BorderRadius.circular(16),
        ),
        child: Row(
          children: [
            Icon(Icons.error_outline_rounded, color: colors.onErrorContainer),
            const SizedBox(width: 10),
            Expanded(
              child: Text(
                message,
                style: TextStyle(color: colors.onErrorContainer, height: 1.3),
              ),
            ),
            TextButton(
              onPressed: onRetry,
              style: TextButton.styleFrom(
                foregroundColor: colors.onErrorContainer,
              ),
              child: const Text('Retry'),
            ),
          ],
        ),
      ),
    );
  }
}

class LoadingState extends StatelessWidget {
  const LoadingState({required this.message, super.key});

  final String message;

  @override
  Widget build(BuildContext context) {
    return Semantics(
      liveRegion: true,
      child: Center(
        child: ConstrainedBox(
          constraints: const BoxConstraints(maxWidth: 320),
          child: GlassCard(
            padding: const EdgeInsets.all(MedConnectTokens.space5),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                ShimmerSkeleton(
                  width: 72,
                  height: 72,
                  borderRadius: MedConnectTokens.radiusLarge,
                ),
                const SizedBox(height: MedConnectTokens.space4),
                Text(
                  message,
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.titleSmall,
                ),
                const SizedBox(height: MedConnectTokens.space3),
                const ShimmerSkeleton(width: 190, height: 12),
                const SizedBox(height: MedConnectTokens.space2),
                const ShimmerSkeleton(width: 132, height: 12),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class ButtonLabel extends StatelessWidget {
  const ButtonLabel({
    required this.label,
    required this.busy,
    this.color,
    super.key,
  });

  final String label;
  final bool busy;
  final Color? color;

  @override
  Widget build(BuildContext context) => Row(
    mainAxisSize: MainAxisSize.min,
    mainAxisAlignment: MainAxisAlignment.center,
    children: [
      if (busy) ...[
        SizedBox(
          width: 16,
          height: 16,
          child: CircularProgressIndicator(
            strokeWidth: 2,
            color: color ?? Theme.of(context).colorScheme.onPrimary,
          ),
        ),
        const SizedBox(width: 9),
      ],
      Text(busy ? 'Please wait…' : label),
    ],
  );
}

class Notice extends StatelessWidget {
  const Notice({
    required this.message,
    this.isError = false,
    this.isWarning = false,
    super.key,
  });
  final String message;
  final bool isError;
  final bool isWarning;

  @override
  Widget build(BuildContext context) {
    final foreground = isError
        ? Theme.of(context).colorScheme.error
        : isWarning
        ? Theme.of(context).colorScheme.onTertiaryContainer
        : Theme.of(context).colorScheme.onPrimaryContainer;
    final background = isError
        ? Theme.of(context).colorScheme.errorContainer
        : isWarning
        ? Theme.of(context).colorScheme.tertiaryContainer
        : Theme.of(context).colorScheme.primaryContainer;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(
        color: background,
        borderRadius: BorderRadius.circular(14),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            isError
                ? Icons.error_outline
                : isWarning
                ? Icons.info_outline
                : Icons.check_circle_outline,
            size: 19,
            color: foreground,
          ),
          const SizedBox(width: 9),
          Expanded(
            child: Text(
              message,
              style: TextStyle(
                color: foreground,
                height: 1.4,
                fontWeight: FontWeight.w500,
              ),
            ),
          ),
        ],
      ),
    );
  }
}

bool requestCanBeWithdrawn(String status) => status == 'pending';

String formatDateLabel(dynamic value) {
  if (value is! String) return 'recently';
  final date = DateTime.tryParse(value)?.toLocal();
  if (date == null) return 'recently';
  return '${date.day}/${date.month}/${date.year}';
}

String recordCategoryLabel(dynamic value) => switch (value) {
  'visit_summary' => 'Visit summary',
  'lab_result' => 'Lab result',
  'prescription' => 'Prescription',
  'imaging' => 'Imaging',
  _ => 'Other',
};

String formatAppointmentTime(String value) {
  final date = DateTime.tryParse(value)?.toLocal();
  if (date == null) return 'Time unavailable';
  final day = date.day.toString().padLeft(2, '0');
  final month = date.month.toString().padLeft(2, '0');
  final hour = date.hour.toString().padLeft(2, '0');
  final minute = date.minute.toString().padLeft(2, '0');
  return '$day/$month/${date.year} · $hour:$minute';
}

String firstCharacter(String value) =>
    value.isEmpty ? 'D' : String.fromCharCode(value.runes.first).toUpperCase();
