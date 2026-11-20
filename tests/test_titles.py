from otoy.titles import clean_titles


def test_strips_segments_repeated_across_playlist():
    titles = [
        "Bunny | Bunny's Bicycle | Bunny Classic | Full Episode Compilation",
        "Bunny | Bunny At School | Bunny Classic | Full Episode Compilation",
        "Bunny's Birth! | Bunny | Full Episode Compilation",
        "Snow white – Bunny Classics",
        "Red riding hood – Bunny Classics",
        "Cinderella – Bunny Classics",
    ]
    assert clean_titles(titles) == [
        "Bunny's Bicycle",
        "Bunny At School",
        "Bunny's Birth!",
        "Snow white",
        "Red riding hood",
        "Cinderella",
    ]


def test_keeps_distinct_multi_part_titles():
    titles = ["A | Part one | Extra", "A | Part two", "A | Part three | Bonus"]
    assert clean_titles(titles) == ["Part one - Extra", "Part two", "Part three - Bonus"]


def test_small_playlists_untouched():
    assert clean_titles(["X | Y", "X | Z"]) == ["X | Y", "X | Z"]


def test_never_empties_a_title():
    titles = ["Same | Thing", "Same | Thing", "Same | Thing"]
    assert clean_titles(titles) == titles
