# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

코드는 고치지 않았다. 근거: `docs/request-2.md` · `docs/rules-2.md` · `notes/problems.md` 「요청 2」 · `harness/CONTRACT-2.md` 「문제 기록」 · `harness/results/2/measure-repro.json`과 아래 코드.

## 1. 요청을 따라간 순서

1. 모든 화면: `catalog/context_processors.py:6-13`이 세션의 회원 등급을 넘기고, `templates/base.html:57`이 `partials/header_extra.html`을 넣는다. 배너는 `header_extra.html:11`에 「골드 회원 10% 할인」이 글자로 적혀 있다.
2. 목록 `/products/` → `catalog/urls.py:9` → `views.product_list` → `product_list.html:22`의 `member_price` 필터 → `templatetags/member.py:14-18`
3. 상세 `/products/<slug>/` → `urls.py:10` → `shop_views.product_detail`(`shop_views.py:14-28`) → `product_detail.html:9`
4. 장바구니 `/cart/` → `urls.py:12` → `shop_views.cart_view`(`:59-75`) → `cart.html:13-20`
5. 주문 `POST /order/` → `urls.py:15` → `shop_views.order_create`(`:79-101`)가 `OrderLine` · `Order`에 금액을 저장 → 주문 완료 `order_complete`(`:104-106`)는 저장된 값을 보여 준다.

## 2. 원인 — 같은 회원가를 네 군데에서 세 가지 식으로 계산한다

| 화면 | 식(파일:줄) | 4,350원 계산 | 설정을 읽나 | 화면에서 본 값 |
|---|---|---|---|---|
| 목록 | `member.py:16-18` 정수 나눗셈 뒤 10원 미만 버림 | 3915 → 3,910 | 읽는다 | 3,910 |
| 상세 | `shop_views.py:17-19` 같은 식 | 3915 → 3,910 | 읽는다 | 3,910 |
| 장바구니 | `shop_views.py:70` `0.9` 곱한 뒤 10원 단위 반올림(`ROUND_HALF_UP`) | 3915.0 → 3,920, ×2 = 7,840 | 안 읽는다 | 3,920 / 7,840 |
| 주문 | `shop_views.py:92` `0.9` 곱한 뒤 `// 10 * 10` | 3,910, ×2 = 7,820 | 안 읽는다 | 3,910 / 7,820 |
| 배너 | `header_extra.html:11` 글자 `10%` | — | 안 읽는다 | 10% |

- 장바구니만 다른 까닭은 반올림이다. 할인한 값의 10원 아래가 5원 이상인 상품에서 어긋나고(4,350원 → 3,915), 그렇지 않은 상품(5,000원 → 4,500, 2,990원 → 2,691)은 같게 보인다.
- 10%에서 주문과 배너가 맞는 것은 적어 둔 숫자가 지금 설정과 같아서다.

### 할인율을 15%로 덮어쓴 값(`measure-repro.json`)

| 화면 | 규칙 값 | 지금 코드 |
|---|---|---|
| 목록 · 상세 | 3,690원 | 3,690원 |
| 장바구니 | 3,690원 | 3,920원 |
| 주문 | 3,690원 | 3,910원 |
| 배너 | 15% | 10% |

지금 15%로 바꾸려면 4곳을 고쳐야 한다: `bakery/settings.py:69`, `shop_views.py:70`, `shop_views.py:92`, `header_extra.html:11`.

## 3. 어떻게 고치나

### 방법 A — 새 파일 `catalog/pricing.py`에 계산을 모은다
- `pricing.py`에 `discount_rate` · `member_price`를 두고 `member.py`와 `shop_views.py`가 부른다. 배너의 할인율은 context processor가 넘긴다.
- 바꾸는 파일 5개: `catalog/pricing.py`(새), `catalog/templatetags/member.py`, `catalog/shop_views.py`, `catalog/context_processors.py`, `templates/partials/header_extra.html`
- 장점: 계산이 템플릿 태그 폴더 밖의 도메인 코드에 놓인다. 단점: 바꾸는 파일이 많고, context processor가 모든 화면에서 할인율을 넘긴다.

