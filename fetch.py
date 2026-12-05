"""국토교통부 아파트 매매 실거래가(공공데이터포털) → data.json

실행: MOLIT_KEY=<서비스키> python3 fetch.py
하나라도 실패하면 data.json을 건드리지 않고 종료한다(부분 데이터로 덮어쓰기 방지).
"""
import json, os, re, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import date, datetime, timezone

URL = "https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade"
GU = {"11500": "강서구", "11470": "양천구", "11440": "마포구", "11560": "영등포구"}
MONTHS = 60  # 2021~22 전고점 포함
MIN_AR, MAX_AR = 45, 105  # 전용㎡. 20평대(59㎡)~30평대(84㎡, 99㎡) 포함
LIST_URL = "https://apis.data.go.kr/1613000/AptListService4/getSigunguAptList4"  # 공동주택 단지 목록
INFO_URL = "https://apis.data.go.kr/1613000/AptBasisInfoServiceV5/getAphusBassInfoV5"  # 공동주택 기본정보(세대수)
CACHE = "kapt_cache.json"  # 세대수는 거의 안 바뀌니 단지코드별로 캐시, 새 단지만 조회
COLS = ["gu", "dong", "apt", "area", "price", "date", "floor", "build"]


def months(n, today=None):
    t = today or date.today()
    y, m, out = t.year, t.month, []
    for _ in range(n):
        out.append(f"{y}{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out


def parse(xml_text, gu, lots=None):
    root = ET.fromstring(xml_text)
    code = root.findtext(".//resultCode")
    if code not in ("00", "000"):
        raise RuntimeError(f"API 오류 {code}: {xml_text[:500]}")  # 인증 오류는 형식이 달라 원문을 그대로 보여줌
    rows = []
    for it in root.iter("item"):
        g = lambda k: (it.findtext(k) or "").strip()
        if g("cdealType"):  # 해제(취소)된 거래
            continue
        ar = float(g("excluUseAr"))
        if not MIN_AR <= ar <= MAX_AR:
            continue
        if lots is not None:
            lots[(gu, g("umdNm"), g("aptNm"))] = g("jibun")
        rows.append([gu, g("umdNm"), g("aptNm"), ar, int(g("dealAmount").replace(",", "")),
                     f"{g('dealYear')}-{int(g('dealMonth')):02d}-{int(g('dealDay')):02d}",
                     int(g("floor") or 0), int(g("buildYear") or 0)])
    total = root.findtext(".//totalCount")
    if total is None:  # 성공 코드인데 건수 누락 → 누락 데이터 배포 방지
        raise RuntimeError("totalCount 없음")
    return int(total), rows


def get(key, lawd, ym, page):
    return http(URL, {"serviceKey": key, "LAWD_CD": lawd, "DEAL_YMD": ym, "pageNo": page, "numOfRows": 1000})


def http(url, params):
    q = urllib.parse.urlencode(params)
    for i in range(3):
        try:
            with urllib.request.urlopen(f"{url}?{q}", timeout=30) as r:
                return r.read().decode()
        except OSError:
            if i == 2:
                raise
            time.sleep(3)


def jbody(text):
    js = json.loads(text)
    r = js.get("response") or {}
    if (r.get("header") or {}).get("resultCode") not in ("00", "000"):
        raise RuntimeError(f"API 오류: {text[:300]}")
    return r.get("body") or {}


def as_list(items):
    if isinstance(items, dict):
        items = items.get("item", [])
    return [items] if isinstance(items, dict) else (items or [])


ADDR = re.compile(r"(\S+?[동가])\s+(\d+(?:-\d+)?)")


def addr_lot(addr):
    """'서울특별시 강서구 마곡동 760 마곡엠밸리7단지' → ('마곡동', '760')"""
    m = ADDR.search(addr or "")
    return (m[1], m[2]) if m else None


def norm(name):
    return re.sub(r"\(.*?\)|아파트|\s", "", name)


def match(lots, cache):
    """실거래 단지 {(구,동,단지명): 지번} ↔ K-apt 단지. 지번 우선, 안 되면 동+정규화 이름."""
    by_lot, by_name = {}, {}
    for v in cache.values():
        lot = addr_lot(v["addr"])
        if lot:
            by_lot[(v["gu"], *lot)] = v["hh"]
            by_name[(v["gu"], lot[0], norm(v["name"]))] = v["hh"]
    out = {}
    for (gu, dong, apt), jb in lots.items():
        hh = by_lot.get((gu, dong, jb)) or by_name.get((gu, dong, norm(apt)))
        if hh:
            out[f"{gu}|{dong}|{apt}"] = hh
    return out


def households(key, lots):
    """세대수 수집. 실패해도 실거래 수집은 막지 않고 캐시로 매칭."""
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    fails = 0
    try:
        for lawd, gu in GU.items():
            page = 1
            while True:
                b = jbody(http(LIST_URL, {"serviceKey": key, "sigunguCode": lawd, "pageNo": page, "numOfRows": 1000}))
                for it in as_list(b.get("items")):
                    c = it["kaptCode"]
                    if c in cache:
                        continue
                    for attempt in range(2):  # 단지별 04 오류가 간헐적으로 남 → 한 번 쉬고 재시도, 그래도 안 되면 다음 실행 때
                        try:
                            ib = jbody(http(INFO_URL, {"serviceKey": key, "kaptCode": c}))
                            info = ib.get("item") or as_list(ib.get("items"))[0]
                            cache[c] = {"gu": gu, "name": info.get("kaptName") or it.get("kaptName", ""),
                                        "addr": info.get("kaptAddr", ""), "hh": int(float(info.get("kaptdaCnt") or 0))}  # 182.0 처럼 실수로 옴
                            fails = 0
                            break
                        except (RuntimeError, KeyError, ValueError, IndexError):
                            time.sleep(2)
                    else:
                        fails += 1
                        if fails >= 20:
                            raise RuntimeError("기본정보 연속 20건 실패")
                if page * 1000 >= int(b.get("totalCount") or 0):
                    break
                page += 1
    except (RuntimeError, OSError, KeyError, ValueError, IndexError) as e:
        print("세대수 수집 실패, 캐시만 사용:", str(e)[:300], file=sys.stderr)
    finally:
        with open(CACHE + ".tmp", "w") as f:
            json.dump(cache, f, ensure_ascii=False, indent=0)
        os.replace(CACHE + ".tmp", CACHE)
    return match(lots, cache)


def main():
    key = urllib.parse.unquote(os.environ["MOLIT_KEY"].strip())  # Encoding/Decoding 키 둘 다 허용
    rows, lots = [], {}
    for lawd, gu in GU.items():
        for ym in months(MONTHS):
            page = 1
            while True:
                total, got = parse(get(key, lawd, ym, page), gu, lots)
                rows += got
                if page * 1000 >= total:
                    break
                page += 1
        print(gu, "done", len(rows), file=sys.stderr)
    hh = households(key, lots)
    print("세대수 매칭", len(hh), "/", len(lots), file=sys.stderr)
    with open("data.json.tmp", "w") as f:
        json.dump({"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                   "cols": COLS, "rows": rows, "hh": hh}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace("data.json.tmp", "data.json")  # 쓰다 실패해도 잘린 파일이 남지 않게


if __name__ == "__main__":
    main()
