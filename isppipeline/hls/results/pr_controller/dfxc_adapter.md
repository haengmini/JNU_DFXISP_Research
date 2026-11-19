# AMD DFX Controller 채택 + dfxc_trigger_adapter.v — 결정 기록

**결정(2026-08-06): 프로덕션 재구성 경로는 AMD DFX Controller IP(PG374)를
사용한다.** 직접 작성한 `pr_controller.v`는 처음에는 지연 시간 측정용
계측 장치로 남겨 두었다가, IP의 핸드셰이크 경계에 붙이는 보조(선택) 카운터인
`pr_latency_probe.v`가 측정 역할을 넘겨받으면서 **같은 날 늦게 보관 처리**했다
(`../archive/pr_controller/`, 아래 §6).

## 이유

| | 자체 `pr_controller.v` | AMD DFX Controller IP |
|---|---|---|
| 비트스트림 출처 | 고정 BRAM 1개 | DDR/flash에서 AXI master로 가져옴, RM별 주소 테이블 |
| 트리거 | 와이어 1개 | HW 트리거 포트 + SW 트리거, 트리거→RM 매핑 |
| RP 지원 | 고정 1개 | 다중 Virtual Socket(VSM) |
| shutdown/격리 | drain_ready 와이어 | shutdown 핸드셰이크 + DFX Decoupler 생태계 |
| 오류 처리 | 없음 | 상태 레지스터, 오류 관리 |

자체 FSM을 프로덕션 수준으로 키우려면 오른쪽 열의 기능을 전부 다시
구현해야 하는데, IP는 이를 검증된 상태로 제공한다. 측정 서술(trigger→done
구간 분해)은 보조 `pr_latency_probe.v`가 맡는다.

## 연결 구조

```
checker_hysteresis ──pr_trigger/pr_busy──▶ dfxc_trigger_adapter ──▶ AMD DFX Controller
      (unchanged)                               │                        │ m_axi → DDR (bitstreams)
                                                │                        │ ICAP → configuration engine
                          rm_ap_idle ──────────▶│ shutdown-ack shim      │ decouple → DFX Decoupler(s)
```

`dfxc_trigger_adapter.v`는 `checker_hysteresis`를 변경하지 않고 다음을 제공한다.
- **RM별 one-hot HW 트리거**(`vs_hw_triggers`: [0]=RM_NORMAL,
  [1]=RM_LOW_LIGHT). IP가 받아들일 때까지 유지하므로 request-until-ack 규칙이
  그대로 살아 있고, 스왑 중에 들어온 요청이 유실되지 않는다.
- IP의 관측 가능한 동작(`rm_shutdown_req | rm_decouple`)으로 합성한 **busy ack**
- **shutdown-ack shim**: `vs_rm_shutdown_ack = req & rm_ap_idle` — 자체
  컨트롤러의 `DRAIN_WAIT`가 구현했던 것과 같은 drain 조건이다.

## IP 생성 프로브(2026-08-06) — 포트 계약 확인됨

IP를 Vivado 2024.1에서 실제로 생성했다(`dfx_controller` v1.0, xczu7ev.
재현 스크립트: `scripts/dfx/gen_dfx_controller.tcl`). 설정은 NUM_HW_TRIGGERS=2,
TRIGGER0_TO_RM=RM_0, TRIGGER1_TO_RM=RM_1이다. 생성된 인스턴스화 템플릿(총 49개
포트)에서 확인한 내용은 다음과 같다.

| 생성된 포트 | 방향/폭 | 어댑터 쪽 |
|---|---|---|
| `vsm_VS_0_hw_triggers` | in [1:0] | `vs_hw_triggers` — **트리거당 와이어 1개, 트리거 i는 TRIGGERi_TO_RM을 로드** → one-hot 설계와 일치 |
| `vsm_VS_0_rm_shutdown_req` | out 1 | `vs_rm_shutdown_req` |
| `vsm_VS_0_rm_shutdown_ack` | in 1 | `vs_rm_shutdown_ack` (shim = req & ap_idle) |
| `vsm_VS_0_rm_decouple` | out 1 | `vs_rm_decouple` (→ DFX Decoupler도 구동) |
| `vsm_VS_0_rm_reset` | out 1 | 어댑터에는 없음 — RM reset 트리에 연결(Stage 6) |
| `vsm_VS_0_event_error`, `sw_shutdown_req`, `sw_startup_req` | out 1 | 관측 / SW 흐름 |
| `clk`, `reset` + `icap_clk`, `icap_reset` | in | **별도 ICAP 클럭 도메인 — IP가 CDC를 내장하고 있어(CDC_STAGES 파라미터) "ICAP 100 MHz CDC" 미결 항목이 해소됨: icap_clk에 100 MHz만 공급하면 된다** |
| `icap_o` [31:0] out / `icap_i` [31:0] in, `icap_csib`, `icap_rdwrb` | — | ICAPE3 기준으로 명명: IP `icap_o` → ICAPE3 `I`, IP `icap_i` ← ICAPE3 `O`; 그 외 `icap_avail`/`icap_prdone`/`icap_prerror` 입력 |
| `m_axi_mem_*` | AR/R만, 32-bit addr | 읽기 전용 비트스트림 fetch master(쓰기 채널 없음) |
| `s_axi_reg_*` | AXI4-Lite, 32-bit addr | SW 트리거/상태 레지스터 접근 |

