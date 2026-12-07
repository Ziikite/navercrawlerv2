import asyncio
import os
import re
import threading
from collections import Counter, defaultdict
from typing import Optional

import httpx

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
SENTI_PATH = os.path.join(DATA_DIR, "SentiWord_Dict.txt")
CUSTOM_SENTI_PATH = os.path.join(DATA_DIR, "custom_senti.txt")
SENTI_URL = "https://raw.githubusercontent.com/park1200656/KnuSentiLex/master/SentiWord_Dict.txt"

# ── Kiwi (kiwipiepy) 초기화 ─────────────────────────────────────
_kiwi = None
_kiwi_ready = False
_kiwi_error: Optional[str] = None
_kiwi_lock = threading.Lock()


def init_okt():
    """기존 main.py 호출 인터페이스 유지 — 내부에서는 Kiwi 초기화."""
    global _kiwi, _kiwi_ready, _kiwi_error
    with _kiwi_lock:
        if _kiwi_ready:
            return
        try:
            from kiwipiepy import Kiwi
            _kiwi = Kiwi()
            _kiwi_ready = True
        except Exception as exc:
            _kiwi_error = str(exc)


def okt_status() -> dict:
    """기존 API 응답 키 유지."""
    return {"ready": _kiwi_ready, "error": _kiwi_error}


# ── KNU SentiLex ────────────────────────────────────────────────
_senti: dict[str, int] = {}
_senti_src: dict[str, str] = {}          # 단어 → 출처(KNU/보완)
_phrase_index: dict[str, list[str]] = {}  # 구문 첫 어절 → 구문 목록(긴 것 먼저)
_senti_loaded = False
_senti_error: Optional[str] = None


async def load_senti():
    global _senti, _senti_loaded, _senti_error
    if _senti_loaded:
        return
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(SENTI_PATH):
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                r = await client.get(SENTI_URL)
                r.raise_for_status()
                with open(SENTI_PATH, "wb") as f:
                    f.write(r.content)
        except Exception as exc:
            _senti_error = str(exc)
            return
    try:
        for path, src in ((SENTI_PATH, "KNU"), (CUSTOM_SENTI_PATH, "보완")):
            if not os.path.exists(path):
                continue
            with open(path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    parts = line.split("\t")
                    if len(parts) < 2:
                        continue
                    word = parts[0].strip()
                    try:
                        pol = int(parts[-1].strip())
                    except ValueError:
                        continue
                    if word and pol == 0 and src == "보완":
                        _senti.pop(word, None)            # 보완 사전의 0 = KNU 단어 제외
                        _senti.pop(word[:-1] if word.endswith("다") else word + "다", None)
                        continue
                    if word and pol != 0:
                        _senti[word] = pol
                        _senti_src[word] = src
                        if word.endswith("다"):
                            _senti[word[:-1]] = pol
                            _senti_src[word[:-1]] = src
        # KNU의 절반 이상은 "가누지 못하다" 같은 구문 → 어미 '다'를 뗀 형태로 본문에서 찾는다
        phrases: dict[str, list[str]] = defaultdict(list)
        for w in _senti:
            if " " in w and len(w.replace(" ", "")) >= 3:
                phrases[w.split(" ", 1)[0]].append(w)
        for k in phrases:
            phrases[k].sort(key=len, reverse=True)
        _phrase_index.clear()
        _phrase_index.update(phrases)
        _senti_loaded = True
    except Exception as exc:
        _senti_error = str(exc)


def senti_status() -> dict:
    return {"loaded": _senti_loaded, "size": len(_senti), "error": _senti_error}


# ── 불용어 ──────────────────────────────────────────────────────
STOPWORDS = {
    "것","수","등","때","더","이","그","저","안","못",
    "위","잘","일","면","중","후","내","년","월","일",
    "경우","지난","때문","통해","위해","대해","관련","대한",
    "따른","따라","대로","이후","이전","현재","이번","지금",
    "최근","오늘","내일","어제","관계","부분","방법","상황",
    "기자","뉴스","기사","보도","기준","사실","문제","내용",
    "결과","이유","측면","차원","가능","필요","정도","기간",
}

# Kiwi 명사 품사 태그
_NOUN_TAGS = {"NNG", "NNP", "NNB", "NR", "NP"}


def _strip_html(text: str) -> str:
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"&\w+;", " ", text)


