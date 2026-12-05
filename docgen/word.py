"""Word output: the assembled agreement (.docx), and a field-merge template for Power Automate.

Power Automate's "Populate a Microsoft Word template" action fills plain-text content controls but cannot include or
drop clauses. So conditional assembly stays in the document automation engine (the Contract Express role), and the
Word template is used for simple merges such as a cover letter.
"""
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor


def _base_doc() -> Document:
    d = Document()
    st = d.styles["Normal"]
    st.font.name, st.font.size = "Calibri", Pt(11)
    return d


def agreement_docx(doc: dict, path: Path) -> Path:
    env = doc["env"]
    d = _base_doc()
    h = d.add_heading(doc["title"], level=0)
    h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for i, c in enumerate(doc["clauses"], 1):
        d.add_heading(f"{i}. {c['title']}", level=2)
        d.add_paragraph(c["text"])
    d.add_heading("Signatures", level=2)
    t = d.add_table(rows=4, cols=2)
    t.style = "Table Grid"
    cells = [("For " + str(env["client_name"]), "For " + str(env["party_name"])), ("Signature:", "Signature:"),
             ("Name:", f"Name: {env['signatory_name']}"), ("Title:", f"Title: {env.get('signatory_title') or ''}")]
    for r, (a, b) in enumerate(cells):
        t.cell(r, 0).text, t.cell(r, 1).text = a, b
    sec = d.sections[0]
    fp = sec.footer.paragraphs[0]
    fp.text = f"{doc['template']} template v{doc['version']} | answers {doc['answers_hash']} | generated {date.today():%d %b %Y} | sample wording, not legal advice"
    for run in fp.runs:
        run.font.size, run.font.color.rgb = Pt(8), RGBColor(0x66, 0x66, 0x66)
    d.core_properties.title = f"{doc['title']} - {env['party_name']}"
    d.core_properties.comments = f"template={doc['template']};version={doc['version']};answers={doc['answers_hash']}"
    d.save(path)
    return path


def _content_control(paragraph, tag: str, placeholder: str):
    """Append a plain-text content control (w:sdt) - the element Power Automate maps to a dynamic field."""
    sdt = OxmlElement("w:sdt")
    pr = OxmlElement("w:sdtPr")
    for el, val in (("w:alias", tag), ("w:tag", tag)):
        e = OxmlElement(el)
        e.set(qn("w:val"), val)
        pr.append(e)
    pr.append(OxmlElement("w:text"))
    ph = OxmlElement("w:showingPlcHdr")
    pr.append(ph)
    content = OxmlElement("w:sdtContent")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = placeholder
    t.set(qn("xml:space"), "preserve")
    r.append(t)
    content.append(r)
    sdt.append(pr)
    sdt.append(content)
    paragraph._p.append(sdt)


def cover_letter_template(path: Path) -> Path:
    d = _base_doc()
    d.add_heading("Cover letter - NDA for signature", level=1)
    parts = [("To: ", "SignatoryName"), (", ", "SignatoryTitle"), ("\n", None), ("", "CounterpartyName"), ("", None)]
    p = d.add_paragraph()
    for text, tag in parts:
        if text:
            p.add_run(text)
        if tag:
            _content_control(p, tag, f"[{tag}]")
    p = d.add_paragraph("Please find attached the non-disclosure agreement between ")
    _content_control(p, "ClientName", "[ClientName]")
    p.add_run(" and ")
    _content_control(p, "CounterpartyName", "[CounterpartyName]")
    p.add_run(", effective ")
    _content_control(p, "EffectiveDate", "[EffectiveDate]")
    p.add_run(". Our matter reference is ")
    _content_control(p, "MatterNumber", "[MatterNumber]")
    p.add_run(".")
    d.add_paragraph("If you have any questions, reply to this email and the matter team will respond within one business day.")
    d.save(path)
    return path


def content_control_tags(path: Path) -> list[str]:
    d = Document(path)
    return sorted({e.get(qn("w:val")) for e in d.element.body.iter(qn("w:tag"))})
