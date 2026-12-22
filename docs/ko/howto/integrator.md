# 적분 방법과 타임스텝 고르기

저량은 유량을 적분한 값이고, moniac은 이 적분을 한 걸음씩 계산한다. 계산이 정확한 답에 얼마나
가까운지는 적분 방법과 타임스텝 `dt`가 정한다. 이 페이지는 둘을 고르는 방법과 그 선택을 확인하는
방법을 다룬다.

요약하면 이렇다.

- 오일러 방법과, 가장 짧은 시간 상수보다 충분히 작은 `dt`로 시작해 `mn.dt_test`를 실행한다. 시험을
  통과하면 오일러 방법을 그대로 쓴다.
- 시험에 떨어졌는데 `dt`를 더 줄이면 너무 느려진다면 `rk4`를 쓴다.
- 비선형이 강해 변화율이 아주 가팔라지는 모형에는 `rk45` 같은 적응형 적분기를 쓰고, 다른 적분기
  하나와 결과를 비교한다.
- 난수, `DELAY_FIXED`, `DELAY_CONVEYOR`, `QUEUE_FIFO`, `SAMPLE_IF_TRUE`, `TIME_STEP`, 짧은 펄스가 있는 모형은
  고정 타임스텝이 필요하다.
  오일러 방법을 쓴다.

## 적분 방법

| 방법 | 종류 | 설명 |
|---|---|---|
| `euler` | 고정 타임스텝, 1차 | 기본값이고 Vensim의 기본값과 같다. `dt`를 반으로 줄이면 오차도 반이 된다. |
| `rk2` | 고정 타임스텝, 2차(호인 방법) | 한 걸음에 두 번 계산한다. |
| `rk4` | 고정 타임스텝, 4차 | 한 걸음에 네 번 계산한다. `dt`를 반으로 줄이면 오차가 16분의 1이 된다. |
| `rk45`, `rk23`, `dop853` | 적응형, 양해법 | SciPy의 `solve_ivp`를 쓴다. 걸음의 크기는 적분기가 정한다. |
| `radau`, `bdf`, `lsoda` | 적응형, 경직 모형용 | 아주 빠른 시간 상수와 아주 느린 시간 상수가 섞인 모형에 쓴다. |

적응형 적분기는 걸음마다 추정한 오차를 상대 허용 오차 10⁻⁶, 절대 허용 오차 10⁻⁹ 아래로 유지한다.
이때 `dt`는 결과를 얼마나 자주 저장할지만 정한다.

## 적분 방법 정하기

적분 방법은 모형의 설정이고, 실행할 때마다 바꿀 수 있다.

```python
import moniac as mn

mn.set_lang("ko")

m = mn.Model("adjust", stop=20, dt=1, time_unit="week", method="euler")
inventory = m.stock("inventory", 0, unit="units")
goal = m.const("goal", 100, unit="units")
adjustment_time = m.const("adjustment_time", 2, unit="week")
m.flow("adjustment", (goal - inventory) / adjustment_time, target=inventory, unit="units/week")

m.run(method="rk4", dt=0.5)      # 이번 실행에만 적용된다
```

모형 파일에서는 `@sim` 줄에 `method=rk4`처럼 적거나, 머리말에 `method: rk45`처럼 적는다. 설정 목록은 [SD-Markdown 레퍼런스](../language.md)에 있다.

## `dt` 정하기

타임스텝은 모형에서 가장 빠른 과정보다 짧아야 한다. 가장 짧은 조정 시간, 지연 시간, 수명이 기준이다.
n차 지연은 n개 단계가 각각 하나의 과정이므로, 6주짜리 3차 지연의 단계는 2주다. 흔히 그 시간의
4분의 1에서 10분의 1을 `dt`로 잡는다. 내 모형에 충분한지는 아래 시험으로 확인한다.

타임스텝이 너무 길면 숫자만 틀리는 데서 그치지 않고 행태가 바뀐다. 위의 1차 목표 추구 구조에서 오일러
방법은 걸음마다 목표와의 차이에 `1 − dt / adjustment_time`을 곱한다. 조정 시간이 0.8주이고 타임스텝이
1주면 이 값은 −0.25다. 그래서 재고가 목표를 넘었다가 되돌아오는데, 모형 자체에는 이런 진동이 없다.

```python
m.run(adjustment_time=0.8)[inventory].head(4)   # 0, 125, 93.75, 101.56
```

`dt`가 조정 시간보다 짧으면 차이가 넘치지 않고 줄어든다. `dt`가 조정 시간보다 길고 그 두 배보다
짧으면 진동하고, 두 배를 넘으면 진동이 끝없이 커진다.

## `dt_test`로 타임스텝 시험하기 { #dt-test }

`mn.dt_test`는 모형을 `dt`로 한 번, `dt / 2`로 한 번 실행하고, 첫 실행의 시점마다 두 결과를 비교한다.
변수마다 가장 큰 차이를 그 변수의 가장 큰 절댓값으로 나눠 보여 주고, 이 값이 1%보다 작으면 `ok`가
참이다.

