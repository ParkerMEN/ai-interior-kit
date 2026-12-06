---
type: "concept-study"
title: "UPS load and runtime screening for Lenovo LOQ and TP-Link Archer AX55"
status: "ups-not-selected-load-scenarios-and-candidates-screened"
created: "2026-12-06"
updated: "2026-12-06"
category: ["workspace", "ups", "power", "runtime", "service-shelf"]
confidence: "medium"
---

# GOSTINKA_20_2 — предварительный расчёт UPS для ПК и роутера

**Идентификатор:** VARIANT-C-UPS-LOAD-AND-RUNTIME-SCREENING-01  
**Статус:** LOAD_SCENARIOS_AND_PRODUCTS_SCREENED; UPS НЕ ВЫБРАН  
**Изменение apartment.yaml:** нет  
**Изменение CSV-реестров:** нет

## 1. Итог

Владелец требует обеспечить UPS для Lenovo LOQ Tower 26L 91DF0095MW и TP-Link Archer AX55 с целевым временем от 15 минут до примерно 2 часов. Монитор автоматически в защищённую нагрузку не включается: этот вопрос не решён.

UPS пока нельзя выбрать обоснованно. Фактическое потребление ПК не задано; точный вариант PSU установленного SKU не найден; фактическое AC-потребление роутера также неизвестно. Для рассмотренных кандидатов не подтверждены одновременно 15 минут на верхнем нагрузочном сценарии и 2 часа.

## 2. Исходная нагрузка

### Lenovo LOQ Tower 26L 91DF0095MW

Матрица проекта фиксирует AMD Ryzen 7 8745HX, NVIDIA GeForce RTX 5060 Ti 8 GB, размеры 205 x 404.5 x 437.1 mm и массу около 10.5 kg.

Lenovo PSREF для семейства LOQ Tower 26ADR10 указывает варианты блоков питания:
- 500 W, fixed, 88%;
- 850 W, fixed, 90%.

Точная конфигурация PSU для SKU 91DF0095MW не подтверждена. Номинал блока питания не равен фактическому потреблению ПК от розетки. Для иллюстрации полной DC-выдачи: 500/0.88 = 568 W AC; 850/0.90 = 944 W AC. Эти числа не являются ожидаемым потреблением компьютера и не применяются как runtime load.

Sources:
- https://psref.lenovo.com/syspool/Sys/PDF/LOQ/LOQ_Tower_26ADR10/LOQ_Tower_26ADR10_Spec.html?ver=7c213cf1-4b23-4277-b144-81a4861dd5b2
- https://www.elgiganten.se/product/datorer-kontor/datorer/stationar-dator/lenovo-loq-tower-26l-r7-8745hx161tb5060ti-gamingdator/1043557

### TP-Link Archer AX55

Официальные характеристики: адаптер 12 V DC x 1.5 A; номинальный DC выход 18 W; размеры 261.1 x 134.5 x 41 mm; четыре антенны. 18 W — номинал DC-выхода адаптера, а не измеренное AC-потребление роутера. Ниже это лишь proxy для сценарного сравнения.

Source: https://www.tp-link.com/nordic/home-networking/wifi-router/archer-ax55/

## 3. Сценарная оценка

Потребление ПК не измерено. Приняты четыре иллюстративных значения PC AC-load: 200, 300, 400, 500 W. Для роутера добавлен 18 W proxy.

P_total = P_PC_assumed + 18 W  
E_out = P_total x time_hours

| Scenario | PC assumption | Router proxy | UPS load proxy | Energy for 15 min | Energy for 2 h |
|---|---:|---:|---:|---:|---:|
| L1 | 200 W | 18 W | 218 W | 54.5 Wh | 436 Wh |
| L2 | 300 W | 18 W | 318 W | 79.5 Wh | 636 Wh |
| L3 | 400 W | 18 W | 418 W | 104.5 Wh | 836 Wh |
| L4 | 500 W | 18 W | 518 W | 129.5 Wh | 1036 Wh |

Это нижняя арифметическая оценка энергии, отдаваемой на выходе UPS при постоянной нагрузке. Она не включает инверторные потери, rate effect батареи, старение, температуру, резерв до отключения и пиковые нагрузки. Это не расчёт номинальной Wh ёмкости батареи.

## 4. Сравнение кандидатов

### CyberPower CP1600EPFCLCD

- 1600 VA / 1000 W;
- чистая синусоида, Active PFC compatible;
- line-interactive with AVR;
- 6 battery-backed Schuko outputs;
- transfer time 8 ms;
- размеры 100 x 280 x 355 mm (W x H x D);
- масса 11 kg;
- сменная sealed lead-acid battery, RBP0142;
- runtime 9.7 min at 500 W; 2.6 min at 1000 W;
- compatible EBM не указан в карточке производителя.

Это самый компактный и ценовой ориентир из сравнения. Но 9.7 минут при 500 W не удовлетворяют требованию 15 минут на верхнем сценарии около 518 W; runtime на 218/318/418 W не подтверждён доступной таблицей. Цель 2 часа также не подтверждена. Статус: FURTHER_SCREENING_ONLY, не выбран.

Источники:
- https://www.cyberpower.com/eu/en/product/sku/cp1600epfclcd
- https://www.prisjakt.nu/produkt.php?p=18612818

### Eaton 5P1550I

- 1550 VA / 1100 W, чистая синусоида;
- line-interactive;
- 8 IEC C13 outputs;
- 3 user-replaceable batteries, 12 V / 9 Ah;
- no external battery capability;
- размеры 150 x 230 x 445 mm;
- масса 15.6 kg;
- контрольная цена Prisjakt около 10,108 SEK.

