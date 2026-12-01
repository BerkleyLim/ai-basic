"""
02. 분류: 고객 문의를 카테고리(환불/배송/교환/계정/기타)로 나누기

배우는 것
- 글자 → 숫자: TF-IDF (한국어라 단어 대신 글자 조각 2~4글자, char_wb n-gram)
- 로지스틱 회귀: "카테고리별 점수를 내고 확률로 바꾸는" 가장 기본 분류기
- train/test 분리 (stratify: 카테고리 비율을 양쪽에 똑같이)
- classification_report (정밀도·재현율·F1), 혼동행렬 읽기
- 쉬운 문장(템플릿) vs 헷갈리는 문장(ambiguous=1) 정확도 비교, 틀린 예 보기

준비: conda activate ai-basic
실행: python 90-extra/02-ml-basics/02_classification.py
"""

import sys
from pathlib import Path

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import make_pipeline

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE.parent))
from sample_data import CATEGORIES, make_tickets  # noqa: E402

pd.set_option("display.width", 120)


def title(text: str) -> None:
    print(f"\n{'=' * 60}\n{text}\n{'=' * 60}")


# ── 0. 데이터 ───────────────────────────────────────────────────────────────
df = make_tickets()
title("0. 데이터: 고객 문의 600건")
print(df.sample(4, random_state=1).to_string(index=False))
print("카테고리 분포:", df["category"].value_counts().to_dict(), "→ 환불·배송이 많다 (불균형)")
print("헷갈리는 문장:", int(df["ambiguous"].sum()), "건")

# ── 1. 분리 ─────────────────────────────────────────────────────────────────
title("1. 학습/테스트 분리 (stratify)")
train, test = train_test_split(df, test_size=0.25, stratify=df["category"], random_state=42)
print(f"학습 {len(train)}건 / 테스트 {len(test)}건")
print("테스트 카테고리 비율:", test["category"].value_counts(normalize=True).round(2).to_dict(),
      "→ stratify 덕에 원본과 비율이 같다")

# ── 2. TF-IDF 맛보기 ───────────────────────────────────────────────────────
title("2. TF-IDF: 문장을 숫자 벡터로")
vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4))
vec.fit(train["text"])
sample = "환불 언제 들어오나요?"
v = vec.transform([sample])
top = sorted(zip(v.data, vec.get_feature_names_out()[v.indices]), reverse=True)[:6]
print(f"어휘 크기(벡터 차원) = {len(vec.vocabulary_):,}  '{sample}' 에서 값이 큰 조각:")
print("  ", ", ".join(f"'{t}' {float(sc):.2f}" for sc, t in top))
print("→ 드문 조각일수록 값이 크다 (IDF = 여러 문장에 흔하게 나오면 깎는다). '환불' 은 문의마다 나와서 오히려 작다")
print("→ 조사가 붙어도('환불은', '환불이') '환불' 조각이 겹쳐서 형태소 분석기 없이도 된다")

# ── 3. 학습 · 평가 ──────────────────────────────────────────────────────────
title("3. 로지스틱 회귀 학습 → 테스트 평가")
# Pipeline = 전처리 + 모델을 한 덩어리로 (Spring 의 FilterChain 처럼 순서대로 통과)
clf = make_pipeline(
    TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)),
    LogisticRegression(max_iter=1000),
)
clf.fit(train["text"], train["category"])
pred = clf.predict(test["text"])
print(classification_report(test["category"], pred, labels=CATEGORIES, digits=3, zero_division=0))
print("→ precision(정밀도) = '환불이라고 한 것 중 진짜 환불' / recall(재현율) = '진짜 환불 중 찾아낸 비율'")
print("→ support = 테스트에 그 카테고리가 몇 건 있었나. 건수가 적은 카테고리 점수는 흔들리기 쉽다")
print("→ 1.000 이 나와도 기뻐하지 말 것: 가상 데이터는 템플릿 몇십 개의 변형이라 테스트 문장도 학습 문장과 거의 같다")

lr = clf.named_steps["logisticregression"]
names = clf.named_steps["tfidfvectorizer"].get_feature_names_out()
print("\n모델이 카테고리별로 가장 크게 본 글자 조각 (가중치 상위 5):")
for k, c in enumerate(lr.classes_):
    print(f"  {c}: {', '.join(repr(names[j]) for j in lr.coef_[k].argsort()[::-1][:5])}")
print("→ TF-IDF 값(문장 안에서 드문 정도)과 모델 가중치(카테고리를 가르는 힘)는 다르다. 학습이 찾는 건 후자")

title("4. 혼동행렬 (행 = 정답, 열 = 예측)")
cm = pd.DataFrame(confusion_matrix(test["category"], pred, labels=CATEGORIES),
                  index=[f"정답 {c}" for c in CATEGORIES], columns=[f"예측 {c}" for c in CATEGORIES])
print(cm.to_string())
print("→ 대각선 = 맞힌 것. 대각선 밖 숫자가 '무엇을 무엇으로 헷갈렸나' 다 (정확도 하나보다 훨씬 많은 걸 알려준다)")

# ── 5. 쉬운 문장 vs 헷갈리는 문장 ───────────────────────────────────────────
title("5. 템플릿 문장 vs 헷갈리는 문장")
test = test.assign(pred=pred)
for amb, name in [(0, "템플릿 문장"), (1, "헷갈리는 문장")]:
    part = test[test["ambiguous"] == amb]
    print(f"{name:8s}: {len(part):3d}건  정확도 {accuracy_score(part['category'], part['pred']):.3f}")
print("→ 헷갈리는 문장도 다 맞혔다? 같은 헷갈리는 템플릿 6개가 학습 데이터에도 들어 있어서 '외워서' 맞힌 것")
print("  (평가 데이터가 학습 데이터와 너무 비슷한 것 = 데이터 누수. 점수가 실제보다 좋게 나온다)")

wrong = test[test["category"] != test["pred"]]
print(f"테스트에서 틀린 문장: {len(wrong)}건 → 진짜 실력은 '처음 보는 표현' 으로 재야 한다 (다음)")
for _, r in wrong.head(6).iterrows():
    print(f"  정답 {r['category']} / 예측 {r['pred']} : {r['text']}")

# ── 6. 학습 데이터에 없던 새 문장 ───────────────────────────────────────────
title("6. 처음 보는 표현 (실제 문의는 템플릿이 아니다)")
new = [
    ("택배 기다리다 지쳤어요 그냥 돈으로 돌려주세요", "환불"),
    ("주문한 거 안 받을래요 결제 취소요", "환불"),
    ("신발이 작아요 한 치수 큰 걸로 보내주세요", "교환"),
    ("앱에 들어가지지가 않아요", "계정"),
    ("물건이 어디쯤 오고 있는지 궁금해요", "배송"),
    ("환불 말고 배송 주소만 바꿀게요", "배송"),
]
new_pred = clf.predict([t for t, _ in new])
for (t, y), p in zip(new, new_pred):
    print(f"  {'O' if y == p else 'X'} 정답 {y} / 예측 {p} : {t}")
acc_new = sum(y == p for (_, y), p in zip(new, new_pred)) / len(new)
print(f"새 문장 정확도 {acc_new:.2f} → 테스트 점수가 높아도 '학습 데이터와 비슷한 문장' 에서만 높을 수 있다")
print("  운영 중 실제 문의로 평가셋을 계속 늘려야 하는 이유. LLM 분류(Spring step03)와의 비교는 07 장에서")
