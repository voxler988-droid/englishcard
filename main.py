"""Главный файл Streamlit-приложения EnglishCard."""

import random
import streamlit as st

from db import (
    init_database,
    login_user,
    get_user_words,
    add_personal_word,
    delete_personal_word,
    update_stats,
    get_statistics,
    generate_options,
)


def render_sidebar():
    """Боковая панель с авторизацией."""
    with st.sidebar:
        st.header("👤 Авторизация")

        if 'user_id' not in st.session_state:
            username = st.text_input("Введите ваше имя:", placeholder="Например: Алекс")
            if st.button("Войти", use_container_width=True):
                if username.strip():
                    user_id = login_user(username.strip())
                    st.session_state.user_id = user_id
                    st.session_state.username = username.strip()
                    st.rerun()
                else:
                    st.error("❌ Введите имя!")
        else:
            st.success(f"Привет, {st.session_state.username}! 👋")
            st.write(f"Ваш ID: {st.session_state.user_id}")

            if st.button("🚪 Выйти", use_container_width=True):
                del st.session_state.user_id
                del st.session_state.username
                if 'current_word' in st.session_state:
                    del st.session_state.current_word
                if 'last_result' in st.session_state:
                    del st.session_state.last_result
                st.rerun()


def render_study_tab(words):
    """Вкладка изучения слов."""
    st.subheader("📖 Изучение слов")

    if not words:
        st.warning("⚠️ Нет слов для изучения. Добавьте слова во вкладке 'Добавить слово'.")
        return

    # Инициализация текущего слова и результата в session_state
    if 'current_word' not in st.session_state:
        st.session_state.current_word = random.choice(words)
    if 'last_result' not in st.session_state:
        st.session_state.last_result = None

    current_word = st.session_state.current_word

    # Если есть результат предыдущей попытки, показываем его и кнопку "Дальше"
    if st.session_state.last_result:
        res = st.session_state.last_result
        if res['is_correct']:
            st.success(
                f"✅ Правильно! **{current_word['russian_word']}** = {current_word['english_word']}")
        else:
            st.error(f"❌ Неправильно. Правильный ответ: **{current_word['english_word']}**")

        st.divider()
        if st.button("🔄 Следующее слово", use_container_width=True, type="primary"):
            st.session_state.current_word = random.choice(words)
            st.session_state.last_result = None
            st.rerun()
        return  # Прерываем выполнение, чтобы не показывать кнопки вариантов

    # Показываем слово на русском
    st.markdown("### Переведите слово:")
    st.markdown(f"## 🎯 **{current_word['russian_word']}**")

    # Генерируем варианты ответов
    options = generate_options(current_word, words)

    # Создаём 4 кнопки в 2 строки по 2
    col1, col2 = st.columns(2)

    for i, option in enumerate(options):
        col = col1 if i < 2 else col2
        with col:
            # Уникальный ключ с учетом word_type для предотвращения конфликтов
            btn_key = f"btn_{option['word_type']}_{option['id']}_{i}"
            if st.button(option['english_word'], key=btn_key, use_container_width=True):
                # ПРАВИЛЬНАЯ ПРОВЕРКА: сравниваем и id, и word_type
                is_correct = (
                    option['id'] == current_word['id'] and
                    option['word_type'] == current_word['word_type']
                )

                # Обновляем статистику в БД
                update_stats(
                    st.session_state.user_id,
                    current_word['id'],
                    current_word['word_type'],
                    is_correct
                )

                # Сохраняем результат и перезагружаем страницу для его отображения
                st.session_state.last_result = {'is_correct': is_correct}
                st.rerun()


def render_add_word_tab():
    """Вкладка добавления слова."""
    st.subheader("➕ Добавить новое слово")

    russian_word = st.text_input("Слово на русском:", placeholder="например: яблоко")
    english_word = st.text_input("Перевод на английский:", placeholder="например: apple")

    if st.button("✅ Добавить слово", use_container_width=True):
        if russian_word.strip() and english_word.strip():
            success = add_personal_word(
                st.session_state.user_id,
                russian_word.strip(),
                english_word.strip()
            )

            if success:
                st.success(f"✅ Слово '{russian_word}' = '{english_word}' добавлено!")
                words = get_user_words(st.session_state.user_id)
                personal_count = len([w for w in words if w['word_type'] == 'personal'])
                st.info(f"📊 Теперь у вас {personal_count} персональных слов")
            else:
                st.warning("⚠️ Это слово уже есть в вашем словаре.")
        else:
            st.error("❌ Заполните оба поля!")


