import copy

from evaluate import score
from tests.fake_server import ANSWER

GOOD = ANSWER["document"]


def changed(change):
    document = copy.deepcopy(GOOD)
    change({i["id"]: i for i in document["items"]}, document["items"])
    return score(document, GOOD)


def test_perfect_score():
    result = score(GOOD, GOOD)
    assert result["정답과 같음"] == "68/68"
    assert not any(v for v in result.values() if isinstance(v, list))


def test_finds_each_mistake():
    def fee(items, _):
        items["p1-16"]["text"] = items["p1-16"]["text"].replace("13,000", "18,000")

    def target(items, _):
        items["p1-13"]["applies_to"] = ["2종", "70세 이상 2종"]

    def lost(items, all_items):
        all_items.remove(items["p1-18"])

    def typo(items, _):
        items["p1-20"]["text"] = items["p1-20"]["text"].replace("소중한", "소중안")

    def phone(items, _):
        items["p2-19"]["text"] = items["p2-19"]["text"].replace("1120", "1129")

    assert changed(fee)["틀린 값을 ok로 내보냄"] == ["p1-16"]
    assert changed(phone)["틀린 값을 ok로 내보냄"] == ["p2-19"]
    assert changed(target)["대상이 틀렸는데 ok"] == ["p1-13"]
    assert changed(lost)["빠졌는데 알리지 않음"] == ["p1-18"]
    assert changed(typo)["글자만 조금 다름"] == ["p1-20"]
