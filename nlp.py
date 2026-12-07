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
KOSAC_SENTI_PATH = os.path.join(DATA_DIR, "kosac_senti.txt")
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


# ── 문장 감정 모델 (선택: torch·transformers가 설치돼 있을 때만) ───────────
# 사전 점수가 0인 글(감정 단어 없이 "충전이 안 돼요" 같은 글)만 이 모델로 판정한다.
# 긍정·부정은 KcBERT 3분류(SENTI_MODEL), 감정 이름은 train_kobert.py로 학습한 KoBERT 7감정(EMOTION_MODEL)이 맡는다.
# KoBERT를 극성 판정에 쓰지 않는 이유: 카페 글 24문장 점검에서 질문·정보 글을 거의 다 '행복'으로 봐 14/24 (KcBERT 19/24)
_LOCAL_MODEL = os.path.join(os.path.dirname(__file__), "models", "kobert-emotion")
SENTI_MODEL = os.environ.get("SENTI_MODEL", "alsgyu/sentiment-analysis-fine-tuned-model")
EMOTION_MODEL = os.environ.get("EMOTION_MODEL") or _LOCAL_MODEL
# 모델 파일(350MB)은 저장소에 못 넣어 GitHub 릴리스에 두고, 없으면 처음 켤 때 받는다
EMOTION_MODEL_URL = "https://github.com/Ziikite/navercrawlerv2/releases/download/kobert-emotion-v1/kobert-emotion.zip"
# shortcut: alsgyu 모델은 카드에 라벨 순서가 없어 점검 문장 24개로 추정(부정·중립·긍정), 다른 모델로 바꾸면 다시 확인
_GENERIC_LABELS = ("negative", "neutral", "positive")
# 7감정(AI 허브 대화 음성 데이터셋) → 긍정/부정/중립. 놀람은 좋고 나쁨이 갈리지 않아 중립
_EMOTION_POLARITY = {"행복": "positive", "중립": "neutral", "놀람": "neutral",
                     "공포": "negative", "분노": "negative", "슬픔": "negative", "혐오": "negative"}
_models: dict[str, tuple] = {}   # "senti"/"emotion" → (토크나이저, 모델, [(극성, 감정 이름)])
_model_ready = False
_model_error: Optional[str] = None
_model_lock = threading.Lock()


def _off(path: str) -> bool:
    return path.lower() in ("", "off", "none")


def _load_model(path: str) -> tuple:
    from transformers import AutoModelForSequenceClassification, AutoTokenizer
    if os.path.exists(os.path.join(path, "spiece.model")):   # KoBERT(SentencePiece)
        from kobert_tok import KoBERTTokenizer
        tok = KoBERTTokenizer.from_pretrained(path)
    else:
        tok = AutoTokenizer.from_pretrained(path)
    model = AutoModelForSequenceClassification.from_pretrained(path).eval()
    names = [model.config.id2label[i] for i in range(model.config.num_labels)]
    labels = ([(_EMOTION_POLARITY[n], n) for n in names] if all(n in _EMOTION_POLARITY for n in names)
              else [(p, None) for p in _GENERIC_LABELS])
    return tok, model, labels


def _download_emotion_model():
    import tempfile
    import urllib.request
    import zipfile
    root = os.path.dirname(_LOCAL_MODEL)
    os.makedirs(root, exist_ok=True)
    print("KoBERT 감정 모델 내려받는 중 (약 340MB, 처음 한 번만)…", flush=True)
    with tempfile.NamedTemporaryFile(suffix=".zip", dir=root, delete=False) as f:
        tmp = f.name
    try:
        urllib.request.urlretrieve(EMOTION_MODEL_URL, tmp)
        with zipfile.ZipFile(tmp) as z:
            names = z.namelist()
            if not all(n.startswith("kobert-emotion/") and ".." not in n for n in names):
                raise ValueError("예상과 다른 압축 파일")
            z.extractall(root)
    finally:
        os.remove(tmp)


def init_model():
    global _model_ready, _model_error
    with _model_lock:
        if _model_ready:
            return
        if _off(SENTI_MODEL):
            _model_error = "꺼짐"
            return
        try:
            import torch  # noqa: F401  설치 여부 확인
            import transformers  # noqa: F401
        except ModuleNotFoundError:
            _model_error = "미설치"
            return
        try:
            _models["senti"] = _load_model(SENTI_MODEL)
        except Exception as exc:
            _model_error = str(exc)[:80]
            return
        if not _off(EMOTION_MODEL):
            try:
                if EMOTION_MODEL == _LOCAL_MODEL and not os.path.exists(os.path.join(_LOCAL_MODEL, "config.json")):
                    _download_emotion_model()
                _models["emotion"] = _load_model(EMOTION_MODEL)
            except Exception as exc:   # 감정 이름은 덤이라 실패해도 극성 판정은 계속
                print("감정 모델 로드 실패:", exc)
        _model_ready, _model_error = True, None   # 감정 모델까지 시도한 뒤에 준비 완료 (화면 배지에 최종 이름이 보이도록)


def _short(path: str) -> str:
    return "KoBERT 7감정 (직접 학습)" if path == _LOCAL_MODEL else path.rsplit("/", 1)[-1]


def model_status() -> dict:
    name = _short(SENTI_MODEL) + (" + 감정 " + _short(EMOTION_MODEL) if "emotion" in _models else "")
    return {"ready": _model_ready, "error": _model_error, "name": name}


def _run(key: str, texts: list[str], batch: int) -> list[list[float]]:
    import torch
    tok, model, _ = _models[key]
    probs = []
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            enc = tok(texts[i:i + batch], padding=True, truncation=True, max_length=128, return_tensors="pt")
            probs += model(**enc).logits.softmax(-1).tolist()
    return probs


