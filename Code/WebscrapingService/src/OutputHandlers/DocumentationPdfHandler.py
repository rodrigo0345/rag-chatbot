"""
Documentation PDF Output Handler
Renders documentation in a cleaner format (no Question/Answer sections).
"""

from datetime import datetime
from typing import List

import html2text

from .OutputHandler import OutputHandler
from ..Types.FormatedIssue import FormattedIssue

from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (Flowable, Paragraph, SimpleDocTemplate, Spacer, PageBreak)
from reportlab.lib.pagesizes import A4
from reportlab.lib.colors import HexColor


class HorizontalRule(Flowable):
    def __init__(self, width: float = 100.0, thickness=1, color="black"):
        Flowable.__init__(self)
        self.width = width
        self.thickness = thickness
        self.color = color

    def draw(self):
        self.canv.setStrokeColor(self.color)
        self.canv.setLineWidth(self.thickness)
        self.canv.line(0, 0, self.width, 0)


class DocumentationPdfHandler(OutputHandler):
    """PDF handler optimized for documentation (wiki pages, guides, etc.)."""

    def _escape_xml_chars(self, text: str) -> str:
        """Escape XML special characters."""
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        return text

    def _create_paragraph_safe(self, text: str, style, context: str = ""):
        """Create a Paragraph, retrying with XML escaping if parsing fails."""
        try:
            return Paragraph(text, style)
        except ValueError as e:
            if 'paraparser' in str(e) or 'unclosed tags' in str(e) or 'syntax error' in str(e):
                self._logger.warning(f"XML parsing error in {context}, retrying with escaping")
                escaped_text = self._escape_xml_chars(text)
                try:
                    return Paragraph(escaped_text, style)
                except Exception as retry_error:
                    self._logger.error(f"Failed to create paragraph even after escaping {context}: {retry_error}")
                    return Paragraph(f"[Content rendering error: {context}]", style)
            else:
                raise

    def generate_report(self, issues_to_process: List[FormattedIssue], output_prefix: str):

        if not self._engine:
            raise RuntimeError("HTML2Text engine is not defined")

        text_maker: html2text.HTML2Text = self._engine
        if not issues_to_process:
            raise RuntimeError("No issues to process")

        timestamp = datetime.now().strftime("%Y%m%d")  # Simpler timestamp for docs
        filename = f"{self._tmp_dir}/{output_prefix}{timestamp}.pdf"

        doc = SimpleDocTemplate(
            filename,
            pagesize=A4,
            leftMargin=0.75 * inch,
            rightMargin=0.75 * inch,
            topMargin=1 * inch,
            bottomMargin=1 * inch
        )

        # Custom styles for documentation
        styles = getSampleStyleSheet()
        
        # Title style (centered, large)
        doc_title_style = ParagraphStyle(
            'DocTitle',
            parent=styles['Heading1'],
            fontSize=20,
            textColor=HexColor('#2c3e50'),
            spaceAfter=12,
            alignment=TA_CENTER
        )
        
        # Section heading
        section_style = ParagraphStyle(
            'Section',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=HexColor('#34495e'),
            spaceAfter=6,
            spaceBefore=12
        )
        
        # Metadata style
        metadata_style = ParagraphStyle(
            'Metadata',
            parent=styles['Normal'],
            fontSize=9,
            textColor=HexColor('#7f8c8d'),
            spaceAfter=3
        )
        
        # Body text
        body_style = styles['BodyText']
        body_style.fontSize = 11
        body_style.leading = 14

        story = []
        
        # Main title page (only for first document)
        if issues_to_process:
            story.append(Paragraph(f"Redmine Documentation", doc_title_style))
            story.append(Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d')}", metadata_style))
            story.append(Spacer(1, 0.5 * inch))
            story.append(HorizontalRule(width=500, thickness=2, color=HexColor('#3498db')))
            story.append(Spacer(1, 0.5 * inch))

        for idx, doc_issue in enumerate(issues_to_process):  # Renamed to avoid shadowing 'doc'
            # Process text with html2text
            plain_overview = text_maker.handle(doc_issue.question)
            plain_content = text_maker.handle(doc_issue.answer)
            
            clean_overview = plain_overview.replace('\n', '<br/>')
            clean_content = plain_content.replace('\n', '<br/>')

            # Document title
            story.append(self._create_paragraph_safe(
                doc_issue.title.replace('Redmine Documentation: ', ''), 
                doc_title_style, 
                "title"
            ))
            story.append(Spacer(1, 0.1 * inch))

            # Metadata box
            story.append(self._create_paragraph_safe(
                f"<b>Source:</b> <link href='{doc_issue.url}'>{doc_issue.url}</link>", 
                metadata_style, 
                "URL"
            ))
            story.append(self._create_paragraph_safe(
                f"<b>Last Updated:</b> {doc_issue.date}", 
                metadata_style, 
                "date"
            ))
            story.append(Spacer(1, 0.3 * inch))

            # Overview section (if has meaningful content)
            if len(plain_overview.strip()) > 50:
                story.append(Paragraph("Overview", section_style))
                story.append(self._create_paragraph_safe(clean_overview, body_style, "overview"))
                story.append(Spacer(1, 0.2 * inch))

            # Main content
            story.append(Paragraph("Content", section_style))
            story.append(self._create_paragraph_safe(clean_content, body_style, "content"))

            # Separator between documents
            if idx < len(issues_to_process) - 1:
                story.append(Spacer(1, 0.3 * inch))
                story.append(HorizontalRule(width=500, thickness=1, color=HexColor('#bdc3c7')))
                story.append(PageBreak())  # Start each doc on new page

        # Generate the PDF - FIX: Call build() on 'doc' (SimpleDocTemplate), not the issue!
        doc.build(story)
        self._logger.debug(f"Successfully generated documentation PDF for {len(issues_to_process)} pages.")