```python
mn.dt_test(m)                    # dt = 1: 재고가 6.6% 달라진다. 통과하지 못한다
mn.dt_test(m, dt=0.125)          # 0.6%: 통과
mn.dt_test(m, method="rk4")      # dt = 1인 rk4: 0.03%, 통과
```

이 모형에서 오일러 방법은 타임스텝이 조정 시간의 16분의 1이 되어야 통과한다. 8분의 1로는 모자란다.
`rk4`는 조정 시간의 절반인 타임스텝으로 통과하고, 대신 한 걸음에 네 번 계산한다.

`dt_test`에는 다음 인자도 줄 수 있다.

- `columns=`: 시험할 변수
- `params=`: 다른 매개변수 값
- `factor=`: `dt`를 나눌 수. 기본값은 2
- `tolerance=`: 통과 기준. 기본값은 0.01

매개변수를 바꾸면 시험을 다시 한다. 조정 시간이 짧아지면 타임스텝도 짧아져야 한다.

## 적응형 적분기

상태 공간의 한 부분에서 변화율이 아주 가팔라지면, 다른 곳에서는 충분하던 고정 타임스텝이 그곳에서는
너무 길어진다. 부채와 경기순환을 다룬 킨 모형이 그런 예다. 이 모형의 필립스 곡선
`phi1 / (1 - employment_rate) ** 2 - phi0`는 고용률이 1에 가까워질수록 끝없이 커진다. 고정 타임스텝
`rk4`에 `dt = 0.05`를 쓰면 논문과 반대되는 결론이 나와서, 라이브러리의 킨 모형은 `rk45`를 쓴다. 이
사례는 [이해하기 페이지](../explanation/integration-stability.md)에서 자세히 다룬다.

적응형 적분기는 `dt_test`로 확인할 수 없다. `dt`를 반으로 줄여도 결과를 저장하는 간격만 바뀌기
때문이다. 그래서 `dt_test`는 적응형 적분기를 쓴 실행을 `SimulationError`로 거부한다. 대신 적분기 둘을 비교한다. 예를 들어 양해법 하나와 경직 모형용 하나를 쓴다.

```python
keen = mn.load("keen_minsky")                 # 라이브러리 모형의 설정은 method: rk45
watch = ["wage_share", "employment_rate", "debt_ratio"]
{method: keen.run(method=method)[watch].iloc[-1].round(3).to_dict() for method in ("rk45", "radau")}
```

두 적분기 모두 논문이 보고한 좋은 균형점, 곧 노동소득분배율 0.836과 고용률 0.969에서 끝난다. 부채
비율은 0.07에서 안정된다.

## 고정 타임스텝을 지켜야 할 때

적응형 적분기로 모든 모형을 실행할 수 있지는 않다. 다음 경우에는 고정 타임스텝이 필요하다.

- 난수 함수는 걸음마다 수를 하나씩 뽑고, `DELAY_FIXED`, `DELAY_CONVEYOR`, `QUEUE_FIFO`, `SAMPLE_IF_TRUE`,
  `TIME_STEP`은 걸음을 기준으로
  정의된다. 적응형 적분기는 이런 모형을 실행하지 않고 해당 함수를 밝힌 `SimulationError`를 낸다.
- 켜졌다 꺼지는 시간 함수(`STEP`, `PULSE`, `PULSE_TRAIN`)는 고정 타임스텝 실행의 걸음에 맞춰져 있다.
  적응형 적분기는 짧은 펄스를 보지 못하고 건너뛸 수 있다. `rk2`와 `rk4`는 걸음 중간의 계산에서 전환을
  반 걸음 일찍 또는 늦게 볼 수 있다. 펄스가 이끄는 모형에서는 오일러 방법을 쓰거나, 저량이 펄스를 다
  받았는지 확인한다(아래 예).
- 라이브러리의 Godley–Lavoie SIM 모형처럼 차분방정식으로 쓴 모형은 기간이 모형에 들어 있다. `dt = 1`인
  오일러 방법이 근사가 아니라 모형 그 자체다.
- `m.simulator()`와 `mn.DecisionGame`은 `euler`, `rk2`, `rk4`로 한 걸음씩 나아간다. 적응형 적분기로
  설정한 모형은 여기서 모형의 `dt`를 쓰는 `rk4`로 실행되므로, 먼저
  `mn.dt_test(model, method="rk4")`로 그 타임스텝을 시험한다.
- Vensim에서 가져온 모형은 같은 `dt`의 오일러 방법으로 Vensim과 같은 숫자를 낸다. 그래서
  [Vensim, Stella, XMILE 모형 가져오기](import-vensim.md)의 비교가 간단해진다.

시간 단위당 100인 펄스가 0.25 시간 단위 동안 이어지면 저량에 25가 더해져야 한다.

```python
shock = mn.Model("shock", stop=10, dt=0.25)
received = shock.stock("received", 0)
shock.flow("delivery", 100 * mn.pulse(3, 0.25), target=received)
shock.run()["received"].iloc[-1]                 # 25.0
shock.run(method="rk45")["received"].iloc[-1]    # 0.0: 적분기가 펄스를 건너뛰었다
```
