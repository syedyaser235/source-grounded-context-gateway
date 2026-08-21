import json
from pathlib import Path


def validate_evidence(evidence):
    """
    Validate normalized evidence records.

    Raises:
        ValueError: if the normalized evidence violates
                    the expected contract.
    """

    required_top_level = {
        "evidence_id",
        "entity_id",
        "source",
        "provenance",
        "governance",
        "content",
        "quality",
    }

    required_source = {
        "source_id",
        "source_type",
        "source_reference",
    }

    required_provenance = {
        "observed_at",
        "effective_from",
        "effective_to",
        "freshness",
    }

    required_governance = {
        "access_scope",
    }

    required_content = {
        "fact_type",
        "subject",
        "predicate",
        "value",
    }

    required_quality = {
        "extraction_confidence",
        "status",
        "conflict_group",
    }

    evidence_ids = set()

    for index, record in enumerate(evidence):

        # -------------------------
        # Top-level fields
        # -------------------------

        missing = required_top_level - record.keys()

        if missing:
            raise ValueError(
                f"Record {index} missing fields: {missing}"
            )

        # -------------------------
        # Unique evidence ID
        # -------------------------

        evidence_id = record["evidence_id"]

        if evidence_id in evidence_ids:
            raise ValueError(
                f"Duplicate evidence_id: {evidence_id}"
            )

        evidence_ids.add(evidence_id)

        # -------------------------
        # Nested structures
        # -------------------------

        if required_source - record["source"].keys():
            raise ValueError(
                f"Invalid source structure for {evidence_id}"
            )

        if required_provenance - record["provenance"].keys():
            raise ValueError(
                f"Invalid provenance structure for {evidence_id}"
            )

        if required_governance - record["governance"].keys():
            raise ValueError(
                f"Invalid governance structure for {evidence_id}"
            )

        if required_content - record["content"].keys():
            raise ValueError(
                f"Invalid content structure for {evidence_id}"
            )

        if required_quality - record["quality"].keys():
            raise ValueError(
                f"Invalid quality structure for {evidence_id}"
            )

        # -------------------------
        # Basic value validation
        # -------------------------

        confidence = record["quality"]["extraction_confidence"]

        if not 0 <= confidence <= 1:
            raise ValueError(
                f"Invalid extraction confidence for {evidence_id}: "
                f"{confidence}"
            )

        access_scope = record["governance"]["access_scope"]

        if access_scope not in {"public", "private"}:
            raise ValueError(
                f"Invalid access_scope for {evidence_id}: "
                f"{access_scope}"
            )

    return True

def detect_duplicates_and_conflicts(evidence):
    """
    Detect duplicate and conflicting evidence records.

    Returns:
        dict containing:
            duplicates
            conflicts
            stale
    """

    duplicates = []
    conflicts = []
    stale = []

    # Group evidence by the fact being described.
    fact_groups = {}

    for record in evidence:
        content = record["content"]

        key = (
            record["entity_id"],
            content["predicate"],
        )

        fact_groups.setdefault(key, []).append(record)

        # Collect stale evidence
        if record["provenance"]["freshness"] == "stale":
            stale.append({
                "evidence_id": record["evidence_id"],
                "reason": "Evidence is marked as stale",
            })

    # Inspect each fact group
    for key, records in fact_groups.items():

        # -----------------------------------------
        # Detect exact duplicates
        # -----------------------------------------

        seen = {}

        for record in records:
            value = record["content"]["value"]

            # Convert values to strings so they can be compared
            value_key = str(value)

            if value_key in seen:
                duplicates.append({
                    "evidence_id": record["evidence_id"],
                    "duplicate_of": seen[value_key],
                })
            else:
                seen[value_key] = record["evidence_id"]

        # -----------------------------------------
        # Detect conflicting values
        # -----------------------------------------

        unique_values = {
            str(record["content"]["value"])
            for record in records
        }

        if len(unique_values) > 1:

            conflict_records = []

            for record in records:
                conflict_records.append({
                    "evidence_id": record["evidence_id"],
                    "value": record["content"]["value"],
                    "source": record["source"]["source_reference"],
                    "effective_from": (
                        record["provenance"]["effective_from"]
                    ),
                    "status": record["quality"]["status"],
                    "freshness": record["provenance"]["freshness"],
                })

            conflicts.append({
                "entity_id": key[0],
                "predicate": key[1],
                "records": conflict_records,
            })

    return {
        "duplicates": duplicates,
        "conflicts": conflicts,
        "stale": stale,
    }

