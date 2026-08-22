# AGENT_WORKFLOW.md

## 1. AI Tools Used

ChatGPT was used as a development assistant for:

- Architecture and schema design
- Code implementation assistance
- Debugging
- Retrieval and task-interpreter design
- Evaluation design
- Documentation

The core gateway does not depend on a paid or secret API key. A deterministic task interpreter is used so the project can be run locally by a reviewer.

## 2. Where AI Helped

AI assistance was particularly useful for:

- Designing a common normalized evidence structure across CSV and Markdown sources.
- Designing the task interpretation → retrieval → context flow.
- Designing stale/conflict handling and evidence attribution.
- Designing evaluation metrics for retrieval relevance, context sufficiency, and source-attribution completeness.
- Designing the demonstration showing that the same gateway contract supports multiple downstream HR tasks.

## 3. Where AI Failed

AI-generated suggestions were reviewed and tested rather than accepted blindly.

Two issues were identified during development:

- An early retrieval implementation incorrectly treated some employee records as stale.
- The initial evaluation focused mainly on retrieved evidence IDs and did not verify whether the actual returned context contained the facts needed to answer the query.

## 4. Manual Changes and Decisions

The stale-evidence logic was manually corrected so that versioned/superseded policy evidence is treated differently from normal employee attributes.

The evaluation was also expanded to check:

- Evidence precision and recall
- Context sufficiency
- Source-attribution completeness
- Context efficiency
- Private-information exclusion
- Stale/conflict warnings

The deterministic interpreter was retained as the default so the core solution remains reproducible without an external LLM API.

## 5. How to Audit the Work

A teammate can audit the implementation by running:

```bash
python src/normalize.py
python src/validate.py
python src/retrieve.py
python src/evaluate.py
python demo/downstream_tasks.py

They should inspect:

normalized_data/evidence.json for normalized source-grounded facts and provenance.
normalized_data/validation_report.json for validation, duplicates, conflicts, and stale evidence.
Retrieval output for context, warnings, and excluded.
evaluation/evaluation_report.json for the four required evaluation scenarios and metrics.
demo/downstream_tasks.py to verify that multiple downstream tasks use the same gateway contract.

The reviewer should verify that:

Returned facts are source-attributed.
Stale evidence is handled appropriately.
Private evidence is excluded.
Only the minimum useful context is passed downstream.
The evaluation results match the expected scenarios.