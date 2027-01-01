#!/usr/bin/env python3
"""Builds the Windows package: build/Aeronautica-<version>-win64/ and the zip next to it.

Needs PyInstaller, the Godot editor (configs/local.json, key "godot"), its release template and a folder with ArduCopter.exe.

  build_win.py [template=PATH] [sitl=../tools/sitl]
"""
import importlib.metadata
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aeronautica import ROOT, find_godot

# heavy packages of the developer's Python that the report does not use
EXTRA = ['scipy', 'matplotlib', 'pandas', 'torch', 'cv2', 'tkinter', 'IPython', 'PyQt5', 'PySide6', 'PIL.ImageQt']

PRESET = '''[preset.0]
name="win"
platform="Windows Desktop"
runnable=true
export_filter="all_resources"
include_filter=""
exclude_filter="map/*"
export_path=""
script_export_mode=2

[preset.0.options]
custom_template/release="%s"
binary_format/embed_pck=true
binary_format/architecture="x86_64"
texture_format/s3tc_bptc=true
application/modify_resources=false
'''

README = '''Aeronautica %s для Windows 10/11 (64 бит)
https://github.com/ValentinBelyshkov/Aeronautica

ЗАПУСК
1. Распаковать архив целиком в обычную папку, не в Program Files.
2. Запустить Aeronautica.exe. Программа без цифровой подписи, поэтому Windows может показать предупреждение.
3. Нажать «Лететь» или «Свободный полёт с джойстиком» и подождать около минуты: автопилот готовит навигацию.

УПРАВЛЕНИЕ
- Мышь с зажатой левой кнопкой или колёсиком: вращать камеру вокруг дрона. Колёсико: ближе, дальше.
- Правый клик по земле: лететь туда.
- V: от первого лица и обратно. C: сменить камеру. H: спрятать панели. F11: на весь экран.
- «Миссия»: квадрат 30 м с проверкой. «Повторить»: та же миссия ещё раз.
- «Трюки»: сальто, облёт, погоня за машиной или человеком, отказ мотора.

СОБРАТЬ СВОЙ ДРОН
В меню «Собрать свой дрон»: рама, моторы, винты, регуляторы, батарея, груз.
Справа сразу видно, взлетит ли он, что сгорит и что поменять.
Собранный дрон летает со своим весом, тягой и батареей.
Расчёт по типичным деталям, ошибка может быть около 20%%. Для настоящего дрона, тем более с человеком, этого мало.

ДАТАСЕТ С РАЗМЕТКОЙ
В меню выбрать сценарий и число кадров, нажать «Сгенерировать». Набор появится в папке runs: снимки, рамки YOLO и COCO, маски, глубина.
В конце разметка проверится сама и откроется отчёт. На реальных снимках такие наборы пока не проверены.

СВЯЗЬ
Кнопка «Связь»: аналог или цифра, мощность, помехи и карта радиотени вокруг пилота. Помехи видны от первого лица.
Можно включить потерю управления вместе со связью: автопилот вернётся домой сам. Деревья связь пока не глушат.

VR-ОЧКИ
Подходит шлем с OpenXR: Meta Quest через Link, шлемы SteamVR, Pico через их программу. Сначала подключить шлем и запустить его программу.
«Настройки» → «VR-очки» → «Включить». Программа один раз перезапустится.
- «Внутри дрона»: объёмный вид, голова поворачивает взгляд. «Экран»: плоская картинка, как в FPV-очках.
- B: сделать центром то, куда смотрите. Если укачивает, включите «Держать горизонт ровно».
Управлять лучше пультом: клавиатуры в шлеме не видно.

СЛАБЫЙ КОМПЬЮТЕР
Качество подбирается само. Вручную: «Настройки», низкое качество и меньший масштаб картинки.

ПУЛЬТ ПО USB
- На пульте выбрать режим джойстика (USB Joystick / HID), подключить до запуска.
- Подвигать стики: точки на экране идут туда же. Если нет, «Настроить стики».
- Взлёт: кнопка внизу, или газ вниз и вправо на 2-3 секунды, потом газ вверх.
- В «Ручном» с газом внизу коптер падает, так задумано.

НАЗЕМНАЯ СТАНЦИЯ
Mission Planner или QGroundControl на этом же компьютере: TCP 127.0.0.1, порт 5790.

ФИЗИКА
Standard не сталкивается со стенами, Jolt сталкивается и бьётся.

УСТАНАВЛИВАТЬ НИЧЕГО НЕ НУЖНО
Автопилот лежит внутри, в папке sitl. Если антивирус убрал ArduCopter.exe, верните файл из карантина или распакуйте архив заново.
На вопрос брандмауэра можно ответить «Отмена»: всё работает внутри компьютера.

ЕСЛИ ЧТО-ТО НЕ ТАК, напишите: https://github.com/ValentinBelyshkov/Aeronautica/issues
Приложите:
- что делали и что увидели, модель видеокарты, модель пульта;
- папку %%APPDATA%%\\Godot\\app_userdata\\Aeronautica\\logs
- файлы sitl.log из папки %%USERPROFILE%%\\.aeronautica\\sitl
- при вопросах к миссии папку прогона из runs рядом с программой.

ЛИЦЕНЗИЯ
Бесплатно для некоммерческого использования: PolyForm Noncommercial 1.0.0, текст в LICENSE.md.
Для коммерческого нужна отдельная лицензия. У автопилота и других сторонних программ свои лицензии: THIRD_PARTY.txt и папка licenses.
'''

