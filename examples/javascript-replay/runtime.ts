export function run(value: unknown): unknown {
  if (value === "later") return Promise.resolve(42);
  if (value === "throw") throw new TypeError();
  if (value === "reject") return Promise.reject(new TypeError());
  if (value === "undefined") return undefined;
  if (value === "pending") return new Promise(() => {});
  return value;
}
