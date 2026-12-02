import 'package:flutter/material.dart';

import '../api/api_exception.dart';
import '../theme.dart';
import '../util/math_text.dart';

/// Two panes side by side on a wide screen (tablet, landscape); one column on a phone. The reading order is
/// always [primary] then [secondary], which is also the screen-reader order.
class TwoPane extends StatelessWidget {
  const TwoPane({
    super.key,
    required this.primary,
    required this.secondary,
    this.breakpoint = 840,
    this.padding = const EdgeInsets.all(16),
    this.secondaryFirstWhenNarrow = false,
  });

  /// On a phone, show [secondary] above [primary] (for example the server's feedback above the question, so it is
  /// seen without scrolling). Wide screens keep primary on the left.
  final bool secondaryFirstWhenNarrow;

  final Widget primary;
  final Widget secondary;
  final double breakpoint;
  final EdgeInsets padding;

  @override
  Widget build(BuildContext context) {
    return LayoutBuilder(builder: (context, constraints) {
      if (constraints.maxWidth >= breakpoint) {
        return Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Expanded(
              flex: 5,
              child: SingleChildScrollView(padding: padding, child: primary),
            ),
            const VerticalDivider(width: 1),
            Expanded(
              flex: 4,
              child: SingleChildScrollView(padding: padding, child: secondary),
            ),
          ],
        );
      }
      return SingleChildScrollView(
        padding: padding,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: secondaryFirstWhenNarrow
              ? [secondary, const SizedBox(height: 16), primary]
              : [primary, const SizedBox(height: 16), secondary],
        ),
      );
    });
  }
}

/// Centres content in a readable column on very wide screens.
class ReadableColumn extends StatelessWidget {
  const ReadableColumn({super.key, required this.child, this.maxWidth = 640});

  final Widget child;
  final double maxWidth;

  @override
  Widget build(BuildContext context) => Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(
          constraints: BoxConstraints(maxWidth: maxWidth),
          child: child,
        ),
      );
}

/// Question or choice text with the LaTeX-like markup turned into readable Unicode (port of web mathText).
class MathText extends StatelessWidget {
  const MathText(this.text, {super.key, this.style});

  final String text;
  final TextStyle? style;

  @override
  Widget build(BuildContext context) {
    final readable = typesetPlain(text);
    return Text(
      readable,
      style: style ?? Theme.of(context).textTheme.bodyLarge,
      semanticsLabel: readable,
    );
  }
}

/// A 48 dp answer button. In a single-choice question it behaves like a radio button, in a multi-choice
/// question like a checkbox; either way the screen reader hears "Choice A, <text>, selected".
class ChoiceButton extends StatelessWidget {
  const ChoiceButton({
    super.key,
    required this.letter,
    required this.text,
    required this.selected,
    required this.onTap,
    this.multi = false,
  });

  final String letter;
  final String text;
  final bool selected;
  final bool multi;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final label = 'Choice $letter, ${typesetPlain(text)}';
    return Semantics(
      button: true,
      selected: selected,
      enabled: onTap != null,
      inMutuallyExclusiveGroup: !multi,
      label: label,
      excludeSemantics: true,
      onTap: onTap,
      child: Material(
        color: selected ? Brand.highlight : Colors.transparent,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(12),
          side: BorderSide(
            color: selected ? Brand.ink : scheme.outline,
            width: selected ? 2 : 1,
          ),
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(12),
          onTap: onTap,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: kMinTarget),
            child: Padding(
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
              child: Row(
                children: [
                  Text(
                    '$letter.',
                    style: Theme.of(context).textTheme.titleMedium?.copyWith(
                          color: selected ? Brand.ink : scheme.onSurface,
                          fontWeight: FontWeight.w700,
                        ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: MathText(
                      text,
                      style: Theme.of(context).textTheme.bodyLarge?.copyWith(
                            color: selected ? Brand.ink : scheme.onSurface,
                          ),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}

/// The friendly failure state. Offline and slow-network failures get a Try again button; "needs a pass" and
/// "coming soon" get a plain message and no purchase button (the app sells nothing).
class ErrorPanel extends StatelessWidget {
  const ErrorPanel({super.key, required this.error, this.onRetry});

  final ApiException error;
  final VoidCallback? onRetry;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final canRetry = onRetry != null &&
        !error.needsPass &&
        error.code != 'coming_soon' &&
        // a wrong password sent again is still wrong (and spends sign-in attempts)
        error.code != 'bad_credentials' &&
        !error.isLegalReaccept;
    return Semantics(
      liveRegion: true,
      container: true,
      child: Container(
        padding: const EdgeInsets.all(16),
        decoration: BoxDecoration(
          color: scheme.errorContainer,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: scheme.error),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              error.isOffline ? 'No connection' : 'That did not work',
              style: Theme.of(context).textTheme.titleMedium,
            ),
            const SizedBox(height: 6),
            Text(error.message),
            if (canRetry) ...[
              const SizedBox(height: 12),
              OutlinedButton.icon(
                onPressed: onRetry,
                icon: const Icon(Icons.refresh),
                label: const Text('Try again'),
              ),
            ],
          ],
        ),
      ),
    );
  }
}

class LoadingBlock extends StatelessWidget {
  const LoadingBlock({super.key, this.label = 'Loading'});

  final String label;

  @override
  Widget build(BuildContext context) => Semantics(
        label: label,
        liveRegion: true,
        child: Padding(
          padding: const EdgeInsets.all(32),
          child: Center(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const CircularProgressIndicator(),
                const SizedBox(height: 12),
                Text(label),
              ],
            ),
          ),
        ),
      );
}

/// "Saved on this device": shown next to any text field whose draft is kept locally.
class SavedOnDeviceNote extends StatelessWidget {
  const SavedOnDeviceNote({super.key, required this.saved});

  final bool saved;

  @override
  Widget build(BuildContext context) {
    final style = Theme.of(context).textTheme.bodySmall;
    return Semantics(
      liveRegion: true,
      child: Text(
        saved
            ? 'Saved on this device. It is removed when you sign out.'
            : 'Your draft is kept on this device as you type.',
        style: style,
      ),
    );
  }
}

/// Section heading that screen readers can jump to.
class Heading extends StatelessWidget {
  const Heading(this.text, {super.key});

  final String text;

  @override
  Widget build(BuildContext context) => Semantics(
        header: true,
        child: Text(text, style: Theme.of(context).textTheme.titleLarge),
      );
}
