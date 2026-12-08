"""국토교통부 아파트 매매 실거래가(공공데이터포털) → data.json

실행: MOLIT_KEY=<서비스키> python3 fetch.py
하나라도 실패하면 data.json을 건드리지 않고 종료한다(부분 데이터로 덮어쓰기 방지).
"""
import json, os, re, sys, time, difflib, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta, timezone

URL = "https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade"
GU = {"11500": "강서구", "11470": "양천구", "11440": "마포구", "11560": "영등포구"}
MONTHS = 60  # 2021~22 전고점 포함
MIN_AR, MAX_AR = 45, 105  # 전용㎡. 20평대(59㎡)~30평대(84㎡, 99㎡) 포함
LIST_URL = "https://apis.data.go.kr/1613000/AptListService4/getSigunguAptList4"  # 공동주택 단지 목록
INFO_URL = "https://apis.data.go.kr/1613000/AptBasisInfoServiceV5/getAphusBassInfoV5"  # 공동주택 기본정보(세대수)
DTL_URL = "https://apis.data.go.kr/1613000/AptBasisInfoServiceV5/getAphusDtlInfoV5"  # 상세정보(주차·역·학교)
GEO_URL = "https://dapi.kakao.com/v2/local/search/address.json"  # 카카오 주소 → 좌표 (지도용, 선택)
SCHOOL_URL = "https://www.schoolinfo.go.kr/openApi.do"  # 학교알리미 (학군: 전입·전출 학생 수)
CACHE = "kapt_cache.json"  # 세대수는 거의 안 바뀌니 단지코드별로 캐시, 새 단지만 조회
COLS = ["gu", "dong", "apt", "area", "price", "date", "floor", "build", "direct"]  # direct: 1=직거래


def months(n, today=None):
    t = today or datetime.now(timezone(timedelta(hours=9))).date()  # Actions는 UTC라 한국 날짜로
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
                     int(g("floor") or 0), int(g("buildYear") or 0), int(g("dealingGbn") == "직거래")])
    total = root.findtext(".//totalCount")
    if total is None:  # 성공 코드인데 건수 누락 → 누락 데이터 배포 방지
        raise RuntimeError("totalCount 없음")
    if int(total) and root.find(".//item") is None:  # 건수는 있는데 목록이 빔 → 그 달이 통째로 빠진 데이터 배포 방지
        raise RuntimeError(f"totalCount {total}인데 item 없음")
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


ALIAS = (("sk", "에스케이"), ("lg", "엘지"), ("e-편한세상", "이편한세상"), ("e편한세상", "이편한세상"))


def norm(name):
    s = re.sub(r"\(.*?\)|아파트|\s", "", name).lower()
    for a, b in ALIAS:
        s = s.replace(a, b)
    return s


def fuzzy(cands, apt):
    """같은 동 안에서 느슨하게: 'N단지' 떼고(K-apt는 1~4단지를 한 단지로 묶음) 포함 또는 유사도 0.8↑.
    숫자(1차/2차 등)가 다르면 다른 단지로 본다."""
    a = re.sub(r"\d+단지$", "", norm(apt))
    scored = sorted(((1 if len(n) >= 3 and (n in a or a in n) else difflib.SequenceMatcher(None, a, n).ratio(), h)
                     for n, h in cands if re.findall(r"\d+", n) == re.findall(r"\d+", a)), reverse=True)
    if not scored or scored[0][0] < 0.8:
        return None
    if len(scored) > 1 and scored[1][0] == scored[0][0] and scored[1][1] != scored[0][1]:
        return None  # 동점 후보가 여럿이면(예: 짧은 이름 '삼성') 틀리느니 비워둔다
    return scored[0][1]


