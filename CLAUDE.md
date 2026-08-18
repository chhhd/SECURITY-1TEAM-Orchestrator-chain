# CJ PROJECT — Security Subagent Harness

5인 팀이 만드는 Claude Code 기반 웹 취약점 진단 하네스. Claude Code 자체가
오케스트레이터(메인 세션) 역할을 하고, 전문 영역별 subagent가 실제 진단을 수행한다.
공용 실행 계약(`AgentFinding`/`Evidence`/`Probe`, `AgentHttpClient`, safety 경계)은
`dast-harness/`(git submodule, pull-only)가 정의하며 **여기 있는 규칙과 상충하면
`dast-harness/AGENT_GUIDE.md`·`dast-harness/CLAUDE.md`가 우선한다.**

## 폴더 맵

```
CLAUDE.md                 이 문서 — 라우팅/종료/중복방지 규칙
.claude/
  settings.json            권한 모드, hooks 설정
  agents/                  subagent 정의 (recon / injection / access-control)
  skills/                  각 agent의 진단 절차 (필요할 때만 로드됨)
  hooks/                   hook 스크립트 (subagent 결과 자동 로깅)
.mcp.json                  GitHub MCP 서버 연결 (CVE/advisory 조회용)
vulnapp/                   팀원1 소유 로컬 취약 앱 — 오케스트레이션 흐름 검증용
                          (/search, /user?id=, /upload, /admin, /fetch?url=)
dast-harness/              팀 공용 하네스 (submodule) — 계약·채점용 정답 타겟
eval/                      Baseline vs Harness 비교 실험 설계·결과
logs/                      hooks가 자동 기록하는 subagent 실행 로그 (agent-results.csv)
```

## Agent 라우팅 규칙

오케스트레이터(메인 세션)는 대상/작업 성격에 따라 아래 순서로 subagent를 호출한다.
**recon이 항상 먼저다** — 다른 agent는 recon이 만든 엔드포인트 인벤토리
(`RequestSeed`)를 입력으로 받는 게 기본 전제다. recon 없이 특정 엔드포인트 하나만
검사해달라는 요청이면 바로 해당 agent로 가도 된다.

| 신호 | 라우팅 | 정의 |
|---|---|---|
| 새 타겟, "뭐가 있는지 파악해줘", URL만 주어짐 | `recon-agent` | `.claude/agents/recon-agent.md` |
| `?q=`, `?search=` 등 값이 쿼리/바디로 들어가는 파라미터, SQL/커맨드/템플릿 주입 의심 | `injection-agent` | `.claude/agents/injection-agent.md` |
| `/id/<num>`, `?id=` 등 경로·객체 참조, `/admin` 류 role-gated 엔드포인트, 다단계 워크플로 | `access-control-agent` | `.claude/agents/access-control-agent.md` |
| 탐지된 라이브러리/프레임워크 버전에 대한 알려진 CVE 확인 | 담당 agent가 GitHub MCP 도구를 **직접** 호출 (전용 agent 없음) | `.mcp.json` |

같은 엔드포인트가 여러 클래스에 걸릴 수 있다(예: `/search?q=`가 injection이면서
동시에 인가 없이 열려 있을 수 있음) — 이 경우 각 agent에게 **자기 클래스만** 보게
하고, 오케스트레이터가 결과를 합친다. 한 agent가 스코프 밖 취약점을 "겸사겸사"
보고하지 않도록 각 agent 정의에 명시돼 있다.

## 종료 조건

다음 중 하나면 그 타겟에 대한 추가 subagent 호출을 멈춘다.

- recon이 이전 호출과 동일한 `request_seeds`를 반환함 (새로 발견한 표면 없음)
- 라우팅 표의 모든 카테고리에 대해 최소 1회씩 agent를 호출했고, 각 agent가
  `finish()`에서 `skipped=0`으로 보고함 (더 볼 게 없다고 스스로 판단)
- 사용자가 명시적으로 중단 요청
- 동일 대상에 대해 같은 agent를 3회 넘게 재호출하려는 시점 (아래 중복 방지 규칙 참고)

