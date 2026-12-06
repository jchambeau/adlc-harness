// ADLC harness for opencode: warn before editing a file claimed by another ticket in progress.
// Install: copy this file to .opencode/plugins/ (one repo) or ~/.config/opencode/plugins/ (all repos).
// Needs the `adlc` CLI on PATH (pip install of this repo).
//
// ADLC_CLAIMS_MODE: ask (default), warn, block, off.
// opencode has no "ask the user" decision for plugins, so "ask" stops the first edit of a
// claimed file with an explanation; the agent checks with the user, and a retry goes through.

const EDIT_TOOLS = new Set(["edit", "write", "patch", "multiedit"]);
const warned = new Set();

export const AdlcClaims = async ({ $, client, directory }) => {
  const refresh = async () => {
    if (!process.env.JIRA_TOKEN) return;
    await $`adlc claims refresh`.cwd(directory).quiet().nothrow();
  };
  refresh(); // fire and forget at startup

  return {
    "tool.execute.before": async (input, output) => {
      const mode = (process.env.ADLC_CLAIMS_MODE ?? "ask").toLowerCase();
      if (mode === "off" || !EDIT_TOOLS.has(input.tool)) return;
      const file = output?.args?.filePath ?? output?.args?.file_path;
      if (!file) return;

      let hits = [];
      try {
        const res = await $`adlc claims check ${file} --format json`.cwd(directory).quiet().nothrow();
        hits = JSON.parse(res.stdout.toString() || "[]");
      } catch {
        return; // never break editing because the check failed
      }
      if (!hits.length) return;

      const who = hits.map((h) => `${h.ticket} (${h.owner || "unassigned"}, area '${h.area}')`).join("; ");
      const msg =
        `${file} is claimed by another ticket in progress: ${who}. ` +
        "Two fixes on the same code cause messy merges: coordinate with the owner before editing.";

      if (mode === "warn") {
        await client.app.log({ body: { service: "adlc-claims", level: "warn", message: msg } });
        return;
      }
      if (mode === "block") throw new Error(msg);
      if (!warned.has(file)) {
        warned.add(file);
        throw new Error(`${msg} Confirm with the user, then retry this edit to proceed.`);
      }
    },
  };
};
