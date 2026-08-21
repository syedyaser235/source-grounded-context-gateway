from pathlib import Path
from datetime import datetime, timezone

import pandas as pd
import re
import json

def normalize_employees(document):
    """
    Normalize Employees.csv into the common evidence structure.

    Input:
        document: path to Employees.csv

    Output:
        list[dict]: one normalized evidence record per employee fact.
    """
    document = Path(document)
    employees = pd.read_csv(document)

    normalized = []
    retrieved_at = datetime.now(timezone.utc).isoformat()

    column_mappings = {
        "name": ("employee_attribute", "name"),
        "department": ("employee_attribute", "department"),
        "employment_type": ("employee_attribute", "employment_type"),
        "join_date": ("employee_attribute", "join_date"),
        "leave_balance": ("employee_attribute", "leave_balance"),
    }

    if "employee_id" not in employees.columns:
        raise ValueError(
            "Employees.csv must contain an 'employee_id' column."
        )

    if "access_scope" not in employees.columns:
        raise ValueError(
            "Employees.csv must contain an 'access_scope' column."
        )

    for _, row in employees.iterrows():
        employee_id = str(row["employee_id"])
        access_scope = str(row["access_scope"])

        for column, (fact_type, predicate) in column_mappings.items():

            if column not in employees.columns:
                continue

            value = row[column]

            # Skip missing values
            if pd.isna(value):
                continue

            # Convert pandas/numpy values into JSON-compatible values
            if isinstance(value, pd.Timestamp):
                value = value.date().isoformat()
            elif hasattr(value, "item"):
                value = value.item()

            normalized.append({
                "evidence_id": f"employees:{employee_id}:{predicate}",
                "entity_id": f"employee:{employee_id}",

                "source": {
                    "source_id": "employees",
                    "source_type": "structured_employee_data",
                    "source_reference": document.name,
                },

                "provenance": {
                    "observed_at": retrieved_at,
                    "effective_from": None,
                    "effective_to": None,
                    "freshness": "current",
                },

                "governance": {
                    "access_scope": access_scope,
                },

                "content": {
                    "fact_type": fact_type,
                    "subject": employee_id,
                    "predicate": predicate,
                    "value": value,
                },

                "quality": {
                    "extraction_confidence": 1.0,
                    "status": "active",
                    "conflict_group": None,
                },
            })

    return normalized

def normalize_ceo_notes(document):
    """
    Normalize CEO Notes.csv into the common evidence structure.

    Input:
        document: path to CEO Notes.csv

    Output:
        list[dict]: one normalized evidence record per CEO note.
    """
    document = Path(document)
    notes = pd.read_csv(document)

    normalized = []
    retrieved_at = datetime.now(timezone.utc).isoformat()

    required_columns = {
        "employee_id",
        "note",
        "access_scope",
    }

    missing_columns = required_columns - set(notes.columns)

    if missing_columns:
        raise ValueError(
            f"CEO Notes.csv is missing required columns: {missing_columns}"
        )

    for _, row in notes.iterrows():

        employee_id = str(row["employee_id"])
        note = str(row["note"])
        access_scope = str(row["access_scope"]).strip()

        if pd.isna(row["note"]):
            continue

        normalized.append({
            "evidence_id": f"ceo_notes:{employee_id}:{len(normalized)}",
            "entity_id": f"employee:{employee_id}",

            "source": {
                "source_id": "ceo_notes",
                "source_type": "private_structured_notes",
                "source_reference": document.name,
            },

            "provenance": {
                "observed_at": retrieved_at,
                "effective_from": None,
                "effective_to": None,
                "freshness": "current",
            },

            "governance": {
                "access_scope": access_scope,
            },

            "content": {
                "fact_type": "management_note",
                "subject": employee_id,
                "predicate": "management_note",
                "value": note,
            },

            "quality": {
                "extraction_confidence": 1.0,
                "status": "active",
                "conflict_group": None,
            },
        })

    return normalized

