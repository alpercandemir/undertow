import { readFileSync, readdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import ts from "./node_modules/typescript/lib/typescript.js";

if (ts.version !== "5.9.3") throw Error("unexpected compiler");
const [base, output] = process.argv.slice(2);
const notes = [];
const suggestions = [];

function sources(root, dir = "", files = new Map()) {
  for (const entry of readdirSync(join(root, dir), { withFileTypes: true })) {
    const path = join(dir, entry.name);
    if (entry.isDirectory() && !/^(node_modules|dist|build|out|[.].*)$/i.test(entry.name)) {
      sources(root, path, files);
    } else if (entry.isFile() && /\.(js|mjs|cjs|ts|jsx|tsx|mts|cts)$/.test(path)) {
      files.set(path, join(root, path));
    }
  }
  return files;
}

function exportsIn(path, text) {
  const file = ts.createSourceFile(path, text, ts.ScriptTarget.Latest, true);
  if (file.parseDiagnostics.length) return null;
  const declarations = new Map();
  for (const node of file.statements) {
    if (ts.isExportDeclaration(node) || ts.isExportAssignment(node)) {
      declarations.set("indirect export #" + declarations.size,
                       { text: node.getText(file), reason: "requires a direct function declaration" });
      continue;
    }
    if (!node.modifiers?.some(m => m.kind === ts.SyntaxKind.ExportKeyword)) continue;
    if (ts.isVariableStatement(node)) {
      for (const value of node.declarationList.declarations) {
        const name = value.name.text ?? "binding #" + declarations.size;
        declarations.set(name, { text: value.getText(file), reason: "variable declaration" });
      }
      continue;
    }
    const name = node.name?.text ?? "unnamed";
    const declaration = { text: node.getText(file) };
    if (!ts.isFunctionDeclaration(node) || !node.body || node.asteriskToken ||
        node.modifiers.some(m => m.kind === ts.SyntaxKind.DefaultKeyword)) {
      declaration.reason = "requires a named non-generator function declaration";
    } else if (node.parameters.length > 1 || node.parameters.some(p => !ts.isIdentifier(p.name) || p.dotDotDotToken)) {
      declaration.reason = "requires zero or one simple parameter";
    } else {
      declaration.arity = node.parameters.length;
    }
    declarations.set(name, declaration);
  }
  return declarations;
}

function compare(path, before, after) {
  const left = exportsIn(path, before);
  const right = exportsIn(path, after);
  if (!left || !right) return notes.push(path + ": unable to parse source");
  let changed = false;
  for (const name of new Set([...left.keys(), ...right.keys()])) {
    const a = left.get(name), b = right.get(name);
    if (a?.text === b?.text) continue;
    changed = true;
    if (!a || !b || a.reason || b.reason || a.arity !== b.arity) {
      const reason = b?.reason ?? a?.reason ?? (!a || !b ? "missing on one side" : "parameter count changed");
      notes.push(path + ": unsupported export " + name + " (" + reason + ")");
      continue;
    }
    suggestions.push({ module: "./" + path, export: name, arity: b.arity });
  }
  if (!changed) notes.push(path + ": no changed named ESM function declaration");
}

const left = sources(base);
const right = sources(".");
let examined = 0;
for (const path of [...new Set([...left.keys(), ...right.keys()])].sort()) {
  if (!left.has(path) || !right.has(path)) {
    notes.push(path + ": source required on both revisions");
    continue;
  }
  const before = readFileSync(left.get(path), "utf8"), after = readFileSync(right.get(path), "utf8");
  if (before === after) continue;
  if (++examined > 12) {
    notes.push("Stopped after twelve modified source files");
    break;
  }
  const sibling = path.slice(0, -3) + ".ts";
  if (!/\.(mjs|js|ts)$/.test(path) || path.endsWith(".d.ts")) {
    notes.push(path + ": discovery requires an ESM .mjs, .js or .ts source");
  } else if (path.endsWith(".js") && (left.has(sibling) || right.has(sibling))) {
    notes.push(path + ": possible stale output beside a TypeScript source");
  } else {
    compare(path, before, after);
  }
}
writeFileSync(output, JSON.stringify({ suggestions, notes }));
