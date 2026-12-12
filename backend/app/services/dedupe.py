import re

from app.schemas import Paper

PRIORITY = {
    "pdf_url": ["arxiv", "europepmc", "openalex", "crossref", "openaire"],
    "published": ["crossref", "openalex", "arxiv"],
    "url": ["crossref", "openalex", "arxiv"],
}
DEFAULT = ["crossref", "europepmc", "pubmed", "openalex", "openaire", "arxiv"]

# Fields with their own merge rule.
SPECIAL = {"id", "source", "abstract", "authors", "citation_count", "is_open_access"}


def _norm_title(title: str) -> str:
    return re.sub(r"\W+", "", title.lower())


def _surnames(authors: list[str]) -> set[str]:
    return {a.split()[-1].lower() for a in authors if a.strip()}


def _first_surname(authors: list[str]) -> str:
    for author in authors:
        parts = author.split()
        if parts:
            return parts[-1].lower()
    return ""


def _same_work(a: Paper, b: Paper) -> bool:
    if a.doi and b.doi and a.doi.lower().strip() == b.doi.lower().strip():
        return True

    title_a, title_b = _norm_title(a.title), _norm_title(b.title)
    if not title_a or title_a != title_b:
        return False

    if a.authors and b.authors:
        # Require the same first author, or at least two shared surnames, so
        # common surnames alone do not collapse distinct papers.
        shared = _surnames(a.authors) & _surnames(b.authors)
        if not shared:
            return False
        return (
            _first_surname(a.authors) == _first_surname(b.authors)
            or len(shared) >= 2
        )
    return True


def _rank(source: str, field: str) -> int:
    order = PRIORITY.get(field, DEFAULT)
    return order.index(source) if source in order else len(order)


def _merge(group: list[Paper]) -> Paper:
    if len(group) == 1:
        return group[0]

    update: dict = {}

    for field in Paper.model_fields:
        if field in SPECIAL:
            continue
        have = [p for p in group if getattr(p, field) not in (None, "", [])]
        if have:
            best = min(have, key=lambda p: _rank(p.source, field))
            update[field] = getattr(best, field)

    abstracts = [p.abstract for p in group if p.abstract]
    if abstracts:
        update["abstract"] = max(abstracts, key=len)

    author_lists = [p.authors for p in group if p.authors]
    if author_lists:
        update["authors"] = max(author_lists, key=len)

    counts = [p.citation_count for p in group if p.citation_count is not None]
    if counts:
        update["citation_count"] = max(counts)

    flags = [p.is_open_access for p in group if p.is_open_access is not None]
    if flags:
        update["is_open_access"] = any(flags)

    update["source"] = "+".join(sorted({s for p in group for s in p.source.split("+")}))
    return group[0].model_copy(update=update)


def dedupe_and_merge(papers: list[Paper]) -> list[Paper]:
    """Group papers that are the same work, then merge each group."""
    groups: list[list[Paper]] = []

    for paper in papers:
        for group in groups:
            if any(_same_work(paper, member) for member in group):
                group.append(paper)
                break
        else:
            groups.append([paper])

    return [_merge(group) for group in groups]
