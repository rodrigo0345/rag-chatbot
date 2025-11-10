from datetime import datetime
from typing import List

import html2text

from .OutputHandler import OutputHandler
from ..Types.FormatedIssue import FormattedIssue

from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (Flowable, Paragraph, SimpleDocTemplate, Spacer)
from reportlab.lib.pagesizes import A4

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

class PdfOutputHandler(OutputHandler):

    def _escape_xml_chars(self, text: str) -> str:
        """
        Escape XML special characters that break ReportLab's parser.
        Only called when we detect an XML parsing error.
        """
        text = text.replace('&', '&amp;')
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        return text

    def _create_paragraph_safe(self, text: str, style, context: str = ""):
        """
        Create a Paragraph, retrying with XML escaping if parsing fails.
        
        Args:
            text: The text content for the paragraph
            style: The ReportLab style to use
            context: Description of what this paragraph contains (for logging)
        """
        try:
            return Paragraph(text, style)
        except ValueError as e:
            # Check if it's an XML parsing error
            if 'paraparser' in str(e) or 'unclosed tags' in str(e) or 'syntax error' in str(e):
                self._logger.warning(f"XML parsing error in {context}, retrying with escaping: {str(e)[:100]}")
                # Retry with escaped text
                escaped_text = self._escape_xml_chars(text)
                try:
                    return Paragraph(escaped_text, style)
                except Exception as retry_error:
                    self._logger.error(f"Failed to create paragraph even after escaping {context}: {retry_error}")
                    # Last resort: return a paragraph with error message
                    return Paragraph(f"[Content rendering error: {context}]", style)
            else:
                # Not an XML error, re-raise
                raise

    def generate_report(self, issues_to_process: List[FormattedIssue], output_prefix: str):
        
        if not self._engine:
            raise RuntimeError("HTML2Text engine is not defined")

        text_maker: html2text.HTML2Text = self._engine
        if not issues_to_process:
            raise RuntimeError("No issues to process")

        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"{self._tmp_dir}/{output_prefix}{timestamp}.pdf"

        doc = SimpleDocTemplate(
            filename,
            pagesize=A4,
            leftMargin= 0.75 * inch,
            rightMargin= 0.75 * inch,
            topMargin= 1 * inch,
            bottomMargin= 1 * inch)

        styles = getSampleStyleSheet()
        title_style = styles['h1']
        title_style.alignment = TA_CENTER
        heading1_style = styles['h2']
        heading2_style = styles['h3']
        body_style = styles['BodyText']
        code_style = styles['Code']

        story: list = [Paragraph(f"Issue Report - {timestamp}", title_style), Spacer(1, 0.25 * inch)]

        for issue in issues_to_process:
            # Process text with html2text, then convert newlines to <br/>
            plain_question = text_maker.handle(issue.question)
            plain_answer = text_maker.handle(issue.answer)
            
            clean_question = plain_question.replace('\n', '<br/>')
            clean_answer = plain_answer.replace('\n', '<br/>')

            # Use safe paragraph creation that handles XML errors
            story.append(self._create_paragraph_safe(f"Title: {issue.title}", heading1_style, "title"))
            story.append(Spacer(1, 0.1 * inch))

            story.append(self._create_paragraph_safe(f"<b>URL:</b> {issue.url}", code_style, "URL"))
            story.append(self._create_paragraph_safe(f"<b>Date:</b> {issue.date}", body_style, "date"))
            story.append(self._create_paragraph_safe(
                f"<b>Type:</b> {getattr(issue.type, 'name', str(issue.type))}", 
                body_style, 
                "type"
            ))
            story.append(Spacer(1, 0.2 * inch))

            # NEW: Render differently based on IssueType
            from ..Types.FormatedIssue import IssueType
            
            if issue.type == IssueType.DOCUMENTATION:
                # Documentation format: Metadata + Content (no "Overview")
                story.append(Paragraph("Metadata:", heading2_style))
                story.append(self._create_paragraph_safe(clean_question, body_style, "metadata"))
                story.append(Spacer(1, 0.2 * inch))
                
                story.append(Paragraph("Content:", heading2_style))
                story.append(self._create_paragraph_safe(clean_answer, body_style, "content"))
            
            else:
                # Q&A format for issues/bugs
                story.append(Paragraph("Question:", heading2_style))
                story.append(self._create_paragraph_safe(clean_question, body_style, "question"))
                story.append(Spacer(1, 0.2 * inch))

                story.append(Paragraph("Answer:", heading2_style))
                story.append(self._create_paragraph_safe(clean_answer, body_style, "answer"))

            story.append(Spacer(1, 0.25 * inch))
            story.append(HorizontalRule())
            story.append(Spacer(1, 0.25 * inch))

        # Generate the PDF
        doc.build(story)
        
        # NEW: Add URL metadata after building (using PyPDF2)
        try:
            if issues_to_process and hasattr(issues_to_process[0], 'url'):
                import PyPDF2
                from pathlib import Path
                
                pdf_path = Path(filename)
                reader = PyPDF2.PdfReader(str(pdf_path))
                writer = PyPDF2.PdfWriter()
                
                # Copy all pages
                for page in reader.pages:
                    writer.add_page(page)
                
                # Get existing metadata and add URL
                metadata = reader.metadata or {}
                metadata_dict = {key: metadata[key] for key in metadata if key}
                metadata_dict['/URL'] = issues_to_process[0].url
                
                # Update metadata
                writer.add_metadata(metadata_dict)
                
                # Write to temp file then replace
                temp_path = pdf_path.with_suffix('.tmp')
                with open(temp_path, 'wb') as f:
                    writer.write(f)
                temp_path.replace(pdf_path)
                
                self._logger.debug(f"Added URL metadata: {issues_to_process[0].url}")
        
        except Exception as e:
            self._logger.warning(f"Failed to add URL metadata to PDF: {e}")
        
        self._logger.debug(f"Successfully generated report for {len(issues_to_process)} issues.")