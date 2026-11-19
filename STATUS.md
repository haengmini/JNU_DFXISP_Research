# DFXISP 진행 상태

| 항목 | 확인된 상태 |
|---|---|
| PC 실습 | ISP 골든, HLS C-sim, 실제 RAW 6장 검출 데모 |
| 8월 패브릭 설계 | 교육용 FPGA 저장소에서 Vitis HLS 2024.1로 두 RM IP 재생성, Vivado 2024.1에서 두 구성 타이밍 및 `pr_verify` 확인. [당시 로드맵](ROADMAP.md) |
| 10월 ZCU104 | RAW → checker → RM 전환 → ISP → DPU를 순차 실행하고 고정 ISP와 비교. [결과와 한계](docs/experiments/2026-10-v2-board/README.md) |
| 11월 후속 실험 | 로컬 11월 4일 실행 기록에 600프레임 처리, 93회 전환, 600프레임 ISP 출력 해시 검증이 기록됨. 10월 검출기 비교와 별도 실험 |
| 11월 19일 YOLOv8n 재실행 | ZCU104에서 10월 자동 전환 실험 재현 완료. 600프레임 ISP 해시 전부 일치, RM 전환 93회, 기준 모델·3개 시드의 검출 레코드 2,400개가 10월 보관본과 일치. 로컬 결과는 `~/Desktop/DFXISP-2026-10-yolo-replay/verification/board-run.0UUDZV/` |
| 재현 점검 | 원본 RAW에서 변환한 RAW12 200장과 라벨이 보관본과 바이트 일치. 결과표 CSV 재생성, 보드 파일 체크섬 및 호스트 모의 테스트 62개 통과. [재현 안내](docs/experiments/2026-10-v2-board/REPRODUCE.md) |

실시간 영상 입력에서의 처리량과 프레임 유실은 별도 검증 항목입니다.
