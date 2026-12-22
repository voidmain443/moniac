"""What the pages of the structure catalog say: one entry for each structure.

``scripts/make_catalog.py`` runs the code of every entry and writes the pages. An entry
has the example (``code``, which ends by drawing the typical behaviour), the text in
English and Korean, and one thought experiment. Numbers in the text are not typed here:
``values`` computes them from the runs, and the text names them in braces, so the pages
cannot say something the model does not do.

All text is written for moniac. The references of a structure are in its class
(``moniac.patterns``), and the index names the topic of a textbook chapter, never its
words.
"""

from __future__ import annotations

import numpy as np


def when(series, condition) -> float:
    """The first time at which ``condition`` holds for ``series``."""
    hit = series[condition(series)]
    return float(hit.index[0]) if len(hit) else float("nan")


def last(series) -> float:
    return float(series.iloc[-1])


def settled(series, band: float = 0.02) -> float:
    """The time after which ``series`` stays within ``band`` of its last value."""
    final = last(series)
    outside = series[np.abs(series - final) > band * abs(final)]
    return float(outside.index[-1]) if len(outside) else float(series.index[0])


#: Korean labels of the variables that an example defines outside its structure. The
#: figures of the Korean pages show them; the code that a page prints stays the same in
#: both languages, without label arguments.
LABELS = {
    "material_delay": {"orders": "주문"},
    "information_delay": {"price": "가격"},
    "adaptive_expectations": {"rise": "연간 상승폭", "inflation": "인플레이션"},
    "aging_chain": {"births": "출생"},
    "coflow": {
        "staff": "직원",
        "tenure": "근속 기간",
        "hiring": "채용",
        "leaving": "퇴사",
        "rookie_skill": "신입 처리량",
    },
    "stock_management": {"customer_demand": "고객 수요"},
    "capacity_expansion": {"demand": "수요"},
    "learning_curve": {"output": "생산량"},
    "market_share": {
        "our_attractiveness": "우리 제품 매력도",
        "other_products": "다른 제품 매력도",
    },
}

#: Korean words for the names that an example gives to parts of its structure (the
#: cohorts of the aging chain). They replace the name in the Korean labels of the members.
WORDS_KO = {
    "aging_chain": {"young": "청년층", "adult": "장년층", "old": "노년층"},
}

#: The comments in the example code, in Korean for the Korean pages.
COMMENTS = {
    "# the next stage takes these orders as its demand": "# 다음 단계는 이 단계의 주문을 수요로 받는다",
}

#: Where the first paragraph of a page ends: the words that open its second paragraph.
BREAKS = {
    "overshoot_and_collapse": {"en": "In logistic growth", "ko": "로지스틱 성장에서는"},
    "material_delay": {"en": "Each stock empties with", "ko": "각 저량은 시간 상수"},
    "information_delay": {"en": "Unlike a material delay", "ko": "물질 지연과 달리"},
    "adaptive_expectations": {
        "en": "Two properties matter",
        "ko": "모형에서는 두 가지 성질이",
    },
    "trend_extrapolation": {
        "en": "For a variable that grows at a constant rate",
        "ko": "변수가 일정한 비율로 성장하면",
    },
    "aging_chain": {"en": "A change at the entrance", "ko": "입구에서 생긴 변화는"},
    "coflow": {"en": "The average is the total", "ko": "평균은 총량을"},
    "stock_management": {"en": "Stages in a row", "ko": "여러 단계가 이어지면"},
    "capacity_expansion": {"en": "This is stock management", "ko": "재고 관리 구조에서"},
    "bass_diffusion": {"en": "Advertising starts the process", "ko": "따라 할 채택자가"},
    "sir": {"en": "Which one dominates", "ko": "어느 쪽이 지배하는지는"},
    "learning_curve": {"en": "In a model of a market", "ko": "시장 모형에서 이 구조는"},
    "market_share": {"en": "Customers do not switch", "ko": "고객이 한꺼번에"},
    "capital_accumulation": {"en": "This is the core", "ko": "노동력이 일정한 솔로"},
    "debt_dynamics": {"en": "What a borrower can carry", "ko": "차입자가 감당할 수 있는"},
}

#: The topic of the textbook chapters that a group follows, for the index page.
TOPICS = {
    "growth": {
        "en": "Exponential change, approach to a goal, limits to growth",
        "ko": "지수적 변화, 목표로 다가가는 점근 행태, 성장의 한계",
    },
    "delays": {
        "en": "Delays, expectations and the oscillation they cause",
        "ko": "지연과 기대, 지연이 만드는 진동",
    },
    "chains": {
        "en": "Stocks in a row: transitions between states",
        "ko": "이어진 저량 사이의 천이",
    },
    "decisions": {
        "en": "Inventory, orders and capacity",
        "ko": "재고와 주문, 생산 능력",
    },
    "diffusion": {"en": "Diffusion of products and diseases", "ko": "제품과 질병의 확산"},
    "competition": {"en": "Competition and learning", "ko": "경쟁과 학습"},
    "economy": {
        "en": "Putting the patterns together in models of an economy",
        "ko": "여러 유형을 합친 경제 모형",
    },
}

