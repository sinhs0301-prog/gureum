"""시험용 켜기 — 본체를 그대로 켜고, 로그인 창과 연결 목록에 '지어낸 로그인 화면' 하나만 더한다. 화면에서 눌러 보는 시험·그림 찍기용.
  python 본체_깔린크롬.py
이 PC 에 깔린 크롬·엣지를 구름 전용 프로필(시험 자료 폴더 안)로 안 보이게 띄운다 — 새로 받는 것 없음, 여는 포트 없음.
지어낸 화면은 이 파일 안의 글(data: 주소)이라 어느 사이트에도 접속하지 않는다. 출고하는 본체 코드에는 시험용 갈고리가 없다.
시험에서만 쓰는 길: GET /api/_시험/넣은값 = 지어낸 화면의 칸에 들어간 글자 수와 눌린 단추(글자 자체는 돌려주지 않음)."""
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
sys.path.insert(0, SRC)
sys.argv = [os.path.join(SRC, "구름_본체.py")]

import 로그인창  # noqa: E402

쪽 = """<!doctype html><html lang="ko"><head><meta charset="utf-8"><title>지어낸 로그인</title><style>
body{margin:0;font:16px 'Malgun Gothic',sans-serif;background:#f4f6f8;color:#1c2430}
.box{max-width:340px;margin:48px auto 0;background:#fff;border:1px solid #dde3ea;border-radius:14px;padding:26px 24px}
h1{font-size:21px;margin:0 0 4px}p{margin:0 0 18px;color:#66707c;font-size:14px}
label{display:block;font-size:13.5px;margin:12px 0 5px;color:#44505c}
input{width:100%;box-sizing:border-box;font:16px inherit;padding:11px 12px;border:1px solid #c5ced8;border-radius:9px}
input:focus{outline:2px solid #3a7bd5;border-color:#3a7bd5}
button{margin-top:20px;width:100%;font:700 16px inherit;padding:12px;border:0;border-radius:9px;background:#2f6fd0;color:#fff}
#done{display:none;margin-top:16px;color:#17693f;font-weight:700}</style></head><body>
<div class="box"><h1>가상 상점</h1><p>지어낸 로그인 화면입니다(시험용).</p>
<form onsubmit="document.getElementById('done').style.display='block';window.__누름=1;return false">
<label for="id">아이디</label><input id="id" autocomplete="off">
<label for="pw">비밀번호</label><input id="pw" type="password" autocomplete="off">
<button>로그인</button></form><div id="done">로그인 단추가 눌렸어요(지어낸 화면이라 아무 데도 보내지 않음).</div></div></body></html>"""
로그인창.로그인자리["시험"] = ("가상 상점", "data:text/html;charset=utf-8," + urllib.parse.quote(쪽))

import 사이트연결  # noqa: E402

# 연결 목록·로그인 카드에도 같은 지어낸 곳을 한 줄 넣는다. 지어낸 화면은 쿠키를 만들지 않으므로 창을 닫으면 '로그인은 확인되지 않았어요'가 맞는 답이다.
사이트연결.사이트표["시험"] = {"이름": "가상 상점", "분류": "시험", "부르는말": ["가상 상점", "가상상점"], "쿠키주소": ["https://gasang-sangjeom.example/"], "쿠키": ["SID"],
                       "읽는도메인": ["gasang-sangjeom.example"], "읽을곳": {}, "유지안내": "지어낸 화면이라 로그인 정보가 남지 않아요(시험용)."}

import 구름_본체  # noqa: E402


async def _typed():
    w = 로그인창.하나().창
    if not w:
        return {"ok": False}
    v = await w.탭.값("JSON.stringify([document.getElementById('id').value.length, document.getElementById('pw').value.length, window.__누름 ? 1 : 0, document.activeElement.id])")
    return {"ok": True, "값": v}


구름_본체.app.add_api_route("/api/_시험/넣은값", _typed, methods=["GET"])
_r = 구름_본체.app.router.routes
_r.insert(0, _r.pop())          # 본체의 '아직 없는 기능' 받이보다 앞에 둠

구름_본체.main()
