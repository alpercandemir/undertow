import ts from "./node_modules/typescript/lib/typescript.js";

export function exportsIn(path, text) {
  const file = ts.createSourceFile(path, text, ts.ScriptTarget.Latest, true);
  if (file.parseDiagnostics.length) return null;
  const declarations = new Map();
  function add(name, item) {
    const prior = declarations.get(name);
    if (prior) {
      item.reason = "ambiguous declaration";
      item.text = prior.text + "\n" + item.text;
    }
    declarations.set(name, item);
  }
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
        add(name, { text: value.getText(file), reason: "variable declaration" });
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
      declaration.node = node;
    }
    add(name, declaration);
  }
  return declarations;
}
