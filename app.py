"""Meshy STL — find Meshy models in Chrome cache (by size) or by link, preview, save as STL."""
import json
import os
import queue
import shutil
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

# One BLAS thread keeps numpy import stable on PCs with little free memory
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import cache_scan
import meshy_decrypt

try:
    from PIL import Image, ImageTk
except Exception:  # pragma: no cover
    Image = None
    ImageTk = None

APP_TITLE = "Meshy → STL"
BASE_PREVIEW = (640, 520)
DEFAULT_BG_COLOR = "#f4f7fb"
DEFAULT_MODEL_COLOR = "#608ac4"
DEFAULT_YAW = 0.0
DEFAULT_PITCH = 64.0
DEFAULT_SPEED = 15.0

PRINTER_PRESETS = {
    "Bambu Lab P1S": (256, 256, 256),
    "Bambu Lab X1C": (256, 256, 256),
    "Ender 3": (220, 220, 250),
    "Ender 3 V2": (220, 220, 250),
    "Anycubic Kobra": (220, 220, 250),
    "Prusa i3 MK3S": (250, 210, 210),
    "Creality CR-10": (300, 300, 400),
    "Custom": None,
}
MAX_SPEED = 360.0
MOVE_SCALE = 0.6          # smaller frames while the model moves, then scaled up
UI_OVERHEAD_H = 470       # window height without the preview image
UI_OVERHEAD_W = 610       # window width without the preview image

LANGS = [("ru", "Русский"), ("en", "English"), ("fr", "Français"),
         ("es", "Español"), ("zh", "中文")]

LIGHT = {
    "bg": "#eef2f7", "card": "#ffffff", "field": "#ffffff", "border": "#d7dee8",
    "text": "#1f2937", "muted": "#64748b", "accent": "#2563eb", "accent_hover": "#1d4ed8",
    "accent_text": "#2563eb", "accent_fg": "#ffffff",
    "accent_disabled": "#9db8ec", "accent_disabled_fg": "#eef4ff",
    "btn": "#e2e8f0", "btn_hover": "#cfd8e3", "btn_disabled": "#eef1f5", "btn_disabled_fg": "#a0aab8",
    "danger": "#fde8e8", "danger_hover": "#fbd5d5", "danger_fg": "#b42318",
    "danger_disabled": "#f6f0f0", "danger_disabled_fg": "#c8a5a2",
    "tab": "#dde5ef", "tab_hover": "#e7edf6",
    "heading": "#e9eff7", "heading_hover": "#dde6f2",
    "sel_bg": "#dbeafe", "sel_fg": "#1e3a8a", "dot": "#16a34a",
}

DARK = {
    "bg": "#0f141b", "card": "#171e29", "field": "#0f141b", "border": "#2a3442",
    "text": "#e6ebf2", "muted": "#8b98a9", "accent": "#3b82f6", "accent_hover": "#2563eb",
    "accent_text": "#60a5fa", "accent_fg": "#ffffff",
    "accent_disabled": "#2b3a55", "accent_disabled_fg": "#7f8ea6",
    "btn": "#232d3b", "btn_hover": "#2e3a4b", "btn_disabled": "#1b222d", "btn_disabled_fg": "#55606f",
    "danger": "#3a1f22", "danger_hover": "#4a2529", "danger_fg": "#f87171",
    "danger_disabled": "#24191a", "danger_disabled_fg": "#7a5a5c",
    "tab": "#1d2633", "tab_hover": "#232d3b",
    "heading": "#1e2836", "heading_hover": "#263244",
    "sel_bg": "#1e3a5f", "sel_fg": "#dbeafe", "dot": "#22c55e",
}

THEMES = {"light": LIGHT, "dark": DARK}

