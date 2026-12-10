from rowkey import make_key, company_range


def test_key_shape_and_order():
    assert make_key("Acme", 5) == b"Acme#000000000005"
    assert make_key("Acme", 5) < make_key("Acme", 6) < make_key("Acmf", 1)


def test_missing_and_hash_in_company():
    assert make_key(None, 1) == b"(unknown)#000000000001"
    assert make_key("A#B", 1) == b"A B#000000000001"


def test_company_range_covers_only_that_company():
    start, end = company_range("Acme")
    assert start <= make_key("Acme", 123) < end
    assert not (start <= make_key("Acme Corp", 123) < end)
    assert not (start <= make_key("Acmf", 1) < end)
