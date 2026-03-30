"""
DocumentService — Template-based .docx generation.

Loads template files, finds & replaces {{PLACEHOLDER}} patterns,
and saves generated documents to output directory.
"""
from __future__ import annotations

import os
import re
import copy
from dataclasses import dataclass
from typing import Optional

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE as RT


@dataclass
class TemplateInfo:
    """Metadata for a template file."""
    name: str           # Display name (e.g. "BM01C Mở TK BIDV")
    filename: str       # Original filename
    category: str       # "bidv" or "csi"
    filepath: str       # Full path to template file
    placeholder_count: int = 0

    @property
    def display_name(self) -> str:
        """Short display name for UI checklist."""
        # Strip numbering prefixes like "01. " or "4." and file extension
        name = os.path.splitext(self.filename)[0]
        name = re.sub(r"^\d+[\.\)]\s*", "", name)
        return f"[{self.category.upper()}] {name[:60]}"


class DocumentService:
    """
    Service for generating .docx files from templates.

    Templates contain placeholders like {{FULL_NAME}}, {{PASSPORT_NO}}, etc.
    The service replaces all placeholders with actual client data.
    """

    PLACEHOLDER_PATTERN = re.compile(r"\{\{(\w+)\}\}")

    def __init__(self, template_dir: str):
        """
        Args:
            template_dir: Root directory containing 'bidv/' and 'csi/' subdirs.
        """
        self.template_dir = template_dir
        self._templates: list[TemplateInfo] = []
        self._scan_templates()

    def _scan_templates(self) -> None:
        """Scan template directory and build template list."""
        self._templates = []
        for category in ["bidv", "csi"]:
            cat_dir = os.path.join(self.template_dir, category)
            if not os.path.isdir(cat_dir):
                continue
            for fname in sorted(os.listdir(cat_dir)):
                if fname.endswith(".docx") and not fname.startswith("~$"):
                    fpath = os.path.join(cat_dir, fname)
                    info = TemplateInfo(
                        name=fname,
                        filename=fname,
                        category=category,
                        filepath=fpath,
                    )
                    # Count placeholders
                    try:
                        doc = Document(fpath)
                        text = self._extract_all_text(doc)
                        info.placeholder_count = len(self.PLACEHOLDER_PATTERN.findall(text))
                    except Exception:
                        pass
                    self._templates.append(info)

    def get_available_templates(self) -> list[TemplateInfo]:
        """Return list of available templates."""
        return list(self._templates)

    def _extract_all_text(self, doc: Document) -> str:
        """Extract all text from document (paragraphs + tables + headers/footers)."""
        parts = []
        for p in doc.paragraphs:
            parts.append(p.text)
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        parts.append(p.text)
        for section in doc.sections:
            for p in section.header.paragraphs:
                parts.append(p.text)
            for p in section.footer.paragraphs:
                parts.append(p.text)
        return " ".join(parts)

    def _replace_in_paragraph(self, paragraph, placeholder_dict: dict[str, str]) -> int:
        """
        Replace placeholders in a paragraph, preserving formatting.

        Strategy: Work at paragraph level first. If the full placeholder text
        (e.g., "{{FULL_NAME}}") appears in a single run, replace in that run.
        If it's split across multiple runs, rebuild the runs.

        Returns the number of replacements made.
        """
        count = 0
        full_text = paragraph.text

        # Check if any placeholder exists in this paragraph
        if "{{" not in full_text:
            return 0

        for placeholder, value in placeholder_dict.items():
            tag = "{{" + placeholder + "}}"
            if tag not in full_text:
                continue

            # Try run-level replacement first (preserves formatting best)
            replaced_in_run = False
            for run in paragraph.runs:
                if tag in run.text:
                    run.text = run.text.replace(tag, value)
                    replaced_in_run = True
                    count += 1

            if not replaced_in_run and tag in full_text:
                # Placeholder is split across runs — rebuild
                # Collect all runs text, replace, then redistribute
                combined = "".join(run.text for run in paragraph.runs)
                if tag in combined:
                    new_text = combined.replace(tag, value)
                    # Clear all runs except first, put new text in first run
                    if paragraph.runs:
                        paragraph.runs[0].text = new_text
                        for run in paragraph.runs[1:]:
                            run.text = ""
                        count += 1

        return count

    def _replace_in_table(self, table, placeholder_dict: dict[str, str]) -> int:
        """Replace placeholders in all cells of a table."""
        count = 0
        for row in table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    count += self._replace_in_paragraph(paragraph, placeholder_dict)
        return count

    def generate_document(
        self,
        template_path: str,
        placeholder_dict: dict[str, str],
        output_path: str,
    ) -> str:
        """
        Generate a single document from template.

        Args:
            template_path: Path to template .docx file
            placeholder_dict: {placeholder_name: value} e.g. {"FULL_NAME": "DOE JOHN"}
            output_path: Where to save the generated file

        Returns:
            Path to the generated file
        """
        doc = Document(template_path)
        total_replacements = 0

        # ── Strip mail merge data source connection ──
        # Templates may have embedded mail merge (ODSO) that causes
        # "SELECT * FROM 'Chi nhánh$'" SQL prompt when opening.
        nsmap = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
        for mm in doc.settings.element.findall('.//w:mailMerge', nsmap):
            mm.getparent().remove(mm)

        # Replace in paragraphs
        for paragraph in doc.paragraphs:
            total_replacements += self._replace_in_paragraph(paragraph, placeholder_dict)

        # Replace in tables
        for table in doc.tables:
            total_replacements += self._replace_in_table(table, placeholder_dict)

        # Replace in headers and footers
        for section in doc.sections:
            for paragraph in section.header.paragraphs:
                total_replacements += self._replace_in_paragraph(paragraph, placeholder_dict)
            for paragraph in section.footer.paragraphs:
                total_replacements += self._replace_in_paragraph(paragraph, placeholder_dict)

        # Save
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        doc.save(output_path)

        return output_path

    def generate_batch(
        self,
        template_indices: list[int],
        placeholder_dict: dict[str, str],
        output_dir: str,
        client_name: str = "",
        progress_callback=None,
    ) -> list[str]:
        """
        Generate multiple documents from selected templates.

        Args:
            template_indices: Indices into the templates list
            placeholder_dict: {placeholder_name: value}
            output_dir: Output directory
            client_name: Client name for output filename prefix
            progress_callback: Optional callable(current, total)

        Returns:
            List of generated file paths
        """
        os.makedirs(output_dir, exist_ok=True)
        results = []
        total = len(template_indices)

        # Create customer subfolder: output_dir/ClientName/
        safe_name = re.sub(r'[<>:"/\\|?*]', '_', client_name).strip() if client_name else "output"
        client_dir = os.path.join(output_dir, safe_name)
        os.makedirs(client_dir, exist_ok=True)

        for i, idx in enumerate(template_indices):
            if idx < 0 or idx >= len(self._templates):
                continue

            template = self._templates[idx]
            # Output filename: TemplateName.docx (inside client subfolder)
            out_path = os.path.join(client_dir, template.filename)

            try:
                self.generate_document(template.filepath, placeholder_dict, out_path)
                results.append(out_path)
            except Exception as e:
                results.append(f"ERROR: {template.filename}: {e}")

            if progress_callback:
                progress_callback(i + 1, total)

        return results
