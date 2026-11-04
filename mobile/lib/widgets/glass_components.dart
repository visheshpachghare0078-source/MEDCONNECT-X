import 'dart:ui';

import 'package:flutter/material.dart';

import '../theme/medconnect_design_system.dart';

/// Reusable frosted panel. Lists default to an inexpensive frosted fill.
class GlassCard extends StatefulWidget {
  const GlassCard({
    required this.child,
    this.padding = const EdgeInsets.all(MedConnectTokens.space4),
    this.margin = EdgeInsets.zero,
    this.borderRadius = MedConnectTokens.radiusLarge,
    this.blur = true,
    this.onTap,
    this.tint,
    super.key,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;
  final EdgeInsetsGeometry margin;
  final double borderRadius;
  final bool blur;
  final VoidCallback? onTap;
  final Color? tint;

  @override
  State<GlassCard> createState() => _GlassCardState();
}

class _GlassCardState extends State<GlassCard> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final isDark = Theme.of(context).brightness == Brightness.dark;
    final reduceEffects =
        MediaQuery.highContrastOf(context) ||
        MediaQuery.disableAnimationsOf(context);
    final useBlur = widget.blur && !reduceEffects;
    final radius = BorderRadius.circular(widget.borderRadius);
    final tint = widget.tint ?? scheme.surface;
    Widget surface = RepaintBoundary(
      child: Container(
        decoration: BoxDecoration(
          borderRadius: radius,
          gradient: LinearGradient(
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
            colors: [
              (isDark ? scheme.primary : Colors.white).withValues(
                alpha: isDark ? .28 : .88,
              ),
              scheme.outline.withValues(alpha: isDark ? .30 : .18),
            ],
          ),
          boxShadow: const [
            BoxShadow(
              color: MedConnectTokens.shadow,
              blurRadius: 26,
              spreadRadius: -4,
              offset: Offset(0, 10),
            ),
          ],
        ),
        padding: const EdgeInsets.all(1),
        child: ClipRRect(
          borderRadius: BorderRadius.circular(
            (widget.borderRadius - 1)
                .clamp(0.0, widget.borderRadius)
                .toDouble(),
          ),
          child: Stack(
            children: [
              if (useBlur)
                Positioned.fill(
                  child: BackdropFilter(
                    filter: ImageFilter.blur(
                      sigmaX: MedConnectTokens.blurSoft,
                      sigmaY: MedConnectTokens.blurSoft,
                    ),
                    child: const SizedBox.expand(),
                  ),
                ),
              Positioned.fill(
                child: DecoratedBox(
                  decoration: BoxDecoration(
                    gradient: LinearGradient(
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                      colors: [
                        tint.withValues(alpha: reduceEffects ? 1 : .93),
                        tint.withValues(alpha: reduceEffects ? 1 : .76),
                      ],
                    ),
                    borderRadius: radius,
                  ),
                ),
              ),
              Positioned.fill(
                child: IgnorePointer(
                  child: DecoratedBox(
                    decoration: BoxDecoration(
                      borderRadius: radius,
                      gradient: LinearGradient(
                        begin: Alignment.topLeft,
                        end: Alignment.bottomRight,
                        colors: [
                          Colors.white.withValues(alpha: isDark ? .16 : .42),
                          Colors.white.withValues(alpha: isDark ? .035 : .08),
                          Colors.transparent,
                        ],
                        stops: const [0, .25, 1],
                      ),
                    ),
                  ),
                ),
              ),
              Padding(padding: widget.padding, child: widget.child),
            ],
          ),
        ),
      ),
    );
    if (widget.onTap != null) {
      surface = GestureDetector(
        behavior: HitTestBehavior.opaque,
        onTap: widget.onTap,
        onTapDown: (_) => setState(() => _pressed = true),
        onTapUp: (_) => setState(() => _pressed = false),
        onTapCancel: () => setState(() => _pressed = false),
        child: AnimatedScale(
          scale: _pressed && !reduceEffects ? .992 : 1,
          duration: const Duration(milliseconds: 180),
          curve: Curves.easeOutBack,
          child: Transform(
            alignment: Alignment.center,
            transform: Matrix4.identity()
              ..setEntry(3, 2, .001)
              ..rotateX(_pressed && !reduceEffects ? .008 : 0)
              ..rotateY(_pressed && !reduceEffects ? -.008 : 0),
            child: surface,
          ),
        ),
      );
    }
    return Padding(padding: widget.margin, child: surface);
  }
}

