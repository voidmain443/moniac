# Claude로 모형 초안 만들기

`llm` 추가 기능(`pip install "moniac[llm]"`)과 인증이 필요하다. `ant auth login`으로 로그인하거나 `ANTHROPIC_API_KEY`를 설정한다.

항목 설명은 코드의 docstring이라 영어로 두었다.

::: moniac.llm.generate
    options:
      heading: "mn.llm.generate"
      toc_label: "mn.llm.generate"
      heading_level: 2

::: moniac.llm.GenerationResult
    options:
      heading: "GenerationResult"
      toc_label: "GenerationResult"
      heading_level: 2
      merge_init_into_class: false

::: moniac.llm.validate
    options:
      heading: "mn.llm.validate"
      toc_label: "mn.llm.validate"
      heading_level: 2

::: moniac.llm.system_prompt
    options:
      heading: "mn.llm.system_prompt"
      toc_label: "mn.llm.system_prompt"
      heading_level: 2

::: moniac.llm.retrieve
    options:
      heading: "mn.llm.retrieve"
      toc_label: "mn.llm.retrieve"
      heading_level: 2

::: moniac.llm.extract
    options:
      heading: "mn.llm.extract"
      toc_label: "mn.llm.extract"
      heading_level: 2

::: moniac.llm.LLMAgent
    options:
      heading: "mn.llm.LLMAgent"
      toc_label: "mn.llm.LLMAgent"
      heading_level: 2