def resolve_conflicts(evidence):
    """
    Resolve conflicting evidence using status and effective date.

    Resolution priority:
        1. current > superseded
        2. known status > unknown
        3. latest effective_from date

    The losing evidence is retained and reported.
    """

    from datetime import datetime

    # Group records by the fact they describe
    fact_groups = {}

    for record in evidence:
        content = record["content"]

        key = (
            record["entity_id"],
            content["predicate"],
        )

        fact_groups.setdefault(key, []).append(record)

    resolved = []
    warnings = []

    for key, records in fact_groups.items():

        # -----------------------------------------
        # If there is only one value, no conflict
        # -----------------------------------------

        unique_values = {
            str(record["content"]["value"])
            for record in records
        }

        if len(unique_values) <= 1:
            resolved.extend(records)
            continue

        # -----------------------------------------
        # Rank conflicting evidence
        # -----------------------------------------

        def resolution_rank(record):
            status = record["quality"]["status"]

            status_rank = {
                "current": 3,
                "active": 2,
                "superseded": 1,
                "unknown": 0,
            }.get(status, 0)

            effective_from = (
                record["provenance"]["effective_from"]
            )

            if effective_from:
                effective_date = datetime.fromisoformat(
                    effective_from
                )
            else:
                effective_date = datetime.min

            return status_rank, effective_date

        ranked_records = sorted(
            records,
            key=resolution_rank,
            reverse=True,
        )

        selected = ranked_records[0]
        losing_records = ranked_records[1:]

        # -----------------------------------------
        # Keep selected evidence
        # -----------------------------------------

        resolved.append(selected)

        # -----------------------------------------
        # Create warning
        # -----------------------------------------

        warnings.append({
            "entity_id": key[0],
            "predicate": key[1],

            "selected_evidence_id": (
                selected["evidence_id"]
            ),

            "selected_value": (
                selected["content"]["value"]
            ),

            "reason": (
                "Conflicting evidence resolved using "
                "status and effective date."
            ),

            "conflicting_evidence": [
                {
                    "evidence_id": record["evidence_id"],
                    "value": record["content"]["value"],
                    "source": record["source"]["source_reference"],
                    "status": record["quality"]["status"],
                    "effective_from": (
                        record["provenance"]["effective_from"]
                    ),
                }
                for record in losing_records
            ],
        })

    return {
        "resolved_evidence": resolved,
        "warnings": warnings,
    }

if __name__ == "__main__":

    # -----------------------------------------
    # Load normalized evidence
    # -----------------------------------------

    evidence_path = Path(
        "normalized_data/evidence.json"
    )

    with evidence_path.open("r", encoding="utf-8") as f:
        evidence = json.load(f)

    print(
        f"Loaded {len(evidence)} evidence records."
    )

    # -----------------------------------------
    # Validate evidence structure
    # -----------------------------------------

    validate_evidence(evidence)

    print("Evidence validation: PASSED")

    # -----------------------------------------
    # Detect duplicates, stale evidence,
    # and conflicts
    # -----------------------------------------

    issues = detect_duplicates_and_conflicts(
        evidence
    )

    print(
        f"Duplicates detected: "
        f"{len(issues['duplicates'])}"
    )

    print(
        f"Conflicts detected: "
        f"{len(issues['conflicts'])}"
    )

    print(
        f"Stale records detected: "
        f"{len(issues['stale'])}"
    )

    # -----------------------------------------
    # Resolve conflicts
    # -----------------------------------------

    resolution = resolve_conflicts(
        evidence
    )

    print(
        f"Conflicts resolved: "
        f"{len(resolution['warnings'])}"
    )

    # -----------------------------------------
    # Save validation report
    # -----------------------------------------

    report = {
        "summary": {
            "total_evidence": len(evidence),
            "duplicates": len(
                issues["duplicates"]
            ),
            "conflicts": len(
                issues["conflicts"]
            ),
            "stale": len(
                issues["stale"]
            ),
            "resolved_conflicts": len(
                resolution["warnings"]
            ),
        },

        "issues": issues,

        "resolution": resolution,
    }

    output_path = Path(
        "normalized_data/validation_report.json"
    )

    with output_path.open(
        "w",
        encoding="utf-8"
    ) as f:
        json.dump(
            report,
            f,
            indent=2,
            ensure_ascii=False,
        )

    print(
        f"\nValidation report saved to "
        f"{output_path}"
    )