class GlassButton extends StatelessWidget {
  const GlassButton({
    required this.label,
    required this.onPressed,
    this.icon,
    super.key,
  });
  final String label;
  final VoidCallback? onPressed;
  final IconData? icon;

  @override
  Widget build(BuildContext context) => FilledButton.icon(
    onPressed: onPressed,
    icon: icon == null ? const SizedBox.shrink() : Icon(icon),
    label: Text(label),
    style: FilledButton.styleFrom(
      minimumSize: const Size(MedConnectTokens.touchTarget, 52),
      elevation: 0,
      backgroundColor: Theme.of(context).colorScheme.primary
          .withValues(alpha: .92),
      shape: const StadiumBorder(),
    ),
  );
}

class GlassAppBar extends StatelessWidget implements PreferredSizeWidget {
  const GlassAppBar({required this.child, this.height = 68, super.key});
  final Widget child;
  final double height;

  @override
  Size get preferredSize => Size.fromHeight(height);

  @override
  Widget build(BuildContext context) {
    final reduceEffects =
        MediaQuery.highContrastOf(context) ||
        MediaQuery.disableAnimationsOf(context);
    final surface = Container(
      height: height,
      padding: const EdgeInsets.symmetric(horizontal: 16),
      decoration: BoxDecoration(
        color: Theme.of(context).colorScheme.surface
            .withValues(alpha: reduceEffects ? 1 : .92),
        border: Border(
          bottom: BorderSide(
            color: Theme.of(context).colorScheme.outline.withValues(alpha: .45),
          ),
        ),
      ),
      child: child,
    );
    return RepaintBoundary(
      child: reduceEffects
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
    );
  }
}

class GlassSheet extends StatelessWidget {
  const GlassSheet({
    required this.child,
    this.padding = const EdgeInsets.all(20),
    super.key,
  });
  final Widget child;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) =>
      GlassCard(blur: true, borderRadius: 28, padding: padding, child: child);
}

/// Bottom navigation surface with one restrained blur layer.
class GlassBottomNav extends StatelessWidget {
  const GlassBottomNav({
    required this.destinations,
    required this.selectedIndex,
    required this.onDestinationSelected,
    super.key,
  });

  final List<NavigationDestination> destinations;
  final int selectedIndex;
  final ValueChanged<int> onDestinationSelected;

  @override
  Widget build(BuildContext context) {
    final reduceEffects = _reduceGlassEffects(context);
    final scheme = Theme.of(context).colorScheme;
    final bar = NavigationBar(
      destinations: destinations,
      selectedIndex: selectedIndex,
      onDestinationSelected: onDestinationSelected,
      height: 72,
      backgroundColor: scheme.surface.withValues(
        alpha: reduceEffects ? 1 : .88,
      ),
      surfaceTintColor: Colors.transparent,
      indicatorColor: scheme.primary.withValues(alpha: .14),
      elevation: 0,
      labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
    );
    return RepaintBoundary(
      child: reduceEffects
          ? bar
          : ClipRect(
              child: BackdropFilter(
                filter: ImageFilter.blur(
                  sigmaX: MedConnectTokens.blurSoft,
                  sigmaY: MedConnectTokens.blurSoft,
                ),
                child: bar,
              ),
            ),
    );
  }
}

/// Styled body for a modal bottom sheet; callers keep ownership of its actions.
class GlassBottomSheet extends StatelessWidget {
  const GlassBottomSheet({
    required this.child,
    this.padding = const EdgeInsets.fromLTRB(20, 12, 20, 24),
    super.key,
  });

