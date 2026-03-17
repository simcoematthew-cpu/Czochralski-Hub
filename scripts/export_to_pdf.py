#!/usr/bin/env python3
"""
Export to PDF Script for Chihuahuan Agent-Hub Strategic Report

Converts FINAL_STRATEGIC_REPORT.md and embeds charts from exports/
into a single high-quality PDF.

Requirements checked:
- markdown (python-markdown)
- reportlab (PDF generation)
- Optional: matplotlib for chart embedding

Author: OpenClaw
Date: 2026-02-14
"""

import os
import sys
from datetime import datetime
from pathlib import Path

# Check for required libraries
try:
    import markdown
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, PageBreak
    from reportlab.lib.units import inch
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.enums import TA_CENTER, TA_LEFT
    from reportlab.platypus.paragraph import Paragraph
    from reportlab.platypus.tables import Table, TableStyle
    from reportlab.lib import colors
    LIBS_AVAILABLE = True
except ImportError as e:
    print(f"Missing required library: {e}")
    print("Install with: pip install python-markdown reportlab")
    LIBS_AVAILABLE = False
    sys.exit(1)

# Check for optional matplotlib
try:
    from PIL import Image
    CHARTS_AVAILABLE = True
except ImportError:
    print("Note: PIL/Pillow not available - charts will be skipped")
    CHARTS_AVAILABLE = False


