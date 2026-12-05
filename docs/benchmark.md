# Semantic benchmark protocol

The development split contains three Pulse Meter questions. The evaluation split contains five questions across ItsDangerous and Orbit CLI, families absent from development. Both are small, source-visible reference suites. Evaluate the runner on this corpus before drawing conclusions on a larger independently annotated corpus.

1. Export `python -m reax packet behavior > behavior.json`. Copy only the packet into a clean agent workspace. Keep this repository and the scoring key outside agent and tool access.
2. Run the desired agent against the packet using the same evidence access, prompt, time budget, permissions and model settings for each condition. Give the agent the response schema below and record the actual client, model revision, configuration and any relevant changes.
3. Save the answer JSON and run `python -m reax score answer.json` in the evaluator workspace. Importing it in the dashboard also scores and records it.
4. Repeat with separately identified configurations or replicate IDs inside `configuration`. Compare only runs that share a packet digest and scorer. If a run fails to produce a submission, record the failure in the experiment log outside the scorer. A deliberate empty response is an abstention submission.
5. Export the report with `python -m reax report > report.md`.

```json
{
  "suite": "behavior",
  "packet_sha256": "<copy from packet>",
  "agent": "<runner and version>",
  "model": "<model and revision>",
  "configuration": "<settings or immutable protocol identifier>",
  "answers": {
    "<question ID>": {"value": "<short exact answer>", "evidence": "<source evidence ID>"}
  }
}
```

The scorer trims surrounding whitespace and case-folds values. A supported citation must belong to the requested artifact and cover the curated source lines. Incorrect values remain incorrect even if they cite a relevant span. Abstentions are omitted answers.

| Metric | Definition |
|---|---|
| Accuracy | Exact correct values / all questions |
| Coverage | Attempted answers / all questions |
| Grounded precision | Correct values with supporting evidence / attempted answers |
| Unsupported claim rate | Incorrect or ungrounded attempted claims / attempted answers |

For zero attempts, both attempt-denominator metrics are undefined. Unsupported claim rate is an operational proxy for this structured task, with no inference about intent or open-ended hallucination behavior. The scorer cannot detect contamination, training exposure, prompt variance, or false model labels. The bundled evaluation key is public to make the experiment auditable. For independent model assessment, use unreleased questions, reviewer-checked labels, family-separated splits and a larger sample.

The included control script checks plumbing. Its scores describe keyed and abstention controls only.