## 중복 방지 규칙

- 같은 (엔드포인트, 파라미터, identity) 조합을 이미 테스트했는지 `logs/agent-results.csv`
  (hooks가 자동 기록, §Hooks 참고)를 먼저 확인하고 재검사하지 않는다.
- recon을 반복 호출할 땐 이전 `request_seeds`와 diff해서 **새로 생긴 것만** 하위
  agent에 넘긴다. 전체 재검사를 기본값으로 하지 않는다.
- 정찰 결과를 전달할 때는 전체 원문이 아니라 §라우팅에 필요한 필드만 요약해서
  넘긴다 (토큰 최소화 — subagent는 독립 컨텍스트이므로 원본은 그 안에만 남는다).

## 하네스가 지금 주는 것 (submodule 갱신 2026-08)

`dast-harness` 서브모듈이 `483f03f` → `3b4aafa`로 갱신됐다. 그 사이에 **에이전트가
직접 짜야 했던 것 네 가지가 하네스로 들어왔다.** 아래를 손으로 다시 만들지 마라.

### 1. 신원은 `--auth` 시나리오가 준다

IDOR·권한 상승은 두 신원이 필요한데, 예전엔 에이전트가 로그인을 직접 짜야 했다.
이제 시나리오 파일을 주면 러너가 세션을 세우고, **살아있음이 확인된** 신원만
`client.actors`에 올라온다.

```bash
dast-harness scan http://127.0.0.1:8080 -s agent:recon,agent:idor \
    --auth dast-harness/targets/vulnerable_app/actors.json
```

```python
owner = self.client.actors[0]        # 세션이 확인된 신원만 여기 있다
if not self.client.actors:           # 비어 있으면 비로그인으로 대신하지 마라
    ...  # skipped + skip_reasons 로 넘긴다
```

**자격증명을 에이전트 코드에 박지 마라.** 대상마다 로그인 방식이 다르고(CSRF·Bearer·
SSO·MFA), 박아두면 연습 타겟에서만 돈다. 시나리오는 로그인 시퀀스 재생과 **이미 딴
세션 주입**(`cookies`/`headers`) 둘 다 지원하는데, 실전에서는 후자가 본체다.

`verify`는 필수다 — 세션이 죽은 걸 모르고 스캔하면 전체가 비로그인으로 돌면서
"취약점 없음"을 보고한다. 인증에 실패하면 그 에이전트는 **실행되지 않는다.**

### 2. 씨앗은 `self.seeds`로 들어온다

정찰의 `request_seeds`를 생성자로 받거나 손으로 만들 필요가 없다. 러너가 채워준다.

```python
class IdorAgent(Agent):
    wants_seeds = True               # 씨앗이 없으면 러너가 실행하지 않고 실패시킨다

    def run(self, base):
        targets = [s for s in self.seeds
                   if any(p.location == "path" for p in s.params)]
```

`wants_seeds`를 켜두면 씨앗 0건일 때 "0건 검사, 0건 발견 completed"라는 **깨끗해
보이는 거짓 결과**가 나오는 대신 실패로 선다. `-s`에 적은 순서대로 도므로 정찰을
앞에 같이 선택해야 한다.

### 3. 서브에이전트로 만들 수도 있다 (Python 안 짜고)

`idor.py`를 쓰는 대신 서브에이전트가 직접 판정해도 된다. 그때 타겟에 닿는 통로는
`dast-harness probe` 하나뿐이다.

```bash
echo '[{"url":".../api/orders/1001","actor":"alice","note":"기준선"},
       {"url":".../api/orders/1002","actor":"alice","note":"공격"},
       {"url":".../api/orders/1002","actor":"anon", "note":"대조"}]' \
  | dast-harness probe --target http://127.0.0.1:8080 --auth <actors.json>

dast-harness ingest findings.json      # 계약 게이트
```

