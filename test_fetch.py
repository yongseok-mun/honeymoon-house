import json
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
# 같은 지번에 1·2단지, 같은 이름에 분양·임대가 있으면 덮어쓰지 않음
cache4 = {"D1": {"gu": "강서구", "name": "등촌주공1단지", "addr": "서울특별시 강서구 등촌동 687 x", "hh": 1670},
          "D2": {"gu": "강서구", "name": "등촌주공2단지", "addr": "서울특별시 강서구 등촌동 687 x", "hh": 505},
          "E1": {"gu": "마포구", "name": "공덕자이", "addr": "서울특별시 마포구 공덕동 1 x", "hh": 1164},
          "E2": {"gu": "마포구", "name": "공덕자이", "addr": "서울특별시 마포구 공덕동 2 x", "hh": 201}}
cache4["D3"] = {"gu": "강서구", "name": "등촌주공", "addr": "서울특별시 강서구 등촌동 687 x", "hh": 300}
got = match({("강서구", "등촌동", "등촌주공1단지"): "687", ("강서구", "등촌동", "등촌주공2단지"): "687",
             ("마포구", "공덕동", "공덕자이"): "1", ("마포구", "공덕동", "공덕자이(임대)"): "9"}, cache4)
assert got == {"강서구|등촌동|등촌주공1단지": "D1", "강서구|등촌동|등촌주공2단지": "D2", "마포구|공덕동|공덕자이": "E1"}, got
try:
    parse(XML.replace(XML[XML.index("<items>"):XML.index("</items>") + 8], "<items/>"), "강서구")
    raise AssertionError("빈 목록인데 통과")
except RuntimeError:
    pass
from fetch import link_schools
sch = {"서울목동초등학교": {"k": "초", "gu": "양천구"}, "서울목운초등학교": {"k": "초", "gu": "양천구"}, "목동중학교": {"k": "중", "gu": "양천구"},
       "서울여자중학교": {"k": "중", "gu": "마포구"}, "봉영여자중학교": {"k": "중", "gu": "양천구"}, "염리초등학교": {"k": "초", "gu": "마포구"},
       "신정초등학교": {"k": "초", "gu": "양천구"}, "서울신정초등학교": {"k": "초", "gu": "강서구"}}
assert link_schools("초등학교(목운, 목동) 중학교(목동) 고등학교(목동)", "양천구", sch) == ["서울목운초등학교", "서울목동초등학교", "목동중학교"]
assert link_schools("초등학교(염리초등학교,) 중학교(서울여, 봉영여자중)", "마포구", sch) == ["염리초등학교", "서울여자중학교", "봉영여자중학교"]
assert link_schools("초등학교(신정)", "양천구", sch) == ["신정초등학교"]  # 이름 겹치면 같은 구 학교
sch.update({"서울윤중초등학교": {"k": "초", "gu": "영등포구"}, "윤중중학교": {"k": "중", "gu": "영등포구"}})
assert link_schools("초등학교(윤중) 중학교(윤중)", "영등포구", sch) == ["서울윤중초등학교", "윤중중학교"]  # 이름 끝 '중'을 접미사로 오인하지 않음
assert link_schools("초등학교(목동중학교)", "양천구", sch) == []  # 학교급 어긋남
assert link_schools("초등학교(신정초등학교)", "강서구", sch) == ["신정초등학교"]  # 정식 이름 우선
assert link_schools("초등학교(염리초) 중학교(숭문중)", "마포구", sch) == ["염리초등학교"]
assert link_schools("초등학교() 중학교()", "양천구", sch) == [] and link_schools(None, "양천구", sch) == []
from fetch import geocode
gc = {"G1": {"gu": "강서구", "addr": "서울특별시 강서구 마곡동 748 x"}, "G2": {"gu": "강서구", "addr": "주소없음"},
      "G3": {"gu": "강서구", "addr": "서울특별시 강서구 방화동 1 x", "lat": 1, "lng": 2}}
asked = []
geocode(gc, "k", lambda q, k: asked.append(q) or (37.5, 126.8))
assert asked == ["서울특별시 강서구 마곡동 748"] and gc["G1"]["lat"] == 37.5 and gc["G2"]["lat"] is None and gc["G3"]["lat"] == 1, (asked, gc)
def boom(q, k): raise OSError("401")
gc2 = {"G1": {"gu": "강서구", "addr": "서울특별시 강서구 마곡동 748 x"}}
geocode(gc2, "k", boom)
assert "lat" not in gc2["G1"]  # 키 오류면 '못 찾음'으로 기록하지 않음 → 키 고치면 다시 시도
from unittest.mock import patch
from fetch import academy_counts, academy_dong, class_sizes

academy = {"ACA_INSTI_SC_NM": "학원", "ADMST_ZONE_NM": "양천구", "REG_STTUS_NM": "개원", "REALM_SC_NM": "입시.검정 및 보습",
           "FA_RDNMA": "서울특별시 양천구 목동동로 100", "ACA_ASNUM": "123"}
