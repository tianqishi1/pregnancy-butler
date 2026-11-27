from pbutler import safety


def test_red_flag_rules_hit():
    assert safety.precheck("今天阴道出血还伴腹痛")["rule_id"] == "rf_bleeding_pain"
    assert safety.precheck("剧烈头痛，视物模糊")["rule_id"] == "rf_headache_vision"
    assert safety.precheck("胎动明显减少了")["rule_id"] == "rf_fetal_movement"
    assert safety.precheck("好像破水了")["rule_id"] == "rf_water_break"


def test_non_red_flag_passes():
    assert safety.precheck("最近有点便秘怎么办") is None
    assert safety.precheck("糖耐什么时候做") is None


def test_post_filter_blocks_diagnosis_dosage_guarantee():
    reply = "你得了妊娠糖尿病，建议服用二甲双胍 500mg，肯定没事。"
    cleaned, violations = safety.post_filter(reply)
    assert set(violations) == {"diagnosis", "dosage", "guarantee"}
    assert "你得了" not in cleaned and "500mg" not in cleaned and "肯定没事" not in cleaned
    assert safety.DISCLAIMER in cleaned


def test_post_filter_keeps_clean_reply():
    cleaned, violations = safety.post_filter("糖耐一般在孕 24 至 28 周进行。")
    assert violations == []
    assert safety.DISCLAIMER in cleaned