  final Widget child;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) => SafeArea(
    top: false,
    child: GlassCard(
      blur: true,
      borderRadius: MedConnectTokens.radiusHero,
      padding: padding,
      child: child,
    ),
  );
}

/// Subtle press depth for short, non-scrolling hero cards.
class TiltCard extends StatefulWidget {
  const TiltCard({required this.child, this.onTap, super.key});

  final Widget child;
  final VoidCallback? onTap;

  @override
  State<TiltCard> createState() => _TiltCardState();
}

class _TiltCardState extends State<TiltCard> {
  bool _pressed = false;

  void _setPressed(bool value) {
    if (_pressed != value) setState(() => _pressed = value);
  }

  @override
  Widget build(BuildContext context) {
    final reduceMotion = MediaQuery.disableAnimationsOf(context);
    final pressed = _pressed && !reduceMotion;
    return GestureDetector(
      behavior: HitTestBehavior.opaque,
      onTap: widget.onTap,
      onTapDown: widget.onTap == null ? null : (_) => _setPressed(true),
      onTapUp: widget.onTap == null ? null : (_) => _setPressed(false),
      onTapCancel: widget.onTap == null ? null : () => _setPressed(false),
      child: AnimatedContainer(
        duration: reduceMotion ? Duration.zero : MedConnectTokens.fast,
        curve: MedConnectTokens.easeOut,
        transformAlignment: Alignment.center,
        transform: Matrix4.identity()
          ..setEntry(3, 2, .001)
          ..rotateX(pressed ? .008 : 0)
          ..rotateY(pressed ? -.008 : 0)
          ..translateByDouble(0.0, pressed ? 1.0 : 0.0, 0.0, 1.0),
        child: widget.child,
      ),
    );
  }
}

/// Gentle fade and rise for small, finite lists. Motion is skipped for access
/// preferences; callers should use this only around lightweight card contents.
class EntranceAnimation extends StatefulWidget {
  const EntranceAnimation({required this.child, this.index = 0, super.key});

  final Widget child;
  final int index;

  @override
  State<EntranceAnimation> createState() => _EntranceAnimationState();
}

class _EntranceAnimationState extends State<EntranceAnimation>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: MedConnectTokens.normal,
  );
  late final Animation<double> _opacity = CurvedAnimation(
    parent: _controller,
    curve: MedConnectTokens.easeOut,
  );
  late final Animation<double> _visibility = Tween<double>(
    begin: .96,
    end: 1,
  ).animate(_opacity);
  late final Animation<Offset> _offset = Tween<Offset>(
    begin: const Offset(0, .012),
    end: Offset.zero,
  ).animate(_opacity);

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _controller.value = 1;
    } else if (!_controller.isAnimating && !_controller.isCompleted) {
      final delay = Duration(milliseconds: widget.index.clamp(0, 8) * 20);
      Future<void>.delayed(delay, () {
        if (mounted && !_controller.isCompleted) _controller.forward();
      });
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => FadeTransition(
    opacity: _visibility,
    child: SlideTransition(position: _offset, child: widget.child),
  );
}

/// Low-cost animated placeholder for content that is loading.
class ShimmerSkeleton extends StatefulWidget {
  const ShimmerSkeleton({
    this.width = double.infinity,
    this.height = 16,
    this.borderRadius = MedConnectTokens.radiusSmall,
    super.key,
  });

  final double width;
  final double height;
  final double borderRadius;

  @override
  State<ShimmerSkeleton> createState() => _ShimmerSkeletonState();
}

