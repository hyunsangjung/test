"""문제 2 담당의 ID 검사: catalog 테스트와 매핑(notes/FEATURE_MAP.md)이 어긋나지 않는지 본다."""

from django.test import SimpleTestCase

from catalog.tests import ids

LABEL = "catalog.tests.test_1_features.T.test_p1_x"
NAME, FEATURE, TEST, CASE = "예시 「N개」(표시)", "F-PRICING-001", "T-PRICING-001-FUNC-001", "정가 4,350원(골드) → 「3,910원」"


def table(*rows):
    return "\n".join(["| 기능 ID | 기능 | 코드 | 테스트 | 번호 |", "|---|---|---|---|---|", *rows])


def row(*entries, feature=FEATURE, number="P1"):
    return f"| {feature} | {NAME} | 코드 | {'<br>'.join(entries)} | {number} |"


def entry(test=TEST, label=LABEL, case=CASE):
    return f"{test} → {label} ({case})"


def comment(name=NAME, number="P1", feature=FEATURE, test=TEST, case=CASE):
    return [f"# 기능: {name} ({number}) · {feature} · {test}", f"# 경우: {case}"]


class IdCheckTest(SimpleTestCase):
    # 매핑과 catalog 테스트의 ID · 경우가 맞는다
    def test_catalog_ids_match_map(self):
        self.assertEqual(ids.check("catalog"), [])

    # 맞게 쓴 것은 통과한다
    def test_checker_passes_correct_input(self):
        smoke = "catalog.tests.test_smoke.T.test_pages_open"
        smoke_row = row(entry("T-COMMON-001-FUNC-001", smoke), feature="F-COMMON-001", number=ids.NO_NUMBER)
        tests = {
            LABEL: ["# 설명 주석이 위에 더 있어도 된다", *comment()],
            smoke: comment(number=ids.NO_NUMBER, feature="F-COMMON-001", test="T-COMMON-001-FUNC-001"),
        }

        self.assertEqual(ids.problems(table(row(entry()), smoke_row), tests, "catalog"), [])
        # 테스트 칸이 빈 행은 건너뛴다
        self.assertEqual(ids.problems(table(row()), {}, "catalog"), [])

    # 검사가 잘못을 실제로 잡는다
    def test_checker_reports_mistakes(self):
        good = table(row(entry()))
        tests = {LABEL: comment()}
        other = "catalog.tests.test_1_features.T.test_p1_y"
        cases = {
            "기능 ID 형식": (table(row(feature="F-PRICE-1")), {}),
            "테스트 ID 형식": (table(row(entry("T-PRICING-001-UNIT-001"))), tests),
            "다른 기능의 번호": (table(row(entry("T-PRICING-002-FUNC-001"))), tests),
            "기능 ID가 두 번": (table(row(), row()), {}),
            "테스트 ID가 두 번": (table(row(entry(), entry(label=other))), tests),
            "주석에 테스트 ID가 두 번": (good, {LABEL: comment(), other: comment()}),
            "(경우 → 정답)」 꼴이 아니다": (table(row(f"{TEST} → {LABEL}")), tests),
            "함수 이름의 번호": (table(row(entry(), number="P2")), tests),
            "있는 테스트가 없다": (good, {}),
            "매핑에 없는 테스트": (table(row()), tests),
            "「# 경우: 입력 → 정답」 줄이 없다": (good, {LABEL: comment()[:1]}),
            "줄이 없다": (good, {LABEL: []}),
            "「# 기능: 이름": (good, {LABEL: comment()[1:]}),
            "기능 이름: 주석": (good, {LABEL: comment(name="다른 이름")}),
            "검증 기준 번호: 주석": (good, {LABEL: comment(number="P2")}),
            "기능 ID: 주석": (good, {LABEL: comment(feature="F-PRICING-002")}),
            "테스트 ID: 주석": (good, {LABEL: comment(test="T-PRICING-001-FUNC-002")}),
            "경우: 주석": (good, {LABEL: comment(case="4,350원 → 「4,350원」")}),
            "주석의 ID 형식": (good, {LABEL: comment(feature="F-PRICING-1")}),
        }
        for expected, (map_text, found) in cases.items():
            with self.subTest(expected):
                self.assertIn(expected, " / ".join(ids.problems(map_text, found, "catalog")))
