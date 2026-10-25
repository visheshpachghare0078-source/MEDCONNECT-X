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
    this.blur = false,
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
              blurRadius: 18,
              offset: Offset(0, 7),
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
                          Colors.white.withValues(alpha: isDark ? .12 : .30),
                          Colors.white.withValues(alpha: isDark ? .025 : .05),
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
    duration: const Duration(seconds: 28),
  )..repeat();

  @override
  void dispose() {
    _controller.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final reduceEffects =
        MediaQuery.highContrastOf(context) ||
        MediaQuery.disableAnimationsOf(context);
    if (reduceEffects) {
      return ColoredBox(color: scheme.surface, child: widget.child);
    }
    return ColoredBox(
      color: scheme.surface,
      child: RepaintBoundary(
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
                widget.child,
              ],
            );
          },
        ),
      ),
    );
  }

  double _sin(double value) => (value + 1) / 2;
  double _cos(double value) => (1 - value) / 2;
}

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
