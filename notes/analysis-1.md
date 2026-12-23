# 문제 1 원인 분석 — 상품 목록이 상품 수만큼 느려진다

코드는 고치지 않았다. 근거: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「문제 기록」과 아래 코드.

## 1. 요청을 따라간 순서

1. 주소 `/products/` → `catalog/urls.py:9` → `catalog.views.product_list`
2. 뷰 `catalog/views.py:27-40`: 판매 중인 상품을 `category__display_order`, `name` 순으로 가져온다(`:29`). 관계 데이터(종류 · 재료 · 재고 · 리뷰)를 미리 가져오는 지정이 없다.
3. 템플릿 `templates/catalog/product_list.html:17-28`: 상품 한 줄마다 관계 데이터를 읽는다.
4. 모델 `catalog/models.py:51-72`: `ingredient_names` · `stock_total` · `rating_summary`가 부를 때마다 DB에 묻는다.

## 2. 왜 느린가 — 상품 1개마다 쿼리 5개 (N+1)

| 템플릿 | 부르는 코드 | 상품 1개당 쿼리 |
|---|---|---|
| `product_list.html:20` `product.category.name` | 뷰에 `select_related`가 없다(`views.py:29`) | 1 |
| `product_list.html:23` `product.ingredient_names` | `models.py:54` `self.ingredients.order_by("name")` | 1 |
| `product_list.html:24` `product.stock_total` | `models.py:62` `filter(...).aggregate(...)` | 1 |
| `product_list.html:27` `product.rating_summary` (class 조건) | `models.py:68` `filter(...).aggregate(...)` | 1 |
| `product_list.html:27` `product.rating_summary` (칸 값) | 같은 property를 한 번 더 부른다 | 1 |

행과 무관한 쿼리: 상품 목록 1(`views.py:29`), 종류 필터 1(`views.py:9-13`), 종류를 고르면 종류 조회 1(`views.py:33`).

### 코드로 계산한 값과 잰 값

| 화면 | 상품 수 | 계산 | 잰 값(`measure.py 1 --label repro`) |
|---|---|---|---|
| 케이크 | 20 | 5×20+3 = 103 | 103 |
| 식빵·하드빵 | 120 | 5×120+3 = 603 | 603 |
| 전체 | 600 | 5×600+2 = 3,002 | 3,002 |

케이크 목록의 `?sql=1` 패턴별 횟수도 같다: 리뷰 40(=2×20) · 종류 20 · 재료 20 · 재고 20 · 행과 무관한 것 3.

시간이 상품 수를 따라 느는 주된 까닭이 이 쿼리라는 것은 **추측**이다(쿼리 시간과 화면 그리기 시간을 나눠 재지 않았다).

## 3. 어떻게 고치나

### 방법 A — 뷰에서 계산해 두고 템플릿이 그 값을 읽는다
- 뷰에서 `select_related("category")` + 재고 · 리뷰 합계 `annotate` + 재료 `Prefetch`, 템플릿은 새 이름의 값을 읽는다.
- 바꾸는 파일: `catalog/views.py`, `templates/catalog/product_list.html`. 재료 줄임 · 반올림 규칙을 뷰에 다시 쓰거나 `catalog/models.py`까지 고쳐야 한다(2~3개).
- 장점: DB가 합계를 내서 가져오는 행이 적다. 단점: R3~R5 규칙이 두 곳에 생긴다. 재고와 리뷰를 한 쿼리에 `annotate`하면 조인으로 합계가 부풀 수 있어 서브쿼리가 필요하다.

### 방법 B (추천) — 뷰에서 미리 가져오고, property가 그 결과를 쓴다
- `views.py:29`: `select_related("category")`와 `prefetch_related("ingredients", Prefetch("stocks", queryset=Stock.objects.select_related("store")), "reviews")`
- `models.py`:
  - `ingredient_names`: `self.ingredients.all()`을 받아 파이썬에서 이름순 정렬
  - `stock_total`: `self.stocks.all()` 가운데 `store.is_open`인 것의 수량 합
  - `rating_summary`: `self.reviews.all()` 가운데 숨김이 아닌 것의 합 · 수. `ROUND_HALF_UP` 계산은 그대로
