import copy

import pytest

from labs.lab04 import analysis

VARIANT_9 = 9
CVE_ID = "CVE-2099-10001"


def _cvss_data(payload: dict) -> dict:
    return payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"][0][
        "cvssData"
    ]


def _report(payload: dict, variant: int = VARIANT_9) -> dict:
    record = analysis.extract_record(payload, CVE_ID)
    return analysis.build_report(record, CVE_ID, variant)


def test_sample_payload_variant_9_gives_other(sample_payload: dict) -> None:
    # У синтетичному файлі attackVector == "NETWORK", тому для варіанта 9 очікується other
    report = _report(sample_payload)
    assert report["decision"] == "other"
    assert report["observed"] == "NETWORK"
    assert report["score"] == 9.8
    assert report["rule"] == {
        "threshold": 5.0,
        "field": "attackVector",
        "expected": "LOCAL",
    }


@pytest.mark.parametrize(
    ("score", "expected_decision"),
    [
        (4.9, "other"),
        (5.0, "review"),
        (5.1, "review"),
        (9.8, "review"),
    ],
)
def test_threshold_boundary_with_local_vector(
    sample_payload: dict, score: float, expected_decision: str
) -> None:
    cvss = _cvss_data(sample_payload)
    cvss["attackVector"] = "LOCAL"
    cvss["baseScore"] = score

    report = _report(sample_payload)
    assert report["decision"] == expected_decision
    assert report["observed"] == "LOCAL"


@pytest.mark.parametrize("vector", ["NETWORK", "ADJACENT_NETWORK", "PHYSICAL"])
def test_high_score_with_non_local_vector_gives_other(
    sample_payload: dict, vector: str
) -> None:
    cvss = _cvss_data(sample_payload)
    cvss["attackVector"] = vector
    cvss["baseScore"] = 9.0

    assert _report(sample_payload)["decision"] == "other"


def test_not_found() -> None:
    payload = {"vulnerabilities": []}
    report = _report(payload)
    assert report["decision"] == "not_found"
    assert report["score"] is None
    assert report["observed"] is None
    assert report["vuln_status"] is None


def test_rejected_ignores_high_score(sample_payload: dict) -> None:
    cve = sample_payload["vulnerabilities"][0]["cve"]
    cve["vulnStatus"] = "Rejected"
    _cvss_data(sample_payload)["attackVector"] = "LOCAL"

    report = _report(sample_payload)
    assert report["decision"] == "rejected"
    assert report["vuln_status"] == "Rejected"
    assert report["score"] is None
    assert report["observed"] is None


def test_missing_status_gives_insufficient_data(sample_payload: dict) -> None:
    cve = sample_payload["vulnerabilities"][0]["cve"]
    del cve["vulnStatus"]

    report = _report(sample_payload)
    assert report["decision"] == "insufficient_data"
    assert report["score"] is None
    assert report["observed"] is None


def test_missing_metrics_gives_insufficient_data(sample_payload: dict) -> None:
    cve = sample_payload["vulnerabilities"][0]["cve"]
    del cve["metrics"]

    report = _report(sample_payload)
    assert report["decision"] == "insufficient_data"
    assert report["score"] is None


def test_missing_variant_field_gives_insufficient_data(sample_payload: dict) -> None:
    del _cvss_data(sample_payload)["attackVector"]

    report = _report(sample_payload)
    assert report["decision"] == "insufficient_data"
    assert report["observed"] is None


def test_primary_metric_has_priority_over_secondary(sample_payload: dict) -> None:
    metrics_list = sample_payload["vulnerabilities"][0]["cve"]["metrics"][
        "cvssMetricV31"
    ]
    secondary = copy.deepcopy(metrics_list[0])
    secondary["type"] = "Secondary"
    secondary["source"] = "secondary@example.org"
    secondary["cvssData"]["baseScore"] = 2.0
    secondary["cvssData"]["attackVector"] = "NETWORK"

    primary = copy.deepcopy(metrics_list[0])
    primary["type"] = "Primary"
    primary["source"] = "primary@example.org"
    primary["cvssData"]["baseScore"] = 6.5
    primary["cvssData"]["attackVector"] = "LOCAL"

    sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"] = [
        secondary,
        primary,
    ]

    report = _report(sample_payload)
    assert report["score"] == 6.5
    assert report["score_source"] == "primary@example.org"
    assert report["decision"] == "review"


def test_first_metric_selected_when_no_primary(sample_payload: dict) -> None:
    metrics_list = sample_payload["vulnerabilities"][0]["cve"]["metrics"][
        "cvssMetricV31"
    ]
    first = copy.deepcopy(metrics_list[0])
    first["type"] = "Secondary"
    first["source"] = "first@example.org"
    first["cvssData"]["baseScore"] = 5.5
    first["cvssData"]["attackVector"] = "LOCAL"

    second = copy.deepcopy(metrics_list[0])
    second["type"] = "Secondary"
    second["source"] = "second@example.org"
    second["cvssData"]["baseScore"] = 9.0
    second["cvssData"]["attackVector"] = "NETWORK"

    sample_payload["vulnerabilities"][0]["cve"]["metrics"]["cvssMetricV31"] = [
        first,
        second,
    ]

    report = _report(sample_payload)
    assert report["score_source"] == "first@example.org"
    assert report["decision"] == "review"


@pytest.mark.parametrize(
    "bad_score", [True, "9.8", -1.0, 10.5, float("nan"), float("inf")]
)
def test_invalid_base_score_raises_error(
    sample_payload: dict, bad_score: object
) -> None:
    _cvss_data(sample_payload)["baseScore"] = bad_score

    with pytest.raises(analysis.NvdDataError):
        analysis.extract_record(sample_payload, CVE_ID)


@pytest.mark.parametrize("bad_vector", [None, 123, "REMOTE", ""])
def test_invalid_attack_vector_raises_error(
    sample_payload: dict, bad_vector: object
) -> None:
    _cvss_data(sample_payload)["attackVector"] = bad_vector

    with pytest.raises(analysis.NvdDataError):
        _report(sample_payload)


def test_extract_record_does_not_mutate_payload(sample_payload: dict) -> None:
    snapshot = copy.deepcopy(sample_payload)
    analysis.extract_record(sample_payload, CVE_ID)
    assert sample_payload == snapshot
