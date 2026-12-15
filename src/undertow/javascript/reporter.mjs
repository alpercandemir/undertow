import { pathToFileURL } from "node:url";

function evidence(results, summary) {
  if (results.length !== 1 || summary?.counts.tests !== 1) return {};
  const {type, data} = results[0];
  const {name, file, details, line} = data;
  if (data.skip || data.todo || data.nesting || details.type !== "test") return {};
  if (type === "test:pass" && summary.success && summary.counts.passed === 1) {
    return {name, file, line, status: "pass"};
  }
  const error = details.error;
  const cause = error?.cause;
  // Never forward project messages, stacks or source paths as diagnostics.
  if (cause?.message === "module missing or outside snapshot" ||
      cause?.message === "project test hooks are unsupported") {
    return {unavailable: cause.message};
  }
  if (type !== "test:fail" || summary.success || summary.counts.failed !== 1 ||
      error?.failureType !== "testCodeFailure" || cause?.code !== "ERR_ASSERTION" ||
      cause.operator !== "deepStrictEqual") return {};

  const frame = cause.stack.split("\n").find(s => s.startsWith("    at "));
  const location = frame?.match(/\((file:.*):(\d+):(\d+)\)$/);
  if (!location || location[1] !== pathToFileURL(file).href) return {};
  return {name, file, line, status: "assertion_failed", assertionLine: Number(location[2]),
          actual: cause.actual, expected: cause.expected};
}

// Emit only runner evidence. Send application output through the bounded pipe.
export default async function* report(events) {
  const results = [];
  const selected = process.env.UNDERTOW_TEST_FILE;
  let fileSummary, summary;
  let clean = true;
  for await (const {type, data} of events) {
    if (selected && data.file && data.file !== selected) {
      if (type === "test:fail" || (type === "test:summary" && !data.success)) clean = false;
      continue;
    }
    if (type === "test:stdout" || type === "test:stderr") {
      process.stderr.write(data.message);
      if (fileSummary) clean = false;
    }
    // Node can still count just one failed assertion after a late uncaught error.
    if (type === "test:diagnostic" && data.file) clean = false;
    if (type === "test:pass" || type === "test:fail") results.push({type, data});
    if (type === "test:summary") {
      if (data.file) fileSummary = data;
      else summary = data;
    }
  }
  const consistent = clean && fileSummary && summary && fileSummary.file === results[0]?.data.file &&
    fileSummary.success === summary.success && fileSummary.counts.tests === 1;
  if (selected) summary = fileSummary;
  yield JSON.stringify(consistent ? evidence(results, summary) : {});
}
