--4  таблицы users, words, user_words, statistics
-- Таблица пользователей
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Таблица общих слов (для всех пользователей)
CREATE TABLE IF NOT EXISTS common_words (
    id SERIAL PRIMARY KEY,
    russian_word VARCHAR(100) NOT NULL,
    english_word VARCHAR(100) NOT NULL UNIQUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Таблица персональных слов пользователя
CREATE TABLE IF NOT EXISTS user_words (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    russian_word VARCHAR(100) NOT NULL,
    english_word VARCHAR(100) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (user_id, english_word)  -- пользователь не может добавить одно слово дважды
);

-- Таблица статистики изучения (агрегированная по каждому слову)
CREATE TABLE IF NOT EXISTS learning_stats (
    id SERIAL PRIMARY KEY,
    user_id INT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    word_id INT NOT NULL,
    word_type VARCHAR(20) NOT NULL CHECK (word_type IN ('common', 'personal')),
    correct_answers INT NOT NULL DEFAULT 0,
    total_attempts INT NOT NULL DEFAULT 0,
    last_reviewed TIMESTAMP,
    UNIQUE (user_id, word_id, word_type)  -- одна запись статистики на слово для пользователя
);