class PDFExporter:
    """Export FINAL_STRATEGIC_REPORT.md to professional PDF."""

    def __init__(self, markdown_path, charts_dir, output_path):
        """
        Initialize PDF exporter.

        Args:
            markdown_path: Path to FINAL_STRATEGIC_REPORT.md
            charts_dir: Path to exports/ directory with charts
            output_path: Path for output PDF
        """
        self.markdown_path = Path(markdown_path)
        self.charts_dir = Path(charts_dir)
        self.output_path = Path(output_path)
        self.author = "OpenClaw"

        # Read markdown content
        with open(self.markdown_path, 'r', encoding='utf-8') as f:
            self.markdown_content = f.read()

        # Create output directory
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

    def convert_markdown_to_pdf(self):
        """Convert markdown content to PDF with embedded charts."""
        print(f"Converting {self.markdown_path.name} to PDF...")

        # Create PDF document
        doc = SimpleDocTemplate(
            str(self.output_path),
            pagesize=letter,
            rightMargin=0.5*inch,
            leftMargin=0.5*inch,
            topMargin=0.5*inch,
            bottomMargin=0.5*inch
        )

        # Get styles
        styles = getSampleStyleSheet()
        title_style = styles['Title']
        heading1_style = styles['Heading1']
        heading2_style = styles['Heading2']
        heading3_style = styles['Heading3']
        normal_style = styles['Normal']

        # Create title style
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Title'],
            fontSize=24,
            spaceAfter=30,
            alignment=TA_CENTER,
            textColor=colors.HexColor('#1a237e'),
        )

        # Create subtitle style
        subtitle_style = ParagraphStyle(
            'Subtitle',
            parent=styles['Heading2'],
            fontSize=14,
            spaceAfter=20,
            alignment=TA_CENTER,
            textColor=colors.HexColor('#6c757d'),
        )

        # Create custom normal style
        body_style = ParagraphStyle(
            'BodyText',
            parent=styles['Normal'],
            fontSize=11,
            spaceAfter=12,
            leading=14,
            alignment=TA_LEFT,
        )

        # Build PDF elements
        elements = []

        # Title page
        elements.append(Paragraph("Chihuahuan Agent-Hub", title_style))
        elements.append(Paragraph("Strategic Value Report", heading1_style))
        elements.append(Spacer(1, 0.3*inch))
        elements.append(Paragraph(
            f"Generated: {datetime.now().strftime('%B %d, %Y')}",
            subtitle_style
        ))
        elements.append(Paragraph(
            f"Author: {self.author}",
            subtitle_style
        ))
        elements.append(PageBreak())

        # Process markdown content
        self._process_markdown_content(elements, styles, body_style, heading1_style, heading2_style, heading3_style)

        # Add charts section
        if CHARTS_AVAILABLE:
            elements.append(PageBreak())
            elements.append(Paragraph("Visualizations", heading1_style))
            elements.append(Spacer(1, 0.2*inch))
            self._add_charts(elements)

        # Build PDF
        doc.build(elements)
        print(f"✓ PDF saved to: {self.output_path}")

    def _process_markdown_content(self, elements, styles, body_style, h1_style, h2_style, h3_style):
        """Process markdown content and convert to PDF elements."""
        lines = self.markdown_content.split('\n')
        current_paragraph = []
        in_code_block = False
        in_table = False

        for line in lines:
            stripped = line.strip()

            # Code block detection
            if stripped.startswith('```'):
                in_code_block = not in_code_block
                if not in_code_block and current_paragraph:
                    text = ' '.join(current_paragraph)
                    elements.append(Paragraph(text, body_style))
                    current_paragraph = []
                continue

            if in_code_block:
                continue

            # Table detection
            if stripped.startswith('|'):
                if current_paragraph:
                    text = ' '.join(current_paragraph)
                    elements.append(Paragraph(text, body_style))
                    current_paragraph = []
                in_table = True
                current_paragraph.append(line)
                continue

            if in_table and not stripped.startswith('|'):
                table_text = '\n'.join(current_paragraph)
                table = self._create_table_from_markdown(table_text)
                if table:
                    elements.append(table)
                    elements.append(Spacer(1, 0.2*inch))
                current_paragraph = []
                in_table = False
                continue

            if in_table:
                current_paragraph.append(line)
                continue

            # Empty line
            if not stripped:
                if current_paragraph:
                    text = ' '.join(current_paragraph)
                    elements.append(Paragraph(text, body_style))
                    current_paragraph = []
                continue

            # Heading detection
            if stripped.startswith('#'):
                if current_paragraph:
                    text = ' '.join(current_paragraph)
                    elements.append(Paragraph(text, body_style))
                    current_paragraph = []

                level = len(stripped) - len(stripped.lstrip('#'))
                heading_text = stripped.lstrip('#').strip()

                if level == 1:
                    elements.append(Paragraph(heading_text, h1_style))
                    elements.append(Spacer(1, 0.1*inch))
                elif level == 2:
                    elements.append(Paragraph(heading_text, h2_style))
                elif level == 3:
                    elements.append(Paragraph(heading_text, h3_style))
                continue

            # Regular text
            if stripped:
                # Clean markdown formatting
                clean_text = self._clean_markdown_text(stripped)
                current_paragraph.append(clean_text)

        # Add remaining paragraph
        if current_paragraph:
            text = ' '.join(current_paragraph)
            elements.append(Paragraph(text, body_style))

    def _clean_markdown_text(self, text):
        """Clean markdown formatting for PDF."""
        # Remove bold/italic markers
        text = text.replace('**', '').replace('__', '')
        text = text.replace('*', '').replace('_', '')

        # Remove code markers
        text = text.replace('`', '')

        return text

    def _create_table_from_markdown(self, table_text):
        """Create reportlab Table from markdown table."""
        lines = table_text.strip().split('\n')
        if len(lines) < 2:
            return None

        # Parse header and data rows
        rows = []
        for line in lines:
            if line.strip().startswith('|'):
                cells = [cell.strip() for cell in line.strip('|').split('|')]
                cells = [c for c in cells if c or c == '']
                if cells:
                    rows.append(cells)

        if len(rows) < 2:
            return None

        # Calculate column widths
        num_cols = len(rows[0])
        col_width = (letter[0] - 1.0*inch) / num_cols

        # Create table
        table = Table(rows, colWidths=[col_width] * num_cols)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f8f9fa')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.black),
            ('ALIGN', (0, 0), (-1, 0), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica'),
            ('FONTSIZE', (0, 0), (-1, 0), 10),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 6),
            ('TOPPADDING', (0, 0), (-1, 0), 6),
            ('GRID', (0, 0), (-1, -1), 1, colors.HexColor('#dee2e6')),
        ]))

        return table

    def _add_charts(self, elements):
        """Add charts from exports/ directory."""
        chart_files = [
            ('payback_velocity.png', 'Payback Velocity'),
            ('asymptotic_decoupling.png', 'Asymptotic Decoupling'),
            ('swarm_scaling_laws.png', 'Swarm Scaling Laws'),
            ('free_energy_margin_heatmap.png', 'Free Energy Margin Heatmap'),
        ]

        for chart_file, chart_title in chart_files:
            chart_path = self.charts_dir / chart_file

            if chart_path.exists():
                print(f"  Adding chart: {chart_file}")

                try:
                    img = Image(str(chart_path), width=6*inch, height=4*inch)
                    elements.append(Paragraph(chart_title, styles['Heading2']))
                    elements.append(Spacer(1, 0.1*inch))
                    elements.append(img)
                    elements.append(Spacer(1, 0.3*inch))
                except Exception as e:
                    print(f"    Warning: Could not embed {chart_file}: {e}")
            else:
                print(f"  Note: {chart_file} not found (skipping)")

        # Add note if charts missing
        if not any((self.charts_dir / cf).exists() for cf, _ in chart_files):
            note_style = ParagraphStyle(
                'Note',
                parent=styles['Normal'],
                fontSize=10,
                textColor=colors.red,
                spaceBefore=20,
            )
            elements.append(Paragraph(
                "Note: Charts require matplotlib to generate visualizations. "
                "Install with: pip install numpy matplotlib",
                note_style
            ))


def main():
    """Main entry point."""
    # Paths
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    markdown_path = project_root / 'FINAL_STRATEGIC_REPORT.md'
    charts_dir = project_root / 'exports'
    output_path = Path('/home/msimc/Documents/Chihuahuan_Agent_Hub_Final_Report.pdf')

    # Check if markdown exists
    if not markdown_path.exists():
        print(f"Error: FINAL_STRATEGIC_REPORT.md not found at {markdown_path}")
        sys.exit(1)

    # Create exporter and convert
    print("=" * 60)
    print("CHIHUAHUAN AGENT-HUB: PDF Export Script")
    print("=" * 60)
    print()

    try:
        exporter = PDFExporter(markdown_path, charts_dir, output_path)
        exporter.convert_markdown_to_pdf()

        print()
        print("=" * 60)
        print("EXPORT COMPLETE")
        print("=" * 60)
        print()
        print(f"Output PDF: {output_path}")
        print(f"File size: {output_path.stat().st_size / 1024:.1f} KB")
        print()
        print("Done! ✅")

    except Exception as e:
        print(f"Error during export: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
