import 'dart:io';

void main() {
  final typePat = RegExp(r'^type.*(?:\r?\n[ \t]+.*)*', multiLine: true);
  final procPat = RegExp(r'^proc\b(?:[^=(){}]|\([^)]*\)|\{[^}]*\})*=', multiLine: true);

  final files = Directory('src')
      .listSync(recursive: true)
      .whereType<File>()
      .where((f) => !f.path.endsWith('.bak'))
      .map((f) => f.path.replaceAll(r'\', '/'))
      .toList()
    ..sort();

  final sections = <String>[
    "### This file consists of the Nash project's structure and all interfaces within each file, helping the user and AI communicate, reference, and collaborate to develop the project.\n\n"
    "=====================\nProject structure\n\n./nash.nim\n"
    "${files.map((f) => './$f').join('\n')}",

    "\n=======================\nInterfaces within each file.\n\n\n"
    "------------- ./nash.nim ------------\n${File('nash.nim').readAsStringSync()}\n"
  ];

  for (final f in files) {
    final data = File(f).readAsStringSync();
    final typeMatches = typePat.allMatches(data).map((m) => m.group(0)!);
    final procMatches = procPat.allMatches(data).map((m) => m.group(0)!);
    final matches = [...typeMatches, ...procMatches].join('\n');
    sections.add("------------- ./$f ------------\n$matches\n");
  }

  File('interfaces.txt').writeAsStringSync(sections.join('\n'));
}