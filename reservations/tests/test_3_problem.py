"""문제 3 재현 테스트: 고치기 전에는 실패하고, 고친 뒤에는 통과한다.

지금 = 2026-12-01(화) 14:00(서울). 본점 08:00~20:00, 월요일 휴무, 호두 깜빠뉴 하루 한도 12개.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity, Reservation
from reservations.tests.flow import frozen_now, make_pickup_store, reserve, saved_counts


class PickupProblemTest(TestCase):
    def setUp(self):
        clock = frozen_now("2026-12-01 14:00")
        clock.__enter__()
        self.addCleanup(clock.__exit__, None, None, None)
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)
        walnut = make_product("호두 깜빠뉴", make_category("식빵", "bread"), slug="walnut-campagne")
        DailyCapacity.objects.create(store=self.store, product=walnut, daily_limit=12)

    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    # 경우: 본점(월 휴무) 12-07(월) 11:00 · 12-06(일) 11:00 · 12-07 07:00 · 12-07 11개 · 12-14(월), 강남점(일 휴무) 12-06(일) → 「선택한 날(월요일)은 본점 휴무일입니다.」 · 「예약 완료」 · 월요일 휴무 안내 · 수량 안내 · 7일 이내 안내 · 「선택한 날(일요일)은 강남점 휴무일입니다.」
    def test_c1_closed_weekday(self):
        gangnam = make_pickup_store("강남점", opens=8, closes=20, closed_weekday=6)
        monday = "선택한 날(월요일)은 본점 휴무일입니다."
        rows = [
            (self.store, 2, "2026-12-07", "11:00", monday, 0),
            (self.store, 2, "2026-12-06", "11:00", "예약 완료", 1),
            (self.store, 2, "2026-12-07", "07:00", monday, 0),
            (self.store, 11, "2026-12-07", "11:00", "한 번에 1~10개까지 예약할 수 있습니다.", 0),
            (self.store, 2, "2026-12-14", "11:00", "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다.", 0),
            (gangnam, 2, "2026-12-06", "11:00", "선택한 날(일요일)은 강남점 휴무일입니다.", 0),
        ]
        for store, quantity, date, time, expected, count in rows:
            with self.subTest(store=store.name, quantity=quantity, date=date, time=time):
                before = saved_counts()["reservations"]  # Given
                result = reserve(self.client, store, "walnut-campagne", quantity, date, time)  # When
                seen = "예약 완료" if result["ok"] else result["message"]
                self.assertEqual((seen, saved_counts()["reservations"] - before), (expected, count))  # Then

    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    # 경우: 한도 12개, 11:00에 10개 뒤 12:00에 3개 · 2개, 08:00에 10개 뒤 12:00에 3개 → 「남은 수량 2개」 · 「예약 완료」 · 「남은 수량 2개」
    def test_c2_daily_limit_counts_whole_day(self):
        over = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."
        for earlier, quantity, expected, count in [("11:00", 3, over, 0), ("11:00", 2, "예약 완료", 1), ("08:00", 3, over, 0)]:
            with self.subTest(earlier=earlier, quantity=quantity):
                Reservation.objects.all().delete()  # Given
                self.assertTrue(reserve(self.client, self.store, "walnut-campagne", 10, "2026-12-02", earlier)["ok"])
                result = reserve(self.client, self.store, "walnut-campagne", quantity, "2026-12-02", "12:00")  # When
                seen = "예약 완료" if result["ok"] else result["message"]
                self.assertEqual((seen, saved_counts()["reservations"] - 1), (expected, count))  # Then
