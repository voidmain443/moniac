# 수업에서 의사결정 게임 하기

의사결정 게임에서는 식 대신 사람이 매 기간 모형의 상수 하나를 정한다. 이 페이지는 맥주 게임의 한
단계인 재고 관리 게임을 수업에서 진행하는 방법을 다룬다. 학생들은 주피터에서 게임을 하고 기록을 내며,
수업에서는 그 결과를 의사결정 규칙과 비교한다. 이 실험을 처음 한 Sterman(1989)은 참가자 대부분이 이미
낸 주문을 잊어버리고, 그 때문에 재고가 목표를 오르내리며 진동한다는 것을 보였다.

## 수업 전에

학생들에게는 위젯용 추가 패키지를 설치한 주피터가 필요하다. 각자의 컴퓨터든 공용 JupyterHub든 된다.

```bash
pip install "moniac[jupyter]" jupyterlab
```

라이브러리 모형 `stock_management`의 머리말에는 게임이 이미 정의되어 있다.

| 설정 | 값 |
|---|---|
| 결정 | `manual_orders`, 이번 주에 주문할 상자 수 |
| 보이는 것 | 순재고(음수면 밀린 주문), 주문해 두고 아직 받지 못한 공급선, 고객 수요, 도착량 |
| 라운드 | 한 주에 한 번, 40주 |
| 점수 | `total_cost`: 매주 재고 한 상자에 0.5달러, 밀린 주문 한 상자에 1달러. 낮을수록 좋다 |

주문은 낸 지 정확히 4주 뒤에 도착하고, 목표 재고는 12상자다. 고객 수요는 주 4상자에서 시작한다.
5주째에 수요가 두 배가 된다는 사실은 학생들에게 알리지 않는다.

먼저 교사가 규칙 몇 가지로 게임을 해 보고 점수의 범위를 알아 둔다. 규칙은 관측값과 시간을 받아 주문량을
돌려주는 함수다.

```python
import moniac as mn

mn.set_lang("ko")

model = mn.load("stock_management")


def chase(obs, t):
    """공급선은 무시하고, 매주 재고 차이의 절반을 메운다."""
    return max(0, obs["customer_demand"] + (12 - obs["net_inventory"]) / 2)


game = mn.DecisionGame.from_model(model)
game.observation()       # 1라운드에 참가자가 보는 값
game.play(chase)
game.score               # 약 434
```

공급선에 0.3의 가중치를 두는 모형 자체의 규칙은 약 231이고, 가중치를 1로 올리면 약 204로 내려간다
(`model.experiment("full_pipeline")`). 무슨 일이 있어도 매주 4상자를 주문하면 2,000이 넘는다.

## 변형 만들기

`DecisionGame.from_model`은 모형 파일의 `game:` 항목을 읽는다. 키워드 인자로 한 수업을 위해 설정을
바꿀 수 있고, `mn.DecisionGame(...)`으로는 어느 모형으로든 게임을 만든다.

```python
harder = mn.DecisionGame.from_model(model, params={"acquisition_delay": 6}, horizon=52)
own = mn.DecisionGame(
    model,
    decision="manual_orders",
    switch="use_manual_orders",           # 1로 두면 참가자의 주문이 규칙을 대신한다
    observe=["net_inventory", "customer_demand"],   # 공급선을 숨긴다
    period=1,
    score=lambda history: history["total_cost"].iloc[-1],
)
```

결정은 모형의 상수여야 한다. `switch`에는 게임이 1로 바꿀 상수를 적는다. 그러면 사람이 게임을 하는
동안 모형 자체의 의사결정 규칙은 빠진다.

## 수업에서 게임하기

학생마다 노트북에서 셀 하나를 실행한다.

```python
import moniac as mn

mn.set_lang("ko")
game = mn.DecisionGame.from_model(mn.load("stock_management"))
game.widget()
```

위젯에는 참가자가 보는 값, 지금까지의 그래프, 주문량을 넣는 칸, 한 주를 진행하는 버튼이 있다. 게임이
끝나면 점수가 나온다. `mn.set_lang("ko")`를 실행해 두면 위젯의 글자가 한국어로 나온다. 위젯 없이
`game.decide(8)`을 실행하면 8을 주문하고 한 라운드를 진행한 뒤 다음 관측값을 돌려준다.

## 결과 모으기

`game.log`에는 라운드마다 한 행이 있다. 라운드, 시간, 참가자가 본 값, 결정이 들어 있다. 게임이 끝나면
학생마다 이름과 점수를 붙여 저장하고, 그 파일을 공유 폴더에 올린다.

```python
game.log.assign(player="kim", score=game.score).to_csv("kim.csv", index=False)
```

여기서는 학생 세 명 대신 규칙 세 개로 게임을 해서, 코드를 그대로 실행할 수 있게 했다.

```python
from pathlib import Path

import pandas as pd


def steady(obs, t):
    return 4


def pipeline(obs, t):
    """공급선을 센다. 목표 공급선은 4주치 수요다."""
    gap = 12 - obs["net_inventory"] + 4 * obs["customer_demand"] - obs["supply_line"]
    return max(0, obs["customer_demand"] + gap / 2)


results = Path("results")
results.mkdir(exist_ok=True)
for player, rule in {"steady": steady, "chase": chase, "pipeline": pipeline}.items():
    game = mn.DecisionGame.from_model(model)
    game.play(rule)
    game.log.assign(player=player, score=game.score).to_csv(results / f"{player}.csv", index=False)
```

교사는 모든 파일을 표 하나로 읽는다.

```python
logs = pd.concat([pd.read_csv(path) for path in sorted(results.glob("*.csv"))], ignore_index=True)
logs.groupby("player")["score"].first().sort_values()       # 순위
logs.pivot(index="round", columns="player", values="manual_orders").plot()   # 주별 주문량
```

## 결과 토론하기

학생 한 명의 게임 뒤에 있는 전체 실행을 수업에서 보여 준다. 기록된 주문을 다시 재생하면 참가자가 보지
못한 변수까지 모든 변수를 걸음마다 볼 수 있다.

```python
orders = logs[logs["player"] == "chase"].set_index("round")["manual_orders"]
replay = mn.DecisionGame.from_model(model)
replay.play(lambda obs, t: orders[round(t) + 1])      # 1라운드는 시간 0
replay.history[["net_inventory", "supply_line", "orders"]].plot()
```

그다음 모형 파일에 있는 사고실험을 실행한다. 공급선을 온전히 세면 재고가 목표에 머물고, 비용도 모형
자체의 규칙보다 적다. 주문을 너무 많이 낸 참가자는 대개 Sterman이 설명한 대로, 물건이 도착하기 전까지
공급선을 거의 고려하지 않는다. 모형을 [스튜디오](studio.md)에서 열면 공급선 가중치를
움직이면서 진동이 줄어드는 것을 함께 볼 수 있다.

맥주 게임의 공급망 전체처럼 여러 사람이 함께 하는 게임은 계획되어 있다.

## 참고문헌

Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic
decision making experiment. *Management Science*, 35(3), 321–339.
<https://doi.org/10.1287/mnsc.35.3.321>
