import 'package:material_ui/material_ui.dart';

/// Layout classes shared by Android phones and resizable Windows windows.
enum LayoutSize { compact, medium, expanded }

LayoutSize layoutSizeOf(BuildContext context) {
  final w = MediaQuery.sizeOf(context).width;
  if (w < 600) return LayoutSize.compact;
  if (w < 1024) return LayoutSize.medium;
  return LayoutSize.expanded;
}

/// Grid columns for picture cards: 3 on a portrait phone, up to 5 on a wide window.
int cardColumnsFor(double width) {
  if (width < 420) return 3;
  if (width < 700) return 4;
  return 5;
}

/// Standard page body: safe area on phones, centred max-width column and window padding on
/// desktop, and scrolling so content never overflows when the window is resized.
class PageBody extends StatelessWidget {
  const PageBody({super.key, required this.child, this.maxWidth = 760, this.scroll = true, this.padding});

  final Widget child;
  final double maxWidth;
  final bool scroll;
  final EdgeInsetsGeometry? padding;

  @override
  Widget build(BuildContext context) {
    final size = layoutSizeOf(context);
    final pad = padding ??
        EdgeInsets.symmetric(horizontal: size == LayoutSize.compact ? 16 : 32, vertical: size == LayoutSize.compact ? 12 : 24);
    Widget content = Padding(padding: pad, child: child);
    if (scroll) content = SingleChildScrollView(child: content);
    return SafeArea(
      child: Align(
        alignment: Alignment.topCenter,
        child: ConstrainedBox(constraints: BoxConstraints(maxWidth: maxWidth), child: content),
      ),
    );
  }
}
