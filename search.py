from pathlib import Path
from functools import lru_cache
import sqlite3
import io
import numpy as np
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parent


def connect(path=ROOT / 'index.db'):
    db = sqlite3.connect(path)
    db.execute("""CREATE TABLE IF NOT EXISTS photos(
        sku TEXT, title TEXT, photo BLOB UNIQUE, vector BLOB)""")
    return db


def decode(raw):
    with Image.open(io.BytesIO(raw)) as im:
        if im.width * im.height > 24000000:
            raise ValueError('Фото больше 24 Мп')
        return ImageOps.exif_transpose(im).convert('RGB')


@lru_cache(maxsize=1)
def model():
    import onnxruntime as ort
    path = ROOT / 'model.onnx'
    if not path.exists():
        from huggingface_hub import hf_hub_download
        path = hf_hub_download('Xenova/dinov2-small', 'onnx/model.onnx')
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    return ort.InferenceSession(str(path), opts, providers=['CPUExecutionProvider'])


def encode(raw):
    image = decode(raw)
    image = image.resize((224, 224), Image.Resampling.BICUBIC)
    x = np.asarray(image) / 255.
    x = (x - [.485, .456, .406]) / [.229, .224, .225]
    session = model()
    inputs = {session.get_inputs()[0].name: x.transpose(2, 0, 1)[None].astype('f')}
    features = session.run(None, inputs)[0]
    patch = features[0,1:].reshape(8,2,8,2,-1).mean(axis=(1,3)).reshape(64,-1)
    v = np.vstack([features[0,0],patch])
    return v / np.linalg.norm(v,axis=1,keepdims=True)


def add(db, sku, title, raw):
    sku, title = sku.strip(), title.strip()
    if not sku.isdecimal() or not title:
        raise ValueError('Нужны числовой артикул и название')
    old = db.execute('SELECT title FROM photos WHERE sku=?', (sku,)).fetchone()
    if old and old[0] != title:
        raise ValueError('У артикула уже есть другое название')
    if not old and count(db) >= 150:
        raise ValueError('В базе уже 150 карточек')
    known = db.execute('SELECT sku FROM photos WHERE photo=?', (raw,)).fetchone()
    if known:
        if known[0] != sku:
            raise ValueError('Это фото принадлежит другой карточке')
        return
    db.execute('INSERT INTO photos VALUES(?,?,?,?)',
               (sku, title, raw, encode(raw).tobytes()))


def count(db):
    return db.execute('SELECT count(DISTINCT sku) FROM photos').fetchone()[0]


def rank(db, raw):
    query = encode(raw)
    groups = {}
    sql = 'SELECT rowid,sku,vector FROM photos ORDER BY rowid'
    for key, sku, vector in db.execute(sql):
        gallery = np.frombuffer(vector, dtype='f').reshape(query.shape)
        local = query[1:] @ gallery[1:].T
        forward = np.sort(local.max(axis=1))[-16:].mean()
        reverse = np.sort(local.max(axis=0))[-16:].mean()
        global_score = float(query[0] @ gallery[0])
        main = .25 * global_score + .75 * forward
        balanced = .25 * global_score + .375 * (forward + reverse)
        groups.setdefault(sku, []).append((main, balanced, key))

    result = []
    for sku, views in groups.items():
        # The first imported view is the catalog cover.
        cover, _, key = views[0]
        strongest = sorted((v[1] for v in views), reverse=True)[:2]
        score = .5 * cover + .5 * np.mean(strongest)
        result.append((float(score), sku, key))
    return sorted(result, reverse=True)


def decide(rows, low=.42, high=.46, gap=.06):
    if not rows or rows[0][0] < low:
        return 'missing', []
    top = rows[0][0]
    if len(rows) >= 10:
        scores = np.asarray([r[0] for r in rows])
        # Relative evidence across distinct products, not individual photos.
        z = (top - scores.mean()) / max(scores.std(), 1e-8)
        if top < .8 and (z < 2.2 or (z < 2.8 and top - rows[1][0] < .015)):
            return 'missing', []
    elif len(rows) >= 2 and top < .8 and top - rows[1][0] < .015:
        return 'missing', []
    if top >= high and (len(rows) == 1 or top - rows[1][0] >= gap):
        return 'found', rows[:1]
    return 'uncertain', [r for r in rows[:3] if r[0] >= low-.03 and top-r[0] <= .06]


def url(sku):
    return f'https://www.wildberries.by/catalog/{sku}/detail.aspx'

