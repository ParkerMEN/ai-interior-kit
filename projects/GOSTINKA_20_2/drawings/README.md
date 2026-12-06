# Чертежи E-01

АР-01_E01_CONCEPT.svg — прямо просматриваемая концептуальная схема, без мебели.

PDF и DXF — производные файлы. Их следует генерировать из ../apartment.yaml скриптом:

```bash
python projects/GOSTINKA_20_2/scripts/build_e01_concept.py projects/GOSTINKA_20_2/apartment.yaml --out-dir projects/GOSTINKA_20_2/drawings
```

Генератор выпускает АР-01_E01_CONCEPT.pdf, АР-01_E01_CONCEPT.dxf и обновляет geometry_check.json. Модель остаётся CONCEPT_ONLY; PDF/DXF не являются обмерными или рабочими чертежами. Высоты части проёмов — графические заглушки. Наружные стены и инженерный короб остаются UNVERIFIED / ASSUMPTION.


`AV-01_PROJECTION_COORDINATION.svg` — отдельная схема предварительной AV-координации с кандидатом экрана, поверхностью сна дивана-кровати и проверкой дверных зон. Не является рабочим или утверждённым планом.