**업데이트(2026-09-28):** Vivado 2024.1 batch 모드에서도 RM 수준 구성이
가능하다. 점진적 dotted-path API는 여전히 RM을 만들어 내지 못하지만, 완전하고
내부적으로 일관된 `CONFIG.ALL_PARAMS` 딕셔너리를 한 번에 할당하면 동작한다.
`hw/DFX/scripts/gen_dfx_controller.tcl`이 이제 두 RM을 `SHUTDOWN_REQUIRED=hw`,
`RESET_REQUIRED=high`, `RESET_DURATION=8`로 구성한다. `validate_ip`와
synthesis target 생성이 완료되었다. UltraScale+에서는 각 RM에 BS 항목이 정확히
1개여야 한다. 처음 시도한 2개 항목 구성은 synthesis target 생성 단계에서
실패했다. BS ADDRESS/SIZE 값은 아직 0인 자리표시자이며 실제로 배포된 DDR
위치가 아니다. 이 결과는 IP 생성만 검증한 것이며, 보드 static shell에 삽입,
Decoupler 배선, 타이밍 클로저, 보드에서의 안전한 RM 스왑은 **검증하지 않았다**.

`checker_to_dfxc_tb.v`는 여전히 **behavioral 계약 모델**(생성된 netlist가
아님)을 기준으로 검증한다. IP를 통합한 시뮬레이션은 Stage 6 단계로 남아 있지만,
TB와 어댑터가 가정하는 포트 이름/폭은 이제 생성된 것과 같다.

## Stage 6 통합 체크리스트(자체 컨트롤러 배선 계획을 대체)

1. DFX Controller IP를 생성/구성한다. `hw/DFX/scripts/gen_dfx_controller.tcl`이
   이제 batch 모드에서 shutdown/reset 설정을 포함해 두 RM을 모두 생성한다
   (위 업데이트 참고). 아직 필요한 일: 실제 DDR 비트스트림 ADDRESS/SIZE 값
   지정, IP를 static shell에 통합, 그리고 단독 IP가 아니라 생성된 설계 전체
   검증.
2. RP 경계에 DFX Decoupler IP를 추가하고, IP의 decouple 출력으로
   구동한다.
3. `hyst_flags`/`ap_vld`(재합성한 `dfxisp_accel`) →
   `checker_hysteresis` → 어댑터 → IP HW 트리거 순으로 배선한다. 활성 RM의
   `rm_ap_idle`은 어댑터로, `vsm_VS_0_rm_reset`은 RM reset 트리로 연결한다.
   ICAP 클럭: `icap_clk`에 100 MHz를 공급한다 — IP가 CDC를 내장하고 있으므로
   (프로브 결과) 외부 CDC 설계는 필요 없다.
4. 스왑 후 RM 재시작 정책(스왑 뒤 `ap_start`를 누가 발행할지: static
   logic 대 PS) — 아직 결정되지 않았다.
5. PS는 관찰만 담당한다(AXI4-Lite: `selected_mode`, IP 상태
   레지스터).
6. (보조, 선택 — 없어도 스왑 체인은 동작한다) 지연 시간 측정: IP에는
   **내장 지연 카운터가 없지만**(상태/오류 레지스터뿐) 핸드셰이크 신호가 모든
   구간의 경계를 정해 준다. `pr_latency_probe.v`(같은 디렉터리)가 drain
   (shutdown req→ack)과 end-to-end 스왑(trigger→decouple 해제)을 센다.
   `checker_to_dfxc_tb.v` 안에서 검증했다(프로브: 계약 모델에서 drain=4,
   swap=38 cycle). 보드에서는 ILA로 읽거나 상태 레지스터에 래치한다.
   따라서 자체 `pr_controller.v`는 **보관 처리**했다
   (`../archive/pr_controller/`) — 계측 장치로도 더 이상 필요하지 않다.
