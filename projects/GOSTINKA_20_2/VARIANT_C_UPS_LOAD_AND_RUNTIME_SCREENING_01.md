---
type: "concept-study"
title: "UPS load and runtime screening for Lenovo LOQ and TP-Link Archer AX55"
status: "historical-cancelled-by-owner-no-ups-scope"
created: "2026-12-06"
updated: "2026-12-06"
category: ["workspace", "ups", "power", "runtime", "service-shelf"]
confidence: "medium"
---

# GOSTINKA_20_2 — предварительный расчёт UPS для ПК и роутера

> **OWNER SCOPE UPDATE 2026-12-06 — UPS/ИБП CANCELLED.** Владелец полностью отказался от UPS/ИБП и резервной батарейной системы. Все упоминания UPS, защищённой нагрузки, времени автономности, UPS-кабелей и полки для UPS ниже — исторические допущения прежней конфигурации, не текущие требования и не задания. Роутер TP-Link Archer AX55 и отдельное требование Ethernet сохраняются; размещение роутера остаётся открытым. См. `VARIANT_C_UPS_SCOPE_CANCELLATION_01.md`.

**Исторический отчёт.** Сначала этап B был отменён, затем владелец отменил UPS полностью. Все расчёты, критерии 15 минут, модели и следующие шаги ниже сохранены для аудита и не применяются.


**Идентификатор:** VARIANT-C-UPS-LOAD-AND-RUNTIME-SCREENING-01  
**Статус:** HISTORICAL_ONLY; ALL_UPS_SCOPE_CANCELLED_BY_OWNER_2026-12-06  
**Изменение apartment.yaml:** нет  
**Изменение CSV-реестров:** да — REQ-G20-UPS-001/DEC-G20-UPS-001 superseded; введены REQ-G20-UPS-002/DEC-G20-UPS-002.

## 1. Исторический итог (не является текущей задачей)

**Объём актуальной задачи изменён владельцем 06.12.2026.** Этап B — отдельная UPS/батарейная конфигурация на 2 часа — отменён полностью. Не продолжать подбор внешних батарейных модулей, EBM или крупных систем ради двухчасового времени.

Остаётся только **Этап A**: компактный UPS для Lenovo LOQ Tower 26L 91DF0095MW и TP-Link Archer AX55 с автономностью **не менее 15 минут**, достаточной для сохранения данных и корректного завершения работы компьютера. Монитор автоматически в защищённую нагрузку не включается; это отдельный вопрос, который владелец пока не решал.

UPS по-прежнему нельзя выбрать обоснованно: фактическое AC-потребление ПК не задано, точный вариант PSU для SKU 91DF0095MW не подтверждён, фактическое AC-потребление роутера неизвестно. Для рассмотренных кандидатов не подтверждены 15 минут при обоснованной целевой нагрузке.

Расчёты на 2 часа ниже сохранены только как историческая запись прежнего анализа. Они больше не являются требованием, критерием выбора или задачей для дальнейшего исследования.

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

Для действующей цели 15 минут это нижняя арифметическая оценка энергии, отдаваемой на выходе UPS при постоянной нагрузке. Столбец 2 часа сохранён только как историческая арифметика прежнего Этапа B, который владелец отменил 06.12.2026; не использовать его для подбора. Оценка не включает инверторные потери, rate effect батареи, старение, температуру, резерв до отключения и пиковые нагрузки. Это не расчёт номинальной Wh ёмкости батареи.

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

Это компактный ценовой ориентир, но опубликованные 9.7 минуты при 500 W не удовлетворяют действующей цели минимум 15 минут уже на контрольной точке 500 W. Для сценариев 218/318/418 W значения в доступной таблице производителя не подтверждены. Кандидат не проходит текущий 15-минутный screening по опубликованной точке 500 W; его можно сохранять только как контрольную точку сравнения. Двухчасовой runtime больше не оценивается. Статус: NOT_SELECTED.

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

Runtime graph доступен на сайте Eaton, но точные точки для наших сценариев не извлечены. C13 выходы не подключают напрямую Schuko-вилку адаптера роутера: потребуется совместимый кабель или distribution solution. Отсутствие EBM больше не является недостатком, поскольку Этап B отменён; однако runtime не подтверждён минимум на 15 минут при актуальной суммарной нагрузке. Статус: SECONDARY_COMPARISON_ONLY, не выбран.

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

UPS plus one EBM weighs 82.0 kg before cabling/support. The product runtime curve is available but numerical values are not exposed in the text view. Do not copy runtime values from 9SX2000RT/RTN to 9SX2000I. This is a technically expandable infrastructure architecture retained as historical context for the cancelled two-hour Stage B. Do not continue screening it for the active compact UPS task. Status: HISTORICAL_STAGE_B_REFERENCE_ONLY.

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
| 2 hours (cancelled Stage B) | Not a current criterion | Not a current criterion | Not a current criterion |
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

1. **Не исследовать Этап B:** двухчасовая автономность, EBM и отдельные расширенные батарейные системы отменены владельцем.
2. Продолжить screening только компактных UPS для ПК Lenovo LOQ и роутера TP-Link AX55 с требованием не менее 15 минут.
3. Не считать 15 минут подтверждёнными, пока кривая/таблица производителя не показывает этот runtime при обоснованной суммарной нагрузке; фактический AC-load ПК и роутера остаётся неизвестным.
4. Не использовать номинал PSU как реальное потребление ПК. Точный вариант PSU для SKU 91DF0095MW также не установлен.
5. Сравнить W/VA, форму выходного сигнала и совместимость с БП ПК, выходные розетки/кабели, габариты, массу, батарейное обслуживание и доступ.
6. WS-EAST-01 остаётся незакреплённой гипотезой до выбора конкретного компактного UPS и отдельной проверки полки. Не назначать координаты и не менять apartment.yaml.
7. Не выбирать UPS и не утверждать SVC-A/SVC-B без подтверждения владельца.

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
