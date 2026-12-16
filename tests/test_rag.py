from rag.ingest import chunk_markdown

DOC = """# Deploy failures

Applies to: web.

## Symptoms
ImagePullBackOff appears.

## Fix
Rerun the deploy stage.
"""


def test_one_chunk_per_section_with_title_prefix():
    chunks = chunk_markdown(DOC)
    assert [t for t, _ in chunks] == ["Deploy failures"] * 3
    assert chunks[1][1].startswith("Deploy failures / Symptoms\n")
    assert "ImagePullBackOff" in chunks[1][1]


def test_text_before_first_section_is_kept():
    assert chunks_text(DOC)[0].startswith("Deploy failures\nApplies to")


def test_no_empty_chunks():
    assert all(c.strip() for _, c in chunk_markdown("# T\n\n## A\n\n## B\ntext\n"))


def chunks_text(doc):
    return [c for _, c in chunk_markdown(doc)]
