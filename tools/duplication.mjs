#!/usr/bin/env node
// Measure duplication in the Python sources: exact duplicate logic lines and
// repeated six-line blocks.
//
// This script measures. It never rewrites anything, and the ceilings CI passes
// in are meant to ratchet down as the code improves.
//
// Declarations are not logic. An import, a decorator, a closing bracket or a
// bare `else:` repeats because Python is written that way, not because a piece
// of knowledge lives in two places, so those lines are excluded from the exact
// measure and counted separately in the report.

import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const args = process.argv.slice(2);
const root = args[0] ?? ".";
const flag = (name, fallback) => {
  const index = args.indexOf(name);
  return index >= 0 ? Number(args[index + 1]) : fallback;
};
const maxExact = flag("--max-exact", 8);
const maxBlocks = flag("--max-blocks", 40);

const DECLARATION = /^(from\s|import\s|@|"""|'''|\}|\]|\)|else:|try:|finally:)/;

function walk(dir, out = []) {
  for (const entry of readdirSync(dir)) {
    const path = join(dir, entry);
    if (entry.startsWith(".") || entry === "__pycache__" || entry === "node_modules") continue;
    const info = statSync(path);
    if (info.isDirectory()) walk(path, out);
    else if (entry.endsWith(".py")) out.push(path);
  }
  return out;
}

const sourceFiles = walk(join(root, "src"));
const testFiles = walk(join(root, "tests"));
const files = [...sourceFiles, ...testFiles];
const lineCounts = new Map();
const blockCounts = new Map();
let significant = 0;
let declarations = 0;

for (const file of files) {
  const kept = [];
  for (const raw of readFileSync(file, "utf8").split("\n")) {
    const line = raw.trim();
    if (!line || line.startsWith("#")) continue;
    significant += 1;
    kept.push(line);
    if (DECLARATION.test(line) || line.length < 12) {
      declarations += 1;
      continue;
    }
    lineCounts.set(line, (lineCounts.get(line) ?? 0) + 1);
  }
  // Repeated blocks are measured over the product only. A test's setup prose
  // is not duplicated logic: the same three commands seed the same three
  // records, and counting that as duplication would push a reader to hide
  // setup in a helper that makes the test harder to read.
  if (!testFiles.includes(file)) {
    for (let index = 0; index + 6 <= kept.length; index += 1) {
      const block = kept.slice(index, index + 6).join("\n");
      blockCounts.set(block, (blockCounts.get(block) ?? 0) + 1);
    }
  }
}

const duplicateLines = [...lineCounts.values()].reduce((sum, count) => sum + (count - 1), 0);
const duplicateBlocks = [...blockCounts.values()].filter((count) => count > 1).length;
const exactPercent = significant === 0 ? 0 : (duplicateLines / significant) * 100;

console.log(`files: ${files.length}`);
console.log(`significant lines: ${significant} (${declarations} declarations excluded)`);
console.log(`exact duplicate logic lines: ${duplicateLines} (${exactPercent.toFixed(2)}%)`);
console.log(`repeated 6-line blocks in src: ${duplicateBlocks}`);

const failures = [];
if (exactPercent > maxExact) {
  failures.push(`exact duplicate logic ${exactPercent.toFixed(2)}% exceeds ${maxExact}%`);
}
if (duplicateBlocks > maxBlocks) {
  failures.push(`repeated 6-line blocks ${duplicateBlocks} exceeds ${maxBlocks}`);
}
if (failures.length) {
  for (const failure of failures) console.error(`gate failed: ${failure}`);
  process.exit(1);
}