def extract_nouns(text: str) -> list[str]:
    """명사 추출 — Kiwi 우선, 실패 시 정규식 폴백."""
    text = _strip_html(text)
    if _kiwi_ready and _kiwi:
        try:
            tokens = _kiwi.tokenize(text)
            return [
                t.form for t in tokens
                if t.tag in _NOUN_TAGS and len(t.form) > 1 and t.form not in STOPWORDS
            ]
        except Exception:
            pass
    # 폴백: 한글 2글자 이상 단어 추출
    return [w for w in re.findall(r"[가-힣]{2,}", text) if w not in STOPWORDS]


# ── 분석 함수 (변경 없음) ────────────────────────────────────────
def freq_analysis(items: list[dict], labels: Optional[list[str]] = None,
                  top_n: int = 30) -> list[dict]:
    """키워드 빈도 + 그 키워드가 나온 게시글의 감정별 등장 횟수."""
    counter: Counter = Counter()
    by_label: dict[str, Counter] = defaultdict(Counter)
    for i, item in enumerate(items):
        text = item.get("title", "") + " " + item.get("description", "")
        nouns = extract_nouns(text)
        counter.update(nouns)
        lab = labels[i] if labels else "neutral"
        for w in nouns:
            by_label[w][lab] += 1
    return [{"word": w, "count": c,
             "positive": by_label[w]["positive"],
             "negative": by_label[w]["negative"],
             "neutral": by_label[w]["neutral"]}
            for w, c in counter.most_common(top_n)]


# ── 감정 채점 규칙 ───────────────────────────────────────────────
_SENTI_TAGS = {"NNG", "NNP", "XR", "VA", "VV", "MAG", "IC"}
_CONTENT_TAGS = {"NNG", "NNP", "VV", "VA", "XR"}
_NOUN_LIKE = {"NNG", "NNP", "XSN"}
_NEG_BEFORE = {"안", "못"}                          # 안 좋다, 못 믿겠다
_NEG_AFTER = {"않", "못하", "못", "없", "없이", "아니"}  # 좋지 않다, 걱정 없이
_INTENSIFIERS = {"매우", "너무", "정말", "진짜", "아주", "굉장히", "엄청", "완전",
                 "몹시", "무척", "대단히", "너무나", "참"}
_INTENSITY = 1.5


def _tokens(text: str) -> list[tuple[str, str, int, str]]:
    """(형태, 품사, 시작위치, 원형) — Kiwi 실패 시 어절 단위 폴백."""
    if _kiwi_ready and _kiwi:
        try:
            return [(t.form, t.tag, t.start, t.lemma or t.form) for t in _kiwi.tokenize(text)]
        except Exception:
            pass
    return [(m.group(), "NNG", m.start(), m.group()) for m in re.finditer(r"[가-힣]{2,}", text)]


def _fmt(v: float) -> str:
    v = round(v, 1)
    v = int(v) if v == int(v) else v
    return f"+{v}" if v > 0 else str(v)


