# 91. 기초·참조: AI 를 이해하는 바탕 (Jupyter 노트북)

> [90-extra](../90-extra/README.md) 가 **운영에 바로 쓰는 번외**라면, 91 은 그 밑바탕이다.
> 파이썬, 수학, 고전 ML, 시계열, CNN/RNN, 생성 모델·강화학습. 이전에 들은 AI 교육 과정의 개념을 **내 말과 내 코드로 다시 정리**했다.
> 기초 개념이라 로직이 단순하고 그래프를 보며 읽는 자료 → **노트북(.ipynb)** 으로 둔다. 실행 결과가 저장되어 있어 GitHub 에서 바로 읽힌다.

## 90 과 91 의 관계

```mermaid
flowchart LR
    subgraph F["91 기초·참조"]
        P[01 파이썬<br/>Java·Node 비교]
        M[02 수학<br/>선형대수·확률·엔트로피]
        C[03 고전 ML<br/>트리·군집·PCA·누수]
        T[04 시계열<br/>분해·예측·용량]
        N[05 CNN·RNN<br/>numpy 로 직접]
        G[06 생성·강화학습<br/>AE·Diffusion·밴딧]
    end
    subgraph E["90 운영 직결"]
        E1[01 데이터]
        E2[02 ML 기초·지표]
        E3[03 신경망·어텐션]
        E4[04 LLM 자원]
        E5[05 이상 탐지]
        E6[06 멀티모달]
        E7[07 종합]
    end
    P --> E1
    M --> E2
    M --> E3
    M --> E4
    C --> E2
    C --> E7
    T --> E5
    N --> E3
    N --> E6
    G --> E5
```

## 목차

| # | 장 | 레벨 | 핵심 질문 | 바탕이 되는 90 장 |
| --- | --- | --- | --- | --- |
| 01 | [파이썬 (Java·Node 개발자용)](01-python-for-java-node/) | 🟢 | import 는 실행이다, 타입은 힌트일 뿐, async 가 막히는 이유 | 전 장 |
| 02 | [수학](02-math/) | 🟡 | 행렬곱 = 가중치 적용, 베이즈 = 알람 신뢰도, perplexity·temperature | 02, 03, 04 |
| 03 | [고전 ML](03-classic-ml/) | 🟡 | 표 데이터는 트리 앙상블 먼저, 스케일링·누수 함정 | 02, 07 |
| 04 | [시계열](04-time-series/) | 🟡 | 추세·계절성, 기준선 모델부터 이겨라, GPU 증설 시점 | 05, 02 |
| 05 | [CNN · RNN](05-cnn-rnn/) | 🔵 | 필터가 훑는다, 은닉 상태가 기억한다, 왜 Transformer 로 갔나 | 03, 06 |
| 06 | [생성 모델 · 강화학습](06-generative-rl/) | 🔵 | 재구성 오차로 이상 탐지, Diffusion 의 노이즈, 밴딧으로 모델 라우팅 | 05, 04 |

번외 실행 환경: [92 브라우저에서 Python (Pyodide/WebAssembly)](../92-python-in-browser/) — 서버 없이 프론트에서 가벼운 Python 계산.

레벨: 🟢 입문 · 🟡 기초 · 🔵 참조 (알아만 두면 되는 것)

## 실행

```bash
conda activate ai-basic                    # numpy, pandas, scikit-learn, matplotlib, ipykernel
python -m ipykernel install --user --name ai-basic --display-name "Python (ai-basic)"   # 처음 한 번: 커널 등록
jupyter lab 91-foundations                 # jupyter 본체는 이미 깔린 것(conda base 또는 brew)을 쓴다
```

- 노트북에서 커널을 **Python (ai-basic)** 으로 고른다. 다른 커널이면 `ModuleNotFoundError: pandas` 가 난다.
- 데이터는 [90-extra/sample_data.py](../90-extra/sample_data.py) 의 가상 데이터를 같이 쓴다 (저장소 루트를 자동으로 찾는다).
- 실습은 각 장 `practice/` 의 노트북. 핵심 셀이 `TODO` 로 비어 있고, 정답은 같은 장 예제 노트북에 있다.
- 노트북 결과를 지우고 다시 돌리려면: `jupyter nbconvert --to notebook --execute --inplace 91-foundations/02-math/01_linear_algebra.ipynb`

## 순서 추천

| 상황 | 순서 |
| --- | --- |
| 파이썬부터 낯설다 | 01 → 02 → 90 으로 |
| 90 을 하다가 막혔다 | 위 표의 "바탕이 되는 90 장" 에서 거꾸로 찾아 해당 장만 |
| 개념만 훑기 | 각 장 README 만 (노트북은 필요할 때) |

## 체크리스트

> 문제 형식으로 풀어 보려면: [90-extra/SELF-CHECK.md](../90-extra/SELF-CHECK.md) 의 G 파트 (91 바탕 10문항)

- [ ] Python 의 import 가 실행이라는 것, async 안의 동기 계산이 서버를 막는 이유를 Java·Node 와 비교해 설명
- [ ] 베이즈로 "알람이 울렸을 때 진짜 장애일 확률" 계산
- [ ] 크로스엔트로피 → perplexity, temperature 가 분포를 바꾸는 방식 설명
- [ ] 표 데이터에 트리 앙상블을 먼저 쓰는 이유, 누수 특성 찾기
- [ ] 계절 naive 기준선과 비교해 예측 모델 평가, GPU 증설 시점 계산
- [ ] 합성곱·RNN 한 스텝을 numpy 로 계산
- [ ] 재구성 오차 이상 탐지, 밴딧 라우팅을 A/B 테스트와 비교
