import json
import os
import config
from core import models


PROMPTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "prompts")


def _load_prompt(filename):
    path = os.path.join(PROMPTS_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def generate_document_content(topic, target_audience, num_pages):
    """Generate structured document content via Claude CLI or API."""
    doc_prompt = _load_prompt("document_prompt.md")
    humanizer = _load_prompt("humanizer.md")

    num_chapters = max(3, num_pages // 4)
    total_words = num_pages * 350

    system_prompt = f"""{doc_prompt}

---

## WRITING STYLE RULES (apply these to all document content)

{humanizer}"""

    num_sections = max(6, num_chapters * 2)
    user_message = f"""Create a practical lead magnet guide.

**Topic:** {topic}
**Audience:** {target_audience}
**Sections:** {num_sections} focused sections
**Section length:** 150-250 words per section body — dense and practical, no padding

Every section must include at least one PROMPT: example the reader can copy immediately.
Return ONLY valid JSON in the exact format specified."""

    from core.generator import _generate_with_agent_sdk, _generate_with_api, _parse_response

    response_text = None
    use_method = models.get_setting("generation_method", "agent_sdk")

    if use_method in ("agent_sdk", "auto"):
        try:
            response_text = _generate_with_agent_sdk(system_prompt, user_message)
        except Exception as e:
            print(f"Agent SDK failed ({e}), falling back to API...")

    if not response_text and use_method in ("api", "auto", "agent_sdk"):
        try:
            response_text = _generate_with_api(system_prompt, user_message)
        except Exception as e:
            raise ValueError(f"Document generation failed: {e}")

    if not response_text:
        raise ValueError("Could not generate document content.")

    try:
        return _parse_response(response_text)
    except Exception as e:
        raise ValueError(f"Document content was generated but JSON parsing failed: {e}. Raw response (first 500 chars): {response_text[:500]}")


def create_pdf(content_dict, output_path):
    """Convert structured content dict into a clean, tight, professional PDF."""
    from fpdf import FPDF
    import math

    WATERMARK_TEXT = "A2B"
    BLACK = (0, 0, 0)
    DARK_GRAY = (40, 40, 40)
    MID_GRAY = (110, 110, 110)
    LIGHT_GRAY = (190, 190, 190)
    PROMPT_BG = (245, 245, 245)

    class DocumentPDF(FPDF):
        def __init__(self, doc_title, author):
            super().__init__()
            self._doc_title = doc_title
            self._doc_author = author
            self._is_cover = True

        def _draw_watermark(self):
            self.set_font("Times", "B", 80)
            self.set_text_color(235, 235, 235)
            cx = self.w / 2
            cy = self.h / 2
            with self.local_context():
                self.set_xy(cx - 35, cy - 12)
                self.rotate(45, cx, cy)
                self.cell(70, 24, WATERMARK_TEXT, align="C")

        def header(self):
            if self._is_cover:
                return
            self._draw_watermark()
            self.set_y(10)
            self.set_font("Times", "I", 8)
            self.set_text_color(*MID_GRAY)
            usable_w = self.w - self.l_margin - self.r_margin
            self.cell(usable_w - 15, 6, self._doc_title, align="L")
            self.cell(15, 6, self._doc_author, align="R")
            self.ln(2)
            self.set_draw_color(*LIGHT_GRAY)
            self.set_line_width(0.3)
            self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
            self.ln(4)

        def footer(self):
            if self._is_cover:
                return
            self.set_y(-12)
            self.set_draw_color(*LIGHT_GRAY)
            self.set_line_width(0.3)
            self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
            self.ln(1)
            self.set_font("Times", "", 8)
            self.set_text_color(*MID_GRAY)
            self.cell(0, 6, f"Page {self.page_no() - 1}", align="C")

    title = content_dict.get("title", "Document")
    subtitle = content_dict.get("subtitle", "")
    # Support both old (chapters) and new (sections) format
    sections = content_dict.get("sections") or []
    if not sections:
        for ch in content_dict.get("chapters", []):
            for sec in ch.get("sections", []):
                sections.append(sec)
    author = content_dict.get("author", "Rahul")

    pdf = DocumentPDF(title, author)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_margins(18, 18, 18)

    # ── Cover Page ──────────────────────────────────────────
    pdf.add_page()
    pdf._is_cover = True

    pdf.set_fill_color(*BLACK)
    pdf.rect(0, 0, pdf.w, 5, style="F")

    pdf.ln(44)
    pdf.set_font("Times", "B", 26)
    pdf.set_text_color(*BLACK)
    pdf.multi_cell(0, 12, title, align="C")
    pdf.ln(4)

    if subtitle:
        pdf.set_font("Times", "I", 13)
        pdf.set_text_color(*DARK_GRAY)
        pdf.multi_cell(0, 7, subtitle, align="C")

    pdf.ln(12)
    pdf.set_draw_color(*BLACK)
    pdf.set_line_width(0.5)
    pdf.line(pdf.w / 2 - 25, pdf.get_y(), pdf.w / 2 + 25, pdf.get_y())
    pdf.ln(10)
    pdf.set_font("Times", "", 12)
    pdf.set_text_color(*DARK_GRAY)
    pdf.cell(0, 7, f"By {author}", align="C")

    pdf.set_fill_color(*BLACK)
    pdf.rect(0, pdf.h - 5, pdf.w, 5, style="F")
    pdf._is_cover = False

    # ── Content Sections (no TOC, no intro page) ─────────────
    pdf.add_page()

    for i, sec in enumerate(sections):
        heading = sec.get("heading", "")
        body = sec.get("body", "")
        takeaway = sec.get("key_takeaway", "")

        # Section heading
        pdf.set_font("Times", "B", 13)
        pdf.set_text_color(*BLACK)
        pdf.multi_cell(0, 7, heading)
        # Short underline under heading
        pdf.set_draw_color(*BLACK)
        pdf.set_line_width(0.4)
        pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 35, pdf.get_y())
        pdf.set_line_width(0.2)
        pdf.ln(4)

        # Body — detect PROMPT blocks and render them distinctly
        pdf.set_font("Times", "", 11)
        pdf.set_text_color(*DARK_GRAY)
        content_w = pdf.w - pdf.l_margin - pdf.r_margin

        paragraphs = [p.strip() for p in body.split("\n") if p.strip()]
        j = 0
        while j < len(paragraphs):
            para = paragraphs[j]

            if para.upper().startswith("PROMPT:"):
                # Render as a shaded prompt box
                prompt_text = para[7:].strip()
                # Collect continuation lines that are part of this prompt
                while j + 1 < len(paragraphs) and not paragraphs[j+1].upper().startswith("PROMPT:") and paragraphs[j+1][0:2] not in ("1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9.") and not paragraphs[j+1][0].isupper():
                    j += 1
                    prompt_text += " " + paragraphs[j]

                chars_per_line = content_w / 2.1
                lines_est = max(2, math.ceil(len(prompt_text) / chars_per_line))
                box_h = 6 + lines_est * 6 + 6

                if pdf.get_y() + box_h > pdf.h - pdf.b_margin:
                    pdf.add_page()

                y0 = pdf.get_y()
                pdf.set_fill_color(*PROMPT_BG)
                pdf.set_draw_color(*LIGHT_GRAY)
                pdf.set_line_width(0.3)
                pdf.rect(pdf.l_margin, y0, content_w, box_h, style="DF")

                pdf.set_xy(pdf.l_margin + 4, y0 + 3)
                pdf.set_font("Times", "B", 9)
                pdf.set_text_color(*MID_GRAY)
                pdf.cell(0, 5, "PROMPT", ln=True)

                pdf.set_x(pdf.l_margin + 4)
                pdf.set_font("Times", "", 10)
                pdf.set_text_color(*BLACK)
                pdf.multi_cell(content_w - 8, 6, prompt_text)
                pdf.set_y(y0 + box_h + 3)
                pdf.set_font("Times", "", 11)
                pdf.set_text_color(*DARK_GRAY)

            elif para[:2] in ("1.", "2.", "3.", "4.", "5.", "6.", "7.", "8.", "9."):
                pdf.set_font("Times", "B", 11)
                pdf.set_text_color(*BLACK)
                pdf.multi_cell(0, 6, para)
                pdf.set_font("Times", "", 11)
                pdf.set_text_color(*DARK_GRAY)
                pdf.ln(1)

            else:
                pdf.multi_cell(0, 6, para)
                pdf.ln(2)

            j += 1

        # Key takeaway box
        if takeaway:
            chars_per_line = content_w / 2.3
            lines_est = max(1, math.ceil(len(takeaway) / chars_per_line))
            box_h = 6 + lines_est * 6 + 6

            if pdf.get_y() + box_h > pdf.h - pdf.b_margin:
                pdf.add_page()

            y0 = pdf.get_y()
            pdf.set_draw_color(*BLACK)
            pdf.set_line_width(0.5)
            pdf.rect(pdf.l_margin, y0, content_w, box_h)

            pdf.set_xy(pdf.l_margin + 4, y0 + 3)
            pdf.set_font("Times", "B", 9)
            pdf.set_text_color(*BLACK)
            pdf.cell(0, 5, "KEY TAKEAWAY", ln=True)

            pdf.set_x(pdf.l_margin + 4)
            pdf.set_font("Times", "I", 10)
            pdf.set_text_color(*DARK_GRAY)
            pdf.multi_cell(content_w - 8, 6, takeaway)
            pdf.set_y(y0 + box_h + 4)

        # Divider between sections (not after last one)
        if i < len(sections) - 1:
            pdf.ln(4)
            pdf.set_draw_color(*LIGHT_GRAY)
            pdf.set_line_width(0.3)
            pdf.line(pdf.l_margin, pdf.get_y(), pdf.w - pdf.r_margin, pdf.get_y())
            pdf.ln(5)

    pdf.output(output_path)
    return os.path.getsize(output_path)


def generate_document(doc_id, topic, target_audience, num_pages):
    """Full pipeline: generate content, create PDF, update database."""
    try:
        # Step 1: Generate content
        content = generate_document_content(topic, target_audience, num_pages)

        # Step 2: Update title from generated content
        if content.get("title"):
            models.update_document_title(doc_id, content["title"])

        # Step 3: Save content JSON
        models.update_document_content(doc_id, json.dumps(content))

        # Step 4: Create PDF
        os.makedirs(config.DOCUMENTS_DIR, exist_ok=True)
        filename = f"document_{doc_id}.pdf"
        output_path = os.path.join(config.DOCUMENTS_DIR, filename)
        file_size = create_pdf(content, output_path)

        # Step 5: Update DB with success
        models.update_document_status(doc_id, "completed", file_path=filename, file_size=file_size)

        return {"success": True, "title": content.get("title", "")}

    except Exception as e:
        models.update_document_status(doc_id, "failed", error_message=str(e))
        raise