Runtime graph доступен на сайте Eaton, но точные точки для наших сценариев не извлечены. C13 выходы не подключают напрямую Schuko-вилку адаптера роутера: потребуется совместимый кабель или distribution solution. Отсутствие EBM не подходит для расширения к двухчасовой цели. Статус: SECONDARY_COMPARISON, не выбран.

Источники:
- https://www.eaton.com/se/sv-se/skuPage.5P1550I.html
- https://www.prisjakt.nu/produkt.php?p=1880789

### Eaton 9SX2000I + 9SXEBM96T

UPS:
- 2000 VA / 1800 W;
- online / double conversion, sine wave;
- 8 IEC C13 outputs;
- 8 internal batteries, 12 V / 7 Ah;
- external battery module support;
- 214 x 346 x 412 mm;
- 33.3 kg.

Compatible 9SXEBM96T:
- 214 x 346 x 412 mm;
- 48.7 kg;
- 16 sealed lead-acid batteries, 12 V / 9 Ah.

UPS plus one EBM weighs 82.0 kg before cabling/support. The product runtime curve is available but numerical values are not exposed in the text view. Do not copy runtime values from 9SX2000RT/RTN to 9SX2000I. This is a technically expandable infrastructure architecture, not a practical candidate for the current wall shelf. Status: EXTENDED_RUNTIME_ARCHITECTURE_ONLY, not selected.

Sources:
- https://www.eaton.com/se/sv-se/skuPage.9SX2000I.html
- https://www.eaton.com/se/sv-se/skuPage.9SXEBM96T.html
- https://cdon.se/produkt/eaton-9sx2000i-oavbruten-stromforsorjning-ups-17a2fa9605c542b4/

## 5. Comparison summary

| Criterion | CyberPower CP1600 | Eaton 5P1550I | Eaton 9SX2000I + EBM |
|---|---|---|---|
| Pure sine | Yes | Yes | Yes |
| Active PFC clearly stated | Yes | Not on product page | Not on product page |
| Output | 1000 W | 1100 W | 1800 W |
| Schuko outputs | 6 | No, C13 | No, C13 |
| External battery | Not listed | No | Yes |
| UPS mass | 11 kg | 15.6 kg | 33.3 kg |
| EBM mass | — | — | 48.7 kg |
| 15 min at target scenarios | Not proven | Not proven | Needs runtime graph with EBM |
| 2 hours | Not proven | No expansion path | Possible architecture, not sized |
| Status | Further screening only | Secondary | Infrastructure alternative |

No candidate is selected.

## 6. Preliminary geometry at WS-EAST-01

For CP1600EPFCLCD:
- UPS bare dimensions: 100 x 280 x 355 mm;
- UPS mass: 11 kg;
- router bare dimensions: 261.1 x 134.5 x 41 mm;
- router mass: unknown.

If placed side-by-side on one shelf, the minimum bare-body envelope is approximately 361.1 x 355 mm. This excludes antennas, plugs, cables, bending radius, ventilation, battery service access, shelf thickness and mounting hardware.

Known shelf load is more than 11 kg, because the router, shelf and support hardware are additional. Wall material and fixing capacity remain unknown.

If the shelf plan overlaps with the moving monitor panel, the panel-only condition from VARIANT_C_MONITOR_VERTICAL_ENVELOPE_02_CORRECTED.md remains:
Z_shelf_underside > 1985.13 + t + C_panel.

With the corrected panel-to-ceiling band of 659.87–694.87 mm (for only the hypothetical clamp-compatible t=55…20 mm), placing a 280 mm-high tower UPS directly above the panel leaves 379.87–414.87 mm above the UPS body before shelf thickness, service access, ventilation and cable allowance. This is arithmetic only, not a verified installation zone. Full X1-3D arm sweep remains unknown.

WS-EAST-01 receives no coordinates, height, size, load rating or fixing.

## 7. Next steps and limits

1. Keep UPS as NOT_SELECTED.
2. Keep CP1600EPFCLCD only as a budget runtime-screening candidate; do not mark it as passing 15 minutes.
3. Treat the 15-minute shutdown-safe case and the 2-hour powered-operation case as different capacity classes until runtime curves are available.
4. Do not size the UPS from PSU wattage alone.
5. Keep WS-EAST-01 unassigned until the UPS is selected and its battery configuration, physical envelope and service access are known.
6. Do not edit apartment.yaml or CSV registers. Do not select SVC-A/SVC-B.

## 8. Source list

Manufacturer sources:
- Lenovo PSREF: https://psref.lenovo.com/syspool/Sys/PDF/LOQ/LOQ_Tower_26ADR10/LOQ_Tower_26ADR10_Spec.html?ver=7c213cf1-4b23-4277-b144-81a4861dd5b2
- TP-Link AX55: https://www.tp-link.com/nordic/home-networking/wifi-router/archer-ax55/
- CyberPower CP1600EPFCLCD: https://www.cyberpower.com/eu/en/product/sku/cp1600epfclcd
- Eaton 5P1550I: https://www.eaton.com/se/sv-se/skuPage.5P1550I.html
- Eaton 9SX2000I: https://www.eaton.com/se/sv-se/skuPage.9SX2000I.html
- Eaton 9SXEBM96T: https://www.eaton.com/se/sv-se/skuPage.9SXEBM96T.html

Sweden market price snapshots:
- CyberPower CP1600EPFCLCD: https://www.prisjakt.nu/produkt.php?p=18612818
- Eaton 5P1550I: https://www.prisjakt.nu/produkt.php?p=1880789
- Eaton 9SX2000I: https://cdon.se/produkt/eaton-9sx2000i-oavbruten-stromforsorjning-ups-17a2fa9605c542b4/

Market prices are snapshots, not fixed purchase prices.
