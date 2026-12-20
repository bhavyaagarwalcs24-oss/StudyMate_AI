"""PDF Summarizer & revision notes page."""

from __future__ import annotations

import html
import streamlit as st

from config import COMMON_SUBJECTS, CONFIG
from database.repositories import DocumentRepository
from services.gemini_service import GeminiService
from services.pdf_service import extract_text_from_pdf
from ui.components import (
    get_gemini_status,
    record_gemini_runtime_error,
    record_gemini_runtime_success,
    render_api_key_warning,
)
from utils.error_handlers import StudyMateAPIError


def _render_document_analysis(doc: dict) -> None:
    """Render saved summaries, topics, revision notes, and extracted text."""
    st.markdown(f"### 📄 {doc['filename']}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Subject", doc.get("subject", "General"))
    m2.metric("Pages", doc.get("page_count", 0))
    m3.metric("Characters", f"{doc.get('char_count', 0):,}")
    m4.metric("Status", doc.get("status", "extracted").title())

    has_summary = bool(doc.get("short_summary") or doc.get("detailed_summary"))
    tabs = st.tabs(
        ["Short Summary", "Detailed Summary", "Important Topics", "Revision Notes", "Extracted Text"]
    )

    with tabs[0]:
        if has_summary and doc.get("short_summary"):
            st.markdown(
                f'<div class="sm-panel" style="white-space:pre-wrap;">{html.escape(doc["short_summary"])}</div>',
                unsafe_allow_html=True,
            )
        else:
            st.info("Click **Generate AI Summary & Notes** below to summarize this PDF.")

    with tabs[1]:
        if doc.get("detailed_summary"):
            st.markdown(doc["detailed_summary"])
        else:
            st.info("Detailed summary not generated yet.")

    with tabs[2]:
        topics = doc.get("important_topics") or []
        if topics:
            pills = "".join(f'<span class="sm-topic-pill">{html.escape(t)}</span>' for t in topics)
            st.markdown(f"<div style='padding:0.4rem 0;'>{pills}</div>", unsafe_allow_html=True)
        else:
            st.info("Important topics not extracted yet.")

    with tabs[3]:
        if doc.get("revision_notes"):
            st.markdown(doc["revision_notes"])
            export_md = (
                f"# Revision Notes: {doc['filename']}\n"
                f"**Subject:** {doc.get('subject', 'General')}\n\n"
                f"## Short Summary\n{doc.get('short_summary', '')}\n\n"
                f"## Important Topics\n"
                + "\n".join(f"- {t}" for t in (doc.get("important_topics") or []))
                + f"\n\n## Revision Notes\n{doc.get('revision_notes', '')}\n"
            )
            st.download_button(
                "⬇️ Download Revision Notes (.md)",
                data=export_md,
                file_name=f"{doc['filename'].rsplit('.', 1)[0]}_revision_notes.md",
                mime="text/markdown",
            )
        else:
            st.info("Revision notes not generated yet.")

    with tabs[4]:
        raw_text = doc.get("extracted_text", "")
        st.text_area(
            "Extracted PDF text preview",
            value=raw_text[:12000] + ("\n\n...[truncated for display]..." if len(raw_text) > 12000 else ""),
            height=280,
            disabled=True,
        )


