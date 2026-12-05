"""AlchemistAI autopost pipeline."""
import sys

# Windows consoles default to cp1252; tool output (emoji, macrons like "Kererū") must not crash the JSON report.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")