- 바꾸는 파일 2개: `catalog/views.py`, `catalog/models.py`. 템플릿은 그대로다.
- 고친 뒤 예상 쿼리: 전체 5개(상품+종류 조인 1, 재료 1, 재고+매장 1, 리뷰 1, 종류 필터 1), 종류 선택 6개 → G1(8개 이하) 충족 예상.

**B를 고른 까닭**: 바꾸는 파일이 적고, 업무 규칙 계산이 지금 있는 자리(모델)에 그대로 남고, 템플릿을 건드리지 않아 화면 형식이 바뀔 여지가 작다.

### B에서 조심할 것
- property 안에서 `.all()`이 아니라 `.filter()` · `.order_by()` · `.aggregate()`를 쓰면 미리 가져온 것을 버리고 다시 묻는다.
- 휴업 매장 제외(R4)와 숨김 리뷰 제외(R5)가 파이썬 조건으로 옮겨 간다. 빠뜨리면 값이 틀린다.
- 반올림은 `Decimal` + `ROUND_HALF_UP`을 유지한다(`round()`는 R5와 다르다).
- 재료 정렬을 파이썬 `sorted`로 바꿔도 한글 음절 순서는 지금의 SQLite 정렬과 같다.
- 리뷰 · 재고 행을 메모리로 가져오므로 리뷰가 많아지면 그만큼 읽는 양이 는다. 쿼리 수는 고정되지만 화면에 600줄을 그리는 시간은 상품 수에 따라 여전히 는다. 완료 조건의 「시간이 함께 늘지 않는다」는 고친 뒤 측정으로 확인해야 한다.
- 페이지 나누기(제약 1) · 화면 저장(제약 2)은 쓰지 않는다. 미리 가져오기는 요청 한 번 안에서만 유효해 R7에 맞는다.

## 4. 영향 범위

| 바꿀 코드 | 함께 바뀌는 화면과 기능 |
|---|---|
| `views.py:product_list` | 상품 목록 전체: R1 · R2 · R3 · R4 · R5 · R7, 종류 필터, 제목의 「N개」, 없는 종류 404 |
| `models.py:ingredient_names` | 상품 목록의 주요 재료(R3) — 쓰는 곳은 `product_list.html:23`뿐 |
| `models.py:stock_total` | 상품 목록의 재고 · 품절(R4 · R7) — 쓰는 곳은 `product_list.html:24`뿐 |
| `models.py:rating_summary` | 상품 목록의 평균 별점(R5 · R7), **상품 상세의 리뷰 제목 옆 평균 별점**(`product_detail.html:21`) |

- 영향 없음: 홈(`category_nav`는 그대로), 상품 상세의 재료 · 매장별 재고(`shop_views.py:24-26`이 직접 가져온다), 장바구니 · 주문, 픽업 예약(자기 조회를 쓴다, `reservations/views.py:21`).
- 같은 화면이지만 바꾸지 않는 것: 정가, 회원가 칸(요청 2), 상세로 가는 링크(R6, 템플릿 그대로).

## 5. 수정 파일 · 건드리지 않을 파일

- 수정: `catalog/views.py`, `catalog/models.py`
- 건드리지 않음: `templates/`, `catalog/shop_views.py`, `catalog/context_processors.py`, `catalog/templatetags/`, `reservations/`, `catalog/seeding.py`, `bakery/`, `docs/`, `harness/`

## 6. 체크리스트에 더 적을 기능

`notes/keep-1.md`에는 지금 「재고가 없으면 품절」 한 줄만 있다. 영향을 받는데 빠진 기능: 판매 중지 상품 숨김(R1), 정렬 순서(R2), 재료 3개와 「외 N개」(R3), 휴업 매장 재고 제외(R4), 숨김 리뷰를 뺀 별점과 반올림 · 「리뷰 없음」(R5), 상세 링크(R6), 다음 요청에 바로 반영(R7), 종류 필터, 「N개」 표시, 상품 상세의 평균 별점.
