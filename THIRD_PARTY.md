# Сторонние компоненты

## Лежит в репозитории

| Компонент | Где | Лицензия | Авторы |
|---|---|---|---|
| three.js r186: ядро, `OrbitControls`, `GLTFLoader`, `BufferGeometryUtils`, `SkeletonUtils` | `pipeline/web/vendor/` и копия в `examples/sample-apartment/out/web/vendor/` | MIT, текст — `pipeline/web/vendor/THREE-LICENSE.txt` | © 2010–2026 three.js authors |
| Шрифты DejaVu Sans и DejaVu Sans Bold | `pipeline/fonts/` | лицензия DejaVu Fonts (на основе Bitstream Vera), текст — `pipeline/fonts/LICENSE_DEJAVU` | © Bitstream, Inc., DejaVu authors |

Шрифты нужны, чтобы листы выглядели одинаково на любой машине. Системных шрифтов в репозитории нет.

## Не лежит в репозитории, ставится отдельно

| Компонент | Зачем | Лицензия |
|---|---|---|
| [ezdxf](https://github.com/mozman/ezdxf) | листы DXF и их печать | MIT |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | PDF: печать, поисковый слой, сборка комплекта | AGPL-3.0 или коммерческая |
| [IfcOpenShell](https://github.com/IfcOpenShell/IfcOpenShell) | модель IFC | LGPL-3.0 |
| [Shapely](https://github.com/shapely/shapely) | геометрия стен | BSD-3-Clause |
| [NumPy](https://numpy.org/), [Pillow](https://python-pillow.org/), [PyYAML](https://pyyaml.org/) | расчёты, картинки, конфиг | BSD-3-Clause, HPND, MIT |
| [Blender](https://www.blender.org/) | сцена, рендеры Cycles, запекание света, встроенный шумодав OpenImageDenoise | GPL |
| Node.js и Chrome | проверка 3D-просмотра | MIT и условия Google |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp) | по желанию: субтитры роликов для своей базы знаний | Unlicense |

**Про PyMuPDF.** Лицензия AGPL-3.0 не мешает пользоваться шаблоном у себя. Если вы встраиваете конвейер в закрытый продукт или сервис, прочитайте её условия или замените библиотеку.

## Чего здесь нет

- Сторонних 3D-моделей, текстур и HDRI: мебель, материалы и небо в сцене процедурные.
- Киноафиш, брендовых картинок, фотографий и чужих принтов.
- Расшифровок и кадров чужих роликов. Правила в `knowledge/` — пересказ своими словами со ссылкой на ролик и таймкодом.
- Планов и документов реальных квартир: пример вымышлен.
