"""환율 — 하루 한 번 공개 환율(기준환율)을 받아 외국 돈을 원화로 바꾼다. 원천: frankfurter.dev · open.er-api.com (열쇠 없음)."""
import json
import os
import re
import time
import urllib.request
import 자리
FILE = os.path.join(자리.데이터(), "환율.json")
UA = "rate-client/1"
SOURCES = ("https://api.frankfurter.dev/v1/latest?base=KRW", "https://open.er-api.com/v6/latest/KRW")
CUR = {
    "THB": ("바트", ["바트", "บาท", "baht", "thb", "฿"]),
    "JPY": ("엔", ["엔", "円", "yen", "jpy", "￥"]),
    "CNY": ("위안", ["위안", "元", "块", "塊", "人民币", "yuan", "rmb", "cny", "콰이"]),
    "VND": ("동", ["동", "đồng", "dong", "vnd", "₫", "đ"]),
    "IDR": ("루피아", ["루피아", "rupiah", "idr", "rp"]),
    "TRY": ("리라", ["리라", "lira", "try", "tl", "₺"]),
    "EUR": ("유로", ["유로", "euro", "euros", "eur", "ευρώ", "евро", "€"]),
    "USD": ("달러", ["달러", "dollar", "dollars", "usd", "us$", "$"]),
    "GBP": ("파운드", ["파운드", "pound", "pounds", "gbp", "£"]),
    "RUB": ("루블", ["루블", "рубль", "рублей", "рубля", "rub", "₽"]),
}
_THOUSAND_DOT = {"VND", "IDR", "JPY", "RUB", "TRY", "EUR"}
_DIG = str.maketrans("๐๑๒๓๔๕๖๗๘๙٠١٢٣٤٥٦٧٨٩０１２３４５６７８９", "0123456789" * 3)
_UNIT = {"억": 10 ** 8, "만": 10 ** 4, "천": 1000, "백": 100}
_STATE = {"tried": 0.0, "busy": False}


def _get(url, timeout=8.0):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch():
    per, used, day, errs = {}, [], "", []
    for url in SOURCES:
        try:
            d = _get(url)
        except Exception as ex:
            errs.append(f"{url.split('/')[2]} {type(ex).__name__}")
            continue
        rates = d.get("rates") or {}
        got = {c: float(rates[c]) for c in CUR if isinstance(rates.get(c), (int, float)) and rates[c] > 0 and c not in per}
        if got:
            per.update(got)
            used.append(url.split("/")[2])
            day = day or str(d.get("date") or "")[:10] or time.strftime("%Y-%m-%d", time.gmtime(int(d.get("time_last_update_unix") or time.time())))
        if all(c in per for c in CUR):
            break
    if not per:
        raise RuntimeError("환율을 못 받음: " + ", ".join(errs))
    return {"KRW당": per, "기준일": day, "받은때": time.strftime("%Y-%m-%d %H:%M"), "원천": used}


def load():
    try:
        with open(FILE, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d.get("KRW당"), dict) else None
    except (OSError, ValueError):
        return None


def _save(d):
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".쓰는중"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FILE)


def refresh(force=False, log=None):
    d = load()
    if not force and d and str(d.get("받은때", ""))[:10] == time.strftime("%Y-%m-%d"):
        return d
    if not force and time.time() - _STATE["tried"] < 3600:
        return d
    _STATE["tried"] = time.time()
    try:
        new = fetch()
    except Exception as ex:
        if log:
            log(f"환율 받기 실패(마지막 값 씀): {ex}")
        return d
    _save(new)
    if log:
        log(f"환율 받음: 기준일 {new['기준일']} · {len(new['KRW당'])}개 통화 · {'+'.join(new['원천'])}")
    return new