def _score_text(text: str, exclude: frozenset = frozenset()) -> tuple[float, list[dict]]:
    """점수와 근거 목록을 함께 반환. 근거 = 점수에 반영된 표현과 적용 규칙."""
    text = " ".join(_strip_html(text).split())
    evidence: list[dict] = []
    # 검색어가 나온 자리는 채점하지 않음 (본문 다른 곳의 같은 단어는 채점)
    covered: list[tuple[int, int]] = [
        (m.start(), m.end()) for q in exclude for m in re.finditer(re.escape(q), text)]

    # 1) 사전의 여러 어절 구문 (부정 표현이 이미 포함돼 있어 반전 규칙은 적용하지 않음)
    free_from = 0
    for m in re.finditer(r"\S+", text):
        if m.start() < free_from or any(a <= m.start() < b for a, b in covered):
            continue
        for ph in _phrase_index.get(m.group(), ()):
            stem = ph[:-1] if ph.endswith("다") else ph
            if text.startswith(stem, m.start()):
                end = m.start() + len(stem)
                covered.append((m.start(), end))
                free_from = end
                evidence.append({"term": ph, "score": _senti[ph],
                                 "note": f"사전 구문 ({_senti_src.get(ph, 'KNU')})"})
                break

    # 2) 형태소 단위 + 부정어 반전 + 강조어 가중
    toks = _tokens(text)
    for i, (form, tag, start, lemma) in enumerate(toks):
        if tag not in _SENTI_TAGS or any(a <= start < b for a, b in covered):
            continue
        key = next((k for k in (lemma, form, form + "다") if len(k) >= 2 and k in _senti), None)
        if not key or key in _INTENSIFIERS:
            continue
        # 복합명사의 앞부분(질병+관리청, 장애인+복지관, 희망+가격)은 감정 표현이 아님
        if tag in ("NNG", "NNP") and i + 1 < len(toks) and toks[i + 1][1] in _NOUN_LIKE \
                and toks[i + 1][2] == start + len(form):
            continue
        base = _senti[key]
        score, notes = float(base), [f"{_senti_src.get(key, 'KNU')} 사전 {_fmt(base)}"]

        negator = None
        if i > 0 and toks[i - 1][0] in _NEG_BEFORE and toks[i - 1][1] == "MAG":
            negator = toks[i - 1][0]
        else:
            for f2, t2, _, _ in toks[i + 1:i + 5]:
                if f2 in _NEG_AFTER:
                    negator = f2
                    break
                if t2 in _CONTENT_TAGS:
                    break
        if negator:
            score = -score
            notes.append(f"부정어 '{negator}' → 반전")

        prev = toks[i - 2] if negator and i > 1 and toks[i - 1][0] == negator else (toks[i - 1] if i > 0 else None)
        if prev and prev[0] in _INTENSIFIERS:
            score *= _INTENSITY
            notes.append(f"강조어 '{prev[0]}' ×{_INTENSITY}")

        evidence.append({"term": key, "score": round(score, 1), "note": " · ".join(notes)})

    # 같은 표현은 글당 한 번만 반영 (제목·요약 반복, 공고문 반복 단어로 점수가 부풀지 않게)
    merged: dict[tuple, dict] = {}
    for e in evidence:
        k = (e["term"], e["score"])
        if k in merged:
            merged[k]["n"] += 1
        else:
            merged[k] = {**e, "n": 1}
    evidence = []
    for e in merged.values():
        if e.pop("n") > 1:
            e["note"] += " · 반복 등장, 1회만 반영"
        evidence.append(e)
    return round(sum(e["score"] for e in evidence), 1), evidence



def _resolve_date(item: dict) -> str:
    """parsed_date 우선, 없으면 원본 필드에서 직접 추출."""
    # 1) 이미 파싱된 날짜
    d = item.get("parsed_date")
    if d:
        return str(d)
    # 2) postdate (YYYYMMDD → YYYY-MM-DD)
    pd = (item.get("postdate") or "").strip()
    if pd and len(pd) == 8 and pd.isdigit():
        return f"{pd[:4]}-{pd[4:6]}-{pd[6:8]}"
    # 3) pubDate (RFC 2822 → 앞 날짜 부분만)
    try:
        pub = (item.get("pubDate") or "").strip()
        if pub:
            from email.utils import parsedate_to_datetime
            return parsedate_to_datetime(pub).date().isoformat()
    except Exception:
        pass
    return ""

def sentiment_analysis(items: list[dict], query: str = "") -> dict:
    # 검색어 자체가 감정어면(예: '행복주택'의 '행복') 모든 글이 한쪽으로 쏠리므로 채점에서 뺀다
    exclude = frozenset(w for w in query.split() if w)
    records = []
    for item in items:
        text = item.get("title", "") + " " + item.get("description", "")
        s, evidence = _score_text(text, exclude)
        label = "positive" if s > 0 else ("negative" if s < 0 else "neutral")
        records.append({
            "title": item.get("title", ""),
            "link": item.get("link", ""),
            "date": _resolve_date(item),
            "score": s,
            "label": label,
            "pos_score": round(sum(e["score"] for e in evidence if e["score"] > 0), 1),
            "neg_score": round(sum(e["score"] for e in evidence if e["score"] < 0), 1),
            "evidence": evidence,
        })
    scores = [r["score"] for r in records]
    pos = sum(1 for s in scores if s > 0)
    neg = sum(1 for s in scores if s < 0)
    neu = len(scores) - pos - neg
    avg = round(sum(scores) / len(scores), 3) if scores else 0
    sorted_all = sorted(records, key=lambda x: x["score"], reverse=True)
    return {
        "positive": pos, "negative": neg, "neutral": neu,
        "average_score": avg,
        "top_positive": [r for r in sorted_all if r["score"] > 0][:5],
        "top_negative": [r for r in sorted_all[::-1] if r["score"] < 0][:5],
        "excluded_terms": sorted(exclude),
        "timeline": _sentiment_timeline(records),
        "terms": _term_analysis(items, records, exclude),
        "articles": records,   # ← 게시글별 감정 점수 전체
    }