`probe`는 매 요청 `safety.py`를 통과하므로 `curl`을 쥐여주는 것과 다르다 — 타겟
응답에 심어진 지시를 따라가려 해도 거부되고 `blocked`에 남는다. 배치로 받는 이유는
판정 단위가 어차피 기준선+공격+대조 묶음이기 때문이다.

`ingest`는 서브에이전트가 쓴 JSON을 `AgentFinding`으로 복원해 계약을 검사한다.
**거부 메시지가 곧 수정 지시다.** 자세한 건 `dast-harness/SUBAGENT_GUIDE.md`.

> 이 경로가 생겼다고 `idor.py`를 쓰는 길이 막힌 건 아니다. 둘 다 같은 안전 경계를
> 지나고 같은 계약을 내므로 한 리포트로 합쳐진다. `AGENT_GUIDE.md`(Python) /
> `SUBAGENT_GUIDE.md`(서브에이전트) 중 만드는 방식에 맞는 걸 본다.

### 4. 채점이 실제로 된다

예전엔 `validate.py`가 에이전트를 아예 거부했다. 이제 돌아간다.

```bash
python -m dast_harness.validate -s agent:recon --auth <actors.json>
python -m dast_harness.validate --ingest findings.json
```

네 부류로 나온다 — `detected` / `MISSED` / **`NOT ATTEMPTED`**(세션이 없어 시도조차
못 함) / **`FALSE POSITIVES`**(멀쩡하다고 문서화된 엔드포인트를 취약하다고 보고).
`FALSE POSITIVES`가 제일 나쁘다. `eval/baseline-vs-harness.md`가 "정답지에 없다 ≠
오탐"이라고 적어둔 구분이 이제 채점기에 들어가 있다.

현재 점수판(스캐너만):

```
detected 7/9 attempted (recall 78%)  —  1 not attempted
  [ ] user-enumeration-login    /login    MISSED
  [ ] sqli-error-based-search-q /search   MISSED
  [-] idor-order-object-access            NOT ATTEMPTED (needs actor 'alice')
```

**이 세 줄을 `[x]`로 바꾸는 게 이 저장소의 목표다.**

## 안전 경계 (오케스트레이션 레벨)

`dast-harness/dast_harness/safety.py`가 강제하는 것과 같은 원칙을 오케스트레이터
레벨에서도 지킨다.

- **loopback(`127.0.0.1`/`localhost`) 또는 명시적으로 허가된 대상만** 스캔한다.
  `vulnapp/`은 기본 포트 `5000`, `dast-harness` 타겟은 `8080` — 둘 다 loopback 전용.
- 파일 편집은 체크포인트로 되돌릴 수 있지만, **실제 공격 요청 같은 외부 부작용은
  되돌릴 수 없다.** 파괴적이거나 상태를 바꾸는 probe(파일 업로드, 쿠폰 반복 사용
  등)를 보내기 전에는 무엇을 왜 보내는지 먼저 알린다 — 각 agent 정의에도 명시.
- `.claude/settings.json`의 `permissions.allow`에 없는 명령(원격 push, 강제 삭제 등)은
  자동 승인하지 않는다.

## Hooks

`SubagentStop` 이벤트에서 `.claude/hooks/log_subagent_result.py`가 자동 실행되어
`logs/agent-results.csv`에 한 행씩 남긴다 (agent 이름, 모델, 결과 요약, 재시도 여부,
evidence 유무). 이 로그가 §중복 방지의 근거 자료이자, 팀원5가 설계하는 Baseline vs
Harness 비교의 원시 데이터다.

## 산출물 우선순위

이 문서는 "이론적 설계"가 아니라 실제 동작하는 `.claude/agents/`, `.claude/skills/`,
`.claude/settings.json`, `.mcp.json`, hooks 스크립트를 남기는 것을 목표로 한다.
새 진단 절차를 추가할 땐 CLAUDE.md에 절차 본문을 쓰지 말고 별도 skill로 분리한다
(세션 시작 시 항상 로드되는 이 문서의 크기를 최소로 유지하기 위함).