def _value(s, cur):
    s = s.translate(_DIG).strip()
    if re.search(r"[억만천백]", s):
        total = sec = 0.0
        for num, unit in re.findall(r"(\d+(?:[.,]\d+)?)\s*([억만천백]?)", s):
            n = float(num.replace(",", "."))
            if unit in ("억", "만"):
                total += (sec + n) * _UNIT[unit]
                sec = 0.0
            elif unit:
                sec += n * _UNIT[unit]
            else:
                sec += n
        return total + sec
    s = re.sub(r"\s+", "", s)
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+", s) and (cur in _THOUSAND_DOT or s.count(".") > 1):
        return float(s.replace(".", ""))
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", s):
        return float(s.replace(",", ""))
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+,\d{1,2}", s):
        return float(s.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d+,\d{1,2}", s):
        return float(s.replace(",", "."))
    try:
        return float(s.replace(",", ""))
    except ValueError:
        return None


def _code(word, lang=None):
    w = word.lower()
    if w in ("￥",) and lang == "zh":
        return "CNY"
    for c, (_, ws) in CUR.items():
        if w in [x.lower() for x in ws]:
            return c
    return None


def won(v):
    step = 10 if v < 1000 else 100 if v < 100_000 else 1000 if v < 1_000_000 else 10_000
    return int(round(v / step) * step)

_KRW_WORDS = ("원", "krw", "₩", "won", "한화", "원화")
_RATE_UNIT = {"JPY": 100, "VND": 1000, "IDR": 1000}


def _cur_of(w):
    s = str(w or "").strip()
    if not s:
        return None
    if s.lower() in _KRW_WORDS:
        return "KRW"
    if s.upper() in CUR:
        return s.upper()
    return _code(s) or _code(re.sub(r"(화|폐)$", "", s))


def 지금(통화들=None, log=None):
    d = refresh(log=log) or load()
    per = (d or {}).get("KRW당") or {}
    if not per:
        return {"오류": "환율을 받지 못했어요. 인터넷 연결을 확인해 주세요."}
    want = [c for c in (_cur_of(x) for x in (통화들 or [])) if c and c != "KRW"] or ["USD", "JPY", "EUR", "CNY"]
    rows = []
    for c in dict.fromkeys(want):
        if per.get(c):
            u = _RATE_UNIT.get(c, 1)
            rows.append({"통화": c, "이름": CUR[c][0], "값": f"{u:,}{CUR[c][0]} = {u / float(per[c]):,.2f}원"})
    out = {"환율": rows or "그 통화의 환율이 없어요.", "기준일": d.get("기준일"), "받은때": d.get("받은때"),
           "원천": "+".join(d.get("원천") or []) + "(기준환율 — 은행 환전·카드 수수료는 빠진 값)"}
    if str(d.get("받은때", ""))[:10] != time.strftime("%Y-%m-%d"):
        out["주의"] = "오늘 환율을 못 받아 마지막으로 받은 값이에요 — 그렇게 말하세요."
    return out


def 원화합계(items, rates=None, refresh_today=True, log=None):
    if not isinstance(items, list) or not items:
        return {"오류": "항목이 비어 있어요. items=[{이름, 금액, 통화}] 로 주세요."}
    d = rates or (refresh(log=log) if refresh_today else load()) or load()
    per = (d or {}).get("KRW당") or {}
    rows, lo, hi, used, errs = [], 0.0, 0.0, set(), []
    for it in items[:30]:
        if not isinstance(it, dict):
            continue
        name = str(it.get("이름") or it.get("name") or "")[:40]
        cur = _cur_of(it.get("통화") or it.get("currency") or "")
        a = _value(str(it.get("금액") if it.get("금액") is not None else it.get("amount", "")), cur or "")
        b_raw = it.get("금액_최대", it.get("amount_max"))
        b = _value(str(b_raw), cur or "") if b_raw not in (None, "") else None
        if cur is None or a is None:
            errs.append(f"{name or '?'}: 금액·통화를 못 읽음")
            continue
        if cur != "KRW" and not per.get(cur):
            errs.append(f"{name}: {cur} 환율이 없음")
            continue
        r = 1.0 if cur == "KRW" else 1.0 / float(per[cur])
        if cur != "KRW":
            used.add(cur)
        w1 = round(a * r)
        w2 = round(b * r) if b is not None and b > a else None
        lo += w1
        hi += (w2 if w2 is not None else w1)
        row = {"이름": name, "원래": f"{a:,.0f} {CUR[cur][0] if cur in CUR else '원'}" + (f" ~ {b:,.0f}" if w2 else ""),
               "원화": w1, "원화_어림": f"약 {won(w1):,}원" + (f" ~ {won(w2):,}원" if w2 else "")}
        if w2:
            row["원화_최대"] = w2
        rows.append(row)
    if not rows:
        return {"오류": "계산할 항목이 없어요: " + "; ".join(errs)}
    old = bool(d) and str(d.get("받은때", ""))[:10] != time.strftime("%Y-%m-%d")
    rate_lines = []
    for c in sorted(used):
        u = _RATE_UNIT.get(c, 1)
        rate_lines.append(f"{u:,}{CUR[c][0]} = {u / float(per[c]):,.1f}원")
    lo, hi = int(lo), int(hi)
    out = {"항목": rows, "합계": lo, "합계_어림": f"약 {won(lo):,}원" + (f" ~ {won(hi):,}원" if hi > lo else ""),
           "환율": rate_lines, "환율_기준일": (d or {}).get("기준일"), "환율_받은때": (d or {}).get("받은때"),
           "환율_원천": "+".join((d or {}).get("원천") or []) + "(기준환율·카드/환전 수수료 빼고)"}
    if hi > lo:
        out["합계_최대"] = hi
    if old:
        out["주의"] = "오늘 환율을 못 받아 마지막으로 받은 값이에요 — 그렇게 말하세요."
    if errs:
        out["빠진것"] = errs
    out["안내"] = ("이 숫자를 그대로 쓰고 다시 암산하지 마세요. 말할 때 '오늘 환율(100엔 ≈ ○○원, ○월 ○일 기준)'을 한 번 밝히고, "
                 "항목별 원화와 '총 약 ○○만 원'을 말하세요. 빠진 비용(식비·교통 등)이 있으면 빠졌다고 한 줄.")
    return out