STRINGS = {
    "ru": {
        "window_title": "Meshy → STL — модели Meshy из кеша Chrome или по ссылке",
        "subtitle": "Модели Meshy → предпросмотр → STL для Bambu Lab P1S",
        "theme_dark": "🌙 Тёмная тема", "theme_light": "☀ Светлая тема",
        "size_label": "Макс. размер, мм", "size_hint": "P1S: до 256 мм", "format_label": "Формат:", "bed_label": "Размер стола, мм:", "bed_hint": "стол", "printer_label": "Принтер:", "base_shape_label": "Подставка:", "base_size_label": "Размер подст., мм:", "base_none": "Нет", "base_round": "Круглая", "base_square": "Квадратная", "base_oval": "Овальная", "base_quad": "Четырёхугольная", "add_base_btn": "Добавить подставку", "base_thickness_label": "Толщина подст., мм:", "base_color_label": "Цвет подст.:", "browser_label": "Браузер:", "browser_chrome": "Chrome", "browser_chromium": "Chromium", "browser_edge": "Edge", "browser_brave": "Brave", "browser_opera": "Opera", "browser_vivaldi": "Vivaldi", "browser_yandex": "Yandex", "browser_all": "Все",
        "model_color": "Цвет модели:", "bg_color": "Фон:", "mb": "МБ",
        "tab_cache": "  Кеш Chrome  ", "tab_url": "  Ссылка  ",
        "preview_title": "Предпросмотр", "preview_empty": "Выберите модель",
        "preview_loading": "Загрузка предпросмотра…", "preview_none": "Нет предпросмотра",
        "preview_wait_url": "Скачивание…",
        "drag_hint": "Потяните мышкой — повернуть модель", "reset_view": "Сбросить вид",
        "pause": "Стоп", "start": "Пуск", "speed_label": "Скорость, °/с:",
        "scan_btn": "🔍  Найти модели в кеше Chrome",
        "scan_hint": "Нажмите кнопку поиска — программа найдёт файлы model.meshy в кеше Chrome",
        "scan_busy": "Идёт поиск в кеше Chrome…", "scan_error": "Ошибка поиска",
        "col_check": "✔", "col_name": "Файл кеша", "col_size": "Размер", "col_date": "Дата",
        "found": "Найдено моделей: {n} (сортировка по размеру)",
        "checked": "Отмечено: {n}",
        "bottom_hint": "Клик по строке — предпросмотр · галочка или пробел — выбрать",
        "convert_btn": "Сделать STL из отмеченных…", "delete_btn": "Удалить отмеченные из кеша…",
        "check_all": "Отметить все", "uncheck_all": "Снять все",
        "url_label": "Ссылка на файл model.meshy из Meshy (assets.meshy.ai/…/model.meshy?…):",
        "url_btn": "Скачать и сделать STL…", "how_title": "Как это работает",
        "how1": "1. Вставьте ссылку на model.meshy.",
        "how2": "2. Нажмите «Скачать и сделать STL…» и выберите имя файла.",
        "how3": "3. Программа скачает модель, расшифрует её и сохранит в STL.",
        "how4": "4. Размер берётся из поля «Макс. размер, мм» сверху (по умолчанию 230 мм — печать на P1S).",
        "how5": "5. Модель ставится Z=0, центр по XY — сразу в слайсер.",
        "status_ready": "Готово", "status_scanning": "Поиск моделей в кеше Chrome…",
        "status_found": "Найдено моделей в кеше: {n}", "status_scan_err": "Ошибка поиска: {e}",
        "status_loading": "Загрузка предпросмотра: {name}…",
        "status_preview": "Предпросмотр: {name}", "status_err": "Ошибка: {e}",
        "info_file": "Файл: {name}",
        "info_meta": "Профиль: {profile} · Размер: {size} · Дата: {date}",
        "info_path": "Путь: {path}",
        "url_info_file": "Файл: {name}", "url_info_stl": "STL: {path}",
        "info_tris": "Треугольников: {n}", "info_size": "Размер: {size} мм",
        "delete_confirm": "Удалить из кеша Chrome отмеченных моделей: {n}?\n\nФайлы кеша будут удалены с диска. Chrome может скачать модель снова, если открыть сайт Meshy.",
        "delete_chrome_hint": "Если Chrome сейчас открыт, часть файлов может не удалиться — закройте Chrome и повторите.",
        "status_deleting": "Удаление моделей из кеша Chrome…",
        "deleted": "Удалено файлов из кеша: {n}", "delete_failed": "Не удалось удалить:",
        "status_deleted_err": "Удалено: {d}, ошибок: {e}",
        "print_check_btn": "Проверить печать", "status_checking": "Проверка пригодности для печати…", "print_ok": "Модель готова к печати: дефектов не найдено.", "print_degenerate": "Вырожденные треугольники: {n}", "print_flipped": "Возможны вывернутые нормали.", "print_thin": "Слишком тонкие элементы: {v} мм", "print_issues": "Обнаружены проблемы:\n{issues}",
        "status_saving": "Сохранение STL…",
        "status_processing": "Обработка {n} из {total}: {name}…",
        "saved": "Сохранено файлов: {n}", "errors_list": "Ошибки:",
        "saved_line": "{name} — {tris} треуг., {size} мм",
        "msg_need_one": "Отметьте хотя бы одну модель галочкой.",
        "msg_size_err": "Максимальный размер должен быть числом больше 0",
        "msg_url_bad": "Вставьте ссылку, начинающуюся с https://",
        "dlg_save_stl": "Сохранить STL как", "dlg_stl_type": "STL модель",
        "dlg_choose_dir": "Куда сохранить STL-файлы",
        "status_downloading": "Скачивание модели по ссылке…",
        "status_decrypt": "Расшифровка и сохранение STL…",
        "msg_done": "Готово: {path} — {tris} треуг., {size} мм",
    },
    "en": {
        "window_title": "Meshy → STL — Meshy models from Chrome cache or by link",
        "subtitle": "Meshy models → preview → STL for Bambu Lab P1S",
        "theme_dark": "🌙 Dark theme", "theme_light": "☀ Light theme",
        "size_label": "Max size, mm", "size_hint": "P1S: up to 256 mm", "format_label": "Format:", "bed_label": "Bed size, mm:", "bed_hint": "bed", "printer_label": "Printer:", "base_shape_label": "Base:", "base_size_label": "Base size, mm:", "base_none": "None", "base_round": "Round", "base_square": "Square", "base_oval": "Oval", "base_quad": "Quadrilateral", "add_base_btn": "Add base", "base_thickness_label": "Base thickness, mm:", "base_color_label": "Base color:", "browser_label": "Browser:", "browser_chrome": "Chrome", "browser_chromium": "Chromium", "browser_edge": "Edge", "browser_brave": "Brave", "browser_opera": "Opera", "browser_vivaldi": "Vivaldi", "browser_yandex": "Yandex", "browser_all": "All",
        "model_color": "Model color:", "bg_color": "Background:", "mb": "MB",
        "tab_cache": "  Chrome cache  ", "tab_url": "  Link  ",
        "preview_title": "Preview", "preview_empty": "Select a model",
        "preview_loading": "Loading preview…", "preview_none": "No preview",
        "preview_wait_url": "Downloading…",
        "drag_hint": "Drag with the mouse to rotate the model", "reset_view": "Reset view",
        "pause": "Stop", "start": "Start", "speed_label": "Speed, °/s:",
        "scan_btn": "🔍  Find models in Chrome cache",
        "scan_hint": "Press search — the program will find model.meshy files in the Chrome cache",
        "scan_busy": "Searching the Chrome cache…", "scan_error": "Search error",
        "col_check": "✔", "col_name": "Cache file", "col_size": "Size", "col_date": "Date",
        "found": "Models found: {n} (sorted by size)",
        "checked": "Checked: {n}",
        "bottom_hint": "Click a row — preview · checkbox or space — select",
        "convert_btn": "Make STL from checked…", "delete_btn": "Delete checked from cache…",
        "check_all": "Check all", "uncheck_all": "Uncheck all",
        "url_label": "Link to a model.meshy file from Meshy (assets.meshy.ai/…/model.meshy?…):",
        "url_btn": "Download and make STL…", "how_title": "How it works",
        "how1": "1. Paste a link to model.meshy.",
        "how2": "2. Press «Download and make STL…» and choose a file name.",
        "how3": "3. The program downloads the model, decrypts it and saves it as STL.",
        "how4": "4. The size comes from «Max size, mm» at the top (230 mm by default — P1S printing).",
        "how5": "5. The model is placed at Z=0, centered on XY — ready for the slicer.",
        "status_ready": "Ready", "status_scanning": "Searching models in the Chrome cache…",
        "status_found": "Models found in cache: {n}", "status_scan_err": "Search error: {e}",
        "status_loading": "Loading preview: {name}…",
        "status_preview": "Preview: {name}", "status_err": "Error: {e}",
        "info_file": "File: {name}",
        "info_meta": "Profile: {profile} · Size: {size} · Date: {date}",
        "info_path": "Path: {path}",
        "url_info_file": "File: {name}", "url_info_stl": "STL: {path}",
        "info_tris": "Triangles: {n}", "info_size": "Size: {size} mm",
        "delete_confirm": "Delete {n} checked models from the Chrome cache?\n\nThe cache files will be removed from disk. Chrome may download a model again if you open the Meshy site.",
        "delete_chrome_hint": "If Chrome is open now, some files may not be deleted — close Chrome and try again.",
        "status_deleting": "Deleting models from the Chrome cache…",
        "deleted": "Cache files deleted: {n}", "delete_failed": "Could not delete:",
        "status_deleted_err": "Deleted: {d}, errors: {e}",
        "print_check_btn": "Check print", "status_checking": "Checking printability…", "print_ok": "Model is print-ready: no issues found.", "print_degenerate": "Degenerate triangles: {n}", "print_flipped": "Possible flipped normals.", "print_thin": "Thin elements: {v} mm", "print_issues": "Issues found:\n{issues}",
        "status_saving": "Saving STL…",
        "status_processing": "Processing {n} of {total}: {name}…",
        "saved": "Files saved: {n}", "errors_list": "Errors:",
        "saved_line": "{name} — {tris} tris, {size} mm",
        "msg_need_one": "Check at least one model.",
        "msg_size_err": "Max size must be a number greater than 0",
        "msg_url_bad": "Paste a link that starts with https://",
        "dlg_save_stl": "Save STL as", "dlg_stl_type": "STL model",
        "dlg_choose_dir": "Where to save STL files",
        "status_downloading": "Downloading model from link…",
        "status_decrypt": "Decrypting and saving STL…",
        "msg_done": "Done: {path} — {tris} tris, {size} mm",
    },
    "fr": {
        "window_title": "Meshy → STL — modèles Meshy depuis le cache Chrome ou par lien",
        "subtitle": "Modèles Meshy → aperçu → STL pour Bambu Lab P1S",
        "theme_dark": "🌙 Thème sombre", "theme_light": "☀ Thème clair",
        "size_label": "Taille max, mm", "size_hint": "P1S : jusqu'à 256 mm", "format_label": "Format:", "bed_label": "Taille du plateau, mm:", "bed_hint": "plateau", "printer_label": "Imprimante:", "base_shape_label": "Base:", "base_size_label": "Taille base, mm:", "base_none": "Aucune", "base_round": "Ronde", "base_square": "Carrée", "base_oval": "Ovale", "base_quad": "Quadrilatère", "add_base_btn": "Ajouter une base", "base_thickness_label": "Épaisseur base, mm:", "base_color_label": "Couleur base:", "browser_label": "Navigateur:", "browser_chrome": "Chrome", "browser_chromium": "Chromium", "browser_edge": "Edge", "browser_brave": "Brave", "browser_opera": "Opera", "browser_vivaldi": "Vivaldi", "browser_yandex": "Yandex", "browser_all": "Tous",
        "model_color": "Couleur du modèle :", "bg_color": "Fond :", "mb": "Mo",
        "tab_cache": "  Cache Chrome  ", "tab_url": "  Lien  ",
        "preview_title": "Aperçu", "preview_empty": "Sélectionnez un modèle",
        "preview_loading": "Chargement de l'aperçu…", "preview_none": "Pas d'aperçu",
        "preview_wait_url": "Téléchargement…",
        "drag_hint": "Glissez à la souris pour tourner le modèle", "reset_view": "Vue d'origine",
        "pause": "Arrêt", "start": "Marche", "speed_label": "Vitesse, °/s :",
        "scan_btn": "🔍  Chercher dans le cache Chrome",
        "scan_hint": "Appuyez sur chercher — le programme trouvera les fichiers model.meshy du cache Chrome",
        "scan_busy": "Recherche dans le cache Chrome…", "scan_error": "Erreur de recherche",
        "col_check": "✔", "col_name": "Fichier du cache", "col_size": "Taille", "col_date": "Date",
        "found": "Modèles trouvés : {n} (triés par taille)",
        "checked": "Cochés : {n}",
        "bottom_hint": "Clic sur une ligne — aperçu · case ou espace — choisir",
        "convert_btn": "Créer STL des cochés…", "delete_btn": "Supprimer du cache les cochés…",
        "check_all": "Tout cocher", "uncheck_all": "Tout décocher",
        "url_label": "Lien vers un fichier model.meshy de Meshy (assets.meshy.ai/…/model.meshy?…):",
        "url_btn": "Télécharger et créer STL…", "how_title": "Comment ça marche",
        "how1": "1. Collez un lien vers model.meshy.",
        "how2": "2. Appuyez sur « Télécharger et créer STL… » et choisissez un nom.",
        "how3": "3. Le programme télécharge le modèle, le déchiffre et l'enregistre en STL.",
        "how4": "4. La taille vient du champ « Taille max, mm » en haut (230 mm par défaut — impression P1S).",
        "how5": "5. Le modèle est posé à Z=0, centré en XY — prêt pour le slicer.",
        "status_ready": "Prêt", "status_scanning": "Recherche des modèles dans le cache Chrome…",
        "status_found": "Modèles trouvés dans le cache : {n}", "status_scan_err": "Erreur de recherche : {e}",
        "status_loading": "Chargement de l'aperçu : {name}…",
        "status_preview": "Aperçu : {name}", "status_err": "Erreur : {e}",
        "info_file": "Fichier : {name}",
        "info_meta": "Profil : {profile} · Taille : {size} · Date : {date}",
        "info_path": "Chemin : {path}",
        "url_info_file": "Fichier : {name}", "url_info_stl": "STL : {path}",
        "info_tris": "Triangles : {n}", "info_size": "Taille : {size} mm",
        "delete_confirm": "Supprimer du cache Chrome {n} modèles cochés ?\n\nLes fichiers du cache seront effacés du disque. Chrome peut retélécharger un modèle si vous ouvrez le site Meshy.",
        "delete_chrome_hint": "Si Chrome est ouvert, certains fichiers peuvent ne pas être supprimés — fermez Chrome et réessayez.",
        "status_deleting": "Suppression des modèles du cache Chrome…",
        "deleted": "Fichiers supprimés du cache : {n}", "delete_failed": "Suppression impossible :",
        "status_deleted_err": "Supprimés : {d}, erreurs : {e}",
        "print_check_btn": "Vérifier impression", "status_checking": "Vérification imprimabilité…", "print_ok": "Modèle prêt à imprimer: aucun problème.", "print_degenerate": "Triangles dégénérés: {n}", "print_flipped": "Normales possiblement inversées.", "print_thin": "Éléments fins: {v} mm", "print_issues": "Problèmes trouvés:\n{issues}",
        "status_saving": "Enregistrement des STL…",
        "status_processing": "Traitement {n} sur {total} : {name}…",
        "saved": "Fichiers enregistrés : {n}", "errors_list": "Erreurs :",
        "saved_line": "{name} — {tris} tri., {size} mm",
        "msg_need_one": "Cochez au moins un modèle.",
        "msg_size_err": "La taille max doit être un nombre supérieur à 0",
        "msg_url_bad": "Collez un lien qui commence par https://",
        "dlg_save_stl": "Enregistrer le STL sous", "dlg_stl_type": "Modèle STL",
        "dlg_choose_dir": "Où enregistrer les fichiers STL",
        "status_downloading": "Téléchargement du modèle par le lien…",
        "status_decrypt": "Déchiffrement et enregistrement du STL…",
        "msg_done": "Terminé : {path} — {tris} tri., {size} mm",
    },
    "es": {
        "window_title": "Meshy → STL — modelos de Meshy desde la caché de Chrome o por enlace",
        "subtitle": "Modelos de Meshy → vista previa → STL para Bambu Lab P1S",
        "theme_dark": "🌙 Tema oscuro", "theme_light": "☀ Tema claro",
        "size_label": "Tamaño máx., mm", "size_hint": "P1S: hasta 256 mm", "format_label": "Formato:", "bed_label": "Tamaño de la cama, mm:", "bed_hint": "cama", "printer_label": "Impresora:", "base_shape_label": "Base:", "base_size_label": "Tamaño base, mm:", "base_none": "Ninguna", "base_round": "Redonda", "base_square": "Cuadrada", "base_oval": "Ovalada", "base_quad": "Cuadrilátero", "add_base_btn": "Añadir base", "base_thickness_label": "Grosor base, mm:", "base_color_label": "Color base:", "browser_label": "Navegador:", "browser_chrome": "Chrome", "browser_chromium": "Chromium", "browser_edge": "Edge", "browser_brave": "Brave", "browser_opera": "Opera", "browser_vivaldi": "Vivaldi", "browser_yandex": "Yandex", "browser_all": "Todos",
        "model_color": "Color del modelo:", "bg_color": "Fondo:", "mb": "MB",
        "tab_cache": "  Caché de Chrome  ", "tab_url": "  Enlace  ",
        "preview_title": "Vista previa", "preview_empty": "Seleccione un modelo",
        "preview_loading": "Cargando la vista previa…", "preview_none": "Sin vista previa",
        "preview_wait_url": "Descargando…",
        "drag_hint": "Arrastre con el ratón para girar el modelo", "reset_view": "Vista original",
        "pause": "Parar", "start": "Marcha", "speed_label": "Velocidad, °/s:",
        "scan_btn": "🔍  Buscar en la caché de Chrome",
        "scan_hint": "Pulse buscar — el programa encontrará archivos model.meshy en la caché de Chrome",
        "scan_busy": "Buscando en la caché de Chrome…", "scan_error": "Error de búsqueda",
        "col_check": "✔", "col_name": "Archivo de caché", "col_size": "Tamaño", "col_date": "Fecha",
        "found": "Modelos encontrados: {n} (ordenados por tamaño)",
        "checked": "Marcados: {n}",
        "bottom_hint": "Clic en una fila — vista previa · casilla o espacio — elegir",
        "convert_btn": "Crear STL de los marcados…", "delete_btn": "Borrar del caché los marcados…",
        "check_all": "Marcar todo", "uncheck_all": "Desmarcar todo",
        "url_label": "Enlace a un archivo model.meshy de Meshy (assets.meshy.ai/…/model.meshy?…):",
        "url_btn": "Descargar y crear STL…", "how_title": "Cómo funciona",
        "how1": "1. Pegue un enlace a model.meshy.",
        "how2": "2. Pulse «Descargar y crear STL…» y elija un nombre de archivo.",
        "how3": "3. El programa descarga el modelo, lo descifra y lo guarda en STL.",
        "how4": "4. El tamaño viene del campo «Tamaño máx., mm» de arriba (230 mm por defecto — impresión en P1S).",
        "how5": "5. El modelo queda en Z=0, centrado en XY — listo para el slicer.",
        "status_ready": "Listo", "status_scanning": "Buscando modelos en la caché de Chrome…",
        "status_found": "Modelos encontrados en la caché: {n}", "status_scan_err": "Error de búsqueda: {e}",
        "status_loading": "Cargando la vista previa: {name}…",
        "status_preview": "Vista previa: {name}", "status_err": "Error: {e}",
        "info_file": "Archivo: {name}",
        "info_meta": "Perfil: {profile} · Tamaño: {size} · Fecha: {date}",
        "info_path": "Ruta: {path}",
        "url_info_file": "Archivo: {name}", "url_info_stl": "STL: {path}",
        "info_tris": "Triángulos: {n}", "info_size": "Tamaño: {size} mm",
        "delete_confirm": "¿Borrar de la caché de Chrome {n} modelos marcados?\n\nLos archivos de caché se borrarán del disco. Chrome puede descargar el modelo otra vez si abre el sitio Meshy.",
        "delete_chrome_hint": "Si Chrome está abierto, algunos archivos pueden no borrarse — cierre Chrome y repita.",
        "status_deleting": "Borrando modelos de la caché de Chrome…",
        "deleted": "Archivos borrados de la caché: {n}", "delete_failed": "No se pudo borrar:",
        "status_deleted_err": "Borrados: {d}, errores: {e}",
        "print_check_btn": "Verificar impresión", "status_checking": "Verificación de imprimibilidad…", "print_ok": "El modelo está listo para imprimir: sin problemas.", "print_degenerate": "Triángulos degenerados: {n}", "print_flipped": "Normales posiblemente invertidas.", "print_thin": "Elementos finos: {v} mm", "print_issues": "Problemas encontrados:\n{issues}",
        "status_saving": "Guardando STL…",
        "status_processing": "Procesando {n} de {total}: {name}…",
        "saved": "Archivos guardados: {n}", "errors_list": "Errores:",
        "saved_line": "{name} — {tris} tri., {size} mm",
        "msg_need_one": "Marque al menos un modelo.",
        "msg_size_err": "El tamaño máximo debe ser un número mayor que 0",
        "msg_url_bad": "Pegue un enlace que empiece por https://",
        "dlg_save_stl": "Guardar STL como", "dlg_stl_type": "Modelo STL",
        "dlg_choose_dir": "Dónde guardar los archivos STL",
        "status_downloading": "Descargando el modelo del enlace…",
        "status_decrypt": "Descifrando y guardando el STL…",
        "msg_done": "Listo: {path} — {tris} tri., {size} mm",
    },
    "zh": {
        "window_title": "Meshy → STL — 从 Chrome 缓存或链接读取 Meshy 模型",
        "subtitle": "Meshy 模型 → 预览 → Bambu Lab P1S 用 STL",
        "theme_dark": "🌙 深色主题", "theme_light": "☀ 浅色主题",
        "size_label": "最大尺寸，毫米", "size_hint": "P1S：最多 256 毫米", "format_label": "格式:", "bed_label": "平台尺寸，毫米：", "bed_hint": "平台", "printer_label": "打印机:", "base_shape_label": "底座:", "base_size_label": "底座大小，毫米:", "base_none": "无", "base_round": "圆形", "base_square": "方形", "base_oval": "椭圆形", "base_quad": "四边形", "add_base_btn": "添加底座", "base_thickness_label": "底座厚度，毫米:", "base_color_label": "底座颜色:", "browser_label": "浏览器:", "browser_chrome": "Chrome", "browser_chromium": "Chromium", "browser_edge": "Edge", "browser_brave": "Brave", "browser_opera": "Opera", "browser_vivaldi": "Vivaldi", "browser_yandex": "Yandex", "browser_all": "全部",
        "model_color": "模型颜色：", "bg_color": "背景：", "mb": "MB",
        "tab_cache": "  Chrome 缓存  ", "tab_url": "  链接  ",
        "preview_title": "预览", "preview_empty": "请选择模型",
        "preview_loading": "正在加载预览…", "preview_none": "没有预览",
        "preview_wait_url": "正在下载…",
        "drag_hint": "按住鼠标拖动可旋转模型", "reset_view": "恢复视角",
        "pause": "停止", "start": "开始", "speed_label": "速度，度/秒：",
        "scan_btn": "🔍  在 Chrome 缓存中查找模型",
        "scan_hint": "点击查找 — 程序会在 Chrome 缓存中查找 model.meshy 文件",
        "scan_busy": "正在搜索 Chrome 缓存…", "scan_error": "搜索出错",
        "col_check": "✔", "col_name": "缓存文件", "col_size": "大小", "col_date": "日期",
        "found": "找到模型：{n}（按大小排序）",
        "checked": "已选：{n}",
        "bottom_hint": "点击行 — 预览 · 勾选框或空格 — 选择",
        "convert_btn": "把已选生成 STL…", "delete_btn": "从缓存删除已选…",
        "check_all": "全选", "uncheck_all": "全不选",
        "url_label": "Meshy 的 model.meshy 文件链接（assets.meshy.ai/…/model.meshy?…）：",
        "url_btn": "下载并生成 STL…", "how_title": "使用步骤",
        "how1": "1. 粘贴 model.meshy 链接。",
        "how2": "2. 点击「下载并生成 STL…」并选择文件名。",
        "how3": "3. 程序会下载模型、解密并保存为 STL。",
        "how4": "4. 尺寸取自上方「最大尺寸，毫米」（默认 230 毫米 — 适合 P1S 打印）。",
        "how5": "5. 模型放在 Z=0、XY 居中 — 可直接切片。",
        "status_ready": "就绪", "status_scanning": "正在 Chrome 缓存中搜索模型…",
        "status_found": "缓存中找到模型：{n}", "status_scan_err": "搜索出错：{e}",
        "status_loading": "正在加载预览：{name}…",
        "status_preview": "预览：{name}", "status_err": "错误：{e}",
        "info_file": "文件：{name}",
        "info_meta": "配置：{profile} · 大小：{size} · 日期：{date}",
        "info_path": "路径：{path}",
        "url_info_file": "文件：{name}", "url_info_stl": "STL：{path}",
        "info_tris": "三角形：{n}", "info_size": "尺寸：{size} 毫米",
        "delete_confirm": "从 Chrome 缓存删除已选的 {n} 个模型？\n\n缓存文件会从磁盘删除。打开 Meshy 网站后 Chrome 可能再次下载模型。",
        "delete_chrome_hint": "如果 Chrome 正在运行，部分文件可能无法删除 — 请关闭 Chrome 后重试。",
        "status_deleting": "正在从 Chrome 缓存删除模型…",
        "deleted": "已从缓存删除文件：{n}", "delete_failed": "无法删除：",
        "status_deleted_err": "已删除：{d}，错误：{e}",
        "print_check_btn": "检查打印", "status_checking": "检查可打印性…", "print_ok": "模型可打印：未发现问题。", "print_degenerate": "退化三角形: {n}", "print_flipped": "可能有翻转法线。", "print_thin": "薄元素: {v} 毫米", "print_issues": "发现问题:\n{issues}",
        "status_saving": "正在保存 STL…",
        "status_processing": "处理 {n}/{total}：{name}…",
        "saved": "已保存文件：{n}", "errors_list": "错误：",
        "saved_line": "{name} — {tris} 个三角形，{size} 毫米",
        "msg_need_one": "请至少勾选一个模型。",
        "msg_size_err": "最大尺寸必须是大于 0 的数字",
        "msg_url_bad": "请粘贴以 https:// 开头的链接",
        "dlg_save_stl": "STL 保存为", "dlg_stl_type": "STL 模型",
        "dlg_choose_dir": "STL 文件保存位置",
        "status_downloading": "正在从链接下载模型…",
        "status_decrypt": "正在解密并保存 STL…",
        "msg_done": "完成：{path} — {tris} 个三角形，{size} 毫米",
    },
}


