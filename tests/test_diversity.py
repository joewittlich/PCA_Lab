from sre_pca.diversity import diversity_summary, mechanism_bins


def _blob(t: int, deadlock=False, auth=False, files=False, pool=False, disk=False, gap=None):
    status = {}
    if deadlock:
        status["500"] = 1
    if auth:
        status["401"] = 1
    if files:
        status["404"] = 1
    if pool:
        status["503"] = 1
    return {
        "t": t,
        "user_n": {"catalog": 20, "checkout": 20},
        "user_status": {"catalog": status, "checkout": {}},
        "user_hist": {"catalog": [0] * 11, "checkout": [0] * 11},
        "store_read_status": {"500": 1} if deadlock else {},
        "checkout_files_final": {"404": 1} if files else {},
        "pool_wait_s_max": 0.5 if pool else 0.0,
        "disk_read_s_max": 0.2 if disk else 0.0,
        "latest_404": 0,
        "gap": list(gap or []),
    }


def test_specialized_hour_is_distinct_from_mixed_hour():
    specialized = [_blob(t, deadlock=True) for t in range(10)]
    mixed = [
        _blob(t, deadlock=(t % 4 == 0), auth=(t % 4 == 1),
               files=(t % 4 == 2), pool=(t % 4 == 3))
        for t in range(12)
    ]

    specialized_report = diversity_summary(specialized)
    mixed_report = diversity_summary(mixed)
    assert specialized_report["distinct_mechanisms"] == 1
    assert specialized_report["dominant_mechanism"] == "deadlock"
    assert specialized_report["diversity_status"] == "specialized"
    assert mixed_report["distinct_mechanisms"] >= 3
    assert mixed_report["diversity_status"] in {"diverse", "mostly-specialized"}


def test_mechanism_bins_keep_sidecar_tags_and_caller_impact_separate():
    frame = mechanism_bins([
        _blob(1, deadlock=True),
        _blob(2, auth=True),
    ])
    assert frame.loc[0, "deadlock"]
    assert not frame.loc[0, "auth"]
    assert frame.loc[1, "auth"]
    assert frame["caller_impact"].all()


def test_diversity_uses_occurrences_and_excludes_gap_bins():
    mixed = [
        _blob(t, deadlock=True, auth=True, files=True, pool=True, disk=True)
        for t in range(5)
    ]
    report = diversity_summary(mixed + [_blob(10, gap=["store"])])
    assert report["bins"] == 6
    assert report["valid_bins"] == 5
    assert report["gap_bins"] == 1
    assert report["simpson_diversity"] >= 0
    assert report["simpson_diversity"] <= 1
    assert report["diversity_status"] == "diverse"


def test_two_dominant_cooccurring_mechanisms_are_mostly_specialized():
    two_corners = [
        _blob(t, deadlock=True, auth=(t % 10 == 0))
        for t in range(50)
    ]
    for blob in two_corners:
        blob["latest_404"] = 1
    report = diversity_summary(two_corners)
    assert report["distinct_mechanisms"] == 3
    assert report["diversity_status"] == "mostly-specialized"
