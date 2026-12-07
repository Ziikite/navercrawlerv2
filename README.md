# 🔍 Naver Search Analyst Dashboard

네이버 Open API 기반 실시간 검색 분석 대시보드

코딩을 전혀 몰라도 이 문서만 따라 하면 **10분 안에 실행**할 수 있습니다.

---

## 📋 목차

1. [무엇을 하는 프로그램인가요?](#1-무엇을-하는-프로그램인가요)
2. [네이버 API 키 발급](#2-네이버-api-키-발급)
3. [Mac에서 실행하기](#3-mac에서-실행하기)
4. [Windows에서 실행하기](#4-windows에서-실행하기)
5. [대시보드 사용 방법](#5-대시보드-사용-방법)
6. [기능 설명](#6-기능-설명)
7. [자주 묻는 질문](#7-자주-묻는-질문)

---

## 1. 무엇을 하는 프로그램인가요?

네이버에서 특정 키워드를 검색하고, 결과를 자동으로 수집해서 분석해 주는 대시보드입니다.

| 기능 | 설명 |
|------|------|
| 📰 최신 게시글 Top 5 | 뉴스 / 블로그 / 카페 / 웹문서 최신 결과 |
| 📊 키워드 빈도 분석 | 자주 등장하는 단어 상위 20개 + 키워드별 긍정/부정/중립 분포 |
| 💬 감정 분석 | KNU SentiLex(구문 포함) + 보완 사전, 부정어 반전·강조어 가중, 점수 근거 표시 |
| 📋 게시글별 감정 분석 | 수집된 모든 게시글의 감정 점수 테이블 |
| 🕸 연관어 네트워크 | 함께 등장하는 단어들의 관계 그래프 (등장 게시글 감정 비율로 색 표시) |
| ✉ 이메일 리포트 발송 | 분석 결과를 HTML 리포트로 이메일 전송 |

---

## 2. 네이버 API 키 발급

> 이 프로그램은 네이버 Open API를 사용합니다. API 키는 무료로 발급받을 수 있습니다.

### 순서

**① 네이버 개발자 센터 접속**

→ https://developers.naver.com 에 접속해서 네이버 계정으로 로그인합니다.

**② 애플리케이션 등록**

상단 메뉴에서 **Application → 애플리케이션 등록** 클릭

**③ 정보 입력**

| 항목 | 입력값 |
|------|--------|
| 애플리케이션 이름 | 아무 이름이나 (예: `검색분석`) |
| 사용 API | `검색` 체크 ✅ |
| 환경 | `WEB 설정` 선택 → 서비스 URL에 `http://localhost` 입력 |

**④ 키 복사**

등록 완료 후 나오는 **Client ID**와 **Client Secret**을 어딘가에 메모해 두세요.  
대시보드 실행 후 입력창에 붙여넣으면 됩니다.

> ⚠️ **주의사항**: 네이버 검색 API는 하루 25,000건까지 무료로 사용 가능합니다.

---

## 3. Mac에서 실행하기

### 사전 준비: Python 설치 확인

터미널을 열고 (Spotlight에서 `터미널` 검색) 아래 명령어를 입력하세요.

```bash
python3 --version
```

- `Python 3.x.x` 가 나오면 ✅ 이미 설치되어 있습니다.
- `command not found` 가 나오면 아래 링크에서 설치하세요.  
  → https://www.python.org/downloads/

---

### Step 1. 파일 다운로드

GitHub 페이지 상단의 **Code → Download ZIP** 버튼을 클릭합니다.

```
다운로드된 ZIP 파일을 더블클릭해서 압축 해제
```

압축 해제하면 `navercrawlerv2` 폴더가 생성됩니다.

---

### Step 2. 터미널에서 폴더로 이동

```bash
cd ~/Downloads/navercrawlerv2
```

> 만약 다른 위치에 압축 해제했다면, Finder에서 폴더를 찾아 우클릭 → **폴더에서 터미널 열기**를 선택하세요.

---

### Step 3. 패키지 설치

아래 명령어를 입력합니다. (최초 1회만 실행하면 됩니다)

```bash
pip3 install -r requirements.txt
```

설치 중에 여러 줄이 출력되는 것은 정상입니다. 끝날 때까지 기다려 주세요.  
처음 설치 시 `kiwipiepy` 모델 파일(약 50MB) 다운로드로 1~2분 소요될 수 있습니다.

> ⚠️ `pip3: command not found` 오류가 나면 `pip install -r requirements.txt` 로 시도해 보세요.

> 💡 감정 단어 없는 글까지 AI로 판정하려면 `pip3 install -r requirements-model.txt`도 실행하세요 (선택, 약 1GB). → [AI 감정 모델](#ai-감정-모델-선택)

---

### Step 4. 서버 실행

```bash
python3 main.py
```

아래와 같은 메시지가 나오면 정상입니다.

```
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

> `Quantization is not supported for ArchType::neon` 메시지는 M1/M2/M3 Mac에서 정상적으로 나오는 경고입니다. 무시하세요.

---

### Step 5. 대시보드 접속

브라우저에서 아래 주소로 접속합니다.

```
http://localhost:8000
```

---

### 서버 종료 방법 (Mac)

터미널에서 `Ctrl + C` 를 누르면 서버가 종료됩니다.

---

### 다음 번에 다시 실행할 때 (Mac)

Step 1~3은 생략하고 바로 아래만 실행합니다.

```bash
cd ~/Downloads/navercrawlerv2
python3 main.py
```

---

### 오류 해결 (Mac)

**포트가 이미 사용 중이라는 오류가 날 때**

```
ERROR: [Errno 48] address already in use
```

아래 명령어로 기존 서버를 종료하고 다시 실행하세요.

```bash
lsof -ti :8000 | xargs kill -9
python3 main.py
```

---

## 4. Windows에서 실행하기

### 사전 준비: Python 설치

**① Python 다운로드**

→ https://www.python.org/downloads/ 접속 후 **Download Python 3.x.x** 클릭

**② 설치 시 중요**

설치 프로그램 실행 후 **반드시** 아래 옵션을 체크하고 설치하세요.

```
☑ Add Python to PATH   ← 이것을 반드시 체크해야 합니다!
```

체크하지 않으면 명령어가 작동하지 않습니다.

**③ 설치 확인**

시작 메뉴 검색에서 `cmd` 입력 → **명령 프롬프트** 실행 후 입력:

```cmd
python --version
```

`Python 3.x.x` 가 출력되면 성공입니다.

---

### Step 1. 파일 다운로드

GitHub 페이지 상단의 **Code → Download ZIP** 버튼을 클릭합니다.

다운로드된 ZIP 파일을 우클릭 → **모두 압축 풀기** → 원하는 위치에 압축 해제합니다.  
예: `C:\Users\사용자이름\Downloads\navercrawlerv2`

---

### Step 2. 명령 프롬프트에서 폴더로 이동

시작 메뉴에서 `cmd` 검색 → **명령 프롬프트** 실행 후:

```cmd
cd C:\Users\사용자이름\Downloads\navercrawlerv2
```

> 💡 더 쉬운 방법: 파일 탐색기에서 `navercrawlerv2` 폴더를 연 후,  
> 주소창을 클릭해서 `cmd` 를 입력하고 Enter를 누르면 해당 폴더에서 바로 명령 프롬프트가 열립니다.

---

### Step 3. 패키지 설치

아래 명령어를 입력합니다. (최초 1회만 실행하면 됩니다)

```cmd
pip install -r requirements.txt
```

설치 중에 여러 줄이 출력되는 것은 정상입니다. 끝날 때까지 기다려 주세요.  
처음 설치 시 `kiwipiepy` 모델 파일(약 50MB) 다운로드로 1~2분 소요될 수 있습니다.

> 💡 감정 단어 없는 글까지 AI로 판정하려면 `pip install -r requirements-model.txt`도 실행하세요 (선택, 약 1GB). → [AI 감정 모델](#ai-감정-모델-선택)

---

### Step 4. 서버 실행

```cmd
python main.py
```

아래와 같은 메시지가 나오면 정상입니다.

```
INFO:     Application startup complete.
INFO:     Uvicorn running on http://0.0.0.0:8000 (Press CTRL+C to quit)
```

---

### Step 5. 대시보드 접속

브라우저(Chrome, Edge 등)에서 아래 주소로 접속합니다.

```
http://localhost:8000
```

---

### 서버 종료 방법 (Windows)

명령 프롬프트에서 `Ctrl + C` 를 누르면 서버가 종료됩니다.

---

### 다음 번에 다시 실행할 때 (Windows)

Step 1~3은 생략하고 바로 아래만 실행합니다.

```cmd
cd C:\Users\사용자이름\Downloads\navercrawlerv2
python main.py
```

---

### 오류 해결 (Windows)

**포트가 이미 사용 중이라는 오류가 날 때**

```
ERROR: [Errno 10048] address already in use
```

명령 프롬프트를 **관리자 권한으로 실행**한 후:

```cmd
netstat -ano | findstr :8000
```

출력된 결과의 맨 오른쪽 숫자(PID)를 확인한 후:

```cmd
taskkill /PID [숫자] /F
```

예: `taskkill /PID 12345 /F`

그 다음 다시 `python main.py` 를 실행합니다.

**`pip` 명령어를 찾을 수 없다는 오류가 날 때**

Python 설치 시 **Add Python to PATH** 옵션을 체크하지 않은 경우입니다.  
Python을 재설치하면서 반드시 해당 옵션을 체크하세요.

---

## 5. 대시보드 사용 방법

### ① API 설정

처음 접속하면 상단에 **API 설정** 패널이 열려 있습니다.

- **Client ID**: 네이버 개발자 센터에서 발급받은 Client ID 입력
- **Client Secret**: Client Secret 입력
- **저장 버튼** 클릭 → 브라우저에 자동 저장 (다음 방문 시 자동 입력)

우측 상단에 `✓ KoNLPy` / `✓ SentiLex` 배지가 초록색이 되면 분석 준비 완료입니다.

---

### ② 검색 설정

| 항목 | 설명 |
|------|------|
| 검색어 | 분석할 키워드 입력 (예: `인공지능`, `카카오페이`) |
| 검색 유형 | 뉴스 / 블로그 / 카페 / 웹문서 중 선택 |
| 시작일 / 종료일 | 분석할 날짜 범위 (카페는 네이버 검색 카페 탭을 하루씩 조회해 날짜 수집) |
| 최대 건수 | 수집할 최대 게시글 수 (기본 300건, 최대 1000건) |
| 전체 수집 체크박스 | 체크 시 최대 1000건 자동 설정 |

**▶ 분석 시작** 버튼을 클릭하거나 검색어 입력 후 `Enter` 를 누릅니다.

---

### ③ 결과 확인

분석이 완료되면 아래 순서로 결과가 표시됩니다.

1. **최신 게시글 Top 5** — 가장 최근 게시글 카드
2. **키워드 빈도 분석** — 가로 막대 차트
3. **감정 분석** — 도넛 차트 + 긍정/부정 상위 기사
4. **연관어 네트워크** — 드래그해서 이동 가능한 인터랙티브 그래프
5. **게시글별 감정 분석** — 전체 게시글 점수 테이블 (검색/필터/정렬 가능)

---

### ④ 이메일 리포트 발송 (선택)

분석 완료 후 하단에 **이메일 발송** 패널이 나타납니다.

- Gmail 사용 시 **앱 비밀번호**가 필요합니다.
  → https://myaccount.google.com/apppasswords 에서 발급
- 키워드 CSV 파일이 첨부된 HTML 리포트가 발송됩니다.

---

## 6. 기능 설명

### 감정 분석이란?

**KNU SentiLex** (한국어 감성 사전)를 사용해 각 게시글의 긍정/부정 정도를 수치로 계산합니다.

- 점수 **양수** (+) → 긍정적 내용
- 점수 **음수** (−) → 부정적 내용
- 점수 **0** → 중립

채점에 쓰는 파일 (`data/` 폴더, 직접 고칠 수 있음):

| 파일 | 내용 |
|---|---|
| `SentiWord_Dict.txt` | KNU 감성 사전 (처음 실행할 때 자동으로 내려받음) |
| `kosac_senti.txt` | [KOSAC](https://github.com/snunlp/KOSAC) 감정 어휘 중 KNU에 없는 형용사 15개 (간편·깨끗·난해 등) |
| `custom_senti.txt` | 보완 사전. 위 두 사전보다 우선. 0점으로 적으면 그 단어를 채점에서 뺌 |
| `context_rules.txt` | 맥락 규칙. "엔화 급락"처럼 대상에 따라 뜻이 바뀌는 표현을 해외여행 이용자 기준으로 채점 (엔화 급락 = +2, 수수료 인상 = −1) |

### AI 감정 모델 (선택)

감정 사전은 '좋다', '불편하다'처럼 사전에 있는 단어로 점수를 매깁니다. 그래서 "충전이 안 돼서 공항에서 당황했어요"처럼 감정 단어 없이 불만을 말하는 글은 0점(중립)이 됩니다.
AI 감정 모델을 설치하면 이런 글도 문장 전체를 읽고 판정합니다. **설치하지 않아도 분석기는 그대로 동작하며**, 감정 사전만으로 판정합니다.

#### 무엇이 달라지나요?

| 모델 | 하는 일 | 화면에서 보이는 곳 |
|---|---|---|
| [KcBERT 감정 분류](https://huggingface.co/alsgyu/sentiment-analysis-fine-tuned-model) | 사전 점수가 0인 글의 **긍정·부정·중립**을 판정 | 게시글 표의 `AI 모델 84%` 표시, 필터 'AI 모델 판정' |
| KoBERT 7감정 (이 저장소에서 직접 학습) | 모델이 긍정·부정으로 본 글에 **감정 이름**을 붙임 (공포·놀람·분노·슬픔·중립·행복·혐오 중 하나) | `AI 모델 · 분노 84%`처럼 이름이 함께 표시 |

- 사전 점수가 있는 글은 사전 판정을 그대로 씁니다. 모델 판정과 다르면 게시글 표에 **판정 갈림**으로 표시합니다(필터 '판정 갈림').
- 중립으로 판정된 글에는 감정 이름을 붙이지 않습니다.

#### 설치 방법 (최초 1회)

기본 패키지(Step 3)를 설치한 뒤, 같은 폴더에서 아래 명령을 한 번 더 실행합니다.

```bash
pip3 install -r requirements-model.txt     # Windows는 pip install -r requirements-model.txt
```

- 설치 용량은 약 1GB이고, 몇 분 걸립니다.
- **처음 서버를 켤 때** 모델 두 개를 자동으로 내려받습니다. 두 번째부터는 받지 않습니다.
  - KcBERT 약 400MB: Hugging Face에서 받음
  - KoBERT 약 340MB: 이 저장소의 [GitHub 릴리스](https://github.com/Ziikite/navercrawlerv2/releases/tag/kobert-emotion-v1)에서 받아 `models/kobert-emotion/`에 저장
- 인텔 Mac은 torch가 2.2까지만 설치되므로 `requirements-model.txt`의 버전 제한(transformers 4.50 미만, numpy 2 미만)을 그대로 쓰세요.

#### 제대로 켜졌는지 확인하기

서버를 켜고 대시보드 위쪽의 **AI 모델** 배지를 봅니다. 처음 한 번은 모델을 받느라 1~3분 동안 `AI 모델 로딩...`으로 보입니다.

| 배지 | 뜻 |
|---|---|
| `✓ AI 모델` | 사용 중. 배지에 마우스를 올리면 모델 이름이 보입니다. `… + 감정 KoBERT 7감정 (직접 학습)`까지 보이면 두 모델 모두 사용 중 |
| `✓ AI 모델`인데 이름에 `+ 감정`이 없음 | KoBERT를 받지 못함. 서버 터미널의 `감정 모델 로드 실패:` 메시지를 확인하세요 (보통 인터넷 연결 문제, 서버를 다시 켜면 다시 받음) |
| `AI 모델 미설치` | `requirements-model.txt`를 설치하지 않음. 사전 방식으로만 동작 |
| `AI 모델 꺼짐` | `SENTI_MODEL=off`로 꺼 둠 |

> Docker로 실행하면 AI 모델 패키지가 들어 있지 않아 `AI 모델 미설치`로 보이고, 사전 방식으로만 동작합니다.

#### 설정 (환경 변수)

서버 실행 명령 앞에 붙입니다. 예: `EMOTION_MODEL=off python3 main.py` (Windows: `set EMOTION_MODEL=off` 후 `python main.py`)

| 설정 | 기본값 | 바꾸면 |
|---|---|---|
| `SENTI_MODEL` | `alsgyu/sentiment-analysis-fine-tuned-model` | `off`: AI 모델 전체 끔. `models/kobert-emotion`: KoBERT로 긍정·부정까지 판정 (권장하지 않음, 아래 정확도 참고) |
| `EMOTION_MODEL` | `models/kobert-emotion` | `off`: 감정 이름만 끔 (KoBERT를 내려받지 않음) |

#### 정확도

해외결제 카페 글 형태의 문장 24개(정답은 여행자 입장에서 직접 붙임)로 분석기 판정을 점검한 결과입니다 (2026-12-07).

| 방식 | 맞힌 문장 |
|---|---|
| 감정 사전 + KcBERT (기본) | 19 / 24 |
| 감정 사전 + KoBERT | 14 / 24 |

KoBERT는 학습 데이터 시험에서는 91.6%를 맞혔지만, 학습 데이터가 말로 한 대화라서 "한도가 얼마인가요", "일정 공유합니다" 같은 질문·정보 글을 거의 다 '행복'으로 봤습니다. 그래서 긍정·부정 판정은 KcBERT에 맡기고 KoBERT는 감정 이름에만 씁니다.
기본 방식도 틀리는 경우가 있습니다: 사실만 적은 글("체크카드 발급 받았습니다")을 긍정으로, 다른 분야 뉴스("코스피 급락")를 부정으로, "좋은 줄 알았는데 별로네요" 같은 반전 문장을 긍정으로 봅니다.

#### KoBERT 7감정 모델 직접 학습하기 (선택, 개발자용)

릴리스에 올린 모델을 쓰면 이 과정은 필요 없습니다. 모델을 다시 만들고 싶을 때만 따라 하세요.
방법은 [KoBERT를 활용한 감정분류 모델 구현](https://bbarry-lee.github.io/ai-tech/KoBERT%EB%A5%BC-%ED%99%9C%EC%9A%A9%ED%95%9C-%EA%B0%90%EC%A0%95%EB%B6%84%EB%A5%98-%EB%AA%A8%EB%8D%B8-%EA%B5%AC%ED%98%84.html)과 같습니다 (skt/kobert-base-v1, 문장 길이 64, 배치 64, 5회 반복, 학습률 5e-5, 8:2 분할).

1. [AI 허브](https://aihub.or.kr)에서 **감정 분류를 위한 대화 음성 데이터셋**의 CSV 3개를 받습니다. 음성(wav) 파일은 필요 없습니다.
   - `4차_14606.csv`, `5차_10011.csv`, `5차년도_2차_19374.csv`
   - 세 파일이 모두 있어야 합니다. 행복·놀람·중립 문장은 세 번째 파일에만 있습니다.
2. 학습합니다. **GPU가 있는 Google Colab을 권합니다**(T4 GPU로 약 25분, 인텔 Mac CPU로는 약 2시간 반).
   - **Colab:** [colab.research.google.com](https://colab.research.google.com) → 파일 → 노트 업로드 → `colab_train_kobert.ipynb` → 런타임 → 런타임 유형 변경 → **T4 GPU** → 위 칸부터 차례로 실행. 세 번째 칸에서 CSV 3개를 올리고, 마지막 칸이 `kobert-emotion.zip`을 내려받아 줍니다.
     - 학습 칸에 `epoch 1 50/464 … (0분)` 같은 줄이 1~2분 안에 나오면 GPU로 잘 돌고 있는 것입니다.
   - **내 컴퓨터:** `python3 train_kobert.py CSV폴더/*.csv` → 결과가 `models/kobert-emotion/`에 저장됩니다.
3. Colab에서 받은 zip은 `models/` 폴더에 풀어 `models/kobert-emotion/config.json`이 있게 만듭니다. 서버를 다시 켜면 이 모델을 씁니다.
4. 학습 결과는 `models/kobert-emotion/metrics.json`에서 볼 수 있습니다 (회차별 학습·시험 정확도).

참고: SKT 공식 KoBERT 토크나이저를 transformers 기본 방식으로 불러오면 한글이 자모로 쪼개져 대부분 `[UNK]`가 됩니다. `kobert_tok.py`가 이 문제를 고친 토크나이저입니다.

### 연관어 네트워크란?

같은 게시글에서 함께 자주 등장하는 단어들을 선으로 연결한 그래프입니다.

- **초록색 노드** → 긍정적 단어
- **빨간색 노드** → 부정적 단어
- **파란색 노드** → 중립 단어
- 노드를 **드래그**해서 위치를 이동할 수 있습니다.
- **스크롤**로 확대/축소가 가능합니다.

### 검색 유형별 날짜 지원

| 검색 유형 | 날짜 범위 필터 |
|-----------|---------------|
| 뉴스 | ✅ 지원 |
| 블로그 | ✅ 지원 |
| 웹문서 | ✅ 지원 |
| 카페 | ✅ 지원 (검색 결과 페이지를 하루 단위로 조회) |

---

## 7. 자주 묻는 질문

**Q. "해당 기간에 검색 결과가 없습니다" 오류가 납니다.**

날짜 범위를 너무 좁게 설정했거나, 해당 기간에 실제로 결과가 없는 경우입니다.  
날짜 범위를 넓히거나, 시작일/종료일 입력창을 **비워두고** 실행해 보세요.

---

**Q. "API 인증 실패" 오류가 납니다.**

Client ID 또는 Client Secret이 올바르지 않습니다.  
네이버 개발자 센터에서 키를 다시 확인하고, 복사-붙여넣기 시 앞뒤 공백이 없는지 확인하세요.

---

**Q. 서버 실행 후 배지가 계속 로딩 중입니다.**

서버 시작 후 KoNLPy 초기화에 최대 30초가 소요됩니다. 잠시 기다려 주세요.  
배지가 초록색이 되면 분석 기능이 활성화됩니다.

---

**Q. 카페 날짜는 어떻게 가져오나요?**

네이버 카페 검색 API는 날짜를 주지 않아서, 카페는 네이버 통합검색 카페 탭을 하루씩 기간을 걸어 조회합니다.  
그날 검색된 글은 모두 그날 작성된 글이므로 날짜가 정확합니다. 기간이 길수록 조회 횟수가 늘어 조금 느려집니다.

---

**Q. 수집 건수가 최대 1000건인 이유가 무엇인가요?**

네이버 검색 API는 `start` 파라미터 한도가 1000이라, 기술적으로 최대 1000건까지만 수집 가능합니다.

---

**Q. 매번 실행할 때마다 패키지를 설치해야 하나요?**

아닙니다. `pip install -r requirements.txt` 는 최초 1회만 실행하면 됩니다.  
이후에는 `python3 main.py` (Mac) 또는 `python main.py` (Windows) 만 실행하면 됩니다.

---

## 📁 프로젝트 구조

```
navercrawlerv3/
├── main.py              # FastAPI 서버 메인
├── naver.py             # 네이버 API 클라이언트
├── nlp.py               # 형태소 분석 + 감정 분석 로직
├── requirements.txt     # Python 패키지 목록
├── requirements-model.txt  # (선택) AI 감정 모델용 패키지
├── kobert_tok.py        # KoBERT 토크나이저 (한글 자모 분해 문제 수정)
├── train_kobert.py      # (선택) KoBERT 7감정 모델 학습
├── colab_train_kobert.ipynb  # (선택) Colab GPU 학습 노트북
├── data/
│   ├── SentiWord_Dict.txt   # KNU 감성 사전 (첫 실행 시 자동으로 받음)
│   ├── kosac_senti.txt      # KOSAC 보충 단어
│   ├── custom_senti.txt     # 보완 사전
│   └── context_rules.txt    # 맥락 규칙 (엔화 급락 = 긍정 등)
├── models/              # AI 모델 (첫 실행 시 GitHub 릴리스에서 자동으로 받음, 저장소에는 없음)
│   └── kobert-emotion/
└── frontend/
    └── index.html       # 대시보드 UI
```

---

## 🛠 사용 기술

| 기술 | 역할 |
|------|------|
| FastAPI | Python 웹 서버 |
| kiwipiepy | 한국어 형태소 분석 (Java 불필요) |
| KNU SentiLex | 한국어 감성 사전 |
| Chart.js | 키워드 빈도 차트 |
| D3.js | 연관어 네트워크 시각화 |

---

## ⚠️ 주의사항

- 네이버 검색 API 무료 한도: **일 25,000건**
- 카페는 공식 API에 날짜가 없어 네이버 통합검색 카페 탭을 하루씩 조회합니다. 네이버 화면 구조가 바뀌면 `naver.py`의 `_parse_cafe_html` 수정이 필요합니다.
- KNU SentiLex 사전은 최초 실행 시 GitHub에서 자동 다운로드되어 `data/` 폴더에 저장됩니다.
- API 키는 브라우저 localStorage에만 저장되며, 서버에는 전송되지 않습니다.
