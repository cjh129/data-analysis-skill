---
name: data-analysis
description: Analyze structured or tabular data to answer a concrete question, including data profiling, quality checks, exploratory or statistical analysis, validation, visualization, and decision-oriented reporting. Use when the user supplies a dataset or asks for evidence-based trends, comparisons, relationships, forecasts, or causal conclusions. Do not use for building production data pipelines or database schemas unless analysis is also requested.
---

# Data Analysis

Turn data into a defensible answer to the user's question. Preserve the analysis code and intermediate assumptions so another person can reproduce the result.

## Establish the Question

Identify what decision the analysis should inform, the unit represented by one row, the relevant time window, and the primary metric before exploring broadly. If the user has not stated these details, infer them from the data and request, state the assumption, and proceed. Ask only when a wrong assumption would materially change the result.

Look for a data dictionary, README, query, notebook, or field descriptions near the dataset. Use them before inferring field meaning from names or values.

## Inspect Before Interpreting

For a local structured file, run the bundled profiler:

```bash
python scripts/profile_data.py path/to/data.csv
python scripts/profile_data.py path/to/workbook.xlsx --sheet "Sheet1"
python scripts/profile_data.py path/to/data.parquet --json
```

Use `--samples 3` only when displaying a few values is safe and materially helpful. The default intentionally omits raw values.

Check these risks before calculating headline results:

- Confirm row granularity and whether duplicate rows are legitimate repeated events or data defects.
- Reconcile totals and denominators against a known control, source summary, or second aggregation.
- Distinguish missing data from zero, unknown, not applicable, and suppressed values.
- Verify units, currencies, time zones, date ranges, category definitions, and join keys.
- Check that filters and joins do not silently drop or duplicate records.
- Treat identifiers, free text, contact details, and small groups as sensitive; avoid reproducing them in reports.

Do not silently repair quality problems. Quantify the affected rows, choose a defensible treatment, and state its effect on conclusions.

## Match the Method to the Question

| Question | Default evidence |
| --- | --- |
| What happened or how large is it? | Counts, rates, distributions, effect sizes, uncertainty |
| Did groups or periods differ? | Absolute and relative differences, confidence intervals, appropriate tests |
| Is there a relationship? | Stratified or multivariate analysis, diagnostics, sensitivity checks |
| What will happen next? | Baseline comparison, time-aware validation, error metrics |
| Did X cause Y? | Explicit causal design and assumptions; otherwise report association only |

Preserve raw field types until their meaning is known. Do not convert identifiers to numbers or parse dates without checking formats and ambiguous day/month conventions.

For predictive work, split data in a way that respects time and entity leakage. Compare against a simple baseline. For statistical tests, report effect sizes and uncertainty alongside p-values. Avoid selecting specifications solely because they produce a desired result.

## Validate the Conclusion

Before reporting, test the main result against at least one reasonable alternative: another denominator, a quality-filtered subset, a different aggregation level, or a simple baseline. Recompute a few headline figures independently when practical.

Separate these categories in the answer:

- observed evidence from the provided data;
- analytical inferences and assumptions;
- unresolved data-quality limitations;
- recommendations or predictions that go beyond the evidence.

Use causal language only when the design supports it. A correlation, before/after difference, or model feature importance is not by itself causal evidence.

## Report the Result

Lead with a direct answer to the user's question. Include the metric definition, comparison baseline, sample size, effect size, and material caveats needed to judge the answer. Prefer a small number of decision-relevant findings over an exhaustive variable-by-variable tour.

Create a chart only when it makes a relationship or distribution easier to understand than the text. Label units and sample sizes, use honest axes, and make the visualization readable without color alone.

When files are requested, save code and outputs in the working directory with clear names. Make the analysis rerunnable from the saved code and identify any manually supplied assumptions.