def match(lots, cache):
    """실거래 단지 {(구,동,단지명): 지번} → {"구|동|단지명": K-apt 단지코드}. 지번 → 동+정규화 이름 → 동 안에서 느슨한 이름."""
    by_lot, by_name, by_dong, by_gu = {}, {}, {}, {}
    for c, v in cache.items():
        lot = addr_lot(v["addr"])
        if lot:  # 한 지번·이름에 여러 단지(1·2단지, 분양·임대)가 있을 수 있어 목록으로 모음
            by_lot.setdefault((v["gu"], *lot), []).append(c)
            by_name.setdefault((v["gu"], lot[0], norm(v["name"])), []).append(c)
            by_dong.setdefault((v["gu"], lot[0]), []).append((norm(v["name"]), c))
        by_gu.setdefault((v["gu"], norm(v["name"])), []).append(c)
    out = {}
    for (gu, dong, apt), jb in lots.items():
        at, named = by_lot.get((gu, dong, jb), []), by_name.get((gu, dong, norm(apt)), [])
        exact = [c for c in at if norm(cache[c]["name"]) == norm(apt)]  # 같은 지번에 여러 단지면 이름이 정확히 같은 것 먼저
        hh = (at[0] if len(at) == 1 else exact[0] if len(exact) == 1 else fuzzy([(norm(cache[c]["name"]), c) for c in at], apt) if at else None) \
            or (named[0] if len(named) == 1 else None) or (None if named else fuzzy(by_dong.get((gu, dong), []), apt))  # 모호하면 틀리느니 비움
        if not hh:  # K-apt 주소의 동이 실거래와 다른 경우(마곡동↔방화동 등): 구 안에서 이름이 정확히 하나만 같으면
            same = by_gu.get((gu, norm(apt)), [])
            hh = same[0] if len(same) == 1 else None
        if hh:
            out[f"{gu}|{dong}|{apt}"] = hh
    return out


def num(x):
    try:
        return int(float(x or 0))
    except ValueError:
        return 0


def detail(body):
    """상세정보 → 주차(지상 pk_g, 지하 pk_u)·지하철·버스·학교·전기차충전기. 비어 있으면 빈 문자열/0."""
    i = body.get("item") or as_list(body.get("items"))[0]
    s = lambda k: (i.get(k) or "").strip()
    return {"pk": num(i.get("kaptdPcnt")) + num(i.get("kaptdPcntu")), "pku": num(i.get("kaptdPcntu")),
            "sub": " ".join(filter(None, [s("subwayLine"), s("subwayStation")])), "subt": s("kaptdWtimesub"),
            "bust": s("kaptdWtimebus"), "edu": s("educationFacility"),
            "ev": num(i.get("groundElChargerCnt")) + num(i.get("undergroundElChargerCnt"))}


def save_cache(cache):
    with open(CACHE + ".tmp", "w") as f:
        json.dump(cache, f, ensure_ascii=False, indent=0)
    os.replace(CACHE + ".tmp", CACHE)


