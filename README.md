# stock-bot-demo

발표용 텔레그램 국내 주식 시세 봇이다.

텔레그램으로 한국어 종목명을 보내면 최근 확인 가격과 전일 대비 등락률을 한국어로 답장한다.

주문 실행, 자동매매, 증권 계좌 연결은 하지 않는다.

## 요구 사항

- Python 3.12

## 설치

저장소 루트에서 실행한다.

```bash
python3.12 -m venv .venv
./.venv/bin/python -m pip install --upgrade pip
./.venv/bin/python -m pip install -r requirements.txt
```

## 설정

```bash
cp .env.example .env
```

- `.env`의 `TELEGRAM_BOT_TOKEN`에 발급받은 값을 입력한다.
- 실제 토큰은 README, 소스코드, Git에 넣지 않는다.
- `.env`는 `.gitignore`에 등록돼 Git에서 제외된다.

## 실행

```bash
./.venv/bin/python -m stockbot.bot
```

## 테스트

```bash
./.venv/bin/python -m pytest -q
```

- 단위 테스트는 인터넷 연결 없이 실행된다.
- 현재 기준 전체 테스트는 112개다.

## 지원 종목

`data/symbols.json`에 정의된 7종목이다 (파일 순서).

| 종목명 | 종목코드 |
|--------|----------|
| 삼성전자 | 005930 |
| 삼성전자우 | 005935 |
| SK하이닉스 | 000660 |
| NAVER | 035420 |
| 카카오 | 035720 |
| 현대차 | 005380 |
| 셀트리온 | 068270 |

## 출력 예시

아래는 형식 예시이며 실제 값이 아니다.

```
삼성전자 (005930)
최근 확인 가격: XX,XXX원
전일 대비: +X.X%

가격 기준일: YYYY-MM-DD (KST)
데이터 출처: Yahoo Finance
```

## 데이터 안내

- Yahoo Finance 데이터를 yfinance로 조회한다.
- 공식 실시간 시세를 보장하지 않으므로 "현재가"가 아니라 "최근 확인 가격"으로 표시한다.
- 중요한 투자 판단 전에는 원문 데이터와 가격 기준일을 다시 확인해야 한다.