NOTICE = '''Aeronautica includes separate programs and libraries of other authors:

- ArduPilot Copter SITL (sitl/ArduCopter.exe), GPL-3.0 (licenses/ArduPilot-GPL-3.0.txt), unmodified build of commit %s
  source: https://github.com/ArduPilot/ardupilot/tree/%s
- Cygwin runtime libraries (sitl/cyg*.dll), LGPL-3.0-or-later (licenses/Cygwin-LGPL-3.0.txt) and GPL with runtime exceptions, source: https://cygwin.com
- Godot Engine, MIT, licenses/Godot-MIT.txt and licenses/Godot-thirdparty.txt
- People: Microsoft Rocketbox, MIT, licenses/Rocketbox-MIT.txt. Skies, surfaces, plants, things: Poly Haven and ambientCG, CC0
- Python runtime (runner/, report/), PSF License, licenses/Python.txt
- NumPy (report/), BSD-3-Clause, licenses/NumPy.txt; Pillow (report/), MIT-CMU, licenses/Pillow.txt
'''


def godot(src, *args):
    return subprocess.run([find_godot(), '--headless', '--path', src] + list(args), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)


def clean_source(tmp):
    """Copy of the files git knows, without leftovers of the working folder. Pictures of the .glb files are packed like jpg:
    Godot stores them without losses by itself, which is several times larger and looks the same."""
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    names = subprocess.run(['git', '-c', 'core.quotepath=off', 'ls-files', '-co', '--exclude-standard', 'sim'], cwd=ROOT,
                           stdout=subprocess.PIPE, check=True).stdout.decode('utf-8').split('\n')
    for n in filter(None, names):
        os.makedirs(os.path.dirname(os.path.join(tmp, n)), exist_ok=True)
        shutil.copy2(os.path.join(ROOT, n), os.path.join(tmp, n))
    src = os.path.join(tmp, 'sim')
    godot(src, '--import')
    models = os.path.join(src, 'assets/models')
    for n in os.listdir(models):
        if n.endswith(('.jpg.import', '.png.import')):
            p = os.path.join(models, n)
            t = open(p, encoding='utf-8').read()
            t = re.sub(r'compress/mode=\d+', 'compress/mode=1', t)
            t = re.sub(r'compress/lossy_quality=[\d.]+', 'compress/lossy_quality=0.9', t)
            t = re.sub(r'detect_3d/compress_to=\d+', 'detect_3d/compress_to=0', t)
            with open(p, 'w', encoding='utf-8', newline='\n') as f:
                f.write(t)
    godot(src, '--import')
    return src


