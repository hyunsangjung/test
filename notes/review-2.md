**결론:** 필수 수정은 없습니다. 바뀐 앱 파일은 승인한 3개 안에 있고, 회귀 4/4 · 재현 3/3이 통과하며, 완료 조건 두 가지를 모두 채웠습니다.

**확인한 결과**

검사 명령은 `.\.venv\Scripts\python.exe harness\check.py 2 --label after`이고 한 번 돌렸습니다. 출력의 요약 줄은 다음과 같습니다.

```
[영향 범위] 바꿀 코드 6곳 → 영향을 받는 기능 6개 · 그중 테스트가 없는 기능 0개
[회귀 테스트] 4개 중 4개 통과
[재현 테스트] 3개 중 3개 통과
[그 밖의 테스트] test_2_ids.py — 3개 중 3개 통과
[범위] 통과 — baseline-2 뒤 수정 파일 3개 중 3개 바뀜 · 범위 밖 0개 · 테스트와 검증 도구 그대로
```

| 확인 | 결과 | 근거 (파일:줄 또는 명령 출력) |
|---|---|---|
| 수정 파일 범위 | 지킴. 앱 코드는 승인한 3개만 바뀌었고, 그 밖에는 `notes/FEATURE_MAP.md`만 바뀜 | `git status --short -uall`, `[범위] 통과`, `D:\lab\module\app\harness\CONTRACT-2.md:36` |
| 테스트 · 검증 도구 | 베이스라인 그대로. 새로 생긴 파일 없음 | `git status`, `[범위]` 줄 |
| 일반 등급에는 정가 (P1) | 통과 | `일반 등급에는 모든 화면에서 정가가 보인다 (P1 · 테스트 1개)` |
| 골드 회원가, 10원 미만 버림 (P2) | 통과 | `골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2 · 테스트 1개)` |
| 줄 금액 · 합계 (P3) | 통과 | `줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3 · 테스트 1개)` |
| 헤더 배너 할인율 (P4) | 통과 | `헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4 · 테스트 1개)` |
| 머리글의 회원 등급 선택 | 전용 테스트 없음. 선택 폼과 `set_tier`는 바뀌지 않았고, 다른 테스트의 등급 선택 요청이 이 코드를 실행함 | `D:\lab\module\app\templates\partials\header_extra.html:2-10`, `D:\lab\module\app\catalog\shop_views.py:26-32` |
| 완료 조건 1: 모든 화면이 P1~P4대로 같음 | 충족 | 장바구니 단가 3,920원 → 3,910원, 합계 7,820원, 주문 7,820원 (C1 통과) |
| 완료 조건 2: 설정 한 곳만 바꾸면 다섯 화면이 따라감 | 충족 | `설정 반영 화면 5/5`, `설정 참조 1곳`, `하드코딩 0곳` |
| 제약 1 · 2 | 지킴. 설정은 `discount_rate`에서만 읽고, 끝자리 버림은 `member_price`에만 있음 | `D:\lab\module\app\catalog\templatetags\member.py:17`, `:26` |
| 제약 3 · 4 | 지킴. 설정값은 `gold: 10` 그대로이고, 금액 형식과 화면 구성도 그대로 | `D:\lab\module\app\bakery\settings.py:69`, diff |
| 테스트만 통과시키는 코드 | 없음. 상품이나 금액에 맞춘 분기 · 상수가 없음. `tier == "basic"` 분기는 규칙 P1에 해당 | `D:\lab\module\app\catalog\templatetags\member.py:23-26` |

**지적**

필수 수정: **없음**

| 구분 | 파일:줄 | 문제 | 고칠 방법 |
|---|---|---|---|
| 참고 | `D:\lab\module\app\templates\partials\header_extra.html:11` | 배너는 픽업 예약 · 예약 완료 화면에도 나오지만, 문제 2 테스트는 골드 상태의 이 두 화면을 열지 않습니다. 코드상으로는 두 화면 모두 `render(request, …)`와 `base.html`을 써서 정상일 것으로 봅니다(추측: 화면을 직접 열지는 않았습니다). | 골드 등급으로 `/reservations/` 쪽 화면을 한 번 열어 배너를 확인합니다. |
| 참고 | 해당 없음 | `check.py all`과 뮤테이션은 돌리지 않았습니다. 다른 문제의 테스트까지 통과하는지는 확인하지 못했습니다. | 부른 쪽에서 `check.py all`로 마무리합니다. |

