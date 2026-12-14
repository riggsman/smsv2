from app.modules.schools.codes import code_prefix


def test_prefix_uses_initials_and_skips_small_words():
    assert code_prefix("Lycée Bilingue de Douala") == "LBD"
    assert code_prefix("The School of Arts and Sciences") == "SAS"


def test_prefix_is_capped_and_has_a_fallback():
    assert code_prefix("Collège Saint Jean Baptiste Marie") == "CSJB"
    assert code_prefix("   ") == "SCH"
    assert code_prefix("École") == "E"
