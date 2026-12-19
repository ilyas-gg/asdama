import time
import streamlit as st
from search import ROOT, add, connect, count, decode, rank, decide, url, model

st.set_page_config(page_title='ASDAMA · Поиск по фото', layout='wide')
db = connect()
n = count(db)
st.caption(f'ASDAMA    /    WILDBERRIES     •     {n} карточек     •     DINOv2 Small')
st.title('Поиск игрушки по фото')
st.caption(f"В индексе {db.execute('SELECT count(*) FROM photos').fetchone()[0]} фото продавца. Снимки покупателей хранятся отдельно.")
st.caption('Загрузите один снимок. Для лучшего результата оставьте в кадре только игрушку.')
with st.sidebar:
    st.header('Каталог')
    st.metric('Артикулов в базе', n)
    with st.expander('Добавить фото из карточки'):
        sku = st.text_input('Артикул')
        name = st.text_input('Точное название')
        images = st.file_uploader('Только фото продавца', ['jpg','jpeg','png','webp'], True)
        if st.button('Добавить в индекс', disabled=not images):
            try:
                with db:
                    for image in images:
                        add(db, sku, name, image.getvalue())
                st.rerun()
            except (ValueError, OSError) as exc:
                st.error(str(exc))
    with st.expander('Пороги поиска'):
        low = st.slider('Минимальное сходство', .0, .99, .42)
        high = st.slider('Для точного ответа', low, 1., max(low,.46))
        gap = st.slider('Отрыв от второго места', .0, .3, .06)
        st.caption('Экспериментальные значения. Сходство не является вероятностью.')
left, right = st.columns([1,2],gap='large')
with left:
    file = st.file_uploader('Снимок для поиска', ['jpg','jpeg','png','webp'])
    st.caption('Фото запроса не сохраняется в каталоге.')
    examples = sorted((ROOT/'reviews').glob('*.webp'))
    example = None
    if not file and examples:
        example = st.selectbox('Или выберите снимок из отзывов', [None]+examples,
            format_func=lambda p: 'Выбрать пример' if p is None else 'Фото '+p.stem)
    if file or example:
        raw = file.getvalue() if file else example.read_bytes()
        try:
            st.image(decode(raw),width='stretch')
        except (ValueError,OSError) as exc:
            st.error(str(exc))
            st.stop()
with right:
    if not n:
        st.warning('База пуста. Запустите build.py или добавьте карточки через боковую панель.')
    elif file or example:
        with st.spinner('Сравниваем с каталогом…'):
            model()
            start = time.perf_counter()
            status, hits = decide(rank(db, raw), low, high, gap)
        if status == 'missing':
            st.info('Товар не найден в тестовой базе')
        elif status == 'found':
            st.success('Товар найден')
        else:
            st.warning('Точный товар не определён. Возможные варианты')
        st.caption(f'Поиск занял {time.perf_counter()-start:.2f} с')
        if example:
            import json
            source = json.loads((ROOT/'reviews'/'labels.json').read_text(encoding='utf8'))[example.name]
            with st.expander('Сверить с карточкой из отзыва'):
                st.write(f"Артикул {source['sku']} · [Карточка WB]({source['url']})")
                exists = db.execute('SELECT 1 FROM photos WHERE sku=?',(source['sku'],)).fetchone()
                st.write('Есть в базе' if exists else 'Вне тестовой базы')
        for col, (score, code, key) in zip(st.columns(max(1,len(hits))),hits):
            title, photo = db.execute('SELECT title,photo FROM photos WHERE rowid=?',(key,)).fetchone()
            with col.container(border=True):
                st.image(decode(photo),width=260)
                st.text(title)
                st.caption(f'Артикул {code} · Сходство {score:.3f}')
                st.link_button('Открыть на Wildberries ↗',url(code))
    else:
        st.subheader('Из тестовой подборки')
        for col,(title,code,photo) in zip(st.columns(3),db.execute('SELECT title,sku,photo FROM photos GROUP BY sku ORDER BY min(rowid) LIMIT 3')):
            with col:
                st.image(decode(photo),width='stretch')
                st.text(title)
                st.caption(code)
db.close()

