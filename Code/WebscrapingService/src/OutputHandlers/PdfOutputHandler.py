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

    def generate_report(self, issues_to_process: List[FormattedIssue]):

        if not self._engine:
            raise RuntimeError("HTML2Text engine is not defined")

        text_maker: html2text.HTML2Text = self._engine

        if not issues_to_process:
            raise RuntimeError("No issues to process")

        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"{self._tmp_dir}/issues_report_{timestamp}.pdf"

        self._logger.info(f"Generating PDF with ReportLab: {filename}")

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
            clean_question = text_maker.handle(issue.question).replace('\n', '<br/>')
            clean_answer = text_maker.handle(issue.answer).replace('\n', '<br/>')

            story.append(Paragraph(f"Title: {issue.title}", heading1_style))
            story.append(Spacer(1, 0.1 * inch))

            story.append(Paragraph(f"<b>URL:</b> {issue.url}", code_style))
            story.append(Paragraph(f"<b>Date:</b> {issue.date}", body_style))
            story.append(Paragraph(f"<b>Type:</b> {getattr(issue.type, 'name', str(issue.type))}", body_style))
            story.append(Spacer(1, 0.2 * inch))

            story.append(Paragraph("Question:", heading2_style))
            story.append(Paragraph(clean_question, body_style))
            story.append(Spacer(1, 0.2 * inch))

            story.append(Paragraph("Answer:", heading2_style))
            story.append(Paragraph(clean_answer, body_style))

            story.append(Spacer(1, 0.25 * inch))
            story.append(HorizontalRule())
            story.append(Spacer(1, 0.25 * inch))

        # Generate the PDF
        doc.build(story)
        self._logger.info(f"Successfully generated report for {len(issues_to_process)} issues.")