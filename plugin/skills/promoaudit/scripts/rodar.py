"""Roda o PromoAudit só com Python, de qualquer pasta: python3 scripts/rodar.py ajuda"""
import sys
from pathlib import Path

if sys.version_info < (3, 10):
    sys.exit("O PromoAudit precisa de Python 3.10 ou mais novo.")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from promoaudit.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
