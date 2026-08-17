# SECURITY-1TEAM-IDOR-Authorization-Web-Logic-Subagent

Claude Code 기반 5인 팀 웹 취약점 진단 harness. Claude Code(메인 세션)가
오케스트레이터 역할을 하고, 전문 영역별 subagent가 실제 진단을 수행한다.
공용 실행 계약은 `dast-harness/`(git submodule)가 정의한다.

## 팀원별 산출물과 위치

| 팀원 | 역할 | 위치 |
|---|---|---|
| 이동건 | 오케스트레이션 & 인프라 | `CLAUDE.md`, `.claude/settings.json`, `vulnapp/` |
| 이나윤 | Recon subagent | `.claude/agents/recon-agent.md`, `.claude/skills/recon-endpoint-mapping/` |
| 임희영 | Injection subagent | `.claude/agents/injection-agent.md`, `.claude/skills/injection-diagnostics/` |
| 박나현 | Access-control subagent | `.claude/agents/access-control-agent.md`, `.claude/skills/access-control-checklist/` |
| 박정근 | CVE & 평가 | `.mcp.json`, `.claude/hooks/`, `.claude/skills/cve-to-skill-pipeline/`, `eval/` |

## 구조

```
CLAUDE.md                      agent 라우팅 규칙, 종료 조건, 중복 방지, 안전 경계
.claude/
  settings.json                 권한 모드(allow/ask/deny) + SubagentStop hook 등록
  hooks/log_subagent_result.py  subagent 종료마다 logs/agent-results.csv에 자동 기록
  agents/
    recon-agent.md               공격 표면 인벤토리 (항상 먼저 실행)
    injection-agent.md           SQLi / Command Injection / SSTI
    access-control-agent.md      IDOR / BOLA / 권한상승 / 비즈니스 로직 우회
  skills/                        각 agent가 필요할 때만 로드하는 진단 절차
    recon-endpoint-mapping/
    injection-diagnostics/
    access-control-checklist/
    cve-to-skill-pipeline/       CVE/advisory → skill 체크 항목 변환 프로세스
.mcp.json                       GitHub MCP 서버 (advisory/patch diff 조회용)
vulnapp/                        팀원1 소유 로컬 취약 앱 (127.0.0.1:5000)
                                 /search /lookup /user /admin /upload /fetch
dast-harness/                   팀 공용 하네스 (submodule, pull-only) — 계약·채점 타겟
eval/baseline-vs-harness.md     Baseline(subagent 없음) vs Harness 비교 실험 설계
logs/agent-results.csv          hook이 자동 생성 (git에는 커밋 안 함)
```

## 두 개의 실행 계층

- **`dast-harness`**: 팀 공용 계약(`AgentFinding`/`Evidence`/`Probe`,
  `AgentHttpClient`, `safety.py`)을 강제하는 실제 실행 하네스. 여기 규칙이
  최종 기준이며, 이 저장소는 규칙을 복제하지 않고 참조한다.
- **`.claude/`**: 그 계약을 따르도록 조정된 Claude Code subagent 레이어.
  각 agent의 최종 목표는 자기 결과를 `dast-harness/dast_harness/agent_kit/`
  아래 해당 슬롯(`recon.py`는 이미 있음, `injection.py`/`idor.py`는 비어 있음)에
  들어갈 수 있는 형태로 만드는 것이다.

## 시작하는 법

```bash
git submodule update --init --recursive
cat dast-harness/AGENT_GUIDE.md              # 공용 계약 — 항상 우선
python3 vulnapp/app.py &                     # 127.0.0.1:5000 (팀원1 타겟)
python3 dast-harness/targets/vulnerable_app/app.py &   # 127.0.0.1:8080 (채점 타겟)
```

Claude Code에서 `/agents`로 세 subagent가 등록됐는지 확인하고, `/mcp`로
GitHub MCP 서버 연결 상태를 확인한다.

## 알아둘 것

- **이 세션은 `moovingGun/dast-harness`에 push 권한이 없다** (pull-only,
  확인됨). `idor.py`/`injection.py`를 실제로 upstream에 반영하려면 쓰기 권한
  있는 팀원 fork에서 PR을 보내야 한다.
- `.mcp.json`의 GitHub MCP 서버는 `GITHUB_TOKEN` 환경변수가 필요하고, 패키지
  가용성은 실행 환경에서 `/mcp`로 직접 확인해야 한다 (구성 시점엔 미검증).
- 예전에 있던 독립 연습 앱(`testapp/`)은 제거했다 — `dast-harness/targets/
  vulnerable_app`이 같은 패턴을 정답지(`ground_truth.json`)와 함께 이미
  제공하므로, `vulnapp/`은 그것과 겹치지 않는 추가 취약점 클래스(업로드,
  SSRF)와 오케스트레이션 흐름 검증에 집중한다.