def main():
    kw = dict(a.split('=', 1) for a in sys.argv[1:])
    tpl = kw.get('template') or os.path.join(os.environ['APPDATA'], 'Godot/export_templates/4.7.stable/windows_release_x86_64.exe')
    sitl = os.path.join(ROOT, kw.get('sitl', '../tools/sitl'))
    ver = re.search(r'config/version="(.+?)"', open(os.path.join(ROOT, 'sim/project.godot'), encoding='utf-8').read()).group(1)
    name = 'Aeronautica-%s-win64' % ver
    build = os.path.join(ROOT, 'build')
    out = os.path.join(build, name)
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(out)

    src = clean_source(os.path.join(build, '_src'))
    with open(os.path.join(src, 'export_presets.cfg'), 'w', encoding='utf-8') as f:
        f.write(PRESET % tpl.replace('\\', '/'))
    r = godot(src, '--export-release', 'win', os.path.join(out, 'Aeronautica.exe'))
    shutil.rmtree(os.path.dirname(src))
    if r.returncode or not os.path.exists(os.path.join(out, 'Aeronautica.exe')):
        sys.exit('export failed\n' + r.stdout.decode('utf-8', 'replace'))

    tmp = os.path.join(build, '_pyi')
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--log-level', 'ERROR', '--onedir', '--console', '--name', 'sitl_runner',
                    '--distpath', tmp, '--workpath', os.path.join(tmp, 'work'), '--specpath', tmp, os.path.join(ROOT, 'py/sitl_runner.py')], check=True)
    shutil.move(os.path.join(tmp, 'sitl_runner'), os.path.join(out, 'runner'))
    subprocess.run([sys.executable, '-m', 'PyInstaller', '--noconfirm', '--log-level', 'ERROR', '--onedir', '--noconsole', '--name', 'report',
                    '--paths', os.path.join(ROOT, 'py'), '--distpath', tmp, '--workpath', os.path.join(tmp, 'work2'), '--specpath', tmp]
                   + [x for m in EXTRA for x in ('--exclude-module', m)] + [os.path.join(ROOT, 'py/report.py')], check=True)
    shutil.move(os.path.join(tmp, 'report'), os.path.join(out, 'report'))
    shutil.rmtree(tmp)

    os.makedirs(os.path.join(out, 'sitl'))
    for f in os.listdir(sitl):
        if f == 'ArduCopter.exe' or f.endswith('.dll'):
            shutil.copy2(os.path.join(sitl, f), os.path.join(out, 'sitl', f))
    commit = open(os.path.join(sitl, 'git.txt'), encoding='utf-8').read().split()[1]
    os.makedirs(os.path.join(out, 'configs/params'))
    shutil.copy2(os.path.join(ROOT, 'configs/params/copter.parm'), os.path.join(out, 'configs/params'))
    shutil.copytree(os.path.join(ROOT, 'configs/missions'), os.path.join(out, 'configs/missions'))
    shutil.copytree(os.path.join(ROOT, 'licenses'), os.path.join(out, 'licenses'))
    shutil.copy2(os.path.join(sys.base_prefix, 'LICENSE.txt'), os.path.join(out, 'licenses/Python.txt'))
    for lib in ('NumPy', 'Pillow'):
        lic = next(f for f in importlib.metadata.files(lib.lower()) if 'dist-info' in str(f) and f.name.startswith('LICENSE'))
        shutil.copy2(str(lic.locate()), os.path.join(out, 'licenses', lib + '.txt'))
    shutil.copy2(os.path.join(ROOT, 'LICENSE.md'), out)
    with open(os.path.join(out, 'configs/local.json'), 'w', encoding='utf-8') as f:
        json.dump({'runner': 'runner/sitl_runner.exe', 'sitl_dir': 'sitl', 'report': 'report/report.exe', 'test_build': True}, f, indent=1)
    for fn, t in (('ПРОЧТИ.txt', README % ver), ('THIRD_PARTY.txt', NOTICE % (commit, commit))):
        with open(os.path.join(out, fn), 'w', encoding='utf-8-sig', newline='\r\n') as f:
            f.write(t)
    z = shutil.make_archive(out, 'zip', build, name)
    print('%s  %.0f MB' % (z, os.path.getsize(z) / 1e6))


if __name__ == '__main__':
    main()