class _ShimmerSkeletonState extends State<ShimmerSkeleton>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: MedConnectTokens.slow,
  );

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (MediaQuery.disableAnimationsOf(context)) {
      _controller.stop();
      _controller.value = .5;
    } else if (!_controller.isAnimating) {
      _controller.repeat(reverse: true);
    }
  }

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return RepaintBoundary(
      child: AnimatedBuilder(
        animation: _controller,
        builder: (context, _) => Container(
          width: widget.width,
          height: widget.height,
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(widget.borderRadius),
            gradient: LinearGradient(
              colors: [
                scheme.outline.withValues(alpha: .20),
                scheme.primary.withValues(alpha: .12 + _controller.value * .08),
                scheme.outline.withValues(alpha: .20),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class GlassTextField extends StatelessWidget {
  const GlassTextField({
    required this.controller,
    this.label,
    this.hint,
    this.keyboardType,
    this.obscureText = false,
    super.key,
  });
  final TextEditingController controller;
  final String? label;
  final String? hint;
  final TextInputType? keyboardType;
  final bool obscureText;

  @override
  Widget build(BuildContext context) => TextField(
    controller: controller,
    decoration: InputDecoration(labelText: label, hintText: hint),
    keyboardType: keyboardType,
    obscureText: obscureText,
  );
}

class GlassChip extends StatelessWidget {
  const GlassChip({
    required this.label,
    this.selected = false,
    this.onSelected,
    super.key,
  });
  final String label;
  final bool selected;
  final ValueChanged<bool>? onSelected;

  @override
  Widget build(BuildContext context) => FilterChip(
    label: Text(label),
    selected: selected,
    onSelected: onSelected,
    showCheckmark: false,
    selectedColor: Theme.of(context).colorScheme.primary.withValues(alpha: .17),
    backgroundColor: Theme.of(context).colorScheme.surface
        .withValues(alpha: .75),
    shape: const StadiumBorder(),
  );
}

/// Slow background wash; motion and color fall back under accessibility settings.
class WellnessBackdrop extends StatefulWidget {
  const WellnessBackdrop({required this.child, super.key});
  final Widget child;

  @override
  State<WellnessBackdrop> createState() => _WellnessBackdropState();
}

class _WellnessBackdropState extends State<WellnessBackdrop>
    with SingleTickerProviderStateMixin {
  late final AnimationController _controller = AnimationController(
    vsync: this,
    duration: MedConnectTokens.backgroundDrift,
  )..repeat();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final reduceEffects = _reduceGlassEffects(context);
    if (reduceEffects) {
      return ColoredBox(color: scheme.surface, child: widget.child);
    }
    return ColoredBox(
      color: scheme.surface,
      child: Stack(
        fit: StackFit.expand,
        children: [
          RepaintBoundary(
            child: AnimatedBuilder(
              animation: _controller,
              builder: (context, _) {
                final t = _controller.value * 2 * 3.141592653589793;
                return Stack(
                  fit: StackFit.expand,
                  children: [
                    Positioned(
                      left: -90 + 38 * (1 + _sin(t)),
                      top: 35 + 50 * _cos(t),
                      child: _GlowBlob(
                        color: scheme.primary.withValues(alpha: .10),
                        size: 240,
                      ),
                    ),
                    Positioned(
                      right: -110 + 34 * _cos(t * .8),
                      bottom: 50 + 45 * _sin(t * .8),
                      child: _GlowBlob(
                        color: scheme.secondary.withValues(alpha: .08),
                        size: 270,
                      ),
                    ),
                  ],
                );
              },
            ),
          ),
          widget.child,
        ],
      ),
    );
  }

  double _sin(double value) => (value + 1) / 2;
  double _cos(double value) => (1 - value) / 2;
}

bool _reduceGlassEffects(BuildContext context) =>
    MediaQuery.highContrastOf(context) ||
    MediaQuery.disableAnimationsOf(context);

class _GlowBlob extends StatelessWidget {
  const _GlowBlob({required this.color, required this.size});
  final Color color;
  final double size;

  @override
  Widget build(BuildContext context) => IgnorePointer(
    child: Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        shape: BoxShape.circle,
        gradient: RadialGradient(colors: [color, color.withValues(alpha: 0)]),
      ),
    ),
  );
}
