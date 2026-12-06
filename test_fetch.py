from datetime import date
from fetch import months, parse

XML = """<response><header><resultCode>000</resultCode><resultMsg>OK</resultMsg></header><body><items>
<item><aptNm>마곡엠밸리7단지</aptNm><umdNm>마곡동</umdNm><excluUseAr>84.96</excluUseAr><dealAmount>145,000</dealAmount>
<dealYear>2026</dealYear><dealMonth>3</dealMonth><dealDay>7</dealDay><dealingGbn>중개거래</dealingGbn><floor>9</floor><buildYear>2014</buildYear><cdealType> </cdealType></item>
<item><aptNm>취소된거래</aptNm><umdNm>마곡동</umdNm><excluUseAr>84.96</excluUseAr><dealAmount>99,000</dealAmount>
<dealYear>2026</dealYear><dealMonth>3</dealMonth><dealDay>8</dealDay><floor>3</floor><buildYear>2014</buildYear><cdealType>O</cdealType></item>
<item><aptNm>소형</aptNm><umdNm>화곡동</umdNm><excluUseAr>29.9</excluUseAr><dealAmount>30,000</dealAmount>
<dealYear>2026</dealYear><dealMonth>3</dealMonth><dealDay>9</dealDay><floor>2</floor><buildYear>1990</buildYear></item>
</items><numOfRows>1000</numOfRows><pageNo>1</pageNo><totalCount>3</totalCount></body></response>"""

total, rows = parse(XML, "강서구")
assert total == 3
assert rows == [["강서구", "마곡동", "마곡엠밸리7단지", 84.96, 145000, "2026-03-07", 9, 2014, 0]], rows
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
assert got == {"강서구|마곡동|마곡엠밸리7단지": "A1", "강서구|가양동|가양강변": "A2"}, got  # 지번 달라도 이름으로
assert jbody('{"response":{"header":{"resultCode":"00"},"body":{"items":{"item":{"kaptCode":"A1"}},"totalCount":1}}}')["totalCount"] == 1
assert as_list({"item": {"a": 1}}) == [{"a": 1}] and as_list("") == []
try:
    jbody('{"OpenAPI_ServiceResponse":{"cmmMsgHeader":{"returnReasonCode":"30"}}}')
    raise AssertionError("should fail")
except RuntimeError:
    pass
# 느슨한 매칭: N단지 묶음, sk↔에스케이, 이름 일부 차이. 숫자(차수) 다르면 매칭 안 함
cache2 = {"B1": {"gu": "양천구", "name": "목동 센트럴 아이파크위브 아파트", "addr": "서울특별시 양천구 신월동 565-5 x", "hh": 3045},
          "B2": {"gu": "영등포구", "name": "보라매 sk뷰", "addr": "서울특별시 영등포구 신길동 1583-1 x", "hh": 1546},
          "B3": {"gu": "영등포구", "name": "래미안프레비뉴", "addr": "서울특별시 영등포구 신길동 329-94 x", "hh": 949},
          "B4": {"gu": "강서구", "name": "염창우성1차", "addr": "서울특별시 강서구 염창동 66-9 x", "hh": 339}}
got = match({("양천구", "신월동", "목동센트럴아이파크위브2단지"): "1", ("영등포구", "신길동", "보라매에스케이뷰"): "1",
             ("영등포구", "신길동", "래미안영등포프레비뉴"): "1", ("강서구", "염창동", "염창우성4차"): "1",
             ("양천구", "목동", "목동센트럴아이파크위브1단지"): "1"}, cache2)
assert got == {"양천구|신월동|목동센트럴아이파크위브2단지": "B1", "영등포구|신길동|보라매에스케이뷰": "B2",
               "영등포구|신길동|래미안영등포프레비뉴": "B3"}, got  # 다른 동·다른 차수는 제외
cache3 = {"C1": {"gu": "강서구", "name": "등촌삼성", "addr": "서울특별시 강서구 등촌동 1 x", "hh": 244},
          "C2": {"gu": "강서구", "name": "등촌삼성래미안", "addr": "서울특별시 강서구 등촌동 2 x", "hh": 500},
          "C3": {"gu": "강서구", "name": "마곡현대아파트", "addr": "서울특별시 강서구 방화동 863 x", "hh": 202}}
got = match({("강서구", "등촌동", "삼성"): "9", ("강서구", "마곡동", "마곡현대아파트"): "9"}, cache3)
assert got == {"강서구|마곡동|마곡현대아파트": "C3"}, got  # 동점 후보 둘이면 비움, 구 안 정확히 하나면 동 달라도 매칭
_, d2 = parse(XML.replace("<dealingGbn>중개거래</dealingGbn>", "<dealingGbn>직거래</dealingGbn>"), "강서구")
assert d2[0][-1] == 1, d2
from fetch import detail
dt = detail({"item": {"kaptdPcnt": 0, "kaptdPcntu": 4580, "subwayLine": "2호선, 5호선", "subwayStation": "아현역,애오개역",
                      "kaptdWtimesub": "5분이내", "kaptdWtimebus": None, "educationFacility": "초등학교(아현초)",
                      "groundElChargerCnt": None, "undergroundElChargerCnt": "92"}})
assert dt == {"pk": 4580, "pku": 4580, "sub": "2호선, 5호선 아현역,애오개역", "subt": "5분이내", "bust": "",
              "edu": "초등학교(아현초)", "ev": 92}, dt
print("ok")