def normalize_leave_policy(document):
    """
    Normalize an annual leave policy markdown document
    into the common evidence structure.

    Input:
        document: path to leave policy markdown file

    Output:
        list[dict]: normalized policy evidence records
    """

    document = Path(document)

    with document.open("r", encoding="utf-8") as f:
        text = f.read()

    retrieved_at = datetime.now(timezone.utc).isoformat()

    # --------------------------------------------------
    # Extract policy metadata
    # --------------------------------------------------

    policy_id_match = re.search(
        r"Policy ID:\s*(\S+)",
        text
    )

    effective_date_match = re.search(
        r"Effective date:\s*(\d{4}-\d{2}-\d{2})",
        text
    )

    if not policy_id_match:
        raise ValueError(
            f"Could not find Policy ID in {document.name}"
        )

    if not effective_date_match:
        raise ValueError(
            f"Could not find Effective date in {document.name}"
        )

    policy_id = policy_id_match.group(1)
    effective_from = effective_date_match.group(1)

    # --------------------------------------------------
    # Determine policy status
    # --------------------------------------------------

    if "Current Policy" in text:
        status = "current"
        freshness = "current"

    elif "has been replaced" in text:
        status = "superseded"
        freshness = "stale"

    else:
        status = "unknown"
        freshness = "unknown"

    # --------------------------------------------------
    # Common source metadata
    # --------------------------------------------------

    source = {
        "source_id": policy_id,
        "source_type": "unstructured_policy",
        "source_reference": document.name,
    }

    provenance = {
        "observed_at": retrieved_at,
        "effective_from": effective_from,
        "effective_to": None,
        "freshness": freshness,
    }

    governance = {
        "access_scope": "public",
    }

    normalized = []

    # --------------------------------------------------
    # Full-time annual leave
    # --------------------------------------------------

    full_time_match = re.search(
        r"Full-time employees receive (\d+) days of annual leave",
        text,
        re.IGNORECASE
    )

    if full_time_match:
        annual_leave_days = int(full_time_match.group(1))

        normalized.append({
            "evidence_id": (
                f"{policy_id}:full-time:annual_leave_days"
            ),
            "entity_id": "employment_type:full-time",

            "source": source.copy(),

            "provenance": provenance.copy(),

            "governance": governance.copy(),

            "content": {
                "fact_type": "policy_entitlement",
                "subject": "Full-time employees",
                "predicate": "annual_leave_days",
                "value": annual_leave_days,
            },

            "quality": {
                "extraction_confidence": 1.0,
                "status": status,
                "conflict_group": "annual_leave:full-time",
            },
        })

    # --------------------------------------------------
    # Contractor annual leave
    # --------------------------------------------------

    contractor_match = re.search(
        r"Contractors receive (\d+) days of annual leave",
        text,
        re.IGNORECASE
    )

    if contractor_match:
        annual_leave_days = int(contractor_match.group(1))

        normalized.append({
            "evidence_id": (
                f"{policy_id}:contractor:annual_leave_days"
            ),
            "entity_id": "employment_type:contractor",

            "source": source.copy(),

            "provenance": provenance.copy(),

            "governance": governance.copy(),

            "content": {
                "fact_type": "policy_entitlement",
                "subject": "Contractors",
                "predicate": "annual_leave_days",
                "value": annual_leave_days,
            },

            "quality": {
                "extraction_confidence": 1.0,
                "status": status,
                "conflict_group": "annual_leave:contractor",
            },
        })

    # --------------------------------------------------
    # Full-time parental leave
    # --------------------------------------------------

    parental_match = re.search(
        r"eligible for additional (\d+) days parental leave",
        text,
        re.IGNORECASE
    )

    if parental_match:
        parental_leave_days = int(parental_match.group(1))

        normalized.append({
            "evidence_id": (
                f"{policy_id}:full-time:parental_leave_days"
            ),
            "entity_id": "employment_type:full-time",

            "source": source.copy(),

            "provenance": provenance.copy(),

            "governance": governance.copy(),

            "content": {
                "fact_type": "policy_entitlement",
                "subject": "Full-time employees",
                "predicate": "parental_leave_days",
                "value": parental_leave_days,
            },

            "quality": {
                "extraction_confidence": 1.0,
                "status": status,
                "conflict_group": "parental_leave:full-time",
            },
        })

    # --------------------------------------------------
    # Contractor parental leave eligibility
    # --------------------------------------------------

    contractor_parental_match = re.search(
        r"Contractors .*?not eligible for parental leave",
        text,
        re.IGNORECASE
    )

    if contractor_parental_match:
        normalized.append({
            "evidence_id": (
                f"{policy_id}:contractor:parental_leave_eligible"
            ),
            "entity_id": "employment_type:contractor",

            "source": source.copy(),

            "provenance": provenance.copy(),

            "governance": governance.copy(),

            "content": {
                "fact_type": "policy_eligibility",
                "subject": "Contractors",
                "predicate": "parental_leave_eligible",
                "value": False,
            },

            "quality": {
                "extraction_confidence": 1.0,
                "status": status,
                "conflict_group": "parental_leave:contractor",
            },
        })

    return normalized


if __name__ == "__main__":

    employees = normalize_employees(
        "data/Employees.csv"
    )

    ceo_notes = normalize_ceo_notes(
        "data/CEO Notes.csv"
    )

    policy_01 = normalize_leave_policy(
        "data/leave_policy_01.md"
    )

    policy_02 = normalize_leave_policy(
        "data/leave_policy_02.md"
    )

    evidence = (
        employees
        + ceo_notes
        + policy_01
        + policy_02
    )

    output_path = Path("normalised_data/evidence.json")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("w", encoding="utf-8") as f:
        json.dump(
            evidence,
            f,
            indent=2,
            ensure_ascii=False
        )

    print(
        f"Saved {len(evidence)} evidence records "
        f"to {output_path}"
    )