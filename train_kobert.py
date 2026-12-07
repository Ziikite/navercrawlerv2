"""KoBERT 7감정 분류 모델 학습 — AI 허브 '감정 분류를 위한 대화 음성 데이터셋'의 CSV(발화문·상황 열).

방법은 https://bbarry-lee.github.io/ai-tech/KoBERT를-활용한-감정분류-모델-구현.html 과 같다
(skt/kobert-base-v1, max_len 64, batch 64, 5 epoch, lr 5e-5, warmup 10%, cosine, dropout 0.5, grad clip 1, 8:2 분할).
옛 mxnet·gluonnlp 대신 transformers로 다시 짰고, 블로그와 달리 중복 문장을 빼고 학습 데이터를 섞는다.

사용:
  python train_kobert.py 데이터/*.csv                 # 결과: models/kobert-emotion/
  python train_kobert.py 데이터/*.csv --limit 200 --epochs 1   # 빠른 점검
학습이 끝나면 분석기가 models/kobert-emotion 을 자동으로 쓴다 (SENTI_MODEL로 다른 경로 지정 가능).
"""
import argparse
import csv
import json
import os
import random
import time
from collections import Counter

import torch
from torch.utils.data import DataLoader
from transformers import AutoModelForSequenceClassification, get_cosine_schedule_with_warmup

from kobert_tok import KoBERTTokenizer

# 블로그와 같은 순서 (fear 0 … disgust 6)
LABELS = ["fear", "surprise", "angry", "sadness", "neutral", "happiness", "disgust"]
KO = {"fear": "공포", "surprise": "놀람", "angry": "분노", "sadness": "슬픔",
      "neutral": "중립", "happiness": "행복", "disgust": "혐오"}
ALIAS = {"sad": "sadness", "anger": "angry"}  # 4차·5차년도 CSV의 표기


def read_csv(path: str) -> list[tuple[str, str]]:
    for enc in ("cp949", "utf-8-sig", "utf-8"):
        try:
            with open(path, encoding=enc, newline="") as f:
                rows = list(csv.DictReader(f))
            break
        except UnicodeDecodeError:
            continue
    else:
        raise SystemExit(f"{path}: 인코딩을 알 수 없습니다")
    if not rows or "발화문" not in rows[0] or "상황" not in rows[0]:
        raise SystemExit(f"{path}: '발화문'·'상황' 열이 없습니다 (열: {list(rows[0]) if rows else '없음'})")
    labs = (r["상황"].strip().lower() for r in rows)
    return [(r["발화문"].strip(), ALIAS.get(l, l)) for r, l in zip(rows, labs)]


def load(paths: list[str]) -> list[tuple[str, int]]:
    seen, data, skipped = set(), [], Counter()
    for p in paths:
        for text, lab in read_csv(p):
            if not text or lab not in LABELS:
                skipped[lab or "(빈 값)"] += 1
                continue
            if (text, lab) in seen:
                skipped["중복"] += 1
                continue
            seen.add((text, lab))
            data.append((text, LABELS.index(lab)))
    if skipped:
        print("제외:", dict(skipped))
    return data


def split(data, test_size=0.2, seed=32):
    """감정별 비율을 유지한 8:2 분할."""
    rnd = random.Random(seed)
    train, test = [], []
    for k in range(len(LABELS)):
        part = [d for d in data if d[1] == k]
        rnd.shuffle(part)
        n = round(len(part) * test_size)
        test += part[:n]
        train += part[n:]
    rnd.shuffle(train)
    return train, test


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csv", nargs="+")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "models", "kobert-emotion"))
    ap.add_argument("--epochs", type=int, default=5)
    ap.add_argument("--batch", type=int, default=64)
    ap.add_argument("--max-len", type=int, default=64)
    ap.add_argument("--lr", type=float, default=5e-5)
    ap.add_argument("--limit", type=int, default=0, help="점검용: 이 개수만 사용")
    a = ap.parse_args()

    torch.manual_seed(32)
    data = load(a.csv)
    if a.limit:
        data = random.Random(32).sample(data, min(a.limit, len(data)))
    train, test = split(data)
    print(f"학습 {len(train):,} · 시험 {len(test):,} · 감정별", {KO[LABELS[k]]: c for k, c in sorted(Counter(d[1] for d in data).items())})

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = KoBERTTokenizer.from_pretrained("skt/kobert-base-v1")
    model = AutoModelForSequenceClassification.from_pretrained(
        "skt/kobert-base-v1", num_labels=len(LABELS), classifier_dropout=0.5,
        id2label={i: KO[l] for i, l in enumerate(LABELS)},
        label2id={KO[l]: i for i, l in enumerate(LABELS)}).to(device)

    def collate(batch):
        enc = tok([t for t, _ in batch], padding=True, truncation=True, max_length=a.max_len, return_tensors="pt")
        enc["labels"] = torch.tensor([y for _, y in batch])
        return enc

    train_dl = DataLoader(train, batch_size=a.batch, shuffle=True, collate_fn=collate)
    test_dl = DataLoader(test, batch_size=a.batch * 2, collate_fn=collate)
    no_decay = ("bias", "LayerNorm.weight")
    opt = torch.optim.AdamW([
        {"params": [p for n, p in model.named_parameters() if not any(k in n for k in no_decay)], "weight_decay": 0.01},
        {"params": [p for n, p in model.named_parameters() if any(k in n for k in no_decay)], "weight_decay": 0.0},
    ], lr=a.lr)
    total = len(train_dl) * a.epochs
    sched = get_cosine_schedule_with_warmup(opt, int(total * 0.1), total)

    def evaluate():
        model.eval()
        ok = n = 0
        with torch.no_grad():
            for b in test_dl:
                b = {k: v.to(device) for k, v in b.items()}
                ok += (model(**b).logits.argmax(-1) == b["labels"]).sum().item()
                n += len(b["labels"])
        model.train()
        return ok / max(n, 1)

    history, t0 = [], time.time()
    model.train()
    for ep in range(1, a.epochs + 1):
        ok = n = 0
        for i, b in enumerate(train_dl, 1):
            b = {k: v.to(device) for k, v in b.items()}
            out = model(**b)
            out.loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step(); sched.step(); opt.zero_grad()
            ok += (out.logits.argmax(-1) == b["labels"]).sum().item()
            n += len(b["labels"])
            if i % 50 == 0 or i == len(train_dl):
                print(f"  epoch {ep} {i}/{len(train_dl)} loss {out.loss.item():.3f} "
                      f"학습 정확도 {ok / n:.3f} ({(time.time() - t0) / 60:.0f}분)", flush=True)
        acc = evaluate()
        history.append({"epoch": ep, "train_acc": round(ok / n, 4), "test_acc": round(acc, 4)})
        print(f"epoch {ep}: 학습 {ok / n:.4f} · 시험 {acc:.4f}", flush=True)

    os.makedirs(a.out, exist_ok=True)
    model.save_pretrained(a.out)
    tok.save_pretrained(a.out)
    with open(os.path.join(a.out, "metrics.json"), "w", encoding="utf-8") as f:
        json.dump({"train": len(train), "test": len(test), "csv": [os.path.basename(p) for p in a.csv],
                   "args": vars(a), "history": history}, f, ensure_ascii=False, indent=1)
    print("저장:", a.out)


if __name__ == "__main__":
    main()
