"""
PrintService — Windows printing via Word COM Automation.

Prints .docx files with control over:
- Duplex (1 mặt / 2 mặt)
- Number of copies
- Printer selection

Safety features:
- pythoncom.CoInitialize() for thread safety
- try/finally with word.Quit() + kill process fallback
- Single Word instance reused for entire batch (performance)
- Timeout-aware delays between prints
"""
from __future__ import annotations

import os
import time
import subprocess
from typing import Optional
from dataclasses import dataclass

try:
    import win32api
    import win32print
except ImportError:
    win32api = None    # type: ignore
    win32print = None  # type: ignore

try:
    import pythoncom
    import win32com.client
except ImportError:
    pythoncom = None       # type: ignore
    win32com = None        # type: ignore


@dataclass
class PrintJob:
    """A single print job with its settings."""
    file_path: str
    duplex: bool = True    # True = 2 mặt, False = 1 mặt
    copies: int = 2        # Số bản in


class PrintService:
    """
    Windows printing service using Word COM Automation.

    Requirements:
    - Windows OS
    - Microsoft Word installed
    - pywin32 + pythoncom packages
    """

    def __init__(self):
        if win32api is None:
            raise RuntimeError("pywin32 not installed — printing not available")

    @staticmethod
    def get_printers() -> list[str]:
        """Get list of available printers on this system."""
        if win32print is None:
            return []
        printers = []
        for flags, desc, name, comment in win32print.EnumPrinters(
            win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
        ):
            printers.append(name)
        return printers

    @staticmethod
    def get_default_printer() -> str:
        """Get the default printer name."""
        if win32print is None:
            return ""
        try:
            return win32print.GetDefaultPrinter()
        except Exception:
            return ""

    @staticmethod
    def _kill_word_processes():
        """Force kill any lingering WINWORD.exe processes (fallback)."""
        try:
            subprocess.run(
                ["taskkill", "/F", "/IM", "WINWORD.EXE"],
                capture_output=True, timeout=5,
            )
        except Exception:
            pass

    @staticmethod
    def print_batch_com(
        jobs: list[PrintJob],
        printer: str | None = None,
        delay_seconds: float = 1.5,
        progress_callback=None,
    ) -> list[bool]:
        """
        Print multiple .docx files using a single Word COM instance.

        Reuses one Word instance for the entire batch → much faster than
        opening/closing Word per file.

        Args:
            jobs: List of PrintJob with file path, duplex, and copies
            printer: Optional printer name. None = default printer.
            delay_seconds: Delay between prints (let spooler catch up)
            progress_callback: Optional callable(current, total)

        Returns:
            List of success/failure booleans
        """
        if pythoncom is None or win32com is None:
            raise RuntimeError("pywin32/pythoncom not installed — COM not available")

        # CRITICAL: Initialize COM for this thread (concern #4)
        pythoncom.CoInitialize()

        results = []
        total = len(jobs)
        word = None

        try:
            # Open Word ONCE for the entire batch (concern #3: performance)
            word = win32com.client.Dispatch("Word.Application")
            word.Visible = False
            word.DisplayAlerts = False  # Suppress any popups

            for i, job in enumerate(jobs):
                success = False
                doc = None
                original_duplex = None
                printer_name = printer or PrintService.get_default_printer()
                try:
                    if not os.path.exists(job.file_path):
                        raise FileNotFoundError(f"File not found: {job.file_path}")

                    abs_path = os.path.abspath(job.file_path)

                    # ── Set duplex mode via printer DEVMODE BEFORE opening doc ──
                    # Word caches printer settings when opening a document,
                    # so DEVMODE must be set BEFORE Documents.Open().
                    if printer_name and win32print is not None:
                        try:
                            hprinter = win32print.OpenPrinter(printer_name)
                            try:
                                props = win32print.GetPrinter(hprinter, 2)
                                devmode = props["pDevMode"]
                                original_duplex = devmode.Duplex  # save original
                                # DMDUP_SIMPLEX=1, DMDUP_VERTICAL=2 (long-edge), DMDUP_HORIZONTAL=3
                                target_duplex = 2 if job.duplex else 1
                                devmode.Duplex = target_duplex
                                win32print.SetPrinter(hprinter, 2, props, 0)
                                print(f"[Print] Set duplex={target_duplex} for {os.path.basename(job.file_path)}")
                            finally:
                                win32print.ClosePrinter(hprinter)
                        except Exception as e:
                            print(f"[Print] DEVMODE duplex set failed: {e}")

                    doc = word.Documents.Open(abs_path, ReadOnly=True)

                    print(f"[Print] Printing: {os.path.basename(job.file_path)}, copies={job.copies}, duplex={job.duplex}")

                    # Use positional args for PrintOut to avoid COM named-arg issues
                    # PrintOut(Background, Append, Range, OutputFileName, From, To,
                    #          Item, Copies, Pages, PageType, PrintToFile, Collate,
                    #          FileName, ...)
                    doc.PrintOut(
                        False,   # Background
                        False,   # Append
                        0,       # Range: wdPrintAllDocument
                        "",      # OutputFileName
                        "",      # From
                        "",      # To
                        0,       # Item: wdPrintDocumentContent
                        job.copies,  # Copies
                    )

                    success = True

                except Exception as e:
                    print(f"Print error [{os.path.basename(job.file_path)}]: {e}")
                    success = False

                finally:
                    # CRITICAL: Always close the document (concern #2)
                    if doc is not None:
                        try:
                            doc.Close(SaveChanges=0)  # wdDoNotSaveChanges = 0
                        except Exception:
                            pass

                    # ── Restore original duplex setting ──
                    if original_duplex is not None and printer_name:
                        try:
                            hprinter = win32print.OpenPrinter(printer_name)
                            try:
                                props = win32print.GetPrinter(hprinter, 2)
                                props["pDevMode"].Duplex = original_duplex
                                win32print.SetPrinter(hprinter, 2, props, 0)
                            finally:
                                win32print.ClosePrinter(hprinter)
                        except Exception:
                            pass

                results.append(success)

                if progress_callback:
                    progress_callback(i + 1, total)

                # Delay between prints to let print spooler process
                if i < total - 1:
                    time.sleep(delay_seconds)

        except Exception as e:
            # Word failed to start or fatal error
            print(f"Word COM fatal error: {e}")
            # Fill remaining results with False
            while len(results) < total:
                results.append(False)

        finally:
            # CRITICAL: Always quit Word and clean up (concern #2)
            if word is not None:
                try:
                    word.Quit(SaveChanges=0)
                except Exception:
                    # Word hung — kill it (concern #2 fallback)
                    PrintService._kill_word_processes()

            # CRITICAL: Uninitialize COM (concern #4)
            try:
                pythoncom.CoUninitialize()
            except Exception:
                pass

        return results

    @staticmethod
    def print_docx(file_path: str, printer: str | None = None) -> bool:
        """
        Print a single .docx file using ShellExecute (simple fallback).

        Uses default printer settings (no duplex control).
        """
        if win32api is None:
            raise RuntimeError("pywin32 not installed")

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        try:
            result = win32api.ShellExecute(
                0, "print", file_path, None, ".", 0,
            )
            return result > 32
        except Exception as e:
            print(f"Print error: {e}")
            return False

    def print_batch(
        self,
        file_paths: list[str],
        printer: str | None = None,
        delay_seconds: float = 2.0,
        progress_callback=None,
    ) -> list[bool]:
        """Legacy batch print (ShellExecute, no duplex control)."""
        results = []
        total = len(file_paths)

        for i, file_path in enumerate(file_paths):
            try:
                success = self.print_docx(file_path, printer)
                results.append(success)
            except Exception:
                results.append(False)

            if progress_callback:
                progress_callback(i + 1, total)

            if i < total - 1:
                time.sleep(delay_seconds)

        return results

    @staticmethod
    def is_available() -> bool:
        """Check if printing is available (pywin32 installed + Windows)."""
        return win32api is not None and os.name == "nt"

    @staticmethod
    def is_com_available() -> bool:
        """Check if COM automation is available (for duplex control)."""
        return pythoncom is not None and win32com is not None and os.name == "nt"

    @staticmethod
    def check_word_installed() -> bool:
        """Quick check if Word can handle .docx files."""
        try:
            import winreg
            key = winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, r".docx")
            winreg.CloseKey(key)
            return True
        except Exception:
            return False
