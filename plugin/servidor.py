# /// script
# requires-python = ">=3.11"
# dependencies = ["mcp>=2.4,<3", "pypdf>=7.3,<8", "tzdata; platform_system == 'Windows'"]
# ///
"""Abre o servidor MCP local. As versões exatas das dependências, com hash, estão em servidor.py.lock."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "skills/promoaudit/scripts"))
from promoaudit.mcp_servidor import main  # noqa: E402

if __name__ == "__main__":
    main()
