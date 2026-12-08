import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "os" / "skills"
FIXTURES = ROOT / "tests" / "fixtures"
sys.path.insert(0, str(SKILLS / "harness-check" / "scripts"))
