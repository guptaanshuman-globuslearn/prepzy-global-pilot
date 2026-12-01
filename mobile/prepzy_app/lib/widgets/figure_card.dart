import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter_svg/flutter_svg.dart';

import '../models/practice.dart';
import '../util/math_text.dart';

/// A question's figure (geometry diagram or graph). The picture is drawn from the server's SVG data URI; screen readers
/// get the description instead of the picture, plus the table of what the figure labels.
class FigureCard extends StatelessWidget {
  const FigureCard(this.figure, {super.key});

  final Figure figure;

  Uint8List? _bytes() {
    final b64 = figure.svgBase64;
    if (b64 == null) return null;
    try {
      return base64Decode(b64);
    } on FormatException {
      return null;
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final bytes = _bytes();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Semantics(
          image: true,
          label: figure.alt,
          child: ExcludeSemantics(
            child: Container(
              key: const Key('question-figure'),
              decoration: BoxDecoration(
                color: Colors.white,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: theme.colorScheme.outlineVariant),
              ),
              padding: const EdgeInsets.all(4),
              child: bytes == null
                  ? Padding(
                      padding: const EdgeInsets.all(12),
                      child: Text(figure.alt, style: theme.textTheme.bodyMedium),
                    )
                  : AspectRatio(
                      aspectRatio: 640 / 380,
                      child: SvgPicture.memory(bytes, fit: BoxFit.contain),
                    ),
            ),
          ),
        ),
        if (figure.caption != null && figure.caption!.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 4),
            child: Text(figure.caption!, style: theme.textTheme.bodySmall),
          ),
        // DataTable asserts at least one column and one cell per column in every row; a table the server sent in
        // another shape is skipped (the description above still carries the meaning).
        if (figure.rows.isNotEmpty && figure.headers.isNotEmpty)
          Theme(
            data: theme.copyWith(dividerColor: Colors.transparent),
            child: ExpansionTile(
              key: const Key('figure-table'),
              tilePadding: EdgeInsets.zero,
              title: Text('Figure as a table', style: theme.textTheme.bodyMedium),
              children: [
                Align(
                  alignment: Alignment.centerLeft,
                  child: SingleChildScrollView(
                    scrollDirection: Axis.horizontal,
                    child: DataTable(
                      columns: [
                        for (final h in figure.headers) DataColumn(label: Text(typesetPlain(h))),
                      ],
                      rows: [
                        for (final r in figure.rows)
                          DataRow(cells: [
                            for (var i = 0; i < figure.headers.length; i++)
                              DataCell(Text(typesetPlain(i < r.length ? r[i] : ''))),
                          ]),
                      ],
                    ),
                  ),
                ),
              ],
            ),
          ),
      ],
    );
  }
}
