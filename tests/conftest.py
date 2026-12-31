import os
import sys

# base_parser.py (oraz skrypty parserów) żyją w file_to_md_conversion/pdf/
# i importują się nawzajem gołymi nazwami (from base_parser import ...) —
# ten katalog musi być na sys.path.
_PDF_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), os.pardir, "file_to_md_conversion", "pdf")
)
if _PDF_DIR not in sys.path:
    sys.path.insert(0, _PDF_DIR)