def render_pdf_summarizer(student: dict) -> None:
    student_id = int(student["id"])
    owner_user_id = student.get("user_id")
    doc_repo = DocumentRepository()

    st.markdown("## 📄 PDF Summarizer")
    st.caption(
        f"Upload study PDFs (up to {CONFIG.max_pdf_size_mb} MB). Empty, scanned/image-only, encrypted, and invalid PDFs are handled gracefully."
    )

    key_ok = render_api_key_warning()

    with st.container(border=True):
        c1, c2 = st.columns([2.2, 1])
        with c1:
            uploaded = st.file_uploader(
                "Upload a PDF study document",
                type=["pdf"],
                help="Text-based PDFs work best. Scanned PDFs need OCR first.",
            )
        with c2:
            subject = st.selectbox("Document Subject", COMMON_SUBJECTS, index=0, key="pdf_subject")

        if uploaded is not None:
            file_bytes = uploaded.getvalue()
            if st.button("Extract Text & Save PDF", type="primary", key="extract_pdf_btn"):
                with st.spinner("Extracting and validating PDF content..."):
                    result = extract_text_from_pdf(file_bytes, uploaded.name)

                if not result.success:
                    if result.status == "scanned":
                        st.warning(result.message, icon="📷")
                    elif result.status == "encrypted":
                        st.warning(result.message, icon="🔒")
                    else:
                        st.error(result.message, icon="⚠️")
                else:
                    doc_id = doc_repo.save_document(
                        student_id=student_id,
                        user_id=owner_user_id,
                        filename=result.filename,
                        file_hash=result.file_hash,
                        file_size_bytes=result.file_size_bytes,
                        page_count=result.page_count,
                        extracted_text=result.extracted_text,
                        subject=subject,
                        status="extracted",
                    )
                    st.session_state["selected_pdf_id"] = doc_id
                    st.success(result.message)

    st.markdown("---")
    docs = doc_repo.list_documents(student_id)
    if not docs:
        st.info("No PDFs uploaded yet. Upload your first lecture note or chapter above!")
        return

    doc_ids = [d["id"] for d in docs]
    if st.session_state.get("selected_pdf_id") not in doc_ids:
        st.session_state["selected_pdf_id"] = doc_ids[0]

    sel_col, act_col, del_col = st.columns([2.5, 1.4, 0.9])
    doc_labels = {
        d["id"]: f"{d['filename']} — {d['subject']} ({d['page_count']}p, {d['status']})"
        for d in docs
    }
    with sel_col:
        selected_id = st.selectbox(
            "Saved Document Library",
            options=doc_ids,
            index=doc_ids.index(st.session_state["selected_pdf_id"]),
            format_func=lambda did: doc_labels[did],
            key="pdf_library_picker",
        )
        st.session_state["selected_pdf_id"] = selected_id

    full_doc = doc_repo.get_document(selected_id, student_id=student_id)
    if not full_doc:
        return

    with act_col:
        st.markdown("<div style='height:1.68rem;'></div>", unsafe_allow_html=True)
        btn_label = "✨ Regenerate Summary" if full_doc.get("short_summary") else "✨ Generate AI Summary & Notes"
        generate_clicked = st.button(btn_label, type="primary", use_container_width=True, key="gen_summary_btn")

    with del_col:
        st.markdown("<div style='height:1.68rem;'></div>", unsafe_allow_html=True)
        if st.button("🗑️ Delete", use_container_width=True, key="del_pdf_btn"):
            doc_repo.delete_document(selected_id, student_id=student_id)
            st.session_state.pop("selected_pdf_id", None)
            st.success("Document removed.")
            st.rerun()

    if generate_clicked:
        if not key_ok or not get_gemini_status().get("ok"):
            status_msg = get_gemini_status().get("message", "Please verify `GEMINI_API_KEY` in `.env` before generating summaries.")
            st.error(f"Cannot generate summary: {status_msg}")
        else:
            with st.spinner("Gemini is reading your PDF and creating summaries & revision notes..."):
                try:
                    summary = GeminiService().summarize_document(
                        document_text=full_doc["extracted_text"],
                        filename=full_doc["filename"],
                        subject=full_doc.get("subject", "General"),
                    )
                    record_gemini_runtime_success()
                    doc_repo.update_summaries(
                        doc_id=selected_id,
                        student_id=student_id,
                        short_summary=summary["short_summary"],
                        detailed_summary=summary["detailed_summary"],
                        important_topics=summary["important_topics"],
                        revision_notes=summary["revision_notes"],
                    )
                    if summary.get("truncated"):
                        st.info("Note: This PDF was longer than the context cap, so the summary covers the opening portion.")
                    st.success("Summary, important topics, and revision notes saved!")
                    full_doc = doc_repo.get_document(selected_id, student_id=student_id)
                except StudyMateAPIError as exc:
                    record_gemini_runtime_error(exc.code, exc.user_message)
                    st.error(exc.user_message)
                except Exception as exc:
                    st.error(f"Could not generate summary: {exc}")

    if full_doc:
        _render_document_analysis(full_doc)
