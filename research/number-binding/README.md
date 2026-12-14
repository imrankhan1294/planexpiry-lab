# A right number can still explain the wrong thing

A reporting agent says late orders rose by 12. The cited report does contain 12. That is not enough: changing the site, comparison week, or unit changes the claim, even though the number and source ID stay the same. And an observed change does not show what caused it.

This replay tests a narrow release rule for structured summaries. A candidate must match one referenced evidence record on the value, metric, site, window, unit, comparison period and claim type. The deterministic renderer emits an observed-change sentence only after that check succeeds. Missing or ambiguous evidence produces a no-number message. This is distinct from [citation binding](../citation_binding_replay.py), which checks whether a citation justifies an agent decision.

```sh
node research/number-binding/replay.cjs
node research/number-binding/replay.cjs --self-test
```

No dependencies or network calls. Use Node 18+. The benchmark enumerates all 64 combinations of six independent field changes in each fictional panel, keeping the source ID and value fixed. The warehouse panel is the design example; the clinic panel is a second fixed case with different labels and a negative delta. It is a transfer check, not an independently sampled evaluation.

| Check | Supported accepted | Unsupported accepted |
| --- | ---: | ---: |
| Number present in evidence | 2/2 | 126/126 |
| Number present under cited source ID | 2/2 | 126/126 |
| Single-row typed match | 2/2 | 0/126 |

The same-number cases deliberately target what the baselines cannot check. These counts are not accuracy estimates on production reports. The script does not parse free text, decide if two labels are synonymous, validate source freshness or correctness, or infer causality. Strict equality can withhold a valid paraphrase or equivalent date format; a production system would need vetted normalization upstream. The evidence rows themselves must come from a trusted pipeline.

Related work: [FinQA](https://aclanthology.org/2021.emnlp-main.300/) tests numerical reasoning on financial reports. This small replay assumes the number is already known and instead tests whether the number is attached to the right assertion.
