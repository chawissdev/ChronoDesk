from datetime import datetime, timedelta, timezone

import pytest

from chronodesk_backend.enrich.dedupe import Candidate, assign_cluster, cosine

T0 = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)


def test_cosine():
    assert cosine([1, 0], [1, 0]) == pytest.approx(1.0)
    assert cosine([1, 0], [0, 1]) == pytest.approx(0.0)
    assert cosine([0, 0], [1, 0]) == 0.0


def test_similar_article_joins_existing_cluster():
    existing = [Candidate(id=1, cluster_id=1, published_at=T0, vec=[1.0, 0.0])]
    assert assign_cluster(2, [0.99, 0.05], T0 + timedelta(hours=3), existing, threshold=0.9) == 1


def test_different_article_starts_new_cluster():
    existing = [Candidate(id=1, cluster_id=1, published_at=T0, vec=[1.0, 0.0])]
    assert assign_cluster(2, [0.0, 1.0], T0, existing, threshold=0.9) == 2


def test_same_text_outside_time_window_is_a_new_story():
    existing = [Candidate(id=1, cluster_id=1, published_at=T0, vec=[1.0, 0.0])]
    assert assign_cluster(2, [1.0, 0.0], T0 + timedelta(days=5), existing, threshold=0.9) == 2


def test_joins_the_cluster_of_the_best_match():
    existing = [
        Candidate(id=1, cluster_id=1, published_at=T0, vec=[1.0, 0.0]),
        Candidate(id=5, cluster_id=3, published_at=T0, vec=[0.6, 0.8]),
    ]
    assert assign_cluster(9, [0.6, 0.8], T0, existing, threshold=0.9) == 3


def test_empty_history_starts_new_cluster():
    assert assign_cluster(7, [1.0, 0.0], T0, [], threshold=0.9) == 7
