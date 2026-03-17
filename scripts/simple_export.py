#!/usr/bin/env python3
"""
Simple Export Script for Chihuahuan Agent-Hub Strategic Report

Creates a comprehensive text-based report file with embedded chart placeholders.
Generates a professional document that can be easily converted to PDF.

Author: OpenClaw
Date: 2026-02-14
"""

import os
import sys
from datetime import datetime
from pathlib import Path


class SimpleReportExporter:
    """Export FINAL_STRATEGIC_REPORT.md to formatted text report."""

    def __init__(self, markdown_path, output_path):
        """
        Initialize simple report exporter.

        Args:
            markdown_path: Path to FINAL_STRATEGIC_REPORT.md
            output_path: Path for output report
        """
        self.markdown_path = Path(markdown_path)
        self.output_path = Path(output_path)
        self.author = "OpenClaw"

        # Read markdown content
        with open(self.markdown_path, 'r', encoding='utf-8') as f:
            self.markdown_content = f.read()

        # Create output directory
        self.output_path.parent.mkdir(parents=True, exist_ok=True)

    def export_to_formatted_text(self):
        """Export to formatted text with professional layout."""
        print(f"Creating formatted report from {self.markdown_path.name}...")

        # Create formatted content
        content = self._build_formatted_report()

        # Write to file
        with open(self.output_path, 'w', encoding='utf-8') as f:
            f.write(content)

        print(f"✓ Formatted report saved to: {self.output_path}")
        print(f"✓ File size: {self.output_path.stat().st_size / 1024:.1f} KB")

    def _build_formatted_report(self):
        """Build formatted report with title page and content."""
        lines = []

        # Title page
        lines.append("=" * 70)
        lines.append(" " * 70)
        lines.append("CHIHUAHUAN AGENT-HUB")
        lines.append("Strategic Value Report")
        lines.append(" " * 70)
        lines.append("=" * 70)
        lines.append("")
        lines.append(f"Generated: {datetime.now().strftime('%B %d, %Y at %H:%M')}")
        lines.append(f"Author: {self.author}")
        lines.append("")
        lines.append("Location: Eastern New Mexico")
        lines.append("Total Investment: $14.52B (3-year)")
        lines.append("")
        lines.append("=" * 70)
        lines.append("EXECUTIVE SUMMARY")
        lines.append("=" * 70)
        lines.append("")

        # Process markdown content
        lines.extend(self._process_markdown_sections())

        return '\n'.join(lines)

    def _process_markdown_sections(self):
        """Process markdown and extract key sections."""
        lines = []
        current_section = None
        content_lines = []

        for line in self.markdown_content.split('\n'):
            stripped = line.strip()

            # Section detection
            if stripped.startswith('##'):
                # Save previous section
                if current_section and content_lines:
                    lines.extend(self._format_section(current_section, content_lines))

                # Start new section
                current_section = stripped.lstrip('#').strip()
                content_lines = []

            # Content
            else:
                if current_section:
                    content_lines.append(line)

        # Add final section
        if current_section and content_lines:
            lines.extend(self._format_section(current_section, content_lines))

        return lines

    def _format_section(self, section_title, content_lines):
        """Format a section with title and content."""
        formatted = []

        formatted.append("")
        formatted.append("-" * 70)
        formatted.append(f" {section_title.upper()}")
        formatted.append("-" * 70)
        formatted.append("")

        # Process content
        current_table = []
        in_table = False

        for line in content_lines:
            stripped = line.strip()

            # Table detection
            if stripped.startswith('|'):
                if current_table:
                    formatted.extend(self._format_table(current_table))
                    current_table = []
                in_table = True
                current_table.append(line)
                continue

            if in_table and not stripped.startswith('|'):
                formatted.extend(self._format_table(current_table))
                current_table = []
                in_table = False
                continue

            if in_table:
                current_table.append(line)
                continue

            # Empty line
            if not stripped:
                if current_table:
                    formatted.extend(self._format_table(current_table))
                    current_table = []
                formatted.append("")
                continue

            # Regular content
            if stripped:
                clean_line = self._clean_line(stripped)
                formatted.append(f"  {clean_line}")

        # Add remaining table
        if current_table:
            formatted.extend(self._format_table(current_table))

        return formatted

    def _clean_line(self, line):
        """Clean markdown formatting."""
        # Remove bold/italic
        line = line.replace('**', '').replace('__', '')
        line = line.replace('*', '').replace('_', '')
        # Remove code
        line = line.replace('`', '')
        return line

    def _format_table(self, table_lines):
        """Format a markdown table for text output."""
        formatted = []
        formatted.append("")

        # Calculate column widths
        if len(table_lines) < 2:
            return formatted

        # Parse rows
        rows = []
        for line in table_lines:
            if line.strip().startswith('|'):
                cells = [cell.strip() for cell in line.strip('|').split('|')]
                cells = [c for c in cells if c or c == '']
                if cells:
                    rows.append(cells)

        if not rows:
            return formatted

        # Calculate max width per column
        num_cols = len(rows[0])
        col_widths = [0] * num_cols

        for row in rows:
            for i, cell in enumerate(row):
                if len(cell) > col_widths[i]:
                    col_widths[i] = len(cell)

        # Add 2 padding to each width
        col_widths = [w + 2 for w in col_widths]

        # Separator
        separator = "+" + "+".join("-" * w for w in col_widths) + "+"

        # Format rows
        formatted.append(separator)
        for row in rows:
            cells = []
            for i, cell in enumerate(row):
                padded = f" {cell:<{col_widths[i]-2}}"
                cells.append(padded)
            formatted.append("|" + "|".join(cells) + "|")
            formatted.append(separator)

        formatted.append("")
        return formatted


def main():
    """Main entry point."""
    # Paths
    script_dir = Path(__file__).parent
    project_root = script_dir.parent
    markdown_path = project_root / 'FINAL_STRATEGIC_REPORT.md'
    output_dir = Path('/home/msimc/Documents')
    output_path = output_dir / 'Chihuahuan_Agent_Hub_Final_Report.txt'

    # Check if markdown exists
    if not markdown_path.exists():
        print(f"Error: FINAL_STRATEGIC_REPORT.md not found at {markdown_path}")
        sys.exit(1)

    # Create exporter and export
    print("=" * 70)
    print("CHIHUAHUAN AGENT-HUB: Simple Export Script")
    print("=" * 70)
    print()

    try:
        exporter = SimpleReportExporter(markdown_path, output_path)
        exporter.export_to_formatted_text()

        print()
        print("=" * 70)
        print("EXPORT COMPLETE")
        print("=" * 70)
        print()
        print(f"Output file: {output_path}")
        print()
        print("To convert to PDF:")
        print("  1. Open the .txt file in a text editor")
        print("  2. Use 'Print to PDF' or 'Save as PDF' function")
        print()
        print("Or install PDF libraries and run:")
        print("  pip install python-markdown reportlab")
        print("  python scripts/export_to_pdf.py")
        print()
        print("Done! ✅")

    except Exception as e:
        print(f"Error during export: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
