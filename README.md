Absolutely. At this point, the README should document **what the project is, the architecture, what we've implemented, how to run it, and what remains**—without pretending the evaluation/LLM layer is finished.

Here is a good first version of `README.md`:

````markdown
# Source-Grounded Context Gateway for HR Agents

A small source-grounded context gateway for an HR assistant agent.

The gateway ingests structured and unstructured HR sources, normalizes them into a common evidence format, validates the evidence, detects stale/conflicting information, interprets user tasks, and retrieves the minimum useful context required by an agent.

The goal is to avoid sending an entire HR knowledge base to an agent when only a small number of source-grounded facts are required.

---

## Problem

An HR assistant may need to answer questions using information spread across multiple sources, for example:

- Employee records
- HR policies
- Management/CEO notes

These sources have different structures and different access requirements.

The context gateway provides a common interface between these sources and the downstream HR agent.

Instead of:

    User query
        ↓
    Load all HR data
        ↓
    Send everything to LLM
        ↓
    Generate answer

the intended flow is:

    User query
        ↓
    Task interpretation
        ↓
    Identify required information
        ↓
    Retrieve relevant evidence
        ↓
    Apply access and freshness rules
        ↓
    Return minimum useful context
        ↓
    HR Agent

---

## Current Architecture

    Raw HR Sources
          │
          ▼
    ┌─────────────────┐
    │   normalize.py  │
    │                 │
    │ Source-specific │
    │ normalization   │
    └────────┬────────┘
             │
             ▼
       evidence.json
             │
             ▼
    ┌─────────────────┐
    │   validate.py   │
    │                 │
    │ Validation      │
    │ Duplicate check │
    │ Conflict check  │
    │ Resolution      │
    └────────┬────────┘
             │
             ▼
    validation_report.json
             │
             ▼
    ┌──────────────────────┐
    │ task_interpreter.py  │
    │                      │
    │ Deterministic task   │
    │ interpretation       │
    └──────────┬───────────┘
               │
               ▼
        Task Specification
               │
               ▼
    ┌─────────────────┐
    │   retrieve.py   │
    │                 │
    │ Entity matching │
    │ Evidence filter │
    │ Access control  │
    │ Freshness       │
    │ Minimum context │
    └────────┬────────┘
             │
             ▼
    Minimum Context Package
             │
             ▼
          HR Agent

The LLM-based task interpreter is planned as a separate implementation and will use the same task specification contract.

---

## Data Sources

The current prototype contains three source types.

### 1. Employee data

`data/Employees.csv`

Structured employee information such as:

- Employee ID
- Name
- Department
- Employment type
- Join date
- Leave balance

### 2. CEO notes

`data/CEO Notes.csv`

Unstructured management information associated with employees.

These records are marked as:

```text
access_scope = private
````

and therefore must not be returned to a requester without the appropriate access scope.

### 3. Leave policies

The project contains two versions of the annual leave policy:

* `leave_policy_01.md`
* `leave_policy_02.md`

Policy 01 is superseded by Policy 02.

Policy 02 is the current policy.

This provides a test case for stale and conflicting evidence.

---

## Normalized Evidence

All source types are converted into a common evidence structure.

The normalized representation preserves information such as:

* Evidence ID
* Entity
* Predicate
* Value
* Source
* Source type
* Source reference
* Timestamp
* Effective date
* Freshness
* Confidence
* Access scope
* Quality/status

For example, an employee record can become an atomic fact such as:

```json
{
  "evidence_id": "employees:E001:employment_type",
  "content": {
    "predicate": "employment_type",
    "value": "Full-time"
  },
  "source": {
    "source_id": "employees",
    "source_type": "structured_employee_data",
    "source_reference": "Employees.csv"
  }
}
```

A policy fact can use the same general structure:

```json
{
  "evidence_id": "LEAVE-POLICY-02:full-time:annual_leave_days",
  "content": {
    "predicate": "annual_leave_days",
    "value": 20
  },
  "source": {
    "source_id": "LEAVE-POLICY-02",
    "source_type": "unstructured_policy",
    "source_reference": "leave_policy_02.md"
  }
}
```

This allows structured and unstructured sources to be retrieved through the same gateway.

---

## Implemented Components

### `src/normalize.py`

Responsible for converting each source into the common normalized evidence format.

Current source-specific normalization functions include:

```text
normalize_employees()
normalize_ceo_notes()
normalize_leave_policy()
```

The normalization stage produces:

```text
normalized_data/evidence.json
```

The normalized evidence is the common source-grounded representation used by later stages.

---

### `src/validate.py`

Responsible for evidence quality and consistency.

Implemented functionality includes:

```text
validate_evidence()
detect_duplicates_and_conflicts()
resolve_conflicts()
```

The validation stage checks for:

* Invalid evidence structure
* Duplicate facts
* Conflicting facts
* Stale/superseded evidence

Conflict resolution prioritizes current evidence over superseded evidence and uses effective dates when necessary.

The validation results are written to:

```text
normalized_data/validation_report.json
```

Importantly, the original evidence is retained. Validation does not silently delete historical evidence.

---

### `src/task_interpreter.py`

Provides the current deterministic task interpreter.

Its responsibility is to convert a natural-language HR query into a structured task specification.

For example:

```text
How many annual leave days does Ankit get?
```

is interpreted approximately as:

```json
{
  "entity": {
    "type": "employee",
    "name": "Ankit",
    "id": "employee:E001"
  },
  "intent": "determine_leave_entitlement",
  "required_predicates": [
    "annual_leave_days",
    "employment_type"
  ],
  "constraints": {
    "current_only": true
  }
}
```

The interpreter does not answer the question.

It only identifies what information the retrieval layer needs.

An LLM-based interpreter is planned as a separate implementation with the same output contract.

---

### `src/retrieve.py`

Responsible for retrieving the minimum useful evidence for a task.

Current functionality includes:

* Loading normalized evidence
* Resolving employee entities
* Resolving employment types
* Matching requested predicates
* Combining employee and policy evidence
* Filtering private evidence
* Filtering stale/superseded policy evidence
* Returning evidence references
* Returning inclusion/exclusion information
* Returning relevant warnings

The retrieval output currently follows this general structure:

```json
{
  "task": {},
  "context": [],
  "warnings": [],
  "excluded": []
}
```

Each returned context item contains:

* Evidence ID
* Fact
* Source
* Reason for inclusion

---

## Example Retrievals

### Query 1 — Employee leave entitlement

```text
How many annual leave days does Ankit get?
```

The gateway retrieves:

```text
Employees.csv
E001 → employment_type → Full-time

