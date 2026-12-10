# K2-MAP-02 — карта кабельных и технических маршрутов


> **СТАТУС: TEMPLATE ONLY / PRELIMINARY / NOT FOR MANUFACTURE / NOT FOR INSTALLATION**
>
> Пустой каркас будущего контролируемого документа. Не содержит проектной геометрии, размеров, допусков, спецификации компонентов или подтверждённых фактов о физическом изделии. Пустое поле означает NOT PROVIDED / NOT VERIFIED, а не ноль, отсутствие элемента или согласованное решение.

## Контролируемый штамп

| Поле | Значение |
|---|---|
| ID документа | K2-MAP-02 |
| Название | Карта кабельных и технических маршрутов |
| Конфигурация / вариант | NOT ASSIGNED |
| Ревизия | NOT CONTROLLED |
| Статус выдачи | TEMPLATE ONLY — NOT FOR MANUFACTURE |
| Дата | NOT ASSIGNED |
| Автор / изготовитель | NOT PROVIDED |
| Проверил / дата | NOT REVIEWED |
| Лист / всего листов | NOT ASSIGNED |
| Единицы | NOT SPECIFIED |
| Координатная база / оси / датумы | NOT SPECIFIED |
| Проекция / ориентация | NOT SPECIFIED |
| Связанные документы и ревизии | NOT PROVIDED |
| Источники исходных данных | NOT PROVIDED |
| Область применения / исключения | TO BE DEFINED |

## Статусы

- NOT PROVIDED — источник или значение не получены.
- NOT VERIFIED / UNKNOWN — данных недостаточно для проверки.
- NOT SELECTED — позиция не выбрана; это не равнозначно отсутствию.
- NOT APPLICABLE — только с документированным обоснованием в данной конфигурации и scope.
- PRELIMINARY — координационная стадия, не разрешение на изготовление.
- DOCUMENT REVIEWED — только после полной документальной проверки с точными локаторами.
- PHYSICAL TESTED — только после фактического испытания представительного образца.
- PASS — только при выполнении заранее заданного критерия.



## 1. Scope инвентаризации

| Поле | Значение |
|---|---|
| ID конфигурации / ревизия | NOT ASSIGNED |
| Начальная граница инвентаризации | NOT DEFINED |
| Конечная граница инвентаризации | NOT DEFINED |
| Включённые системы / оборудование | NOT PROVIDED |
| Включённые стороны и полости | NOT DEFINED |
| Исключённые участки и основания | NOT PROVIDED |
| Источник полной конфигурации | NOT PROVIDED |
| Метод подтверждения полноты | NOT REVIEWED |

Пустая таблица не означает отсутствие маршрутов. До проверки полной конфигурации статус — UNKNOWN / NOT VERIFIED.

## 2. Матрица трассировки GA-01

| Interface ID | Связанная область MAP-02 | Primary route / segment locator | Статус |
|---|---|---|---|
| I-07 | Все кабельные/технические проходы и последовательные сегменты в утверждённом полном scope | NOT ASSIGNED | NOT REVIEWED |

## 3. Ведомость сегментов маршрутов

Одна строка на каждый сегмент. Один Route ID может объединять несколько последовательно связанных Segment ID. Все точки входа/выхода и переходы должны иметь locator.

| Route ID | Segment ID / order | Media / system | Start interface | End interface | Host part / cavity | Route locator | Pass-through component P/N + rev | Segment sequence | Crosses protected boundary? | Relation to OEM airflow / service zone | Primary source + exact locator | Status / limits |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| [ROUTE-ID] | [SEG-ID] | [type] | [start] | [end] | [host] | [locator] | NOT SELECTED | [order] | YES / NO / UNKNOWN | [relationship] | [source locator] | NOT REVIEWED |

### Классификация маршрута

- PRESENT / CROSSES BOUNDARY — маршрут существует и пересекает границу.
- PRESENT / DOES NOT CROSS — маршрут существует; отсутствие пересечения показано источником.
- NOT PRESENT WITHIN SCOPE — отсутствие подтверждено только внутри указанной конфигурации, ревизии и scope.
- UNKNOWN / NOT VERIFIED — маршрут, его продолжение или scope недостаточно определены.

Не использовать одно поле YES/NO вместо описания полного маршрута. Каждый переход и проходной элемент должны иметь свой locator.

## 4. Точки входа, выхода и проходные элементы

| Interface ID | Route ID | Role (entry / exit / transition) | Part / surface | Pass-through type | P/N + rev | Boundary relation | Detail locator | Source locator | Status |
|---|---|---|---|---|---|---|---|---|---|
| [INTERFACE-ID] | [ROUTE-ID] | [role] | [part / face] | [type] | NOT SELECTED | YES / NO / UNKNOWN | [GA/DT locator] | [source] | NOT REVIEWED |

## 5. Контроль полноты

| Проверка | Результат | Доказательство / locator |
|---|---|---|
| Все системы и компоненты scope перечислены | NOT REVIEWED | |
| Все точки входа и выхода определены | NOT REVIEWED | |
| Сегменты каждого маршрута связаны последовательно | NOT REVIEWED | |
| Все проходные детали перечислены | NOT REVIEWED | |
| Связь с защищаемой границей классифицирована | NOT REVIEWED | |
| Связь с OEM-airflow и сервисной зоной проверена | NOT REVIEWED | |
| Маршруты сверены с MAP-01 и GA/DT | NOT REVIEWED | |
| Исключения из scope явно ограничены | NOT REVIEWED | |

### Формат ограниченного вывода об отсутствии маршрутов

Заполнять только после полного контроля:

- Конфигурация / ревизия: [ID/revision]
- Начальная/конечная границы: [scope]
- Проверенные системы, детали, полости и поверхности: [complete list]
- Исходные документы и точные locators: [source + revision + locators]
- Результат: NO ROUTES WITHIN THE DOCUMENTED SCOPE.
- Проверил / дата: [reviewer/date]

Не писать «в изделии нет вводов» без scope, ревизии и доказательства полноты.
