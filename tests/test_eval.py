from docstract.eval.generator import generate_dataset
from docstract.eval.metrics import aggregate, score_record


def test_generator_is_deterministic_and_consistent():
    a = generate_dataset(5, seed=7)
    b = generate_dataset(5, seed=7)
    assert [t for t, _ in a] == [t for t, _ in b]
    for _, truth in a:
        items_sum = round(sum(i["total_price"] for i in truth["items"]), 2)
        assert items_sum == truth["subtotal"]
        assert round(truth["subtotal"] + truth["tax"], 2) == truth["total"]


def test_score_record_perfect_match():
    _, truth = generate_dataset(1, seed=1)[0]
    scores = score_record(truth, truth)
    assert all(v == 1.0 for v in scores.values())


def test_score_record_partial():
    _, truth = generate_dataset(1, seed=1)[0]
    predicted = dict(truth)
    predicted["total"] = (truth["total"] or 0) + 5
    predicted["merchant_name"] = "WRONG SHOP"
    scores = score_record(truth, predicted)
    assert scores["total"] == 0.0
    assert scores["merchant_name"] == 0.0
    assert scores["date"] == 1.0


def test_amount_tolerance():
    _, truth = generate_dataset(1, seed=2)[0]
    predicted = dict(truth)
    predicted["total"] = truth["total"] + 0.005  # within 1 cent
    assert score_record(truth, predicted)["total"] == 1.0


def test_aggregate():
    report = aggregate([{"a": 1.0, "b": 0.0}, {"a": 0.0, "b": 0.0}])
    assert report["a"] == 0.5
    assert report["b"] == 0.0
    assert "OVERALL" in report
