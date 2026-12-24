"""AI 가 보낸 도구 인자를 안전하게 읽기(참·거짓 글자 등)."""
_TRUE = {"true", "1", "yes", "y", "예", "네", "응", "참", "on"}


def 참(v) -> bool:
    if v is True:
        return True
    if v is None or v is False:
        return False
    if isinstance(v, (int, float)):
        return v == 1
    if isinstance(v, str):
        return v.strip().lower() in _TRUE
    return False


def 불리언_정리(args, keys) -> list:
    out = []
    if not isinstance(args, dict) or not keys:
        return out
    for k in list(args):
        if k in keys:
            v = args[k]
            if v is not None and not isinstance(v, bool):
                args[k] = 참(v)
                out.append((k, v))
    return out


def 불리언_키(properties) -> set:
    out = set()
    for k, spec in (properties or {}).items():
        if isinstance(spec, dict) and spec.get("type") == "boolean":
            out.add(k)
    return out
