"""Label matching on the cases the real labels needed."""

from swarm.labels import name_in, quote_in


def test_cut_and_table_marks():
    text = ("the following customers each accounted for more than 10% of total revenues, primarily in the "
            "Semiconductor Process Control segment: Year Ended June 30, Taiwan Semiconductor Manufacturing "
            "Company Limited")
    assert quote_in(text, "the following customers each accounted for more than 10% of total revenues ... "
                          "Taiwan Semiconductor Manufacturing Company Limited")
    assert quote_in("Percentage of net sales to top customers: Taiwan Semiconductor (TSMC) 16% 16% 11%",
                    "Percentage of net sales to top customers: Taiwan Semiconductor (TSMC) | 16%")
    assert not quote_in(text, "Taiwan Semiconductor ... the following customers")      # order matters


def test_subsidiary_names():
    ex21 = "Intel Israel (74) Limited Israel\nCore Systems LLC1 California\nTeradyne Robotics A/S (successor)"
    assert name_in(ex21, "Intel Israel Limited")
    assert name_in(ex21, "Teradyne Robotics A/S ( successor to merger )")
    assert not name_in(ex21, "Intel Ireland Limited")
