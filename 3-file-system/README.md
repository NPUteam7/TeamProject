# 파트별 기획서 (3-File)

[프로젝트 소개로 돌아가기](../README.md)

네 명이 동시에 만들면서 서로 어긋나지 않도록, 파트마다 같은 이름의 문서 세 개를 썼다.

| 파트 | 요구사항 (무엇을) | 개발 계획 (어떻게) | 진행 상황과 규칙 |
|---|---|---|---|
| A. 문서 인식, 음성 인식, 버튼 | [create-prd](A/create-prd.md) | [generate-tasks](A/generate-tasks.md) | [process-task-list](A/process-task-list.md) |
| B. 공식 자료 검색 (RAG) | [create-prd](B/create-prd.md) | [generate-tasks](B/generate-tasks.md) | [process-task-list](B/process-task-list.md) |
| C. 백엔드, 요약과 답변 | [create-prd](C/create-prd.md) | [generate-tasks](C/generate-tasks.md) | [process-task-list](C/process-task-list.md) |
| D. 화면, 음성 안내 | [create-prd](D/create-prd.md) | [generate-tasks](D/generate-tasks.md) | [process-task-list](D/process-task-list.md) |

## 읽을 때 알아 둘 것

이 문서들은 **각 파트를 만들던 때의 기록**이다. 네 파트를 합치면서 달라진 것은 아래와 같고, 최종 설계는 [해결 방안 설계](../docs/4-design.md)에 있다.

| 문서에 적힌 것 | 최종 | 이유 |
|---|---|---|
| C: 안내문으로 충분하면 공식 자료를 찾지 않음 | 질문마다 항상 찾음 | [바뀐 규정을 놓칠 수 있다](../docs/journey/04-rag-and-storage.md#4-3-안내문에-답이-있으면-검색하지-않아도-될까) |
| C: 면허 종류를 선택 | 묻지 않음 | [68개 중 58개가 공통이다](../docs/journey/01-documents-first.md#1-4-면허-종류를-물어볼까-묻지-말까) |
| C: PostgreSQL에 공식 문서 저장 | 서비스 흐름에서 뺌 | [답변에 쓰이지 않았다](../docs/journey/04-rag-and-storage.md#4-6-만들어-둔-postgresql을-뺐다) |
| D: 아두이노 버튼 | 키보드 위의 큰 버튼 | [발표 하루 전까지 회로가 없었다](../docs/journey/06-camera.md#6-6-아두이노-버튼에서-키보드-위의-큰-버튼으로) |
| D: 분석이 60초 안에 끝나지 않으면 오류 | 240초 | [운전면허는 약 90초가 걸린다](../docs/journey/07-speed.md#7-1-문서를-읽고-있어요에서-넘어가지-않는다) |
| D: 답변의 출처를 보여 줄 방법 미정 | 답변 아래에 표시 | [출처를 표시하는 방법](../docs/6-rag-quality.md#2-출처를-표시하는-방법) |
