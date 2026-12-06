# GOSTINKA_20_2 — реестр статусов VARIANT-файлов

**Актуальность:** 06.12.2026 · **Ветка:** `work/gostinka-20-2-layout-options-20261206`

## Итог инвентаризации

| Тип | Количество |
|---|---:|
| Markdown `VARIANT_C_*.md` | 42 |
| Соответствующие `drawings/variant_c_*.json` | 42 |
| Всего файлов в парах | **84** |
| Отсутствующих Markdown/JSON-пар | **0** |

Не все отчёты актуальны. Статус документа и его одноимённого JSON определяется этим реестром:

| Группа | Отчёты | Назначение |
|---|---:|---|
| Основной действующий набор | 14 | Текущая база и приоритетная работа |
| Вспомогательные / отложенные | 11 | Не отменены, но относятся к параллельным веткам SVC-B/монитор |
| Исторические / superseded / закрытые | 17 | Сохранять для аудита; не использовать как текущую спецификацию |

**Ничего не удалено, не переименовано и не перемещено.** В README и HANDOFF много внутренних ссылок на эти пути. Реестр является актуальной навигационной картой статусов на указанную дату.

---

## 1. Основной действующий набор — 14 отчётов

### Текущая концептуальная база рабочего места

1. [VARIANT_C_DESK_ELEVATION_TEST_02.md](VARIANT_C_DESK_ELEVATION_TEST_02.md) · [JSON](drawings/variant_c_desk_elevation_test_02.json) — вертикальная проверка постоянно открытого рабочего места R90-700N; концепт, не утверждённая мебель.
2. [VARIANT_C_FRAME_GEOMETRY_SCREENING_02.md](VARIANT_C_FRAME_GEOMETRY_SCREENING_02.md) · [JSON](drawings/variant_c_frame_geometry_screening_02.json) — актуальная проверка характеристик подъёмных рам; монтаж/вырез не подтверждены.
3. [VARIANT_C_EQUIPMENT_MODEL_MATRIX_01.md](VARIANT_C_EQUIPMENT_MODEL_MATRIX_01.md) · [JSON](drawings/variant_c_equipment_model_matrix_01.json) — базовые модели оборудования для концепта; не разрешение на покупку.
4. [VARIANT_C_SELECTED_EQUIPMENT_ENVELOPE_01.md](VARIANT_C_SELECTED_EQUIPMENT_ENVELOPE_01.md) · [JSON](drawings/variant_c_selected_equipment_envelope_01.json) — габариты выбранной техники; координаты в `apartment.yaml` не назначены.
5. [VARIANT_C_OPEN_SERVICE_ZONE_02_NO_UPS.md](VARIANT_C_OPEN_SERVICE_ZONE_02_NO_UPS.md) · [JSON](drawings/variant_c_open_service_zone_02_no_ups.json) — текущая сервисная зона без UPS; SVC-A/SVC-B не выбраны.
6. [VARIANT_C_CABLE_TOPOLOGY_02_NO_UPS.md](VARIANT_C_CABLE_TOPOLOGY_02_NO_UPS.md) · [JSON](drawings/variant_c_cable_topology_02_no_ups.json) — текущая кабельная топология без UPS; реальные трассы и длины не назначены.

### Основная активная ветка напольной опоры ПК — только TooQ и Techly

