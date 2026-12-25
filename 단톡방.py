"""AI 단톡방(공개판) — 사용자가 연결해 둔 여러 AI 에게 같은 질문을 동시에 물어 비교·종합한다.

· 이 모듈은 외부 서버나 OpenAI 클라이언트를 직접 만들지 않는다.
· 모든 AI 호출은 구름_본체._AI보내기("단톡방", ...) 를 감싼 ask_fn 으로만 보내므로
  구글 일정 막기 문(일정막기.gate)과 로컬/클라우드 정책을 그대로 지킨다."""
import asyncio
import re
import time

import 가림
import 언어

_역할안내 = {
    "ko": "당신은 여러 AI 가 함께 답하는 회의실의 참가자입니다. 핵심만 간결하고 정확하게 한국어로 답하세요(5~8줄 이내).",
    "en": "You are a participant in a multi-AI council room. Give a concise, accurate, actionable answer in English (5–8 lines).",
    "zh": "你是多 AI 讨论室的参与者。请用简洁、准确的简体中文给出核心观点（5~8 行以内）。",
    "ja": "あなたは複数 AI 会議室の参加者です。要点を簡潔かつ正確に日本語で答えてください（5〜8行以内）。",
}

_한개안내 = {
    "ko": "지금 연결된 AI 가 1개뿐이라 그 AI 로만 답했어요. 설정 → AI 모델에서 다른 AI(로컬·클라우드)를 추가하면 여러 AI 의 답을 한눈에 비교할 수 있어요.",
    "en": "Only 1 AI is connected right now, so only that AI replied. Add more local or cloud AIs in Settings → AI Models to compare multiple AIs side by side.",
    "zh": "当前仅连接了 1 个 AI。您可以在「设置 → AI 模型」中添加更多本地或云端 AI，即可同屏对比多个 AI 的回答。",
    "ja": "現在接続されている AI は 1 つだけです。「設定 → AI モデル」で他のローカル・クラウド AI を追加すると、複数 AI の回答を比較できます。",
}


def _생각빼기(text: str) -> str:
    return re.sub(r"<think>.*?(</think>|$)", "", str(text or ""), flags=re.S).strip()


def 대상고르기(brains: dict, names=None, max_models: int = 3) -> list:
    """연결된 두뇌 표(brains: {이름: 설정})에서 최대 max_models 개를 순서대로 고른다."""
    if not isinstance(brains, dict) or not brains:
        return []
    cap = max(1, min(5, int(max_models or 3)))
    if names:
        picked = [(n, brains[n]) for n in names if n in brains]
        if picked:
            return picked[:cap]
    return list(brains.items())[:cap]


async def 함께묻기(question: str, brains: dict, ask_fn, *, names=None, lang: str = "ko", max_models: int = 3, max_tokens: int = 700) -> dict:
    """연결된 여러 AI 에게 같은 질문을 동시에 묻고 결과를 모아 돌려준다."""
    q = str(question or "").strip()[:2000]
    if not q:
        return {"ok": False, "오류": "질문 내용을 입력해 주세요."}
    targets = 대상고르기(brains, names=names, max_models=max_models)
    if not targets:
        return {"ok": False, "오류": 언어.연결안내(lang)}
    code = 언어.정규화(lang)
    sys_msg = _역할안내.get(code, _역할안내["ko"])
    msgs = [{"role": "system", "content": sys_msg}, {"role": "user", "content": q}]

    async def one(name, cfg):
        t0 = time.monotonic()
        try:
            raw = await ask_fn(name, cfg, msgs, int(max_tokens))
            ans = 가림.mask(_생각빼기(raw))
            if not ans:
                return {"이름": name, "모델": str(cfg.get("모델") or ""), "ok": False, "답": "", "오류": "빈 응답", "초": round(time.monotonic() - t0, 2)}
            return {"이름": name, "모델": str(cfg.get("모델") or ""), "ok": True, "답": ans, "오류": "", "초": round(time.monotonic() - t0, 2)}
        except asyncio.TimeoutError:
            return {"이름": name, "모델": str(cfg.get("모델") or ""), "ok": False, "답": "", "오류": "시간 초과", "초": round(time.monotonic() - t0, 2)}
        except Exception as ex:  # noqa: BLE001
            code_err = getattr(ex, "status_code", None)
            why = f"오류 {code_err}" if code_err else type(ex).__name__
            return {"이름": name, "모델": str(cfg.get("모델") or ""), "ok": False, "답": "", "오류": why, "초": round(time.monotonic() - t0, 2)}

    results = await asyncio.gather(*(one(n, c) for n, c in targets))
    ok_cnt = sum(1 for r in results if r["ok"])
    note = _한개안내.get(code, _한개안내["ko"]) if len(brains) < 2 else ""
    return {"ok": ok_cnt > 0, "질문": q, "참여수": len(results), "성공수": ok_cnt, "응답": list(results), "안내": note}
