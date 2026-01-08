import os
import csv
from pydub import AudioSegment


def main():
    # === Настройки ===
    CSV_PATH = "audio.csv"  # ваш CSV-файл
    OUTPUT_DIR = "sounds"  # папка для фрагментов
    CSV_DELIM = ";"  # разделитель в CSV ("," или ";")

    # Убедимся, что папка для результата существует
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 1) Чтение CSV
    with open(CSV_PATH, newline='', encoding='utf-8') as f:
        reader = csv.reader(f, delimiter=CSV_DELIM)
        rows = list(reader)

    if not rows or not rows[0]:
        raise ValueError("CSV пуст или первая строка не содержит названия аудио.")

    audio_path = rows[0][0].strip()
    if not os.path.isfile(audio_path):
        raise FileNotFoundError(f"Аудиофайл не найден: {audio_path}")

    # Загрузка основного аудио
    audio = AudioSegment.from_mp3(audio_path)

    # 2) Обработка тайм-кодов
    for idx, row in enumerate(rows[1:], start=1):
        if not row or not row[0].strip():
            continue

        # ожидаем формат "start:end" (например, "12.5:25" или "30:45.75")
        try:
            # print(f'row = {row}')
            start_s, end_s = row[0].split("-")
            # print(f'start = {start_s}')
            start_ms = int((int(start_s.split(":")[0])*60+int(start_s.split(":")[1]))*1000)
            # print(f'start_ms = {start_ms}')
            end_ms = int((int(end_s.split(":")[0])*60+int(end_s.split(":")[1]))*1000)
        except Exception as e:
            print(f"Пропускаю строку {idx + 1}: неверный формат времени (‘{row[0]}’)")
            continue

        if start_ms < 0 or end_ms > len(audio) or start_ms >= end_ms:
            print(f"Пропускаю строку {idx + 1}: некорректные границы ({start_s}–{end_s})")
            continue

        # Вырезаем сегмент
        segment = audio[start_ms:end_ms]

        # Формируем имя файла: <оригинал>_segment_<номер>.mp3
        base = os.path.splitext(os.path.basename(audio_path))[0]
        out_name = f"{base}_segment_{idx:02d}.mp3"
        out_path = os.path.join(OUTPUT_DIR, out_name)

        # Сохраняем
        segment.export(out_path, format="mp3")
        print(f"Saved segment {idx}: {start_s}s–{end_s}s → {out_path}")

    print("Готово!")


if __name__ == '__main__':
    main()
