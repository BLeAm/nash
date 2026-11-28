#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';

const typePat = /^type.*(?:\r?\n[ \t]+.*)*/gm;
const procPat = /^proc\b(?:[^=(){}]|\([^)]*\)|\{[^}]*\})*=/gm;

function getFiles(dir) {
  let results = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const fullPath = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      results = results.concat(getFiles(fullPath));
    } else if (entry.isFile() && path.extname(entry.name) !== '.bak') {
      results.push(fullPath.split(path.sep).join('/'));
    }
  }
  return results;
}

// ใช้การเปรียบเทียบ < และ > เพื่อให้เรียงลำดับแบบ ASCII/Code point เหมือน sorted() ของ Python เป๊ะๆ
const files = getFiles('src').sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));

const sections = [
  "### This file consists of the Nash project's structure and all interfaces within each file, helping the user and AI communicate, reference, and collaborate to develop the project.\n\n" +
  "=====================\nProject structure\n\n./nash.nim\n" +
  files.map(f => `./${f}`).join('\n'),

  "\n=======================\nInterfaces within each file.\n\n\n" +
  `------------- ./nash.nim ------------\n${fs.readFileSync('nash.nim', 'utf-8')}\n`
];

for (const f of files) {
  const data = fs.readFileSync(f, 'utf-8');
  const typeMatches = data.match(typePat) || [];
  const procMatches = data.match(procPat) || [];
  const matches = [...typeMatches, ...procMatches].join('\n');
  sections.push(`------------- ./${f} ------------\n${matches}\n`);
}

fs.writeFileSync('interfaces.txt', sections.join('\n'), 'utf-8');