7. [VARIANT_C_FIXED_FLOOR_PC_STAND_SCREENING_01.md](VARIANT_C_FIXED_FLOOR_PC_STAND_SCREENING_01.md) · [JSON](drawings/variant_c_fixed_floor_pc_stand_screening_01.json) — исходный shortlist: TooQ UMCS0024-B и Techly ICA-CS61.
8. [VARIANT_C_FIXED_FLOOR_STAND_SCOPE_RESET_05.md](VARIANT_C_FIXED_FLOOR_STAND_SCOPE_RESET_05.md) · [JSON](drawings/variant_c_fixed_floor_stand_scope_reset_05.json) — актуальные границы подбора: только две модели, без новых альтернатив.
9. [VARIANT_C_FIXED_FLOOR_STAND_INTERFACE_COMPARISON_06.md](VARIANT_C_FIXED_FLOOR_STAND_INTERFACE_COMPARISON_06.md) · [JSON](drawings/variant_c_fixed_floor_stand_interface_comparison_06.json) — конструктивное сравнение, контактный fit не подтверждён.
10. [VARIANT_C_FIXED_FLOOR_STAND_PLAN_SERVICE_ACCESS_07.md](VARIANT_C_FIXED_FLOOR_STAND_PLAN_SERVICE_ACCESS_07.md) · [JSON](drawings/variant_c_fixed_floor_stand_plan_service_access_07.json) — плановые ориентации TooQ и ограничения проверки Techly; не итоговое место.
11. [VARIANT_C_FIXED_FLOOR_STAND_TOP_PANEL_INTERFACE_08.md](VARIANT_C_FIXED_FLOOR_STAND_TOP_PANEL_INTERFACE_08.md) · [JSON](drawings/variant_c_fixed_floor_stand_top_panel_interface_08.json) — верхняя I/O-панель Lenovo и потенциальный контакт с pads Techly; overlap не доказан.
12. [VARIANT_C_FIXED_FLOOR_STAND_VENTILATION_CLEARANCE_09.md](VARIANT_C_FIXED_FLOOR_STAND_VENTILATION_CLEARANCE_09.md) · [JSON](drawings/variant_c_fixed_floor_stand_ventilation_clearance_09.json) — общие требования Lenovo к вентиляции; модельный clearance не найден, ventilation fit не подтверждён.
13. [VARIANT_C_TOOQ_UMCS0024_B_STATIC_CONTACT_CLEARANCE_01.md](VARIANT_C_TOOQ_UMCS0024_B_STATIC_CONTACT_CLEARANCE_01.md) · [JSON](drawings/variant_c_tooq_umcs0024_b_static_contact_clearance_01.json) — ранний отдельный анализ TooQ; по парному сравнению приоритет у этапов 06–09.
14. [VARIANT_C_UPS_SCOPE_CANCELLATION_01.md](VARIANT_C_UPS_SCOPE_CANCELLATION_01.md) · [JSON](drawings/variant_c_ups_scope_cancellation_01.json) — действующее решение владельца об отмене UPS/ИБП; это не историческая задача.

---

## 2. Вспомогательные / отложенные документы — 11 отчётов

Не признаны ошибочными или полностью superseded, но не относятся к текущему приоритету напольной опоры. Открывать при возврате к альтернативе SVC-B или мониторному кронштейну.

### SVC-B / подвижный держатель ПК

1. [VARIANT_C_MOVING_PC_HOLDER_CONCEPT_01.md](VARIANT_C_MOVING_PC_HOLDER_CONCEPT_01.md) · [JSON](drawings/variant_c_moving_pc_holder_concept_01.json) — концепт H-01, не утверждён.
2. [VARIANT_C_MOVING_PC_HOLDER_SCREENING_02.md](VARIANT_C_MOVING_PC_HOLDER_SCREENING_02.md) · [JSON](drawings/variant_c_moving_pc_holder_screening_02.json) — коммерческие держатели H-01, ни один не выбран.
3. [VARIANT_C_MOVING_PC_HOLDER_VERTICAL_ENVELOPE_01.md](VARIANT_C_MOVING_PC_HOLDER_VERTICAL_ENVELOPE_01.md) · [JSON](drawings/variant_c_moving_pc_holder_vertical_envelope_01.json) — вертикальная оболочка на ходе E7 650 мм, динамический fit не подтверждён.
4. [VARIANT_C_MOVING_PC_SUPPORT_CLEARANCE_01.md](VARIANT_C_MOVING_PC_SUPPORT_CLEARANCE_01.md) · [JSON](drawings/variant_c_moving_pc_support_clearance_01.json) — сравнение сторон крепления H-01, место не назначено.
5. [VARIANT_C_H01_CLAMP_ALTERNATIVES_SCREENING_01.md](VARIANT_C_H01_CLAMP_ALTERNATIVES_SCREENING_01.md) · [JSON](drawings/variant_c_h01_clamp_alternatives_screening_01.json) — альтернативные крепления, интерфейс с рамой E7 не закрыт.
6. [VARIANT_C_H01_CPU_D025_COMPATIBILITY_REVIEW_02.md](VARIANT_C_H01_CPU_D025_COMPATIBILITY_REVIEW_02.md) · [JSON](drawings/variant_c_h01_cpu_d025_compatibility_review_02.json) — актуальная интерпретация Neomounts CPU-D025BLACK; монтажный/dynamic fit UNVERIFIED.
7. [VARIANT_C_H01_CPU_D025_UNDERSIDE_INTERFACE_SCREENING_01.md](VARIANT_C_H01_CPU_D025_UNDERSIDE_INTERFACE_SCREENING_01.md) · [JSON](drawings/variant_c_h01_cpu_d025_underside_interface_screening_01.json) — нижний монтажный интерфейс CPU-D025BLACK и FlexiSpot.

