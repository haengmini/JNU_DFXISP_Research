# mAP, precision, recall 교차 검출기 ISP 재시뮬레이션 (2026-08-06)

## 범위와 방법

이 CPU 전용 실행은 `blc_offset=2` 조건에서 arm당 100장의 이미지를 평가했다. 주광은 `normal`, `default_isp`, `default_isp_noawb`, 야간은 `normal`, `lowlight`, `lowlight_isp`, 그리고 이미 지원되던 `lowlight_isp_subsample`이다. 각 arm은 YOLOv8n과 SSDLite MobileNetV3 Large로 평가했으며, arm-검출기 조합 14개와 이미지 추론 1,400회에 해당한다. 요청된 최소 arm 중 건너뛴 것은 없다. 지원 대상인 `lowlight_isp_nodenoise` 변형은 제공된 renderer에 없어서, 대신 비용이 낮은 기존 subsample 변형을 사용했다.

mAP@[.5:.95]와 mAP@50은 각각 `COCOeval.stats[0]`, `stats[1]`과 정확히 같다. Precision/recall은 서로 독립적인 스칼라 동작점(operating-point) 지표이다. 각 이미지 안에서 예측을 confidence 순으로 정렬하고, IoU >= 0.50인 같은 카테고리의 미매칭 ground truth에 greedy하게 매칭한다. TP/FP/FN은 전체 데이터셋에 대해 합산한다. 이 값은 COCOeval PR 곡선 요약이 아니다.

변경하지 않은 표준 추론 임계값은 YOLOv8n `0.25`(Ultralytics predict 기본값)와 SSDLite `0.001`(인스턴스화된 torchvision 모델의 `score_thresh`)이다. 검출기 간 스칼라 precision/recall을 비교할 때는 이 임계값 차이를 반드시 고려해야 한다.

## 주광 - pascal_split_100

| Arm | 검출기 | mAP@[.5:.95] | mAP@50 | Precision | Recall |
|---|---|---:|---:|---:|---:|
| normal | YOLOv8n | 0.392081 | 0.872496 | 0.600000 | 0.900000 |
| default_isp | YOLOv8n | 0.408189 | 0.902768 | 0.594828 | 0.920000 |
| default_isp_noawb | YOLOv8n | 0.391505 | 0.874920 | 0.604444 | 0.906667 |
| normal | SSDLite-MobileNetV3-Large | 0.364973 | 0.839081 | 0.004833 | 0.966667 |
| default_isp | SSDLite-MobileNetV3-Large | 0.382538 | 0.853223 | 0.004900 | 0.980000 |
| default_isp_noawb | SSDLite-MobileNetV3-Large | 0.364488 | 0.837874 | 0.004833 | 0.966667 |

## 야간 - split_nod

| Arm | 검출기 | mAP@[.5:.95] | mAP@50 | Precision | Recall |
|---|---|---:|---:|---:|---:|
| normal | YOLOv8n | 0.125958 | 0.223127 | 0.727273 | 0.282004 |
| lowlight | YOLOv8n | 0.141024 | 0.253394 | 0.729614 | 0.315399 |
| lowlight_isp | YOLOv8n | 0.144668 | 0.262821 | 0.739669 | 0.332096 |
| lowlight_isp_subsample | YOLOv8n | 0.138063 | 0.245539 | 0.708155 | 0.306122 |
| normal | SSDLite-MobileNetV3-Large | 0.101024 | 0.197298 | 0.006867 | 0.382189 |
| lowlight | SSDLite-MobileNetV3-Large | 0.115180 | 0.230700 | 0.007233 | 0.402597 |
| lowlight_isp | SSDLite-MobileNetV3-Large | 0.124960 | 0.242748 | 0.007533 | 0.419295 |
| lowlight_isp_subsample | SSDLite-MobileNetV3-Large | 0.116312 | 0.224827 | 0.006967 | 0.387755 |

## v2 대 v1 결과