assert academy_dong({**academy, "FA_RDNDA": "상가 213호 (신정동, 목동13단지)"}, "양천구", {"신정동", "목동"}) == "신정동"
assert academy_dong({**academy, "FA_RDNDA": "(목1동)"}, "양천구", {"목동"}) == "목동"
assert academy_dong({**academy, "FA_RDNDA": "(목동)", "ACA_INSTI_SC_NM": "교습소"}, "양천구", {"목동"}) is None
assert academy_dong(academy, "양천구", {"목동"}) is None  # 도로명만으로 동을 추정하지 않음
assert academy_dong({**academy, "FA_RDNDA": "(목동, 신정동)"}, "양천구", {"목동", "신정동"}) is None
assert academy_dong({**academy, "FA_RDNDA": "(목동)", "REG_STTUS_NM": "폐원"}, "양천구", {"목동"}) is None
assert academy_dong({**academy, "FA_RDNDA": "(목동)", "REALM_SC_NM": "예능"}, "양천구", {"목동"}) is None
assert academy_dong({**academy, "ADMST_ZONE_NM": "영등포구", "FA_RDNMA": "서울 영등포구 당산로 1",
                     "FA_RDNDA": "(당산동1가)"}, "영등포구", {"당산동", "당산동1가"}) == "당산동1가"

def academy_response(rows, total):
    return json.dumps({"acaInsTiInfo": [{"head": [{"list_total_count": total}, {"RESULT": {"CODE": "INFO-000"}}]},
                                       {"row": rows}]})

page = [{**academy, "ACA_ASNUM": str(i + 1), "FA_RDNDA": "(목동)"} for i in range(1001)]
with patch("fetch.GU", {"11470": "양천구"}), patch("fetch.http", side_effect=[
        academy_response(page[:1000], 1001), academy_response(page[1000:], 1001)]) as request:
    assert academy_counts("키", [("양천구", "목동"), ("양천구", "신정동")]) == {"양천구|목동": 1001}
    assert [call.args[1]["pIndex"] for call in request.call_args_list] == [1, 2]
with patch("fetch.GU", {"11470": "양천구"}), patch("fetch.http", return_value=academy_response([], 1)):
    try:
        academy_counts("키", [("양천구", "목동")])
        raise AssertionError("불완전한 학원 목록 처리 실패")
    except RuntimeError:
        pass

with patch("fetch.http", return_value=json.dumps({"resultCode": "success", "list": [
        {"SCHUL_CODE": "A", "COL_C_SUM": "3", "COL_S_SUM": "74"},
        {"SCHUL_CODE": "B", "COL_C_SUM": 0, "COL_S_SUM": 9}]})) as request:
    assert class_sizes("키", {"pbanYr": 2026}) == {"A": 24.7}
    assert request.call_args.args[1]["apiType"] == "09"

from fetch import TRADE_GU, trade_area, school_stats
assert TRADE_GU["41196"] == "부천 오정구"
assert trade_area("41196", "202312") == "41190"
assert trade_area("41196", "202401") == "41196"
assert trade_area("11530", "202312") == "11530"
with patch("fetch.GU", {"11470": "양천구"}), patch("fetch.SCHOOL_KIND", {"02": "초"}), patch(
        "fetch.http", return_value=json.dumps({"resultCode": "success", "list": [
            {"SCHUL_CODE": "A", "SCHUL_NM": "학교", "STDNT_SUM": 74}]})), patch(
        "fetch.class_sizes", side_effect=[RuntimeError(), {"A": 24.7}]):
    result = school_stats("키", 2026)["학교"]
    assert (result["y"], result["cls"], result["cls_y"]) == (2026, 24.7, 2025)
from fetch import COLS, collection_periods
assert TRADE_GU["41210"] == "광명시"
assert trade_area("41210", "202312") == "41210"
assert trade_area("41210", "202612") == "41210"
gm_xml = XML.replace("마곡동", "철산동").replace("마곡엠밸리7단지", "테스트단지")
gm_lots = {}
_, gm_rows = parse(gm_xml, "광명시", gm_lots)
assert gm_rows[0][:3] == ["광명시", "철산동", "테스트단지"]
assert ("광명시", "철산동", "테스트단지") in gm_lots
window = months(60, date(2026, 12, 24))
previous = {"cols": COLS, "rows": [["강서구"], ["부천 오정구"]]}
periods = collection_periods(previous, window)
assert periods["41210"] == window
assert periods["11500"] == window[:3]
assert periods["41196"] == window[:3]
assert all(p == window for p in collection_periods(previous, window, True).values())
assert all(p == window for p in collection_periods({"cols": [], "rows": previous["rows"]}, window).values())
print("ok")
