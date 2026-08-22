import sys
from pathlib import Path


# --------------------------------------------------
# Project imports
# --------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(
    0,
    str(ROOT / "src")
)

from task_interpreter import interpret_task
from retrieve import retrieve_context


# --------------------------------------------------
# Common gateway
# --------------------------------------------------

def get_context(query):
    """
    Common gateway contract used by all downstream tasks.

    Input:
        Natural-language HR query

    Output:
        {
            "task": ...,
            "context": [...],
            "warnings": [...],
            "excluded": [...]
        }
    """

    task = interpret_task(query)

    return retrieve_context(
        task,
        access_scope="public"
    )


# --------------------------------------------------
# Downstream Task 1
# --------------------------------------------------

def leave_assistant(query):
    """
    Downstream agent task:
    Answer employee leave questions using only
    the context returned by the gateway.
    """

    gateway_result = get_context(query)

    context = gateway_result["context"]

    annual_leave_days = None
    employment_type = None

    for item in context:

        fact = item["fact"]

        if fact["predicate"] == "annual_leave_days":
            annual_leave_days = fact["value"]

        elif fact["predicate"] == "employment_type":
            employment_type = fact["value"]

    if annual_leave_days is None:

        return {
            "answer": (
                "I cannot determine the annual leave "
                "entitlement from the available context."
            ),
            "gateway_result": gateway_result,
        }

    answer = (
        f"The employee is entitled to "
        f"{annual_leave_days} annual leave days."
    )

    return {
        "task": "leave_assistant",
        "answer": answer,
        "gateway_result": gateway_result,
    }


# --------------------------------------------------
# Downstream Task 2
# --------------------------------------------------

def policy_assistant(query):
    """
    Downstream agent task:
    Answer HR policy/eligibility questions using
    the same gateway contract.
    """

    gateway_result = get_context(query)

    context = gateway_result["context"]

    parental_leave_eligible = None
    employment_type = None

    for item in context:

        fact = item["fact"]

        if fact["predicate"] == "parental_leave_eligible":
            parental_leave_eligible = fact["value"]

        elif fact["predicate"] == "employment_type":
            employment_type = fact["value"]

    if parental_leave_eligible is None:

        return {
            "answer": (
                "I cannot determine parental leave "
                "eligibility from the available context."
            ),
            "gateway_result": gateway_result,
        }

    if parental_leave_eligible:

        answer = (
            f"The employee is eligible for parental leave."
        )

    else:

        answer = (
            f"The employee is not eligible for parental "
            f"leave."
        )

    return {
        "task": "policy_assistant",
        "answer": answer,
        "gateway_result": gateway_result,
    }


# --------------------------------------------------
# Demo
# --------------------------------------------------

def main():

    print("=" * 70)
    print("DOWNSTREAM AGENT TASK DEMO")
    print("=" * 70)

    # ----------------------------------------------
    # Task 1
    # ----------------------------------------------

    query_1 = (
        "How many annual leave days does Ankit get?"
    )

    result_1 = leave_assistant(
        query_1
    )

    print()
    print("TASK 1: LEAVE ASSISTANT")
    print()
    print(
        f"Query: {query_1}"
    )
    print(
        f"Answer: {result_1['answer']}"
    )

    print(
        "Context evidence:"
    )

    for item in result_1[
        "gateway_result"
    ]["context"]:

        print(
            f"  - {item['evidence_id']}"
        )

    # ----------------------------------------------
    # Task 2
    # ----------------------------------------------

    query_2 = (
        "Is Chandra eligible for parental leave?"
    )

    result_2 = policy_assistant(
        query_2
    )

    print()
    print("TASK 2: POLICY ASSISTANT")
    print()
    print(
        f"Query: {query_2}"
    )
    print(
        f"Answer: {result_2['answer']}"
    )

    print(
        "Context evidence:"
    )

    for item in result_2[
        "gateway_result"
    ]["context"]:

        print(
            f"  - {item['evidence_id']}"
        )

    # ----------------------------------------------
    # Contract demonstration
    # ----------------------------------------------

    print()
    print("=" * 70)
    print("COMMON GATEWAY CONTRACT")
    print("=" * 70)

    print(
        """
Both downstream tasks use the same gateway:

    query
      ↓
    interpret_task()
      ↓
    retrieve_context()
      ↓
    {
        task,
        context,
        warnings,
        excluded
    }
      ↓
    downstream agent
        """
    )


if __name__ == "__main__":
    main()