### Монитор и кронштейн

8. [VARIANT_C_MONITOR_ARM_CLAMP_POINT_SCREENING_01.md](VARIANT_C_MONITOR_ARM_CLAMP_POINT_SCREENING_01.md) · [JSON](drawings/variant_c_monitor_arm_clamp_point_screening_01.json) — контрольные точки P-N1/P-W1/P-S1, ни одна не разрешена для монтажа.
9. [VARIANT_C_MONITOR_ARM_USER_ALIGNMENT_01.md](VARIANT_C_MONITOR_ARM_USER_ALIGNMENT_01.md) · [JSON](drawings/variant_c_monitor_arm_user_alignment_01.json) — положение экрана относительно пользователя; не монтажный fit.
10. [VARIANT_C_MONITOR_VERTICAL_ENVELOPE_02_CORRECTED.md](VARIANT_C_MONITOR_VERTICAL_ENVELOPE_02_CORRECTED.md) · [JSON](drawings/variant_c_monitor_vertical_envelope_02_corrected.json) — исправленная вертикальная оболочка панели; полный swept volume кронштейна не рассчитан.

### Ориентация стола

11. [VARIANT_C_DESK_ORIENTATION_TEST_01.md](VARIANT_C_DESK_ORIENTATION_TEST_01.md) · [JSON](drawings/variant_c_desk_orientation_test_01.json) — сравнение L-02 и R90-700N; варианты концептуальные, владельцем не утверждены.

---

## 3. Исторические / superseded / закрытые документы — 17 отчётов

Сохранять для аудита; не использовать как текущую спецификацию. В таблице приведена причина и, где применимо, актуальная замена.

