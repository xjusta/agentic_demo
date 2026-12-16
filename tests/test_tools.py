from tools import get_pipeline_status, search_runbooks


def test_failed_pipeline_reports_stage():
    result = get_pipeline_status("build-api")
    assert result["status"] == "failed"
    assert result["failed_stage"] == "unit-tests"
    assert set(result) == {"pipeline", "status", "last_run", "failed_stage"}


def test_passing_pipeline_has_no_failed_stage():
    assert get_pipeline_status("nightly-tests")["failed_stage"] is None


def test_name_is_case_and_whitespace_insensitive():
    assert get_pipeline_status("  Deploy-Web ")["status"] == "failed"


def test_unknown_pipeline_does_not_raise():
    result = get_pipeline_status("no-such-pipeline")
    assert result["status"] == "unknown"
    assert result["pipeline"] == "no-such-pipeline"


def test_result_is_a_copy():
    get_pipeline_status("build-api")["status"] = "tampered"
    assert get_pipeline_status("build-api")["status"] == "failed"


def _stub(query: str, top_k: int):
    hit = {"title": "T", "source": "t.md", "snippet": query, "score": 0.9}
    return [hit] * top_k


def test_search_passes_query_and_top_k_to_retriever():
    hits = search_runbooks("ImagePullBackOff", top_k=2, retriever=_stub)
    assert len(hits) == 2
    assert hits[0]["snippet"] == "ImagePullBackOff"
    assert set(hits[0]) == {"title", "source", "snippet", "score"}


def test_search_default_top_k_is_3():
    assert len(search_runbooks("x", retriever=_stub)) == 3


def test_search_clamps_top_k():
    assert len(search_runbooks("x", top_k=500, retriever=_stub)) == 10
    assert len(search_runbooks("x", top_k=0, retriever=_stub)) == 1


def test_empty_query_returns_nothing():
    assert search_runbooks("   ", retriever=_stub) == []
