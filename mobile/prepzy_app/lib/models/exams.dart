import '../util/json.dart';

/// An exam section (a "cartridge" on the server). Only [openExams] sections can be practised or checked; the
/// server refuses the rest with 403 coming_soon (src/prepzy_check/catalog.py).
class ExamSection {
  const ExamSection(this.cartridge, this.family, this.name, this.blurb);

  final String cartridge;

  /// sat | gre | gmat
  final String family;
  final String name;
  final String blurb;
}

/// The three sections that are open in this release: catalog.LIVE = sat_math, gre_quant, gmat_quant.
const List<ExamSection> openExamSections = <ExamSection>[
  ExamSection('sat_math', 'sat', 'SAT Math', 'Digital SAT maths'),
  ExamSection('gre_quant', 'gre', 'GRE Quant', 'GRE Quantitative Reasoning'),
  ExamSection('gmat_quant', 'gmat', 'GMAT Quant', 'GMAT Quantitative Reasoning'),
];

/// Display names of every section the server knows (EXAMS in web/app.html).
const Map<String, String> examNames = <String, String>{
  'sat_math': 'SAT Math',
  'sat_rw': 'SAT Reading & Writing',
  'act_math': 'ACT Math',
  'act_english': 'ACT English & Reading',
  'act_science': 'ACT Science',
  'gre_quant': 'GRE Quant',
  'gre_verbal': 'GRE Verbal',
  'gmat_quant': 'GMAT Quant',
  'gmat_verbal': 'GMAT Verbal',
  'gmat_di': 'GMAT Data Insights',
  'lsat': 'LSAT',
  'ielts_english': 'IELTS',
  'toefl_english': 'TOEFL',
};

String examName(String cartridge) => examNames[cartridge] ?? cartridge;

/// GET /v1/platform (public): `coming_soon` (cartridge ids), `coming_soon_exams`, `disabled_exams` (families).
class PlatformInfo {
  const PlatformInfo({
    required this.comingSoon,
    required this.disabledFamilies,
  });

  final Set<String> comingSoon;
  final Set<String> disabledFamilies;

  /// Used when the call fails: everything except the three open sections is coming soon.
  static PlatformInfo fallback() {
    final open = openExamSections.map((e) => e.cartridge).toSet();
    return PlatformInfo(
      comingSoon: examNames.keys.where((k) => !open.contains(k)).toSet(),
      disabledFamilies: <String>{},
    );
  }

  factory PlatformInfo.fromJson(Map<String, dynamic> j) => PlatformInfo(
        comingSoon: strList(j['coming_soon']).toSet(),
        disabledFamilies: strList(j['disabled_exams']).toSet(),
      );

  /// Open sections: in the release list, not coming soon, not switched off.
  List<ExamSection> get open => openExamSections
      .where((e) =>
          !comingSoon.contains(e.cartridge) &&
          !disabledFamilies.contains(e.family))
      .toList(growable: false);

  /// Everything shown as "coming soon", with names, in a stable order.
  List<String> get comingSoonNames {
    final ids = <String>{...comingSoon};
    for (final e in openExamSections) {
      if (disabledFamilies.contains(e.family)) ids.add(e.cartridge);
    }
    final names = ids.map(examName).toList()..sort();
    return names;
  }
}