### 방법 B (추천) — 이미 있는 `member.py`를 단일 계산 자리로 쓴다
- `member.py`: `discount_rate(tier)`(필터, 설정을 읽는 유일한 곳)와 `member_price(price, tier)`(일반은 정가, 골드는 버림)
- `shop_views.py`: 상세 · 장바구니 · 주문이 `member_price`를 부른다. 안 쓰게 되는 `Decimal` · `settings` import를 뺀다.
- `header_extra.html`: `{% load member %}` 뒤 `{{ member_tier|discount_rate }}%`
- 바꾸는 파일 3개. 장점: 적게 바꾼다. 단점: 뷰가 `templatetags` 모듈을 import한다.

**B를 고른 까닭**: 업무 규칙과 제약 사항을 지키면서 바꾸는 파일이 적다.

고친 뒤 예상: 10%에서 장바구니 3,910원 · 7,820원. 15%에서 다섯 화면 모두 3,690원 · 「15% 할인」(5/5). 설정 참조 1곳, 하드코딩 0곳, 15%로 바꿀 곳 1곳.

### B에서 조심할 것
- 일반 등급(할인율 0)에 「10원 미만 버림」을 그대로 적용하면 10원 단위가 아닌 정가가 깎인다(P1 위반). 장바구니 · 주문은 일반 등급도 같은 함수를 거치므로 정가를 그대로 돌려줘야 한다.
- 계산은 정수로 한다. `price * 0.9` 같은 부동소수 계산을 남기지 않는다.
- `header_extra.html`은 `include`되는 파일이라 그 안에 `{% load member %}`가 필요하다.
- 금액 표시 형식과 화면 구성, 배너 문구 꼴은 그대로 둔다(제약 4). 설정값은 바꾸지 않는다(제약 3).
- 이미 저장된 주문 금액은 다시 계산하지 않는다.

## 4. 영향 범위

| 바꿀 코드 | 함께 바뀌는 화면과 기능 |
|---|---|
| `member.py:member_price` | 상품 목록의 회원가 칸, 고친 뒤에는 상세 · 장바구니 · 주문도 (P1 · P2) |
| `shop_views.py:product_detail` | 상품 상세의 정가 · 회원가 (P1 · P2) |
| `shop_views.py:cart_view` | 장바구니 단가 · 줄 금액 · 합계 (P1 · P2 · P3) |
| `shop_views.py:order_create` | 주문 완료 금액과 저장되는 주문 (P1 · P2 · P3) |
| `header_extra.html` · `member.py:discount_rate` | 모든 화면의 할인 배너 (P4) |
| `header_extra.html` | 모든 화면의 회원 등급 선택 (새 기능) |

- 영향 없음: 상품 목록의 다른 칸(`views.py` · `models.py`는 그대로), 홈 본문, 픽업 예약의 접수 규칙(머리글만 함께 쓴다).

## 5. 수정 파일 · 건드리지 않을 파일

- 수정: `catalog/templatetags/member.py`, `catalog/shop_views.py`, `templates/partials/header_extra.html`
- 건드리지 않음: `bakery/settings.py`, `catalog/context_processors.py`, `catalog/views.py`, `catalog/models.py`, `catalog/urls.py`, `templates/catalog/`, `templates/base.html`, `templates/partials/nav_extra.html`, `reservations/`, `templates/reservations/`, `catalog/seeding.py`, `bakery/diagnostics.py`, `docs/`, `harness/`의 `.py`, 제공 테스트 도구

## 6. 체크리스트에 더 적을 기능

3단계에서 확인한 `notes/keep-2.md`에는 P1~P4(`F-PRICING-001~004`)가 있다. 분석 때 「P1 한 줄만 있다」고 적은 것은 지금 파일과 맞지 않아 고쳤다. 검증 기준 번호가 없는 「머리글의 회원 등급 선택」은 체크리스트에 없다.
