import json
from pathlib import Path


def retrieve_context(task, access_scope="public"):
    """
    Retrieve the minimum useful evidence for a task.

    The task is produced by interpret_task().
    """

    evidence_path = Path(
        "normalized_data/evidence.json"
    )

    with evidence_path.open(
        "r",
        encoding="utf-8"
    ) as f:
        evidence = json.load(f)

    context = []
    excluded = []
    warnings = []

    entity = task.get("entity", {})
    entity_type = entity.get("type")
    entity_id = entity.get("id")
    entity_name = entity.get("name")

    required_predicates = set(
        task.get("required_predicates", [])
    )

    current_only = task.get(
        "constraints", {}
    ).get("current_only", True)

    # --------------------------------------------------
    # Resolve employee if entity is an employee
    # --------------------------------------------------

    employee_id = None

    if entity_type == "employee":

        employee_id = entity_id

        if not employee_id and entity_name:

            for record in evidence:

                if (
                    record["content"]["predicate"]
                    == "name"
                    and str(
                        record["content"]["value"]
                    ).lower()
                    == entity_name.lower()
                ):
                    employee_id = record["entity_id"]
                    break

    # --------------------------------------------------
    # Resolve employment type for employee queries
    # --------------------------------------------------

    employment_type = None

    if employee_id:

        for record in evidence:

            if (
                record["entity_id"]
                == employee_id
                and record["content"]["predicate"]
                == "employment_type"
            ):

                employment_type = (
                    str(
                        record["content"]["value"]
                    )
                    .strip()
                    .lower()
                )

                if (
                    "employment_type"
                    in required_predicates
                ):
                    context.append({
                        "evidence_id": record[
                            "evidence_id"
                        ],
                        "fact": record["content"],
                        "source": record["source"],
                        "why_included": (
                            "Identifies the employee's "
                            "employment type, which determines "
                            "the applicable policy."
                        ),
                    })

                break

    # --------------------------------------------------
    # Determine the policy entity
    # --------------------------------------------------

    policy_entity_id = None

    if entity_type == "employment_type":

        policy_entity_id = entity_id

    elif employment_type:

        policy_entity_id = (
            f"employment_type:{employment_type}"
        )

    # --------------------------------------------------
    # Retrieve relevant evidence
    # --------------------------------------------------

    for record in evidence:

        predicate = record[
            "content"
        ]["predicate"]

        # Ignore predicates not requested by the task.
        if predicate not in required_predicates:
            continue

        record_entity_id = record["entity_id"]

        # ----------------------------------------------
        # Determine whether this record is relevant
        # ----------------------------------------------

        relevant = False

        # Employee-specific evidence
        if (
            entity_type == "employee"
            and record_entity_id == employee_id
        ):
            relevant = True

        # Policy evidence
        elif (
            policy_entity_id
            and record_entity_id
            == policy_entity_id
        ):
            relevant = True

        # If not relevant, ignore it completely.
        if not relevant:
            continue

        # ----------------------------------------------
        # Access control
        # ----------------------------------------------

        record_scope = record[
            "governance"
        ]["access_scope"]

        if (
            record_scope == "private"
            and access_scope != "private"
        ):

            excluded.append({
                "evidence_id": record[
                    "evidence_id"
                ],
                "reason": (
                    "Private evidence is outside "
                    "the requester's access scope."
                ),
            })

            continue

        # ----------------------------------------------
        # Current/stale filtering
        # ----------------------------------------------

        freshness = record[
            "provenance"
        ].get("freshness")

        status = record[
            "quality"
        ].get("status")

        is_policy = (
            record["source"]["source_type"]
            == "unstructured_policy"
        )

        is_stale = (
            freshness == "stale"
            or status == "superseded"
        )

        if (
            current_only
            and is_policy
            and is_stale
        ):

            warnings.append({
                "type": "stale_evidence_available",
                "evidence_id": record[
                    "evidence_id"
                ],
                "message": (
                    "Older policy evidence exists "
                    "but was excluded because it is "
                    "stale or superseded."
                ),
            })

            continue
        # ----------------------------------------------
        # Add evidence
        # ----------------------------------------------

        if not any(
            item["evidence_id"]
            == record["evidence_id"]
            for item in context
        ):

            context.append({
                "evidence_id": record[
                    "evidence_id"
                ],
                "fact": record["content"],
                "source": record["source"],
                "why_included": (
                    "Provides information required "
                    "to answer the user's task."
                ),
            })

    # --------------------------------------------------
    # Return context package
    # --------------------------------------------------

    return {
        "task": task,
        "context": context,
        "warnings": warnings,
        "excluded": excluded,
    }

if __name__ == "__main__":

    from task_interpreter import interpret_task

    query = input(
        "Enter HR query: "
    )

    task = interpret_task(query)

    result = retrieve_context(
        task,
        access_scope="public"
    )

    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False
        )
    )