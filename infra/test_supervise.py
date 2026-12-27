from supervise import desired


def test_idle_and_capacity():
    assert desired(1, 7, 1, 0, 3) == 3
    assert desired(3, 10, 3, 0, 3) == 3
    assert desired(3, 0, 1, 10, 4) == 3
    assert desired(3, 0, 0, 9, 4) == 3
    assert desired(3, 0, 0, 10, 4) == 2
    assert desired(1, 0, 0, 10, 4) == 1
