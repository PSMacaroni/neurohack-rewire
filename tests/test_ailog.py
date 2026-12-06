"""AI_LOG.md parses into sane timeline entries (shown in the app's Under the hood tab)."""
from rewire import ailog, config


def test_ai_log_parses_and_is_sane():
    rows = ailog.parse_ai_log((config.ROOT / "AI_LOG.md").read_text(encoding="utf-8"))
    lines = [l for l in (config.ROOT / "AI_LOG.md").read_text(encoding="utf-8").splitlines() if l.startswith("| Dec")]
    assert len(rows) == len(lines)                      # every log row has a readable time
    for r in rows:
        assert r["end"] >= r["start"]
        assert (r["end"] - r["start"]).total_seconds() < 4 * 3600, r["ask"][:60]   # no session runs 4 h+


def test_parse_examples():
    rows = ailog.parse_ai_log("| Dec 5, 11:50–12:10 AM | Claude Code (Opus 5.5), Agent B | x | y |\n"
                              "| Dec 5, ~12:50 PM | Claude (claude.ai) | x | y |")
    assert rows[0]["who"] == "Agent B" and (rows[0]["end"] - rows[0]["start"]).seconds == 20 * 60
    assert rows[1]["who"] == "Planning (claude.ai)"
