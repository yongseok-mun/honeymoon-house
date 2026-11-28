from datetime import date
from fetch import months, parse

XML = """<response><header><resultCode>000</resultCode><resultMsg>OK</resultMsg></header><body><items>
<item><aptNm>마곡엠밸리7단지</aptNm><umdNm>마곡동</umdNm><excluUseAr>84.96</excluUseAr><dealAmount>145,000</dealAmount>
<dealYear>2026</dealYear><dealMonth>3</dealMonth><dealDay>7</dealDay><floor>9</floor><buildYear>2014</buildYear><cdealType> </cdealType></item>
<item><aptNm>취소된거래</aptNm><umdNm>마곡동</umdNm><excluUseAr>84.96</excluUseAr><dealAmount>99,000</dealAmount>
<dealYear>2026</dealYear><dealMonth>3</dealMonth><dealDay>8</dealDay><floor>3</floor><buildYear>2014</buildYear><cdealType>O</cdealType></item>
<item><aptNm>소형</aptNm><umdNm>화곡동</umdNm><excluUseAr>29.9</excluUseAr><dealAmount>30,000</dealAmount>
<dealYear>2026</dealYear><dealMonth>3</dealMonth><dealDay>9</dealDay><floor>2</floor><buildYear>1990</buildYear></item>
</items><numOfRows>1000</numOfRows><pageNo>1</pageNo><totalCount>3</totalCount></body></response>"""

total, rows = parse(XML, "강서구")
assert total == 3
assert rows == [["강서구", "마곡동", "마곡엠밸리7단지", 84.96, 145000, "2026-03-07", 9, 2014]], rows
assert months(3, date(2026, 2, 1)) == ["202602", "202601", "202512"]
try:
    parse("<response><header><resultCode>30</resultCode><resultMsg>KEY ERR</resultMsg></header></response>", "x")
    raise AssertionError("should fail")
except RuntimeError:
    pass
print("ok")
