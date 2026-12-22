# 모형 라이브러리

라이브러리의 모형은 `src/moniac/library/models/`에 있는 마크다운 파일이다. 모형마다 출처와
한국어·영어 이름표가 있고, 머리말에 사고실험이 정의돼 있다. 모형마다 논문이나 해석해의
결과를 재현하는 테스트가 있다.

```python
import moniac as mn

mn.library.catalog()                    # 이 목록을 DataFrame으로
m = mn.load("solow_growth")
m.experiments                           # 파일에 정의된 사고실험
m.experiment("golden_rule").plot("consumption")
print(mn.library.read("solow_growth"))  # 모형 문서 원문
```


## 인구 성장

`population` · 행태: 지수 성장

출생은 인구를 늘리는 강화 루프를, 사망은 인구를 줄이는 균형 루프를 이룬다. 출생률과 사망률의 차이가 지수 성장률이 된다.

사고실험:

- `replacement`: 출생률이 사망률(1/평균 수명)과 같아지면 인구는 어떻게 움직이나?
- `longer_life`: 평균 수명이 50년에서 80년으로 늘면 100년 뒤 인구는 몇 배가 되나?

출처:

- Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill.

## 욕조

`bathtub` · 행태: 목표 추구(1차 지연)

저량은 유입과 유출의 차이를 쌓는다. 유출이 수위에 비례하면 물의 양은 유입량 × 배수 시간인 균형점으로 지수적으로 다가간다.

사고실험:

- `open_faucet`: 10분에 수도꼭지를 분당 5리터에서 8리터로 열면 물은 얼마까지, 얼마나 빨리 차오르나?

출처:

- Sweeney, L. B., & Sterman, J. D. (2000). Bathtub dynamics: Initial results of a systems thinking inventory. System Dynamics Review, 16(4), 249–286. https://doi.org/10.1002/sdr.198

## 배스 확산 모형

`bass_diffusion` · 행태: S자 성장

신제품 채택은 광고(혁신 계수 p)와 입소문(모방 계수 q)으로 일어난다. 입소문은 채택자가 늘수록 강해지는 강화 루프이고 잠재 고객이 줄어드는 것은 균형 루프여서, 누적 채택은 S자 곡선을 그린다.

사고실험:

- `more_advertising`: 광고 효과(p)를 두 배로 높이면 판매 정점은 몇 년 앞당겨지나?
- `weak_word_of_mouth`: 입소문(q)이 약한 시장에서는 확산 곡선이 어떻게 달라지나?

출처:

- Bass, F. M. (1969). A new product growth for model consumer durables. Management Science, 15(5), 215–227. https://doi.org/10.1287/mnsc.15.5.215

## 솔로 성장 모형

`solow_growth` · 행태: 수렴(목표 추구)

1인당 자본은 투자로 늘고 감가상각과 인구 증가로 희석된다. 수확 체감 때문에 자본은 정상 상태로 수렴하고, 저축률은 소득 수준을 바꾸지만 장기 성장률은 바꾸지 못한다.

사고실험:

- `golden_rule`: 저축률을 20%에서 황금률 수준인 30%로 올리면 장기 소비와 성장률은 어떻게 되나?
- `over_saving`: 저축률이 50%면 장기 소비가 기본값(20%)일 때보다 줄어드나?

출처:

- Solow, R. M. (1956). A contribution to the theory of economic growth. The Quarterly Journal of Economics, 70(1), 65–94. https://doi.org/10.2307/1884513

## 굿윈 성장 순환

`goodwin_cycle` · 행태: 지속 진동(포식자-피식자)

고용률이 오르면 임금이 올라 이윤과 투자가 줄고, 성장이 둔화해 고용률이 다시 내려간다. 노동소득분배율과 고용률은 줄지도 커지지도 않는 순환을 반복하며, 순환의 크기는 초기값이 정한다.

사고실험:

- `faster_productivity`: 노동생산성 증가율이 연 2%에서 3%로 높아지면 순환의 중심은 어디로 옮겨 가나?
- `from_the_centre`: 순환의 중심(고용률 0.84, 노동소득분배율 0.82)에서 출발하면 경제는 움직이나?

출처:

