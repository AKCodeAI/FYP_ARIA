import streamlit as st

from api import ApiError, search_papers, summarize_paper
from components.sidebar import render_sidebar

st.set_page_config(
    page_title="ARIA Smart Research Assistant",
    page_icon="📚",
    layout="wide",
)


def render_paper(paper: dict) -> None:
    title = paper.get("title") or "Untitled"
    with st.expander(title):
        st.markdown(f"**Source:** `{paper.get('source', 'unknown')}`")
        authors = paper.get("authors") or []
        st.markdown(f"**Authors:** {', '.join(authors) if authors else 'Unknown'}")
        if paper.get("published"):
            st.markdown(f"**Published:** {paper['published']}")
        if paper.get("citation_count") is not None:
            st.markdown(f"**Citations:** {paper['citation_count']}")
        if paper.get("abstract"):
            st.write(paper["abstract"])

        link_cols = st.columns(2)
        if paper.get("url"):
            link_cols[0].link_button("View paper", paper["url"], use_container_width=True)
        if paper.get("pdf_url"):
            link_cols[1].link_button("PDF", paper["pdf_url"], use_container_width=True)

        if st.button("✨ Summarize", key=f"summarize-{paper.get('id')}"):
            with st.spinner("Summarizing..."):
                try:
                    summary = summarize_paper(paper)
                except ApiError as exc:
                    st.error(str(exc))
                else:
                    st.info(summary)


def render_search() -> None:
    query = st.text_input("Research topic", placeholder="e.g. Large Language Models")
    per_source = st.slider("Results per source", 1, 20, 5)

    if st.button("Search Papers", type="primary"):
        if not query.strip():
            st.warning("Please enter a research topic.")
            return
        with st.spinner("Searching arXiv, Crossref, and OpenAlex..."):
            try:
                result = search_papers(query.strip(), per_source)
            except ApiError as exc:
                st.error(str(exc))
                return
        st.session_state["papers"] = result.get("papers", [])
        st.session_state["failed_sources"] = result.get("failed_sources", [])

    papers = st.session_state.get("papers", [])
    failed = st.session_state.get("failed_sources", [])

    if failed:
        st.warning(f"Some sources were unavailable: {', '.join(failed)}")
    if papers:
        st.metric("Papers found", len(papers))
        for paper in papers:
            render_paper(paper)


def render_summarize() -> None:
    papers = st.session_state.get("papers", [])
    if not papers:
        st.info("Search for papers first, then summarize them here.")
        return

    titles = [paper.get("title") or "Untitled" for paper in papers]
    index = st.selectbox(
        "Choose a paper",
        range(len(papers)),
        format_func=lambda i: titles[i],
    )
    paper = papers[index]

    if st.button("✨ Summarize", type="primary"):
        with st.spinner("Summarizing..."):
            try:
                summary = summarize_paper(paper)
            except ApiError as exc:
                st.error(str(exc))
            else:
                st.info(summary)


page = render_sidebar()
st.title("📚 ARIA Smart Research Assistant")
st.caption(
    "Search and summarize scientific literature across arXiv, Crossref, and OpenAlex."
)

if page == "Search Papers":
    render_search()
elif page == "Summarize":
    render_summarize()
else:
    st.info("Paper comparison is on the roadmap.")
