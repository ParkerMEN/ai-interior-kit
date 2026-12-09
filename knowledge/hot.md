---
type: "hot"
title: "Состояние проекта"
status: "current"
created: "2026-11-29"
updated: "2026-12-09"
category: ["project-state"]
sources: ["registers/requirements.csv", "registers/decisions.csv", "registers/conflicts.csv"]
confidence: "high"
---

# Состояние проекта

GOSTINKA_20_2 — концепт студии E-01; квартира не приобретается. Натурного доступа, обмеров и полевой фотофиксации нет и не планируется. Не запрашивать выезд, замеры или фото. apartment.yaml — единственный источник геометрии; реестры в registers/*.csv — машинная истина.

## Рабочие ограничения

До согласования 2D-варианта не менять apartment.yaml, furniture[], геометрию, drawings и CSV; не запускать 3D. Использовать стандартные габариты и gross-fit, не подгонять план с миллиметровой точностью. Решение владельца не считать принятым без записи в decisions.csv.

Комната в концептуальной геометрии3940×3230мм; коридор1800×1570мм; санузел1980×1570мм. Площади ДДУ20,20м², внутренняя площадь по расчёту18,83284м², сумма прямоугольных контуров18,6608м²; разницу0,17204м² не устранять подгонкой. Балкон4,5572м². Стены500мм и короб500×400мм остаются UNVERIFIED / ASSUMPTION.


## Сравнение планировок — этап22.97

**Номинальная сухая нижняя часть:** K2 hob400+prep800=1200мм/0,72м² при глубине600мм; S-2100-A/B hob400+prep500=900мм/0,54м². Это gross footprint, не объём хранения. K2 prep имеет100-мм координатный reserve для service connection панели.

**K2:** sink600 service pocket; hob400 — conditional drawer/cookware; prep800 — основной drawer stack для инструментов, досок, контейнеров, посуды и сухого недельного запаса; fridge600 — fridge. Upper: sink-storage500; hood600 service-only; prep-open-appliance700 no upper storage; fridge-overhead600 rare/light only.

**S-2100-A:** fridge600; prep500 — ограниченное хранение принадлежностей/доски под постоянно стоящей парой приборов; hob400 — conditional cookware; sink600 — service pocket. Upper microwave open shelf over prep and hood; other uppers not mapped, no volume credited.

**S-2100-B:** fridge600; sink600 service pocket; prep500 drawer candidate; hob400 conditional. Upper built-in microwave occupies module600×650×340 over sink; don't count remainder as shelf without mounting/vent/service check. Hood and filter service access only; other uppers not mapped.

**Сифон:** CTE DB-HS5 §5.1.2 requires individual traps accessible from same room and individual traps to have threaded cleaning plug. No full-width fixed drawer before trap/valves; side residual storage only after plumbing layout.

**Итог:** K2 has more gross base storage footprint; S-2100-B better workflow but not volume; A open microwave platform consumes upper preparation bay. No storage capacity or kitchen requirement pass. CON-G20-001/002/003/004 OPEN. Следующий этап22.98 — fit generic storage envelopes (plates, glasses, cookware, boards, containers and weekly dry stock).

## Открытые конфликты и инженерные ворота

CON-G20-001 — скрытие подъёмного рабочего места при регулировке высоты; CON-G20-002 — безопасная спортивная зона; CON-G20-003 — совместное размещение дивана и гостевого матраса; CON-G20-004 — реальные мокрые точки/коммуникации. Все остаются OPEN. SHAFT-CANDIDATE-B не является подтверждённым стояком или вытяжным каналом. Электроточки, фактический слив, воздуховод и безопасные эксплуатационные конверты не подтверждены. ИБП не предусматривается по DEC-G20-UPS-002.

## Следующий этап

22.98 — gross-fit типовых предметов хранения в назначенных зонах. Ни одна планировка не выбрана.