def _term_analysis(items: list[dict], records: list[dict], exclude: frozenset,
                   top_n: int = 20, top_rel: int = 10) -> dict:
    """감정 표현별 등장 수·비중 + 그 표현이 나온 글의 연관 명사(표현 등장 글 대비 %)."""
    docs: dict[tuple[str, str], list[set[str]]] = defaultdict(list)
    for item, rec in zip(items, records):
        nouns = None
        for e in rec["evidence"]:
            pol = "positive" if e["score"] > 0 else "negative"
            # 부정어로 뒤집힌 표현은 원래 단어와 구분 ('좋다'가 '좋지 않다'로 쓰인 경우)
            term = e["term"] + (" (부정됨)" if "반전" in e["note"] else "")
            if nouns is None:
                text = item.get("title", "") + " " + item.get("description", "")
                nouns = {n for n in extract_nouns(text) if n not in exclude}
            docs[(pol, term)].append(nouns)
    out: dict[str, list[dict]] = {"positive": [], "negative": []}
    for pol in out:
        terms = {t: d for (p, t), d in docs.items() if p == pol}
        total = sum(len(d) for d in terms.values())
        for t, d in sorted(terms.items(), key=lambda x: -len(x[1]))[:top_n]:
            rel = Counter(n for s in d for n in s if n not in t)
            out[pol].append({
                "term": t, "count": len(d), "share": round(len(d) / total * 100, 1),
                "related": [{"word": w, "count": c, "share": round(c / len(d) * 100, 1)}
                            for w, c in rel.most_common(top_rel)],
            })
    return out


def _sentiment_timeline(records: list[dict]) -> list[dict]:
    by_date: dict[str, list[int]] = defaultdict(list)
    for r in records:
        d = r.get("date") or "unknown"
        by_date[d].append(r["score"])
    result = []
    for d in sorted(by_date):
        if d == "unknown":
            continue
        vals = by_date[d]
        result.append({"date": d, "avg": round(sum(vals) / len(vals), 2), "count": len(vals)})
    return result[-30:]


def network_analysis(items: list[dict], labels: Optional[list[str]] = None,
                     top_n: int = 30, min_edge: int = 2) -> dict:
    all_tokens: list[str] = []
    article_token_sets: list[set[str]] = []
    for item in items:
        text = item.get("title", "") + " " + item.get("description", "")
        tokens = extract_nouns(text)
        all_tokens.extend(tokens)
        article_token_sets.append(set(tokens))
    counter = Counter(all_tokens)
    top_words: set[str] = {w for w, _ in counter.most_common(top_n)}
    cooccur: dict[tuple[str, str], int] = defaultdict(int)
    for token_set in article_token_sets:
        filtered = sorted(token_set & top_words)
        for i, w1 in enumerate(filtered):
            for w2 in filtered[i + 1:]:
                cooccur[(w1, w2)] += 1
    edges = [
        {"source": a, "target": b, "weight": c}
        for (a, b), c in cooccur.items() if c >= min_edge
    ]
    connected = {e["source"] for e in edges} | {e["target"] for e in edges}
    # 노드 감정 = 그 단어가 나온 게시글의 감정 (명사 자체는 감정 사전에 거의 없어 중립이 됨)
    docs: dict[str, Counter] = defaultdict(Counter)
    for i, token_set in enumerate(article_token_sets):
        for w in token_set & top_words:
            docs[w][labels[i] if labels else "neutral"] += 1
    nodes = []
    for w in top_words:
        if w not in connected:
            continue
        p, n = docs[w]["positive"], docs[w]["negative"]
        nodes.append({"id": w, "label": w, "value": counter[w],
                      "sentiment": 1 if p > n else (-1 if n > p else 0),
                      # -1(부정 글만) ~ +1(긍정 글만), 감정이 드러난 글 중 비율
                      "tone": round((p - n) / (p + n), 2) if p + n else 0,
                      "pos_docs": p, "neg_docs": n, "neu_docs": docs[w]["neutral"]})
    return {"nodes": nodes, "edges": edges}