- Goodwin, R. M. (1967). A growth cycle. In C. H. Feinstein (Ed.), Socialism, Capitalism and Economic Growth (pp. 54–58). Cambridge University Press.

## 킨의 민스키 모형

`keen_minsky` · 행태: 감쇠 진동 또는 부채 폭증

굿윈 모형에 기업 부채를 더했다. 산출 대비 순이윤이 높으면 기업이 이윤보다 많이 투자하고 그 차이를 빚으로 메운다. 출발점에 따라 경제는 좋은 균형으로 수렴하기도 하고, 부채 비율이 끝없이 오르면서 노동소득분배율과 고용률이 0으로 무너지기도 한다.

사고실험:

- `debt_crisis`: 출발 시점의 고용률을 75%에서 70%로 낮추면 경제는 같은 균형으로 돌아오나?
- `higher_rates`: 금리가 3%에서 5%로 오르면 부채 비율과 고용률은 어떻게 되나?

출처:

- Keen, S. (1995). Finance and economic breakdown: Modeling Minsky's 'financial instability hypothesis'. Journal of Post Keynesian Economics, 17(4), 607–635. https://doi.org/10.1080/01603477.1995.11490053
- Grasselli, M. R., & Costa Lima, B. (2012). An analysis of the Keen model for credit expansion, asset price bubbles and financial fragility. Mathematics and Financial Economics, 6(3), 191–210. https://doi.org/10.1007/s11579-012-0071-8
- Minsky, H. P. (1986). Stabilizing an Unstable Economy. Yale University Press.

## 고들리-라부아 SIM 모형

`godley_lavoie_sim` · 행태: 수렴(회계 항등식)

정부 지출과 조세, 가계의 화폐 보유만으로 이루어진 가장 단순한 저량-유량 일관(SFC) 모형이다. 정부 적자는 매기 가계 저축과 같고, 소득은 정부 지출 ÷ 세율로 수렴한다.

사고실험:

- `fiscal_expansion`: 10기부터 정부 지출을 20에서 25로 늘리면 소득과 정부 부채는 어디까지 늘어나나?
- `higher_taxes`: 세율을 20%에서 25%로 올리면 장기 소득과 소비는 얼마나 줄어드나?

출처:

- Godley, W., & Lavoie, M. (2007). Monetary Economics: An Integrated Approach to Credit, Money, Income, Production and Wealth. Palgrave Macmillan. Chapter 3.

## 재고 관리(맥주 게임의 한 단계)

`stock_management` · 행태: 진동(지연이 있는 목표 추구)

주문한 물건이 몇 주 뒤에 도착하는 재고 관리 문제다. 이미 주문해 둔 물량(공급선)을 덜 고려할수록 과잉 주문과 재고 진동이 커진다. 의사결정 게임으로 직접 주문해 볼 수 있다.

사고실험:

- `full_pipeline`: 공급선을 재고와 똑같이 고려하면(가중치 1) 재고 진동과 비용은 얼마나 줄어드나?
- `patient_manager`: 재고 차이를 2주가 아니라 6주에 걸쳐 천천히 메우면 비용이 줄어드나?

출처:

- Sterman, J. D. (1989). Modeling managerial behavior: Misperceptions of feedback in a dynamic decision making experiment. Management Science, 35(3), 321–339. https://doi.org/10.1287/mnsc.35.3.321
- Sterman, J. D. (1989). Misperceptions of feedback in dynamic decision making. Organizational Behavior and Human Decision Processes, 43(3), 301–335. https://doi.org/10.1016/0749-5978(89)90041-1

## 원자재 가격과 자본 순환

`commodity_cycle` · 행태: 감쇠 진동(자본 순환)

가격이 오르면 생산 설비를 늘리지만 설비는 몇 년 뒤에야 완공된다. 그사이 높은 가격을 보고 주문이 계속 쌓여 과잉 설비와 가격 하락이 뒤따른다. 건설 중인 설비(공급선)를 얼마나 고려하는지가 순환의 크기를 정한다.

사고실험:

- `ignore_pipeline`: 투자자들이 건설 중인 설비를 무시하면(공급선 가중치 0) 가격 순환은 얼마나 커지나?
- `longer_construction`: 설비 완공에 걸리는 기간이 3년에서 5년으로 늘면 순환은 어떻게 달라지나?

