from oem import credit, feedback
from oem import recommend as R


def test_orcid_forms_and_check_digit():
    assert credit.normalize_orcid("https://orcid.org/0000-0002-1825-0097") == "0000-0002-1825-0097"
    assert credit.normalize_orcid("0000000218250097") == "0000-0002-1825-0097"
    assert credit.orcid_is_valid("0000-0002-1825-0097")
    assert credit.orcid_is_valid("0000-0002-9079-593X")
    assert not credit.orcid_is_valid("0000-0002-1825-0098")
    assert credit.normalize_orcid("") == ""


def test_listed_credit_keeps_name_and_orcid_unlisted_keeps_nothing():
    assert credit.credit_record("  Ana   Ruiz ", "orcid.org/0000-0002-1825-0097") == {
        "listed": True, "name": "Ana Ruiz", "orcid": "0000-0002-1825-0097"}
    assert credit.credit_record("Ana Ruiz", "0000-0002-1825-0097", listed=False) == {"listed": False}


def test_problems():
    assert credit.credit_problems({"listed": False}) == []
    assert credit.credit_problems(credit.credit_record("", "")) != []
    assert credit.credit_problems(credit.credit_record("Ana", "0000-0002-1825-0098")) != []
    assert credit.credit_problems(credit.credit_record("Ana", "")) == []


def test_marker_round_trip_and_refusal():
    line = credit.credit_line(credit.credit_record("Ana Ruiz", "0000-0002-1825-0097"))
    assert credit.parse_marker("text\n" + line) == {"listed": True, "name": "Ana Ruiz", "orcid": "0000-0002-1825-0097"}
    assert credit.parse_marker(credit.credit_line({"listed": False})) is None
    assert credit.parse_marker('<!-- humeta-credit {"name": "X", "orcid": "1234"} -->') is None
    assert credit.parse_marker("<!-- humeta-credit {broken -->") is None


def test_feedback_issue_carries_the_credit():
    issue = feedback.build_issue("broken", "2. Theory and Measures", "The construct list does not load after I pick a theory.",
                                 name="Ana Ruiz", credit=credit.credit_record("Ana Ruiz", "0000-0002-1825-0097"))
    assert credit.parse_marker(issue.body)["name"] == "Ana Ruiz"
    assert "close the issue as completed" in issue.body
    quiet = feedback.build_issue("broken", "2. Theory and Measures", "The construct list does not load after I pick a theory.",
                                 credit={"listed": False})
    assert credit.parse_marker(quiet.body) is None


def test_recommendation_keeps_credit_in_its_file_and_pull_request():
    rec = R.analysis_recommendation(name="McDonald's omega", purpose="Reliability without tau-equivalence.")
    rec["credit"] = credit.credit_record("Ana Ruiz")
    path, text = R.file_for(rec)
    assert '"credit"' in text and "Ana Ruiz" in text
    assert credit.parse_marker(R.pr_description(rec))["name"] == "Ana Ruiz"
