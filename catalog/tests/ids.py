"""기능 ID · 테스트 ID 검사의 공통 로직. test_2_ids.py · test_3_ids.py가 함께 쓴다.

형식과 규칙은 CLAUDE.md 「이름 규칙」, 매핑은 notes/FEATURE_MAP.md.
문제 번호를 가리지 않고 모든 테스트(화면 열림 테스트 포함)에 같은 기준을 쓴다. ID 검사 자신(test_*_ids)만 뺀다.
"""

import ast
import re
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
FEATURE_MAP = APP / "notes" / "FEATURE_MAP.md"
APPS = ("catalog", "reservations")
NO_NUMBER = "번호 없음"  # 검증 기준에 없는 테스트(화면 열림)

DOMAIN = r"(?:CATALOG|PRICING|PICKUP|COMMON)"
F_ID = re.compile(rf"F-{DOMAIN}-\d{{3}}")
T_ID = re.compile(rf"T-{DOMAIN}-\d{{3}}-(?:FUNC|REG|INT|PERF)-\d{{3}}")
FEATURE_LINE = re.compile(r"# 기능: (?P<name>.+) \((?P<number>[^()]*)\) · (?P<feature>\S+) · (?P<test>\S+)")
CASE_LINE = re.compile(r"# 경우: (?P<case>.*\S\s*→\s*\S.*)")
NUMBER_IN_NAME = re.compile(r"test_([a-z]+\d*)_")  # harness와 같은 꼴: test_r4_… → R4


def map_rows(text):
    """「기능 ID」로 시작하는 표의 행: [(기능 ID, 기능, 테스트 칸, 검증 기준 번호)]."""
    rows, inside = [], False
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            inside = False
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells[0] == "기능 ID":
            inside = True
        elif inside and not set(cells[0]) <= set("-: "):
            cells += [""] * (5 - len(cells))
            rows.append((cells[0], cells[1], cells[3], cells[4]))
    return rows


def collect_tests():
    """{테스트 라벨: 바로 위에 이어진 주석 줄 목록}."""
    found = {}
    for app in APPS:
        for file in sorted((APP / app / "tests").glob("test_*.py")):
            if file.stem.endswith("_ids"):
                continue
            source = file.read_text(encoding="utf-8")
            lines = source.splitlines()
            for cls in [n for n in ast.parse(source).body if isinstance(n, ast.ClassDef)]:
                for node in cls.body:
                    if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                        index = (node.decorator_list[0].lineno if node.decorator_list else node.lineno) - 2
                        block = []
                        while index >= 0 and lines[index].strip().startswith("#"):
                            block.insert(0, lines[index].strip())
                            index -= 1
                        found[f"{app}.tests.{file.stem}.{cls.name}.{node.name}"] = block
    return found


def duplicates(values):
    return [value for value, count in Counter(values).items() if count > 1]


def read_map(rows):
    """매핑 행에서 {라벨: {name, number, feature, test, case}}와 형식 · 중복 오류를 만든다."""
    errors, mapped, test_ids, labels = [], {}, [], []
    for feature_id, name, cell, number in rows:
        if not F_ID.fullmatch(feature_id):
            errors.append(f"기능 ID 형식: {feature_id}")
        for entry in filter(None, (part.strip() for part in cell.split("<br>"))):
            test_id, arrow, rest = (part.strip() for part in entry.partition("→"))
            label, paren, case = rest.partition(" (")
            if not arrow or not paren or not case.endswith(")"):
                errors.append(f"{feature_id}: 「ID → 이름 (경우 → 정답)」 꼴이 아니다: {entry}")
                continue
            if not T_ID.fullmatch(test_id):
                errors.append(f"테스트 ID 형식: {test_id}")
            elif test_id.split("-")[1:3] != feature_id.split("-")[1:3]:
                errors.append(f"{feature_id} 행의 테스트 ID가 다른 기능의 번호다: {test_id}")
            if label.split(".")[0] not in APPS:
                errors.append(f"매핑의 테스트 이름이 앱 이름으로 시작하지 않는다: {label}")
            found = NUMBER_IN_NAME.match(label.rsplit(".", 1)[-1])
            if number != NO_NUMBER and (not found or found[1].upper() != number):
                errors.append(f"{feature_id}: 함수 이름의 번호가 검증 기준 번호 {number}와 다르다: {label}")
            test_ids.append(test_id)
            labels.append(label)
            mapped[label] = {"name": name, "number": number, "feature": feature_id, "test": test_id, "case": case[:-1]}

    errors += [f"매핑에 기능 ID가 두 번: {i}" for i in duplicates(row[0] for row in rows)]
    errors += [f"매핑에 테스트 ID가 두 번: {i}" for i in duplicates(test_ids)]
    errors += [f"매핑에 테스트가 두 번: {i}" for i in duplicates(labels)]
    return mapped, errors


def compare(label, block, expected):
    """테스트 위 두 줄(기능 · 경우)이 매핑의 그 항목과 같은지."""
    feature = FEATURE_LINE.fullmatch(block[-2]) if len(block) >= 2 else None
    case = CASE_LINE.fullmatch(block[-1]) if block else None
    if not case:
        return [f"{label}: 바로 위에 「# 경우: 입력 → 정답」 줄이 없다"]
    if not feature:
        return [f"{label}: 「경우」 줄 위에 「# 기능: 이름 (번호) · F-… · T-…」 줄이 없다"]
    written = {**feature.groupdict(), "case": case["case"]}
    errors = [f"{label}: 주석의 ID 형식: {written[key]}"
              for key, pattern in (("feature", F_ID), ("test", T_ID)) if not pattern.fullmatch(written[key])]
    titles = {"name": "기능 이름", "number": "검증 기준 번호", "feature": "기능 ID", "test": "테스트 ID", "case": "경우"}
    errors += [f"{label}: {title}: 주석 「{written[key]}」 ≠ 매핑 「{expected[key]}」"
               for key, title in titles.items() if written[key] != expected[key]]
    return errors


def problems(map_text, tests, app):
    """어긋난 곳의 설명 목록. 형식 · 중복은 전체를, 주석 · 매핑 대조는 app의 테스트만 본다.

    테스트 칸이 빈 행(테스트를 만들기 전)은 대조하지 않는다.
    """
    rows = map_rows(map_text)
    if not rows:
        return ["매핑에서 「기능 ID」 표를 읽지 못했다"]
    mapped, errors = read_map(rows)

    written = [found["test"] for block in tests.values() for line in block if (found := FEATURE_LINE.fullmatch(line))]
    errors += [f"테스트 주석에 테스트 ID가 두 번: {i}" for i in duplicates(written)]
    errors += [f"매핑에 있는 테스트가 없다: {label}" for label in mapped
               if label.startswith(f"{app}.") and label not in tests]

    for label, block in tests.items():
        if not label.startswith(f"{app}."):
            continue
        if label not in mapped:
            errors.append(f"매핑에 없는 테스트: {label}")
        else:
            errors += compare(label, block, mapped[label])
    return errors


def check(app):
    """저장소의 매핑과 테스트 파일로 검사한다."""
    return problems(FEATURE_MAP.read_text(encoding="utf-8"), collect_tests(), app)