def app_icon_path():
    """Path to the window/taskbar icon (inside the exe bundle or next to the source)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        p = os.path.join(sys._MEIPASS, "assets", "app.ico")
        if os.path.isfile(p):
            return p
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "app.ico")


def settings_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "MeshySTL")


def settings_path():
    return os.path.join(settings_dir(), "settings.json")


def load_settings():
    """Read saved colors, language and theme. Falls back to defaults on any error."""
    prefs = {"bg": DEFAULT_BG_COLOR, "model": DEFAULT_MODEL_COLOR, "lang": "en", "theme": "light", "rotation_speed": DEFAULT_SPEED, "rotation_paused": False, "bed_size": 256, "printer": "Bambu Lab P1S", "base_shape": "round", "base_size": 20, "base_thickness": 2, "base_color": DEFAULT_MODEL_COLOR, "browser": "chrome"}
    try:
        with open(settings_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return prefs
    if not isinstance(data, dict):
        return prefs
    for key in ("bg", "model"):
        value = data.get(key)
        if isinstance(value, str) and len(value) == 7 and value.startswith("#"):
            try:
                int(value[1:], 16)
            except ValueError:
                continue
            prefs[key] = value
    if data.get("lang") in STRINGS:
        prefs["lang"] = data["lang"]
    if data.get("theme") in THEMES:
        prefs["theme"] = data["theme"]
    if data.get("rotation_speed") and isinstance(data["rotation_speed"], (int, float)):
        prefs["rotation_speed"] = data["rotation_speed"]
    if data.get("rotation_paused") is not None:
        prefs["rotation_paused"] = bool(data["rotation_paused"])
    if data.get("printer") in PRINTER_PRESETS:
        prefs["printer"] = data["printer"]
        preset = PRINTER_PRESETS[data["printer"]]
        if preset is not None:
            prefs["bed_size"] = preset[0]
    if data.get("bed_size") and isinstance(data["bed_size"], (int, float)):
        prefs["bed_size"] = data["bed_size"]
    if data.get("base_shape") in ("none", "round", "square", "oval", "quad"):
        prefs["base_shape"] = data["base_shape"]
    if data.get("base_size") and isinstance(data["base_size"], (int, float)):
        prefs["base_size"] = data["base_size"]
    if data.get("base_thickness") and isinstance(data["base_thickness"], (int, float)):
        prefs["base_thickness"] = data["base_thickness"]
    val = data.get("base_color")
    if isinstance(val, str) and len(val) == 7 and val.startswith("#"):
        try:
            int(val[1:], 16)
            prefs["base_color"] = val
        except ValueError:
            pass
    if data.get("browser") in ("chrome", "chromium", "edge", "brave", "opera", "vivaldi", "yandex", "all"):
        prefs["browser"] = data["browser"]
    return prefs


def save_settings(prefs):
    """Write preferences to settings.json. Errors are ignored: saving must not break the app."""
    try:
        os.makedirs(settings_dir(), exist_ok=True)
        payload = {k: prefs[k] for k in ("bg", "model", "lang", "theme", "rotation_speed", "rotation_paused", "bed_size", "printer", "base_shape", "base_size", "base_thickness", "base_color", "browser") if k in prefs}
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        return True
    except Exception:
        return False


def fmt_size(size_mm):
    return "%.1f×%.1f×%.1f" % tuple(size_mm)


def text_on(color):
    """Dark or light text color that reads well on the given background color."""
    c = color.lstrip("#")
    r, g, b = int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)
    return "#1f2937" if 0.299 * r + 0.587 * g + 0.114 * b > 140 else "#e6ebf2"


def preview_size_for_screen(screen_w, screen_h):
    """Preview image size that keeps the whole window on the screen."""
    scale = min(1.0, (screen_h * 0.90 - UI_OVERHEAD_H) / BASE_PREVIEW[1],
                (screen_w * 0.94 - UI_OVERHEAD_W) / BASE_PREVIEW[0])
    scale = max(scale, 0.40)
    return (int(BASE_PREVIEW[0] * scale) // 2 * 2, int(BASE_PREVIEW[1] * scale) // 2 * 2)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        prefs = load_settings()
        self.colors = {"bg": prefs["bg"], "model": prefs["model"], "base": prefs.get("base_color", prefs["model"])}
        self.lang = prefs["lang"]
        self.theme_name = prefs["theme"]
        self.pal = THEMES[self.theme_name]
        self.font_family = "Microsoft YaHei UI" if self.lang == "zh" else "Segoe UI"
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        self.preview_size = preview_size_for_screen(screen_w, screen_h)
        self.move_size = (max(200, int(self.preview_size[0] * MOVE_SCALE) // 2 * 2),
                          max(160, int(self.preview_size[1] * MOVE_SCALE) // 2 * 2))
        self.screen = (screen_w, screen_h)
        try:
            self.tk.call("tk", "scaling", 1.25)
        except Exception:
            pass
        self.items = []            # found cache models
        self.checked = set()       # indexes
        self.models = {}           # hash -> PreviewModel
        self.preview_queue = queue.Queue()
        self.preview_token = 0
        self.anim_tokens = {"cache": 0, "url": 0}
        self.views = {
            "cache": {"label": None, "yaw": DEFAULT_YAW, "pitch": DEFAULT_PITCH, "drag": None},
            "url": {"label": None, "yaw": DEFAULT_YAW, "pitch": DEFAULT_PITCH, "drag": None},
        }
        self.busy = False
        self.status_text = ""
        self._status_base = ""
        self.selected = None
        self.url_model = None
        self.url_info_text = ""
        self.rotation_speed = prefs.get("rotation_speed", DEFAULT_SPEED)
        self.rotation_paused = prefs.get("rotation_paused", False)
        self.pause_btns = []
        self.preview_labels = []
        self.col_btns = {}
        self.size_var = tk.StringVar(value="230")
        self.bed_size_var = tk.StringVar(value=str(prefs.get("bed_size", 256)))
        self.printer_var = tk.StringVar(value=prefs.get("printer", "Bambu Lab P1S"))
        self.base_shape_var = tk.StringVar(value=prefs.get("base_shape", "round"))
        self.browser_var = tk.StringVar(value=prefs.get("browser", "chrome"))
        self.browser_combo_var = tk.StringVar(value=self.t("browser_" + self.browser_var.get()))
        self.base_size_var = tk.StringVar(value=str(prefs.get("base_size", 20)))
        self.base_thickness_var = tk.StringVar(value=str(prefs.get("base_thickness", 2)))
        self.format_var = tk.StringVar(value="STL")
        self.url_var = tk.StringVar()
        self.speed_var = tk.StringVar(value="%g" % self.rotation_speed)
        self.lang_var = tk.StringVar(value=dict(LANGS)[self.lang])
        self._build_ui()
        self.title(self.t("window_title"))
        self._set_icon()
        self.status_text = self.t("status_ready")
        self.status.config(text=self.status_text)
        self._place_window()
        self.speed_var.trace_add("write", self._speed_changed)
        self.bed_size_var.trace_add("write", lambda *_: self._save_prefs())
        self.base_size_var.trace_add("write", lambda *_: self._save_prefs())
        self.base_thickness_var.trace_add("write", lambda *_: self._save_prefs())
        self.printer_var.trace_add("write", lambda *_: self._save_prefs())
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.after(120, self._poll_queue)

    # ---------------- translation / prefs ----------------
    def t(self, key, **kw):
        table = STRINGS.get(self.lang) or STRINGS["ru"]
        text = table.get(key, STRINGS["ru"].get(key, key))
        return text.format(**kw) if kw else text

    def _font(self, size, bold=False):
        return (self.font_family, size, "bold") if bold else (self.font_family, size)

    def _size_text(self, n):
        return "%.2f %s" % (n / 1048576.0, self.t("mb"))

    def _save_prefs(self):
        try:
            bed_size = float(self.bed_size_var.get().replace(",", "."))
        except (ValueError, AttributeError):
            bed_size = 256
        try:
            base_size = float(self.base_size_var.get().replace(",", "."))
        except (ValueError, AttributeError):
            base_size = 20
        save_settings({"bg": self.colors["bg"], "model": self.colors["model"],
                       "lang": self.lang, "theme": self.theme_name,
                       "rotation_speed": self.rotation_speed,
                       "rotation_paused": self.rotation_paused,
                       "bed_size": bed_size,
                       "base_shape": self.base_shape_var.get(),
                       "base_size": base_size,
                       "base_thickness": float(self.base_thickness_var.get().replace(",", ".")),
                       "base_color": self.colors["base"],
                       "browser": self.browser_var.get()})

    def _on_close(self):
        self._save_prefs()
        self.destroy()

    def _set_icon(self):
        """Show the app icon on the title bar and taskbar instead of the default Tk feather."""
        try:
            self.iconbitmap(default=app_icon_path())
        except Exception:
            try:
                self.iconbitmap(app_icon_path())
            except Exception:
                pass

    def _place_window(self):
        """Open the window so that all controls are visible on this screen."""
        self.update_idletasks()
        w = max(self.winfo_reqwidth(), 900)
        h = max(self.winfo_reqheight(), 620)
        w = min(w, self.screen[0] - 40)
        h = min(h, self.screen[1] - 60)
        x = max(0, (self.screen[0] - w) // 2)
        y = max(0, (self.screen[1] - h) // 2 - 16)
        self.geometry("%dx%d+%d+%d" % (w, h, x, y))
        self.minsize(w, h)

    def _on_lang(self, event=None):
        name = self.lang_var.get()
        code = next((c for c, n in LANGS if n == name), "ru")
        if code == self.lang:
            return
        self.lang = code
        self.font_family = "Microsoft YaHei UI" if code == "zh" else "Segoe UI"
        self._save_prefs()
        self.status_text = self.t("status_ready")
        self._rebuild_ui()

    def toggle_theme(self):
        self.theme_name = "dark" if self.theme_name == "light" else "light"
        self.pal = THEMES[self.theme_name]
        self._save_prefs()
        self._rebuild_ui()

    def _theme_btn_text(self):
        return self.t("theme_dark") if self.theme_name == "light" else self.t("theme_light")

    def _rebuild_ui(self):
        """Rebuild all widgets with the current theme and language; keep state."""
        for which in self.views:
            self._stop_anim(which)
            self.views[which]["label"] = None
            self.views[which]["drag"] = None
        self.pause_btns.clear()
        self.preview_labels.clear()
        self.col_btns.clear()
        for w in self.winfo_children():
            w.destroy()
        self.title(self.t("window_title"))
        self.configure(bg=self.pal["bg"])
        self._build_ui()
        self.status.config(text=self.status_text)
        self._fill_tree()
        self._update_check_label()
        self._update_buttons()
        if self.selected in self.tree.get_children():
            self.tree.selection_set(self.selected)
            self.on_select()
        if self.url_model is not None:
            self.url_info.config(text=self.url_info_text)
            self._start_anim("url", self.url_model)
        self.base_shape_combo_var.set(self.t("base_" + self.base_shape_var.get()))
        self._place_window()

    # ---------------- UI ----------------
    def _apply_style(self):
        p = self.pal
        fam = self.font_family
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure(".", background=p["bg"], foreground=p["text"], font=(fam, 10))
        style.configure("TFrame", background=p["bg"])
        style.configure("TLabel", background=p["bg"], foreground=p["text"], font=(fam, 10))
        style.configure("Muted.TLabel", background=p["bg"], foreground=p["muted"], font=(fam, 9))
        style.configure("Title.TLabel", background=p["bg"], foreground=p["text"],
                        font=(fam, 19, "bold"))
        style.configure("Sub.TLabel", background=p["bg"], foreground=p["muted"], font=(fam, 10))
        style.configure("TNotebook", background=p["bg"], bordercolor=p["bg"],
                        lightcolor=p["bg"], darkcolor=p["bg"], tabmargins=(0, 0, 0, 0),
                        borderwidth=0)
        style.configure("TNotebook.Tab", background=p["tab"], foreground=p["text"], padding=(18, 7),
                        font=(fam, 10, "bold"), borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", p["card"]), ("active", p["tab_hover"])],
                  foreground=[("selected", p["accent_text"])])
        style.configure("TButton", background=p["btn"], foreground=p["text"], font=(fam, 10),
                        borderwidth=0, focuscolor=p["btn"], padding=(12, 7), relief="flat")
        style.map("TButton", background=[("disabled", p["btn_disabled"]), ("active", p["btn_hover"])],
                  foreground=[("disabled", p["btn_disabled_fg"])])
        style.configure("Accent.TButton", background=p["accent"], foreground=p["accent_fg"],
                        font=(fam, 10, "bold"), padding=(14, 8))
        style.map("Accent.TButton",
                  background=[("disabled", p["accent_disabled"]), ("active", p["accent_hover"])],
                  foreground=[("disabled", p["accent_disabled_fg"])])
        style.configure("Danger.TButton", background=p["danger"], foreground=p["danger_fg"],
                        font=(fam, 10, "bold"), padding=(14, 8))
        style.map("Danger.TButton",
                  background=[("disabled", p["danger_disabled"]), ("active", p["danger_hover"])],
                  foreground=[("disabled", p["danger_disabled_fg"])])
        style.configure("TEntry", fieldbackground=p["field"], foreground=p["text"], insertcolor=p["text"],
                        bordercolor=p["border"], lightcolor=p["border"], darkcolor=p["border"], padding=6)
        style.configure("TSpinbox", fieldbackground=p["field"], foreground=p["text"], insertcolor=p["text"],
                        arrowcolor=p["muted"], bordercolor=p["border"], lightcolor=p["border"],
                        darkcolor=p["border"], padding=4)
        style.configure("TCombobox", fieldbackground=p["field"], background=p["field"],
                        foreground=p["text"], arrowcolor=p["muted"], bordercolor=p["border"],
                        lightcolor=p["border"], darkcolor=p["border"], padding=4)
        style.map("TCombobox",
                  fieldbackground=[("readonly", p["field"])],
                  foreground=[("readonly", p["text"])],
                  selectbackground=[("readonly", p["field"])],
                  selectforeground=[("readonly", p["text"])])
        self.option_add("*TCombobox*Listbox.background", p["card"])
        self.option_add("*TCombobox*Listbox.foreground", p["text"])
        self.option_add("*TCombobox*Listbox.selectBackground", p["accent"])
        self.option_add("*TCombobox*Listbox.selectForeground", p["accent_fg"])
        style.configure("TScrollbar", background=p["btn"], troughcolor=p["card"],
                        bordercolor=p["card"], lightcolor=p["btn"], darkcolor=p["btn"],
                        arrowcolor=p["muted"])
        style.map("TScrollbar", background=[("active", p["btn_hover"])])
        for orient in ("Vertical", "Horizontal"):
            style.configure(orient + ".TScrollbar", background=p["btn"], troughcolor=p["card"],
                            bordercolor=p["card"], lightcolor=p["btn"], darkcolor=p["btn"],
                            arrowcolor=p["muted"])
        style.configure("Treeview", background=p["card"], fieldbackground=p["card"], foreground=p["text"],
                        font=(fam, 10), rowheight=32, borderwidth=0)
        style.configure("Treeview.Heading", background=p["heading"], foreground=p["muted"],
                        font=(fam, 9, "bold"), padding=(6, 7), borderwidth=0, relief="flat")
        style.map("Treeview.Heading", background=[("active", p["heading_hover"])])
        style.map("Treeview", background=[("selected", p["sel_bg"])], foreground=[("selected", p["sel_fg"])])

    def _card(self, parent, **pack):
        f = tk.Frame(parent, bg=self.pal["card"], highlightbackground=self.pal["border"],
                     highlightthickness=1)
        if pack:
            f.pack(**pack)
        return f

    def _build_ui(self):
        p = self.pal
        self._apply_style()

        head = ttk.Frame(self)
        head.pack(fill="x", padx=18, pady=(12, 6))
        titlef = ttk.Frame(head)
        titlef.pack(side="left")
        ttk.Label(titlef, text="Meshy → STL", style="Title.TLabel").pack(side="left")
        ttk.Label(titlef, text=self.t("subtitle"), style="Sub.TLabel").pack(side="left",
                                                                        padx=(12, 0), pady=(8, 0))
        ctrl = ttk.Frame(head)
        ctrl.pack(side="right")
        self.theme_btn = ttk.Button(ctrl, text=self._theme_btn_text(), command=self.toggle_theme)
        self.theme_btn.pack(side="right", padx=(8, 0))
        lang = ttk.Combobox(ctrl, textvariable=self.lang_var, values=[n for _, n in LANGS],
                            state="readonly", width=12, font=self._font(10))
        lang.pack(side="right")
        lang.bind("<<ComboboxSelected>>", self._on_lang)

        bar = self._card(self, fill="x", padx=18, pady=(0, 8))
        inner = tk.Frame(bar, bg=p["card"])
        inner.pack(fill="x", padx=14, pady=7)
        tk.Label(inner, text=self.t("size_label"), bg=p["card"], fg=p["text"],
                 font=self._font(10)).pack(side="left", padx=(0, 6))
        ttk.Spinbox(inner, from_=20, to=1000, increment=10, textvariable=self.size_var, width=6,
                    font=self._font(10)).pack(side="left")
        tk.Label(inner, text=self.t("size_hint"), bg=p["card"], fg=p["muted"],
                 font=self._font(9)).pack(side="left", padx=(8, 0))
        tk.Label(inner, text=self.t("bed_label"), bg=p["card"], fg=p["text"],
                 font=self._font(10)).pack(side="left", padx=(16, 6))
        ttk.Spinbox(inner, from_=100, to=1000, increment=10, textvariable=self.bed_size_var, width=6,
                    font=self._font(10)).pack(side="left")
        tk.Label(inner, text=self.t("bed_hint"), bg=p["card"], fg=p["muted"],
                 font=self._font(9)).pack(side="left", padx=(8, 0))
        tk.Label(inner, text=self.t("printer_label"), bg=p["card"], fg=p["text"],
                 font=self._font(10)).pack(side="left", padx=(16, 6))
        printer_combo = ttk.Combobox(inner, textvariable=self.printer_var,
                                    values=list(PRINTER_PRESETS.keys()),
                                    state="readonly", width=14, font=self._font(9))
        printer_combo.pack(side="left")
        printer_combo.bind("<<ComboboxSelected>>", self._on_printer_change)
        tk.Label(inner, text=self.t("base_shape_label"), bg=p["card"], fg=p["text"],
                 font=self._font(10)).pack(side="left", padx=(16, 6))
        self.base_shape_combo_var = tk.StringVar(value=self.t("base_" + self.base_shape_var.get()))
        base_shape_combo = ttk.Combobox(inner, textvariable=self.base_shape_combo_var,
                                        values=[self.t("base_none"), self.t("base_round"),
                                                self.t("base_square"), self.t("base_oval"),
                                                self.t("base_quad")],
                                        state="readonly", width=12, font=self._font(9))
        base_shape_combo.pack(side="left")
        base_shape_combo.bind("<<ComboboxSelected>>", self._on_base_shape_change)
        tk.Label(inner, text=self.t("base_size_label"), bg=p["card"], fg=p["text"],
                 font=self._font(10)).pack(side="left", padx=(16, 6))
        ttk.Spinbox(inner, from_=5, to=100, increment=5, textvariable=self.base_size_var, width=6,
                    font=self._font(10)).pack(side="left")
        tk.Label(inner, text=self.t("base_thickness_label"), bg=p["card"], fg=p["text"],
                 font=self._font(10)).pack(side="left", padx=(16, 6))
        ttk.Spinbox(inner, from_=1, to=20, increment=1, textvariable=self.base_thickness_var, width=4,
                    font=self._font(10)).pack(side="left")
        tk.Label(inner, text=self.t("base_color_label"), bg=p["card"], fg=p["text"],
                 font=self._font(10)).pack(side="left", padx=(16, 6))
        self.base_color_btn = tk.Button(inner, text="", bg=self.colors["base"], width=3, height=1,
                                        relief="solid", bd=1, command=lambda: self.choose_color("base"))
        self.base_color_btn.pack(side="left")
        self.add_base_btn = ttk.Button(inner, text=self.t("add_base_btn"),
                                       command=self._enable_base)
        self.add_base_btn.pack(side="left", padx=(8, 0))
        tk.Label(inner, text=self.t("format_label"), bg=p["card"], fg=p["text"],
                 font=self._font(10)).pack(side="left", padx=(16, 6))
        format_combo = ttk.Combobox(inner, textvariable=self.format_var,
                                    values=["STL", "OBJ", "PLY"], state="readonly", width=6,
                                    font=self._font(9))
        format_combo.pack(side="left")
        for key, title in (("bg", self.t("bg_color")), ("model", self.t("model_color"))):
            color = self.colors[key]
            well = tk.Frame(inner, bg=p["text"], padx=1, pady=1)
            well.pack(side="right", padx=(6, 0))
            btn = tk.Button(well, width=3, height=1, relief="flat", bd=0, bg=color, activebackground=color,
                            cursor="hand2", command=lambda k=key: self.choose_color(k))
            btn.pack()
            self.col_btns[key] = btn
            tk.Label(inner, text=title, bg=p["card"], fg=p["text"],
                     font=self._font(10)).pack(side="right", padx=(12, 0))

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=18, pady=(0, 6))
        self.tab_cache = ttk.Frame(nb)
        self.tab_url = ttk.Frame(nb)
        nb.add(self.tab_cache, text=self.t("tab_cache"))
        nb.add(self.tab_url, text=self.t("tab_url"))
        self._build_cache_tab()
        self._build_url_tab()

        status_bar = self._card(self, fill="x", padx=18, pady=(0, 12))
        self.status = tk.Label(status_bar, text="", anchor="w", bg=p["card"], fg=p["muted"],
                               font=self._font(9), padx=10, pady=6)
        self.status.pack(fill="x")
        self.status_dot = tk.Label(status_bar, text="●", bg=p["card"], fg=p["dot"],
                                   font=self._font(9))
        self.status_dot.place(relx=1.0, x=-10, rely=0.5, anchor="e")

    def _preview_box(self, parent):
        p = self.pal
        f = self._card(parent)
        tk.Label(f, text=self.t("preview_title"), bg=p["card"], fg=p["text"],
                 font=self._font(10, True), anchor="w").pack(fill="x", padx=14, pady=(10, 2))
        # Fixed-size holder: the label inside gets its size in pixels, not in text characters.
        holder = tk.Frame(f, bg=self.colors["bg"], width=self.preview_size[0],
                          height=self.preview_size[1])
        holder.pack_propagate(False)
        holder.pack(padx=14, pady=(4, 4))
        img_lbl = tk.Label(holder, background=self.colors["bg"], anchor="center", bd=0,
                           text=self.t("preview_empty"), fg=text_on(self.colors["bg"]),
                           font=self._font(9))
        img_lbl.pack(fill="both", expand=True)
        self.preview_labels.append(img_lbl)
        tools = tk.Frame(f, bg=p["card"])
        tools.pack(fill="x", padx=14, pady=(0, 2))
        tk.Label(tools, text=self.t("drag_hint"), bg=p["card"], fg=p["muted"],
                 font=self._font(8)).pack(side="left")
        reset_btn = ttk.Button(tools, text=self.t("reset_view"), padding=(10, 4))
        reset_btn.pack(side="right")
        pause_btn = ttk.Button(tools, text=self._pause_text(), padding=(10, 4), command=self.toggle_pause)
        pause_btn.pack(side="right", padx=(0, 6))
        self.pause_btns.append(pause_btn)
        ttk.Spinbox(tools, from_=1, to=int(MAX_SPEED), increment=1, textvariable=self.speed_var, width=4,
                    font=self._font(9)).pack(side="right", padx=(4, 10))
        tk.Label(tools, text=self.t("speed_label"), bg=p["card"], fg=p["muted"],
                 font=self._font(8)).pack(side="right")
        info = tk.Label(f, text="", justify="left", anchor="w", bg=p["card"], fg=p["muted"],
                        font=self._font(9), wraplength=self.preview_size[0] + 14, height=4)
        info.pack(fill="x", padx=14, pady=(4, 6))
        return f, img_lbl, info, reset_btn

    def _build_cache_tab(self):
        p = self.pal
        root = self.tab_cache
        bar = self._card(root, fill="x", padx=10, pady=(8, 6))
        self.scan_btn = ttk.Button(bar, text=self.t("scan_btn"), style="Accent.TButton",
                                   command=self.start_scan)
        self.scan_btn.pack(side="left", padx=10, pady=8)
        tk.Label(bar, text=self.t("browser_label"), bg=p["card"], fg=p["text"],
                 font=self._font(10)).pack(side="left", padx=(12, 6), pady=8)
        self.browser_combo = ttk.Combobox(bar, textvariable=self.browser_combo_var,
                                          values=[self.t("browser_" + b) for b in ("chrome", "chromium", "edge", "brave", "opera", "vivaldi", "yandex", "all")],
                                          state="readonly", width=10, font=self._font(9))
        self.browser_combo.pack(side="left", pady=8)
        self.browser_combo.bind("<<ComboboxSelected>>", self._on_browser_change)
        self.scan_lbl = tk.Label(bar, text=self.t("scan_hint"), bg=p["card"], fg=p["muted"],
                                 font=self._font(10), anchor="w")
        self.scan_lbl.pack(side="left", padx=6, pady=8)

        body = ttk.Frame(root)
        body.pack(fill="both", expand=True, padx=10)

        left = self._card(body, side="left", fill="both", expand=True)
        cols = ("chk", "name", "size", "date")
        self.tree = ttk.Treeview(left, columns=cols, show="headings", selectmode="browse")
        self.tree.heading("chk", text=self.t("col_check"))
        self.tree.heading("name", text=self.t("col_name"))
        self.tree.heading("size", text=self.t("col_size"))
        self.tree.heading("date", text=self.t("col_date"))
        self.tree.column("chk", width=44, anchor="center", stretch=False)
        self.tree.column("name", width=190, anchor="w")
        self.tree.column("size", width=100, anchor="e", stretch=False)
        self.tree.column("date", width=140, anchor="center", stretch=False)
        vs = ttk.Scrollbar(left, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True, padx=(4, 0), pady=4)
        vs.pack(side="left", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self.on_select)
        self.tree.bind("<Button-1>", self.on_tree_click)
        self.tree.bind("<space>", self.on_space)
        self.tree.bind("<Double-1>", self.on_space)

        pv, self.cache_img_lbl, self.cache_info, self.cache_reset_btn = self._preview_box(body)
        pv.pack(side="right", fill="y", padx=(10, 0))
        self._bind_preview("cache", self.cache_img_lbl, self.cache_reset_btn)

        bottom = self._card(root, fill="x", padx=10, pady=8)
        row1 = tk.Frame(bottom, bg=p["card"])
        row1.pack(fill="x", padx=4, pady=(6, 2))
        self.check_lbl = tk.Label(row1, text=self.t("checked", n=0), bg=p["card"], fg=p["text"],
                                  font=self._font(10, True))
        self.check_lbl.pack(side="left", padx=8)
        tk.Label(row1, text=self.t("bottom_hint"), bg=p["card"], fg=p["muted"],
                 font=self._font(9)).pack(side="left", padx=4)
        row2 = tk.Frame(bottom, bg=p["card"])
        row2.pack(fill="x", padx=4, pady=(2, 6))
        self.uncheck_all_btn = ttk.Button(row2, text=self.t("uncheck_all"), command=self.uncheck_all)
        self.uncheck_all_btn.pack(side="left", padx=4)
        self.check_all_btn = ttk.Button(row2, text=self.t("check_all"), command=self.check_all)
        self.check_all_btn.pack(side="left", padx=4)
        self.delete_btn = ttk.Button(row2, text=self.t("delete_btn"), style="Danger.TButton",
                                     command=self.delete_checked, state="disabled")
        self.delete_btn.pack(side="left", padx=4)
        self.print_check_btn = ttk.Button(row2, text=self.t("print_check_btn"),
                                          command=self.check_printability, state="disabled")
        self.print_check_btn.pack(side="left", padx=4)
        self.convert_btn = ttk.Button(row2, text=self.t("convert_btn"), style="Accent.TButton",
                                      command=self.convert_checked, state="disabled")
        self.convert_btn.pack(side="left", padx=4)

    def _build_url_tab(self):
        p = self.pal
        root = self.tab_url
        bar = self._card(root, fill="x", padx=10, pady=(8, 6))
        tk.Label(bar, text=self.t("url_label"), bg=p["card"], fg=p["text"], font=self._font(10),
                 anchor="w").pack(fill="x", padx=10, pady=(8, 2))
        row = tk.Frame(bar, bg=p["card"])
        row.pack(fill="x", padx=10, pady=(0, 8))
        self.url_entry = ttk.Entry(row, textvariable=self.url_var, font=self._font(10))
        self.url_entry.pack(side="left", fill="x", expand=True, ipady=2)
        self.url_btn = ttk.Button(row, text=self.t("url_btn"), style="Accent.TButton",
                                  command=self.convert_url)
        self.url_btn.pack(side="left", padx=(8, 0))

        body = ttk.Frame(root)
        body.pack(fill="both", expand=True, padx=10)
        pv, self.url_img_lbl, self.url_info, self.url_reset_btn = self._preview_box(body)
        pv.pack(side="left", anchor="n")
        self._bind_preview("url", self.url_img_lbl, self.url_reset_btn)
        side = self._card(body, side="left", fill="both", expand=True, padx=(10, 0))
        tk.Label(side, text=self.t("how_title"), bg=p["card"], fg=p["text"],
                 font=self._font(11, True), anchor="w").pack(fill="x", padx=14, pady=(12, 4))
        for key in ("how1", "how2", "how3", "how4", "how5"):
            tk.Label(side, text=self.t(key), bg=p["card"], fg=p["muted"], font=self._font(10),
                     anchor="w", justify="left", wraplength=430).pack(fill="x", padx=14, pady=2)

    # ---------------- helpers ----------------
    def set_status(self, text):
        self.status_text = text
        if hasattr(self, "status"):
            self.status.config(text=text)

    def target_mm(self):
        try:
            v = float(self.size_var.get().replace(",", "."))
            if v <= 0:
                raise ValueError
            return v
        except ValueError:
            messagebox.showwarning(APP_TITLE, self.t("msg_size_err"))
            return None

    def show_pil(self, label, pil_img):
        if ImageTk is None:
            return
        ph = ImageTk.PhotoImage(pil_img)
        label.configure(image=ph, text="")
        label.image = ph

    def _bind_preview(self, which, label, reset_btn):
        self.views[which]["label"] = label
        reset_btn.config(command=lambda w=which: self.reset_view(w))
        label.configure(cursor="fleur")
        label.bind("<Button-1>", lambda e, w=which: self._drag_start(w, e))
        label.bind("<B1-Motion>", lambda e, w=which: self._drag_move(w, e))
        label.bind("<ButtonRelease-1>", lambda e, w=which: self._drag_end(w, e))

    def _drag_start(self, which, event):
        self.views[which]["drag"] = [event.x, event.y]

    def _drag_move(self, which, event):
        v = self.views[which]
        if v["drag"] is None:
            return
        dx = event.x - v["drag"][0]
        dy = event.y - v["drag"][1]
        v["drag"] = [event.x, event.y]
        v["yaw"] = (v["yaw"] + dx * 0.8) % 360.0
        v["pitch"] = max(5.0, min(89.0, v["pitch"] - dy * 0.5))

    def _drag_end(self, which, event):
        self.views[which]["drag"] = None

    def reset_view(self, which):
        """Return the model to the start angle and tilt."""
        v = self.views[which]
        v["yaw"] = DEFAULT_YAW
        v["pitch"] = DEFAULT_PITCH
        v["drag"] = None

    def _pause_text(self):
        return self.t("start") if self.rotation_paused else self.t("pause")

    def toggle_pause(self):
        self.rotation_paused = not self.rotation_paused
        text = self._pause_text()
        for btn in self.pause_btns:
            btn.config(text=text)

    def _speed_changed(self, *_):
        try:
            v = float(self.speed_var.get().replace(",", "."))
        except ValueError:
            return
        if v > 0:
            self.rotation_speed = min(v, MAX_SPEED)

    def _on_printer_change(self, event=None):
        printer = self.printer_var.get()
        preset = PRINTER_PRESETS.get(printer)
        if preset is not None:
            self.bed_size_var.set(str(preset[0]))
        self._save_prefs()

    def _on_base_shape_change(self, event=None):
        # Convert displayed text back to internal key
        text = self.base_shape_combo_var.get()
        key_map = {
            self.t("base_none"): "none",
            self.t("base_round"): "round",
            self.t("base_square"): "square",
            self.t("base_oval"): "oval",
            self.t("base_quad"): "quad",
        }
        self.base_shape_var.set(key_map.get(text, "none"))
        self._save_prefs()

    def _on_browser_change(self, event=None):
        text = self.browser_combo_var.get()
        key_map = {self.t("browser_" + b): b for b in ("chrome", "chromium", "edge", "brave", "opera", "vivaldi", "yandex", "all")}
        self.browser_var.set(key_map.get(text, "chrome"))
        self._save_prefs()

    def _enable_base(self):
        # Enable base (round by default) and save settings
        if self.base_shape_var.get() == "none":
            self.base_shape_var.set("round")
            self.base_shape_combo_var.set(self.t("base_round"))
        self._save_prefs()
        self._set_status(self.t("status_ready"))

    def choose_color(self, key):
        if key == "base":
            title = self.t("base_color_label").rstrip(":：")
        else:
            title = self.t("model_color" if key == "model" else "bg_color").rstrip(":：")
        res = colorchooser.askcolor(color=self.colors[key], title=title, parent=self)
        if not res or not res[1]:
            return
        c = res[1]
        self.colors[key] = c
        if key in self.col_btns:
            self.col_btns[key].config(bg=c, activebackground=c)
        if key == "base" and hasattr(self, "base_color_btn"):
            self.base_color_btn.config(bg=c, activebackground=c)
        if key == "bg":
            for label in self.preview_labels:
                label.config(background=c, fg=text_on(c))
        self._save_prefs()

    def _start_anim(self, which, model):
        """Start background thread that renders frames of model into the preview label."""
        self.anim_tokens[which] += 1
        token = self.anim_tokens[which]
        tokens = self.anim_tokens
        view = self.views[which]
        label = view["label"]

        def work():
            last_key = None
            prev_t = time.time()
            while tokens.get(which) == token:
                now = time.time()
                dt = now - prev_t
                prev_t = now
                dragging = view["drag"] is not None
                moving = dragging or (not self.rotation_paused and self.rotation_speed > 0)
                if moving and not dragging:
                    view["yaw"] = (view["yaw"] + self.rotation_speed * dt) % 360.0
                base_shape = self.base_shape_var.get()
                base_size = float(self.base_size_var.get().replace(",", "."))
                base_color = self.colors["base"]
                bed_size = float(self.bed_size_var.get().replace(",", "."))
                state = (round(view["yaw"], 3), round(view["pitch"], 3),
                         self.colors["bg"], self.colors["model"], moving,
                         bed_size, base_shape, base_size, base_color)
                if state == last_key:
                    time.sleep(0.02)  # nothing changed: paused or still
                    continue
                # Fast frames while the model moves; one sharp frame when it stops.
                size = self.move_size if moving else self.preview_size
                img = model.render(view["yaw"], view["pitch"], size=size,
                                   bg=self.colors["bg"], base=self.colors["model"],
                                   splat=1 if moving else 2,
                                   bed_size_mm=bed_size,
                                   target_mm=230.0,
                                   base_shape=base_shape,
                                   base_size_mm=base_size,
                                   base_color=base_color)
                if size != self.preview_size and Image is not None:
                    img = img.resize(self.preview_size, Image.BILINEAR)
                if tokens.get(which) != token:
                    break
                self.preview_queue.put(("anim", (which, token, label, img)))
                last_key = state

        threading.Thread(target=work, daemon=True).start()

    def _stop_anim(self, which):
        self.anim_tokens[which] += 1

    HANDLERS = {
        "scan_done": "_scan_done", "scan_err": "_on_scan_err", "model": "_on_model",
        "anim": "_on_anim", "url_model": "_on_url_model", "url_done": "_on_url_done",
        "convert_done": "_on_convert_done", "status": "_on_status", "delete_done": "_delete_done",
        "print_check_done": "_on_print_check_done",
    }

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.preview_queue.get_nowait()
                handler = self.HANDLERS.get(kind)
                if handler:
                    getattr(self, handler)(payload)
        except queue.Empty:
            pass
        self.after(30, self._poll_queue)

    def _on_scan_err(self, err):
        self.busy = False
        self.scan_btn.config(state="normal")
        self.scan_lbl.config(text=self.t("scan_error"))
        self.set_status(self.t("status_scan_err", e=err))

    def _on_model(self, payload):
        token, key, model, info, err = payload
        if token != self.preview_token:
            return
        if err:
            self.cache_img_lbl.configure(image="", text=self.t("preview_none"),
                                         fg=text_on(self.colors["bg"]))
            self.cache_info.config(text=self.t("status_err", e=err))
            self.set_status(self.t("status_err", e=err))
            return
        self.models[key] = model
        self.cache_info.config(text=info)
        self._start_anim("cache", model)
        self.set_status(self._status_base)

    def _on_anim(self, payload):
        which, token, label, img = payload
        if token == self.anim_tokens.get(which):
            self.show_pil(label, img)

    def _on_url_model(self, payload):
        model, info, err = payload
        if err:
            self.set_status(self.t("status_err", e=err))
            return
        self.url_model = model
        self.url_info_text = info
        self.url_info.config(text=info)
        self.reset_view("url")
        self._start_anim("url", model)

    def _on_url_done(self, payload):
        ok, msg = payload
        self.url_btn.config(state="normal")
        self.set_status(msg)
        if ok:
            messagebox.showinfo(APP_TITLE, msg)
        else:
            messagebox.showerror(APP_TITLE, msg)

    def _on_convert_done(self, payload):
        self.busy = False
        self._update_buttons()
        ok, msg = payload
        self.set_status(msg.splitlines()[0] if msg else "")
        if ok:
            messagebox.showinfo(APP_TITLE, msg)
        else:
            messagebox.showerror(APP_TITLE, msg)

    def _on_print_check_done(self, payload):
        self.busy = False
        self._update_buttons()
        msg = payload
        if msg.startswith("OK") or "ok" in msg.lower():
            messagebox.showinfo(APP_TITLE, msg)
        else:
            messagebox.showwarning(APP_TITLE, msg)

    def _on_status(self, text):
        self.set_status(text)

    # ---------------- cache scan ----------------
    def start_scan(self):
        if self.busy:
            return
        self.busy = True
        self.scan_btn.config(state="disabled")
        self.scan_lbl.config(text=self.t("scan_busy"))
        self.set_status(self.t("status_scanning"))
        self.checked.clear()
        self._stop_anim("cache")
        self._update_check_label()
        self._update_buttons()

        def work():
            try:
                items = cache_scan.scan_cache(self.browser_var.get())
                self.preview_queue.put(("scan_done", items))
            except Exception as e:  # noqa
                self.preview_queue.put(("scan_err", str(e)))

        threading.Thread(target=work, daemon=True).start()

    def _row_values(self, it):
        return ("☐", "%s  (%s)" % (it["name"], it["profile"]), self._size_text(it["size"]),
                time.strftime("%d.%m.%Y %H:%M", time.localtime(it["mtime"])))

    def _fill_tree(self):
        self.tree.delete(*self.tree.get_children())
        for i, it in enumerate(self.items):
            self.tree.insert("", "end", iid=str(i), values=self._row_values(it))

    def _scan_done(self, items):
        self.busy = False
        self.scan_btn.config(state="normal")
        self.items = items
        self.selected = None
        self._fill_tree()
        self.scan_lbl.config(text=self.t("found", n=len(items)))
        self.set_status(self.t("status_found", n=len(items)))
        self.cache_img_lbl.configure(image="", text=self.t("preview_empty"),
                                     fg=text_on(self.colors["bg"]))
        self.cache_info.config(text="")
        self._update_buttons()

    def _update_check_label(self):
        self.check_lbl.config(text=self.t("checked", n=len(self.checked)))

    def _update_buttons(self):
        state = "normal" if self.checked else "disabled"
        self.convert_btn.config(state=state)
        self.delete_btn.config(state=state)
        if hasattr(self, "print_check_btn"):
            self.print_check_btn.config(state=state)

    def on_tree_click(self, event):
        if self.tree.identify_region(event.x, event.y) not in ("cell", "tree"):
            return
        col = self.tree.identify_column(event.x)
        row = self.tree.identify_row(event.y)
        if not row:
            return
        if col == "#1":
            self.toggle_check(row)
            return "break"

    def on_space(self, event=None):
        sel = self.tree.selection()
        if sel:
            self.toggle_check(sel[0])
        return "break"

    def toggle_check(self, iid):
        i = int(iid)
        vals = list(self.tree.item(iid, "values"))
        if i in self.checked:
            self.checked.remove(i)
            vals[0] = "☐"
        else:
            self.checked.add(i)
            vals[0] = "☑"
        self.tree.item(iid, values=vals)
        self._update_check_label()
        self._update_buttons()
        return i in self.checked

    def check_all(self):
        for i in range(len(self.items)):
            if i not in self.checked:
                self.checked.add(i)
                vals = list(self.tree.item(str(i), "values"))
                vals[0] = "☑"
                self.tree.item(str(i), values=vals)
        self._update_check_label()
        self._update_buttons()

    def uncheck_all(self):
        for i in list(self.checked):
            self.checked.discard(i)
            vals = list(self.tree.item(str(i), "values"))
            vals[0] = "☐"
            self.tree.item(str(i), values=vals)
        self._update_check_label()
        self._update_buttons()

    def on_select(self, event=None):
        sel = self.tree.selection()
        if not sel:
            return
        iid = sel[0]
        if iid not in self.tree.get_children():
            return
        i = int(iid)
        if i >= len(self.items):
            return
        it = self.items[i]
        self.selected = iid
        self._status_base = self.t("status_preview", name=it["name"])
        self.set_status(self.t("status_loading", name=it["name"]))
        self.preview_token += 1
        token = self.preview_token
        self.reset_view("cache")
        if it["hash"] in self.models:
            self.cache_info.config(text=self._item_info_text(it))
            self._start_anim("cache", self.models[it["hash"]])
            self.set_status(self._status_base)
            return
        self._stop_anim("cache")
        self.cache_img_lbl.configure(image="", text=self.t("preview_loading"),
                                     fg=text_on(self.colors["bg"]))
        self.cache_info.config(text=self._item_info_text(it))

        def work():
            try:
                model = meshy_decrypt.load_preview_model(it["path"])
                self.preview_queue.put(("model", (token, it["hash"], model, self._item_info_text(it), None)))
            except Exception as e:  # noqa
                self.preview_queue.put(("model", (token, it["hash"], None, "", str(e))))

        threading.Thread(target=work, daemon=True).start()

    def _item_info_text(self, it):
        return "\n".join([
            self.t("info_file", name=it["name"]),
            self.t("info_meta", profile=it["profile"], size=self._size_text(it["size"]),
                   date=time.strftime("%d.%m.%Y %H:%M", time.localtime(it["mtime"]))),
            self.t("info_path", path=it["path"]),
        ])

    # ---------------- delete from cache ----------------
    def delete_checked(self):
        if self.busy or not self.checked:
            return
        idxs = sorted(self.checked)
        active = [i for i in idxs if self.models.get(self.items[i]["hash"]) is not None]
        msg = self.t("delete_confirm", n=len(idxs))
        if active:
            msg += "\n\n" + self.t("delete_chrome_hint")
        if not messagebox.askyesno(APP_TITLE, msg):
            return
        self.busy = True
        self._update_buttons()
        self.scan_btn.config(state="disabled")
        self.set_status(self.t("status_deleting"))
        victims = [self.items[i] for i in idxs]

        def work():
            errors = cache_scan.delete_cache_files(victims)
            self.preview_queue.put(("delete_done", (idxs, errors)))

        threading.Thread(target=work, daemon=True).start()

    def _delete_done(self, payload):
        idxs, errors = payload
        self.busy = False
        self.scan_btn.config(state="normal")
        failed = {e.split(":")[0] for e in errors}
        dead = [i for i in idxs if self.items[i]["name"] not in failed]
        dead_set = set(dead)
        for i in dead:
            self.models.pop(self.items[i]["hash"], None)
        self.items = [it for i, it in enumerate(self.items) if i not in dead_set]
        self.checked.clear()
        self._stop_anim("cache")
        self.preview_token += 1
        self.selected = None
        self._fill_tree()
        self.scan_lbl.config(text=self.t("found", n=len(self.items)))
        self.cache_img_lbl.configure(image="", text=self.t("preview_empty"),
                                     fg=text_on(self.colors["bg"]))
        self.cache_info.config(text="")
        self._update_check_label()
        self._update_buttons()
        msg = self.t("deleted", n=len(dead))
        if errors:
            msg += "\n\n" + self.t("delete_failed") + "\n" + "\n".join(errors)
            self.set_status(self.t("status_deleted_err", d=len(dead), e=len(errors)))
            messagebox.showwarning(APP_TITLE, msg)
        else:
            self.set_status(msg)

    # ---------------- convert checked ----------------
    def convert_checked(self):
        if self.busy:
            return
        if not self.checked:
            messagebox.showinfo(APP_TITLE, self.t("msg_need_one"))
            return
        target = self.target_mm()
        if target is None:
            return
        out_dir = filedialog.askdirectory(title=self.t("dlg_choose_dir"))
        if not out_dir:
            return
        ext = self.format_var.get().lower()
        jobs = [(self.items[i], os.path.join(out_dir, os.path.splitext(self.items[i]["name"])[0] + "." + ext))
                for i in sorted(self.checked)]
        self.busy = True
        self._update_buttons()
        self.set_status(self.t("status_saving"))

        def work():
            ok_files = []
            errors = []
            for n, (it, out_path) in enumerate(jobs, 1):
                self.preview_queue.put(("status", self.t("status_processing", n=n, total=len(jobs),
                                                         name=it["name"])))
                try:
                    info = meshy_decrypt.convert_meshy_to_stl(it["path"], out_path, target,
                                                             base_shape=self.base_shape_var.get(),
                                                             base_size=self.base_size_var.get(),
                                                             base_thickness=self.base_thickness_var.get(),
                                                             fmt=self.format_var.get())
                    ok_files.append(self.t("saved_line", name=os.path.basename(out_path),
                                           tris=info["triangles"], size=fmt_size(info["size_mm"])))
                except Exception as e:  # noqa
                    errors.append("%s: %s" % (it["name"], e))
            msg = self.t("saved", n=len(ok_files))
            if ok_files:
                msg += "\n" + "\n".join(ok_files)
            if errors:
                msg += "\n\n" + self.t("errors_list") + "\n" + "\n".join(errors)
            self.preview_queue.put(("convert_done", (len(errors) == 0 and bool(ok_files), msg)))

        threading.Thread(target=work, daemon=True).start()

    def check_printability(self):
        if self.busy:
            return
        if not self.checked:
            messagebox.showinfo(APP_TITLE, self.t("msg_need_one"))
            return
        idx = sorted(self.checked)[0]
        it = self.items[idx]
        self.set_status(self.t("status_checking"))

        def work():
            try:
                import meshy_decrypt
                from glb_io import printability_check
                import tempfile, os
                tmp_dir = tempfile.mkdtemp(prefix="meshy_check_")
                try:
                    glb = os.path.join(tmp_dir, "model.glb")
                    meshy_decrypt.decrypt_meshy(it["path"], glb)
                    from glb_io import parse_glb_triangles
                    tris = parse_glb_triangles(glb)
                    result = printability_check(tris)
                finally:
                    import shutil
                    shutil.rmtree(tmp_dir, ignore_errors=True)
                if result["ok"]:
                    msg = self.t("print_ok")
                else:
                    issues = []
                    if result["degenerate_tris"] > 0:
                        issues.append(self.t("print_degenerate", n=result["degenerate_tris"]))
                    if result["flipped_normals"]:
                        issues.append(self.t("print_flipped"))
                    if result["min_edge"] < 0.5:
                        issues.append(self.t("print_thin", v="%.2f" % result["min_edge"]))
                    msg = self.t("print_issues", issues="\n".join(issues))
                self.preview_queue.put(("print_check_done", msg))
            except Exception as e:  # noqa
                self.preview_queue.put(("print_check_done", self.t("status_err", e=e)))

        threading.Thread(target=work, daemon=True).start()

    # ---------------- URL ----------------
    def convert_url(self):
        url = self.url_var.get().strip()
        if not url.lower().startswith(("http://", "https://")):
            messagebox.showwarning(APP_TITLE, self.t("msg_url_bad"))
            return
        target = self.target_mm()
        if target is None:
            return
        ext = self.format_var.get().lower()
        out_path = filedialog.asksaveasfilename(title=self.t("dlg_save_stl"), defaultextension="." + ext,
                                                filetypes=[("%s (*.%s)" % (ext.upper(), ext), "*." + ext)],
                                                initialfile="model." + ext)
        if not out_path:
            return
        self.url_btn.config(state="disabled")
        self._stop_anim("url")
        self.url_model = None
        self.url_img_lbl.configure(image="", text=self.t("preview_wait_url"),
                                   fg=text_on(self.colors["bg"]))
        self.url_info.config(text="")
        self.set_status(self.t("status_downloading"))

        def work():
            tmp_dir = tempfile.mkdtemp(prefix="meshy_url_")
            try:
                import urllib.request
                meshy_path = os.path.join(tmp_dir, "download.meshy")
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
                with urllib.request.urlopen(req, timeout=60) as r, open(meshy_path, "wb") as f:
                    while True:
                        b = r.read(1 << 20)
                        if not b:
                            break
                        f.write(b)
                self.preview_queue.put(("status", self.t("status_decrypt")))
                info = meshy_decrypt.convert_meshy_to_stl(meshy_path, out_path, target,
                                                         base_shape=self.base_shape_var.get(),
                                                         base_size=self.base_size_var.get(),
                                                         base_thickness=self.base_thickness_var.get(),
                                                         fmt=self.format_var.get())
                info_text = "\n".join([
                    self.t("url_info_file", name=os.path.basename(out_path)),
                    self.t("url_info_stl", path=out_path),
                    self.t("info_tris", n=info["triangles"]),
                    self.t("info_size", size=fmt_size(info["size_mm"])),
                ])
                self.preview_queue.put(("url_model", (info["model"], info_text, None)))
                msg = self.t("msg_done", path=out_path, tris=info["triangles"],
                             size=fmt_size(info["size_mm"]))
                self.preview_queue.put(("url_done", (True, msg)))
            except Exception as e:  # noqa
                self.preview_queue.put(("url_done", (False, self.t("status_err", e=e))))
            finally:
                shutil.rmtree(tmp_dir, ignore_errors=True)

        threading.Thread(target=work, daemon=True).start()


def selftest(out_file):
    """Headless check for the built exe: scan cache, convert smallest model, save preview."""
    lines = []
    try:
        items = cache_scan.scan_chrome_cache()
        lines.append("found=%d" % len(items))
        for it in items[:5]:
            lines.append("  %s %d" % (it["name"], it["size"]))
        if items:
            tmp = tempfile.mkdtemp(prefix="meshy_self_")
            stl = os.path.join(tmp, "t.stl")
            info = meshy_decrypt.convert_meshy_to_stl(items[-1]["path"], stl, 230.0)
            displays = [(640, 520, 1), (384, 312, 1), (640, 520, 2)]
            lines.append("converted tris=%d size=%.1f,%.1f,%.1f stl_bytes=%d" % (
                info["triangles"], *info["size_mm"], os.path.getsize(stl)))
            for w, h, splat in displays:
                t0 = time.time()
                img = info["model"].render(35.0, size=(w, h), splat=splat)
                lines.append("frame %dx%d splat=%d ms=%d" % (w, h, splat, int((time.time() - t0) * 1000)))
            img.save(os.path.join(tempfile.gettempdir(), "meshy_selftest_preview.png"))
            shutil.rmtree(tmp, ignore_errors=True)
        lines.append("OK")
        code = 0
    except Exception as e:  # noqa
        lines.append("ERR " + repr(e))
        code = 1
    if out_file:
        with open(out_file, "w", encoding="utf-8") as f:
            f.write("\n".join(lines))
    return code


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        i = sys.argv.index("--selftest")
        out = sys.argv[i + 1] if i + 1 < len(sys.argv) else None
        sys.exit(selftest(out))
    app = App()
    app.mainloop()