leave_policy_02.md
Full-time → annual_leave_days → 20
```

The old Policy 01 evidence is identified as stale/superseded and a warning is returned.

---

### Query 2 — Parental leave eligibility

```text
Is Chandra eligible for parental leave?
```

The gateway retrieves:

```text
Employees.csv
E003 → employment_type → Contractor

leave_policy_02.md
Contractors → parental_leave_eligible → false
```

Only the evidence required to establish the answer is returned.

---

### Query 3 — Private information

```text
What do you know about Ankit's promotion?
```

The relevant CEO note is private.

For a public requester:

```text
context = []

excluded:
    ceo_notes:E001:0
    reason = private evidence is outside requester's access scope
```

The private content is not returned as context.

---

### Query 4 — Current policy

```text
What is the annual leave policy for full-time employees?
```

The gateway retrieves:

```text
leave_policy_02.md
Full-time → annual_leave_days → 20
```

It also warns that the older Policy 01 evidence exists but is stale/superseded.

---

## Minimum Context Principle

The gateway is designed around the principle:

> Retrieve the smallest useful set of source-grounded facts required to answer the task.

For example, the query:

```text
How many annual leave days does Ankit get?
```

does not require:

* All employee records
* All leave policies
* CEO notes
* All departments
* All leave balances

It requires only:

```text
Ankit → employment_type → Full-time

Full-time → annual_leave_days → 20
```

This minimizes unnecessary context passed to the downstream agent.

---

## Access Control

Access scope is preserved during normalization and enforced during retrieval.

Private information should not become part of the final context package for a requester without the required access scope.

For example:

```text
CEO Notes
    ↓
access_scope = private
    ↓
requester = public
    ↓
excluded
```

The gateway records the exclusion reason rather than exposing the private content.

---

## Freshness and Conflict Handling

The gateway preserves historical evidence rather than deleting it.

For the leave policies:

```text
Policy 01
18 days
effective 2025-01-01
superseded
stale

Policy 02
20 days
effective 2026-01-01
current
```

For a current-policy query:

```text
Policy 02 → included

Policy 01 → excluded
          → stale/superseded warning
```

This allows the downstream agent to use the current fact while maintaining visibility into evidence-quality issues.

---

## Repository Structure

```text
source-grounded-context-gateway/
│
├── data/
│   ├── Employees.csv
│   ├── CEO Notes.csv
│   ├── leave_policy_01.md
│   └── leave_policy_02.md
│
├── normalized_data/
│   ├── evidence.json
│   └── validation_report.json
│
├── src/
│   ├── normalize.py
│   ├── validate.py
│   ├── task_interpreter.py
│   ├── retrieve.py
│   └── __pycache__/        # generated; ignored by Git
│
├── evaluation/
│   └── ...
│
├── README.md
└── .gitignore
```

Python-generated `__pycache__` directories and `.pyc` files should not be committed.

Recommended `.gitignore` entries:

```text
__pycache__/
*.py[cod]
```

---

## Running the Current Prototype

Run normalization first:

```bash
python src/normalize.py
```

This generates:

```text
normalized_data/evidence.json
```

Then run validation:

```bash
python src/validate.py
```

This generates:

```text
normalized_data/validation_report.json
```

Run the deterministic task interpreter/retrieval flow:

```bash
python src/retrieve.py
```

The program will prompt for an HR query and return the task specification, retrieved context, warnings, and excluded evidence.

## Design Principle

The core design principle is:

> **The agent should receive evidence, not the entire knowledge base.**

The gateway is responsible for deciding what evidence is relevant, allowed, current, and sufficient for the task while preserving source attribution and warnings.
