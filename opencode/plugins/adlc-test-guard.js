// ADLC harness for opencode: on bug-fix branches, block edits to committed tests and eval cases.
// Same rule as the Claude Code hook (hooks/test_guard.py): write the failing test, commit it,
// then fix the code without touching it. Needs the `adlc` CLI on PATH.
//
// ADLC_TEST_GUARD: block (default), ask, warn, off.
// opencode has no "ask the user" decision for plugins, so "ask" stops the first edit of a
// protected file with an explanation; the agent checks with the user, and a retry goes through.

const EDIT_TOOLS = new Set(["edit", "write", "patch", "multiedit"]);
const warned = new Set();

export const AdlcTestGuard = async ({ $, client, directory }) => ({
  "tool.execute.before": async (input, output) => {
    const mode = (process.env.ADLC_TEST_GUARD ?? "block").toLowerCase();
    if (mode === "off" || !EDIT_TOOLS.has(input.tool)) return;
    const file = output?.args?.filePath ?? output?.args?.file_path;
    if (!file) return;

    let verdict;
    try {
      const res = await $`adlc testguard check ${file} --format json`.cwd(directory).quiet().nothrow();
      verdict = JSON.parse(res.stdout.toString() || "{}");
    } catch {
      return; // never break editing because the check failed
    }
    if (!verdict || verdict.allowed !== false) return;

    if (mode === "warn") {
      await client.app.log({ body: { service: "adlc-test-guard", level: "warn", message: verdict.reason } });
      return;
    }
    if (mode === "ask" && warned.has(file)) return;
    warned.add(file);
    throw new Error(mode === "ask" ? `${verdict.reason} Confirm with the user, then retry.` : verdict.reason);
  },
});
