#!/usr/bin/env python3
"""index.html의 종목코드를 추출해 네이버 fchart 일봉으로 최신 종가·등락률을 수집, data.json 생성."""
import json, re, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
URL = "https://fchart.stock.naver.com/sise.nhn?symbol={}&timeframe=day&count=5&requestType=0"
ITEM = re.compile(r'<item data="(\d{8})\|[^|]*\|[^|]*\|[^|]*\|([\d.]+)\|')

def fetch(code):
    req = urllib.request.Request(URL.format(code), headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        text = r.read().decode("euc-kr", errors="ignore")
    rows = [(d, float(c)) for d, c in ITEM.findall(text)]
    if len(rows) < 2:
        raise ValueError("일봉 부족")
    (d0, prev), (d1, close) = rows[-2], rows[-1]
    return code, d1, {"close": int(close) if close == int(close) else close,
                       "changePct": round((close / prev - 1) * 100, 2)}

def main():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    codes = sorted(set(re.findall(r'data-search="[^"]*?\b([0-9A-Z]{6})\b', html)))
    print(f"종목코드 {len(codes)}개 추출")
    prices, dates, failed = {}, [], []
    def job(code):
        for attempt in range(2):
            try:
                return fetch(code)
            except Exception as e:
                if attempt == 1:
                    return code, None, str(e)
                time.sleep(1)
    with ThreadPoolExecutor(max_workers=8) as ex:
        for code, date, val in ex.map(job, codes):
            if date is None:
                failed.append(code); print(f"실패 {code}: {val}", file=sys.stderr)
            else:
                prices[code] = val; dates.append(date)
    if not prices:
        print("수집된 종목이 없어 data.json을 만들지 않습니다", file=sys.stderr); return 1
    asof = max(dates)
    asof = f"{asof[:4]}-{asof[4:6]}-{asof[6:]}"
    out = {"asOf": asof, "source": "네이버 증권 fchart 일봉", "prices": prices}
    (ROOT / "data.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"data.json 생성: 기준일 {asof}, 수집 {len(prices)}/{len(codes)}종목, 실패 {len(failed)}종목 {failed}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
