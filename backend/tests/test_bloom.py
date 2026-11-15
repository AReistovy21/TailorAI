import pytest

from app.core.bloom import EmailBloomFilter


def test_bloom_filter_given_added_emails_has_zero_false_negatives() -> None:
    bloom = EmailBloomFilter(capacity=1_000, error_rate=0.01)
    emails = [f"user{i}@quantlab.io" for i in range(100)]
    for email in emails:
        bloom.add(email)

    for email in emails:
        assert bloom.might_contain(email.upper()) is True


def test_bloom_filter_given_unseen_emails_rejects_almost_all() -> None:
    bloom = EmailBloomFilter(capacity=1_000, error_rate=0.01)
    for i in range(200):
        bloom.add(f"known{i}@quantlab.io")

    false_positives = sum(
        1 for i in range(500) if bloom.might_contain(f"unknown{i}@quantlab.io")
    )
    assert false_positives < 25


def test_bloom_filter_given_clear_resets_membership() -> None:
    bloom = EmailBloomFilter(capacity=100, error_rate=0.01)
    bloom.add("alice@quantlab.io")
    assert bloom.might_contain("alice@quantlab.io") is True
    bloom.clear()
    assert bloom.might_contain("alice@quantlab.io") is False


@pytest.mark.parametrize(
    ("capacity", "error_rate"),
    [(0, 0.01), (-1, 0.01), (100, 0.0), (100, 1.0)],
)
def test_bloom_filter_given_invalid_params_raises_value_error(
    capacity: int, error_rate: float
) -> None:
    with pytest.raises(ValueError):
        EmailBloomFilter(capacity=capacity, error_rate=error_rate)
