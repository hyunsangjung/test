# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

코드는 고치지 않았다. 근거: `docs/request-3.md` · `docs/rules-3.md` · `notes/problems.md` 「요청 3」 · `harness/CONTRACT-3.md` 「문제 기록」 · `harness/results/3/measure-repro.json`과 아래 코드.

## 1. 요청을 따라간 순서

1. 주소 `/reservations/new/` → `bakery/urls.py:5` → `reservations/urls.py:8` → `reservations.views.reservation_new`
2. 뷰 `reservations/views.py:30-35`: 매장 · 상품 · 수량 · 날짜 · 시각을 읽는다. `:41-43`: 지금(서울 시각), 픽업 일시, 매장 픽업 설정.
3. 판단 `:47-70`: 수량 → 날짜 범위 → 휴무 → 영업시간 → 2시간 → 한도 순서(제약 1과 같다).
4. 거절 `:72-75`는 `new.html`, 접수 `:77-84`는 예약 · 알림을 저장하고 `done.html`. 둘 다 `reservations/status.py:daily_status`의 「예약 현황」 표(`_status.html`)를 보여 준다.
5. 모델 `reservations/models.py:8-18`(휴무 요일 0=월), `:21-29`(하루 한도), `:32-37`(예약).

## 2. 원인 — 서로 독립인 두 개

### 원인 1: 요일 번호 기준이 다르다 (`reservations/views.py:51`)
`int(pickup_date.strftime("%w")) == setting.closed_weekday`
- `%w`는 일=0, 월=1 … 토=6. 설정은 월=0 … 일=6(`models.py:9,14`, `seeding.py:11`). 화면의 휴무 표시(`models.py:18`)와 현황 표(`status.py:30`)는 월=0 기준으로 맞게 읽는다.

| 픽업 | `%w` | 본점 설정 | 코드 결과 | 규칙 |
|---|---|---|---|---|
| 12-07(월) | 1 | 0 | 1≠0 → 통과 → 예약 완료 | 거절 |
| 12-06(일) | 0 | 0 | 0=0 → `WEEKDAYS[0]`="월" → 「선택한 날(월요일)은 본점 휴무일입니다.」 | 예약 완료 |

다른 매장도 설정보다 하루 앞 요일을 거절한다(코드로 계산, 화면 확인 안 함).

| 매장 | 설정 휴무 | 지금 거절하는 요일 |
|---|---|---|
| 본점 · 서초 · 분당 · 수원 · 인천 | 월(0) | 일 |
| 강남점 | 일(6) | 토 |
| 판교점 | 화(1) | 월 |
| 일산점 | 수(2) | 화 |

### 원인 2: 하루가 아니라 같은 시각만 더한다 (`reservations/views.py:66`)
`Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at)`
- `pickup_at`은 날짜+시각이다(`:42`). 시각이 다르면 합계에서 빠진다.
- 11:00에 10개: `already`=0, 0+10 ≤ 12 → 접수. 12:00에 10개: `already`=0(11:00 것은 빠짐), 0+10 ≤ 12 → 접수. 그날 합계 20.
- 「예약 현황」 표는 날짜별로 더하므로(`status.py:25-26`) 20 > 12 → 「한도 초과」(`status.py:39`).

### 왜 두 개인가
두 판단은 같은 `elif` 사슬에 있지만 쓰는 값이 다르다(요일 번호 / 조회 조건). 휴무 판단을 통과한 날이면 요일과 상관없이 한도 버그가 나고, 한도와 상관없이(0개 예약 상태에서) 휴무 버그가 난다. 하나를 고쳐도 다른 하나는 남는다(코드 대조, 고쳐서 실행해 보지는 않음).

### 잰 값과 대조 (`measure.py 3 --label repro`)

| 경우 | 코드로 계산 | 잰 값 | 규칙 |
|---|---|---|---|
| 12-07(월) 2개 | 완료 | 완료 | 다름 |
| 12-06(일) 2개 | 휴무 안내 | 휴무 안내 | 다름 |
| 11:00 10개 뒤 12:00 3개 | 0+3 → 완료 | 완료 | 다름 |
| 11:00 10개 뒤 12:00 2개 | 0+2 → 완료 | 완료 | 같음(우연히) |
| 12-03 10개 뒤 12-02 10개 | 0+10 → 완료 | 완료 | 같음 |

