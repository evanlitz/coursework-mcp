from coursework_mcp.search import CUTOFF, Match, is_clear_match, score_entry


def test_best_line_wins(search):
    best = search.rank("boil a kettle")[0]
    assert (best.id, best.line) == ("kettle_method", "boil the kettle")


def test_a_second_matching_line_adds_half_its_score():
    assert score_entry([0.4, 0.8, 0.6]) == 0.8 + 0.5 * 0.6


def test_ties_are_ordered_by_id(search):
    ranked = search.rank("nothing in common")
    assert [m.id for m in ranked] == sorted(m.id for m in ranked)


def test_cutoff():
    assert is_clear_match([Match("a", CUTOFF, "")])
    assert not is_clear_match([Match("a", CUTOFF - 0.01, "")])
