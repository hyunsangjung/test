"""모든 화면이 함께 쓰는 할인율 · 회원가 계산. 뷰에서는 함수로, 템플릿에서는 필터로 부른다.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
    {{ member_tier|discount_rate }}%
"""

from django import template
from django.conf import settings

register = template.Library()


@register.filter
def discount_rate(tier):
    """회원 등급의 할인율(%). 할인율 설정은 여기서만 읽는다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 화면에 보일 단가(원)를 계산한다. 일반 등급은 정가 그대로다."""
    if tier == "basic":
        return price
    discounted = price * (100 - discount_rate(tier)) // 100
    return discounted - discounted % 10  # 10원 미만 버림
