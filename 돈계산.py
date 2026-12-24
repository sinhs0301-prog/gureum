"""계산기 — AI 가 머리로 셈하지 않게 식은 여기서 계산한다(더하기·빼기·곱하기·나누기·괄호·반올림, '980만'·'1억 2천만'·'3%' 같은 글자도 읽음). 글자 수 세기도."""
import ast
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
getcontext().prec = 40
INC = "부가세 포함"
EXC = "부가세 별도"


def half_up(x) -> int:
    return int(Decimal(x).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def won(n, label=None) -> str:
    try:
        v = int(n)
    except (TypeError, ValueError):
        return "-"
    s = f"{v:,}원"
    return f"{s}({label})" if label else s

_UNIT = {"억": 10 ** 8, "천만": 10 ** 7, "백만": 10 ** 6, "십만": 10 ** 5, "만": 10 ** 4, "천": 10 ** 3, "백": 100}
_PART = re.compile(r"((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*(억|천만|백만|십만|만|천|백)?")


def _num(s):
    return Decimal(s.replace(",", ""))


def korean_amounts(text: str) -> str:
    s = str(text or "")
    out, i = [], 0
    while i < len(s):
        m = _PART.match(s, i)
        if not m or (i > 0 and (s[i - 1].isalnum() and not s[i - 1].isdigit() and s[i - 1] not in "억만천백원")):
            out.append(s[i])
            i += 1
            continue
        total, last_unit, j = Decimal(0), None, i
        while True:
            m = _PART.match(s, j)
            if not m:
                break
            u = m.group(2)
            mult = _UNIT.get(u, 1)
            if last_unit is not None and mult >= last_unit:
                break
            total += _num(m.group(1)) * mult
            j = m.end()
            last_unit = mult
            if u is None:
                break
            k = j
            while k < len(s) and s[k] == " ":
                k += 1
            if k < len(s) and s[k].isdigit():
                j = k
                continue
            break
        while j < len(s) and s[j] == " " and j + 1 < len(s) and s[j + 1] == "원":
            j += 1
        if j < len(s) and s[j] == "원":
            j += 1
        out.append(f"({total.normalize():f})" if total == total.to_integral_value() else f"({total:f})")
        i = j
    return "".join(out)

_FUNCS = {"round", "반올림", "올림", "내림", "abs"}


def _eval(node):
    if isinstance(node, ast.Expression):
        return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return Decimal(str(node.value))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        v = _eval(node.operand)
        return v if isinstance(node.op, ast.UAdd) else -v
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        a, b = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Add):
            r = a + b
        elif isinstance(node.op, ast.Sub):
            r = a - b
        elif isinstance(node.op, ast.Mult):
            r = a * b
        else:
            if b == 0:
                raise ValueError("0 으로 나눌 수 없어요")
            r = a / b
        if abs(r) > Decimal(10) ** 18:
            raise ValueError("수가 너무 커요")
        return r
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _FUNCS and not node.keywords:
        if not 1 <= len(node.args) <= 2:
            raise ValueError("round(값, 자리) 꼴만 돼요")
        v = _eval(node.args[0])
        nd = int(_eval(node.args[1])) if len(node.args) == 2 else 0
        if not -12 <= nd <= 12:
            raise ValueError("자리 수가 너무 커요")
        q = Decimal(1).scaleb(-nd)
        f = node.func.id
        if f == "abs":
            return abs(v)
        mode = {"올림": "ROUND_CEILING", "내림": "ROUND_FLOOR"}.get(f, ROUND_HALF_UP)
        return v.quantize(q, rounding=mode)
    raise ValueError("숫자와 + - * / ( ) round() 만 쓸 수 있어요")


def _plain(d: Decimal, places=6) -> str:
    q = d.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    s = f"{q:,f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def _basis_label(basis):
    b = str(basis or "").replace(" ", "")
    if b in ("포함", "부가세포함", "incl", "inclusive", "vat_incl"):
        return INC
    if b in ("별도", "부가세별도", "excl", "exclusive", "vat_excl"):
        return EXC
    return None


def calc(expr, basis=None, percent=False):
    raw = str(expr or "").strip()
    if not raw:
        return {"오류": "계산할 식이 비어 있어요."}
    if len(raw) > 300:
        return {"오류": "식이 너무 길어요(300자까지)."}
    s = raw.replace("×", "*").replace("÷", "/").replace("x", "*").replace("X", "*").replace("−", "-").replace("–", "-")
    s = re.sub(r"(\d)\s*%", r"(\1/100)", s)
    s = korean_amounts(s)
    s = s.replace("원", "")
    if re.search(r"[^0-9\s+\-*/().,a-z반올림내]", s):
        return {"오류": "숫자와 + - * / ( ) round() 만 쓸 수 있어요.", "받은식": raw}
    try:
        tree = ast.parse(s, mode="eval")
        v = _eval(tree)
    except (SyntaxError, ValueError, InvalidOperation, ArithmeticError) as ex:
        return {"오류": f"계산하지 못했어요: {ex}", "받은식": raw}
    lab = _basis_label(basis)
    out = {"식": raw, "계산한식": s, "결과": _plain(v), "원단위": won(half_up(v), lab)}
    if not lab:
        out["원단위"] = won(half_up(v)) + "(부가세 기준 표시 없음 — 금액이면 말할 때 '부가세 포함/별도'를 꼭 붙이세요)"
    if percent:
        out.pop("원단위", None)
        out["퍼센트"] = f"{_plain(v * 100, 2)}%"
    out["안내"] = "이 숫자를 그대로 말하세요(다시 암산하지 마세요). 금액이면 부가세 포함/별도를 붙이세요."
    return out


def 세기(글, 찾기=None):
    글 = str(글 or "").replace("\r\n", "\n").strip("\n")
    if not 글.strip():
        return {"오류": "셀 글이 비어 있어요."}
    if len(글) > 20000:
        return {"오류": "글이 너무 길어요(2만 자까지)."}
    빈칸빼고 = lambda s: len(re.sub(r"\s", "", s))
    낱말 = 글.split()
    out = {"공백빼고": 빈칸빼고(글), "공백포함": len(글.replace("\n", "")), "낱말수": len(낱말)}
    줄 = [z.strip() for z in 글.split("\n") if z.strip()]
    if len(줄) > 1:
        out["줄수"] = len(줄)
        out["줄마다"] = [{"글": z[:40], "공백빼고": 빈칸빼고(z), "공백포함": len(z)} for z in 줄[:60]]
    횟수 = {}
    for z in (줄 if len(줄) > 1 else 낱말):
        횟수[z.strip(",.·")] = 횟수.get(z.strip(",.·"), 0) + 1
    if max(횟수.values()) > 1:
        out["서로다른것"] = len(횟수)
        out["되풀이"] = dict(sorted(횟수.items(), key=lambda x: -x[1])[:40])
    if 찾기:
        out["찾은것"] = {f: 글.lower().count(f.lower()) for f in [str(x) for x in (찾기 if isinstance(찾기, list) else [찾기])][:20] if f}
    out["안내"] = "이 숫자를 그대로 쓰세요(다시 세지 마세요)."
    return out
