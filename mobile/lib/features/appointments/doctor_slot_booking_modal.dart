import 'package:flutter/material.dart';

import '../../services/medconnect_api.dart';

/// Opens the doctor slot booking modal and returns the selected appointment start time.
Future<DateTime?> showDoctorSlotPicker({
  required BuildContext context,
  required MedConnectApi api,
  required String token,
  required String doctorId,
  required String doctorName,
  String? specialty,
  required DateTime initialDate,
  int durationMinutes = 60,
  List<Map<String, dynamic>>? preloadedSlots,
}) {
  return showModalBottomSheet<DateTime>(
    context: context,
    isScrollControlled: true,
    useSafeArea: true,
    shape: const RoundedRectangleBorder(
      borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
    ),
    builder: (modalContext) => DoctorSlotBookingModal(
      api: api,
      token: token,
      doctorId: doctorId,
      doctorName: doctorName,
      specialty: specialty,
      initialDate: initialDate,
      durationMinutes: durationMinutes,
      preloadedSlots: preloadedSlots,
    ),
  );
}

class DoctorSlotBookingModal extends StatefulWidget {
  const DoctorSlotBookingModal({
    required this.api,
    required this.token,
    required this.doctorId,
    required this.doctorName,
    this.specialty,
    required this.initialDate,
    this.durationMinutes = 60,
    this.preloadedSlots,
    super.key,
  });

  final MedConnectApi api;
  final String token;
  final String doctorId;
  final String doctorName;
  final String? specialty;
  final DateTime initialDate;
  final int durationMinutes;
  final List<Map<String, dynamic>>? preloadedSlots;

  @override
  State<DoctorSlotBookingModal> createState() => _DoctorSlotBookingModalState();
}

class _DoctorSlotBookingModalState extends State<DoctorSlotBookingModal> {
  late DateTime _selectedDate;
  bool _loading = false;
  String? _error;
  final Map<String, List<DateTime>> _slotsByDay = {};
  DateTime? _loadedFrom;
  DateTime? _loadedTo;

  static const List<String> _weekdays = [
    'MON',
    'TUE',
    'WED',
    'THU',
    'FRI',
    'SAT',
    'SUN',
  ];
  static const List<String> _months = [
    'Jan',
    'Feb',
    'Mar',
    'Apr',
    'May',
    'Jun',
    'Jul',
    'Aug',
    'Sep',
    'Oct',
    'Nov',
    'Dec',
  ];

  @override
  void initState() {
    super.initState();
    _selectedDate = DateTime(
      widget.initialDate.year,
      widget.initialDate.month,
      widget.initialDate.day,
    );

    if (widget.preloadedSlots != null && widget.preloadedSlots!.isNotEmpty) {
      _indexPreloadedSlots(widget.preloadedSlots!);
    } else {
      _loadSlotsRange();
    }
  }

  String _formatDayKey(DateTime date) {
    final y = date.year.toString().padLeft(4, '0');
    final m = date.month.toString().padLeft(2, '0');
    final d = date.day.toString().padLeft(2, '0');
    return '$y-$m-$d';
  }

  void _indexPreloadedSlots(List<Map<String, dynamic>> rawSlots) {
    for (final raw in rawSlots) {
      final slotStr = raw['starts_at'] as String?;
      if (slotStr == null) continue;
      final parsed = DateTime.tryParse(slotStr)?.toLocal();
      if (parsed == null) continue;
      final key = _formatDayKey(parsed);
      _slotsByDay.putIfAbsent(key, () => []).add(parsed);
    }
    for (final list in _slotsByDay.values) {
      list.sort((a, b) => a.compareTo(b));
    }
  }

