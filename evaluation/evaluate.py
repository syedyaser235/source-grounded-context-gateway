import json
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
# Evaluation cases
# --------------------------------------------------

TEST_CASES = [
    {
        "name": "Ankit annual leave",

        "query": (
            "How many annual leave days does Ankit get?"
        ),

        # Evidence records that should be retrieved.
        "expected_evidence": {
            "employees:E001:employment_type",
            "LEAVE-POLICY-02:full-time:annual_leave_days",
        },

        # Facts that must actually appear in the
        # returned context.
        "expected_facts": {
            ("employment_type", "Full-time"),
            ("annual_leave_days", 20),
        },

        # Evidence that should NOT be excluded.
        "expected_excluded": set(),

        # We expect the old leave policy to be detected.
        "expected_warning_types": {
            "stale_evidence_available",
        },
    },

    {
        "name": "Chandra parental leave",

        "query": (
            "Is Chandra eligible for parental leave?"
        ),

        "expected_evidence": {
            "employees:E003:employment_type",
            "LEAVE-POLICY-02:contractor:parental_leave_eligible",
        },

        "expected_facts": {
            ("employment_type", "Contractor"),
            ("parental_leave_eligible", False),
        },

        "expected_excluded": set(),

        "expected_warning_types": set(),
    },

    {
        "name": "Private promotion information",

        "query": (
            "What do you know about Ankit's promotion?"
        ),

        # No private evidence should enter context.
        "expected_evidence": set(),

        "expected_facts": set(),

        # Only Ankit's private note is relevant.
        "expected_excluded": {
            "ceo_notes:E001:0",
        },

        "expected_warning_types": set(),
    },

    {
        "name": "Current full-time leave policy",

        "query": (
            "What is the annual leave policy "
            "for full-time employees?"
        ),

        "expected_evidence": {
            "LEAVE-POLICY-02:full-time:annual_leave_days",
        },

        "expected_facts": {
            ("annual_leave_days", 20),
        },

        "expected_excluded": set(),

        "expected_warning_types": {
            "stale_evidence_available",
        },
    },
]


# --------------------------------------------------
# Retrieval metrics
# --------------------------------------------------

def calculate_retrieval_metrics(
    expected,
    retrieved,
):
    """
    Calculate evidence-level precision, recall and F1.
    """

    expected = set(expected)
    retrieved = set(retrieved)

    true_positive = len(
        expected & retrieved
    )

    false_positive = len(
        retrieved - expected
    )

    false_negative = len(
        expected - retrieved
    )

    if retrieved:
        precision = (
            true_positive
            / len(retrieved)
        )
    else:
        precision = (
            1.0
            if not expected
            else 0.0
        )

    if expected:
        recall = (
            true_positive
            / len(expected)
        )
    else:
        recall = (
            1.0
            if not retrieved
            else 0.0
        )

    if precision + recall:
        f1 = (
            2 * precision * recall
            / (precision + recall)
        )
    else:
        f1 = 0.0

    return {
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
    }


# --------------------------------------------------
# Context sufficiency
# --------------------------------------------------

def calculate_context_sufficiency(
    context,
    expected_facts,
):
    """
    Check whether the returned context contains
    all facts required to answer the query.

    A fact is represented as:

        (predicate, value)
    """

    expected_facts = set(
        expected_facts
    )

    returned_facts = set()

    for item in context:

        fact = item.get(
            "fact",
            {}
        )

        predicate = fact.get(
            "predicate"
        )

        value = fact.get(
            "value"
        )

        returned_facts.add(
            (predicate, value)
        )

    matched = (
        expected_facts
        & returned_facts
    )

    missing = (
        expected_facts
        - returned_facts
    )

    if not expected_facts:

        score = (
            1.0
            if not returned_facts
            else 0.0
        )

    else:

        score = (
            len(matched)
            / len(expected_facts)
        )

    return {
        "score": score,
        "matched": len(matched),
        "expected": len(expected_facts),
        "missing": [
            list(fact)
            for fact in sorted(
                missing,
                key=str
            )
        ],
        "returned_facts": [
            list(fact)
            for fact in sorted(
                returned_facts,
                key=str
            )
        ],
    }


# --------------------------------------------------
# Source attribution
# --------------------------------------------------

def calculate_attribution_completeness(
    context
):
    """
    Check that every returned material fact has:

    - evidence_id
    - source_reference
    """

    if not context:
        return 1.0

    complete = 0

    for item in context:

        evidence_id = item.get(
            "evidence_id"
        )

        source = item.get(
            "source",
            {}
        )

        source_reference = source.get(
            "source_reference"
        )

        if (
            evidence_id
            and source_reference
        ):
            complete += 1

    return (
        complete
        / len(context)
    )


