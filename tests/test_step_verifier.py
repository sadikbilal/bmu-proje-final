from backend.verification.steps import (
    parse_interval,
    verify_single_step,
    verify_solution_steps,
)


def test_valid_step_equality():
    v = verify_single_step("Ortak payda 12: 3/4 = 9/12, 5/6 = 10/12", 1)
    assert v.status == "verified"
    assert len(v.checks) == 2
    assert all(c.is_valid for c in v.checks)


def test_calculation_error_detected():
    v = verify_single_step("22 - 5 = 7", 2)
    assert v.status == "calculation_error"
    assert len(v.checks) == 1
    assert v.checks[0].is_valid is False
    assert v.checks[0].lhs_val == "17"
    assert v.checks[0].rhs_val == "7"


def test_text_only_step():
    v = verify_single_step("Burada sadece açıklama metni var.", 3)
    assert v.status == "text_only"
    assert len(v.checks) == 0


def test_valid_numeric_inequality():
    v1 = verify_single_step("3 < 5 ve 7 <= 10", 1)
    assert v1.status == "verified"
    assert len(v1.checks) == 2
    assert all(c.is_valid for c in v1.checks)

    v2 = verify_single_step("-5 <= 2*3 <= 8", 2)
    assert v2.status == "verified"
    assert len(v2.checks) == 2
    assert all(c.is_valid for c in v2.checks)

    v3 = verify_single_step("sqrt(2) < 2", 3)
    assert v3.status == "verified"
    assert len(v3.checks) == 1
    assert v3.checks[0].is_valid is True


def test_invalid_numeric_inequality():
    v = verify_single_step("7 < 2", 1)
    assert v.status == "inequality_error"
    assert len(v.checks) == 1
    assert v.checks[0].is_valid is False
    assert v.checks[0].op == "<"
    assert v.checks[0].lhs_val == "7"
    assert v.checks[0].rhs_val == "2"


def test_interval_parsing_and_membership():
    int_val = parse_interval("(-inf, 4]")
    assert int_val is not None

    v_in = verify_single_step("3 in [2, 5]", 1)
    assert v_in.status == "verified"
    assert len(v_in.checks) == 1
    assert v_in.checks[0].is_valid is True

    v_out = verify_single_step("7 in [2, 5]", 2)
    assert v_out.status == "inequality_error"
    assert len(v_out.checks) == 1
    assert v_out.checks[0].is_valid is False


def test_inequality_implication_step():
    v_valid = verify_single_step("2*x < 6 ⇒ x < 3", 1)
    assert v_valid.status == "verified"
    assert len(v_valid.checks) == 1
    assert v_valid.checks[0].is_valid is True

    v_invalid = verify_single_step("2*x < 6 ⇒ x < 2", 2)
    assert v_invalid.status == "inequality_error"
    assert len(v_invalid.checks) == 1
    assert v_invalid.checks[0].is_valid is False

    v_interval_imp = verify_single_step("x^2 - 4 <= 0 ⇒ x in [-2, 2]", 3)
    assert v_interval_imp.status == "verified"
    assert len(v_interval_imp.checks) == 1
    assert v_interval_imp.checks[0].is_valid is True


def test_solution_steps_summary():
    steps = [
        "Payda 12 olur.",
        "3/4 = 9/12",
        "22 - 5 = 7",
        "9/12 + 10/12 = 19/12",
        "7 < 2",
    ]
    analysis = verify_solution_steps(steps)
    assert analysis.total_steps == 5
    assert analysis.verified_steps == 2
    assert analysis.error_steps == 2
    assert analysis.has_calculation_error is True


def test_conditional_equation_and_algebraic_simplification():
    # Tek başına "x = -6" veya "3x - 5 = 16" koşullu denklemdir, işlem hatası sayılmaz
    v_cond = verify_single_step("x = -6.", 1)
    assert v_cond.status != "calculation_error"

    # Cebirsel özdeşlik: 2(x - 3) = 2x - 6
    v_ident = verify_single_step("2(x - 3) = 2x - 6", 2)
    assert v_ident.status == "verified"
    assert v_ident.checks[0].is_valid is True

    # Cebirsel işaret/açılım hatası: -3(x + 2) = -3x + 6
    v_bad_exp = verify_single_step("-3(x + 2) = -3x + 6", 3)
    assert v_bad_exp.status == "calculation_error"
    assert v_bad_exp.checks[0].is_valid is False

    # Homojen benzer terim toplama hatası: 6x - 2x = 2x
    v_bad_hom = verify_single_step("6x - 2x = 2x", 4)
    assert v_bad_hom.status == "calculation_error"
    assert v_bad_hom.checks[0].is_valid is False

    # Aynı adımda çelişkili denklem geçişi: -21 = x - 11 adımından x = 10
    v_bad_imp = verify_single_step("-21 = x - 11 adımından x = 10", 5)
    assert v_bad_imp.status == "calculation_error"


def test_cross_step_trailing_equals_and_labeled_totals():
    # Ardışık adımda "=" devamı: "-6 + 4 =" -> "2."
    steps_trailing = ["-6 + 4 =", "2."]
    res1 = verify_solution_steps(steps_trailing)
    assert res1.has_calculation_error is True
    assert res1.steps[1].status == "calculation_error"

    # Ardışık "Toplam:" satırlarında tutarsız payda eşitleme
    steps_labeled = [
        "Toplam: -20/27 + 10/9 + 5/6 + 5/4",
        "Toplam: -20/27 + 30/27 + 15/36 + 45/36",
    ]
    res2 = verify_solution_steps(steps_labeled)
    assert res2.has_calculation_error is True
    assert res2.steps[1].status == "calculation_error"


def test_trailing_note_parenthesis_is_stripped_without_backtracking_blowup():
    assert verify_single_step("3/4 + 1/4 = 1 (sadeleştirme yapıldı)", 1).status == "verified"
    assert verify_single_step("2 + 3 = 6 (toplama)", 2).status == "calculation_error"
    # Kapanmayan uzun metin parantezi eski regex'te kübik geri izlemeye yol açıyordu.
    verify_single_step("2 + 2 = 4 (" + "a" * 20000 + "(", 3)
