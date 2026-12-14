import { fallback } from "./options.js";

export async function query(options?: {query?: string} | null): Promise<string> {
  if (options === null) throw new TypeError("invalid options");
  if (options === undefined) return "?page=2";
  return options.query ?? fallback();
}