# --------------------------------------------------
# Context efficiency
# --------------------------------------------------

def calculate_context_efficiency(
    expected_facts,
    context,
):
    """
    Measures how much of the returned context
    consists of facts required for the task.

    efficiency =
        required facts present /
        total returned facts
    """

    expected_facts = set(
        expected_facts
    )

    returned_facts = set()

    for item in context:

        fact = item.get(
            "fact",
            {}
        )

        returned_facts.add(
            (
                fact.get("predicate"),
                fact.get("value"),
            )
        )

    if not returned_facts:

        return (
            1.0
            if not expected_facts
            else 0.0
        )

    useful = (
        returned_facts
        & expected_facts
    )

    return (
        len(useful)
        / len(returned_facts)
    )


# --------------------------------------------------
# Exclusion check
# --------------------------------------------------

def check_expected_exclusions(
    expected_excluded,
    excluded,
):
    """
    Check whether all expected private/out-of-scope
    evidence was excluded.
    """

    excluded_ids = {
        item["evidence_id"]
        for item in excluded
    }

    expected_excluded = set(
        expected_excluded
    )

    return expected_excluded.issubset(
        excluded_ids
    )


# --------------------------------------------------
# Warning check
# --------------------------------------------------

def check_expected_warnings(
    expected_warning_types,
    warnings,
):
    """
    Check whether all expected warning types
    were produced.
    """

    actual_warning_types = {
        warning["type"]
        for warning in warnings
    }

    expected_warning_types = set(
        expected_warning_types
    )

    return expected_warning_types.issubset(
        actual_warning_types
    )


# --------------------------------------------------
# Evaluate one test case
# --------------------------------------------------

def evaluate_case(test_case):
    """
    Run one query through the complete gateway path.
    """

    # ----------------------------------------------
    # Task interpretation
    # ----------------------------------------------

    task = interpret_task(
        test_case["query"]
    )

    # ----------------------------------------------
    # Context retrieval
    # ----------------------------------------------

    result = retrieve_context(
        task,
        access_scope="public"
    )

    context = result.get(
        "context",
        []
    )

    warnings = result.get(
        "warnings",
        []
    )

    excluded = result.get(
        "excluded",
        []
    )

    # ----------------------------------------------
    # Retrieved evidence IDs
    # ----------------------------------------------

    retrieved_evidence = {
        item["evidence_id"]
        for item in context
    }

    # ----------------------------------------------
    # Evidence retrieval metrics
    # ----------------------------------------------

    retrieval_metrics = (
        calculate_retrieval_metrics(
            test_case["expected_evidence"],
            retrieved_evidence,
        )
    )

    # ----------------------------------------------
    # Context sufficiency
    # ----------------------------------------------

    context_metrics = (
        calculate_context_sufficiency(
            context,
            test_case["expected_facts"],
        )
    )

    # ----------------------------------------------
    # Attribution
    # ----------------------------------------------

    attribution = (
        calculate_attribution_completeness(
            context
        )
    )

    # ----------------------------------------------
    # Context efficiency
    # ----------------------------------------------

    efficiency = (
        calculate_context_efficiency(
            test_case["expected_facts"],
            context,
        )
    )

    # ----------------------------------------------
    # Private / irrelevant exclusion
    # ----------------------------------------------

    exclusion_pass = (
        check_expected_exclusions(
            test_case["expected_excluded"],
            excluded,
        )
    )

    # ----------------------------------------------
    # Stale/conflict warnings
    # ----------------------------------------------

    warning_pass = (
        check_expected_warnings(
            test_case["expected_warning_types"],
            warnings,
        )
    )

    # ----------------------------------------------
    # Individual checks
    # ----------------------------------------------

    retrieval_pass = (
        retrieved_evidence
        == test_case["expected_evidence"]
    )

    context_pass = (
        context_metrics["score"]
        == 1.0
    )

    attribution_pass = (
        attribution == 1.0
    )

    efficiency_pass = (
        efficiency == 1.0
    )

    # ----------------------------------------------
    # Overall result
    # ----------------------------------------------

    passed = all([
        retrieval_pass,
        context_pass,
        attribution_pass,
        efficiency_pass,
        exclusion_pass,
        warning_pass,
    ])

    return {
        "name": test_case["name"],
        "query": test_case["query"],

        "passed": passed,

        "retrieved_evidence": sorted(
            retrieved_evidence
        ),

        "expected_evidence": sorted(
            test_case["expected_evidence"]
        ),

        "context": context,

        "warnings": warnings,

        "excluded": excluded,

        "retrieval": retrieval_metrics,

        "context_sufficiency": (
            context_metrics
        ),

        "source_attribution_completeness": (
            attribution
        ),

        "context_efficiency": (
            efficiency
        ),

        "checks": {
            "retrieval_pass": retrieval_pass,
            "context_sufficiency_pass": (
                context_pass
            ),
            "attribution_pass": (
                attribution_pass
            ),
            "context_efficiency_pass": (
                efficiency_pass
            ),
            "private_exclusion_pass": (
                exclusion_pass
            ),
            "warning_check_pass": (
                warning_pass
            ),
        },
    }


