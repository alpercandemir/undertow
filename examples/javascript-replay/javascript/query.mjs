export async function query(options) {
  if (options === null) throw new TypeError("invalid options");
  if (options === undefined) return "?page=2";
  return options.query ?? "?page=2";
}