def render_delete_word_tab(words):
    """Вкладка удаления слова."""
    st.subheader("🗑️ Удалить слово")

    personal_words = [w for w in words if w['word_type'] == 'personal']

    if not personal_words:
        st.info("ℹ️ У вас нет персональных слов для удаления.")
        st.write(
            "Вы можете удалять только слова, которые добавили сами. "
            "Общие слова удалить нельзя."
        )
        return

    st.write(f"У вас {len(personal_words)} персональных слов:")
    st.divider()

    for word in personal_words:
        col1, col2, col3 = st.columns([2, 2, 1])

        with col1:
            st.write(f"**{word['russian_word']}**")
        with col2:
            st.write(f"= {word['english_word']}")
        with col3:
            # Уникальный ключ с учетом word_type
            btn_key = f"del_{word['word_type']}_{word['id']}"
            if st.button("🗑️", key=btn_key, help=f"Удалить слово '{word['russian_word']}'"):
                success = delete_personal_word(st.session_state.user_id, word['id'])
                if success:
                    st.success(f"✅ Слово '{word['russian_word']}' удалено!")
                    st.rerun()
                else:
                    st.error("❌ Не удалось удалить слово")


def render_statistics_tab(user_id):
    """Вкладка статистики."""
    st.subheader("📊 Статистика изучения")

    stats = get_statistics(user_id)

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric(label="📝 Всего попыток", value=stats['total_attempts'])
    with col2:
        st.metric(label="✅ Правильных ответов", value=stats['correct_answers'])
    with col3:
        accuracy_str = f"{stats['accuracy']:.1f}%"
        st.metric(
            label="🎯 Точность",
            value=accuracy_str,
            delta=accuracy_str if stats['total_attempts'] > 0 else None
        )

    st.divider()

    if stats['total_attempts'] > 0:
        st.write(f"**Изучено слов:** {stats['studied_words']}")
        st.write(f"**Всего попыток:** {stats['total_attempts']}")
        st.write(f"**Правильных ответов:** {stats['correct_answers']}")
        st.write(f"**Неправильных ответов:** {stats['total_attempts'] - stats['correct_answers']}")
        st.write(f"**Точность:** {stats['accuracy']:.2f}%")
    else:
        st.info("ℹ️ Вы ещё не начинали изучение. Перейдите на вкладку 'Изучение', чтобы начать!")


def render_schema():
    """Отображение схемы базы данных."""
    st.subheader("📐 Схема базы данных")

    st.markdown("""
    ### Таблицы:

    **1. users** — пользователи приложения
    - `id` (PRIMARY KEY)
    - `username` (UNIQUE)
    - `created_at`

    **2. common_words** — общие слова для всех пользователей
    - `id` (PRIMARY KEY)
    - `russian_word`
    - `english_word` (UNIQUE)
    - `created_at`

    **3. user_words** — персональные слова пользователя
    - `id` (PRIMARY KEY)
    - `user_id` (FOREIGN KEY → users)
    - `russian_word`
    - `english_word`
    - `created_at`

    **4. learning_stats** — статистика изучения
    - `id` (PRIMARY KEY)
    - `user_id` (FOREIGN KEY → users)
    - `word_id`
    - `word_type` ('common' или 'personal')
    - `correct_answers`
    - `total_attempts`
    - `last_reviewed`
    """)


def main():
    """Главная функция приложения."""
    st.set_page_config(
        page_title="EnglishCard - Изучение английского",
        page_icon="📚",
        layout="wide"
    )

    st.title("📚 EnglishCard - Изучай английский с удовольствием!")

    # Инициализация БД (создание таблиц и заполнение начальными словами)
    init_database()

    # Боковая панель с авторизацией
    render_sidebar()

    # Основной контент в зависимости от авторизации
    if 'user_id' in st.session_state:
        words = get_user_words(st.session_state.user_id)

        tab1, tab2, tab3, tab4, tab5 = st.tabs([
            "📖 Изучение",
            "➕ Добавить слово",
            "🗑️ Удалить слово",
            "📊 Статистика",
            "📐 Схема БД"
        ])

        with tab1:
            render_study_tab(words)
        with tab2:
            render_add_word_tab()
        with tab3:
            render_delete_word_tab(words)
        with tab4:
            render_statistics_tab(st.session_state.user_id)
        with tab5:
            render_schema()
    else:
        st.info("👈 Пожалуйста, войдите в систему через боковую панель слева.")

        st.markdown("""
        ### 🎉 Добро пожаловать в EnglishCard!

        Это приложение поможет вам изучать английские слова с помощью интерактивных карточек.

        **Что вы можете делать:**
        - 📖 **Изучать слова** — отвечайте на вопросы и проверяйте свои знания
        - ➕ **Добавлять слова** — создавайте свой персональный словарь
        - 🗑️ **Удалять слова** — убирайте ненужные слова из своего словаря
        - 📊 **Отслеживать статистику** — смотрите свой прогресс

        **Как начать:**
        1. Введите ваше имя в боковой панели слева 👈
        2. Нажмите кнопку "Войти"
        3. Начните изучать слова!

        ---
        💡 **Совет:** Начните с общих слов (цвета, местоимения),
         а затем добавляйте свои собственные слова, которые хотите выучить.
        """)


if __name__ == "__main__":
    main()
