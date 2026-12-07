"""SKT KoBERT(skt/kobert-base-v1)용 토크나이저.

transformers 기본 XLNetTokenizer로 불러오면 한글을 자모로 분해(NFKD)하고 특수 토큰을 문장 끝에 붙여
대부분 [UNK]가 된다. SKTBrain/KoBERT의 KoBERTTokenizer와 같은 두 가지만 고친다:
keep_accents=True(분해 안 함), BERT 방식 [CLS] 문장 [SEP].
"""
from transformers import XLNetTokenizer


class KoBERTTokenizer(XLNetTokenizer):
    padding_side = "right"
    pad_token_type_id = 0   # XLNet은 3이라 KoBERT(type 0·1뿐)에서 임베딩 범위 오류

    @classmethod
    def from_pretrained(cls, *args, **kwargs):
        kwargs.setdefault("keep_accents", True)
        kwargs["padding_side"] = "right"   # XLNet 설정 파일의 left를 덮어씀
        return super().from_pretrained(*args, **kwargs)

    def build_inputs_with_special_tokens(self, a, b=None):
        out = [self.cls_token_id] + a + [self.sep_token_id]
        return out if b is None else out + b + [self.sep_token_id]

    def create_token_type_ids_from_sequences(self, a, b=None):
        return [0] * (len(a) + 2) + ([] if b is None else [1] * (len(b) + 1))

    def get_special_tokens_mask(self, a, b=None, already_has_special_tokens=False):
        if already_has_special_tokens:
            return super().get_special_tokens_mask(a, b, True)
        return [1] + [0] * len(a) + [1] + ([] if b is None else [0] * len(b) + [1])


if __name__ == "__main__":  # 점검: 한글이 자모로 쪼개지지 않고 [CLS] ... [SEP] 순서인지
    t = KoBERTTokenizer.from_pretrained("skt/kobert-base-v1")
    ids = t("수수료 인상된다니 실망입니다")["input_ids"]
    toks = t.convert_ids_to_tokens(ids)
    assert toks[0] == "[CLS]" and toks[-1] == "[SEP]" and "[UNK]" not in toks, toks
    b = t(["엔화 급락", "수수료 인상된다니 실망입니다"], padding=True)
    assert b["input_ids"][0][0] == t.cls_token_id and b["input_ids"][0][-1] == t.pad_token_id, b
    assert max(max(r) for r in b["token_type_ids"]) == 0, b["token_type_ids"]
    print("ok", toks)
