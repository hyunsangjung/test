"""문제 3 담당의 ID 검사: reservations 테스트와 매핑(notes/FEATURE_MAP.md)이 어긋나지 않는지 본다."""

from django.test import SimpleTestCase

from catalog.tests import ids


class IdCheckTest(SimpleTestCase):
    # 매핑과 reservations 테스트의 ID가 맞는다
    def test_reservations_ids_match_map(self):
        self.assertEqual(ids.check("reservations"), [])