  Future<void> _loadSlotsRange() async {
    setState(() {
      _loading = true;
      _error = null;
    });

    final now = DateTime.now();
    final today = DateTime(now.year, now.month, now.day);
    final carouselEnd = today.add(const Duration(days: 14));
    final fromDate = _selectedDate.isAfter(carouselEnd) ? _selectedDate : today;
    final toDate = _selectedDate.isAfter(carouselEnd)
        ? _selectedDate.add(const Duration(days: 14))
        : carouselEnd;
    final fromStr = _formatDayKey(fromDate);
    final toStr = _formatDayKey(toDate);

    try {
      final results = await widget.api.get(
        'doctors/${Uri.encodeComponent(widget.doctorId)}/availability',
        token: widget.token,
        query: {
          'from_date': fromStr,
          'to_date': toStr,
          'duration_minutes': widget.durationMinutes,
        },
      ) as List;

      if (!mounted) return;
      _slotsByDay.clear();
      _loadedFrom = fromDate;
      _loadedTo = toDate;
      for (final raw in results) {
        final slot = Map<String, dynamic>.from(raw as Map);
        final slotStr = slot['starts_at'] as String?;
        if (slotStr == null) continue;
        final parsed = DateTime.tryParse(slotStr)?.toLocal();
        if (parsed == null) continue;
        final key = _formatDayKey(parsed);
        _slotsByDay.putIfAbsent(key, () => []).add(parsed);
      }
      for (final list in _slotsByDay.values) {
        list.sort((a, b) => a.compareTo(b));
      }
      if ((_slotsByDay[_formatDayKey(_selectedDate)] ?? []).isEmpty &&
          _slotsByDay.isNotEmpty) {
        final sortedKeys = _slotsByDay.keys.toList()..sort();
        final firstDaySlots = _slotsByDay[sortedKeys.first];
        if (firstDaySlots != null && firstDaySlots.isNotEmpty) {
          final firstSlot = firstDaySlots.first;
          _selectedDate = DateTime(firstSlot.year, firstSlot.month, firstSlot.day);
        }
      }

      setState(() => _loading = false);
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = e.message;
      });
    } catch (_) {
      if (!mounted) return;
      setState(() {
        _loading = false;
        _error = 'Unable to load doctor availability.';
      });
    }
  }

  Future<void> _pickCustomDate() async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: _selectedDate.isAfter(now) ? _selectedDate : now,
      firstDate: now,
      lastDate: now.add(const Duration(days: 90)),
    );
    if (picked == null || !mounted) return;
    setState(() {
      _selectedDate = DateTime(picked.year, picked.month, picked.day);
    });
    final key = _formatDayKey(_selectedDate);
    if (!_slotsByDay.containsKey(key)) {
      _loadSlotsRange();
    }
  }

  DateTime? get _nextAvailableDay {
    final sortedKeys = _slotsByDay.keys.toList()..sort();
    final currentKey = _formatDayKey(_selectedDate);
    for (final key in sortedKeys) {
      if (key.compareTo(currentKey) > 0 && (_slotsByDay[key]?.isNotEmpty ?? false)) {
        return DateTime.tryParse(key);
      }
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final currentKey = _formatDayKey(_selectedDate);
    final availableSlots = _slotsByDay[currentKey] ?? [];

    // Bucket slots by time of day
    final morningSlots = availableSlots.where((s) => s.hour < 12).toList();
    final afternoonSlots = availableSlots.where((s) => s.hour >= 12 && s.hour < 17).toList();
    final eveningSlots = availableSlots.where((s) => s.hour >= 17).toList();

    return DraggableScrollableSheet(
      initialChildSize: 0.85,
      minChildSize: 0.5,
      maxChildSize: 0.95,
      expand: false,
      builder: (context, scrollController) {
        return Container(
          decoration: BoxDecoration(
            color: colors.surface,
            borderRadius: const BorderRadius.vertical(top: Radius.circular(24)),
          ),
          child: Column(
            children: [
              // Drag handle
              Container(
                margin: const EdgeInsets.only(top: 12, bottom: 8),
                width: 44,
                height: 4,
                decoration: BoxDecoration(
                  color: colors.onSurfaceVariant.withValues(alpha: 0.4),
                  borderRadius: BorderRadius.circular(2),
                ),
              ),

              // Header
              Padding(
                padding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
                child: Row(
                  children: [
                    CircleAvatar(
                      radius: 22,
                      backgroundColor: colors.primaryContainer,
                      foregroundColor: colors.primary,
                      child: Text(
                        widget.doctorName.trim().isNotEmpty
                            ? widget.doctorName.trim()[0].toUpperCase()
                            : 'D',
                        style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 18),
                      ),
                    ),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            widget.doctorName,
                            style: theme.textTheme.titleMedium?.copyWith(
                              fontWeight: FontWeight.bold,
                            ),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                          ),
                          const SizedBox(height: 2),
                          Wrap(
                            spacing: 6,
                            runSpacing: 4,
                            crossAxisAlignment: WrapCrossAlignment.center,
                            children: [
                              Text(
                                widget.specialty ?? 'Verified Doctor',
                                style: theme.textTheme.bodySmall?.copyWith(
                                  color: colors.onSurfaceVariant,
                                ),
                              ),
                              Container(
                                padding: const EdgeInsets.symmetric(
                                  horizontal: 6,
                                  vertical: 2,
                                ),
                                decoration: BoxDecoration(
                                  color: colors.secondaryContainer,
                                  borderRadius: BorderRadius.circular(6),
                                ),
                                child: Text(
                                  '${widget.durationMinutes} min visit',
                                  style: TextStyle(
                                    fontSize: 10,
                                    fontWeight: FontWeight.bold,
                                    color: colors.onSecondaryContainer,
                                  ),
                                ),
                              ),
                            ],
                          ),
                        ],
                      ),
                    ),
                    IconButton.filledTonal(
                      tooltip: 'Pick date',
                      icon: const Icon(Icons.calendar_month_outlined, size: 20),
                      onPressed: _pickCustomDate,
                    ),
                    const SizedBox(width: 4),
                    IconButton(
                      tooltip: 'Close',
                      icon: const Icon(Icons.close_rounded),
                      onPressed: () => Navigator.pop(context),
                    ),
                  ],
                ),
              ),
              const Divider(height: 1),

              // Date Carousel Strip
              Container(
                height: 84,
                padding: const EdgeInsets.symmetric(vertical: 8),
                child: ListView.separated(
                  scrollDirection: Axis.horizontal,
                  padding: const EdgeInsets.symmetric(horizontal: 16),
                  itemCount: 14,
                  separatorBuilder: (_, _) => const SizedBox(width: 8),
                  itemBuilder: (context, index) {
                    final day = DateTime.now().add(Duration(days: index));
                    final dayDate = DateTime(day.year, day.month, day.day);
                    final key = _formatDayKey(dayDate);
                    final isSelected = _selectedDate.year == dayDate.year &&
                        _selectedDate.month == dayDate.month &&
                        _selectedDate.day == dayDate.day;
                    final hasSlots = (_slotsByDay[key]?.isNotEmpty ?? false);

                    return GestureDetector(
                      onTap: () {
                        setState(() => _selectedDate = dayDate);
                        final isOutOfRange = _loadedFrom == null ||
                            _loadedTo == null ||
                            dayDate.isBefore(_loadedFrom!) ||
                            dayDate.isAfter(_loadedTo!);
                        if (isOutOfRange && widget.preloadedSlots == null) {
                          _loadSlotsRange();
                        }
                      },
                      child: Container(
                        width: 58,
                        padding: const EdgeInsets.symmetric(vertical: 6),
                        decoration: BoxDecoration(
                          color: isSelected
                              ? colors.primary
                              : colors.surfaceContainerHighest.withValues(alpha: 0.5),
                          borderRadius: BorderRadius.circular(14),
                          border: Border.all(
                            color: isSelected
                                ? colors.primary
                                : colors.outlineVariant.withValues(alpha: 0.6),
                          ),
                        ),
                        child: Column(
                          mainAxisAlignment: MainAxisAlignment.center,
                          children: [
                            Text(
                              _weekdays[dayDate.weekday - 1],
                              style: TextStyle(
                                fontSize: 11,
                                fontWeight: FontWeight.w700,
                                color: isSelected
                                    ? colors.onPrimary
                                    : colors.onSurfaceVariant,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(
                              dayDate.day.toString(),
                              style: TextStyle(
                                fontSize: 16,
                                fontWeight: FontWeight.bold,
                                color: isSelected
                                    ? colors.onPrimary
                                    : colors.onSurface,
                              ),
                            ),
                            const SizedBox(height: 2),
                            // Dot indicator
                            Container(
                              width: 5,
                              height: 5,
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                color: hasSlots
                                    ? (isSelected ? Colors.white : Colors.teal)
                                    : Colors.transparent,
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),
              ),
              const Divider(height: 1),

              // Slots Content List
              Expanded(
                child: _loading
                    ? const Center(child: CircularProgressIndicator())
                    : _error != null
                        ? Center(
                            child: Padding(
                              padding: const EdgeInsets.all(24),
                              child: Column(
                                mainAxisSize: MainAxisSize.min,
                                children: [
                                  Icon(Icons.error_outline, size: 36, color: colors.error),
                                  const SizedBox(height: 8),
                                  Text(
                                    _error!,
                                    textAlign: TextAlign.center,
                                    style: TextStyle(color: colors.error),
                                  ),
                                  const SizedBox(height: 12),
                                  FilledButton.tonal(
                                    onPressed: _loadSlotsRange,
                                    child: const Text('Retry'),
                                  ),
                                ],
                              ),
                            ),
                          )
                        : availableSlots.isEmpty
                            ? Center(
                                child: Padding(
                                  padding: const EdgeInsets.symmetric(horizontal: 24),
                                  child: Column(
                                    mainAxisSize: MainAxisSize.min,
                                    children: [
                                      Icon(
                                        Icons.event_busy_rounded,
                                        size: 48,
                                        color: colors.onSurfaceVariant,
                                      ),
                                      const SizedBox(height: 12),
                                      Text(
                                        'No open slots on ${_months[_selectedDate.month - 1]} ${_selectedDate.day}',
                                        style: theme.textTheme.titleSmall?.copyWith(
                                          fontWeight: FontWeight.bold,
                                        ),
                                      ),
                                      const SizedBox(height: 6),
                                      Text(
                                        '${widget.doctorName} has no available ${widget.durationMinutes}-minute slots on this date.',
                                        textAlign: TextAlign.center,
                                        style: theme.textTheme.bodySmall?.copyWith(
                                          color: colors.onSurfaceVariant,
                                        ),
                                      ),
                                      if (_selectedDate.year == DateTime.now().year &&
                                          _selectedDate.month == DateTime.now().month &&
                                          _selectedDate.day == DateTime.now().day) ...[
                                        const SizedBox(height: 16),
                                        FilledButton.icon(
                                          icon: const Icon(Icons.bolt_rounded, size: 18),
                                          label: const Text('Book for Right Now (Urgent)'),
                                          onPressed: () {
                                            Navigator.of(context).pop(
                                              DateTime.now().add(const Duration(minutes: 2)),
                                            );
                                          },
                                        ),
                                      ],
                                      if (_nextAvailableDay != null) ...[
                                        const SizedBox(height: 16),
                                        FilledButton.tonalIcon(
                                          icon: const Icon(Icons.arrow_forward_rounded, size: 16),
                                          label: Text(
                                            'Next: ${_weekdays[_nextAvailableDay!.weekday - 1]}, ${_months[_nextAvailableDay!.month - 1]} ${_nextAvailableDay!.day}',
                                          ),
                                          onPressed: () {
                                            setState(() => _selectedDate = _nextAvailableDay!);
                                          },
                                        ),
                                      ],
                                    ],
                                  ),
                                ),
                              )
                            : ListView(
                                controller: scrollController,
                                padding: const EdgeInsets.fromLTRB(16, 12, 16, 24),
                                children: [
                                  if (_selectedDate.year == DateTime.now().year &&
                                      _selectedDate.month == DateTime.now().month &&
                                      _selectedDate.day == DateTime.now().day)
                                    Padding(
                                      padding: const EdgeInsets.only(bottom: 12),
                                      child: FilledButton.icon(
                                        icon: const Icon(Icons.bolt_rounded, size: 18),
                                        label: const Text('Book for Right Now (Urgent)'),
                                        onPressed: () {
                                          Navigator.of(context).pop(
                                            DateTime.now().add(const Duration(minutes: 2)),
                                          );
                                        },
                                      ),
                                    ),
                                  Padding(
                                    padding: const EdgeInsets.only(bottom: 8, left: 4),
                                    child: Text(
                                      'Available times on ${_weekdays[_selectedDate.weekday - 1]}, ${_months[_selectedDate.month - 1]} ${_selectedDate.day}',
                                      style: theme.textTheme.labelLarge?.copyWith(
                                        color: colors.onSurfaceVariant,
                                        fontWeight: FontWeight.w600,
                                      ),
                                    ),
                                  ),

                                  // Morning Section
                                  if (morningSlots.isNotEmpty) ...[
                                    _buildTimeHeader(
                                      icon: Icons.wb_twilight_rounded,
                                      title: 'Morning',
                                      count: morningSlots.length,
                                      context: context,
                                    ),
                                    ...morningSlots.map((slot) => _buildSlotTile(slot, context)),
                                    const SizedBox(height: 12),
                                  ],

                                  // Afternoon Section
                                  if (afternoonSlots.isNotEmpty) ...[
                                    _buildTimeHeader(
                                      icon: Icons.wb_sunny_outlined,
                                      title: 'Afternoon',
                                      count: afternoonSlots.length,
                                      context: context,
                                    ),
                                    ...afternoonSlots.map((slot) => _buildSlotTile(slot, context)),
                                    const SizedBox(height: 12),
                                  ],

                                  // Evening Section
                                  if (eveningSlots.isNotEmpty) ...[
                                    _buildTimeHeader(
                                      icon: Icons.nights_stay_outlined,
                                      title: 'Evening',
                                      count: eveningSlots.length,
                                      context: context,
                                    ),
                                    ...eveningSlots.map((slot) => _buildSlotTile(slot, context)),
                                    const SizedBox(height: 12),
                                  ],
                                ],
                              ),
              ),
            ],
          ),
        );
      },
    );
  }

  Widget _buildTimeHeader({
    required IconData icon,
    required String title,
    required int count,
    required BuildContext context,
  }) {
    final colors = Theme.of(context).colorScheme;
    return Padding(
      padding: const EdgeInsets.fromLTRB(4, 8, 4, 6),
      child: Row(
        children: [
          Icon(icon, size: 16, color: colors.primary),
          const SizedBox(width: 6),
          Text(
            title,
            style: TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.bold,
              color: colors.primary,
            ),
          ),
          const SizedBox(width: 6),
          Container(
            padding: const EdgeInsets.symmetric(horizontal: 6, vertical: 1),
            decoration: BoxDecoration(
              color: colors.primaryContainer,
              borderRadius: BorderRadius.circular(10),
            ),
            child: Text(
              '$count',
              style: TextStyle(
                fontSize: 11,
                fontWeight: FontWeight.bold,
                color: colors.primary,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildSlotTile(DateTime slot, BuildContext context) {
    final theme = Theme.of(context);
    final colors = theme.colorScheme;
    final timeStr = TimeOfDay.fromDateTime(slot).format(context);

    return Card(
      elevation: 0,
      margin: const EdgeInsets.only(bottom: 8),
      color: colors.surfaceContainerLow,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(12),
        side: BorderSide(color: colors.outlineVariant.withValues(alpha: 0.6)),
      ),
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 2),
        leading: Container(
          width: 38,
          height: 38,
          decoration: BoxDecoration(
            color: colors.primaryContainer,
            borderRadius: BorderRadius.circular(10),
          ),
          child: Icon(Icons.schedule_outlined, color: colors.primary, size: 20),
        ),
        title: Text(
          timeStr,
          style: theme.textTheme.titleSmall?.copyWith(
            fontWeight: FontWeight.bold,
          ),
        ),
        subtitle: Text(
          '${widget.durationMinutes} min appointment with ${widget.doctorName}',
          style: theme.textTheme.bodySmall?.copyWith(
            color: colors.onSurfaceVariant,
          ),
        ),
        trailing: FilledButton.tonal(
          style: FilledButton.styleFrom(
            padding: const EdgeInsets.symmetric(horizontal: 14),
          ),
          onPressed: () => Navigator.pop(context, slot),
          child: const Text('Select'),
        ),
        onTap: () => Navigator.pop(context, slot),
      ),
    );
  }
}
