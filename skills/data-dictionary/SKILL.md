---
name: data-dictionary
description: Add or update datapoints in the repo's data dictionary (definition, type, admissible values, input source, golden source, owner) and validate it. Use whenever a ticket introduces, renames or changes data, a field, a column or an input, or when asked what a datapoint means or where it comes from.
---

# Data dictionary

Goal: every datapoint the solution uses is understood: what it means, what values it can take, where it comes from, and what the golden source is. The dictionary lives in the repo, one YAML file per domain under `data/dictionary/`. Example: `adlc template data-dictionary.example`.

## Fields (all required)

`name`, `definition`, `type`, one of `admissible_values` / `range` / `pattern`, `nullable`, `input_source`, `golden_source`, `owner`, `pii`, `status` (`confirmed` or `hypothesis`; a hypothesis needs `hypothesis_id` pointing to the project's Hypotheses log).

## Steps

1. Find the datapoint by name across `data/dictionary/*.yaml`. Reuse an existing one rather than creating a near-duplicate.
2. For a new datapoint, ask the data consultant (accountable for the dictionary) or the SME for anything you cannot find in the code or the project page. Never invent a definition or a golden source: write `TBD` and say who should answer.
3. If the input source is temporary (test file, mock API, S3 extract), set `status: hypothesis`, add `hypothesis_id`, and add the hypothesis to the project log with the `risk-log` skill.
4. Run `adlc dict validate` and fix every error.
5. Run `adlc dict diff --base origin/main` and explain the result:
   - **Added** datapoints: low risk.
   - **Removed** or **contract changed** (type, admissible values, range, pattern, nullable, unit): high risk, because producers and consumers may break. Say who consumes it and get the data consultant's approval.

The Collibra asset can be linked in `golden_source` when known. A sync to Collibra is planned for later.