출처:

- Meadows, D. L. (1970). Dynamics of Commodity Production Cycles. Wright-Allen Press.
- Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill.
- Chancellor, E. (Ed.). (2015). Capital Returns: Investing Through the Capital Cycle. Palgrave Macmillan.

## 은퇴 자산과 수익률의 순서

`retirement_wealth` · 행태: 성장 후 소진

평균 수익률이 같아도 폭락과 반등이 은퇴 직후에 오면 자산이 일찍 바닥나고, 일하는 동안 오면 오히려 자산이 늘어난다. 인출이 시작된 뒤에는 싸게 판 자산이 반등에 참여하지 못하기 때문이다.

사고실험:

- `crash_after_retirement`: 같은 폭락과 반등이 45세 대신 61세에 오면 자산은 몇 살에 바닥나나?
- `spend_less`: 61세 폭락을 가정할 때 생활비를 연 7,000만 원에서 6,000만 원으로 줄이면 자산이 95세까지 버티나?

출처:

- Bengen, W. P. (1994). Determining withdrawal rates using historical data. Journal of Financial Planning, 7(4), 171–180.

## 시장의 재귀성(교육용 장난감 모형)

`market_reflexivity` · 행태: 감쇠 진동 또는 거품-붕괴 순환

가격 상승이 추세 추종 매수를 부르고 그 매수가 다시 가격을 올리는 강화 루프와, 가치와 가격의 괴리를 좁히는 균형 루프가 경쟁한다. 추세 추종의 힘이 임계값을 넘으면 뉴스 한 번에도 거품과 붕괴가 반복된다.

사고실험:

- `momentum_market`: 추세 추종 강도가 0.8에서 1.6으로 커지면 한 번의 호재 뉴스가 어떤 가격 경로를 만드나?
- `reflexive_boom`: 높은 가격이 실제 가치까지 끌어올리는 재귀성이 더해지면 거품의 크기와 길이는 어떻게 바뀌나?

출처:

- Soros, G. (1987). The Alchemy of Finance: Reading the Mind of the Market. Simon & Schuster.

## 두 지역 사이의 인구 이동

`regional_migration` · 행태: 목표 추구

해마다 각 지역 인구의 일부가 이동하고, 이동하는 사람은 매력도에 따라 지역을 고른다. 매력도는 지역이 붐빌수록 낮아진다. 인구는 지역마다 떠나는 사람과 들어오는 사람이 같아지는 곳에 자리 잡는다. 식 하나로 두 지역을 함께 쓰는 이름 있는 차원의 예다.

사고실험:

- `equal_amenity`: 두 지역의 생활 여건이 같으면 인구는 어디에 자리 잡나?
- `more_mobile`: 사람들이 두 배로 자주 이동하면 수도권의 비중이 더 커지나, 아니면 같은 곳에 더 빨리 이를 뿐인가?
- `build_in_the_provinces`: 비수도권의 수용력이 두 배가 되면 수도권의 비중은 얼마나 내려가나?

출처:

- Forrester, J. W. (1969). Urban Dynamics. MIT Press.
- Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill.

## 인구 모듈을 단 솔로 성장

`solow_population` · 행태: 목표 추구

라이브러리 모형 둘을 모듈로 엮었다. 솔로 모형이 상수로 두는 노동력 증가율을 인구 모형이 정해 주므로, 출생이나 수명이 달라지면 1인당 자본과 산출이 움직인다.

사고실험:

- `fewer_births`: 출생률이 연 3%에서 2%로 내려가 노동력이 더 늘지 않는다. 1인당 자본은 어디에 머물고 총산출은 어떻게 되나?
- `longer_life`: 평균 수명이 50년에서 80년으로 늘어난다. 1인당 산출은 줄어드는데 총산출은 왜 늘어나나?

출처:

- Solow, R. M. (1956). A contribution to the theory of economic growth. Quarterly Journal of Economics, 70(1), 65-94.
- Sterman, J. D. (2000). Business Dynamics: Systems Thinking and Modeling for a Complex World. Irwin/McGraw-Hill.
