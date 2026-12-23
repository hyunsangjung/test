"""문제 2 회원가: 고치기 전후에 모두 통과해야 하는 회귀 테스트 (검증 기준 harness/CONTRACT-2.md 「지킬 기능」)."""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import _rows, _text, screen_prices, set_tier


class MemberPriceFeaturesTest(TestCase):
    def setUp(self):
        self.category = make_category("식빵·하드빵", "bread")

    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    # 경우: 일반 4,350원 2개 / 골드 4,350원 / 일반 2,995원 3개 → 「4,350원」·「8,700원」 / 「3,910원」 / 「2,995원」·「8,985원」·배너 없음
    def test_p1_basic_sees_list_price(self):
        def basic(unit, total):
            return {"list": unit, "detail": unit, "cart_unit": unit, "cart_line": total, "cart_total": total,
                    "order_unit": unit, "order_total": total, "banner": ""}

        rows = [
            (4350, "basic", 2, basic("4,350원", "8,700원")),
            (4350, "gold", 2, {"list": "3,910원", "detail": "3,910원"}),  # 골드 장바구니는 C1이 확인한다
            (2995, "basic", 3, basic("2,995원", "8,985원")),
        ]
        for price, tier, quantity, expected in rows:
            with self.subTest(price=price, tier=tier):
                product = make_product(f"빵 {price}", self.category, price=price)  # Given
                seen = screen_prices(self.client, product.slug, quantity=quantity, tier=tier)  # When
                self.assertEqual({key: seen[key] for key in expected}, expected)  # Then

    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    # 경우: 골드, 정가 4,350원 · 5,000원 → 「3,910원」 · 「4,500원」
    def test_p2_gold_price(self):
        for price, expected in [(4350, "3,910원"), (5000, "4,500원")]:
            with self.subTest(price=price):
                product = make_product(f"빵 {price}", self.category, price=price)  # Given
                seen = screen_prices(self.client, product.slug, tier="gold")  # When
                self.assertEqual((seen["list"], seen["detail"]), (expected, expected))  # Then

    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    # 경우: 골드 주문 3,910원 2개 / 3,910원 2개 + 4,500원 1개 / 골드 장바구니 4,500원 2개 + 2,690원 1개 → 「7,820원」 / 「12,320원」 / 「11,690원」
    def test_p3_line_and_total(self):
        rows = [
            ([(4350, 2)], "order", ["7,820원"], "7,820원"),
            ([(4350, 2), (5000, 1)], "order", ["7,820원", "4,500원"], "12,320원"),
            ([(5000, 2), (2990, 1)], "cart", ["9,000원", "2,690원"], "11,690원"),
        ]
        for items, screen, line_totals, total in rows:
            with self.subTest(items=items, screen=screen):
                # Given
                set_tier(self.client, "gold")
                self.client.post("/cart/clear/")
                for price, quantity in items:
                    product = make_product(f"빵 {price}", self.category, price=price)
                    self.client.post(f"/cart/add/{product.slug}/", {"quantity": quantity})
                # When
                if screen == "order":
                    response = self.client.post("/order/", follow=True)
                else:
                    response = self.client.get("/cart/")
                page = response.content.decode("utf-8")
                # Then
                self.assertEqual([row["line_total"] for row in _rows(page, "data-line")], line_totals)
                self.assertEqual(_text(page, f"{screen}-total"), total)

    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    # 경우: 할인율 10% · 골드 → 「골드 회원 10% 할인」
    def test_p4_banner_rate(self):
        # Given
        product = make_product("빵 4350", self.category, price=4350)
        set_tier(self.client, "gold")
        self.client.post(f"/cart/add/{product.slug}/", {"quantity": 1})
        # When
        pages = [self.client.get(url) for url in ("/", "/products/", f"/products/{product.slug}/", "/cart/")]
        pages.append(self.client.post("/order/", follow=True))
        # Then
        for response in pages:
            with self.subTest(path=response.request["PATH_INFO"]):
                self.assertEqual(_text(response.content.decode("utf-8"), "member-banner"), "골드 회원 10% 할인")
