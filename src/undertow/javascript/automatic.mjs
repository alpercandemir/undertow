// Parse only supplied blobs. Never resolve imports, tsconfig or project plugins.
import { readFileSync, writeFileSync } from "node:fs";
import ts from "./node_modules/typescript/lib/typescript.js";
import { exportsIn } from "./declarations.mjs";

if (ts.version !== "5.9.3") throw Error("unexpected compiler");

function parameterKind(node) {
  const type = node.parameters[0]?.type;
  if (!type) return "inferred";
  const variants = ts.isUnionTypeNode(type) ? type.types : [type];
  const concrete = variants.filter(t => t.kind !== ts.SyntaxKind.UndefinedKeyword &&
    !(ts.isLiteralTypeNode(t) && t.literal.kind === ts.SyntaxKind.NullKeyword));
  if (concrete.length !== 1) return null;
  const [value] = concrete;
  const primitives = [ts.SyntaxKind.BooleanKeyword, ts.SyntaxKind.StringKeyword, ts.SyntaxKind.NumberKeyword];
  if (primitives.includes(value.kind)) return value.kind;
  if (ts.isTypeLiteralNode(value) && value.members.length &&
      value.members.every(f => ts.isPropertySignature(f) && ts.isIdentifier(f.name) &&
        f.questionToken && primitives.includes(f.type?.kind))) return value.kind;
  return null;
}

function samples(node) {
  if (!node.parameters.length) return [[]];
  const [arg] = node.parameters;
  const kind = parameterKind(node);
  const properties = new Map();
  const values = [];
  function addProperty(key, type) {
    if (!/^[a-zA-Z_]\w{0,48}$/.test(key) || key === "__proto__") return;
    if (!properties.has(key)) properties.set(key,
      type === ts.SyntaxKind.NumberKeyword ? 0 : type === ts.SyntaxKind.BooleanKeyword ? false : "");
  }
  function visit(n) {
    if (ts.isPropertyAccessExpression(n) && ts.isIdentifier(n.expression) &&
        n.expression.text === arg.name.text && n.name.text !== "length" &&
        !ts.isCallExpression(n.parent)) addProperty(n.name.text);
    if (ts.isBinaryExpression(n) && /^(===?|!==?|[<>]=?)$/.test(n.operatorToken.getText())) {
      for (const [operand, literal] of [[n.left, n.right], [n.right, n.left]]) {
        if (!ts.isIdentifier(operand) || operand.text !== arg.name.text) continue;
        if (ts.isNumericLiteral(literal) || (ts.isPrefixUnaryExpression(literal) &&
            literal.operator === ts.SyntaxKind.MinusToken && ts.isNumericLiteral(literal.operand))) {
          const x = Number(literal.getText());
          if (Math.abs(x) <= 1e9) values.push(x - 1, x, x + 1);
        } else if (ts.isStringLiteral(literal) && /^[a-zA-Z_-]{1,16}$/.test(literal.text)) {
          values.push(literal.text);
        }
      }
    }
    ts.forEachChild(n, visit);
  }
  for (const type of arg.type?.types ?? [arg.type]) {
    if (type && ts.isTypeLiteralNode(type)) {
      for (const field of type.members) {
        if (ts.isPropertySignature(field) && field.name.text) addProperty(field.name.text, field.type?.kind);
      }
    }
  }
  visit(node.body);
  const cases = [];
  if (arg.questionToken || arg.initializer || properties.size) cases.push([]);
  if (properties.size) {
    cases.push([{}]);
    for (const [key, value] of properties) cases.push([{[key]: value}]);
  } else if (kind === ts.SyntaxKind.BooleanKeyword) cases.push([false], [true]);
  else if (kind === ts.SyntaxKind.StringKeyword) cases.push([""], ["a"]);
  else if (!values.length && kind === ts.SyntaxKind.NumberKeyword) cases.push([0], [1], [-1]);
  else if (!values.length) cases.push([0], [false]);
  return [...cases, ...values.map(v => [v])];
}

const pairs = JSON.parse(readFileSync(process.argv[2], "utf8"));
const targets = [], excluded = [];
for (const [path, before, after] of pairs) {
  const left = exportsIn(path, before), right = exportsIn(path, after);
  if (!left || !right) {
    excluded.push({path, reason: "invalid declaration"});
    continue;
  }
  const count = targets.length;
  for (const name of new Set([...left.keys(), ...right.keys()])) {
    const a = left.get(name), b = right.get(name);
    if (a?.text === b?.text) continue;
    const item = {target: path + "::" + name};
    targets.push(item);
    if (!a || !b || a.reason || b.reason || a.arity !== b.arity) {
      item.reason = a?.reason ?? b?.reason ?? "missing or changed signature";
      continue;
    }
    if (!parameterKind(a.node) || parameterKind(a.node) !== parameterKind(b.node)) {
      item.reason = "unsupported or changed parameter type";
      continue;
    }
    item.call = {module: "./" + path, export: name};
    const samplesByValue = new Map();
    for (const args of [...samples(a.node), ...samples(b.node)]) samplesByValue.set(JSON.stringify(args), args);
    item.inputs = [...samplesByValue.values()];
    item.adapter = "javascript";
  }
  if (targets.length === count) excluded.push({path, reason: "no changed direct export"});
}
writeFileSync(process.argv[3], JSON.stringify({targets, excluded, node: process.version, typescript: ts.version}));