- 조건을 맞춘 주요 비교 결과는 두 검출기에서 일치한다. 주광 `default_isp`는 두 검출기 모두에서 v1 `normal`보다 두 mAP 지표와 recall이 높다. YOLOv8n: mAP@[.5:.95] +0.016107, mAP@50 +0.030271, Precision -0.005172, Recall +0.020000; SSDLite-MobileNetV3-Large: mAP@[.5:.95] +0.017565, mAP@50 +0.014142, Precision +0.000067, Recall +0.013333.
- 야간 `lowlight_isp`는 두 검출기 모두에서 v1 `lowlight`보다 두 mAP 지표, precision, recall이 모두 높다. YOLOv8n: mAP@[.5:.95] +0.003645, mAP@50 +0.009427, Precision +0.010056, Recall +0.016698; SSDLite-MobileNetV3-Large: mAP@[.5:.95] +0.009780, mAP@50 +0.012048, Precision +0.000300, Recall +0.016698.
- 이전의 YOLO 단독 주광 결론은 상승과 하락이 섞여 있었다. 그러나 필수 기본 추론 동작점과 여기서 사용한 직접 COCOeval 기준에서는 주요 `default_isp` arm에 대해 더 이상 혼재 결과가 아니다. 두 검출기 모두 mAP 증감이 양수이다. 다만 `default_isp_noawb`는 이 결과를 공유하지 않는다. YOLOv8n: mAP@[.5:.95] -0.000576, mAP@50 +0.002424, Precision +0.004444, Recall +0.006667; SSDLite-MobileNetV3-Large: mAP@[.5:.95] -0.000485, mAP@50 -0.001207, Precision +0.000000, Recall +0.000000. 따라서 주광 결론은 여전히 v2 arm 구성, 특히 AWB에 좌우된다.
- 야간 subsample ablation은 개선이 아니다. YOLOv8n: mAP@[.5:.95] -0.002961, mAP@50 -0.007855, Precision -0.021459, Recall -0.009276; SSDLite-MobileNetV3-Large: mAP@[.5:.95] +0.001132, mAP@50 -0.005874, Precision -0.000267, Recall -0.014842. 두 검출기 모두 이 변형보다 배포된 `lowlight_isp`를 선호한다.

## precision/recall이 추가로 보여주는 것

YOLO에서 v2의 가장 뚜렷한 이득은 recall이다. 주광에서는 precision이 0.600000에서 0.594828로 소폭 떨어지는 대신 recall이 0.900000에서 0.920000으로 오르고, 야간에서는 recall이 0.315399에서 0.332096으로, precision이 0.729614에서 0.739669로 오른다. 따라서 주광 mAP 향상이 동작점 전반의 향상을 뜻하지는 않는다. 약간의 precision을 recall과 맞바꾼 결과이다.

SSDLite는 mAP에는 드러나지 않는 훨씬 강한 임계값 효과를 보인다. 표준 점수 임계값 `0.001`에서는 이미지당 예측을 300개 반환하므로, 주광 recall은 0.966667-0.980000이지만 precision은 0.004833-0.004900에 그친다. 야간 precision도 0.006867-0.007533에 불과하다. 이 값들은 의무 조건인 튜닝하지 않은 기본 동작점에서는 올바른 값이지만, 임계값과 무관한 검출기 품질로 해석해서는 안 된다.

## 실행 시간과 실행 메모

산출물을 만든 render 캐시는 측정된 명령으로 생성했으며, 이 명령은 원래의 bulk-list YOLO 추론이 최대 RSS 13.35 GiB에서 강제 종료되기 전까지 3:02:32 동안 실행되었다. 렌더링 자체는 그 실패 이전에 완전히 끝나 있었다. 메모리를 안전하게 고친 채점 패스는 검증된 700장 render 캐시를 재사용했으며 wall-clock 6:40.68이 걸렸다(`/usr/bin/time`; 스크립트 채점 구간 377.17 s, 최대 RSS 1.90 GiB). 실패한 bulk 추론을 포함한 두 명령의 총 측정 시간은 3:09:12.68이다. 짧은 예비 render 시도 두 번은 worker/프로세스 메모리 동작을 진단한 뒤 최종 렌더링 전에 중단했으며, 지표 집계에는 포함되지 않는다.

지표에 기여한 것은 최종 보정 패스뿐이며, 정확히 arm-검출기 조합 14개, 각 100장, 이미지 추론 1,400회이다. 실패한 패스는 지표 CSV 행을 만들지 않았다.

## 산출물

- `map_precision_recall_dual_detector_2026-08-06.csv` - 통합 수치 원본(source of truth)
- 검출기/주야 조건별 지표 차트 4개
- `v2_v1_cross_detector_contrast_2026-08-06.png` - 부호가 있는 v2-v1 차이
- `map_precision_recall_dual_detector_2026-08-06.run.json` - TP/FP/FN 및 시간 감사 세부 정보
