# Сторонние программы

Лицензия Aeronautica на них не распространяется.

| Что | Лицензия | Где |
|---|---|---|
| [ArduPilot](https://github.com/ArduPilot/ardupilot) | GPL-3.0 | отдельная программа `sitl/ArduCopter.exe` в сборке, без изменений |
| Библиотеки [Cygwin](https://cygwin.com) | LGPL-3.0 и GPL с исключением | `sitl/cyg*.dll` в сборке |
| [Godot Engine](https://godotengine.org/license) | MIT | движок |
| [Python](https://docs.python.org/3/license.html) | PSF | `runner/` и `report/` в сборке |
| [NumPy](https://numpy.org), [Pillow](https://python-pillow.org) | BSD-3-Clause, MIT-CMU | `report/` в сборке |
| [JSBSim](https://github.com/JSBSim-Team/jsbsim) | LGPL-2.1 | не входит, ставится отдельно |

## Сканы и модели

Переделаны под симулятор: упрощены, уменьшены и перепакованы скриптами из `art/`. Список исходных файлов лежит в `art/scans.json`.

| Что | Лицензия | Где |
|---|---|---|
| [Microsoft Rocketbox](https://github.com/microsoft/Microsoft-Rocketbox), 4 человека | MIT | `sim/assets/models/live_person_*.glb` |
| [Poly Haven](https://polyhaven.com/license): 5 фотографий неба, земля, бетон, кора сосны, растения, камни, предметы у ангара | CC0 | `sim/assets/textures/sky_*`, `world_*`, `sim/assets/models/scan_*.glb` |
| [ambientCG](https://docs.ambientcg.com/license/): Road012B, Bark012 | CC0 | `sim/assets/textures/world_asphalt_*`, `world_bark_oak_*` |

Точный коммит ArduPilot и ссылка на его исходники лежат в `THIRD_PARTY.txt` внутри архива.
