"""Model çözüm adımlarındaki matematiksel eşitlik ve eşitsizlikleri sembolik olarak denetler."""

import re
from typing import Literal

import sympy as sp
from pydantic import BaseModel, ConfigDict

from backend.verification.parser import Unsupported, X, parse


class EqualityCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lhs: str
    rhs: str
    lhs_val: str
    rhs_val: str
    is_valid: bool
    op: str = "="


class StepVerification(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_index: int
    text: str
    status: Literal["verified", "calculation_error", "inequality_error", "text_only", "unparsed"]
    checks: list[EqualityCheck] = []


class StepsAnalysis(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_steps: int
    verified_steps: int
    error_steps: int
    has_calculation_error: bool
    steps: list[StepVerification]


def parse_interval(text: str) -> sp.Set | None:
    """Metin halindeki aralık ifadesini (örn. `(-inf, 4]`, `[2, 5)`) SymPy kümesine dönüştürür."""
    clean = text.strip()
    clean = clean.replace(r"\infty", "oo").replace("inf", "oo").replace("∞", "oo")
    clean = clean.replace(r"\cup", "U").replace("∪", "U")

    parts = [p.strip() for p in clean.split("U") if p.strip()]
    if not parts:
        return None

    intervals = []
    for part in parts:
        m = re.fullmatch(r"([(\[])\s*([^,;]+)\s*[,;]\s*([^\])]+)\s*([)\]])", part)
        if not m:
            return None
        lb, ls, rs, rb = m.groups()
        lo = lb == "("
        ro = rb == ")"

        ls = ls.strip()
        if ls in ("-oo", "-inf"):
            lv = -sp.oo
            lo = True
        elif ls in ("oo", "inf", "+oo", "+inf"):
            lv = sp.oo
            lo = True
        else:
            try:
                lv = parse(ls).value
            except Exception:
                return None

        rs = rs.strip()
        if rs in ("oo", "inf", "+oo", "+inf"):
            rv = sp.oo
            ro = True
        elif rs in ("-oo", "-inf"):
            rv = -sp.oo
            ro = True
        else:
            try:
                rv = parse(rs).value
            except Exception:
                return None

        intervals.append(sp.Interval(lv, rv, lo, ro))

    if len(intervals) == 1:
        return intervals[0]
    return sp.Union(*intervals)


_TRAILING_PAREN = re.compile(r"\(([^()=<>]*)\)\s*$")
_NOTE_WORD = re.compile(r"[^0-9]*?[a-zA-ZçğıöşüÇĞİÖŞÜ]{3}")


def _normalize_step_expr(text: str) -> str:
    """Adım içi matematiksel ifadelerdeki yaygın yazım kalıplarını ayrıştırıcıya hazırlar."""
    s = text.strip().rstrip(".")
    s = s.replace("÷", "/")
    # Sondaki dengeli metinsel açıklama parantezlerini temizle: (sadeleştirme yapıldı) vb.
    # İç içe nicelik içermeyen iki aşamalı eşleme: uzun girdide geri izleme patlaması olmaz.
    tail = _TRAILING_PAREN.search(s)
    if tail and _NOTE_WORD.match(tail.group(1)):
        s = s[: tail.start()].rstrip()
    # Baştaki bilinen etiket/kelime öneklerini temizle
    s = re.sub(
        r"^(?:Sonuçta|Sonuç olarak|Son olarak|Buradan|Dolayısıyla|Toplam|Sonuç|Final)\s*:?\s*",
        "",
        s,
        flags=re.IGNORECASE,
    )
    # P(2/3) = ... veya P(-1) = ... fonksiyon çağrısı önekini soy (yalnızca sağ taraf kalır)
    s = re.sub(r"^[Pf]\s*\([^)]+\)\s*=\s*", "", s)
    # LaTeX kesirleri: \frac{a}{b} -> ((a)/(b))
    for _ in range(3):
        s_new = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r"((\1)/(\2))", s)
        if s_new == s:
            break
        s = s_new
    # Kesir bölmesi yazımı: 15/8 / 5/4 -> (15/8)/(5/4)
    s = re.sub(r"(-?\b\d+/\d+)\s+/\s+(-?\d+/\d+\b)", r"(\1)/(\2)", s)
    # Kesir genişletme yazımı: 7 * 4 / 6 * 4 -> (7 * 4)/(6 * 4)
    s = re.sub(r"\b(\d+\s*\*\s*\d+)\s*/\s*(\d+\s*\*\s*\d+)\b", r"(\1)/(\2)", s)
    # Örtük çarpma: 2x -> 2*x, )x -> )*x, 2( -> 2*(, )( -> )*(
    s = re.sub(r"(\d)\s*x\b", r"\1*x", s)
    s = re.sub(r"\)\s*x\b", r")*x", s)
    s = re.sub(r"(?<![a-zA-Z])(\d|\))\s*\(", r"\1*(", s)
    return s.strip()


def _solve_x_set(lhs_expr: sp.Expr, rhs_expr: sp.Expr) -> sp.Set | None:
    """Tek değişkenli `lhs = rhs` denkleminin gerçek sayılardaki çözüm kümesini döndürür."""
    try:
        diff = sp.simplify(lhs_expr - rhs_expr)
        if X not in diff.free_symbols:
            return sp.S.Reals if diff == 0 else sp.EmptySet
        sol = sp.solveset(sp.Eq(diff, 0), X, domain=sp.S.Reals)
        if isinstance(sol, sp.FiniteSet | sp.Interval | sp.Union) or sol is sp.EmptySet:
            return sol
        return None
    except Exception:
        return None


def parse_ineq_to_interval(text: str) -> sp.Set | None:
    """`2*x < 6` veya `x^2 - 4 <= 0` gibi tek değişkenli eşitsizlikleri SymPy aralığına çözer."""
    m = re.fullmatch(r"(.*?)\s*(<=|>=|!=|<|>|=)\s*(.*)", text.strip())
    if not m:
        return None
    lhs_str, op, rhs_str = m.groups()
    try:
        e1 = parse(_normalize_step_expr(lhs_str))
        e2 = parse(_normalize_step_expr(rhs_str))
        if not (e1.uses_x or e2.uses_x):
            return None
        diff = e1.value - e2.value
        if op == "<":
            rel = diff < 0
        elif op == "<=":
            rel = diff <= 0
        elif op == ">":
            rel = diff > 0
        elif op == ">=":
            rel = diff >= 0
        elif op == "=":
            return _solve_x_set(e1.value, e2.value)
        else:
            return None
        return sp.solve_univariate_inequality(rel, X, relational=False)
    except Exception:
        return None


def split_step_segments(text: str) -> list[str]:
    """Parantez veya aralık içindeki virgülleri bölmeden adımı mantıksal alt ifadelere ayırır."""
    segments = []
    current: list[str] = []
    depth_bracket = 0
    depth_paren = 0
    i = 0
    while i < len(text):
        char = text[i]
        if char == "[":
            depth_bracket += 1
        elif char == "]":
            depth_bracket = max(0, depth_bracket - 1)
        elif char == "(":
            depth_paren += 1
        elif char == ")":
            depth_paren = max(0, depth_paren - 1)

        if depth_bracket == 0 and depth_paren == 0:
            is_digit_comma = char == "," and i + 1 < len(text) and text[i + 1].isdigit()
            if char in (";", ":", "\n") or (char == "," and not is_digit_comma):
                seg = "".join(current).strip()
                if seg:
                    segments.append(seg)
                current = []
                i += 1
                continue
        current.append(char)
        i += 1

    seg = "".join(current).strip()
    if seg:
        segments.append(seg)
    return segments


def _extract_Clean_expr(raw: str) -> str:
    """Metin parçasından ayrıştırılabilir matematiksel ifadeyi çıkarır."""
    norm = _normalize_step_expr(raw)
    # P(2), P(-1/2), f(x) gibi fonksiyon gösterimleri tek başına sayısal ifade değildir
    if re.search(r"\b[Pf]\s*\([^)]*\)\s*$", raw.strip()):
        return raw.strip()
    try:
        parse(norm)
        return norm
    except Unsupported:
        pass
    # Yalnızca "Sonuçta 490/24" veya "Sonra 61 - 13" gibi en az 2 harfli Türkçe kelimelerden
    # sonra gelen ifadeyi al; tek harfli "x" değişkenini veya sayıları kelime sanıp soyma.
    m = re.match(
        r"^(?:[a-zA-ZçğıöşüÇĞİÖŞÜ]{2,}\s+)+([-+(0-9x\\√∛][0-9x+\-*/^().,\s\\{}√∛]*)$",
        norm,
    )
    if m and any(op_ch in m.group(1) for op_ch in ("+", "-", "*", "/", "^", "x")):
        cand = _normalize_step_expr(m.group(1))
        try:
            parse(cand)
            return cand
        except Unsupported:
            pass
    return norm


def verify_single_step(text: str, step_index: int) -> StepVerification:
    """Tek bir çözüm adımındaki eşitlik ve eşitsizlikleri ayrıştırıp hata denetler."""
    clean = text.strip().rstrip(".")
    clean = clean.replace(r"\le", "<=").replace("≤", "<=")
    clean = clean.replace(r"\ge", ">=").replace("≥", ">=")
    clean = clean.replace(r"\ne", "!=").replace("≠", "!=")
    clean = clean.replace(r"\approx", "≈")
    clean = clean.replace("==", "=")

    has_rel = bool(re.search(r"(<=|>=|!=|<|>|=|≈|\\in|\bin\b|∈)", clean))
    if not has_rel:
        return StepVerification(step_index=step_index, text=text, status="text_only")

    checks: list[EqualityCheck] = []
    has_error = False
    step_x_solutions: list[tuple[str, sp.Set]] = []

    # 1. Çıkarım / Geçiş adımları: `=>`, `⇒`, `\implies` veya Türkçe geçiş kelimeleri
    imp_parts = re.split(
        r"(?:=>|⇒|\\implies|\badımından\b|\badımında\b|\bburadan\b|\bolduğundan\b|\bise\b|\biken\b)",
        clean,
        flags=re.IGNORECASE,
    )
    if len(imp_parts) >= 2:
        for i in range(len(imp_parts) - 1):
            left_part = imp_parts[i].strip().rstrip(",;:")
            right_part = imp_parts[i + 1].strip().lstrip(",;:")
            i1 = parse_ineq_to_interval(left_part)
            i2 = parse_ineq_to_interval(right_part)
            if i1 is not None and i2 is not None:
                is_valid = bool(i1 == i2)
                checks.append(
                    EqualityCheck(
                        lhs=left_part,
                        rhs=right_part,
                        lhs_val=str(i1),
                        rhs_val=str(i2),
                        is_valid=is_valid,
                        op="⇒",
                    )
                )
                if not is_valid:
                    has_error = True
            else:
                right_int = parse_interval(
                    right_part.replace("x in", "").replace("x ∈", "").strip()
                )
                if i1 is not None and right_int is not None:
                    is_valid = bool(i1 == right_int)
                    checks.append(
                        EqualityCheck(
                            lhs=left_part,
                            rhs=right_part,
                            lhs_val=str(i1),
                            rhs_val=str(right_int),
                            is_valid=is_valid,
                            op="⇒",
                        )
                    )
                    if not is_valid:
                        has_error = True

    # 2. Virgül, noktalı virgül veya "ve" ile ayrılan alt segmentler
    segments = split_step_segments(clean)
    for segment in segments:
        sub_segs = re.split(
            r"\bve\b|\band\b|\badımından\b|\badımında\b|\biken\b",
            segment,
            flags=re.IGNORECASE,
        )
        for seg in sub_segs:
            seg = seg.strip()
            if not seg:
                continue

            # Aralık üyeliği: x in [2, 5) veya 3 in [2, 5]
            mem = re.search(r"(.*?)\s*(?:\\in|∈|\bin\b)\s*(.*)", seg)
            if mem:
                val_str = mem.group(1).strip()
                int_str = mem.group(2).strip()
                parsed_int = parse_interval(int_str)
                if parsed_int is not None:
                    if val_str == "x":
                        checks.append(
                            EqualityCheck(
                                lhs="x",
                                rhs=int_str,
                                lhs_val="x",
                                rhs_val=str(parsed_int),
                                is_valid=True,
                                op="∈",
                            )
                        )
                    else:
                        try:
                            e_val = parse(_normalize_step_expr(val_str)).value
                            is_in = bool(e_val in parsed_int)
                            checks.append(
                                EqualityCheck(
                                    lhs=val_str,
                                    rhs=int_str,
                                    lhs_val=str(e_val),
                                    rhs_val=str(parsed_int),
                                    is_valid=is_in,
                                    op="∈",
                                )
                            )
                            if not is_in:
                                has_error = True
                        except Exception:
                            pass
                continue

            # Parantez içi metinsel notları ("(ayrıca 1/5 = 4/20)") dış eşitliği bölmeden temizle
            seg = re.sub(r"\s*\([a-zA-ZçğıöşüÇĞİÖŞÜ]{2,}[^()]*\)", "", seg).strip()

            # Bağıntı / Eşitlik zinciri: a <= b <= c veya 22 - 5 = 7
            tokens = re.split(r"\s*(<=|>=|!=|<|>|=|≈)\s*", seg)
            # Sondaki boş `=` artıklarını temizle (örn: "490/24 = 25/1 =")
            while len(tokens) >= 2 and not tokens[-1].strip():
                tokens = tokens[:-2]

            if len(tokens) >= 3:
                for j in range(0, len(tokens) - 2, 2):
                    p1, op, p2 = (
                        tokens[j].strip(),
                        tokens[j + 1].strip(),
                        tokens[j + 2].strip(),
                    )
                    if not p1 or not p2:
                        continue
                    int1 = parse_interval(p1)
                    int2 = parse_interval(p2)
                    if int1 is not None and int2 is not None:
                        is_valid = bool(int1 == int2) if op == "=" else bool(int1 != int2)
                        checks.append(
                            EqualityCheck(
                                lhs=p1,
                                rhs=p2,
                                lhs_val=str(int1),
                                rhs_val=str(int2),
                                is_valid=is_valid,
                                op=op,
                            )
                        )
                        if not is_valid:
                            has_error = True
                        continue

                    try:
                        c1 = _extract_Clean_expr(p1)
                        c2 = _extract_Clean_expr(p2)
                        e1 = parse(c1)
                        e2 = parse(c2)
                        if not (e1.uses_x or e2.uses_x):
                            diff = sp.simplify(e1.value - e2.value)
                            if op == "=":
                                is_valid = bool(diff == 0)
                            elif op == "≈":
                                is_valid = bool(abs(diff) <= sp.Rational(1, 1000000))
                            elif op == "!=":
                                is_valid = bool(diff != 0)
                            elif op == "<":
                                is_valid = bool(diff < 0)
                            elif op == "<=":
                                is_valid = bool(diff <= 0)
                            elif op == ">":
                                is_valid = bool(diff > 0)
                            elif op == ">=":
                                is_valid = bool(diff >= 0)
                            else:
                                is_valid = False

                            checks.append(
                                EqualityCheck(
                                    lhs=p1,
                                    rhs=p2,
                                    lhs_val=str(e1.value),
                                    rhs_val=str(e2.value),
                                    is_valid=is_valid,
                                    op="=" if op == "≈" else op,
                                )
                            )
                            if not is_valid:
                                has_error = True
                        else:
                            if op == "=":
                                diff = sp.simplify(e1.value - e2.value)
                                if diff == 0:
                                    # Cebirsel özdeşlik: örn. 2(x - 3) = 2x - 6
                                    checks.append(
                                        EqualityCheck(
                                            lhs=p1,
                                            rhs=p2,
                                            lhs_val=str(e1.value),
                                            rhs_val=str(e2.value),
                                            is_valid=True,
                                            op="=",
                                        )
                                    )
                                elif X not in diff.free_symbols:
                                    # Çelişkili cebirsel açılım: örn. -3(x + 2) = -3x + 6
                                    checks.append(
                                        EqualityCheck(
                                            lhs=p1,
                                            rhs=p2,
                                            lhs_val=str(e1.value),
                                            rhs_val=str(e2.value),
                                            is_valid=False,
                                            op="=",
                                        )
                                    )
                                    has_error = True
                                elif (
                                    e1.value.subs(X, 0) == 0
                                    and e2.value.subs(X, 0) == 0
                                    and any(op_ch in c1 for op_ch in ("+", "-", "*", "/"))
                                ):
                                    # Homojen benzer terim işlem hatası: örn. 6x - 2x = 2x
                                    checks.append(
                                        EqualityCheck(
                                            lhs=p1,
                                            rhs=p2,
                                            lhs_val=str(e1.value),
                                            rhs_val=str(e2.value),
                                            is_valid=False,
                                            op="=",
                                        )
                                    )
                                    has_error = True
                                else:
                                    # Koşullu denklem (örn. 3x - 5 = 16 veya x = 7)
                                    sol_set = (
                                        None
                                        if "için" in clean.lower()
                                        else _solve_x_set(e1.value, e2.value)
                                    )
                                    if sol_set is not None:
                                        if step_x_solutions:
                                            prev_eq, prev_sol = step_x_solutions[-1]
                                            eq_valid = bool(prev_sol == sol_set)
                                            checks.append(
                                                EqualityCheck(
                                                    lhs=prev_eq,
                                                    rhs=f"{p1} = {p2}",
                                                    lhs_val=str(prev_sol),
                                                    rhs_val=str(sol_set),
                                                    is_valid=eq_valid,
                                                    op="⇒",
                                                )
                                            )
                                            if not eq_valid:
                                                has_error = True
                                        step_x_solutions.append((f"{p1} = {p2}", sol_set))
                    except Unsupported:
                        pass

    if has_error:
        any_ineq = any(
            not c.is_valid
            and c.op != "="
            and (c.op != "⇒" or any(ch in c.lhs + c.rhs for ch in ("<", ">")))
            for c in checks
        )
        status: Literal["verified", "calculation_error", "inequality_error", "unparsed"] = (
            "inequality_error" if any_ineq else "calculation_error"
        )
    else:
        status = "verified" if checks else "unparsed"

    return StepVerification(step_index=step_index, text=text, status=status, checks=checks)


def _extract_boundary_const(
    step_text: str, side: Literal["head", "tail"]
) -> tuple[str, sp.Expr] | None:
    """Adım sonundaki `expr =` veya adım başındaki `expr` sabit ifadesini ayrıştırır."""
    clean = step_text.strip().rstrip(".")
    clean = re.sub(r"\s*=\s*$", "", clean)
    parts = [p.strip() for p in clean.split("=") if p.strip()]
    if not parts:
        return None
    if side == "head":
        if len(parts) == 1:
            target = parts[0]
        elif len(parts) == 2 and re.search(r"\b[Pf]\s*\([^)]*\)\s*$", parts[0]):
            target = parts[1]
        else:
            # Sonraki adım kendi içinde bağımsız bir A = B ara işlemi yapıyorsa bağlama
            return None
    else:
        target = parts[-1]
    if re.search(r"\b[Pf]\s*\([^)]*\)\s*$", target):
        return None
    try:
        c = _extract_Clean_expr(target)
        parsed = parse(c)
        if not parsed.uses_x:
            return target, parsed.value
    except Unsupported:
        pass
    return None


def _extract_labeled_rhs(step_text: str) -> tuple[str, str, sp.Expr] | None:
    """`Toplam: <expr>` veya `P(2/3) = <expr>` adımlarından (etiket, ham, değer) döndürür."""
    clean = step_text.strip().rstrip(".")
    m = re.match(r"^(Toplam\s*:|[Pf]\s*\([^)]+\)\s*=)\s*(.+)$", clean, flags=re.IGNORECASE)
    if not m:
        return None
    label = re.sub(r"\s+", "", m.group(1)).lower()
    rest = m.group(2).strip().rstrip("=").strip()
    # Eğer sağ tarafta zaten `=` zinciri varsa verify_single_step onu denetler; tek ifade ise al
    if "=" in rest:
        return None
    try:
        c = _extract_Clean_expr(rest)
        parsed = parse(c)
        if not parsed.uses_x:
            return label, rest, parsed.value
    except Unsupported:
        pass
    return None


def verify_solution_steps(steps: list[str]) -> StepsAnalysis:
    """Tüm adımları inceler ve adımlar arası geçişler dahil genel doğrulama özetini çıkarır."""
    verifications = [verify_single_step(s, i + 1) for i, s in enumerate(steps)]

    # Adımlar arası geçiş denetimi:
    # 1) Önceki adım `=` ile bitiyorsa ("-6 + 4 =") ve sonraki adım sabit ifadeyle başlıyorsa
    # 2) Ardışık iki adım aynı "Toplam:" veya "P(...) =" etiketiyle tek bir ifade tanımlıyorsa
    for i in range(len(steps) - 1):
        s_curr = steps[i].strip().rstrip(".")

        if s_curr.endswith("="):
            tail = _extract_boundary_const(steps[i], "tail")
            head = _extract_boundary_const(steps[i + 1], "head")
            if tail is not None and head is not None:
                lhs_raw, lhs_val = tail
                rhs_raw, rhs_val = head
                lhs_compact = re.sub(r"\s+", "", lhs_raw)
                rhs_compact = re.sub(r"\s+", "", rhs_raw)
                is_bare_int = bool(re.fullmatch(r"-?\d+", lhs_compact))
                is_prefix_subsum = len(rhs_compact) < len(lhs_compact) and lhs_compact.startswith(
                    rhs_compact
                )
                if not is_bare_int and not is_prefix_subsum:
                    is_valid = bool(sp.simplify(lhs_val - rhs_val) == 0)
                    chk = EqualityCheck(
                        lhs=lhs_raw,
                        rhs=rhs_raw,
                        lhs_val=str(lhs_val),
                        rhs_val=str(rhs_val),
                        is_valid=is_valid,
                        op="=",
                    )
                    v_next = verifications[i + 1]
                    v_next.checks.append(chk)
                    if not is_valid:
                        v_next.status = "calculation_error"
                    elif v_next.status in ("text_only", "unparsed"):
                        v_next.status = "verified"
                    continue

        lbl_curr = _extract_labeled_rhs(steps[i])
        lbl_next = _extract_labeled_rhs(steps[i + 1])
        if lbl_curr is not None and lbl_next is not None and lbl_curr[0] == lbl_next[0]:
            _, lhs_raw, lhs_val = lbl_curr
            _, rhs_raw, rhs_val = lbl_next
            is_valid = bool(sp.simplify(lhs_val - rhs_val) == 0)
            chk = EqualityCheck(
                lhs=lhs_raw,
                rhs=rhs_raw,
                lhs_val=str(lhs_val),
                rhs_val=str(rhs_val),
                is_valid=is_valid,
                op="=",
            )
            v_next = verifications[i + 1]
            v_next.checks.append(chk)
            if not is_valid:
                v_next.status = "calculation_error"
            elif v_next.status in ("text_only", "unparsed"):
                v_next.status = "verified"

    verified_count = sum(1 for v in verifications if v.status == "verified")
    error_count = sum(
        1 for v in verifications if v.status in ("calculation_error", "inequality_error")
    )
    return StepsAnalysis(
        total_steps=len(steps),
        verified_steps=verified_count,
        error_steps=error_count,
        has_calculation_error=error_count > 0,
        steps=verifications,
    )
