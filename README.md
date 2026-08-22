
# Source-Grounded Context Gateway for HR Agents

A small context gateway that retrieves the **minimum source-grounded context** required for an HR agent to answer a task.

The gateway combines structured and unstructured HR sources, preserves provenance and access information, filters stale/private evidence, and returns an auditable context package.

For detailed implementation documentation, see [`DOCUMENTATION.md`](https://github.com/syedyaser235/source-grounded-context-gateway/blob/main/documentation.md).

---

## Problem

An HR agent should not receive an entire HR knowledge base for every query.

For example, answering:

> How many annual leave days does Ankit get?

only requires the employee's employment type and the applicable current leave policy.

The gateway therefore converts user queries into task requirements and retrieves only the relevant evidence.

---

## Architecture

```text
HR Sources
    ↓
Normalization
    ↓
Evidence Store
    ↓
Validation / Conflict Resolution
    ↓
Task Interpretation
    ↓
Context Retrieval
    ↓
Minimum Grounded Context
    ↓
Downstream Agent
````

The detailed architecture and data flow are documented in [`DOCUMENTATION.md`](https://github.com/syedyaser235/source-grounded-context-gateway/blob/main/documentation.md).

---

## Data Sources

The project uses synthetic HR data:

* `Employees.csv` — structured employee information
* `CEO Notes.csv` — private management notes
* `leave_policy_01.md` — superseded leave policy
* `leave_policy_02.md` — current leave policy

No employer, customer, or confidential data is used.

---

## Key Capabilities

The gateway demonstrates:

* Normalization of structured and unstructured sources
* Common evidence representation
* Source references and provenance
* Freshness and confidence metadata
* Access-scope filtering
* Duplicate and conflict detection
* Stale evidence detection
* Minimum-context retrieval
* Structured + unstructured evidence combination
* Evidence attribution and inclusion rationale

See [`DOCUMENTATION.md`](https://github.com/syedyaser235/source-grounded-context-gateway/blob/main/documentation.md) for details.

---

## Repository Structure

```text
data/                  # Synthetic source data
normalized_data/       # Normalized evidence and validation report
src/
    normalize.py       # Source normalization
    validate.py        # Evidence validation
    task_interpreter.py
    retrieve.py        # Context gateway
    evaluate.py        # Evaluation
demo/
    downstream_tasks.py
evaluation/
    evaluation_report.json
README.md
DOCUMENTATION.md
AGENT_WORKFLOW.md
```

---

## Setup

Requires Python 3.10+.

From the repository root:

```bash
python src/normalize.py
python src/validate.py
```

Then run interactive retrieval:

```bash
python src/retrieve.py
```

Run the evaluation:

```bash
python src/evaluate.py
```

Run the downstream task demonstration:

```bash
python demo/downstream_tasks.py
```

The core path is deterministic and does not require a paid or secret API key.

---

## Example

Query:

```text
How many annual leave days does Ankit get?
```

The gateway returns the minimum relevant evidence:

```text
E001 → employment_type → Full-time
Full-time → annual_leave_days → 20
```

The older leave policy is excluded from current context and surfaced as a stale-evidence warning.

---

## Evaluation

Four required scenarios are evaluated:

1. Employee annual leave entitlement
2. Parental leave eligibility
3. Private promotion information
4. Current full-time leave policy

Results:

```text
Cases passed:                     4/4
Evidence precision:             100%
Evidence recall:                100%
Evidence F1:                    100%
Context sufficiency:            100%
Source attribution:             100%
Context efficiency:             100%
```

The evaluation also checks private-information exclusion and stale-evidence warnings.

See  [`DOCUMENTATION.md`](https://github.com/syedyaser235/source-grounded-context-gateway/blob/main/documentation.md) for metric definitions.

---

## Downstream Tasks

The same gateway contract is demonstrated with two downstream HR tasks:

* Leave Assistant
* Policy Assistant

Both consume:

```text
{
    task,
    context,
    warnings,
    excluded
}
```

See [`demo/downstream_tasks.py`](https://github.com/syedyaser235/source-grounded-context-gateway/blob/main/demo/downstream_tasks.py).

---

## Design Decisions

The prototype intentionally prioritizes:

* Minimum useful context over full-source retrieval
* Deterministic execution over external LLM dependencies
* Source attribution and auditability
* Explicit handling of stale and private information

An optional LLM-based task interpreter could be added later without changing the gateway contract.

---

## Assumptions and Limitations

This is a small prototype using synthetic data.

Current limitations include:

* Limited deterministic task interpretation
* Simplified access control
* Simplified freshness handling
* Small evaluation dataset
* Limited missing-evidence handling

See [`DOCUMENTATION.md`](DOCUMENTATION.md) for the full list of assumptions, trade-offs, and future improvements.

---

## AI-Assisted Development

ChatGPT was used for architecture discussions, implementation assistance, debugging, and evaluation design.

Details on AI usage, failures, manual changes, and audit steps are documented in [`AGENT_WORKFLOW.md`](https://github.com/syedyaser235/source-grounded-context-gateway/blob/main/Agent-workflow.md).

```
```