## 3. 어떻게 고치나

### 방법 A (추천) — 뷰의 두 줄만 고친다
- `views.py:51`: `pickup_date.weekday() == setting.closed_weekday`
- `views.py:66`: `pickup_at=pickup_at` → `pickup_at__date=pickup_date`
- 바꾸는 파일 1개: `reservations/views.py`
- 장점: 우선순위 · 문구 · 숫자 · 저장 · 알림 코드가 그대로다. 단점: 날짜별 합계 계산이 뷰(DB 조회)와 `status.py`(파이썬 합산) 두 곳에 남는다.
- 고친 뒤 예상: 월요일 거절, 일요일 접수, 12:00 3개는 「남은 수량 2개」, 2개는 접수, 측정 5/5.

### 방법 B — 판단을 공용 함수로 옮긴다
- `PickupSetting`에 휴무 판단 메서드, `status.py`에 날짜 · 매장 · 상품 합계 함수를 두고 뷰와 현황 표가 함께 쓴다.
- 바꾸는 파일 3개: `views.py`, `models.py`, `status.py`
- 장점: 요일 · 날짜 기준이 한 곳. 단점: 지금 맞게 동작하는 현황 표까지 바뀌어 영향이 넓다.

A를 고른 까닭: 바꾸는 파일이 적고 원인에 직접 관련된 줄만 고친다.

### A에서 조심할 것
- 설정값 · seed를 `%w`에 맞춰 바꾸면 안 된다(화면의 휴무 표시가 틀리고 seed는 수정 금지).
- `pickup_at__date`는 `USE_TZ=True`에서 현재 시간대(Asia/Seoul) 날짜로 비교한다. UTC 날짜로 직접 비교하면 09:00 전 픽업이 전날로 잡힌다. 이 앱에서 실행해 확인하지는 않았다(추측: Django 문서의 동작). 테스트에 08:00 예약을 넣어 확인하는 것이 좋다.
- 이미 한도를 넘긴 날은 「남은 수량 0개」로 거절된다(`:70`의 `max`). 저장된 초과 예약과 현황 표의 「한도 초과」는 그대로 남는다.
- `if already + quantity > daily_limit:` 줄의 모양은 유지한다(뮤테이션 `capacity-exact-boundary`가 그 줄을 찾는다). 다른 뮤테이션이 찾는 줄도 A는 건드리지 않는다.
- 동시에 들어온 두 예약이 함께 한도를 넘는 경우는 이번 요청 밖이며 확인하지 않았다(추측).

## 4. 영향 범위

| 바꿀 코드 | 함께 바뀌는 화면과 기능 |
|---|---|
| `views.py:51` 휴무 판단 | 휴무 거절 · 접수(C1), 그 뒤의 영업시간(RP2) · 2시간(RP3) · 접수와 저장 · 알림(OK), 안내 우선순위(PRIO) |
| `views.py:66` 그날 합계 | 하루 한도(C2 · RP6), 접수(OK), 안내 우선순위(PRIO) |
| 두 곳 공통 | 「예약 현황」 표에 쌓이는 내용 |

- 영향 없음: 수량(RP5) · 날짜 범위(RP4) 판단 자체, GET 화면의 기본값, 입력 오류 안내, `status.py`의 계산, 상품 · 장바구니 · 주문 화면.
- 함께 영향받는 다른 주소: 없다.

## 5. 수정 파일 · 건드리지 않을 파일

- 수정: `reservations/views.py`
- 건드리지 않음: `reservations/models.py`, `reservations/status.py`, `reservations/urls.py`, `reservations/seeding.py`, `reservations/migrations/`, `templates/`, `catalog/`, `bakery/`, `docs/`, `harness/`의 검증 도구

## 6. 체크리스트에 더 적을 기능

3단계 뒤 `notes/keep-3.md`에는 OK · RP2 · RP3 · RP6 · PRIO(`F-PICKUP-001~003` · `006` · `007`)가 있다. 7일 이내(RP4), 1~10개(RP5), 「예약 현황」 표는 없다. 회귀 테스트의 픽업 날짜는 화~토로 잡는다.
