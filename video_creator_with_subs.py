import csv
from pathlib import Path
from typing import List
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from moviepy import VideoFileClip, concatenate_videoclips, ImageClip, CompositeVideoClip

# Настройки
SCRIPT_DIR = Path(__file__).parent
INPUT_CSV = SCRIPT_DIR / "random_shorts_files_list.csv"
TEXT_CSV = SCRIPT_DIR / "phrase.txt"
OUTPUT_DIR = SCRIPT_DIR / "outputs"
FONT_PATH = SCRIPT_DIR / "montserrat.ttf"
OUTPUT_DIR.mkdir(exist_ok=True)
CONFIG = {
    "TARGET_SIZE": (576, 1024),
    "FPS": 24,
    "AUDIO_CODEC": "aac",
    "CODEC": "libx264",
    "PRESET": "medium",
    "THREADS": 4,
    "TRANSITION_SEC": 0.0
}
FFMPEG_PARAMS = [
    "-profile:v", "baseline", "-level", "3.0", "-pix_fmt", "yuv420p"
]


def render_text_with_pillow(text: str, font_path: str, fontsize: int, size: tuple[int, int]) -> np.ndarray:
    """
    Рисует текст с обводкой на прозрачном фоне и возвращает как массив NumPy.
    """
    image = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)

    try:
        font = ImageFont.truetype(str(font_path), fontsize)
    except IOError:
        print(f"⚠️ Шрифт не найден по пути {font_path}. Используется шрифт по умолчанию.")
        font = ImageFont.load_default()

    text_bbox = draw.textbbox((0, 0), text, font=font)
    text_width = text_bbox[2] - text_bbox[0]
    text_height = text_bbox[3] - text_bbox[1]
    position = ((size[0] - text_width) / 2, (size[1] - text_height) / 2)

    stroke_color = "black"
    stroke_width = 3
    x, y = position
    draw.text((x - stroke_width, y), text, font=font, fill=stroke_color)
    draw.text((x + stroke_width, y), text, font=font, fill=stroke_color)
    draw.text((x, y - stroke_width), text, font=font, fill=stroke_color)
    draw.text((x, y + stroke_width), text, font=font, fill=stroke_color)

    draw.text(position, text, font=font, fill="white")

    return np.array(image)


def create_text_overlay(text_phrase: str, video_duration: float, video_size: tuple[int, int]) -> List[ImageClip]:
    """
    Создает список анимированных текстовых клипов на основе фразы.
    """
    overlay_clips = []
    if not text_phrase or video_duration <= 2.5:
        return []

    words = text_phrase.split()
    if not words:
        return []

    text_start_time = 1.0
    text_end_time = video_duration - 1.0
    text_total_duration = text_end_time - text_start_time

    if text_total_duration <= 0:
        return []

    duration_per_word = text_total_duration / len(words)

    for i, word in enumerate(words):
        # 1. Рендерим изображение с текстом
        text_image_array = render_text_with_pillow(
            text=word,
            font_path=str(FONT_PATH),
            fontsize=18,
            size=video_size
        )

        # 2. Рассчитываем время старта для текущего слова
        current_word_start = text_start_time + (i * duration_per_word)

        # 3. Создаем ImageClip с правильными параметрами
        txt_clip = (ImageClip(text_image_array, duration=duration_per_word)
                    .with_start(current_word_start)
                    .with_position('center'))

        overlay_clips.append(txt_clip)

    return overlay_clips


def load_phrases(txt_path: Path) -> List[str]:
    if not txt_path.exists():
        print(f"⚠️ Файл с текстом не найден: {txt_path}")
        return []

    print(f'txt_path = {txt_path}')

    with txt_path.open('r', encoding='utf-8') as f:
        phrases = [line.strip() for line in f if line.strip()]

    print(f"✅ Загружено {len(phrases)} фраз.")
    return phrases


def normalize_clips(video_paths: List[Path], size: tuple, fps: int) -> List[VideoFileClip]:
    clips = []
    for path in video_paths:
        if not path.exists():
            print(f"⚠️ Видео файл не найден: {path}")
            continue
        clip = VideoFileClip(str(path), audio=False, target_resolution=size, has_mask=False).with_fps(fps)
        clips.append(clip)
    return clips


def create_short(audio_path: Path, video_paths: List[Path], output_path: Path, config: dict, text_phrase: str):
    clips = normalize_clips(video_paths, config["TARGET_SIZE"], config["FPS"])
    if not clips:
        print(f"❌ Нет доступных клипов для {output_path.name}")
        return

    concatenated_clip = concatenate_videoclips(clips, method="chain")
    final_duration = concatenated_clip.duration
    text_clips = create_text_overlay(text_phrase, final_duration, config["TARGET_SIZE"])

    final_video_with_text = CompositeVideoClip([concatenated_clip] + text_clips)

    final_video_with_text.write_videofile(
        filename=str(output_path),
        fps=config["FPS"],
        audio=str(audio_path),
        audio_codec=config["AUDIO_CODEC"],
        preset=config["PRESET"],
        threads=config["THREADS"],
        ffmpeg_params=FFMPEG_PARAMS,
        codec=config["CODEC"]
    )

    for clip in [final_video_with_text, concatenated_clip] + text_clips:
        if clip:
            clip.close()


def batch_process_shorts(input_csv: Path, text_csv: Path, output_dir: Path, config: dict):
    if not input_csv.exists():
        print(f"❌ Файл CSV не найден: {input_csv}")
        return
    if not FONT_PATH.exists():
        print(f"❌ Файл шрифта не найден: {FONT_PATH}. Скачайте его и положите рядом со скриптом.")
        return
    phrases = load_phrases(text_csv)
    if not phrases:
        print("⚠️ Список фраз пуст, видео будут созданы без текста.")

    with input_csv.open(newline='', encoding='utf-8') as f:
        reader = csv.reader(f, delimiter=';')
        for idx, row in enumerate(reader, 1):
            if len(row) < 6:
                print(f"⚠️ Пропущена строка {idx}, недостаточно элементов: {row}")
                continue

            current_phrase = phrases[idx % len(phrases)] if phrases else ""

            audio = Path(row[0].strip())
            videos = [Path(path.strip()) for path in row[1:6]]
            output_path = output_dir / f"shorts_video_{idx:03d}.mp4"
            print(f"🔧 [{idx}] Обработка видео: {output_path.name}")
            try:
                create_short(audio, videos, output_path, config, current_phrase)
            except Exception as e:
                print(f"💥 Ошибка при создании видео {output_path.name}: {e}")


if __name__ == "__main__":
    batch_process_shorts(INPUT_CSV, TEXT_CSV, OUTPUT_DIR, CONFIG)
