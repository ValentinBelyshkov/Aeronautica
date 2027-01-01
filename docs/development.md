# Запуск из исходников

Проверено на Windows 10. Linux должен работать, но мы его не проверяли.

1. Поставить [Godot 4.7](https://godotengine.org/download) и Python 3.9 или новее.
2. Скопировать `configs/local.example.json` в `configs/local.json`, в `godot` вписать путь к Godot.
3. Дать симулятору ArduPilot, одним из способов:
   - **Windows, быстро:** скачать [готовую сборку](https://github.com/ValentinBelyshkov/Aeronautica/releases/latest) и добавить в `local.json` путь к её папке `sitl`: `"sitl_dir": "C:/…/Aeronautica-0.3.1-win64/sitl"`.
   - **WSL2 или Linux:** собрать [ArduPilot](https://ardupilot.org/dev/docs/building-the-code.html): `./waf configure --board sitl && ./waf copter`. Путь к нему записать в `ardupilot`, имя дистрибутива WSL в `wsl_distro`.
4. Один раз дать Godot подготовить модели, это пара минут: `<путь к Godot> --headless --path sim --import`. Графика весит около 190 МБ, поэтому и клонирование не мгновенное.
5. Из корня репозитория:

```
python -c "import sys; sys.path.insert(0, 'py'); import aeronautica; aeronautica.launch()"
```

Кнопки «Выбрать на карте» в открытой версии нет: модуль карты пока не опубликован, летаем на полигоне.

## Проверки

Каждая сама открывает симулятор и летает на настоящем автопилоте.

| Команда | Что проверяет |
|---|---|
| `python py/accept.py standard=10 jolt=10` | миссии и повтор по паспорту |
| `python py/check_sticks.py jolt` | полёт стиками |
| `python py/check_features.py jolt` | трюки, связь, отказ мотора |
| `python py/check_builds.py fpv5 hexa18 man63 joke` | сборки из конфигуратора |
| `python py/check_dataset.py runs/<набор>` | разметка датасета, симулятор не нужен |
| `python py/check_vr.py` | вид для двух глаз, без шлема |

## Графика

Готовые модели и текстуры лежат в `sim/assets`, пересобирать их не нужно. Если хочется изменить, скрипты в `art/` (нужны Blender 5.2, numpy, Pillow, scipy):

| Команда | Что делает |
|---|---|
| `python art/scans.py` | скачивает исходные сканы в `data/scans`, около 640 МБ |
| `python art/world.py sky people things` | небо, люди, кусты, камни и предметы из сканов |
| `python art/world.py` | деревья, контейнеры, трава и все текстуры полигона |
| `python art/air.py` | дроны и самолёт |

У машин, ровера и птиц команда записана в начале файла: `art/ground_cars.py`, `art/ground_rover.py`, `art/live_birds.py`.

## Сборка для Windows

```
python py/build_win.py sitl=<папка с ArduCopter.exe>
```

Нужны PyInstaller и шаблоны экспорта Godot. Архив появится в `build/`.
