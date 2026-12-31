# Meshy → STL

![Meshy → STL](docs/screenshot.png)

Короткое видео (55 с, вертикальное): [docs/shorts.mp4](docs/shorts.mp4)

**Meshy → STL** — Windows-программа для расшифровки моделей Meshy (`.meshy`) в STL, OBJ и PLY и подготовки их к печати на Bambu Lab P1S.

Сайт программы: https://nsmykh70-creator.github.io/MeshySTL/

Скачать: [MeshySTL.exe](https://github.com/nsmykh70-creator/MeshySTL/releases/latest/download/MeshySTL.exe)

Пошаговое руководство: [GUIDE.md](GUIDE.md)

Темы: Meshy, Meshy AI, `.meshy`, STL, 3D-печать, Bambu Lab P1S, Bambu Studio, OrcaSlicer, PrusaSlicer, Windows.

## Возможности

- Поиск моделей `model.meshy` в кеше браузеров (Chrome, Chromium, Edge, Brave, Opera, Vivaldi, Yandex) по сигнатуре `MESHY.AI`.
- Скачивание модели по прямой ссылке `assets.meshy.ai/.../model.meshy`.
- Расшифровка `.meshy` и сохранение в STL, OBJ или PLY.
- Плавный 3D-предпросмотр: поворот мышкой, вращение, пауза, сброс вида.
- Подставка: круглая, квадратная, овальная, четырёхугольная или «Нет»; размер, толщина и цвет настраиваются.
- Проверка пригодности модели для печати.
- Настройки принтера: Bambu Lab P1S, X1C, Ender 3, Anycubic Kobra, Prusa i3 MK3S, CR-10 или свой размер стола.
- Модель ставится на Z=0 и центрируется по XY. Максимальный размер по умолчанию — 230 мм.
- Тёмная и светлая тема, 5 языков: русский, English, Français, Español, 中文.
- Настройки сохраняются в `%APPDATA%\MeshySTL\settings.json`.

## Скачать

Готовый файл: [MeshySTL.exe](https://github.com/nsmykh70-creator/MeshySTL/releases/latest/download/MeshySTL.exe)

Файл один — запуск двойным щелчком, установка не нужна.

## Запуск из исходников

Нужны Python 3.10+ (`tkinter`, `Pillow`, `numpy`) и Node.js.

```bash
pip install pillow numpy
python app.py
```

Для запуска из исходников положите `node.exe` в `vendor\` или установите Node.js в систему.

## Сборка exe

```bash
python -m PyInstaller --noconfirm --onefile --windowed --name MeshySTL ^
  --icon "assets/app.ico" --add-data "vendor;vendor" --add-data "assets;assets" ^
  --exclude-module matplotlib --exclude-module scipy --exclude-module pandas app.py
```

Файлы `vendor\decrypt.mjs`, `vendor\mesh_loader.js`, `vendor\mesh_loader.wasm` — загрузчик Meshy. `vendor\node.exe` в репозиторий не входит: он встроен в готовый exe.

## Выпуск новой версии

Тег `v*` запускает сборку на GitHub Actions (`.github/workflows/release.yml`): workflow ставит Python, скачивает `node.exe` в `vendor`, собирает `MeshySTL.exe`, проверяет его через `--selftest` и сам прикрепляет exe к релизу тега.

```bash
git tag v1.0.1
git push origin v1.0.1
```

## Файлы

| Файл | Назначение |
| --- | --- |
| `app.py` | Окно программы, 5 языков, темы, настройки |
| `meshy_decrypt.py` | Расшифровка `.meshy` и сохранение в STL/OBJ/PLY |
| `glb_io.py` | Разбор GLB, подставка, проверка печати, запись STL/OBJ/PLY |
| `preview.py` | 3D-предпросмотр |
| `cache_scan.py` | Поиск моделей в кеше браузеров |
| `docs/` | Сайт программы (GitHub Pages) |
| `docs/shorts.mp4` | Короткое видео о программе (Shorts) |
| `SHORTS.md` | Сценарий короткого видео |
| `assets/app.ico`, `assets/app.png` | Иконка программы |

## English

**Meshy → STL** converts Meshy `.meshy` models to STL, OBJ and PLY and prepares them for printing on a Bambu Lab P1S.

- Finds `model.meshy` files in browser caches (Chrome, Chromium, Edge, Brave, Opera, Vivaldi, Yandex) or downloads them by link.
- Smooth 3D preview with rotation, mouse drag and reset view.
- Base: round, square, oval, quadrilateral or none; size, thickness and colour are adjustable.
- Printability check and printer presets (Bambu Lab P1S/X1C, Ender 3, and more).
- Dark and light theme, 5 languages, saved settings.

Short video (55 s, vertical): [docs/shorts.mp4](docs/shorts.mp4)

Site: https://nsmykh70-creator.github.io/MeshySTL/

Download: [MeshySTL.exe](https://github.com/nsmykh70-creator/MeshySTL/releases/latest/download/MeshySTL.exe)