def _model_predict(texts: list[str], batch: int = 32) -> Optional[list[tuple[str, float, Optional[str]]]]:
    """(극성, 극성 확률, 감정 이름). 극성 확률은 같은 극성 감정들의 확률 합.
    감정 이름은 감정 모델에서 극성이 같은 감정 중 가장 높은 것 (극성과 어긋난 감정은 보여주지 않음)."""
    if not _model_ready or not texts:
        return None
    labels = _models["senti"][2]
    emo = _models.get("emotion")
    emo_probs = _run("emotion", texts, batch) if emo else None
    out: list[tuple[str, float, Optional[str]]] = []
    for j, p in enumerate(_run("senti", texts, batch)):
        by_pol: dict[str, float] = defaultdict(float)
        for (pol, _), v in zip(labels, p):
            by_pol[pol] += v
        pol = max(by_pol, key=by_pol.get)
        name = labels[max(range(len(p)), key=p.__getitem__)][1]
        if emo_probs:   # 중립 글에 '놀람'처럼 붙으면 오해를 사서 긍정·부정 글에만 감정 이름을 붙인다
            same = [(v, n) for (ep, n), v in zip(emo[2], emo_probs[j]) if ep == pol]
            name = max(same)[1] if same and pol != "neutral" else None
        out.append((pol, round(by_pol[pol], 2), name))
    return out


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
        for path, src in ((SENTI_PATH, "KNU"), (KOSAC_SENTI_PATH, "KOSAC"), (CUSTOM_SENTI_PATH, "보완")):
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
        _load_context_rules()
        _senti_loaded = True
    except Exception as exc:
        _senti_error = str(exc)


CONTEXT_RULES_PATH = os.path.join(DATA_DIR, "context_rules.txt")
_context_rules: list[tuple[re.Pattern, re.Pattern, float, str]] = []  # (대상→변화, 변화→대상, 점수, 대표 표현)


def _load_context_rules():
    _context_rules.clear()
    if not os.path.exists(CONTEXT_RULES_PATH):
        return
    with open(CONTEXT_RULES_PATH, encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if line.startswith("#") or len(parts) < 3:
                continue
            try:
                score = float(parts[2])
            except ValueError:
                continue
            t = "|".join(re.escape(w.strip()) for w in parts[0].split("|") if w.strip())
            c = "|".join(re.escape(w.strip()) for w in parts[1].split("|") if w.strip())
            if not t or not c:
                continue
            _context_rules.append((
                re.compile(rf"(?P<t>{t})[^.!?\n,]{{0,10}}?(?P<c>{c})"),
                # '급락한 엔화'처럼 변화 표현이 대상을 바로 꾸미는 경우만 (하락에 엔화 ×)
                re.compile(rf"(?P<c>{c})(?:한|된|하는|되는|진|던)?\s?(?P<t>{t})"),
                score, parts[1].split("|")[0].strip()))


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
            return [(t.form, t.tag.split("-")[0], t.start, t.lemma or t.form) for t in _kiwi.tokenize(text)]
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

    # 0) 맥락 규칙: '엔화 급락'처럼 대상에 따라 뜻이 바뀌는 변화 표현은 사전 점수 대신 규칙 점수
    # shortcut: '엔화가 떨어지지 않았다' 같은 부정어는 반영 안 함, 오탐 사례가 나오면 2) 의 반전 로직 재사용
    for fwd, rev, rscore, label in _context_rules:
        for m in [*fwd.finditer(text), *rev.finditer(text)]:
            cs, ce = m.span("c")
            if any(a <= cs < b for a, b in covered):
                continue
            covered.append((cs, ce))
            evidence.append({"term": f"{m.group('t')} {label}", "score": rscore,
                             "note": f"맥락 규칙 {m.group('t')}+{m.group('c')} → {_fmt(rscore)} (context_rules.txt, 사전 점수 대신)"})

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
    texts = [" ".join(_strip_html(it.get("title", "") + " " + it.get("description", "")).split())
             for it in items]
    try:
        preds = _model_predict(texts)
    except Exception as exc:          # 모델이 실패해도 사전 방식 결과는 낸다
        print(f"[WARN] 감정 모델: {exc}")
        preds = None
    for i, item in enumerate(items):
        text = item.get("title", "") + " " + item.get("description", "")
        s, evidence = _score_text(text, exclude)
        label = "positive" if s > 0 else ("negative" if s < 0 else "neutral")
        m_label, m_conf, m_emotion = preds[i] if preds else (None, None, None)
        source = "사전"
        if s == 0 and m_label:
            label, source = m_label, "AI 모델"
        records.append({
            "label_source": source,
            "model_label": m_label,
            "model_conf": m_conf,
            "model_emotion": m_emotion,
            "disagree": bool(m_label and s != 0 and m_label != label),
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
    pos = sum(1 for r in records if r["label"] == "positive")
    neg = sum(1 for r in records if r["label"] == "negative")
    neu = len(records) - pos - neg
    avg = round(sum(scores) / len(scores), 3) if scores else 0
    sorted_all = sorted(records, key=lambda x: x["score"], reverse=True)
    return {
        "positive": pos, "negative": neg, "neutral": neu,
        "average_score": avg,
        "top_positive": [r for r in sorted_all if r["score"] > 0][:5],
        "top_negative": [r for r in sorted_all[::-1] if r["score"] < 0][:5],
        "excluded_terms": sorted(exclude),
        "model": {"name": model_status()["name"], "used": preds is not None,
                  "decided": sum(1 for r in records if r["label_source"] == "AI 모델"),
                  "disagree": sum(1 for r in records if r["disagree"])},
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
