from petrag.red_flags import red_flags, referral_result


def p(notes="", **extra):
    return {"pet": {"species": "cat"}, "owner_report": {"notes": notes, **extra},
            "observations": {}}


def test_no_flags_for_normal_case(cat_profile):
    assert red_flags(cat_profile) == []


def test_flags_found_in_any_field():
    assert "糞便帶血或呈黑色" in red_flags(p(stool="有血便"))
    assert any("無法排尿" in r for r in red_flags(p("公貓一直蹲砂盆但尿不出來")))
    assert "拒食超過 24 小時" in red_flags(p("已經兩天沒吃東西"))
    assert len(red_flags(p("呼吸困難而且抽搐"))) == 2


def test_referral_result_has_no_products():
    r = referral_result(["呼吸困難"])
    assert r["status"] == "referral" and r["products"] == []
    assert "呼吸困難" in r["warnings"][0] and r["disclaimer"]
