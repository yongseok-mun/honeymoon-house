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
from fetch import addr_lot, match, norm, jbody, as_list
lots = {}
parse(XML.replace("<floor>9</floor>", "<floor>9</floor><jibun>760</jibun>"), "강서구", lots)
assert lots == {("강서구", "마곡동", "마곡엠밸리7단지"): "760"}, lots
assert addr_lot("서울특별시 강서구 마곡동 760 마곡엠밸리7단지") == ("마곡동", "760")
assert addr_lot("서울특별시 영등포구 당산동5가 11-1 당산삼성") == ("당산동5가", "11-1")
assert norm("공덕 래미안(5차)아파트") == "공덕래미안"
cache = {"A1": {"gu": "강서구", "name": "마곡엠밸리7단지", "addr": "서울특별시 강서구 마곡동 760 마곡엠밸리7단지", "hh": 1004},
         "A2": {"gu": "강서구", "name": "가양강변아파트", "addr": "서울특별시 강서구 가양동 1-1 가양강변", "hh": 500}}
got = match({("강서구", "마곡동", "마곡엠밸리7단지"): "999", ("강서구", "가양동", "가양강변"): "5", ("강서구", "가양동", "없는단지"): "7"}, cache)
assert got == {"강서구|마곡동|마곡엠밸리7단지": 1004, "강서구|가양동|가양강변": 500}, got  # 지번 달라도 이름으로
assert jbody('{"response":{"header":{"resultCode":"00"},"body":{"items":{"item":{"kaptCode":"A1"}},"totalCount":1}}}')["totalCount"] == 1
assert as_list({"item": {"a": 1}}) == [{"a": 1}] and as_list("") == []
try:
    jbody('{"OpenAPI_ServiceResponse":{"cmmMsgHeader":{"returnReasonCode":"30"}}}')
    raise AssertionError("should fail")
except RuntimeError:
    pass
print("ok")