검사를 돌리면서 측정 기록 `D:\lab\module\app\harness\results\2\measure-after.json`이 저장됐습니다. 그 밖의 파일은 만들거나 고치지 않았습니다.

---

## 두 번째 리뷰 (`code-review` 절차 · 범위 `baseline-2..fixed-2`)

**결론:** 문제 2(`baseline-2..fixed-2`, 커밋 `295c515` 하나)는 Standards · Spec 모두 필수 수정이 없고, Standards 참고 4건만 있습니다.

### Standards

| 구분 | 파일:줄 | 문제(근거) | 고칠 방법 |
|---|---|---|---|
| 참고 | `notes/FEATURE_MAP.md:21`, `:23`, `:25` | F-PRICING-001 · 003 · 005의 코드 칸에 `member.py:discount_rate`가 없습니다. 세 기능의 테스트는 골드 경로를 지나고, 골드의 `member_price`는 `discount_rate`를 부릅니다. 근거는 CLAUDE.md 매핑 유지 규칙 「매핑 구조를 추적해서 … 항상 업데이트」입니다. 같은 파일이 이미 행에 있어 파일 단위 선별 결과는 달라지지 않습니다. | 세 행에 `catalog/templatetags/member.py:discount_rate` (공용)를 더합니다. |
| 참고 | `catalog/shop_views.py:7`, `catalog/templatetags/member.py:1` | smell (possible Divergent Change / Mysterious Name): 업무 계산(할인율 · 회원가)이 `templatetags` 모듈에 있고 뷰가 거기서 import합니다. 모듈 이름만 보면 가격 계산 자리로 보이지 않습니다. 원인 분석 추천안이 바꾸는 파일 수를 줄이려고 고른 방법입니다. | 계산이 더 늘면 `catalog/pricing.py`로 옮기고 필터는 감싸기만 합니다. |
| 참고 | `catalog/templatetags/member.py:23` | smell (possible Primitive Obsession): 등급 문자열 `"basic"` 비교가 하나 늘었습니다. 같은 판단이 `shop_views.py`의 `show_member_price`와 `context_processors.py`의 `tier != "basic"`에도 있습니다. | 등급 판단을 한 곳의 상수나 함수로 모읍니다. 지금 등급이 둘이라 급하지 않습니다. |
| 참고 | `catalog/shop_views.py:59-64`, `:78-85` | smell (possible Duplicated Code): 장바구니와 주문이 「단가 → 줄 금액 → 합계」 루프를 각각 갖고 있습니다. 원래 있던 구조이고, 이번 diff가 두 곳의 단가 줄을 같은 모양으로 바꿨습니다. | 줄 목록을 만드는 함수 하나를 두 뷰가 함께 씁니다. |

### Spec

없음.

정적으로 확인한 내용입니다.
- **P1:** `member_price`는 일반 등급이면 정가를 그대로 돌려줍니다(`member.py:23-24`).
- **P2 · P3:** 목록 필터와 상세 · 장바구니 · 주문이 모두 `member_price`를 씁니다. 줄 금액은 단가 × 수량, 합계는 줄 금액의 합입니다.
- **P4 · 완료 조건:** 배너는 `discount_rate`로 설정을 읽습니다. `header_extra.html`은 `templates/base.html:57`에서 include되어 모든 화면에 적용됩니다.
- **제약 1~4:** `MEMBER_DISCOUNT_RATES` 참조는 `member.py:17` 한 곳입니다. 뷰 · 템플릿에 `0.9` · `10%` · 끝자리 처리는 남아 있지 않습니다. `bakery/settings.py`는 바뀌지 않았고 금액 표시 형식과 화면 구성도 그대로입니다.
- **범위:** 앱 코드 변경은 추천안의 수정 파일 3개뿐이고, 테스트와 `harness/`는 diff에 없습니다.
- **다른 영향:** 바뀐 함수의 다른 사용처는 저장소 검색에서 나오지 않았습니다.

테스트 · `check.py` · 화면은 실행하지 않았습니다. 따라서 테스트 통과와 15%에서 다섯 화면이 모두 따라가는지(G1)는 코드를 읽고 판단한 **추측**입니다.

### 축별 요약
- **Standards:** 4건(필수 수정 0, 참고 4). 가장 큰 문제는 `FEATURE_MAP.md`의 PRICING-001 · 003 · 005 행에 `discount_rate`가 빠진 것입니다.
- **Spec:** 0건. 가장 큰 문제는 없습니다.
