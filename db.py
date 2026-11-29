"""Модуль работы с базой данных приложения EnglishCard."""

import random
from pathlib import Path

import psycopg2


DB_CONFIG = {
    "host": "localhost",
    "database": "english_card",
    "user": "postgres",
    "password": "",  # укажите свой пароль от PostgreSQL
}


def get_db_connection():
    """Создаёт и возвращает подключение к PostgreSQL."""
    return psycopg2.connect(**DB_CONFIG)


def init_database():
    """
    Создаёт таблицы и заполняет начальными данными,
    читая SQL-скрипты из папки sql/.
    """
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            # Путь к папке sql/ относительно корня проекта
            sql_dir = Path(__file__).parent / "sql"

            # 1. Создаём таблицы из файла create_tables.sql
            create_script = (sql_dir / "create_tables.sql").read_text(encoding="utf-8")
            cur.execute(create_script)

            # 2. Если таблица common_words пустая — заполняем из seed_data.sql
            cur.execute("SELECT COUNT(*) FROM common_words")
            if cur.fetchone()[0] == 0:
                seed_script = (sql_dir / "seed_data.sql").read_text(encoding="utf-8")
                cur.execute(seed_script)

        conn.commit()
    finally:
        conn.close()


def login_user(username):
    """Возвращает id пользователя, при необходимости создаёт его."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO users (username)
                VALUES (%s)
                ON CONFLICT (username) DO UPDATE
                    SET username = EXCLUDED.username
                RETURNING id
            """, (username,))
            user_id = cur.fetchone()[0]
        conn.commit()
        return user_id
    finally:
        conn.close()


def get_user_words(user_id):
    """Возвращает общие и персональные слова пользователя."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT id, russian_word, english_word, 'common' AS word_type
                FROM common_words
            """)
            common_words = cur.fetchall()

            cur.execute("""
                SELECT id, russian_word, english_word, 'personal' AS word_type
                FROM user_words
                WHERE user_id = %s
            """, (user_id,))
            personal_words = cur.fetchall()
    finally:
        conn.close()

    return [
        {
            "id": row[0],
            "russian_word": row[1],
            "english_word": row[2],
            "word_type": row[3],
        }
        for row in common_words + personal_words
    ]


def add_personal_word(user_id, russian_word, english_word):
    """Добавляет персональное слово. Возвращает False, если такое уже есть."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO user_words (user_id, russian_word, english_word)
                VALUES (%s, %s, %s)
                ON CONFLICT (user_id, english_word) DO NOTHING
            """, (user_id, russian_word, english_word))
            added = cur.rowcount > 0
        conn.commit()
        return added
    finally:
        conn.close()


def delete_personal_word(user_id, word_id):
    """Удаляет персональное слово пользователя и его статистику."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                DELETE FROM user_words
                WHERE user_id = %s AND id = %s
            """, (user_id, word_id))
            deleted = cur.rowcount > 0

            # Удаляем связанную статистику, если слово удалено
            if deleted:
                cur.execute("""
                    DELETE FROM learning_stats
                    WHERE user_id = %s
                      AND word_id = %s
                      AND word_type = 'personal'
                """, (user_id, word_id))
        conn.commit()
        return deleted
    finally:
        conn.close()


def update_stats(user_id, word_id, word_type, is_correct):
    """Обновляет статистику изучения слова."""
    correct = 1 if is_correct else 0
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO learning_stats (
                    user_id, word_id, word_type,
                    correct_answers, total_attempts, last_reviewed
                )
                VALUES (%s, %s, %s, %s, 1, CURRENT_TIMESTAMP)
                ON CONFLICT (user_id, word_id, word_type)
                DO UPDATE SET
                    correct_answers =
                        learning_stats.correct_answers + EXCLUDED.correct_answers,
                    total_attempts = learning_stats.total_attempts + 1,
                    last_reviewed = CURRENT_TIMESTAMP
            """, (user_id, word_id, word_type, correct))
        conn.commit()
    finally:
        conn.close()


def get_statistics(user_id):
    """Возвращает словарь с общей статистикой пользователя."""
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    SUM(total_attempts) AS total_attempts,
                    SUM(correct_answers) AS correct_answers,
                    COUNT(*) AS studied_words
                FROM learning_stats
                WHERE user_id = %s
            """, (user_id,))
            row = cur.fetchone()
    finally:
        conn.close()

    total_attempts = row[0] or 0
    correct_answers = row[1] or 0
    studied_words = row[2] or 0
    accuracy = correct_answers / total_attempts * 100 if total_attempts else 0

    return {
        "total_attempts": total_attempts,
        "correct_answers": correct_answers,
        "studied_words": studied_words,
        "accuracy": accuracy,
    }


def generate_options(correct_word, all_words):
    """
    Формирует 4 варианта ответа для викторины:
    1 правильный + 3 случайных неправильных.
    Учитывает пересечение ID между таблицами и дубликаты переводов.
    """
    correct_key = (correct_word["id"], correct_word["word_type"])
    used_translations = {correct_word["english_word"].lower()}
    other_words = []

    for word in all_words:
        key = (word["id"], word["word_type"])
        translation = word["english_word"].lower()
        # Пропускаем правильное слово и дубликаты переводов
        if key == correct_key or translation in used_translations:
            continue
        used_translations.add(translation)
        other_words.append(word)

    wrong_options = random.sample(other_words, min(3, len(other_words)))
    options = [correct_word] + wrong_options
    random.shuffle(options)
    return options
