"""O motor fica em plugin/, que é a pasta instalada nos agentes."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugin/skills/promoaudit/scripts"))
