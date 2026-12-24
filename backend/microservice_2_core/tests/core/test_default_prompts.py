from pathlib import Path

from models.default_prompts import DEFAULT_SUPREME_PROMPT
from models.schema import GlobalSetting

SCRIPT = Path(__file__).resolve().parents[3] / "database" / "scriptpgdb.sql"


def test_new_databases_start_with_the_same_supreme_prompt():
    script = SCRIPT.read_text(encoding="utf-8")
    assert f"TEXT DEFAULT '{DEFAULT_SUPREME_PROMPT.replace(chr(39), chr(39) * 2)}'" in script
    assert GlobalSetting.__table__.c.supreme_system_prompt.default.arg == DEFAULT_SUPREME_PROMPT


def test_regression_the_supreme_prompt_does_not_apologize_for_greetings():
    assert "If they greet you, greet them back" in DEFAULT_SUPREME_PROMPT
    assert "Do not say this when they did not ask for a product" in DEFAULT_SUPREME_PROMPT
