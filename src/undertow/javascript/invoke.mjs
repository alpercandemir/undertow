import { readFileSync, writeFileSync } from "node:fs";
import { observe } from "./values.mjs";

const [source, result] = process.argv.slice(2);
const { target, args } = JSON.parse(readFileSync(source));
writeFileSync(result, JSON.stringify(await observe(target, args)));
