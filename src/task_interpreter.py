import json
from pathlib import Path
import re


# Predicates that currently exist in our normalized evidence.
ALLOWED_PREDICATES = {
    "name",
    "department",
    "employment_type",
    "join_date",
    "leave_balance",
    "annual_leave_days",
    "parental_leave_days",
    "parental_leave_eligible",
    "management_note",
}


# Maps query language to normalized predicates.
PREDICATE_PATTERNS = {
    "annual_leave_days": [
        "annual leave",
        "annual leave days",
        "leave entitlement",
        "leave allowance",
        "how many days of leave",
    ],

    "leave_balance": [
        "leave balance",
        "remaining leave",
        "remaining days",
        "days left",
    ],

    "parental_leave_days": [
        "parental leave days",
        "how many days parental leave",
    ],

    "parental_leave_eligible": [
        "eligible for parental leave",
        "eligible for parental",
        "eligibility for parental leave",
        "qualify for parental leave",
        "qualify for parental",
    ],

    "employment_type": [
        "employment type",
        "employee type",
        "full-time",
        "full time",
        "contractor",
    ],

    "department": [
        "department",
        "team",
    ],

    "join_date": [
        "join date",
        "joined",
        "joining date",
        "start date",
    ],

    "promotion": [
        "promotion",
        "promoted",
    ],

    "salary_review": [
        "salary review",
        "salary increase",
        "pay review",
    ],
}


# Additional predicates that may be required to answer
# a query about another predicate.
PREDICATE_DEPENDENCIES = {
    "annual_leave_days": [
        "employment_type",
    ],

    "parental_leave_days": [
        "employment_type",
    ],

    "parental_leave_eligible": [
        "employment_type",
    ],
}


def interpret_task(query):
    """
    Convert a natural-language HR query into a deterministic
    task specification.

    The interpreter identifies:
    - the entity mentioned in the query
    - the user's intent
    - predicates required to answer the query
    - predicate dependencies
    - retrieval constraints
    """

    query_lower = query.lower()

    # --------------------------------------------------
    # Load normalized evidence
    # --------------------------------------------------

    evidence_path = Path(
        "normalized_data/evidence.json"
    )

    with evidence_path.open(
        "r",
        encoding="utf-8"
    ) as f:
        evidence = json.load(f)

    # --------------------------------------------------
    # Build known entities
    # --------------------------------------------------

    employee_names = {}

    for record in evidence:

        if record["content"]["predicate"] == "name":

            employee_id = record["entity_id"]

            name = record["content"]["value"]

            employee_names[
                str(name).lower()
            ] = employee_id

    employment_types = {}

    for record in evidence:

        if (
            record["content"]["predicate"]
            == "employment_type"
        ):

            value = str(
                record["content"]["value"]
            )

            employment_types[
                value.lower()
            ] = f"employment_type:{value.lower()}"

    # --------------------------------------------------
    # Identify entity
    # --------------------------------------------------

    entity = {
        "type": None,
        "name": None,
        "id": None,
    }

    # First look for an employee name.
    for name, employee_id in employee_names.items():

        if re.search(
            rf"\b{re.escape(name)}\b",
            query_lower
        ):

            entity = {
                "type": "employee",
                "name": name.title(),
                "id": employee_id,
            }

            break

    # If no employee was found, look for employment type.
    if entity["type"] is None:

        for employment_type, entity_id in (
            employment_types.items()
        ):

            if employment_type in query_lower:

                entity = {
                    "type": "employment_type",
                    "name": employment_type,
                    "id": entity_id,
                }

                break

    # --------------------------------------------------
    # Identify requested predicates
    # --------------------------------------------------

    requested_predicates = []

    for predicate, patterns in PREDICATE_PATTERNS.items():

        for pattern in patterns:

            if pattern in query_lower:

                if predicate == "promotion":
                    requested_predicates.append(
                        "management_note"
                    )

                elif predicate == "salary_review":
                    requested_predicates.append(
                        "management_note"
                    )

                else:
                    requested_predicates.append(
                        predicate
                    )

                break

    # Remove duplicates while preserving order.
    requested_predicates = list(
        dict.fromkeys(requested_predicates)
    )

    # --------------------------------------------------
    # Add dependencies
    # --------------------------------------------------

    required_predicates = list(
        requested_predicates
    )

    for predicate in requested_predicates:

        dependencies = PREDICATE_DEPENDENCIES.get(
            predicate,
            []
        )

        for dependency in dependencies:

            # If the query already identifies the
            # employment type, we don't need to retrieve
            # employment_type separately.
            if (
                dependency == "employment_type"
                and entity["type"]
                == "employment_type"
            ):
                continue

            if dependency not in required_predicates:

                required_predicates.append(
                    dependency
                )

    # --------------------------------------------------
    # Determine intent
    # --------------------------------------------------

    if (
        "annual_leave_days"
        in requested_predicates
    ):

        intent = "determine_leave_entitlement"

    elif (
        "leave_balance"
        in requested_predicates
    ):

        intent = "check_leave_balance"

    elif (
        "parental_leave_eligible"
        in requested_predicates
    ):

        intent = (
            "determine_parental_leave_eligibility"
        )

    elif (
        "parental_leave_days"
        in requested_predicates
    ):

        intent = (
            "determine_parental_leave_entitlement"
        )

    elif (
        "management_note"
        in requested_predicates
    ):

        intent = (
            "retrieve_management_information"
        )

    elif (
        "employment_type"
        in requested_predicates
    ):

        intent = (
            "retrieve_employment_information"
        )

    else:

        intent = "unknown"

    # --------------------------------------------------
    # Explain why information is needed
    # --------------------------------------------------

    information_needed = []

    for predicate in required_predicates:

        if predicate == "employment_type":

            reason = (
                "Determines which employee-specific "
                "policy rule applies."
            )

        elif predicate == "annual_leave_days":

            reason = (
                "Provides the annual leave entitlement."
            )

        elif predicate == "leave_balance":

            reason = (
                "Provides the employee's remaining "
                "leave balance."
            )

        elif predicate == "parental_leave_days":

            reason = (
                "Provides the number of parental "
                "leave days available."
            )

        elif predicate == "parental_leave_eligible":

            reason = (
                "Determines whether the employee is "
                "eligible for parental leave."
            )

        elif predicate == "management_note":

            reason = (
                "Provides relevant management "
                "information about the employee."
            )

        else:

            reason = (
                "Provides information required "
                "by the user's task."
            )

        information_needed.append({
            "predicate": predicate,
            "reason": reason,
        })

    # --------------------------------------------------
    # Build task specification
    # --------------------------------------------------

    return {
        "entity": entity,

        "intent": intent,

        "information_needed": information_needed,

        "required_predicates": required_predicates,

        "constraints": {
            "current_only": True,
        },
    }
    
if __name__ == "__main__":

    query = input(
        "Enter HR query: "
    )

    task = interpret_task(query)

    print(
        json.dumps(
            task,
            indent=2,
            ensure_ascii=False
        )
    )