"""문제 1 상품 목록 — 지킬 기능(회귀 테스트). 고치기 전후에 모두 통과해야 한다."""

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows


class ProductListFeaturesTest(TestCase):
    def setUp(self):
        self.cake = make_category("케이크", "cake", display_order=1)

    def rows(self, url="/products/"):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return read_rows(response.content)

    # 기능: 판매 중인 상품만 목록에 보인다 (R1) · F-CATALOG-001 · T-CATALOG-001-FUNC-001
    # 경우: 판매 중 5개 + 판매 중지 1개 → 5줄만 보이고 판매 중지 상품은 없다
    def test_r1_only_active_products(self):
        for i in range(1, 6):
            make_product(f"판매 {i}", self.cake)
        make_product("중지 상품", self.cake, is_active=False)

        self.assertEqual(names(self.rows()), ["판매 1", "판매 2", "판매 3", "판매 4", "판매 5"])

    # 기능: 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 (R2) · F-CATALOG-002 · T-CATALOG-002-FUNC-001
    # 경우: 우유 식빵 · 호두 롤 · 밤 식빵 · 녹차 롤 순으로 등록 → 녹차 롤, 호두 롤, 밤 식빵, 우유 식빵
    def test_r2_category_order_then_name(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("우유 식빵", bread)
        make_product("호두 롤", self.cake)
        make_product("밤 식빵", bread)
        make_product("녹차 롤", self.cake)

        self.assertEqual(names(self.rows()), ["녹차 롤", "호두 롤", "밤 식빵", "우유 식빵"])

    # 기능: 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 (R3) · F-CATALOG-003 · T-CATALOG-003-FUNC-001
    # 경우: 재료 3 · 4 · 5개(가나다순과 다르게 넣음) → 「밀가루, 버터, 호두」 · 「밀가루, 버터, 설탕 외 1개」 · 「달걀, 밀가루, 버터 외 2개」
    def test_r3_ingredients_sorted_and_shortened(self):
        make_product("재료 셋", self.cake, ingredients=["호두", "버터", "밀가루"])
        make_product("재료 넷", self.cake, ingredients=["호두", "버터", "밀가루", "설탕"])
        make_product("재료 다섯", self.cake, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])

        rows = by_name(self.rows())

        self.assertEqual(rows["재료 셋"]["ingredients"], "밀가루, 버터, 호두")
        self.assertEqual(rows["재료 넷"]["ingredients"], "밀가루, 버터, 설탕 외 1개")
        self.assertEqual(rows["재료 다섯"]["ingredients"], "달걀, 밀가루, 버터 외 2개")

    # 기능: 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 (R4) · F-CATALOG-004 · T-CATALOG-004-FUNC-001
    # 경우: 영업 0 / 영업 1 / 영업 3·4 + 휴업 10 / 휴업만 5 → 「품절」 · 「1개」 · 「7개」 · 「품절」
    def test_r4_stock_of_open_stores_only(self):
        first, second = make_store("본점"), make_store("강남점")
        closed = make_store("수원점", is_open=False)
        make_product("재고 0", self.cake, stocks=[(first, 0)])
        make_product("재고 1", self.cake, stocks=[(first, 1)])
        # 리뷰를 함께 둔다: 재고와 리뷰를 한 번에 조인하면 합계가 리뷰 수만큼 부풀려진다
        make_product("합산", self.cake, stocks=[(first, 3), (second, 4), (closed, 10)], reviews=[4, 5])
        make_product("휴업만", self.cake, stocks=[(closed, 5)])

        rows = by_name(self.rows())

        self.assertEqual(rows["재고 0"]["stock"], "품절")
        self.assertEqual(rows["재고 1"]["stock"], "1개")
        self.assertEqual(rows["합산"]["stock"], "7개")
        self.assertEqual(rows["휴업만"]["stock"], "품절")

    def make_rating_products(self):
        """(상품, 규칙으로 계산한 별점 칸). 목록과 상세가 같은 데이터를 쓴다."""
        data = [
            ("숨김 제외", [4, 4, 5, 4, (1, True)], "4.3 (4)"),  # 17 ÷ 4 = 4.25 → 4.3
            ("내림", [4] * 19 + [5] * 6, "4.2 (25)"),  # 106 ÷ 25 = 4.24 → 4.2
            ("리뷰 0개", [], "리뷰 없음"),
            ("숨김만", [(5, True)], "리뷰 없음"),
            ("리뷰 1개", [5], "5.0 (1)"),
        ]
        return [(make_product(name, self.cake, reviews=reviews), expected) for name, reviews, expected in data]

    # 기능: 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 (R5) · F-CATALOG-005 · T-CATALOG-005-FUNC-001
    # 경우: 4·4·5·4점 + 숨김 1점 / 4점 19개 + 5점 6개 / 0개 / 숨김만 / 5점 1개 → 「4.3 (4)」 · 「4.2 (25)」 · 「리뷰 없음」 · 「리뷰 없음」 · 「5.0 (1)」
    def test_r5_rating_without_hidden_reviews(self):
        made = self.make_rating_products()

        rows = by_name(self.rows())

        for product, expected in made:
            with self.subTest(product=product.name):
                self.assertEqual(rows[product.name]["rating"], expected)

    # 기능: 상품명을 누르면 그 상품의 상세 화면으로 간다 (R6) · F-CATALOG-006 · T-CATALOG-006-FUNC-001
    # 경우: slug cake-001 · cake-002 → 링크 /products/cake-001/ · /products/cake-002/, 열면 그 상품명
    def test_r6_name_links_to_detail(self):
        make_product("첫째 상품", self.cake, slug="cake-001")
        make_product("둘째 상품", self.cake, slug="cake-002")

        rows = by_name(self.rows())

        for name, href in [("첫째 상품", "/products/cake-001/"), ("둘째 상품", "/products/cake-002/")]:
            with self.subTest(product=name):
                self.assertEqual(rows[name]["href"], href)
                self.assertContains(self.client.get(href), f'<h1 id="product-name">{name}</h1>', html=True)

    # 기능: 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 (R7) · F-CATALOG-007 · T-CATALOG-007-FUNC-001
    # 경우: 재고 3+4 · 5점 1개 → 재고 3을 8로, 2점 추가 → 그 리뷰 숨김 → 「7개」「5.0 (1)」 → 「12개」「3.5 (2)」 → 「5.0 (1)」
    def test_r7_changes_show_on_next_request(self):
        first, second = make_store("본점"), make_store("강남점")
        product = make_product("바뀌는 상품", self.cake, stocks=[(first, 3), (second, 4)], reviews=[5])
        before = self.rows()[0]
        self.assertEqual((before["stock"], before["rating"]), ("7개", "5.0 (1)"))

        Stock.objects.filter(product=product, store=first).update(quantity=8)
        added = Review.objects.create(product=product, rating=2)
        after = self.rows()[0]
        self.assertEqual((after["stock"], after["rating"]), ("12개", "3.5 (2)"))

        Review.objects.filter(pk=added.pk).update(is_hidden=True)
        self.assertEqual(self.rows()[0]["rating"], "5.0 (1)")

    # 기능: 상품 상세의 별점도 목록과 같게 보인다 (C1) · F-CATALOG-008 · T-CATALOG-008-FUNC-001
    # 경우: R5의 상품 5개의 상세 화면 → 「4.3 (4)」 · 「4.2 (25)」 · 「리뷰 없음」 · 「리뷰 없음」 · 「5.0 (1)」
    def test_c1_detail_rating_same_as_list(self):
        for product, expected in self.make_rating_products():
            with self.subTest(product=product.name):
                response = self.client.get(f"/products/{product.slug}/")
                self.assertContains(response, f'<h2>리뷰 <span class="muted">{expected}</span></h2>', html=True)

    # 기능: 종류를 고르면 그 종류의 판매 중인 상품만 보인다 (C2) · F-CATALOG-009 · T-CATALOG-009-FUNC-001
    # 경우: 케이크 판매 2 · 중지 1 + 식빵 1에서 케이크 / 식빵 선택 → 녹차 롤, 호두 롤 / 우유 식빵
    def test_c2_category_filter(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_product("녹차 롤", self.cake)
        make_product("호두 롤", self.cake)
        make_product("중지 롤", self.cake, is_active=False)
        make_product("우유 식빵", bread)

        self.assertEqual(names(self.rows("/products/?category=cake")), ["녹차 롤", "호두 롤"])
        self.assertEqual(names(self.rows("/products/?category=bread")), ["우유 식빵"])

    # 기능: 제목의 「N개」는 화면에 보이는 상품 수다 (C3) · F-CATALOG-010 · T-CATALOG-010-FUNC-001
    # 경우: 판매 3개(케이크 2 · 식빵 1) · 중지 1개 · 빈 쿠키 → 전체 「3개」 · 케이크 「2개」 · 쿠키 「0개」
    def test_c3_title_count(self):
        bread = make_category("식빵", "bread", display_order=2)
        make_category("쿠키", "cookie", display_order=3)
        make_product("녹차 롤", self.cake)
        make_product("호두 롤", self.cake)
        make_product("중지 롤", self.cake, is_active=False)
        make_product("우유 식빵", bread)

        for url, count in [("/products/", 3), ("/products/?category=cake", 2), ("/products/?category=cookie", 0)]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertContains(response, f'<span class="muted" id="row-count">{count}개</span>', html=True)
                self.assertEqual(len(read_rows(response.content)), count)
