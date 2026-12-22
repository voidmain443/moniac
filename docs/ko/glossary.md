# 용어집

moniac이 다루는 개념마다 영어 용어와 한국어 용어를 하나씩 정하고 두 언어로 정의했다.
메시지, 그래프, 문서, 실습 노트북은 모두 아래 용어를 쓴다. 노트북에서
`mn.glossary("저량")`을 실행하면 용어 하나를 두 언어로 볼 수 있고, `mn.glossary()`는 전체
목록을 표로 돌려준다.

절의 순서는 [실습 가이드](guides.md)와 마찬가지로 곽상만·유재국 교재의 장 순서를 따른다.
용어마다 처음 나오는 실습과 같은 뜻으로 쓰지 않는 말을 함께 적었다. 이 페이지는
`scripts/gen_glossary_docs.py`가 `src/moniac/glossary.yaml`에서 만든다.

## 시스템 다이내믹스와 모형 { #models }

교재 1~3장.

### 시스템 다이내믹스 { #system_dynamics }

영어: **system dynamics** · 처음 나오는 곳: [실습 1](guides.md)

시스템의 구조를 저량, 유량, 피드백 루프, 지연으로 나타내고, 그 구조로 시간에 따른 행태를 설명하는 분석 방법. 1950년대에 MIT의 제이 포레스터(Jay W. Forrester)가 개발했다.