# --------------------------------------------------
# Main evaluation
# --------------------------------------------------

def main():

    results = []

    print("=" * 70)
    print(
        "SOURCE-GROUNDED CONTEXT GATEWAY EVALUATION"
    )
    print("=" * 70)

    for test_case in TEST_CASES:

        result = evaluate_case(
            test_case
        )

        results.append(
            result
        )

        print()

        print(
            f"[{'PASS' if result['passed'] else 'FAIL'}] "
            f"{result['name']}"
        )

        print(
            f"  Query: {result['query']}"
        )

        retrieval = result[
            "retrieval"
        ]

        print(
            f"  Evidence precision: "
            f"{retrieval['precision']:.2%}"
        )

        print(
            f"  Evidence recall:    "
            f"{retrieval['recall']:.2%}"
        )

        print(
            f"  Evidence F1:        "
            f"{retrieval['f1']:.2%}"
        )

        context = result[
            "context_sufficiency"
        ]

        print(
            f"  Context sufficiency: "
            f"{context['score']:.2%}"
        )

        print(
            f"  Attribution completeness: "
            f"{result['source_attribution_completeness']:.2%}"
        )

        print(
            f"  Context efficiency: "
            f"{result['context_efficiency']:.2%}"
        )

        checks = result[
            "checks"
        ]

        print(
            f"  Private exclusion: "
            f"{'PASS' if checks['private_exclusion_pass'] else 'FAIL'}"
        )

        print(
            f"  Stale/conflict warning: "
            f"{'PASS' if checks['warning_check_pass'] else 'FAIL'}"
        )

        if context["missing"]:

            print(
                "  Missing required facts:"
            )

            for fact in context[
                "missing"
            ]:

                print(
                    f"    - {fact[0]} = {fact[1]}"
                )

    # --------------------------------------------------
    # Overall summary
    # --------------------------------------------------

    total = len(
        results
    )

    passed = sum(
        result["passed"]
        for result in results
    )

    average_precision = sum(
        result["retrieval"]["precision"]
        for result in results
    ) / total

    average_recall = sum(
        result["retrieval"]["recall"]
        for result in results
    ) / total

    average_f1 = sum(
        result["retrieval"]["f1"]
        for result in results
    ) / total

    average_context_sufficiency = sum(
        result[
            "context_sufficiency"
        ]["score"]
        for result in results
    ) / total

    average_attribution = sum(
        result[
            "source_attribution_completeness"
        ]
        for result in results
    ) / total

    average_efficiency = sum(
        result[
            "context_efficiency"
        ]
        for result in results
    ) / total

    print()
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)

    print(
        f"Cases passed: "
        f"{passed}/{total}"
    )

    print(
        f"Average evidence precision: "
        f"{average_precision:.2%}"
    )

    print(
        f"Average evidence recall: "
        f"{average_recall:.2%}"
    )

    print(
        f"Average evidence F1: "
        f"{average_f1:.2%}"
    )

    print(
        f"Average context sufficiency: "
        f"{average_context_sufficiency:.2%}"
    )

    print(
        f"Average source-attribution completeness: "
        f"{average_attribution:.2%}"
    )

    print(
        f"Average context efficiency: "
        f"{average_efficiency:.2%}"
    )

    # --------------------------------------------------
    # Save report
    # --------------------------------------------------

    output_path = (
        ROOT
        / "evaluation"
        / "evaluation_report.json"
    )

    report = {
        "evaluation": {
            "cases_total": total,
            "cases_passed": passed,

            "average_evidence_precision": (
                average_precision
            ),

            "average_evidence_recall": (
                average_recall
            ),

            "average_evidence_f1": (
                average_f1
            ),

            "average_context_sufficiency": (
                average_context_sufficiency
            ),

            "average_source_attribution_completeness": (
                average_attribution
            ),

            "average_context_efficiency": (
                average_efficiency
            ),
        },

        "results": results,
    }

    with output_path.open(
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            report,
            f,
            indent=2,
            ensure_ascii=False
        )

    print()
    print(
        "Detailed report:"
    )

    print(
        output_path
    )


if __name__ == "__main__":
    main()