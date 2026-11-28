"""국토교통부 아파트 매매 실거래가(공공데이터포털) → data.json

실행: MOLIT_KEY=<서비스키> python3 fetch.py
하나라도 실패하면 data.json을 건드리지 않고 종료한다(부분 데이터로 덮어쓰기 방지).
"""
import json, os, sys, time, urllib.parse, urllib.request, xml.etree.ElementTree as ET
from datetime import date, datetime, timezone

URL = "https://apis.data.go.kr/1613000/RTMSDataSvcAptTrade/getRTMSDataSvcAptTrade"
GU = {"11500": "강서구", "11470": "양천구", "11440": "마포구", "11560": "영등포구"}
MONTHS = 60  # 2021~22 전고점 포함
MIN_AR, MAX_AR = 45, 105  # 전용㎡. 20평대(59㎡)~30평대(84㎡, 99㎡) 포함
COLS = ["gu", "dong", "apt", "area", "price", "date", "floor", "build"]


def months(n, today=None):
    t = today or date.today()
    y, m, out = t.year, t.month, []
    for _ in range(n):
        out.append(f"{y}{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return out


def parse(xml_text, gu):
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
        rows.append([gu, g("umdNm"), g("aptNm"), ar, int(g("dealAmount").replace(",", "")),
                     f"{g('dealYear')}-{int(g('dealMonth')):02d}-{int(g('dealDay')):02d}",
                     int(g("floor") or 0), int(g("buildYear") or 0)])
    total = root.findtext(".//totalCount")
    if total is None:  # 성공 코드인데 건수 누락 → 누락 데이터 배포 방지
        raise RuntimeError("totalCount 없음")
    return int(total), rows


def get(key, lawd, ym, page):
    q = urllib.parse.urlencode({"serviceKey": key, "LAWD_CD": lawd, "DEAL_YMD": ym,
                                "pageNo": page, "numOfRows": 1000})
    for i in range(3):
        try:
            with urllib.request.urlopen(f"{URL}?{q}", timeout=30) as r:
                return r.read().decode()
        except OSError:
            if i == 2:
                raise
            time.sleep(3)


def main():
    key = urllib.parse.unquote(os.environ["MOLIT_KEY"].strip())  # Encoding/Decoding 키 둘 다 허용
    rows = []
    for lawd, gu in GU.items():
        for ym in months(MONTHS):
            page = 1
            while True:
                total, got = parse(get(key, lawd, ym, page), gu)
                rows += got
                if page * 1000 >= total:
                    break
                page += 1
        print(gu, "done", len(rows), file=sys.stderr)
    with open("data.json.tmp", "w") as f:
        json.dump({"updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
                   "cols": COLS, "rows": rows}, f, ensure_ascii=False, separators=(",", ":"))
    os.replace("data.json.tmp", "data.json")  # 쓰다 실패해도 잘린 파일이 남지 않게


if __name__ == "__main__":
    main()