쓰지 않는 말: 시스템 동역학, 시스템 역학 · 관련 용어: [구조](#structure), [피드백](#feedback), [저량](#stock), [유량](#flow), [시스템 사고](#systems_thinking)

### 시스템 사고 { #systems_thinking }

영어: **systems thinking**

문제를 한 방향의 인과 사슬 대신, 서로 영향을 주고받는 요소와 피드백 루프의 전체로 보는 사고방식. 주로 인과지도로 표현한다.

쓰지 않는 말: 시스템적 사고, 시스템 씽킹 · 관련 용어: [시스템 다이내믹스](#system_dynamics), [인과지도](#causal_loop_diagram), [정신 모형](#mental_model)

### 모형 { #model }

영어: **model** · 처음 나오는 곳: [실습 1](guides.md)

질문에 답하려고 시스템을 단순하게 나타낸 것. moniac의 모형은 변수와 식의 묶음이며, 파이썬 코드나 SD-Markdown 문서로 쓴다.

쓰지 않는 말: 모델 · 관련 용어: [모델링](#modelling), [정신 모형](#mental_model), [모형 경계](#model_boundary), [변수](#variable)

### 모델링 { #modelling }

영어: **modelling** · 처음 나오는 곳: [실습 1](guides.md)

모형을 만들고 시험하고 활용하는 작업 전체. 질문과 모형 경계를 정하고, 구조를 그리고, 식을 쓴 뒤, 행태를 자료와 이론에 비추어 확인한다.

관련 용어: [모형](#model), [모형 경계](#model_boundary), [검증](#validation)

### 정신 모형 { #mental_model }

영어: **mental model**

사람이 머릿속에 지니고 판단의 근거로 삼는 시스템에 대한 이해. 정신 모형을 식으로 옮기면 그 가정을 시뮬레이션으로 시험할 수 있다.

쓰지 않는 말: 멘탈 모델, 정신 모델 · 관련 용어: [모형](#model), [시스템 사고](#systems_thinking)

### 모형 경계 { #model_boundary }

영어: **model boundary**

모형이 설명하는 내생 변수와 밖에서 주어지는 외생 변수를 가르는 선. 저량-유량도에서는 경계를 넘는 유량의 끝에 구름을 그린다.

관련 용어: [내생 변수](#endogenous_variable), [외생 변수](#exogenous_variable), [구름](#cloud)

### 내생 변수 { #endogenous_variable }

영어: **endogenous variable**

저량, 유량, 보조변수처럼 모형 안의 식으로 값이 정해지는 변수. 시스템 다이내믹스는 행태의 원인을 외부 충격보다 모형 안의 피드백에서 찾는다.

관련 용어: [외생 변수](#exogenous_variable), [모형 경계](#model_boundary), [피드백](#feedback)

### 외생 변수 { #exogenous_variable }

영어: **exogenous variable**

상수, 자료 변수, 시간 함수처럼 모형 밖에서 값이 주어지는 변수. 모형 안에서 계산하지 않고 입력으로만 받는다.

관련 용어: [내생 변수](#endogenous_variable), [자료 변수](#data_variable), [모형 경계](#model_boundary)

### 시뮬레이션 { #simulation }

영어: **simulation** · 처음 나오는 곳: [실습 1](guides.md)

초기값과 식에서 출발해 모형의 행태를 시간 순서대로 한 단계씩 계산하는 일. moniac은 수치 적분으로 시뮬레이션한다.

쓰지 않는 말: 모의실험, 모의 실험 · 관련 용어: [실행](#run), [적분](#integration), [타임스텝](#time_step)

### 실행 { #run }

영어: **run** · 처음 나오는 곳: [실습 1](guides.md)

매개변수 값 한 묶음으로 모형을 시작 시각부터 종료 시각까지 시뮬레이션하는 일, 또는 그 결과. `m.run()`은 결과를 변수마다 열이 하나인 pandas DataFrame으로 돌려준다.

관련 용어: [시뮬레이션](#simulation), [시나리오](#scenario), [앙상블](#ensemble), [기본값 실행](#default_run)

### 변수 { #variable }

영어: **variable** · 처음 나오는 곳: [실습 1](guides.md)

모형에서 이름이 붙은 양. moniac의 변수는 저량, 유량, 보조변수, 상수, 표 함수, 자료 변수의 여섯 가지다.

관련 용어: [저량](#stock), [유량](#flow), [보조변수](#auxiliary), [상수](#constant), [표 함수](#lookup), [자료 변수](#data_variable)

### 구조 { #structure }

영어: **structure** · 처음 나오는 곳: [실습 1](guides.md)

시스템을 이루는 저량, 유량, 피드백 루프, 지연과 그 연결 방식. 시스템 다이내믹스는 구조로 행태를 설명한다.

관련 용어: [행태](#behaviour), [저량-유량도](#stock_and_flow_diagram), [인과지도](#causal_loop_diagram)

### 행태 { #behaviour }

영어: **behaviour** · 처음 나오는 곳: [실습 2](guides.md)

시스템의 변수가 시간에 따라 변하는 모습. 지수 성장, 목표 추구, S자 성장, 진동이 대표적인 행태 유형이다.

쓰지 않는 말: 거동 · 관련 용어: [행태 유형](#behaviour_mode), [구조](#structure), [기준 행태](#reference_mode), [동태](#dynamics)

### 동태 { #dynamics }

영어: **dynamics** · 처음 나오는 곳: [실습 2](guides.md)

시간에 따른 변화와 그 원인. 동태적 모형은 시스템이 결국 어디에 머무는지뿐 아니라 한 상태에서 다음 상태로 어떻게 옮겨 가는지를 다룬다.

쓰지 않는 말: 동역학 · 관련 용어: [행태](#behaviour), [정상 상태](#steady_state)

### 피드백 { #feedback }

영어: **feedback** · 처음 나오는 곳: [실습 1](guides.md)

변수의 변화가 인과 연결을 따라 한 바퀴 돌아 그 변수 자신에게 다시 영향을 미치는 현상. 성장, 목표 추구, 진동은 모두 피드백에서 생긴다.

쓰지 않는 말: 되먹임, 환류 · 관련 용어: [피드백 루프](#feedback_loop), [강화 루프](#reinforcing_loop), [균형 루프](#balancing_loop)

### 사고실험 { #thought_experiment }

영어: **thought experiment** · 처음 나오는 곳: [실습 1](guides.md)

가정을 바꾸면 결과가 어떻게 달라지는지 모형으로 확인하는 실험. 비교 시나리오를 기준 시나리오와 함께 실행해 결과를 비교하며, moniac 모형 파일은 사고실험을 머리말에 정의한다.

쓰지 않는 말: 사고 실험, 생각 실험 · 관련 용어: [시나리오](#scenario), [기준 시나리오](#baseline), [정책실험](#policy_experiment), [머리말](#front_matter)

### 시나리오 { #scenario }

영어: **scenario** · 처음 나오는 곳: [실습 1](guides.md)

한 번의 실행에 적용하는 가정의 묶음. 매개변수 값, 입력, 시간 설정으로 이루어지며, 시나리오끼리 비교하면 어떤 가정이 결과를 얼마나 바꾸는지 알 수 있다.

관련 용어: [기준 시나리오](#baseline), [사고실험](#thought_experiment), [실행](#run)

### 기준 시나리오 { #baseline }

영어: **baseline** · 처음 나오는 곳: [실습 1](guides.md)

다른 시나리오를 비교하는 기준이 되는 시나리오. 보통 기본값 실행과 같지만, 사고실험마다 따로 정할 수 있다.

쓰지 않는 말: 베이스라인, 기본 시나리오 · 관련 용어: [시나리오](#scenario), [기본값 실행](#default_run), [사고실험](#thought_experiment)

### 기본값 실행 { #default_run }

영어: **default run** · 처음 나오는 곳: [실습 1](guides.md)

모든 상수를 모형에 적힌 값으로 둔 실행. 슬라이더와 스튜디오에서는 현재 실행 뒤에 회색 선으로 그려진다.

관련 용어: [기준 시나리오](#baseline), [실행](#run), [상수](#constant)

### 정책실험 { #policy_experiment }

영어: **policy experiment** · 처음 나오는 곳: [실습 2](guides.md)

세율이나 주문 규칙 같은 정책을 바꿔 결과를 비교하는 사고실험. 실제 시스템에 적용하기 전에 정책의 효과와 부작용을 모형에서 시험한다.

쓰지 않는 말: 정책 실험 · 관련 용어: [사고실험](#thought_experiment), [의사결정 규칙](#decision_rule), [최적화](#optimisation), [정책 저항](#policy_resistance)

### 정책 저항 { #policy_resistance }

영어: **policy resistance**

정책에 피드백 루프가 반응하면서 정책의 효과가 상쇄되는 현상. 교통 체증을 줄이려고 도로를 넓혔는데 차량이 늘어 체증이 되돌아오는 경우가 대표적이다.

관련 용어: [피드백 루프](#feedback_loop), [정책실험](#policy_experiment), [단기 처방의 역효과](#fixes_that_fail)

### 불확실성 { #uncertainty }

영어: **uncertainty** · 처음 나오는 곳: [실습 3](guides.md)

매개변수, 입력, 구조 가정의 참값을 모르는 상태. 몬테카를로 실행과 민감도 분석으로 불확실성이 결과를 얼마나 바꾸는지 확인한다.

관련 용어: [몬테카를로 시뮬레이션](#monte_carlo), [민감도 분석](#sensitivity_analysis), [팬 차트](#fan_chart)

### 백캐스팅 { #backcasting }

영어: **backcasting** · 처음 나오는 곳: [실습 3](guides.md)

현재에서 출발해 미래를 전망하는 대신, 미래의 목표에서 출발해 그 목표에 이르는 정책을 거꾸로 찾는 방법. `mn.backcast`가 이런 정책 경로를 찾는다.

관련 용어: [최적화](#optimisation), [정책실험](#policy_experiment)

### 머리말 { #front_matter }

영어: **front matter** · 처음 나오는 곳: [실습 1](guides.md)

모형 파일 맨 위의 `---` 줄 사이에 쓰는 YAML 블록. 제목, 시간 설정, 이름표, 참고문헌, 사고실험을 담는다.

쓰지 않는 말: 프런트 매터, 프론트 매터 · 관련 용어: [모형](#model), [사고실험](#thought_experiment)

## 인과지도와 피드백 { #feedback }

교재 4장.

### 인과지도 { #causal_loop_diagram }

영어: **causal loop diagram** · 처음 나오는 곳: [실습 1](guides.md)

변수를 극성이 붙은 화살표로 이어 시스템의 피드백 루프를 나타낸 그림. moniac에서는 한 줄에 연결 하나씩 텍스트로 적고 `mn.cld`로 읽는다.

쓰지 않는 말: 인과 지도, 인과루프도, 인과 루프도, 인과 순환도, 인과관계도, 인과 루프 다이어그램 · 관련 용어: [인과 연결](#causal_link), [극성](#polarity), [피드백 루프](#feedback_loop), [저량-유량도](#stock_and_flow_diagram)

### 인과 연결 { #causal_link }

영어: **causal link**

인과지도에서 원인에서 결과로 향하는 화살표. 극성은 결과가 원인과 같은 방향으로 움직이는지, 반대 방향으로 움직이는지를 나타낸다.

쓰지 않는 말: 인과 링크 · 관련 용어: [극성](#polarity), [인과지도](#causal_loop_diagram), [정보 연결](#information_link)

### 극성 { #polarity }

영어: **polarity** · 처음 나오는 곳: [실습 1](guides.md)

연결이나 루프의 부호. 다른 조건이 같을 때 원인과 결과가 같은 방향으로 변하는 연결은 양, 반대 방향으로 변하는 연결은 음이며, 그림에는 +와 −로 표시한다.

관련 용어: [인과 연결](#causal_link), [루프 극성](#loop_polarity)

### 루프 극성 { #loop_polarity }

영어: **loop polarity**

피드백 루프가 변화를 키우는지 거스르는지를 나타내는 부호. 음(−)의 연결이 짝수 개면 강화 루프, 홀수 개면 균형 루프이며, 부호가 상태에 따라 바뀌면 `m.loops()`는 판별 불가로 표시한다.

관련 용어: [극성](#polarity), [강화 루프](#reinforcing_loop), [균형 루프](#balancing_loop)

### 피드백 루프 { #feedback_loop }

영어: **feedback loop** · 처음 나오는 곳: [실습 1](guides.md)

인과 연결을 따라가면 출발한 변수로 다시 돌아오는 닫힌 경로. 모든 피드백 루프는 강화 루프이거나 균형 루프다.

쓰지 않는 말: 피드백 고리, 되먹임 고리, 순환 고리 · 관련 용어: [피드백](#feedback), [강화 루프](#reinforcing_loop), [균형 루프](#balancing_loop), [루프 극성](#loop_polarity)

### 강화 루프 { #reinforcing_loop }

영어: **reinforcing loop** · 처음 나오는 곳: [실습 1](guides.md)

변화를 키우는 피드백 루프. 이 루프만 작동하면 변수는 지수적으로 늘거나 줄며, 그림에는 R로 표시한다.

쓰지 않는 말: 양의 피드백 루프, 양의 루프, 양성 루프, 자기강화 루프, 정의 피드백 · 관련 용어: [균형 루프](#balancing_loop), [지수 성장](#exponential_growth), [루프 극성](#loop_polarity)

### 균형 루프 { #balancing_loop }

영어: **balancing loop** · 처음 나오는 곳: [실습 1](guides.md)

변화를 거슬러 변수를 목표 쪽으로 움직이는 피드백 루프. 이 루프만 작동하면 목표 추구가, 지연이 함께 있으면 진동이 나타나며, 그림에는 B로 표시한다.

쓰지 않는 말: 음의 피드백 루프, 음의 루프, 음성 루프, 조절 루프, 안정화 루프, 부의 피드백 · 관련 용어: [강화 루프](#reinforcing_loop), [목표 추구](#goal_seeking), [진동](#oscillation), [루프 극성](#loop_polarity)

### 지배 루프 { #dominant_loop }

영어: **dominant loop** · 처음 나오는 곳: [실습 2](guides.md)

어느 시점에 모형의 행태를 결정하는 피드백 루프. 지배 루프가 바뀌면 S자 성장처럼 행태의 유형도 바뀐다.

쓰지 않는 말: 우세 루프, 주도 루프 · 관련 용어: [S자 성장](#s_shaped_growth), [비선형성](#nonlinearity), [행태 유형](#behaviour_mode)

### 시스템 원형 { #system_archetype }

영어: **system archetype**

여러 분야에서 비슷한 문제를 일으키는 피드백 루프의 전형적인 조합. 성장의 한계, 단기 처방의 역효과, 문제 전가, 공유지의 비극, 성공의 대물림이 대표적이다.

쓰지 않는 말: 시스템 아키타입 · 관련 용어: [성장의 한계](#limits_to_growth), [단기 처방의 역효과](#fixes_that_fail), [문제 전가](#shifting_the_burden), [공유지의 비극](#tragedy_of_the_commons), [성공의 대물림](#success_to_the_successful)

### 성장의 한계 { #limits_to_growth }

영어: **limits to growth**

강화 루프로 늘던 변수가 자원의 한계에 가까워지면서 균형 루프가 강해져 성장이 느려지는 시스템 원형. 그 결과 S자 성장이나 과잉 성장과 붕괴가 나타난다.

관련 용어: [시스템 원형](#system_archetype), [S자 성장](#s_shaped_growth), [과잉 성장과 붕괴](#overshoot_and_collapse), [수용 한계](#carrying_capacity)

### 단기 처방의 역효과 { #fixes_that_fail }

영어: **fixes that fail**

단기 처방으로 문제의 증상은 줄지만, 시간이 지나면 처방의 부작용 때문에 문제가 더 커지는 시스템 원형.

관련 용어: [시스템 원형](#system_archetype), [정책 저항](#policy_resistance), [문제 전가](#shifting_the_burden)

### 문제 전가 { #shifting_the_burden }

영어: **shifting the burden**

근본 해결책 대신 증상만 줄이는 해결책에 계속 기대면서 근본 해결책을 실행할 능력이 약해지는 시스템 원형.

관련 용어: [시스템 원형](#system_archetype), [단기 처방의 역효과](#fixes_that_fail)

### 공유지의 비극 { #tragedy_of_the_commons }

영어: **tragedy of the commons**

공유 자원의 이용자가 저마다 사용량을 늘려 이익을 얻다가, 전체 사용량이 자원의 재생 속도를 넘어 자원이 고갈되는 시스템 원형.

관련 용어: [시스템 원형](#system_archetype), [과잉 성장과 붕괴](#overshoot_and_collapse)

### 성공의 대물림 { #success_to_the_successful }

영어: **success to the successful**

두 활동이 한정된 자원을 두고 경쟁할 때, 처음에 앞선 쪽이 자원을 더 많이 배분받아 격차가 계속 벌어지는 시스템 원형.

관련 용어: [시스템 원형](#system_archetype), [강화 루프](#reinforcing_loop)

## 저량과 유량 { #stocks_flows }

교재 5장.

### 저량 { #stock }

영어: **stock** · 처음 나오는 곳: [실습 1](guides.md)

욕조의 물, 자본, 부채처럼 시간이 흐르면서 쌓이는 양. 유량으로만 바뀌며, 어느 시점의 값은 초기값에 그때까지의 순유량을 모두 더한 값이다.

쓰지 않는 말: 레벨, 스톡, 저장량, 누적량, 상태변수 · 관련 용어: [유량](#flow), [순유량](#net_flow), [초기값](#initial_value), [적분](#integration)

### 유량 { #flow }

영어: **flow** · 처음 나오는 곳: [실습 1](guides.md)

저량을 채우거나 비우는 흐름의 속도. 단위는 분당 리터나 연간 원처럼 '저량의 단위/시간 단위'다.

쓰지 않는 말: 플로우, 흐름량, 비율변수, 레이트 · 관련 용어: [저량](#stock), [유입량](#inflow), [유출량](#outflow), [순유량](#net_flow)

### 유입량 { #inflow }

영어: **inflow** · 처음 나오는 곳: [실습 1](guides.md)

저량에 더해지는 유량. 인구 모형의 출생, 자본 모형의 투자가 유입량이다.

관련 용어: [유출량](#outflow), [순유량](#net_flow), [유량](#flow)

### 유출량 { #outflow }

영어: **outflow** · 처음 나오는 곳: [실습 1](guides.md)

저량에서 빠져나가는 유량. 인구 모형의 사망, 자본 모형의 감가상각이 유출량이다.

관련 용어: [유입량](#inflow), [순유량](#net_flow), [유량](#flow)

### 순유량 { #net_flow }

영어: **net flow**

유입량의 합에서 유출량의 합을 뺀 값. 저량이 변하는 속도이며, 0이면 저량은 그대로다.

쓰지 않는 말: 순흐름 · 관련 용어: [유입량](#inflow), [유출량](#outflow), [정상 상태](#steady_state), [적분](#integration)

### 보조변수 { #auxiliary }

영어: **auxiliary**

'산출 = 생산성 × 자본'처럼 매 시점에 다른 변수의 값으로 다시 계산하는 변수. 저량과 달리 과거 값을 저장하지 않으며, 긴 식을 보조변수로 나누면 읽기 쉬워진다.

쓰지 않는 말: 보조 변수, 중간 변수 · 관련 용어: [저량](#stock), [상수](#constant), [식](#equation)

### 상수 { #constant }

영어: **constant** · 처음 나오는 곳: [실습 1](guides.md)

저축률이나 배수 시간처럼 한 번의 실행 동안 값이 바뀌지 않는 변수. 실행과 실행 사이에, 또는 슬라이더로 바꾸는 매개변수가 상수다.

관련 용어: [매개변수](#parameter), [보조변수](#auxiliary), [기본값 실행](#default_run)

### 매개변수 { #parameter }

영어: **parameter** · 처음 나오는 곳: [실습 3](guides.md)

성장률이나 조정 시간처럼 모형 안의 관계가 얼마나 강하고 빠른지를 정하는 수. moniac에서는 상수로 정의하며, 보정으로 자료에서 값을 추정한다.

쓰지 않는 말: 파라미터, 모수 · 관련 용어: [상수](#constant), [보정](#calibration), [민감도 분석](#sensitivity_analysis)

### 표 함수 { #lookup }

영어: **lookup**

(x, y) 점의 표로 정의하고 선형 보간으로 값을 읽는 비선형 관계. moniac에서는 `lookup`(`표`)으로 정의하고 `이름(x)`처럼 부른다.

쓰지 않는 말: 룩업, 테이블 함수, 그래프 함수, 표(lookup) · 관련 용어: [비선형성](#nonlinearity), [곱 결합](#multiplicative_form), [변수](#variable)

### 자료 변수 { #data_variable }

영어: **data variable**

관측된 GDP처럼 실행할 때 넘겨주는 시계열에서 값을 읽는 변수. 모형 안에서 계산하지 않는 외생 변수다.

쓰지 않는 말: 데이터 변수 · 관련 용어: [시계열](#time_series), [외생 변수](#exogenous_variable)

### 초기값 { #initial_value }

영어: **initial value**

실행을 시작하는 시각의 저량 값. 초기값과 유량이 정해지면 저량의 경로 전체가 정해진다.

쓰지 않는 말: 초기치, 시작값 · 관련 용어: [저량](#stock), [적분](#integration)

### 구름 { #cloud }

영어: **cloud**

유량이 모형 경계 밖에서 들어오거나 밖으로 나가는 곳에 그리는 기호. 모형이 그 안의 양을 추적하지 않는 원천이나 흡수처를 뜻한다.

관련 용어: [모형 경계](#model_boundary), [유량](#flow), [저량-유량도](#stock_and_flow_diagram)

### 저량-유량도 { #stock_and_flow_diagram }

영어: **stock-and-flow diagram** · 처음 나오는 곳: [실습 1](guides.md)

상자로 그린 저량, 밸브가 달린 파이프로 그린 유량, 보조변수, 정보 연결로 모형의 구조를 나타낸 그림. 인과지도와 달리 양이 어디에 쌓이는지 보여 주며, `m.diagram()`으로 그린다.

쓰지 않는 말: 저량유량도, 저량·유량도, 저량 유량도, 저량-유량 다이어그램, 스톡-플로우 다이어그램, 저량·유량 그림 · 관련 용어: [인과지도](#causal_loop_diagram), [저량](#stock), [유량](#flow), [정보 연결](#information_link), [구름](#cloud)

### 정보 연결 { #information_link }

영어: **information link**

저량-유량도에서 한 변수의 값을 다른 변수의 식으로 전달하는 화살표. 유량과 달리 물질을 옮기지 않는다.

쓰지 않는 말: 정보 링크 · 관련 용어: [인과 연결](#causal_link), [저량-유량도](#stock_and_flow_diagram), [유량](#flow)

### 식 { #equation }

영어: **equation** · 처음 나오는 곳: [실습 1](guides.md)

변수의 값을 정하는 계산 규칙. 파이썬에서는 변수를 조합한 연산식이고, 모형 파일에서는 `=` 뒤에 적는다.

관련 용어: [변수](#variable), [단위](#unit), [대수 루프](#algebraic_loop)

### 대수 루프 { #algebraic_loop }

영어: **algebraic loop**

저량을 거치지 않고 같은 시점에 변수끼리 서로를 참조하는 식의 순환. 차례로 계산할 수 없어서 moniac은 오류로 알리며, 순환 경로에 저량이나 평활, 지연을 넣으면 해결된다.

쓰지 않는 말: 대수적 루프 · 관련 용어: [연립방정식](#simultaneous_equations), [저량](#stock), [식](#equation)

### 연립방정식 { #simultaneous_equations }

영어: **simultaneous equations**

소득 결정식처럼 변수가 같은 시점에 서로에게 의존해 함께 풀어야 하는 방정식의 묶음. 이런 식이 들어간 모형에는 대수 루프가 생긴다.

쓰지 않는 말: 동시방정식 · 관련 용어: [대수 루프](#algebraic_loop), [승수](#multiplier)

## 적분 { #steady_units }

교재 6장.

### 적분 { #integration }

영어: **integration** · 처음 나오는 곳: [실습 1](guides.md)

유량을 시간에 따라 더해 저량의 변화를 구하는 계산. 저량은 순유량의 적분이며, Vensim 표기로는 `INTEG(순유량, 초기값)`이다.

관련 용어: [저량](#stock), [순유량](#net_flow), [적분 방법](#integration_method)

### 정상 상태 { #steady_state }

영어: **steady state** · 처음 나오는 곳: [실습 1](guides.md)

모든 저량에서 유입량과 유출량이 같아 저량이 변하지 않는 상태. 유량이 0일 필요는 없어서, 정상 상태의 욕조에도 물이 같은 속도로 들어오고 나간다.

쓰지 않는 말: 정상상태, 균제상태, 평형 상태 · 관련 용어: [균형점](#equilibrium), [순유량](#net_flow), [안정성](#stability), [황금률](#golden_rule)

### 균형점 { #equilibrium }

영어: **equilibrium** · 처음 나오는 곳: [실습 2](guides.md)

정상 상태일 때 각 저량의 값. `m.equilibrium()`은 식에서 균형점을 구하고 고유값으로 안정성을 판별한다.

쓰지 않는 말: 평형점 · 관련 용어: [정상 상태](#steady_state), [안정성](#stability), [고유값](#eigenvalue)

### 안정성 { #stability }

영어: **stability** · 처음 나오는 곳: [실습 1](guides.md)

균형점에서 조금 벗어난 시스템이 균형점으로 돌아오는지를 나타내는 성질. 돌아오면 안정, 더 멀어지면 불안정이라고 한다.

관련 용어: [균형점](#equilibrium), [고유값](#eigenvalue), [진동](#oscillation)

### 고유값 { #eigenvalue }

영어: **eigenvalue**

균형점 근처에서 모형의 식을 선형으로 근사해 구한 수. 모든 고유값의 실수부가 음수면 균형점이 안정하고, 허수부가 0이 아니면 진동이 나타난다.

관련 용어: [균형점](#equilibrium), [안정성](#stability)

### 단위 { #unit }

영어: **unit** · 처음 나오는 곳: [실습 1](guides.md)

명, 원/년, 1/년처럼 변수에 붙는 측정 기준. moniac은 모든 식에서 단위가 같은 양끼리만 더하고 비교하는지 검사한다.

관련 용어: [단위 검사](#unit_check), [무차원](#dimensionless), [유량](#flow)

### 무차원 { #dimensionless }

영어: **dimensionless**

비율이나 승수처럼 단위가 없음. `[1]`이나 `[무차원]`으로 표기하며, `EXP`와 `LN` 같은 함수에는 무차원 값만 넣을 수 있다.

쓰지 않는 말: 무단위 · 관련 용어: [단위](#unit), [곱 결합](#multiplicative_form)

### 단위 검사 { #unit_check }

영어: **unit check**

모든 식의 단위를 추론해 맞지 않는 곳을 찾는 검사. 유량의 단위가 '저량의 단위/시간 단위'와 다른 경우가 대표적이며, 단위가 모두 맞으면 `m.check()`가 빈 목록을 돌려준다.

쓰지 않는 말: 단위 점검, 차원 검사 · 관련 용어: [단위](#unit), [구조 검증](#structural_validation)

### 시간 상수 { #time_constant }

영어: **time constant** · 처음 나오는 곳: [실습 1](guides.md)

배수 시간, 조정 시간, 평균 지연 시간처럼 시스템의 한 부분이 반응하는 데 걸리는 특성 시간. 1차 시스템은 시간 상수 한 번 동안 목표와의 차이를 약 63% 줄인다.

쓰지 않는 말: 시정수 · 관련 용어: [조정 시간](#adjustment_time), [타임스텝](#time_step), [차수](#order), [목표 추구](#goal_seeking)

### 조정 시간 { #adjustment_time }

영어: **adjustment time**

목표와 현재 상태의 차이를 줄이는 데 걸리는 시간. '조정량 = (목표 − 저량) / 조정 시간'의 분모이며, 짧을수록 빠르게 반응하지만 지연이 있으면 진동하기 쉽다.

관련 용어: [시간 상수](#time_constant), [목표 추구](#goal_seeking), [재고 관리 구조](#stock_management)

### 차수 { #order }

영어: **order**

지연이나 시스템에 들어 있는 저량의 수. 1차 지연은 저량이 하나라서 곧바로 반응하고, 3차 지연은 저량이 셋이라서 S자 모양으로 반응한다.

관련 용어: [지연](#delay), [물질 지연](#material_delay), [시간 상수](#time_constant)

## 시간과 수치 적분 { #time }

교재 7장.

### 타임스텝 { #time_step }

영어: **time step** · 처음 나오는 곳: [실습 1](guides.md)

시뮬레이션이 한 번 계산할 때마다 앞으로 나아가는 시간 `dt`. 가장 짧은 시간 상수보다 충분히 작아야 하며, 보통 그 4분의 1 이하로 잡는다.

쓰지 않는 말: 시간 간격, 시간 단계, 타임 스텝, 시간 스텝 · 관련 용어: [적분 방법](#integration_method), [타임스텝 시험](#time_step_test), [시간 상수](#time_constant), [적분 오차](#integration_error)

### 적분 방법 { #integration_method }

영어: **integration method**

저량의 값을 한 타임스텝에서 다음 타임스텝으로 계산해 나가는 수치 계산 규칙. moniac은 오일러 방법(기본값), 룽게-쿠타 방법, SciPy의 적응형 적분기를 제공한다.

관련 용어: [오일러 방법](#euler_method), [룽게-쿠타 방법](#runge_kutta), [적응형 적분기](#adaptive_integrator), [적분](#integration)

### 오일러 방법 { #euler_method }

영어: **Euler's method** · 처음 나오는 곳: [실습 1](guides.md)

저량에 '순유량 × dt'를 더해 다음 값을 구하는 가장 단순한 적분 방법. 시스템 다이내믹스의 관례이며, `dt`가 충분히 작을 때 정확하다.

쓰지 않는 말: 오일러법, 오일러 방식 · 관련 용어: [적분 방법](#integration_method), [룽게-쿠타 방법](#runge_kutta), [타임스텝](#time_step)

### 룽게-쿠타 방법 { #runge_kutta }

영어: **Runge–Kutta method** · 처음 나오는 곳: [실습 1](guides.md)

한 타임스텝 안에서 유량을 여러 번 계산해 가중 평균하는 적분 방법. 같은 `dt`에서 오일러 방법보다 오차가 훨씬 작으며, moniac에는 `rk2`와 `rk4`가 있다.

쓰지 않는 말: 룽게쿠타, 룽게-쿠타법 · 관련 용어: [적분 방법](#integration_method), [오일러 방법](#euler_method)

### 적응형 적분기 { #adaptive_integrator }

영어: **adaptive integrator** · 처음 나오는 곳: [실습 2](guides.md)

변수가 빠르게 변하는 구간에서는 짧게, 느리게 변하는 구간에서는 길게 계산 간격을 바꾸는 적분 방법. moniac은 SciPy의 적분기(`rk45`, `radau` 등)를 이용한다.

관련 용어: [적분 방법](#integration_method), [룽게-쿠타 방법](#runge_kutta)

### 적분 오차 { #integration_error }

영어: **integration error** · 처음 나오는 곳: [실습 1](guides.md)

타임스텝이 유한해서 생기는, 시뮬레이션 경로와 식의 정확한 해 사이의 차이. `dt`가 너무 크면 실제 시스템에 없는 진동까지 나타난다.

쓰지 않는 말: 적분 오류, 수치 오류 · 관련 용어: [타임스텝](#time_step), [타임스텝 시험](#time_step_test), [오일러 방법](#euler_method)

### 타임스텝 시험 { #time_step_test }

영어: **time step test**

타임스텝을 절반으로 줄여 다시 실행하고 결과를 비교하는 시험. 결과가 눈에 띄게 달라지면 `dt`를 줄여야 하며, `mn.dt_test`로 실행한다.

쓰지 않는 말: 시간 간격 시험 · 관련 용어: [타임스텝](#time_step), [적분 오차](#integration_error), [검증](#validation)

### 시간 함수 { #time_function }

영어: **time function**

모형이 변화에 어떻게 반응하는지 시험할 때 입력으로 넣는, 시간에 따라 값이 정해진 내장 함수. `STEP`은 정한 시각에 새 수준으로 바뀌고, `PULSE`는 잠깐 1이 되며, `RAMP`는 일정한 기울기로 늘어난다.

관련 용어: [내장 함수](#built_in_function), [외생 변수](#exogenous_variable)

## 내장 함수와 지연 { #functions }

교재 8장.

### 내장 함수 { #built_in_function }

영어: **built-in function** · 처음 나오는 곳: [실습 2](guides.md)

`SMOOTH`, `DELAY3`, `STEP`, `XIDZ`처럼 moniac이 식에 쓰도록 제공하는 함수. 파이썬 이름은 `mn.functions`와 `mn.FUNCTION_GROUPS`에 있다.

쓰지 않는 말: 빌트인 함수 · 관련 용어: [상태 함수](#stateful_function), [시간 함수](#time_function), [매크로](#macro)

### 상태 함수 { #stateful_function }

영어: **stateful function**

평활, 지연, `TREND`, `NPV`처럼 내부에 저량을 두는 내장 함수. 현재 입력뿐 아니라 과거 입력에 따라 출력이 정해진다.

관련 용어: [내장 함수](#built_in_function), [지연](#delay), [지수 평활](#exponential_smoothing)

### 매크로 { #macro }

영어: **macro**

모형이 정의하는 함수로, 제 저량이 있으며 한 번 적어 여러 곳에서 호출한다. 호출마다 저량의 사본이 따로 생긴다. moniac에서는 `macro` 블록이나 `m.macro`로 쓴다. 이름과 포트가 있는 모형의 한 부분은 모듈(`mn.Module`)이다.

관련 용어: [내장 함수](#built_in_function), [첨자](#subscript)

### 지연 { #delay }

영어: **delay** · 처음 나오는 곳: [실습 1](guides.md)

배송이나 기대 형성처럼 출력이 입력보다 늦게 따라가는 과정. 균형 루프 안의 지연은 진동의 가장 흔한 원인이며, 인과지도에서는 연결 위에 `||`로 표시한다.

쓰지 않는 말: 딜레이 · 관련 용어: [물질 지연](#material_delay), [정보 지연](#information_delay), [파이프라인 지연](#pipeline_delay), [지연 시간](#delay_time), [진동](#oscillation)

### 물질 지연 { #material_delay }

영어: **material delay** · 처음 나오는 곳: [실습 2](guides.md)

배송 중인 물건이나 교육 중인 사람처럼 흐르는 양이 보존되는 지연. 모형 파일에서는 `DELAY1`, `DELAY3`, `DELAYN`, 파이썬에서는 `mn.delay`로 쓴다.

쓰지 않는 말: 물리적 지연, 재료 지연 · 관련 용어: [지연](#delay), [정보 지연](#information_delay), [차수](#order), [공급선](#supply_line)

### 정보 지연 { #information_delay }

영어: **information delay** · 처음 나오는 곳: [실습 2](guides.md)

판매량을 평균해 판단하는 것처럼 값을 인지하거나 보고하는 데 걸리는 지연. 보존되는 양이 없으며, 지수 평활(`SMOOTH`, `mn.smooth`)로 나타낸다.

관련 용어: [지연](#delay), [지수 평활](#exponential_smoothing), [물질 지연](#material_delay)

### 파이프라인 지연 { #pipeline_delay }

영어: **pipeline delay** · 처음 나오는 곳: [실습 2](guides.md)

컨베이어 벨트처럼 입력을 정확히 정해진 시간 뒤에 그대로 내보내는 지연. 모형 파일에서는 `DELAY_FIXED`, 파이썬에서는 `mn.delay_fixed`다.

쓰지 않는 말: 고정 지연 · 관련 용어: [지연](#delay), [물질 지연](#material_delay)

### 지수 평활 { #exponential_smoothing }

영어: **exponential smoothing**

최근 입력과의 차이를 시간 단위마다 일정 비율씩 줄여 가는 평균. 최근 값일수록 가중치가 크며, 1차 정보 지연인 `SMOOTH(x, τ)`가 이 계산을 한다.

쓰지 않는 말: 스무딩, 평활화 · 관련 용어: [정보 지연](#information_delay), [적응적 기대](#adaptive_expectations)

### 지연 시간 { #delay_time }

영어: **delay time** · 처음 나오는 곳: [실습 2](guides.md)

지연의 입력과 출력 사이에 걸리는 평균 시간. 지연 시간이 같으면 1차 지연과 3차 지연은 반응의 모양만 다르고 평균은 같다.

관련 용어: [지연](#delay), [차수](#order), [시간 상수](#time_constant)

### 적응적 기대 { #adaptive_expectations }

영어: **adaptive expectations**

예측과 실제의 차이를 기간마다 일정 비율씩 반영해 고쳐 가는 기대. 계산은 지수 평활과 같고, `TREND`와 `FORECAST`는 같은 방식으로 추세를 추정한다.

쓰지 않는 말: 적응 기대, 적응형 기대 · 관련 용어: [지수 평활](#exponential_smoothing), [정보 지연](#information_delay)

### 난수 { #random_number }

영어: **random number**

확률분포에서 뽑은 값. `RANDOM_UNIFORM`과 `RANDOM_NORMAL`은 타임스텝마다 새 값을 뽑으며, 시드를 정하면 같은 값이 되풀이된다.

관련 용어: [난수 시드](#random_seed), [몬테카를로 시뮬레이션](#monte_carlo)

### 난수 시드 { #random_seed }

영어: **random seed**

난수 생성기의 출발값. 시드가 같으면 같은 난수가 나오므로 난수를 쓴 실행을 똑같이 되풀이할 수 있다.

쓰지 않는 말: 씨앗값, 시드값 · 관련 용어: [난수](#random_number), [몬테카를로 시뮬레이션](#monte_carlo)

## 행태 유형과 기본 구조 { #patterns }

교재 9장.

### 행태 유형 { #behaviour_mode }

영어: **behaviour mode**

지수 성장, 목표 추구, S자 성장, 진동, 과잉 성장과 붕괴처럼 시간에 따른 행태의 전형적인 모양. 행태 유형마다 그 행태를 만드는 피드백 구조가 따로 있다.

쓰지 않는 말: 행동 패턴, 행태 모드 · 관련 용어: [행태](#behaviour), [기준 행태](#reference_mode), [지배 루프](#dominant_loop)

### 지수 성장 { #exponential_growth }

영어: **exponential growth** · 처음 나오는 곳: [실습 2](guides.md)

현재 크기에 비례해 늘어나는 성장. 같은 시간이 지날 때마다 두 배가 되며, 강화 루프가 지배할 때 나타난다.

쓰지 않는 말: 기하급수적 성장, 지수적 성장 · 관련 용어: [강화 루프](#reinforcing_loop), [배가 시간](#doubling_time), [지수 감소](#exponential_decay)

### 지수 감소 { #exponential_decay }

영어: **exponential decay**

현재 크기에 비례해 줄어드는 감소. 수도꼭지를 잠근 욕조의 물처럼 같은 시간이 지날 때마다 절반이 된다.

쓰지 않는 말: 지수 붕괴, 지수 감쇠, 지수적 감소 · 관련 용어: [지수 성장](#exponential_growth), [목표 추구](#goal_seeking), [균형 루프](#balancing_loop)

### 배가 시간 { #doubling_time }

영어: **doubling time**

지수 성장하는 양이 두 배가 되는 데 걸리는 시간. 70을 백분율 성장률로 나눈 값과 비슷하다.

쓰지 않는 말: 배증 시간 · 관련 용어: [지수 성장](#exponential_growth)

### 목표 추구 { #goal_seeking }

영어: **goal seeking** · 처음 나오는 곳: [실습 1](guides.md)

목표와의 차이가 줄수록 더 천천히 목표에 다가가는 행태. 지연이 길지 않은 균형 루프가 지배할 때 나타난다.

쓰지 않는 말: 목표 탐색, 목표 지향 · 관련 용어: [균형 루프](#balancing_loop), [조정 시간](#adjustment_time), [시간 상수](#time_constant)

### S자 성장 { #s_shaped_growth }

영어: **S-shaped growth** · 처음 나오는 곳: [실습 2](guides.md)

처음에는 지수적으로 늘다가 한계에 가까워지며 멈추는 성장. 지배 루프가 강화 루프에서 균형 루프로 바뀔 때 나타나며, 로지스틱 성장과 배스 확산이 그 예다.

쓰지 않는 말: S형 성장, S자형 성장, 시그모이드 성장 · 관련 용어: [지배 루프](#dominant_loop), [로지스틱 성장](#logistic_growth), [배스 확산 모형](#bass_diffusion), [성장의 한계](#limits_to_growth)

### 로지스틱 성장 { #logistic_growth }

영어: **logistic growth** · 처음 나오는 곳: [실습 3](guides.md)

저량이 수용 한계에 가까워질수록 순증가율이 직선으로 낮아지는 S자 성장. 식은 '순증가 = r × N × (1 − N/K)'다.

관련 용어: [S자 성장](#s_shaped_growth), [수용 한계](#carrying_capacity)

### 수용 한계 { #carrying_capacity }

영어: **carrying capacity** · 처음 나오는 곳: [실습 3](guides.md)

환경이 유지할 수 있는 인구나 저량의 최대 크기. 로지스틱 모형에서는 저량이 수용 한계에 이르면 성장이 멈춘다.

쓰지 않는 말: 환경 수용력, 수용 능력 · 관련 용어: [로지스틱 성장](#logistic_growth), [성장의 한계](#limits_to_growth)

### 진동 { #oscillation }

영어: **oscillation** · 처음 나오는 곳: [실습 2](guides.md)

목표나 균형점을 중심으로 오르내리는 행태. 균형 루프에 지연이 있어 조정이 목표를 지나칠 때 나타난다.

쓰지 않는 말: 파동, 오실레이션 · 관련 용어: [균형 루프](#balancing_loop), [지연](#delay), [경기 순환](#business_cycle), [고유값](#eigenvalue)

### 과잉 성장과 붕괴 { #overshoot_and_collapse }

영어: **overshoot and collapse**

한계를 넘어 성장한 뒤 급격히 줄어드는 행태. 인구가 자신이 의존하는 자원을 고갈시키는 경우처럼 한계 자체가 줄어들 때 나타난다.

쓰지 않는 말: 오버슈트와 붕괴 · 관련 용어: [성장의 한계](#limits_to_growth), [공유지의 비극](#tragedy_of_the_commons), [S자 성장](#s_shaped_growth)

### 배스 확산 모형 { #bass_diffusion }

영어: **Bass diffusion model**

신제품이 퍼지는 과정을 나타낸 모형. 광고를 보고 채택하는 혁신자와 앞선 채택자와의 접촉으로 채택하는 모방자 때문에 채택자 수가 S자 모양으로 늘어난다.

쓰지 않는 말: 바스 확산, 베이스 확산 · 관련 용어: [S자 성장](#s_shaped_growth), [강화 루프](#reinforcing_loop)

### 노화 사슬 { #aging_chain }

영어: **aging chain**

연령층이나 프로젝트 단계처럼 사람이나 물건이 차례로 거쳐 가는 저량의 연쇄. 각 저량의 유출량이 다음 저량의 유입량이 된다.

쓰지 않는 말: 연령 사슬, 에이징 체인 · 관련 용어: [저량](#stock), [물질 지연](#material_delay), [첨자](#subscript), [공동 흐름](#coflow)

### 공동 흐름 { #coflow }

영어: **co-flow**

저량 옆에 두는 두 번째 저량으로, 숙련도나 기계의 나이처럼 저량 구성원이 지닌 속성의 총량을 담는다. 저량에 들어오는 양은 자신의 속성을 더하고 나가는 양은 평균만큼 덜어 내므로, 평균은 총량을 저량으로 나눈 값이다.

쓰지 않는 말: 코플로, 동반 흐름, 병행 흐름 · 관련 용어: [저량](#stock), [유입량](#inflow), [유출량](#outflow), [노화 사슬](#aging_chain)

### 추세 외삽 { #trend_extrapolation }

영어: **trend extrapolation**

최근에 관찰한 성장률이 이어진다고 보고 만드는 예측. 사람은 추세를 늦게 인지하므로 성장이 일정할 때는 예측이 맞고 전환점에서는 빗나간다.

쓰지 않는 말: 추세 연장, 트렌드 외삽 · 관련 용어: [적응적 기대](#adaptive_expectations), [정보 지연](#information_delay), [지수 성장](#exponential_growth)

### 학습 곡선 { #learning_curve }

영어: **learning curve**

누적 생산량이 두 배가 될 때마다 단위 원가가 일정한 비율로 떨어지는 규칙성. 진보율이 80%이면 누적 생산량이 두 배가 될 때마다 원가가 이전의 80%가 된다.

쓰지 않는 말: 러닝 커브 · 관련 용어: [저량](#stock), [강화 루프](#reinforcing_loop), [시장 점유율](#market_share)

### 시장 점유율 { #market_share }

영어: **market share**

한 제품이 시장에서 차지하는 비율. 모형에서는 그 제품의 매력도를 모든 제품의 매력도 합으로 나눈 값을 따라가며, 고객이 한꺼번에 옮겨 가지 않으므로 지연이 있다.

쓰지 않는 말: 마켓 셰어 · 관련 용어: [학습 곡선](#learning_curve), [배스 확산 모형](#bass_diffusion), [강화 루프](#reinforcing_loop)

### 공급선 { #supply_line }

영어: **supply line** · 처음 나오는 곳: [실습 2](guides.md)

주문했지만 아직 받지 못한 물건의 저량. 의사결정자가 공급선을 소홀히 하면 과잉 주문을 하게 되며, 맥주 게임에서 나타나는 진동의 상당 부분이 이 때문이다.

쓰지 않는 말: 공급 라인 · 관련 용어: [재고 관리 구조](#stock_management), [맥주 게임](#beer_game), [물질 지연](#material_delay), [제한된 합리성](#bounded_rationality)

### 재고 관리 구조 { #stock_management }

영어: **stock management structure**

손실을 보충하고 목표와의 차이를 줄일 만큼 주문해 저량을 목표 근처로 유지하는 의사결정 구조. 공급선을 얼마나 고려하는지가 진동의 크기를 좌우하며, 맥주 게임의 핵심 구조다.

관련 용어: [공급선](#supply_line), [맥주 게임](#beer_game), [조정 시간](#adjustment_time), [의사결정 규칙](#decision_rule)

### 맥주 게임 { #beer_game }

영어: **beer game** · 처음 나오는 곳: [실습 2](guides.md)

MIT에서 개발한, 4단계 공급망을 역할극으로 운영하는 시뮬레이션 게임. 참가자는 지연을 두고 다음 단계에 주문하며, 주문량은 대개 진동하면서 상류로 갈수록 커진다.

쓰지 않는 말: 비어 게임 · 관련 용어: [공급선](#supply_line), [재고 관리 구조](#stock_management), [의사결정 게임](#decision_game), [제한된 합리성](#bounded_rationality)

## 변수 연결 { #connecting }

교재 10장.

### 곱 결합 { #multiplicative_form }

영어: **multiplicative form**

정상값에 무차원 효과 승수를 곱해 여러 요인의 영향을 결합하는 방식. 한 요인의 효과가 다른 요인의 효과 크기에 따라 달라진다.

관련 용어: [합 결합](#additive_form), [표 함수](#lookup), [무차원](#dimensionless)

### 합 결합 { #additive_form }

영어: **additive form**

여러 요인의 기여를 더해 변수의 값을 정하는 방식. 각 요인의 효과가 다른 요인과 관계없이 따로 작용한다.

관련 용어: [곱 결합](#multiplicative_form)

### 비선형성 { #nonlinearity }

영어: **nonlinearity**

포화나 문턱처럼 결과가 원인에 비례하지 않는 관계. 표 함수나 변수끼리의 곱이 들어가면 모형이 비선형이 되며, 그래서 시간이 지나면서 지배 루프가 바뀔 수 있다.

관련 용어: [표 함수](#lookup), [지배 루프](#dominant_loop), [곱 결합](#multiplicative_form)

### 첨자 { #subscript }

영어: **subscript**

지역이나 연령층 같은 차원으로 변수 하나를 배열로 만드는 색인. 식 하나로 모든 원소를 정의할 수 있다. moniac에서는 차원과 원소에 이름을 붙인다. `차원 지역: 서울, 부산`으로 차원을 만들고 `인구[서울]`로 원소 하나를 고른다.

쓰지 않는 말: 서브스크립트, 아래첨자 · 관련 용어: [노화 사슬](#aging_chain), [매크로](#macro)

### 계절 요인 { #seasonality }

영어: **seasonality**

겨울철 수요 증가처럼 한 해 안에서 되풀이되는 변동. `SIN` 함수로 만들거나 자료 시계열에서 읽어 모형에 넣는다.

관련 용어: [자료 변수](#data_variable), [시계열](#time_series)

## 실험, 보정, 최적화 { #experiments }

교재 11~12장.

### 보정 { #calibration }

영어: **calibration** · 처음 나오는 곳: [실습 3](guides.md)

모형의 결과가 관측 자료에 가장 가깝도록 매개변수 값을 추정하는 일. 보통 최소제곱법을 이용하며, `mn.calibrate`는 적합 통계도 함께 보고한다.

쓰지 않는 말: 캘리브레이션, 교정 · 관련 용어: [매개변수](#parameter), [적합도](#goodness_of_fit), [시계열](#time_series)

### 최적화 { #optimisation }

영어: **optimisation** · 처음 나오는 곳: [실습 2](guides.md)

총비용이나 최종 소비 같은 목표를 가장 작게 또는 가장 크게 하는 매개변수 값을 찾는 일. `mn.optimize`로 정책을 찾을 수 있다.

관련 용어: [정책실험](#policy_experiment), [백캐스팅](#backcasting), [보정](#calibration)

### 적합도 { #goodness_of_fit }

영어: **goodness of fit** · 처음 나오는 곳: [실습 3](guides.md)

시뮬레이션 값이 관측 자료와 얼마나 가까운지를 나타내는 정도. R², 평균 절대 백분율 오차, 타일 통계량 같은 지표로 측정한다.

관련 용어: [보정](#calibration), [평균 절대 백분율 오차](#mape), [타일 통계량](#theil_statistics), [행태 재현 시험](#behaviour_reproduction_test)

### 평균 절대 백분율 오차 { #mape }

영어: **mean absolute percentage error** · 처음 나오는 곳: [실습 3](guides.md)

관측값 대비 오차의 절댓값을 백분율로 나타내 평균한 값(MAPE). 0.4%라면 시뮬레이션 값이 관측값과 평균 0.4% 차이 난다.

관련 용어: [적합도](#goodness_of_fit), [타일 통계량](#theil_statistics)

### 타일 통계량 { #theil_statistics }

영어: **Theil statistics** · 처음 나오는 곳: [실습 3](guides.md)

평균제곱오차를 편향, 분산 차이, 공분산 차이의 세 비중으로 나눈 통계량. 세 비중은 UM, US, UC로 표기하며, 오차가 대부분 UC에 속하면 체계적인 오차가 거의 없다고 본다.

쓰지 않는 말: 테일 통계량 · 관련 용어: [적합도](#goodness_of_fit), [평균 절대 백분율 오차](#mape), [행태 재현 시험](#behaviour_reproduction_test)

### 민감도 분석 { #sensitivity_analysis }

영어: **sensitivity analysis** · 처음 나오는 곳: [실습 3](guides.md)

매개변수나 가정을 하나씩, 또는 여러 개를 한꺼번에 바꿨을 때 결과가 얼마나 달라지는지 분석하는 일. moniac에서는 `mn.sweep`, `mn.sample`, `mn.monte_carlo`로 분석한다.

쓰지 않는 말: 감도 분석, 감응도 분석, 민감성 분석 · 관련 용어: [불확실성](#uncertainty), [몬테카를로 시뮬레이션](#monte_carlo), [라틴 하이퍼큐브 표본추출](#latin_hypercube), [매개변수](#parameter)

### 몬테카를로 시뮬레이션 { #monte_carlo }

영어: **Monte Carlo simulation** · 처음 나오는 곳: [실습 3](guides.md)

확률분포에서 뽑은 매개변수로 모형을 여러 번 실행해 결과가 어느 범위에 퍼지는지 보는 방법. moniac은 모든 실행을 NumPy 앙상블 하나로 한꺼번에 계산한다.

쓰지 않는 말: 몬테 카를로, 몬테칼로 · 관련 용어: [앙상블](#ensemble), [불확실성](#uncertainty), [팬 차트](#fan_chart), [라틴 하이퍼큐브 표본추출](#latin_hypercube), [난수](#random_number)

### 라틴 하이퍼큐브 표본추출 { #latin_hypercube }

영어: **Latin hypercube sampling**

매개변수마다 범위를 같은 확률의 구간으로 나눠 구간마다 표본을 하나씩 뽑는 방법. 단순 무작위 추출보다 적은 실행으로 범위 전체를 고르게 살피며, `mn.sample`과 `mn.monte_carlo`의 기본값이다.

쓰지 않는 말: 라틴 하이퍼큐브 샘플링 · 관련 용어: [몬테카를로 시뮬레이션](#monte_carlo), [민감도 분석](#sensitivity_analysis)

### 앙상블 { #ensemble }

영어: **ensemble**

매개변수 묶음마다 하나씩, 한 모형을 여러 번 실행해 함께 계산한 결과. moniac의 `Ensemble`은 이를 시간 × 변수 × 실행 배열로 담는다.

관련 용어: [실행](#run), [몬테카를로 시뮬레이션](#monte_carlo), [팬 차트](#fan_chart)

### 팬 차트 { #fan_chart }

영어: **fan chart** · 처음 나오는 곳: [실습 3](guides.md)

앙상블의 중앙값 주위에 실행의 가운데 50%, 90% 구간을 색으로 칠한 그래프. 불확실성이 커질수록 구간의 폭이 넓어진다.

관련 용어: [앙상블](#ensemble), [몬테카를로 시뮬레이션](#monte_carlo), [불확실성](#uncertainty)

### 의사결정 규칙 { #decision_rule }

영어: **decision rule**

의사결정자가 주어진 정보로 유량이나 정책을 정하는 규칙. '수요에 재고 부족분의 일정 비율을 더해 주문한다'가 그 예이며, 시스템 다이내믹스에서는 정책을 의사결정 규칙으로 표현한다.

쓰지 않는 말: 결정 규칙 · 관련 용어: [정책실험](#policy_experiment), [의사결정 게임](#decision_game), [재고 관리 구조](#stock_management), [제한된 합리성](#bounded_rationality)

### 의사결정 게임 { #decision_game }

영어: **decision game** · 처음 나오는 곳: [실습 2](guides.md)

맥주 게임처럼 모형이 실행되는 동안 사람, 규칙, 언어 모형이 기간마다 결정을 내리는 시뮬레이션. `mn.DecisionGame`으로 어떤 모형이든 의사결정 게임으로 바꿀 수 있다.

쓰지 않는 말: 결정 게임 · 관련 용어: [맥주 게임](#beer_game), [의사결정 규칙](#decision_rule), [실험경제학](#experimental_economics), [언어 모형](#language_model)

### 제한된 합리성 { #bounded_rationality }

영어: **bounded rationality**

모든 정보를 고려해 최적화하는 대신 제한된 정보와 단순한 경험칙으로 의사결정하는 것. 맥주 게임 참가자가 공급선을 충분히 고려하지 않는 이유가 여기에 있다.

쓰지 않는 말: 한정 합리성, 제한적 합리성 · 관련 용어: [의사결정 규칙](#decision_rule), [공급선](#supply_line), [맥주 게임](#beer_game)

### 실험경제학 { #experimental_economics }

영어: **experimental economics** · 처음 나오는 곳: [실습 2](guides.md)

사람이 참여하는 통제된 실험으로 경제 행동을 연구하는 분야. 의사결정 게임으로 같은 모형에서 사람, 규칙, 언어 모형의 결정을 비교할 수 있다.

관련 용어: [의사결정 게임](#decision_game), [제한된 합리성](#bounded_rationality)

### 행위자 기반 모형 { #agent_based_model }

영어: **agent-based model**

저마다 상태와 규칙을 지닌 개별 행위자를 여럿 두고, 행위자 사이의 상호작용으로 전체 행태를 설명하는 모형. 시스템 다이내믹스는 개체 대신 집계된 저량을 다룬다.

쓰지 않는 말: 에이전트 기반 모형, 에이전트 기반 모델 · 관련 용어: [시스템 다이내믹스](#system_dynamics), [모형](#model)

### 언어 모형 { #language_model }

영어: **language model** · 처음 나오는 곳: [실습 2](guides.md)

Claude처럼 글을 생성하는 모형. 설명을 받아 모형 초안을 쓰거나 게임에서 결정을 내리며, `moniac.llm`은 언어 모형이 쓴 모형을 실행하고 검사한 뒤에 받아들인다.

쓰지 않는 말: 언어 모델 · 관련 용어: [의사결정 게임](#decision_game), [모형](#model)

## 자료와 검증 { #validation }

교재 13~14장.

### 시계열 { #time_series }

영어: **time series**

연도별 인구처럼 한 변수를 시간 순서대로 관측한 값. moniac은 자료 변수, 보정, 적합 통계에서 시계열을 pandas Series로 받는다.

관련 용어: [자료 변수](#data_variable), [보정](#calibration), [적합도](#goodness_of_fit)

### 기준 행태 { #reference_mode }

영어: **reference mode**

모델링을 시작하기 전에 자료나 서술로 정리해 두는, 모형이 설명해야 할 시간에 따른 행태.

쓰지 않는 말: 레퍼런스 모드, 참조 모드 · 관련 용어: [행태 유형](#behaviour_mode), [행태 재현 시험](#behaviour_reproduction_test), [검증](#validation)

### 검증 { #validation }

영어: **validation** · 처음 나오는 곳: [실습 3](guides.md)

구조와 행태를 시험해 모형이 목적에 맞게 쓸 만한지 확인하는 과정. 자료에 잘 맞는다는 것만으로는 검증이 끝나지 않는다.

쓰지 않는 말: 밸리데이션 · 관련 용어: [구조 검증](#structural_validation), [행태 재현 시험](#behaviour_reproduction_test), [극단 조건 시험](#extreme_conditions_test), [타임스텝 시험](#time_step_test)

### 구조 검증 { #structural_validation }

영어: **structural validation** · 처음 나오는 곳: [실습 3](guides.md)

모형의 구조가 실제 시스템에 대해 알려진 사실과 맞는지 확인하는 검증. 단위, 물질 보존, 인과 연결, 극단 조건에서의 행태를 시험한다.

관련 용어: [검증](#validation), [단위 검사](#unit_check), [극단 조건 시험](#extreme_conditions_test)

### 행태 재현 시험 { #behaviour_reproduction_test }

영어: **behaviour reproduction test**

모형이 기준 행태와 과거 자료를 재현하는지 R²나 타일 통계량 같은 적합 통계로 확인하는 시험.

관련 용어: [검증](#validation), [기준 행태](#reference_mode), [적합도](#goodness_of_fit), [타일 통계량](#theil_statistics)

### 극단 조건 시험 { #extreme_conditions_test }

영어: **extreme conditions test**

입력을 0이나 평소의 10배 같은 극단값으로 바꿔도 모형이 그럴듯하게 움직이는지 확인하는 시험. `mn.extreme_conditions`는 상수를 하나씩 두 극단값으로 바꿔 실행한다.

쓰지 않는 말: 극한 조건 시험 · 관련 용어: [구조 검증](#structural_validation), [검증](#validation)

## 경제학 { #economics }

### 자본 축적 { #capital_accumulation }

영어: **capital accumulation** · 처음 나오는 곳: [실습 1](guides.md)

투자에서 감가상각을 뺀 만큼 자본이 늘어나는 과정. 식으로 쓰면 dK/dt = 투자 − 감가상각이다.

관련 용어: [감가상각](#depreciation), [저축률](#saving_rate), [황금률](#golden_rule), [저량](#stock)

### 감가상각 { #depreciation }

영어: **depreciation** · 처음 나오는 곳: [실습 1](guides.md)

마모와 노후화로 자본이 줄어드는 것. 보통 해마다 자본의 일정 비율로 두며, 자본의 유출량이다.

관련 용어: [자본 축적](#capital_accumulation), [유출량](#outflow)

### 저축률 { #saving_rate }

영어: **saving rate** · 처음 나오는 곳: [실습 1](guides.md)

소득 가운데 저축하는 비율. 솔로 모형 같은 성장 모형에서는 저축이 모두 투자된다고 본다.

관련 용어: [자본 축적](#capital_accumulation), [황금률](#golden_rule)

### 수확 체감 { #diminishing_returns }

영어: **diminishing returns** · 처음 나오는 곳: [실습 1](guides.md)

투입을 한 단위 늘릴 때마다 늘어나는 산출이 점점 작아지는 성질. α < 1인 Y = A·K^α가 그 예이며, 이 때문에 자본을 늘려 얻는 성장은 점점 느려진다.

관련 용어: [자본 축적](#capital_accumulation), [황금률](#golden_rule), [비선형성](#nonlinearity)

### 황금률 { #golden_rule }

영어: **golden rule** · 처음 나오는 곳: [실습 2](guides.md)

정상 상태의 1인당 소비를 가장 크게 하는 저축률. 콥-더글러스 생산함수를 쓴 솔로 모형에서는 자본소득분배율 α와 같다(Phelps, 1961).

관련 용어: [저축률](#saving_rate), [자본소득분배율](#capital_share), [정상 상태](#steady_state)

### 자본소득분배율 { #capital_share }

영어: **capital share** · 처음 나오는 곳: [실습 2](guides.md)

국민소득에서 자본소득이 차지하는 비율. 콥-더글러스 생산함수에서는 α다.

쓰지 않는 말: 자본 몫, 자본 분배율 · 관련 용어: [노동소득분배율](#wage_share), [황금률](#golden_rule)

### 노동소득분배율 { #wage_share }

영어: **wage share**

국민소득에서 노동소득이 차지하는 비율. 굿윈 모형에서는 고용률과 함께 순환한다.

쓰지 않는 말: 임금 몫, 노동 몫, 노동분배율, 임금 분배율 · 관련 용어: [고용률](#employment_rate), [자본소득분배율](#capital_share), [필립스 곡선](#phillips_curve)

### 고용률 { #employment_rate }

영어: **employment rate** · 처음 나오는 곳: [실습 2](guides.md)

경제활동인구 가운데 취업자의 비율로, 1에서 실업률을 뺀 값. 통계청의 고용률은 15세 이상 인구를 기준으로 하므로 모형의 고용률과 다르다.

관련 용어: [노동소득분배율](#wage_share), [필립스 곡선](#phillips_curve), [경기 순환](#business_cycle)

### 필립스 곡선 { #phillips_curve }

영어: **Phillips curve**

실업률과 임금이나 물가의 상승률 사이의 관계. 굿윈 모형에서는 고용률이 높을수록 임금이 빠르게 오른다.

관련 용어: [고용률](#employment_rate), [노동소득분배율](#wage_share)

### 승수 { #multiplier }

영어: **multiplier** · 처음 나오는 곳: [실습 1](guides.md)

지출 변화가 불러온 소득 변화의 총량을 처음 지출 변화로 나눈 값. 지출이 다른 사람의 소득이 되므로 1보다 크며, 인과지도에서는 소비를 거치는 강화 루프다.

관련 용어: [강화 루프](#reinforcing_loop), [연립방정식](#simultaneous_equations), [경기 순환](#business_cycle)

### 경기 순환 { #business_cycle }

영어: **business cycle**

산출과 고용이 확장과 수축을 되풀이하는 현상. 시스템 다이내믹스는 재고, 투자, 신용의 지연으로 경기 순환을 내생적으로 설명한다.

관련 용어: [진동](#oscillation), [지연](#delay), [고용률](#employment_rate), [부채 비율](#debt_ratio)

### 부채 비율 { #debt_ratio }

영어: **debt ratio** · 처음 나오는 곳: [실습 2](guides.md)

부채를 산출이나 소득으로 나눈 비율. 킨-민스키 모형에서는 부채 비율이 끝없이 오르면 위기로 이어진다.

관련 용어: [경기 순환](#business_cycle), [저량](#stock), [부채 동학](#debt_dynamics)

### 부채 동학 { #debt_dynamics }

영어: **debt dynamics**

부채와 부채 비율이 시간에 따라 변하는 방식. 부채는 신규 차입과 기존 부채의 이자로 늘어나며, 소득 성장률이 금리보다 높을 때만 부채 비율이 일정한 값에 자리 잡는다.

쓰지 않는 말: 부채 역학, 부채 다이내믹스 · 관련 용어: [부채 비율](#debt_ratio), [지수 성장](#exponential_growth), [강화 루프](#reinforcing_loop)

### 저량-유량 일관 모형 { #sfc_model }

영어: **stock-flow consistent model**

모든 유량이 한 부문에서 나가 다른 부문으로 들어가고 모든 금융자산이 다른 부문의 부채여서 회계가 늘 맞는 거시경제 모형. 고들리와 라부아의 SIM 모형이 가장 단순한 예다.

쓰지 않는 말: 스톡-플로우 일관 모형, 저량유량 일관 모형 · 관련 용어: [저량](#stock), [유량](#flow), [연립방정식](#simultaneous_equations)