def kakao_geo(query, key):
    req = urllib.request.Request(f"{GEO_URL}?{urllib.parse.urlencode({'query': query})}", headers={"Authorization": f"KakaoAK {key}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        docs = json.load(r).get("documents") or []
    return (round(float(docs[0]["y"]), 6), round(float(docs[0]["x"]), 6)) if docs else None


def geocode(cache, key, lookup=kakao_geo):
    """단지 지번 주소 → 좌표. 한 번 찾은(또는 못 찾은) 단지는 다시 묻지 않음. 키 오류·네트워크 오류면 거기서 멈춤."""
    for v in cache.values():
        if "lat" in v:
            continue
        lot = addr_lot(v["addr"])
        try:
            p = lookup(f"서울특별시 {v['gu']} {lot[0]} {lot[1]}", key) if lot else None
        except (OSError, ValueError, KeyError) as e:
            print("좌표 수집 중단:", str(e)[:200], file=sys.stderr)
            return
        v["lat"], v["lng"] = p or (None, None)


SCHOOL_KIND = {"02": "초", "03": "중"}


def school_stats(key, year):
    """구별 초·중학교의 1년 전입·전출·재학생 수. 공시 전이면 전년도. 진학률(apiType 52)은 공개 API에 데이터가 없어 대신 씀."""
    out = {}
    for lawd, gu in GU.items():
        for kc, kind in SCHOOL_KIND.items():
            for y in (year, year - 1):
                d = json.loads(http(SCHOOL_URL, {"apiKey": key, "apiType": "10", "pbanYr": y, "schulKndCode": kc, "sidoCode": "11", "sggCode": lawd}))
                if d.get("resultCode") == "success" and d.get("list"):
                    break
            else:
                raise RuntimeError(f"학교알리미 {gu} {kind}: {d.get('resultMsg')}")
            for s in d["list"]:
                if num(s.get("STDNT_SUM")):
                    out[s["SCHUL_NM"]] = {"k": kind, "gu": gu, "in": num(s.get("MVIN_SUM")), "out": num(s.get("MVT_SUM")), "n": num(s.get("STDNT_SUM")), "y": y}
    return out


def school_keys(name):
    """'서울목동초등학교' → {'서울목동', '목동'}, '서울여자중학교' → {'서울여자', '서울여', '여자'}"""
    base = re.sub(r"(초등학교|중학교)$", "", name)
    keys = {base, base.replace("여자", "여")}
    return keys | {k[2:] for k in keys if k.startswith("서울") and len(k) > 3}


EDU = re.compile(r"(초등학교|중학교)\(([^)]*)\)")


def link_schools(edu, gu, schools):
    """K-apt 학교 표기 '초등학교(목운, 목동) 중학교(서울여)' → 학교알리미 학교명 목록. 애매하면(구 안에서도 여럿) 뺌."""
    idx = {}
    for nm, s in schools.items():
        for k in school_keys(nm):
            idx.setdefault((s["k"], k), []).append(nm)
    out = []
    for level, names in EDU.findall(edu or ""):
        kind, short = level[0], level[0]  # 초/중: 약칭 접미사('염리초', '숭문중')
        for t in filter(None, (x.strip() for x in names.split(","))):
            if re.search(r"(초등학교|중학교|고등학교)$", t) and not t.endswith(level):
                continue  # '초등학교(목동중학교)'처럼 학교급이 어긋나면 버림
            full = [n for n in (t, "서울" + t) if schools.get(n, {}).get("k") == kind]
            if full:  # 정식 이름이 그대로 있으면 그게 우선 (신정초등학교 ≠ 서울신정초등학교)
                pick = full[0]
            else:
                cands = []
                for v in (t, re.sub(f"({level}|{short})$", "", t)):  # 원문 먼저('윤중'), 없을 때만 접미사 제거
                    v = re.sub(f"{level}$", "", v)
                    cands = idx.get((kind, v)) or idx.get((kind, v.replace("여자", "여"))) or idx.get((kind, "서울" + v)) or []
                    if cands:
                        break
                same = [c for c in cands if schools[c]["gu"] == gu]
                pick = cands[0] if len(cands) == 1 else same[0] if len(same) == 1 else None
            if pick and pick not in out:
                out.append(pick)
    return out


def households(key, lots):
    """세대수 수집. 실패해도 실거래 수집은 막지 않고 캐시로 매칭."""
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    fails, dfails, dtl_on = 0, 0, True
    try:
        for lawd, gu in GU.items():
            page = 1
            while True:
                b = jbody(http(LIST_URL, {"serviceKey": key, "sigunguCode": lawd, "pageNo": page, "numOfRows": 1000}))
                for it in as_list(b.get("items")):
                    c = it["kaptCode"]
                    if c in cache and ("pk" in cache[c] or not dtl_on):
                        continue
                    for attempt in range(2):  # 단지별 04 오류가 간헐적으로 남 → 한 번 쉬고 재시도, 그래도 안 되면 다음 실행 때
                        if c in cache:
                            break
                        try:
                            ib = jbody(http(INFO_URL, {"serviceKey": key, "kaptCode": c}))
                            info = ib.get("item") or as_list(ib.get("items"))[0]
                            cache[c] = {"gu": gu, "name": info.get("kaptName") or it.get("kaptName", ""),
                                        "addr": info.get("kaptAddr", ""), "hh": int(float(info.get("kaptdaCnt") or 0))}  # 182.0 처럼 실수로 옴
                        except (RuntimeError, KeyError, ValueError, IndexError, OSError):
                            time.sleep(2)
                    if c not in cache:
                        fails += 1
                        if fails >= 20:
                            raise RuntimeError("기본정보 연속 20건 실패")
                        continue
                    fails = 0
                    if dtl_on:  # 상세정보(주차·역) 실패는 세대수 수집을 막지 않음. 연속 20건 실패면 이번 실행은 상세만 건너뜀
                        for attempt in range(2):  # 간헐적 04 → 한 번 쉬고 재시도
                            try:
                                cache[c].update(detail(jbody(http(DTL_URL, {"serviceKey": key, "kaptCode": c}))))
                                dfails = 0
                                break
                            except (RuntimeError, KeyError, ValueError, IndexError, OSError):
                                time.sleep(2)
                        else:
                            dfails += 1
                            if dfails >= 20:
                                dtl_on = False
                                print("상세정보 연속 20건 실패, 이번 실행은 세대수만 수집", file=sys.stderr)
                if page * 1000 >= int(b.get("totalCount") or 0):
                    break
                page += 1
    except (RuntimeError, OSError, KeyError, ValueError, IndexError) as e:
        print("세대수 수집 실패, 캐시만 사용:", str(e)[:300], file=sys.stderr)
    finally:
        save_cache(cache)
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
    codes = households(key, lots)
    cache = json.load(open(CACHE))
    hh = {k: cache[c]["hh"] for k, c in codes.items() if cache[c]["hh"]}
    info = {k: {f: cache[c][f] for f in ("pk", "pku", "sub", "subt", "bust", "edu", "ev")} for k, c in codes.items() if "pk" in cache[c]}
    if os.environ.get("KAKAO_KEY", "").strip():  # 없으면 지도만 빠짐
        geocode(cache, os.environ["KAKAO_KEY"].strip())
        save_cache(cache)
    geo = {k: [cache[c]["lat"], cache[c]["lng"]] for k, c in codes.items() if cache[c].get("lat")}
    schools, fresh = {}, False
    if os.environ.get("SCHOOL_KEY", "").strip():
        try:
            schools = school_stats(os.environ["SCHOOL_KEY"].strip(), datetime.now(timezone(timedelta(hours=9))).year)
            fresh = True
        except (RuntimeError, OSError, ValueError, KeyError) as e:
            print("학교 정보 수집 실패, 이전 값 사용:", str(e)[:200], file=sys.stderr)
    if not schools and os.path.exists("data.json"):  # 실패해도 어제 학군 정보는 유지
        schools = json.load(open("data.json")).get("schools", {})
    for k, c in codes.items():
        if k in info:
            info[k]["sch"] = link_schools(cache[c].get("edu"), cache[c]["gu"], schools)
    if fresh:  # 새로 받았을 때만 쓰는 학교로 줄임. 실패해서 재사용할 땐 통째로 보존(줄이면 다음에 엉뚱한 학교로 연결될 수 있음)
        used = {n for v in info.values() for n in v.get("sch", [])}
        schools = {n: s for n, s in schools.items() if n in used}
    print("세대수 매칭", len(hh), "상세정보", len(info), "좌표", len(geo), "학교 연결", sum(bool(v.get("sch")) for v in info.values()), "/", len(lots), file=sys.stderr)
    with open("data.json.tmp", "w") as f:
        json.dump({"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                   "cols": COLS, "rows": rows, "hh": hh, "info": info, "geo": geo, "schools": schools}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace("data.json.tmp", "data.json")  # 쓰다 실패해도 잘린 파일이 남지 않게


if __name__ == "__main__":
    main()
