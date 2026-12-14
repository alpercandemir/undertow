import { realpathSync } from "node:fs";
import { isBuiltin, registerHooks } from "node:module";
import { resolve, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

// JSON.stringify alone drops properties, invokes getters and converts NaN to null.
export function returned(value) {
  const ancestors = new Set();
  // Leave six levels of the v1 nesting limit for the response envelope.
  const maxDepth = 64 - 6;
  let remaining = 262144;

  function inspect(item, depth) {
    if (depth > maxDepth || --remaining < 0) return "value exceeds protocol limits";
    if (item === null || typeof item === "boolean") return;
    if (typeof item === "string") {
      remaining -= item.length;
      if (remaining < 0) return "string exceeds protocol limits";
      if (!item.isWellFormed()) return "invalid Unicode";
      return;
    }
    if (typeof item === "number") {
      if (!Number.isFinite(item)) return "non-finite number";
      if (Object.is(item, -0)) return "negative zero";
      if (Number.isInteger(item) && !Number.isSafeInteger(item)) return "unsafe integer";
      return;
    }
    if (typeof item !== "object") return typeof item;
    if (ancestors.has(item)) return "cyclic value";
    const array = Array.isArray(item);
    const proto = Object.getPrototypeOf(item);
    if (array ? proto !== Array.prototype : proto !== null && proto !== Object.prototype) {
      return "expected a plain object or array";
    }
    ancestors.add(item);
    const keys = Reflect.ownKeys(item);
    if (array && keys.length !== item.length + 1) return "sparse or extended array";
    for (const [index, key] of keys.entries()) {
      if (array && key === "length") continue;
      if (array && key !== String(index)) return "non-index array key";
      if (typeof key !== "string" || !key.isWellFormed()) return "invalid object key";
      const field = Object.getOwnPropertyDescriptor(item, key);
      if (!field.enumerable || !Object.hasOwn(field, "value")) return "hidden property or accessor";
      const reason = inspect(field.value, depth + 1);
      if (reason) return reason;
    }
    ancestors.delete(item);
  }

  const reason = inspect(value, 0);
  return reason ? { unsupported: reason } : { returned: value };
}

function failure(kind, error) {
  if (!(error instanceof Error) || !error.constructor.name) {
    return { unsupported: kind + " without a named Error" };
  }
  return { raised: kind + ":" + error.constructor.name };
}

async function invoke(target, args) {
  const exports = await import(pathToFileURL(resolve(target.module)));
  const api = exports["module.exports"] ?? exports;
  const fn = Object.hasOwn(api, target.export) && api[target.export];
  if (typeof fn !== "function") return { unavailable: "missing or non-callable export" };

  if (/^class\b/.test(Function.prototype.toString.call(fn))) {
    return { unavailable: "unsupported class export" };
  }

  let value;
  try {
    value = fn(...args);
  } catch (error) {
    return failure("throw", error);
  }
  try {
    value = await value;
  } catch (error) {
    return failure("reject", error);
  }
  return returned(value);
}

export async function observe(target, args, standalone = false) {
  // Check even lazy imports. A caught resolution failure can select a fallback
  // implementation from a different environment, so invalidate the whole call.
  let moduleFailure;
  const root = realpathSync(".") + sep;
  const hooks = registerHooks({
    resolve(specifier, context, next) {
      try {
        const resolved = next(specifier, context);
        // A failing afterEach can be hidden behind an assertion failure.
        if (standalone && resolved.url === "node:test") moduleFailure = "project test hooks are unsupported";
        if (!isBuiltin(resolved.url)) {
          const file = realpathSync(fileURLToPath(resolved.url));
          if (!file.startsWith(root) || !/\.(c?js|mjs|json)$/.test(file)) {
            throw new Error("outside source tree");
          }
        }
        return resolved;
      } catch (error) {
        moduleFailure = "module missing or outside snapshot";
        throw error;
      }
    },
  });

  // Keep even a promise without timers alive until the process deadline.
  const pending = setInterval(() => {}, 60000);
  try {
    const outcome = await invoke(target, args).catch(() => ({ unavailable: "module or export failed to load" }));
    return moduleFailure ? { unavailable: moduleFailure } : outcome;
  } finally {
    clearInterval(pending);
    hooks.deregister();
  }
}
