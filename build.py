import json
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
from pathlib import Path
from search import add, connect, count, ROOT, decode


def download(url):
    try:
        with urlopen(url, timeout=15) as response:
            raw = response.read()
        decode(raw)
        return raw
    except Exception as e:
        print(url, e, flush=True)


if __name__ == '__main__':
    db = connect()
    rows = json.loads((ROOT/'catalog.json').read_text(encoding='utf8'))
    rows += json.loads((ROOT/'views.json').read_text(encoding='utf8'))
    with ThreadPoolExecutor(5) as pool:
        for (link, photo, name), raw in zip(rows, pool.map(download, [r[1] for r in rows])):
            if '/1.webp' not in photo and not db.execute(
                    'SELECT 1 FROM photos WHERE sku=?',(link.split('/')[4],)).fetchone():
                continue
            if raw:
                try:
                    with db:
                        add(db, link.split('/')[4], name.split('/',1)[1], raw)
                except ValueError as e:
                    print(link, e)
    print(count(db))

