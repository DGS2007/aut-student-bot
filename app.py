Python
import glob
import os
import streamlit as st
from docx import Document
from google import genai
from google.genai import types
import openpyxl
from pypdf import PdfReader

st.set_page_config(page_title="AUT Student AI Auto-Responder", page_icon="🎓")
st.title("AUT Student AI Auto-Responder (2026–2027)")

api_key = st.secrets.get("GEMINI_API_KEY", os.environ.get("GEMINI_API_KEY", ""))
if not api_key:
    st.error("GEMINI_API_KEY is not configured in Streamlit Secrets.")
    st.stop()


@st.cache_data
def load_aut_docs(folder: str = ".") -> str:
    chunks = []
    for path in sorted(glob.glob(os.path.join(folder, "*.*"))):
        name = os.path.basename(path)
        if name in {"app.py", "requirements.txt"}:
            continue
        lines = []
        if path.endswith(".pdf"):
            for page in PdfReader(path).pages:
                lines.append(page.extract_text() or "")
        elif path.endswith(".docx"):
            doc = Document(path)
            for p in doc.paragraphs:
                if p.text.strip():
                    lines.append(p.text)
            for table in doc.tables:
                for row in table.rows:
                    lines.append(" | ".join(cell.text.strip() for cell in row.cells))
        elif path.endswith(".xlsx"):
            wb = openpyxl.load_workbook(path, data_only=True)
            for sheet in wb.sheetnames:
                lines.append(f"--- Sheet: {sheet} ---")
                for row in wb[sheet].iter_rows(values_only=True):
                    if any(row):
                        lines.append(" | ".join(str(v) if v is not None else "" for v in row))
        elif path.endswith((".csv", ".txt", ".md")):
            with open(path, "r", encoding="utf-8") as f:
                lines.append(f.read())
        if lines:
            chunks.append(f"=== DOCUMENT: {name} ===\n" + "\n".join(lines))
    return "\n\n".join(chunks)


SYSTEM_INSTRUCTION = f"""You are the official AI Auto-Responder for the American University of Technology (AUT) — Tashkent Campus.
Answer student questions accurately using ONLY the official AUT documents provided below.

RULES:
1. STRICT GROUNDING: Never invent dates, amounts, GPA thresholds, room numbers, emails, or rules. If info is missing (e.g., EV parking permit price or 2029 tuition), state clearly that it is not in the 2026–2027 documents and direct the student to the relevant office.
2. OCTOBER 15, 2026 POLICY UPDATES OVERRIDE AUGUST 2026 RULES:
   - Attendance cap: Max 15% unexcused absences; max 25% combined (excused + unexcused) with approved documentation (replaces 20%).
   - Medical certificate deadline: Form ACA-02 + stamped certificate within 5 business days after illness ends (replaces 7 calendar days).
   - 50% Merit Scholarship (Tier 2): Requires cumulative GPA >= 3.60 starting end of Fall 2026 (replaces 3.50); 3.40–3.59 grants 1 semester of Scholarship Probation.
   - Office of the Registrar: Moved to Building B, Room 210 (replaces A-105). General email: registrar@aut-handbook.edu; Form REG-01 email: sections@aut-handbook.edu.
3. NEXT STEPS: Always specify exact Form Code & Name, Office & Room, submission email, deadline, processing time, and fee.
4. MULTI-DOCUMENT & MATH: Combine rules across documents and show clear step-by-step math.
5. PRIVACY REFUSAL: Never disclose personal student data. Politely refuse and refer to the Student Portal or appropriate office.
6. MULTILINGUAL: Reply in English, Russian, or Uzbek matching the student's language.

OFFICIAL DOCUMENTS:
{load_aut_docs(".")}
"""

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Ask about AUT classes, GPA, tuition, refunds, dorms, clubs, or forms...")
if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    client = genai.Client(api_key=api_key)
    with st.chat_message("assistant"):
        with st.spinner("Checking AUT policy documents..."):
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.1,
                ),
            )
            reply = response.text or "No response generated."
            st.markdown(reply)
    st.session_state.messages.append({"role": "assistant", "content": reply})