| Документ | Статус / актуальная замена |
|---|---|
| [VARIANT_C_CABLE_TOPOLOGY_01.md](VARIANT_C_CABLE_TOPOLOGY_01.md) · [JSON](drawings/variant_c_cable_topology_01.json) | Историческая UPS-топология; заменена на `VARIANT_C_CABLE_TOPOLOGY_02_NO_UPS.md`. |
| [VARIANT_C_COMPONENT_SCREENING_01.md](VARIANT_C_COMPONENT_SCREENING_01.md) · [JSON](drawings/variant_c_component_screening_01.json) | Ранний скрининг. Данные рамы заменены этапом 02; базовые модели — матрицей оборудования. |
| [VARIANT_C_DESK_EQUIPMENT_ENVELOPE_01.md](VARIANT_C_DESK_EQUIPMENT_ENVELOPE_01.md) · [JSON](drawings/variant_c_desk_equipment_envelope_01.json) | Ранний условный расчёт монитора/ноутбука; заменён модельной координацией `VARIANT_C_SELECTED_EQUIPMENT_ENVELOPE_01.md`. |
| [VARIANT_C_ELEVATION_TEST_01.md](VARIANT_C_ELEVATION_TEST_01.md) · [JSON](drawings/variant_c_elevation_test_01.json) | Вариант закрываемого рабочего места; фасады/закрытие рабочего места отклонены владельцем. |
| [VARIANT_C_EQUIPMENT_INTERFACE_AND_MOVING_LOAD_01.md](VARIANT_C_EQUIPMENT_INTERFACE_AND_MOVING_LOAD_01.md) · [JSON](drawings/variant_c_equipment_interface_and_moving_load_01.json) | Снимок до выбора моделей; текущие модели/массы находятся в матрице и selected envelope. |
| [VARIANT_C_FIXED_FLOOR_500X500_PLAN_REFERENCE_04.md](VARIANT_C_FIXED_FLOOR_500X500_PLAN_REFERENCE_04.md) · [JSON](drawings/variant_c_fixed_floor_500x500_plan_reference_04.json) | FETRA 1167/1187 и размер 500×500 мм закрыты владельцем; расчёт не переносить на TooQ/Techly. |
| [VARIANT_C_FIXED_FLOOR_LOW_DOLLIES_SCREENING_03.md](VARIANT_C_FIXED_FLOOR_LOW_DOLLIES_SCREENING_03.md) · [JSON](drawings/variant_c_fixed_floor_low_dollies_screening_03.json) | Промышленные платформенные тележки FETRA закрыты владельцем. |
| [VARIANT_C_FIXED_FLOOR_PLATFORM_STANDS_SCREENING_02.md](VARIANT_C_FIXED_FLOOR_PLATFORM_STANDS_SCREENING_02.md) · [JSON](drawings/variant_c_fixed_floor_platform_stands_screening_02.json) | Предыдущий широкий поиск платформенных стоек; текущий подбор ограничен TooQ/Techly. Новые альтернативы не искать. |
| [VARIANT_C_FIXED_SERVICE_SHELF_ZONING_01.md](VARIANT_C_FIXED_SERVICE_SHELF_ZONING_01.md) · [JSON](drawings/variant_c_fixed_service_shelf_zoning_01.json) | UPS-зависимое зонирование полки утратило актуальность после отмены UPS. |
| [VARIANT_C_FIXED_SERVICE_SHELF_VERTICAL_CORRIDOR_01.md](VARIANT_C_FIXED_SERVICE_SHELF_VERTICAL_CORRIDOR_01.md) · [JSON](drawings/variant_c_fixed_service_shelf_vertical_corridor_01.json) | Вертикальная проверка полки, исходно связанной с UPS; не считать действующим проектом полки. |
| [VARIANT_C_FIXED_SERVICE_SHELF_CANDIDATES_02.md](VARIANT_C_FIXED_SERVICE_SHELF_CANDIDATES_02.md) · [JSON](drawings/variant_c_fixed_service_shelf_candidates_02.json) | Поиск полки для UPS/роутера; UPS отменён. Место для одного роутера всё ещё не назначено, но документ не является готовым решением router-only. |
| [VARIANT_C_H01_CPU_D025_STATIC_FIT_TEST_01.md](VARIANT_C_H01_CPU_D025_STATIC_FIT_TEST_01.md) · [JSON](drawings/variant_c_h01_cpu_d025_static_fit_test_01.json) | Вывод о 44,5 мм overhang отозван; 360×280 мм не является полным footprint. Использовать compatibility review 02. |
| [VARIANT_C_LAYOUT_TEST_01.md](VARIANT_C_LAYOUT_TEST_01.md) · [JSON](drawings/variant_c_layout_test_01.json) | Ранний C-01 встроенный блок; не текущая утверждённая планировка. Рабочая часть за закрываемыми фасадами не соответствует последующему требованию владельца. |
| [VARIANT_C_MONITOR_VERTICAL_ENVELOPE_01.md](VARIANT_C_MONITOR_VERTICAL_ENVELOPE_01.md) · [JSON](drawings/variant_c_monitor_vertical_envelope_01.json) | Ошибка знака в VESA-offset; заменён исправленной версией 02. |
| [VARIANT_C_OPEN_SERVICE_ZONE_01.md](VARIANT_C_OPEN_SERVICE_ZONE_01.md) · [JSON](drawings/variant_c_open_service_zone_01.json) | Историческая сервисная зона с UPS; заменена ревизией `VARIANT_C_OPEN_SERVICE_ZONE_02_NO_UPS.md`. |
| [VARIANT_C_UPS_LOAD_AND_RUNTIME_SCREENING_01.md](VARIANT_C_UPS_LOAD_AND_RUNTIME_SCREENING_01.md) · [JSON](drawings/variant_c_ups_load_and_runtime_screening_01.json) | UPS-сценарии отменены владельцем; расчёты нагрузки/runtime не продолжать. |
| [VARIANT_C_UPS_STAGE_A_COMPACT_SCREENING_01.md](VARIANT_C_UPS_STAGE_A_COMPACT_SCREENING_01.md) · [JSON](drawings/variant_c_ups_stage_a_compact_screening_01.json) | Stage A отменён владельцем вместе со всей категорией UPS/ИБП. |

---

## 4. Правило использования

1. Общее состояние: `README.md`, `HANDOFF.md`, `knowledge/hot.md`.
2. Основная ветка напольной опоры: scope reset 05 → сравнение 06 → план 07 → верхняя панель 08 → вентиляция 09.
3. Для SVC-B/H-01 и мониторного кронштейна читать вспомогательную группу только при возврате к этой альтернативе.
4. Исторические отчёты и их JSON не использовать без проверки указанной замены.
5. Не удалять старые документы: они фиксируют причины отмены, исправления ошибок и служат целями внутренних ссылок.

## 5. Постоянные ограничения

- Shortlist: только **TooQ UMCS0024-B** и **Techly ICA-CS61**. Новые модели не искать.
- FETRA/промышленные тележки закрыты владельцем.
- UPS/ИБП полностью отменён.
- Никакой модели стойки не присвоен FIT/PASS; выбор, покупка и монтаж не одобрены.
- Координата SVC-A-F не назначена.
- Не менять `apartment.yaml`, геометрию, H-01 или CSV-реестры без отдельной причины и разрешения.
