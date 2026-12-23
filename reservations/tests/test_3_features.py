"""문제 3 회귀 테스트: 픽업 예약에서 고치기 전후에 바뀌면 안 되는 기능.

지금 = 2026-12-01(화) 14:00(서울). 본점 08:00~20:00, 월요일 휴무, 호두 깜빠뉴 하루 한도 12개.
픽업 날짜는 화~토로 잡는다(월 · 일의 휴무 판단은 재현 테스트 C1이 맡는다).
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts

LEAD = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
HOURS = "픽업 시각은 08:00~19:30 사이여야 합니다."
DAYS = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
QUANTITY = "한 번에 1~10개까지 예약할 수 있습니다."
OVER = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 {}개)."


class PickupFeaturesTest(TestCase):
    def setUp(self):
        clock = frozen_now("2026-12-01 14:00")
        clock.__enter__()
        self.addCleanup(clock.__exit__, None, None, None)
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        category = make_category("식빵", "bread")
        self.walnut = make_product("호두 깜빠뉴", category, slug="walnut-campagne")
        self.milk = make_product("우유 식빵", category, slug="milk-loaf")  # 한도 행 없음 → 20개
        self.capacity = DailyCapacity.objects.create(store=self.store, product=self.walnut, daily_limit=12)

    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    # 경우: 12-02(수) 11:00, 2개 → 「예약 완료」, 예약 1건 · 알림 1건
    def test_ok_reservation_saved_with_notification(self):
        for date, time, quantity in [("2026-12-02", "11:00", 2)]:
            with self.subTest(date=date, time=time, quantity=quantity):
                before = saved_counts()  # Given
                result = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)  # When
                after = saved_counts()
                seen = "예약 완료" if result["ok"] else result["message"]
                saved = (after["reservations"] - before["reservations"], after["notifications"] - before["notifications"])
                self.assertEqual((seen, saved), ("예약 완료", (1, 1)))  # Then

    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    # 경우: 영업 08:00~20:00, 19:30 · 19:31 · 08:00 · 07:59 → 「예약 완료」 · 「픽업 시각은 08:00~19:30 사이여야 합니다.」 · 「예약 완료」 · 같은 안내
    def test_rp2_pickup_time_within_hours(self):
        for time, expected, count in [("19:30", "예약 완료", 1), ("19:31", HOURS, 0), ("08:00", "예약 완료", 1), ("07:59", HOURS, 0)]:
            with self.subTest(time=time):
                before = saved_counts()["reservations"]  # Given
                result = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-02", time)  # When
                seen = "예약 완료" if result["ok"] else result["message"]
                self.assertEqual((seen, saved_counts()["reservations"] - before), (expected, count))  # Then

    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    # 경우: 지금 14:00, 오늘 16:00 · 15:59 → 「예약 완료」 · 「픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다.」
    def test_rp3_two_hours_lead(self):
        for time, expected, count in [("16:00", "예약 완료", 1), ("15:59", LEAD, 0)]:
            with self.subTest(time=time):
                before = saved_counts()["reservations"]  # Given
                result = reserve(self.client, self.store, "walnut-campagne", 2, "2026-12-01", time)  # When
                seen = "예약 완료" if result["ok"] else result["message"]
                self.assertEqual((seen, saved_counts()["reservations"] - before), (expected, count))  # Then

    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    # 경우: 지금 12-01(화), 12-01 16:00 · 12-08 · 12-09 · 11-30 · 11-28 → 「예약 완료」 · 「예약 완료」 · 「픽업은 오늘부터 7일 이내로만 예약할 수 있습니다.」 · 같은 안내 · 같은 안내
    def test_rp4_within_seven_days(self):
        rows = [("2026-12-01", "16:00", "예약 완료", 1), ("2026-12-08", "11:00", "예약 완료", 1),
                ("2026-12-09", "11:00", DAYS, 0), ("2026-11-30", "11:00", DAYS, 0),
                ("2026-11-28", "11:00", DAYS, 0)]
        for date, time, expected, count in rows:
            with self.subTest(date=date):
                before = saved_counts()["reservations"]  # Given
                result = reserve(self.client, self.store, "walnut-campagne", 2, date, time)  # When
                seen = "예약 완료" if result["ok"] else result["message"]
                self.assertEqual((seen, saved_counts()["reservations"] - before), (expected, count))  # Then

    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    # 경우: 1개 · 10개 · 0개 · 11개 → 「예약 완료」 · 「예약 완료」 · 「한 번에 1~10개까지 예약할 수 있습니다.」 · 같은 안내
    def test_rp5_quantity_range(self):
        for quantity, expected, count in [(1, "예약 완료", 1), (10, "예약 완료", 1), (0, QUANTITY, 0), (11, QUANTITY, 0)]:
            with self.subTest(quantity=quantity):
                Reservation.objects.all().delete()  # Given
                result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "11:00")  # When
                seen = "예약 완료" if result["ok"] else result["message"]
                self.assertEqual((seen, saved_counts()["reservations"]), (expected, count))  # Then

    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    # 경우: 한도 12개, 같은 시각 10개 뒤 2개 · 3개 / 다른 날 · 다른 매장 · 다른 상품 10개 뒤 10개 / 한도 없는 상품 10개 뒤 10개, 20개 뒤 1개 → 「예약 완료」 · 「남은 수량 2개」 / 모두 「예약 완료」 / 「예약 완료」, 「남은 수량 0개」
    def test_rp6_daily_limit_same_time(self):
        other = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=6)
        same = (self.store, "walnut-campagne", "2026-12-02")
        rows = [
            ("같은 시각 딱 채움", [same], "walnut-campagne", 2, "예약 완료", 1),
            ("같은 시각 넘음", [same], "walnut-campagne", 3, OVER.format(2), 0),
            ("다른 날", [(self.store, "walnut-campagne", "2026-12-03")], "walnut-campagne", 10, "예약 완료", 1),
            ("다른 매장", [(other, "walnut-campagne", "2026-12-02")], "walnut-campagne", 10, "예약 완료", 1),
            ("다른 상품", [(self.store, "milk-loaf", "2026-12-02")], "walnut-campagne", 10, "예약 완료", 1),
            ("한도 없는 상품 20개까지", [(self.store, "milk-loaf", "2026-12-02")], "milk-loaf", 10, "예약 완료", 1),
            ("한도 없는 상품 21개째", [(self.store, "milk-loaf", "2026-12-02")] * 2, "milk-loaf", 1, OVER.format(0), 0),
        ]
        for name, earlier, slug, quantity, expected, count in rows:
            with self.subTest(name):
                Reservation.objects.all().delete()  # Given
                for store, earlier_slug, date in earlier:
                    self.assertTrue(reserve(self.client, store, earlier_slug, 10, date, "11:00")["ok"])
                before = saved_counts()["reservations"]
                result = reserve(self.client, self.store, slug, quantity, "2026-12-02", "11:00")  # When
                seen = "예약 완료" if result["ok"] else result["message"]
                self.assertEqual((seen, saved_counts()["reservations"] - before), (expected, count))  # Then

    # 기능: 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 (PRIO) · F-PICKUP-007 · T-PICKUP-007-FUNC-001
    # 경우: 한도 2개, 11개 · 12-09 07:00 / 11개 · 오늘 07:00 / 3개 · 12-09 07:00 / 3개 · 오늘 07:00 / 3개 · 오늘 15:00 → 수량 안내 / 수량 안내 / 7일 이내 안내 / 영업시간 안내 / 2시간 안내
    def test_prio_highest_priority_message_only(self):
        self.capacity.daily_limit = 2
        self.capacity.save()
        rows = [(11, "2026-12-09", "07:00", QUANTITY), (11, "2026-12-01", "07:00", QUANTITY), (3, "2026-12-09", "07:00", DAYS),
                (3, "2026-12-01", "07:00", HOURS), (3, "2026-12-01", "15:00", LEAD)]
        for quantity, date, time, expected in rows:
            with self.subTest(quantity=quantity, date=date, time=time):
                before = saved_counts()  # Given
                result = reserve(self.client, self.store, "walnut-campagne", quantity, date, time)  # When
                self.assertEqual((result["message"], saved_counts()), (expected, before))  # Then
