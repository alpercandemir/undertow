import { mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import ts from "./node_modules/typescript/lib/typescript.js";

if (ts.version !== "5.9.3") throw Error("unexpected compiler");
const output = process.argv[2];

// Only newly emitted ESM can resolve at runtime, including relative imports.
function compile(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    const file = join(dir, entry.name);
    if (entry.isDirectory() && !/^(node_modules|dist|build|out|[.].*)$/i.test(entry.name)) {
      compile(file);
    } else if (entry.isFile() && file.endsWith(".ts") && !file.endsWith(".d.ts")) {
      const result = ts.transpileModule(readFileSync(file, "utf8"), {
        fileName: file,
        reportDiagnostics: true,
        compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ES2022 },
      });
      if (result.diagnostics.some(d => d.category === ts.DiagnosticCategory.Error)) {
        throw Error("TypeScript compilation failed");
      }
      const path = join(output, file.slice(0, -3) + ".js");
      mkdirSync(dirname(path), { recursive: true });
      writeFileSync(path, result.outputText, { flag: "wx" });
    }
  }
}

writeFileSync(join(output, "package.json"), '{"type":"module"}');
compile(".");