ENTRIES = [
    {
        "id": "exponential_growth",
        "code": """m = mn.Model("savings", stop=40, dt=0.25, method="rk4", time_unit="year")
s = pt.exponential_growth(m, "savings", initial=100, growth_rate=0.07, unit="USD")
m.run()[[s.quantity]].sd.plot()""",
        "about": {
            "en": "The inflow of the stock is a fixed fraction of the stock itself. More in "
            "the stock means a larger inflow, and a larger inflow means still more in the "
            "stock: one reinforcing loop, and nothing that holds it back. Savings that earn "
            "interest, a population with a constant birth rate and prices under steady "
            "inflation all grow this way. The stock doubles in a fixed time, "
            "`ln 2 / growth_rate`, however large it has become.",
            "ko": "저량의 유입량이 저량 자신의 일정한 비율이다. 저량이 커지면 유입량이 늘고, "
            "유입량이 늘면 저량이 더 커진다. 강화 루프 하나가 있을 뿐이고 이를 막는 것은 없다. "
            "이자가 붙는 예금, 출생률이 일정한 인구, 물가가 일정한 비율로 오를 때의 가격이 "
            "이렇게 늘어난다. 저량은 크기와 관계없이 일정한 시간 `ln 2 / growth_rate`마다 두 "
            "배가 된다.",
        },
        "behaviour": {
            "en": "At 7% a year, 100 USD become {end:,.0f} USD in 40 years. The doubling time "
            "is {doubling:.1f} years, so the amount doubles four times in the run.",
            "ko": "연 7%로 늘어나는 100달러는 40년 뒤 {end:,.0f}달러가 된다. 배가 시간이 "
            "{doubling:.1f}년이어서 실행 기간에 네 번 두 배가 된다.",
        },
        "question": {
            "en": "If the growth rate is half as high, is the amount after 40 years half as large?",
            "ko": "성장률이 절반이면 40년 뒤의 금액도 절반인가?",
        },
        "experiment": 'm.run({"savings.growth_rate": [0.035, 0.07]}).plot(s.quantity)',
        "answer": {
            "en": "No. At 3.5% the amount is {low:,.0f} USD, a quarter of the {end:,.0f} USD "
            "at 7%: half the rate doubles the doubling time, so the stock doubles twice "
            "instead of four times.",
            "ko": "아니다. 3.5%에서는 {low:,.0f}달러로, 7%일 때({end:,.0f}달러)의 4분의 1이다. "
            "성장률이 절반이면 배가 시간이 두 배로 길어져, 같은 기간에 네 번이 아니라 두 번만 "
            "두 배가 된다.",
        },
        "values": lambda run, runs, s: {
            "end": last(run[s.quantity]),
            "doubling": float(run["savings.doubling_time"].iloc[0]),
            "low": last(runs[s.quantity][0]),
        },
    },
    {
        "id": "exponential_decay",
        "code": """m = mn.Model("dose", stop=36, dt=0.25, method="rk4", time_unit="hour")
s = pt.exponential_decay(m, "drug", initial=200, time_constant=6, unit="mg")
m.run()[[s.quantity]].sd.plot()""",
        "about": {
            "en": "The outflow of the stock is the stock divided by a time constant. As the "
            "stock empties the outflow shrinks with it, so the stock never quite reaches "
            "zero: one balancing loop whose goal is an empty stock. A drug leaving the "
            "blood, machines wearing out and customers who cancel at a constant rate "
            "behave like this. The time constant is the average time a unit stays in the "
            "stock, and the stock halves every `ln 2 * time_constant`.",
            "ko": "저량의 유출량이 저량을 시간 상수로 나눈 값이다. 저량이 줄면 유출량도 함께 "
            "줄어들기 때문에 저량은 0에 가까워질 뿐 0이 되지는 않는다. 비어 있는 상태가 목표인 "
            "균형 루프 하나다. 혈액에서 빠져나가는 약물, 낡아 가는 기계, 일정한 비율로 "
            "해지하는 고객이 이렇게 줄어든다. 시간 상수는 한 단위가 저량에 머무는 평균 "
            "시간이며, 저량은 `ln 2 * time_constant`마다 절반이 된다.",
        },
        "behaviour": {
            "en": "With a time constant of 6 hours the half-life is {half:.1f} hours. After "
            "one time constant {one:.0f} mg of the 200 mg are left (37%), and after 36 "
            "hours {end:.1f} mg.",
            "ko": "시간 상수가 6시간이면 반감기는 {half:.1f}시간이다. 200mg 가운데 시간 상수 "
            "하나가 지난 뒤에는 {one:.0f}mg(37%)이 남고, 36시간 뒤에는 {end:.1f}mg이 남는다.",
        },
        "question": {
            "en": "How much of the drug is left after 12 hours when it leaves the body "
            "twice as fast, and when it leaves half as fast?",
            "ko": "약물이 두 배 빨리 빠져나갈 때와 절반 속도로 빠져나갈 때, 12시간 뒤에 얼마가 "
            "남는가?",
        },
        "experiment": 'm.run({"drug.time_constant": [3, 6, 12]}).plot(s.quantity)',
        "answer": {
            "en": "{fast:.0f} mg, {base:.0f} mg and {slow:.0f} mg for time constants of 3, 6 "
            "and 12 hours. Twelve hours are four, two and one time constants, and each time "
            "constant leaves 37% of what was there.",
            "ko": "시간 상수가 3, 6, 12시간일 때 각각 {fast:.0f}mg, {base:.0f}mg, {slow:.0f}mg이 "
            "남는다. 12시간은 시간 상수의 네 배, 두 배, 한 배이고, 시간 상수 하나가 지날 때마다 "
            "37%가 남는다.",
        },
        "values": lambda run, runs, s: {
            "half": float(run["drug.half_life"].iloc[0]),
            "one": float(run[s.quantity].loc[6.0]),
            "end": last(run[s.quantity]),
            "fast": float(runs[s.quantity][0].loc[12.0]),
            "base": float(runs[s.quantity][1].loc[12.0]),
            "slow": float(runs[s.quantity][2].loc[12.0]),
        },
    },
    {
        "id": "goal_seeking",
        "code": """m = mn.Model("heating", stop=20, dt=0.25, method="rk4", time_unit="hour")
s = pt.goal_seeking(m, "room", goal=22, initial=10, adjustment_time=3, unit="degrees")
m.run()[[s.state, s.goal]].sd.plot()""",
        "about": {
            "en": "The stock changes by a fixed fraction of the gap between a goal and "
            "itself. A large gap gives a fast correction and a small gap a slow one, so the "
            "stock approaches the goal quickly at first and ever more slowly later, "
            "without overshooting. This is the balancing loop in its simplest form: a "
            "room that is heated, an inventory that is topped up, a workforce that is "
            "hired towards a target. `adjustment_time` is the time in which the gap "
            "would close if the correction kept its first speed.",
            "ko": "저량이 목표와 자신의 차이 가운데 일정한 비율만큼 바뀐다. 차이가 크면 빨리, "
            "작으면 천천히 고치므로 저량은 처음에는 빠르게, 갈수록 느리게 목표로 다가가고 "
            "목표를 넘지 않는다. 균형 루프의 가장 단순한 형태다. 난방 중인 방의 온도, 채워 넣는 "
            "재고, 목표 인원에 맞춰 뽑는 인력이 이렇게 움직인다. 조정 시간 `adjustment_time`은 "
            "처음 속도가 그대로 이어진다고 할 때 차이가 모두 메워지는 데 걸리는 시간이다.",
        },
        "behaviour": {
            "en": "The room starts at 10 degrees with a goal of 22. After one adjustment "
            "time (3 hours) it is at {one:.1f} degrees: 63% of the gap is closed. It is "
            "within 5% of the gap after {t95:.1f} hours, three adjustment times.",
            "ko": "방은 10도에서 출발하고 목표는 22도다. 조정 시간 하나(3시간)가 지나면 "
            "{one:.1f}도로, 차이의 63%가 메워진다. 남은 차이가 5% 아래로 내려가는 때는 조정 "
            "시간의 세 배인 {t95:.1f}시간 뒤다.",
        },
        "question": {
            "en": "If the heating is twice as strong (half the adjustment time), is the "
            "room warm twice as soon?",
            "ko": "난방이 두 배 세면(조정 시간이 절반이면) 방이 두 배 빨리 따뜻해지는가?",
        },
        "experiment": 'm.run({"room.adjustment_time": [1.5, 3, 6]}).plot(s.state)',
        "answer": {
            "en": "Yes. The room is within 5% of the gap after {fast:.1f}, {t95:.1f} and "
            "{slow:.1f} hours for adjustment times of 1.5, 3 and 6 hours: always three "
            "adjustment times. The shape of the curve stays the same and only its time "
            "axis is stretched.",
            "ko": "그렇다. 조정 시간이 1.5, 3, 6시간일 때 남은 차이가 5% 아래로 내려가는 데 각각 "
            "{fast:.1f}, {t95:.1f}, {slow:.1f}시간이 걸린다. 언제나 조정 시간의 세 배다. 곡선의 "
            "모양은 같고 시간축만 늘어나거나 줄어든다.",
        },
        "values": lambda run, runs, s: {
            "one": float(run[s.state].loc[3.0]),
            "t95": when(run[s.state], lambda x: x >= 22 - 0.05 * 12),
            "fast": when(runs[s.state][0], lambda x: x >= 22 - 0.05 * 12),
            "slow": when(runs[s.state][2], lambda x: x >= 22 - 0.05 * 12),
        },
    },
    {
        "id": "logistic_growth",
        "code": """m = mn.Model("pond", stop=30, dt=0.125, method="rk4", time_unit="year")
s = pt.logistic_growth(m, "fish", initial=10, growth_rate=0.5, carrying_capacity=1000, unit="fish")
m.run()[[s.population, s.net_growth]].sd.plot()""",
        "about": {
            "en": "The stock grows by a fraction of itself, and that fraction falls in a "
            "straight line as the stock fills its carrying capacity. Two loops share the "
            "stock. While it is small the reinforcing loop of growth dominates and the "
            "stock grows almost exponentially; near the capacity the balancing loop of "
            "crowding takes over and growth stops. The result is S-shaped growth. The net "
            "growth is largest when the stock is half the capacity, which is where the "
            "dominant loop changes.",
            "ko": "저량은 자신의 일정한 비율만큼 늘어나는데, 그 비율은 저량이 수용 한계를 채워 "
            "갈수록 직선으로 떨어진다. 두 루프가 저량 하나를 함께 움직인다. 저량이 작을 때는 "
            "성장의 강화 루프가 지배해 거의 지수적으로 늘고, 수용 한계에 가까워지면 과밀의 "
            "균형 루프가 지배해 성장이 멈춘다. 그 결과가 S자 성장이다. 순증가량은 저량이 수용 "
            "한계의 절반일 때 가장 크고, 지배 루프도 그때 바뀐다.",
        },
        "behaviour": {
            "en": "Ten fish in a pond that carries 1,000 pass 500 in year {half:.1f}, when "
            "the net growth peaks at {peak:.0f} fish a year, and reach 990 in year "
            "{full:.1f}.",
            "ko": "1,000마리를 수용하는 연못에 10마리를 넣으면 {half:.1f}년에 500마리를 넘는다. "
            "이때 순증가량이 연 {peak:.0f}마리로 가장 크다. 990마리에는 {full:.1f}년에 "
            "이른다.",
        },
        "question": {
            "en": "If the pond is stocked with ten times as many fish, is it full ten "
            "times sooner?",
            "ko": "처음에 물고기를 열 배 넣으면 연못이 열 배 빨리 차는가?",
        },
        "experiment": 'm.run({"fish.initial": [10, 100]}).plot(s.population)',
        "answer": {
            "en": "No. With 100 fish the pond reaches 990 in year {more:.1f} instead of "
            "year {full:.1f}. The larger start only skips the first {saved:.1f} years of "
            "almost exponential growth; the slow last stretch near the capacity is the "
            "same.",
            "ko": "아니다. 100마리로 시작하면 990마리에 이르는 때가 {full:.1f}년에서 "
            "{more:.1f}년으로 당겨질 뿐이다. 처음에 많이 넣어 건너뛰는 것은 지수적으로 늘어나는 "
            "초기 {saved:.1f}년이고, 수용 한계 근처에서 느려지는 마지막 구간은 그대로다.",
        },
        "values": lambda run, runs, s: {
            "half": when(run[s.population], lambda x: x >= 500),
            "peak": float(run[s.net_growth].max()),
            "full": when(run[s.population], lambda x: x >= 990),
            "more": when(runs[s.population][1], lambda x: x >= 990),
            "saved": when(run[s.population], lambda x: x >= 990)
            - when(runs[s.population][1], lambda x: x >= 990),
        },
    },
    {
        "id": "overshoot_and_collapse",
        "code": """m = mn.Model("island", stop=300, dt=0.25, method="rk4", time_unit="year")
s = pt.overshoot_and_collapse(m, "island")
m.run()[[s.population, s.resource]].sd.plot()""",
        "about": {
            "en": "A population lives on a resource that grows back, such as a forest. "
            "People are born faster when the resource is plentiful, and each person "
            "harvests from it. Growth of the population is a reinforcing loop; the "
            "shrinking resource closes a balancing loop around it, but only after the "
            "damage is done, because the resource is a stock that takes long to grow "
            "back. In logistic growth the limit is fixed and the stock stops below it. "
            "Here the population itself wears the limit down, so it grows past what the "
            "resource can carry and then falls with it.",
            "ko": "숲처럼 다시 자라는 자원에 기대어 사는 인구다. 자원이 넉넉할수록 출생이 많고, "
            "사람마다 자원을 수확한다. 인구 증가는 강화 루프이고, 줄어드는 자원이 이를 누르는 "
            "균형 루프를 만든다. 그런데 자원은 다시 자라는 데 오래 걸리는 저량이어서 이 균형 "
            "루프는 자원이 이미 줄어든 뒤에야 작동한다. 로지스틱 성장에서는 한계가 고정돼 있어 "
            "저량이 그 아래에서 멈춘다. 이 구조에서는 인구가 한계 자체를 깎아 내리므로, 인구가 "
            "자원이 감당할 수준을 넘어 늘어난 뒤 자원과 함께 줄어든다.",
        },
        "behaviour": {
            "en": "Forty people on an island with 12,000 trees grow to {peak:.0f} in year "
            "{peak_year:.0f}. By then {trees:,.0f} trees are left, births fall below "
            "deaths, and the population drops to {trough:.0f} by year {trough_year:.0f}. "
            "The resource can carry {rest:.0f} people for good: the peak is "
            "{times:.1f} times that.",
            "ko": "나무 12,000그루가 있는 섬에서 40명으로 시작한 인구는 {peak_year:.0f}년에 "
            "{peak:.0f}명까지 늘어난다. 이때 나무는 {trees:,.0f}그루만 남아 출생이 사망보다 "
            "적어지고, 인구는 {trough_year:.0f}년에 {trough:.0f}명까지 줄어든다. 이 자원이 계속 "
            "부양할 수 있는 인구는 {rest:.0f}명인데, 정점의 인구는 그 {times:.1f}배였다.",
        },
        "question": {
            "en": "Does a resource that grows back four times as fast prevent the collapse?",
            "ko": "자원이 네 배 빨리 다시 자라면 붕괴를 피할 수 있는가?",
        },
        "experiment": 'm.run({"island.regeneration_rate": [0.01, 0.04]}).plot(s.population)',
        "answer": {
            "en": "It softens it. With a regeneration rate of 0.04 the population peaks at "
            "{fast_peak:.0f} and falls to {fast_trough:.0f}, {fast_drop:.0%} below the "
            "peak, against a fall of {drop:.0%} at 0.01. The overshoot remains, because "
            "the delay between harvesting and scarcity remains.",
            "ko": "붕괴의 크기가 줄어든다. 재생률이 0.04이면 인구는 {fast_peak:.0f}명에서 정점을 "
            "찍고 {fast_trough:.0f}명으로 줄어 정점보다 {fast_drop:.0%} 낮아진다. 재생률이 "
            "0.01일 때는 {drop:.0%} 낮아졌다. 그래도 과잉 성장은 남는다. 수확이 자원 부족으로 "
            "나타나기까지의 지연이 그대로이기 때문이다.",
        },
        "values": lambda run, runs, s: {
            "peak": float(run[s.population].max()),
            "peak_year": float(run[s.population].idxmax()),
            "trees": float(run[s.resource].loc[run[s.population].idxmax()]),
            "trough": float(run[s.population].loc[run[s.population].idxmax() :].min()),
            "trough_year": float(run[s.population].loc[run[s.population].idxmax() :].idxmin()),
            "rest": 0.01 * 12000 * (1 - 1 / (0.1 * 25)) / 1.0,
            "times": float(run[s.population].max()) / 72,
            "drop": 1
            - float(run[s.population].loc[run[s.population].idxmax() :].min())
            / float(run[s.population].max()),
            "fast_peak": float(runs[s.population][1].max()),
            "fast_trough": float(runs[s.population][1].loc[runs[s.population][1].idxmax() :].min()),
            "fast_drop": 1
            - float(runs[s.population][1].loc[runs[s.population][1].idxmax() :].min())
            / float(runs[s.population][1].max()),
        },
    },
    {
        "id": "material_delay",
        "code": """m = mn.Model("shipping", stop=24, dt=0.125, method="rk4", time_unit="week")
orders = m.aux("orders", 10 + mn.step(10, 2), unit="cases/week")
s = pt.material_delay(m, "transit", inflow=orders, delay_time=4, order=3, unit="cases")
m.run()[[orders, s.outflow]].sd.plot()""",
        "about": {
            "en": "Goods that are shipped, people in training and buildings under "
            "construction spend time on the way. A material delay holds what flows in "
            "inside a chain of stocks and lets it out later; nothing is lost and nothing "
            "is added, so what is in transit is the inflow times the delay time once the "
            "flows have settled. Each stock empties with the time constant "
            "`delay_time / order`. With one stock the first units of a step arrive at "
            "once and the rest trickle in. With more stocks the arrivals gather around "
            "the delay time, and a very high order approaches a conveyor belt "
            "(`mn.delay_conveyor`). The order is a number of stocks that you choose, "
            "`stage_1` to `stage_n`, and the built-in `mn.delay` computes the same "
            "outflow without showing the stocks.",
            "ko": "배송 중인 물건, 교육 중인 인력, 건설 중인 건물은 도착하기까지 시간이 걸린다. "
            "물질 지연은 들어온 양을 이어진 저량에 담아 두었다가 나중에 내보낸다. 중간에 "
            "사라지거나 생기는 양이 없으므로, 흐름이 안정되면 이동 중인 양은 유입량에 지연 "
            "시간을 곱한 값이다. 각 저량은 시간 상수 `delay_time / order`로 비워진다. 저량이 "
            "하나이면 유입량이 계단처럼 늘 때 일부가 곧바로 나오고 나머지가 조금씩 뒤따른다. "
            "저량이 많을수록 도착이 지연 시간 근처에 모이고, 차수가 아주 높으면 컨베이어 벨트"
            "(`mn.delay_conveyor`)에 가까워진다. 차수는 사용자가 정하는 저량의 개수이며 저량의 "
            "이름은 `stage_1`부터 `stage_n`이다. 내장 함수 `mn.delay`는 이 저량들을 드러내지 "
            "않고 같은 유출량을 계산한다.",
        },
        "behaviour": {
            "en": "Orders double from 10 to 20 cases a week in week 2. The outflow has "
            "made half of the step in week {half:.1f} and 95% of it in week {most:.1f}. "
            "The goods in transit grow from {before:.0f} to {after:.0f} cases: 20 cases "
            "a week times 4 weeks.",
            "ko": "2주에 주문이 주당 10상자에서 20상자로 두 배가 된다. 유출량은 {half:.1f}주에 "
            "증가분의 절반을, {most:.1f}주에 95%를 따라잡는다. 이동 중인 양은 {before:.0f}상자에서 "
            "{after:.0f}상자로 늘어난다. 주당 20상자에 4주를 곱한 값이다.",
        },
        "question": {
            "en": "How much is on the way when the delay is 2, 4 or 8 weeks?",
            "ko": "지연 시간이 2주, 4주, 8주이면 이동 중인 양은 각각 얼마인가?",
        },
        "experiment": 'm.run({"transit.delay_time": [2, 4, 8]}).plot(s.in_transit)',
        "answer": {
            "en": "{short:.0f}, {after:.0f} and {long:.0f} cases at the end of the run: the "
            "inflow of 20 cases a week times the delay time. A longer delay does not "
            "change how much arrives in the end, only how much is tied up on the way and "
            "how long the change takes to show.",
            "ko": "실행이 끝날 때 각각 {short:.0f}, {after:.0f}, {long:.0f}상자다. 주당 유입량 "
            "20상자에 지연 시간을 곱한 값이다. 지연이 길어져도 결국 도착하는 양은 같다. 달라지는 "
            "것은 이동 중에 묶여 있는 양과 변화가 드러나기까지 걸리는 시간이다.",
        },
        "values": lambda run, runs, s: {
            "half": when(run[s.outflow], lambda x: x >= 15),
            "most": when(run[s.outflow], lambda x: x >= 19.5),
            "before": float(run[s.in_transit].iloc[0]),
            "after": last(run[s.in_transit]),
            "short": last(runs[s.in_transit][0]),
            "long": last(runs[s.in_transit][2]),
        },
    },
    {
        "id": "information_delay",
        "code": """m = mn.Model("price", stop=30, dt=0.125, method="rk4", time_unit="month")
price = m.aux("price", 100 + mn.step(50, 5), unit="USD")
s = pt.information_delay(m, "buyers", actual=price, delay_time=4, unit="USD")
m.run()[[price, s.perceived]].sd.plot()""",
        "about": {
            "en": "People act on what they believe a value to be, and beliefs follow "
            "the facts gradually: reports are collected, averaged and discussed before "
            "anyone trusts a change. An information delay is that belief as a stock, "
            "corrected by a fraction of its error in every unit of time (exponential "
            "smoothing). It is a balancing loop like goal seeking, with the actual value "
            "as its goal. Unlike a material delay it conserves nothing: a belief is "
            "revised, it does not travel, and the perceived value can change without "
            "anything flowing anywhere. The same structure filters noise, which is why "
            "a longer delay gives a calmer but later picture. `order=3` passes the "
            "value through three stocks; the built-in `mn.smooth` computes the same.",
            "ko": "사람은 어떤 값을 자신이 믿는 대로 받아들여 행동하고, 그 믿음은 사실을 천천히 "
            "따라간다. 보고를 모으고 평균을 내고 논의한 뒤에야 변화를 받아들이기 때문이다. "
            "정보 지연은 이 믿음을 저량으로 두고 매 시점에 오차의 일정한 비율만큼 고친다(지수 "
            "평활). 실제 값을 목표로 삼는 균형 루프라는 점에서 목표 추구와 같다. 물질 지연과 "
            "달리 보존되는 양은 없다. 믿음은 이동하는 것이 아니라 고쳐지는 것이어서, 어디로도 "
            "흘러가는 양 없이 인지한 값이 바뀐다. 같은 구조가 잡음을 걸러 내므로, 지연이 길수록 "
            "인지한 값은 덜 흔들리는 대신 늦어진다. `order=3`을 주면 값이 저량 세 개를 거치며, "
            "내장 함수 `mn.smooth`가 같은 계산을 한다.",
        },
        "behaviour": {
            "en": "The price jumps from 100 to 150 USD in month 5. Four months later, one "
            "delay time, buyers believe it is {one:.0f} USD (63% of the change), and they "
            "are within 1 USD of the new price in month {most:.0f}.",
            "ko": "5개월째에 가격이 100달러에서 150달러로 오른다. 지연 시간 하나인 4개월이 "
            "지나면 구매자는 가격을 {one:.0f}달러로 인지한다(변화의 63%). 인지한 값과 새 가격의 "
            "차이가 1달러 안으로 들어오는 때는 {most:.0f}개월째다.",
        },
        "question": {
            "en": "What do buyers believe four months after the jump when they form "
            "their view over 1, 4 or 8 months?",
            "ko": "구매자가 1개월, 4개월, 8개월에 걸쳐 인식을 바꾼다면, 가격이 오르고 4개월 뒤에 "
            "가격을 얼마로 인지하는가?",
        },
        "experiment": 'm.run({"buyers.delay_time": [1, 4, 8]}).plot(s.perceived)',
        "answer": {
            "en": "{fast:.0f}, {one:.0f} and {slow:.0f} USD. With a delay of 8 months buyers "
            "have taken in only {share:.0%} of the change after four months, so a "
            "decision that rests on their view still answers the old price.",
            "ko": "각각 {fast:.0f}, {one:.0f}, {slow:.0f}달러다. 지연 시간이 8개월이면 4개월 뒤에도 "
            "변화의 {share:.0%}만 받아들인 상태여서, 이 인식에 따른 결정은 여전히 예전 가격에 "
            "맞춰져 있다.",
        },
        "values": lambda run, runs, s: {
            "one": float(run[s.perceived].loc[9.0]),
            "most": when(run[s.perceived], lambda x: x >= 149),
            "fast": float(runs[s.perceived][0].loc[9.0]),
            "slow": float(runs[s.perceived][2].loc[9.0]),
            "share": (float(runs[s.perceived][2].loc[9.0]) - 100) / 50,
        },
    },
    {
        "id": "adaptive_expectations",
        "code": """m = mn.Model("inflation", stop=40, dt=0.125, method="rk4", time_unit="year")
rise = m.const("rise", 0.5, unit="points/year")
inflation = m.aux("inflation", 2 + rise * mn.ramp(1, 5, 21), unit="points")
s = pt.adaptive_expectations(m, "public", actual=inflation, adjustment_time=3, unit="points")
m.run()[[inflation, s.expected]].sd.plot()""",
        "about": {
            "en": "Under adaptive expectations people expect what they have seen, and "
            "revise the expectation by a fraction of each error. The equations are those "
            "of a first-order information delay; the name says what the stock stands "
            "for: expected inflation, expected demand, expected price. Two properties "
            "matter in models. After a change that lasts, the expectation arrives at the "
            "new value. While the variable keeps rising, the expectation stays below it "
            "by the rise per unit of time multiplied by `adjustment_time`, so it is "
            "wrong in the same direction for as long as the trend lasts.",
            "ko": "적응적 기대에서는 사람들이 지금까지 본 값을 기대값으로 삼고, 오차가 생길 "
            "때마다 그 일부만큼 기대를 고친다. 식은 1차 정보 지연과 같고, 이름은 저량이 무엇을 "
            "나타내는지를 말한다. 기대 인플레이션, 기대 수요, 기대 가격이 그 예다. 모형에서는 "
            "두 가지 성질이 중요하다. 변화가 한 번 일어나 그대로 유지되면 기대는 새 값에 "
            "도달한다. 반면 변수가 계속 오르는 동안에는 기대가 실제보다 낮게 유지되고, 그 "
            "차이는 단위 시간당 상승 폭에 `adjustment_time`을 곱한 값이다. 추세가 이어지는 한 "
            "기대는 같은 방향으로 계속 틀린다.",
        },
        "behaviour": {
            "en": "Inflation rises by 0.5 points a year from year 5 to year 21, from 2% "
            "to 10%. The expectation follows {gap:.1f} points behind (0.5 times 3 years) "
            "and reaches 10% only after inflation has stopped rising: it is within 0.1 "
            "points in year {arrive:.0f}.",
            "ko": "인플레이션이 5년부터 21년까지 해마다 0.5%포인트씩 올라 2%에서 10%가 된다. "
            "기대는 {gap:.1f}%포인트(0.5에 3년을 곱한 값) 뒤처져 따라가고, 인플레이션이 멈춘 "
            "뒤에야 10%에 다가간다. 차이가 0.1%포인트 안으로 들어오는 때는 {arrive:.0f}년이다.",
        },
        "question": {
            "en": "How far behind is the expectation while inflation rises, for "
            "adjustment times of 1, 3 and 6 years?",
            "ko": "조정 시간이 1년, 3년, 6년이면 인플레이션이 오르는 동안 기대는 얼마나 "
            "뒤처지는가?",
        },
        "experiment": 'm.run({"public.adjustment_time": [1, 3, 6]}).plot("public.error")',
        "answer": {
            "en": "By {fast:.1f}, {gap:.1f} and {slow:.1f} points in year 21. The error is "
            "the slope times the adjustment time once the trend has lasted a few "
            "adjustment times; at 6 years it is still growing towards 3 points when the "
            "rise ends.",
            "ko": "21년에 각각 {fast:.1f}, {gap:.1f}, {slow:.1f}%포인트다. 추세가 조정 시간의 몇 "
            "배만큼 이어지면 오차는 기울기에 조정 시간을 곱한 값이 된다. 조정 시간이 6년이면 "
            "상승이 끝날 때까지도 오차가 3%포인트를 향해 커지는 중이다.",
        },
        "values": lambda run, runs, s: {
            "gap": float(run["public.error"].loc[21.0]),
            "arrive": when(run[s.expected], lambda x: x >= 9.9),
            "fast": float(runs["public.error"][0].loc[21.0]),
            "slow": float(runs["public.error"][2].loc[21.0]),
        },
    },
    {
        "id": "trend_extrapolation",
        "code": """m = mn.Model("sales", stop=40, dt=0.125, method="rk4", time_unit="year")
sales = pt.exponential_growth(m, "sales", initial=100, growth_rate=0.05, unit="units")
s = pt.trend_extrapolation(m, "planner", actual=sales.quantity, unit="units")
m.run()[[s.trend]].sd.plot()""",
        "about": {
            "en": "A planner who expects growth to continue needs a growth rate, and "
            "has only the past to read it from. This structure compares a perceived "
            "present value (the actual value, smoothed over `perception_time`) with a "
            "reference, the same value smoothed again over `historical_horizon`. The "
            "fractional gap between the two, divided by the horizon, is the growth rate "
            "they indicate, and the perceived trend follows it over `trend_time`. The "
            "forecast extends the perceived value by the trend. For a variable that "
            "grows at a constant rate the trend settles at exactly that rate; after a "
            "change of pace it lags, and a forecast made from it overshoots a "
            "turning point. The built-in `mn.trend` and `mn.forecast` are shorter forms "
            "of the same idea.",
            "ko": "성장이 이어진다고 보는 계획 담당자에게는 성장률이 필요한데, 성장률을 읽어 낼 "
            "근거는 과거뿐이다. 이 구조는 인지한 현재 값(실제 값을 `perception_time`에 걸쳐 "
            "평활한 값)을 기준 값과 비교한다. 기준 값은 인지한 현재 값을 `historical_horizon`에 "
            "걸쳐 한 번 더 평활한 값이다. 두 값의 차이를 기준 값과 기간으로 나누면 현재 추세가 "
            "나오고, 인지한 추세는 `trend_time`에 걸쳐 이를 따라간다. 예측값은 인지한 현재 "
            "값을 이 추세로 늘린 값이다. 변수가 일정한 비율로 성장하면 추세는 정확히 그 "
            "성장률에 자리 잡는다. 반면 성장 속도가 바뀌면 추세가 뒤처지므로, 이 추세로 만든 "
            "예측은 전환점을 지나쳐 버린다. 내장 함수 `mn.trend`와 `mn.forecast`로 같은 계산을 "
            "한 줄에 쓸 수 있다.",
        },
        "behaviour": {
            "en": "Sales grow by 5% a year, and the planner starts with no trend in "
            "mind. The perceived trend is {early:.1%} after 4 years, passes 4.5% in year "
            "{most:.1f} and ends at {end:.2%}.",
            "ko": "판매량은 해마다 5%씩 늘고, 계획 담당자는 처음에 추세가 없다고 본다. 인지한 "
            "추세는 4년 뒤 {early:.1%}이고 {most:.1f}년에 4.5%를 넘으며, 실행이 끝날 때는 "
            "{end:.2%}다.",
        },
        "question": {
            "en": "Does a planner who looks back over a longer period find the trend "
            "sooner or later?",
            "ko": "과거를 더 길게 돌아보는 담당자는 추세를 더 빨리 알아내는가, 더 늦게 알아내는가?",
        },
        "experiment": 'm.run({"planner.historical_horizon": [2, 4, 8]}).plot(s.trend)',
        "answer": {
            "en": "Later. The perceived trend passes 4.5% in year {short:.1f}, {most:.1f} "
            "and {long:.1f} for horizons of 2, 4 and 8 years. A long horizon averages "
            "over more of the past, which protects against noise and costs time.",
            "ko": "더 늦게 알아낸다. 과거 기준 기간이 2년, 4년, 8년일 때 인지한 추세가 4.5%를 넘는 "
            "때는 각각 {short:.1f}년, {most:.1f}년, {long:.1f}년이다. 기간이 길면 더 먼 과거까지 "
            "평균하므로 잡음에는 덜 흔들리지만 그만큼 시간이 걸린다.",
        },
        "values": lambda run, runs, s: {
            "early": float(run[s.trend].loc[4.0]),
            "most": when(run[s.trend], lambda x: x >= 0.045),
            "end": last(run[s.trend]),
            "short": when(runs[s.trend][0], lambda x: x >= 0.045),
            "long": when(runs[s.trend][2], lambda x: x >= 0.045),
        },
    },
    {
        "id": "aging_chain",
        "code": """m = mn.Model("population", stop=120, dt=0.25, method="rk4", time_unit="year")
births = m.aux("births", 700 - mn.step(300, 10), unit="people/year")
s = pt.aging_chain(m, "people", inflow=births, cohorts=["young", "adult", "old"],
                   residence_time=[15, 50, 15])
m.run()[["people.young", "people.adult", "people.old"]].sd.plot()""",
        "about": {
            "en": "An aging chain splits a stock into cohorts that are passed through "
            "in order: age groups, school years, the ranks of a firm, the stages of a "
            "project. What leaves one cohort enters the next, after staying "
            "`residence_time` on average, and a cohort may also lose a fraction of "
            "itself (`loss_rate`, such as deaths). A change at the entrance reaches the "
            "cohorts one after the other, each with the delay of all cohorts before it, "
            "so the composition of the total changes long before the total does. The "
            "cohorts are stocks of the module under the names you give, as many as you "
            "name. Each cohort empties at a rate proportional to its content, which "
            "mixes ages inside it; more and narrower cohorts follow a birth cohort more "
            "sharply.",
            "ko": "노화 사슬은 저량을 차례로 거쳐 가는 코호트로 나눈다. 연령층, 학년, 회사의 "
            "직급, 프로젝트의 단계가 그 예다. 한 코호트에서 나온 양은 평균 `residence_time`만큼 "
            "머문 뒤 다음 코호트로 들어가고, 코호트마다 일정한 비율이 빠져나갈 수도 있다"
            "(`loss_rate`, 예를 들어 사망). 입구에서 생긴 변화는 코호트에 차례로 전해지며, 뒤의 "
            "코호트일수록 앞 코호트의 지연이 모두 더해져 늦게 나타난다. 그래서 합계가 바뀌기 "
            "훨씬 전부터 구성이 먼저 바뀐다. 코호트는 사용자가 준 이름을 가진 모듈의 저량이고, "
            "개수는 이름을 준 만큼이다. 각 코호트는 담긴 양에 비례해 비워지므로 코호트 안에서는 "
            "나이가 섞인다. 코호트를 더 잘게 나눌수록 한 해에 태어난 집단을 더 뚜렷하게 "
            "따라간다.",
        },
        "behaviour": {
            "en": "Births fall from 700 to 400 a year in year 10. The young have made "
            "half of their fall by year {young:.0f}, the adults by year {adult:.0f} and "
            "the old by year {old:.0f}. The chain starts in equilibrium, so no cohort "
            "grows: they shrink one after the other. In the meantime the share of the "
            "old in the total rises from {share0:.1%} to {share1:.1%} at its highest, in "
            "year {share_year:.0f}.",
            "ko": "10년에 출생이 연 700명에서 400명으로 줄어든다. 감소 폭의 절반에 이르는 때는 "
            "청년층이 {young:.0f}년, 장년층이 {adult:.0f}년, 노년층이 {old:.0f}년이다. 사슬이 "
            "균형점에서 출발하므로 늘어나는 코호트는 없고 차례로 줄어든다. 그 사이 "
            "전체에서 노년층이 차지하는 비율은 {share0:.1%}에서 {share_year:.0f}년에 가장 높은 "
            "{share1:.1%}까지 오른다.",
        },
        "question": {
            "en": "If people stay 25 years in the last cohort instead of 15, how many "
            "more old people are there in the end?",
            "ko": "마지막 코호트에 머무는 기간이 15년에서 25년으로 늘면 노년층은 결국 얼마나 "
            "많아지는가?",
        },
        "experiment": 'm.run({"people.residence_time_old": [15, 25]}).plot("people.old")',
        "answer": {
            "en": "{long:,.0f} instead of {base:,.0f} at the end of the run, and 10,000 "
            "instead of 6,000 once the chain has settled: in equilibrium a cohort holds "
            "its inflow, here 400 people a year, times its residence time. The run with "
            "25 years starts with {start:,.0f}, because the chain starts in equilibrium "
            "with the residence times it is given.",
            "ko": "실행이 끝날 때 노년층은 {long:,.0f}명으로, 체류 시간이 15년일 때의 "
            "{base:,.0f}명보다 많다. 사슬이 안정된 뒤에는 각각 10,000명과 6,000명이 된다. 균형점에서 코호트의 크기는 유입량"
            "(여기서는 연 400명)에 체류 시간을 곱한 값이기 때문이다. 체류 시간이 25년인 실행은 "
            "{start:,.0f}명에서 출발한다. 사슬이 주어진 체류 시간의 균형점에서 시작하기 "
            "때문이다.",
        },
        "values": lambda run, runs, s: {
            "young": when(run["people.young"], lambda x: x <= (700 + 400) / 2 * 15),
            "adult": when(run["people.adult"], lambda x: x <= (700 + 400) / 2 * 50),
            "old": when(run["people.old"], lambda x: x <= (700 + 400) / 2 * 15),
            "share0": float((run["people.old"] / run[s.total]).iloc[0]),
            "share1": float((run["people.old"] / run[s.total]).max()),
            "share_year": float((run["people.old"] / run[s.total]).idxmax()),
            "base": last(runs["people.old"][0]),
            "long": last(runs["people.old"][1]),
            "start": float(runs["people.old"][1].iloc[0]),
        },
    },
    {
        "id": "coflow",
        "code": """m = mn.Model("workforce", stop=40, dt=0.125, method="rk4", time_unit="year")
staff = m.stock("staff", 100, unit="people")
tenure = m.const("tenure", 10, unit="year")
hiring = m.flow("hiring", 10 + mn.step(20, 5), target=staff, unit="people/year")
leaving = m.flow("leaving", staff / tenure, source=staff, unit="people/year")
rookie = m.const("rookie_skill", 0.4, unit="tasks/day")
s = pt.coflow(m, "skill", quantity=staff, inflow=hiring, outflow=leaving,
              inflow_attribute=rookie, initial_average=1, attribute_unit="tasks/day")
m.run()[[staff, s.average]].sd.plot()""",
        "about": {
            "en": "A stock counts people, machines or loans; a model often needs to "
            "know something about them as well: their average skill, age or interest "
            "rate. A co-flow keeps the total of that attribute in a second stock beside "
            "the first. Whatever enters the stock adds its own attribute to the total, "
            "and whatever leaves takes the current average with it. The average is the "
            "total divided by the stock. It moves towards the attribute of the inflow at "
            "the pace at which the stock is replaced, so a stock that turns over slowly "
            "remembers for a long time what it was made of. The stock and its flows "
            "stay in your model: the structure reads them through its input ports.",
            "ko": "저량은 사람, 기계, 대출의 수를 센다. 모형에는 그 구성원의 평균 숙련도, 평균 "
            "나이, 평균 금리 같은 속성도 필요할 때가 많다. 공동 흐름은 이 속성의 총량을 원래 "
            "저량 옆의 두 번째 저량에 담는다. 저량에 들어오는 양은 자신의 속성을 총량에 더하고, "
            "나가는 양은 그때의 평균만큼 총량에서 덜어 낸다. 평균은 총량을 저량으로 나눈 값이다. 평균은 "
            "저량이 교체되는 속도로 유입분의 속성에 다가간다. 그래서 천천히 교체되는 저량은 "
            "예전 구성을 오래 유지한다. 저량과 그 유량은 사용자의 모형에 그대로 있고, 이 구조는 "
            "입력 포트로 그 값을 읽는다.",
        },
        "behaviour": {
            "en": "A staff of 100 does 1 task a day each. From year 5 the firm hires 30 "
            "people a year instead of 10, and a new hire does 0.4 tasks. The staff "
            "grows towards 300, and the average falls to {mid:.2f} by year 15 and to "
            "{end:.2f} by year 40: it approaches 0.4, the skill of the people who now "
            "make up most of the staff.",
            "ko": "직원 100명이 한 사람당 하루 1건을 처리한다. 5년부터 채용을 연 10명에서 "
            "30명으로 늘리는데, 신입은 하루 0.4건을 처리한다. 직원 수는 300명을 향해 늘고, 평균 "
            "처리량은 15년에 {mid:.2f}건, 40년에 {end:.2f}건으로 떨어진다. 평균은 이제 직원의 "
            "대부분을 이루는 신입의 수준 0.4에 다가간다.",
        },
        "question": {
            "en": "Training doubles the skill of a new hire to 0.8. How much of the "
            "fall of the average does that prevent?",
            "ko": "교육으로 신입의 처리량을 0.8건으로 두 배 높이면 평균의 하락을 얼마나 막을 수 "
            "있는가?",
        },
        "experiment": 'm.run({"rookie_skill": [0.4, 0.8]}).plot(s.average)',
        "answer": {
            "en": "Two thirds of it. The average ends at {trained:.2f} instead of "
            "{end:.2f}. The gap to the old average of 1 is the gap of the inflow, "
            "diluted by the people who were there before, so it scales with 1 minus the "
            "skill of a new hire.",
            "ko": "3분의 2를 막는다. 실행이 끝날 때 평균은 {trained:.2f}건으로, 교육이 없을 때의 {end:.2f}건보다 높다. "
            "예전 평균 1과의 차이는 유입분과의 차이가 기존 직원에 섞여 옅어진 것이므로, 1에서 "
            "신입의 처리량을 뺀 값에 비례한다.",
        },
        "values": lambda run, runs, s: {
            "mid": float(run[s.average].loc[15.0]),
            "end": last(run[s.average]),
            "trained": last(runs[s.average][1]),
        },
    },
    {
        "id": "stock_management",
        "code": """m = mn.Model("beer_game", stop=40, dt=0.25, time_unit="week")
incoming = m.aux("customer_demand", 4 + mn.step(4, 5), unit="cases/week")
stages = []
for name in ["retailer", "wholesaler", "distributor", "factory"]:
    s = pt.stock_management(m, name, demand=incoming, delay=2, adjustment_time=4)
    stages.append(s)
    incoming = s.orders              # the next stage takes these orders as its demand
m.run()[[stage.inventory for stage in stages]].sd.plot()""",
        "about": {
            "en": "Whoever keeps a stock at a goal while filling it takes time manages "
            "two stocks: the inventory, and the supply line of what is ordered and has "
            "not arrived. The orders of this structure have three parts: the demand "
            "that is expected, a share of the gap between the desired and the actual "
            "inventory, and a share of the gap of the supply line, weighted by "
            "`supply_line_weight`. Each gap closes a balancing loop. The loop through "
            "the inventory contains the acquisition delay, and a balancing loop with a "
            "delay oscillates when it is pushed hard. The loop through the supply line "
            "has no delay and damps the first: it stops the stage from ordering again "
            "what is already on its way. Stages in a row pass their orders on as "
            "demand, so each stage sees a larger swing than its customer caused. The "
            "example is the supply chain of the beer game, four stages chained through "
            "`orders`.",
            "ko": "채우는 데 시간이 걸리는 재고를 목표 수준으로 유지하려면 저량 두 개를 관리해야 "
            "한다. 하나는 재고이고, 다른 하나는 주문했지만 아직 도착하지 않은 물량인 공급선이다. "
            "이 구조의 주문은 세 부분의 합이다. 기대 수요, 목표 재고와 실제 재고의 차이 가운데 "
            "일부, 그리고 공급선의 차이 가운데 일부에 `supply_line_weight`를 곱한 값이다. 두 "
            "차이가 각각 균형 루프를 만든다. 재고를 거치는 루프에는 조달 지연이 들어 있는데, "
            "지연이 있는 균형 루프는 세게 조정할수록 진동한다. 공급선을 거치는 루프에는 지연이 "
            "없어 이 진동을 줄인다. 이미 주문해 둔 물량을 다시 주문하지 않게 하기 때문이다. "
            "여러 단계가 이어지면 한 단계의 주문이 다음 단계의 수요가 되므로, 뒤 단계일수록 "
            "고객이 일으킨 것보다 큰 변동을 겪는다. 예제는 맥주 게임의 공급망으로, 네 단계를 "
            "`orders`로 이었다.",
        },
        "behaviour": {
            "en": "Customers order 8 cases a week instead of 4 from week 5. The "
            "retailer's orders peak at {retailer:.1f} cases a week and the factory's at "
            "{factory:.1f}: every stage adds to the swing. The factory's inventory "
            "falls to {low:.1f} cases, and all four are back within half a case of the "
            "goal of 12 by week {back:.0f}.",
            "ko": "5주부터 고객 주문이 주당 4상자에서 8상자로 늘어난다. 주문의 정점은 소매점이 "
            "주당 {retailer:.1f}상자, 공장이 {factory:.1f}상자로, 단계를 거칠수록 변동이 "
            "커진다. 공장의 재고는 {low:.1f}상자까지 줄고, 네 단계의 재고가 모두 목표 12상자에서 "
            "반 상자 안으로 돌아오는 때는 {back:.0f}주다.",
        },
        "question": {
            "en": "What does the factory see when the retailer's supplier takes 2, 4 "
            "or 8 weeks to deliver?",
            "ko": "소매점이 주문한 물건이 2주, 4주, 8주 뒤에 도착한다면 공장이 받는 주문은 "
            "어떻게 달라지는가?",
        },
        "experiment": 'm.run({"retailer.delay": [2, 4, 8]}).plot("factory.orders")',
        "answer": {
            "en": "Its orders peak at {factory:.1f}, {mid:.1f} and {long:.1f} cases a "
            "week. A longer delay at the retailer means a longer supply line to fill "
            "after the step in demand, and the three stages behind it amplify those "
            "extra orders although nothing changed in their own part of the chain.",
            "ko": "공장의 주문 정점은 각각 주당 {factory:.1f}, {mid:.1f}, {long:.1f}상자다. "
            "소매점의 지연이 길면 수요가 늘어난 뒤 채워야 할 공급선도 길어진다. 뒤의 세 단계는 "
            "자기 구간에서 달라진 것이 없는데도 이 추가 주문을 더 키워서 전달한다.",
        },
        "values": lambda run, runs, s: {
            "retailer": float(run["retailer.orders"].max()),
            "factory": float(run["factory.orders"].max()),
            "low": float(run["factory.inventory"].min()),
            "back": max(
                settled(run[f"{n}.inventory"], 0.5 / 12)
                for n in ("retailer", "wholesaler", "distributor", "factory")
            ),
            "mid": float(runs["factory.orders"][1].max()),
            "long": float(runs["factory.orders"][2].max()),
        },
    },
    {
        "id": "capacity_expansion",
        "code": """m = mn.Model("plant", stop=40, dt=0.125, method="rk4", time_unit="year")
demand = m.aux("demand", 100 + mn.step(20, 5), unit="units/year")
s = pt.capacity_expansion(m, "plant", demand=demand, construction_time=2, lifetime=20)
m.run()[[s.capacity, s.utilisation]].sd.plot()""",
        "about": {
            "en": "Capacity is a stock that is expensive to change and slow to build. "
            "A firm wants enough of it to serve the demand it expects at its target "
            "utilisation. It starts construction to replace what wears out, to close "
            "the gap between desired and actual capacity, and to keep the right amount "
            "under construction. This is stock management with capacity in the place "
            "of inventory and the construction delay in the place of the acquisition "
            "delay, and it behaves alike: after a rise in demand the plant runs above "
            "its target utilisation until the new capacity is finished, and a firm "
            "that forgets what it has under construction builds too much.",
            "ko": "생산 능력은 바꾸는 데 돈이 많이 들고 짓는 데 오래 걸리는 저량이다. 기업은 "
            "기대 수요를 목표 가동률로 감당할 만큼의 능력을 갖추려 한다. 착공에는 세 가지 "
            "목적이 있다. 낡아서 폐기되는 능력을 대체하고, 목표 생산 능력과 실제 능력의 차이를 "
            "메우고, 건설 중인 물량을 알맞게 유지한다. 재고 관리 구조에서 재고 자리에 "
            "생산 능력이, 조달 지연 자리에 건설 기간이 들어간 구조이며 행태도 닮았다. 수요가 "
            "늘면 새 능력이 완공될 때까지 공장이 목표 가동률보다 높게 돌아가고, 건설 중인 "
            "물량을 잊은 기업은 필요보다 많이 짓는다.",
        },
        "behaviour": {
            "en": "Demand rises from 100 to 120 units a year in year 5. Utilisation "
            "jumps from 80% to {peak:.0%} and is back below 82% in year {back:.1f}; "
            "capacity grows from 125 to {end:.0f} units a year. Starts peak at "
            "{starts:.1f} a year, against {rest:.1f} needed in the end to replace "
            "discards.",
            "ko": "5년에 수요가 연 100개에서 120개로 늘어난다. 가동률은 80%에서 {peak:.0%}로 "
            "뛰었다가 {back:.1f}년에 82% 아래로 돌아오고, 생산 능력은 연 125개에서 {end:.0f}개로 "
            "늘어난다. 착공은 연 {starts:.1f}개까지 늘었다가, 폐기분을 대체하는 데 필요한 연 "
            "{rest:.1f}개로 내려온다.",
        },
        "question": {
            "en": "How long does the plant run hot when construction takes 1, 2 or 4 years?",
            "ko": "건설 기간이 1년, 2년, 4년이면 공장이 목표보다 높은 가동률로 돌아가는 기간은 "
            "얼마나 되는가?",
        },
        "experiment": 'm.run({"plant.construction_time": [1, 2, 4]}).plot(s.utilisation)',
        "answer": {
            "en": "Utilisation is back below 82% after {fast:.1f}, {base:.1f} and "
            "{slow:.1f} years. The construction time adds to the time the firm needs to "
            "notice the demand and to decide, so halving it does not halve the wait.",
            "ko": "수요가 늘어난 뒤 가동률이 82% 아래로 돌아오기까지 각각 {fast:.1f}년, "
            "{base:.1f}년, {slow:.1f}년이 걸린다. 건설 기간은 기업이 수요를 알아차리고 결정하는 "
            "시간에 더해지는 것이어서, 건설 기간을 절반으로 줄여도 기다리는 기간이 절반이 "
            "되지는 않는다.",
        },
        "values": lambda run, runs, s: {
            "peak": float(run[s.utilisation].max()),
            "back": when(run[s.utilisation].loc[5.5:], lambda x: x < 0.82),
            "end": last(run[s.capacity]),
            "starts": float(run["plant.starts"].max()),
            "rest": last(run["plant.starts"]),
            "fast": when(runs[s.utilisation][0].loc[5.5:], lambda x: x < 0.82) - 5,
            "base": when(runs[s.utilisation][1].loc[5.5:], lambda x: x < 0.82) - 5,
            "slow": when(runs[s.utilisation][2].loc[5.5:], lambda x: x < 0.82) - 5,
        },
    },
    {
        "id": "bass_diffusion",
        "code": """m = mn.Model("launch", stop=20, dt=0.0625, method="rk4", time_unit="year")
s = pt.bass_diffusion(m, "product", market_size=1000, innovation=0.03, imitation=0.38)
m.run()[[s.adopters, s.adoption]].sd.plot()""",
        "about": {
            "en": "A new product spreads through two channels. Some people adopt it "
            "because of advertising, at the rate `innovation` (the coefficient p) of "
            "those who have not adopted yet. Others adopt because they meet adopters: "
            "`imitation` (the coefficient q) times the share of the market that has "
            "adopted. Word of mouth is a reinforcing loop, since adopters make "
            "adopters, and the shrinking pool of potential adopters is a balancing "
            "loop that ends the growth. Advertising starts the process when there is "
            "no adopter to imitate, which logistic growth cannot do. Adoption, the "
            "sales of a product bought once, rises to a peak and falls; the adopters "
            "follow an S-shaped curve. The library model `bass_diffusion` has the same "
            "equations as a file.",
            "ko": "신제품은 두 경로로 퍼진다. 일부는 광고를 보고 채택하며, 그 속도는 아직 "
            "채택하지 않은 사람의 `innovation`(계수 p) 비율이다. 다른 일부는 채택자를 만나서 "
            "채택하며, 그 속도는 `imitation`(계수 q)에 시장에서 채택자가 차지하는 비율을 곱한 "
            "값이다. 채택자가 채택자를 만들기 때문에 입소문은 강화 루프이고, 줄어드는 잠재 "
            "고객은 성장을 끝내는 균형 루프다. 따라 할 채택자가 아직 없을 때 확산을 시작하게 "
            "하는 것은 광고인데, 로지스틱 성장에는 이런 시작점이 없다. 한 번만 사는 제품이라면 "
            "채택이 곧 판매량이고, 판매량은 정점까지 올랐다가 내려온다. 채택자 수는 S자 곡선을 "
            "그린다. 라이브러리 모형 `bass_diffusion`은 같은 식을 파일로 쓴 모형이다.",
        },
        "behaviour": {
            "en": "In a market of 1,000 people adoption peaks in year {peak_year:.1f} "
            "at {peak:.0f} people a year, when {then:.0f} have adopted. Half the market "
            "has adopted in year {half:.1f}, and {end:.0f} people after 20 years.",
            "ko": "1,000명 규모의 시장에서 채택은 {peak_year:.1f}년에 연 {peak:.0f}명으로 정점에 "
            "이르고, 이때 채택자는 {then:.0f}명이다. 시장의 절반이 채택하는 때는 {half:.1f}년이고, "
            "20년 뒤 채택자는 {end:.0f}명이다.",
        },
        "question": {
            "en": "If word of mouth is half as strong, how much later do sales peak?",
            "ko": "입소문의 효과가 절반이면 판매 정점은 얼마나 늦어지는가?",
        },
        "experiment": 'm.run({"product.imitation": [0.19, 0.38]}).plot(s.adoption)',
        "answer": {
            "en": "By {later:.1f} years: sales peak in year {weak_year:.1f} instead of "
            "year {peak_year:.1f}, and the peak is {weak:.0f} people a year instead of "
            "{peak:.0f}. The same people adopt in the end, spread over a longer time.",
            "ko": "{later:.1f}년 늦어진다. 판매 정점이 {peak_year:.1f}년에서 {weak_year:.1f}년으로 "
            "밀리고, 정점의 높이는 연 {peak:.0f}명에서 {weak:.0f}명으로 낮아진다. 결국 채택하는 "
            "사람은 같고, 채택이 더 긴 기간에 걸쳐 일어난다.",
        },
        "values": lambda run, runs, s: {
            "peak_year": float(run[s.adoption].idxmax()),
            "peak": float(run[s.adoption].max()),
            "then": float(run[s.adopters].loc[run[s.adoption].idxmax()]),
            "half": when(run[s.adopters], lambda x: x >= 500),
            "end": last(run[s.adopters]),
            "weak_year": float(runs[s.adoption][0].idxmax()),
            "weak": float(runs[s.adoption][0].max()),
            "later": float(runs[s.adoption][0].idxmax()) - float(run[s.adoption].idxmax()),
        },
    },
    {
        "id": "sir",
        "code": """m = mn.Model("epidemic", stop=300, dt=0.125, method="rk4", time_unit="day")
s = pt.sir(m, "flu", population=1000, contact_rate=6, infectivity=0.05, duration=10)
m.run()[[s.susceptible, s.infectious, s.recovered]].sd.plot()""",
        "about": {
            "en": "In a closed population everyone is susceptible, infectious or "
            "recovered and immune. Infection moves people from the first stock to the "
            "second: each susceptible person meets `contact_rate` people per unit of "
            "time, a share of them infectious, and a contact infects with the "
            "probability `infectivity`. Recovery moves them on after `duration`. More "
            "infectious people infect more, a reinforcing loop, while the shrinking "
            "number of susceptible people and recovery are balancing loops. Which one "
            "dominates is decided by the reproduction number, `contact_rate * "
            "infectivity * duration`: the number of people one case infects in a "
            "population that is wholly susceptible. Above 1 an epidemic grows, peaks "
            "when the susceptible share has fallen to 1 over that number, and ends "
            "with some people never infected.",
            "ko": "닫힌 인구에서 모든 사람은 감수성자, 감염자, 면역을 얻은 회복자 가운데 하나다. "
            "감염은 사람을 첫째 저량에서 둘째 저량으로 옮긴다. 감수성자 한 사람은 단위 시간에 "
            "`contact_rate`명을 만나고, 그 가운데 일부가 감염자이며, 감염자와 접촉하면 "
            "`infectivity`의 확률로 감염된다. 감염자는 `duration`이 지나면 회복한다. 감염자가 "
            "많을수록 더 많이 감염시키므로 감염은 강화 루프이고, 줄어드는 감수성자와 회복은 균형 "
            "루프다. 어느 쪽이 지배하는지는 기초감염재생산수 `contact_rate * infectivity * "
            "duration`이 정한다. 모두가 감수성자인 인구에서 환자 한 명이 감염시키는 사람 수다. "
            "이 값이 1보다 크면 전염병이 번지고, 감수성자의 비율이 이 값의 역수로 떨어질 때 "
            "감염자가 정점에 이르며, 끝까지 감염되지 않는 사람이 남는다.",
        },
        "behaviour": {
            "en": "With a reproduction number of 3, one case among 1,000 people leads "
            "to a peak of {peak:.0f} infectious on day {peak_day:.0f}, when "
            "{then:.0f} are still susceptible (a third). In the end {never:.0f} people "
            "were never infected.",
            "ko": "기초감염재생산수가 3이면 1,000명 가운데 환자 한 명에서 시작해 "
            "{peak_day:.0f}일에 감염자가 {peak:.0f}명으로 정점에 이른다. 이때 감수성자는 전체의 "
            "3분의 1인 {then:.0f}명이다. 끝까지 감염되지 않는 사람은 {never:.0f}명이다.",
        },
        "question": {
            "en": "If people halve their contacts, is the peak half as high?",
            "ko": "사람들이 접촉을 절반으로 줄이면 감염자의 정점도 절반이 되는가?",
        },
        "experiment": 'm.run({"flu.contact_rate": [3, 6]}).plot(s.infectious)',
        "answer": {
            "en": "It is far lower than half: {low:.0f} infectious at the peak instead "
            "of {peak:.0f}, on day {low_day:.0f} instead of day {peak_day:.0f}, and "
            "{low_never:.0f} people are never infected instead of {never:.0f}. Halving "
            "the contacts brings the reproduction number from 3 to 1.5, close to the "
            "threshold of 1, where the reinforcing loop barely outruns recovery.",
            "ko": "절반보다 훨씬 낮아진다. 정점의 감염자가 {peak:.0f}명에서 {low:.0f}명으로 줄고, "
            "정점은 {peak_day:.0f}일에서 {low_day:.0f}일로 늦어진다. 끝까지 감염되지 않는 사람은 "
            "{never:.0f}명에서 {low_never:.0f}명으로 늘어난다. 접촉을 절반으로 줄이면 "
            "기초감염재생산수가 3에서 1.5로 내려가 문턱값 1에 가까워지고, 이때는 강화 루프가 "
            "회복을 겨우 앞선다.",
        },
        "values": lambda run, runs, s: {
            "peak": float(run[s.infectious].max()),
            "peak_day": float(run[s.infectious].idxmax()),
            "then": float(run[s.susceptible].loc[run[s.infectious].idxmax()]),
            "never": last(run[s.susceptible]),
            "low": float(runs[s.infectious][0].max()),
            "low_day": float(runs[s.infectious][0].idxmax()),
            "low_never": last(runs[s.susceptible][0]),
        },
    },
    {
        "id": "learning_curve",
        "code": """m = mn.Model("factory", stop=30, dt=0.125, method="rk4", time_unit="year")
output = m.aux("output", 500, unit="units/year")
s = pt.learning_curve(m, "line", production=output, initial_cost=100, progress_ratio=0.8,
                      initial_experience=1000)
m.run()[[s.unit_cost]].sd.plot()""",
        "about": {
            "en": "The more of a product a firm has made, the cheaper it makes the "
            "next unit: workers learn, processes are improved, designs are simplified. "
            "The learning curve states the regularity that each doubling of cumulative "
            "production cuts the unit cost to a fixed share, the progress ratio. "
            "Experience is a stock that production fills and nothing drains, so the "
            "cost can only fall; but each doubling takes twice the output of the one "
            "before, so the cost falls ever more slowly in time. In a model of a "
            "market the structure closes a reinforcing loop: a lower cost allows a "
            "lower price, a lower price sells more, and more sales add experience "
            "faster.",
            "ko": "기업은 제품을 많이 만들어 볼수록 다음 한 개를 더 싸게 만든다. 작업자가 일을 "
            "익히고 공정이 개선되고 설계가 단순해지기 때문이다. 학습 곡선은 누적 생산량이 두 "
            "배가 될 때마다 단위 원가가 일정한 비율(진보율)로 떨어진다는 규칙성을 나타낸다. 누적 "
            "생산량은 생산이 채우기만 하고 빠져나가는 것이 없는 저량이어서 원가는 내려가기만 "
            "한다. 다만 두 배가 되려면 매번 앞선 때의 두 배를 생산해야 하므로, 시간이 갈수록 "
            "원가는 더 느리게 내려간다. 시장 모형에서 이 구조는 강화 루프를 만든다. 원가가 "
            "내려가면 가격을 낮출 수 있고, 가격이 낮으면 더 많이 팔리며, 많이 팔릴수록 경험이 "
            "빨리 쌓인다.",
        },
        "behaviour": {
            "en": "With a progress ratio of 80% and 500 units a year, the unit cost "
            "falls from 100 USD to 80 in year {first:.0f}, when cumulative production "
            "has doubled from 1,000 to 2,000, to 64 in year {second:.0f} and to "
            "{end:.1f} USD after 30 years.",
            "ko": "진보율이 80%이고 해마다 500개를 생산하면, 누적 생산량이 1,000개에서 2,000개로 "
            "두 배가 되는 {first:.0f}년에 단위 원가가 100달러에서 80달러로 내려간다. "
            "{second:.0f}년에는 64달러가 되고, 30년 뒤에는 {end:.1f}달러다.",
        },
        "question": {
            "en": "What does the unit cost after 30 years depend on more: a progress "
            "ratio of 70% instead of 80%, or twice the output?",
            "ko": "30년 뒤의 단위 원가를 더 크게 좌우하는 것은 무엇인가? 진보율을 80%에서 70%로 "
            "낮추는 것인가, 생산량을 두 배로 늘리는 것인가?",
        },
        "experiment": 'm.run({"line.progress_ratio": [0.7, 0.8, 0.9]}).plot(s.unit_cost)',
        "answer": {
            "en": "The progress ratio. The cost ends at {steep:.1f}, {end:.1f} and "
            "{flat:.1f} USD for ratios of 70%, 80% and 90%. Twice the output adds "
            "less than one doubling of experience in 30 years, which at 80% brings "
            "the cost to {double:.1f} USD.",
            "ko": "진보율이다. 진보율이 70%, 80%, 90%일 때 30년 뒤의 원가는 각각 {steep:.1f}, "
            "{end:.1f}, {flat:.1f}달러다. 생산량을 두 배로 늘려도 30년 동안 누적 생산량이 한 번 "
            "더 두 배가 되는 데 못 미치며, 진보율 80%에서 원가는 {double:.1f}달러가 된다.",
        },
        "values": lambda run, runs, s: {
            "first": when(run[s.experience], lambda x: x >= 2000),
            "second": when(run[s.experience], lambda x: x >= 4000),
            "end": last(run[s.unit_cost]),
            "steep": last(runs[s.unit_cost][0]),
            "flat": last(runs[s.unit_cost][2]),
            "double": 100 * ((1000 + 1000 * 30) / 1000) ** float(np.log2(0.8)),
        },
    },
    {
        "id": "market_share",
        "code": """m = mn.Model("market", stop=20, dt=0.125, method="rk4", time_unit="year")
ours = m.aux("our_attractiveness", 1 + mn.step(1, 5), unit="1")
others = m.const("other_products", 3, unit="1")
s = pt.market_share(m, "product", attractiveness=ours, competitor_attractiveness=others,
                    adjustment_time=2)
m.run()[[s.market_share, "product.indicated_share"]].sd.plot()""",
        "about": {
            "en": "Customers compare. This structure gives each product an "
            "attractiveness, a positive number that the model makes from price, "
            "quality, delivery delay or whatever customers weigh, and says that a "
            "product's share is its attractiveness divided by the sum over all "
            "products. Shares then always add up to one, and what counts is the "
            "attractiveness relative to the others, not its size. Customers do not "
            "switch at once, so the market share is a stock that approaches the "
            "indicated share over `adjustment_time`. Feed the attractiveness from a "
            "variable that the share itself improves, such as a learning curve or a "
            "network of users, and the structure becomes the reinforcing loop by "
            "which the larger product gets larger.",
            "ko": "고객은 제품을 비교한다. 이 구조는 제품마다 매력도를 둔다. 매력도는 가격, 품질, "
            "납기처럼 고객이 따지는 요소로 모형이 만드는 양수다. 한 제품의 점유율은 그 제품의 "
            "매력도를 모든 제품의 매력도 합으로 나눈 값이다. 그러면 점유율의 합은 언제나 1이고, "
            "점유율은 다른 제품과 비교한 매력도로 정해진다. 고객이 "
            "한꺼번에 옮겨 가지는 않으므로 시장 점유율은 매력도에 따른 점유율에 "
            "`adjustment_time`에 걸쳐 다가가는 저량이다. 학습 곡선이나 사용자 네트워크처럼 "
            "점유율이 높을수록 좋아지는 변수에서 매력도를 가져오면, 큰 제품이 더 커지는 강화 "
            "루프가 된다.",
        },
        "behaviour": {
            "en": "Our product is as attractive as 1 against 3 for the others, a share "
            "of 25%. In year 5 its attractiveness doubles. The indicated share jumps "
            "to {goal:.0%} at once, and the market share follows: {one:.1%} two years "
            "later and {end:.1%} at the end.",
            "ko": "우리 제품의 매력도는 1이고 나머지 제품의 합은 3이어서 점유율은 25%다. 5년에 "
            "우리 제품의 매력도가 두 배가 된다. 매력도에 따른 점유율은 곧바로 {goal:.0%}로 "
            "뛰고 시장 점유율이 이를 따라간다. 2년 뒤에는 {one:.1%}, 실행이 끝날 때는 "
            "{end:.1%}다.",
        },
        "question": {
            "en": "Attractiveness doubled and the share rose from 25% to 40%, not to "
            "50%. What happens when the competitors answer and double theirs too?",
            "ko": "매력도가 두 배가 됐는데 점유율은 25%에서 50%가 아니라 40%로 올랐다. 경쟁 "
            "제품도 매력도를 두 배로 높여 대응하면 어떻게 되는가?",
        },
        "experiment": 'm.run({"other_products": [3, 6]}).plot(s.market_share)',
        "answer": {
            "en": "The share ends at {answer:.1%} instead of {end:.1%}: back where it "
            "began, since 2 against 6 is 1 against 3. Until year 5 that run shows what "
            "standing still costs: a share of {before:.1%} against competitors who "
            "improved alone.",
            "ko": "실행이 끝날 때 점유율은 {answer:.1%}로, 처음 수준으로 "
            "돌아간다. 2 대 6은 1 대 3과 같기 때문이다. 이 실행의 5년까지는 가만히 있을 때 잃는 "
            "것을 보여 준다. 경쟁 제품만 좋아진 동안 점유율은 {before:.1%}였다.",
        },
        "values": lambda run, runs, s: {
            "goal": last(run["product.indicated_share"]),
            "one": float(run[s.market_share].loc[7.0]),
            "end": last(run[s.market_share]),
            "answer": last(runs[s.market_share][1]),
            "before": float(runs[s.market_share][1].loc[4.0]),
        },
    },
    {
        "id": "capital_accumulation",
        "code": """m = mn.Model("economy", stop=150, dt=0.25, method="rk4", time_unit="year")
s = pt.capital_accumulation(m, "economy", initial=40, saving_rate=0.2, depreciation_rate=0.05)
m.run()[[s.capital, s.output]].sd.plot()""",
        "about": {
            "en": "Capital produces output, a share of output is saved and invested, "
            "and investment adds to capital: a reinforcing loop. Capital also wears "
            "out in proportion to itself, a balancing loop. Whether growth goes on "
            "depends on how much output an extra unit of capital adds. With "
            "diminishing returns (`capital_share` below 1) each addition yields less, "
            "investment grows more slowly than depreciation, and capital approaches "
            "the steady state at which the two are equal. This is the core of the "
            "growth model of Solow with a constant labour force; the library model "
            "`solow_growth` adds population growth and technical progress. Output is "
            "written relative to a reference point, `productivity * (capital / "
            "reference_capital) ** capital_share`, so that every number has a unit "
            "that can be checked.",
            "ko": "자본이 산출을 만들고, 산출의 일부가 저축되어 투자되며, 투자는 자본을 늘린다. "
            "강화 루프다. 한편 자본은 자신의 크기에 비례해 낡아 없어진다. 균형 루프다. 성장이 "
            "이어지는지는 자본 한 단위가 산출을 얼마나 늘리는지에 달려 있다. 수확 체감이 "
            "있으면(`capital_share`가 1보다 작으면) 자본을 늘릴수록 산출이 덜 늘어나 투자가 "
            "감가상각보다 느리게 커지고, 자본은 둘이 같아지는 정상 상태로 다가간다. 노동력이 "
            "일정한 솔로 성장 모형의 핵심 구조이며, 라이브러리 모형 `solow_growth`는 여기에 "
            "인구 증가와 기술 진보를 더한 모형이다. 산출은 기준점에 대한 비율로 `productivity * "
            "(capital / reference_capital) ** capital_share`라고 쓴다. 모든 값의 단위를 검사할 "
            "수 있게 하기 위해서다.",
        },
        "behaviour": {
            "en": "From a capital of 40 the economy grows towards a steady state of "
            "{rest:.0f}, where an output of {output:.1f} a year and a saving rate of "
            "20% just replace the 5% of capital that wears out. Half of the way is "
            "covered in year {half:.0f}.",
            "ko": "자본 40에서 출발한 경제는 정상 상태의 자본 {rest:.0f}를 향해 성장한다. 정상 "
            "상태에서는 연 {output:.1f}의 산출 가운데 20%를 저축해, 해마다 낡아 없어지는 자본 "
            "5%를 꼭 대체한다. 출발점에서 정상 상태까지 거리의 절반에 이르는 때는 "
            "{half:.0f}년이다.",
        },
        "question": {
            "en": "Does a higher saving rate always mean more to consume in the long run?",
            "ko": "저축률이 높을수록 장기적으로 소비할 수 있는 양도 늘어나는가?",
        },
        "experiment": (
            'm.run({"economy.saving_rate": [0.1, 0.2, 0.3, 0.4]}).plot("economy.consumption")'
        ),
        "answer": {
            "en": "No. Consumption after 150 years is {c10:.2f}, {c20:.2f}, {c30:.2f} "
            "and {c40:.2f} a year for saving rates of 10%, 20%, 30% and 40%. It is "
            "highest at 30%, the capital share: the golden rule. Beyond it the extra "
            "capital costs more to maintain than it adds to output.",
            "ko": "아니다. 저축률이 10%, 20%, 30%, 40%일 때 150년 뒤의 소비는 각각 연 {c10:.2f}, "
            "{c20:.2f}, {c30:.2f}, {c40:.2f}이다. 저축률이 자본소득분배율과 같은 30%일 때 가장 "
            "높다(황금률). 이보다 더 저축하면 늘어난 자본을 유지하는 비용이 그 자본이 늘리는 "
            "산출보다 크다.",
        },
        "values": lambda run, runs, s: {
            "rest": 100 * (0.2 * 30 / (0.05 * 100)) ** (1 / 0.7),
            "output": last(run[s.output]),
            "half": when(
                run[s.capital],
                lambda x: x >= (40 + 100 * (0.2 * 30 / (0.05 * 100)) ** (1 / 0.7)) / 2,
            ),
            **{
                f"c{int(rate * 100)}": last(runs["economy.consumption"][i])
                for i, rate in enumerate((0.1, 0.2, 0.3, 0.4))
            },
        },
    },
    {
        "id": "debt_dynamics",
        "code": """m = mn.Model("public_debt", stop=100, dt=0.25, method="rk4", time_unit="year")
gdp = pt.exponential_growth(m, "gdp", initial=1000, growth_rate=0.04, unit="USD/year")
s = pt.debt_dynamics(m, "state", income=gdp.quantity, deficit_ratio=0.02,
                     interest_rate=0.02, initial_ratio=0.5)
m.run()[[s.debt_ratio]].sd.plot()""",
        "about": {
            "en": "Debt grows for two reasons: new borrowing, here a fixed share of "
            "income, and interest on the debt that exists. Interest is a reinforcing "
            "loop, since debt makes interest and unpaid interest makes debt. What a "
            "borrower can carry depends on income, so the variable to watch is the "
            "debt ratio, debt divided by income. Income that grows pulls the ratio "
            "down while interest pushes it up. The ratio settles at `deficit_ratio / "
            "(growth - interest_rate)` when income grows faster than the interest "
            "rate, and rises without limit when it does not. Because income is a flow "
            "per unit of time, the ratio is counted in units of time: 0.5 is half a "
            "year's income, or 50% of annual income. The example takes its income "
            "from another structure, `pt.exponential_growth`.",
            "ko": "부채는 두 가지 이유로 늘어난다. 하나는 신규 차입으로, 여기서는 소득의 일정한 "
            "비율이다. 다른 하나는 이미 있는 부채에 붙는 이자다. 부채가 이자를 낳고 갚지 않은 "
            "이자가 다시 부채가 되므로 이자는 강화 루프다. 차입자가 감당할 수 있는 부채는 "
            "소득에 달려 있으므로, 살펴볼 변수는 부채를 소득으로 나눈 부채 비율이다. 소득이 "
            "늘면 이 비율이 내려가고 이자는 비율을 끌어올린다. 소득의 성장률이 금리보다 "
            "높으면 부채 비율은 `deficit_ratio / (성장률 - interest_rate)`에 자리 잡고, 그렇지 "
            "않으면 끝없이 오른다. 소득은 단위 시간당 유량이므로 부채 비율의 단위는 시간이다. "
            "0.5는 반년 치 소득, 곧 연 소득의 50%를 뜻한다. 예제는 다른 구조인 "
            "`pt.exponential_growth`에서 소득을 가져온다.",
        },
        "behaviour": {
            "en": "Income grows by 4% a year, the state borrows 2% of it and pays 2% "
            "interest. The debt ratio rises from 0.5 years of income towards 0.02 / "
            "(0.04 - 0.02) = 1 year: it is {mid:.2f} after 30 years and {end:.2f} "
            "after 100, while the debt itself grows {times:.0f}-fold.",
            "ko": "소득은 해마다 4%씩 늘고, 정부는 소득의 2%를 새로 빌리며 2%의 이자를 낸다. 부채 "
            "비율은 소득 0.5년 치에서 0.02 / (0.04 - 0.02) = 1년 치를 향해 오른다. 30년 뒤 "
            "{mid:.2f}, 100년 뒤 {end:.2f}이고, 그동안 부채 자체는 {times:.0f}배가 된다.",
        },
        "question": {
            "en": "What happens to the debt ratio when the interest rate rises to the "
            "growth rate, and above it?",
            "ko": "금리가 성장률과 같아지거나 성장률보다 높아지면 부채 비율은 어떻게 되는가?",
        },
        "experiment": 'm.run({"state.interest_rate": [0.02, 0.04, 0.05]}).plot(s.debt_ratio)',
        "answer": {
            "en": "It no longer settles. At 4%, the growth rate, the ratio rises in a "
            "straight line by the deficit, to {equal:.1f} years of income after 100 "
            "years. At 5% it grows exponentially, to {above:.1f} years. A deficit "
            "that was harmless at 2% interest cannot be carried at 5%.",
            "ko": "더는 한 값에 자리 잡지 않는다. 금리가 성장률과 같은 4%이면 부채 비율은 적자 "
            "비율만큼 직선으로 올라 100년 뒤 소득 {equal:.1f}년 치가 된다. 5%이면 지수적으로 "
            "늘어 {above:.1f}년 치가 된다. 금리 2%에서는 문제없던 적자가 5%에서는 감당할 수 "
            "없는 적자가 된다.",
        },
        "values": lambda run, runs, s: {
            "mid": float(run[s.debt_ratio].loc[30.0]),
            "end": last(run[s.debt_ratio]),
            "times": last(run[s.debt]) / float(run[s.debt].iloc[0]),
            "equal": last(runs[s.debt_ratio][1]),
            "above": last(runs[s.debt_ratio][2]),
        },
    },
]
