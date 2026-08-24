#!/usr/bin/env python3
"""Выгрузка выпусков JournalClub.io по подписке и разрешение ссылок на статьи.

Что делает
----------
1. Берёт слаги выпусков из journalclub/notes/*.md (поле source_url).
2. Для каждого выпуска скачивает страницу эпизода, используя учётные данные
   подписки, и складывает HTML в кэш.
3. Находит на странице кнопку "Read the Original Paper" (ссылка вида
   journalclub.io/track/...), проходит по редиректу и записывает конечный
   адрес статьи у издателя.
4. Пишет papers.csv: date, slug, paper_url, publisher.

Учётные данные
--------------
Ни один секрет не хранится в репозитории и не пишется в вывод. Способы:

  JC_COOKIE   — cookie сессии из браузера. Один ключ на все выпуски,
                самый удобный вариант для массовой выгрузки.
                Скопировать: DevTools -> Application -> Cookies -> journalclub.io

  JC_TOKENS   — путь к TSV "slug<TAB>token" (по токену из каждого письма).
                Нужен, если cookie недоступна.

Запуск
------
  # в терминале
  export JC_COOKIE='...'

  # в десктопном приложении: положить в .env в корне репозитория
  #   JC_COOKIE=...
  python3 journalclub/tools/fetch_episodes.py --out data/jc

  # только часть, для проверки
  python3 journalclub/tools/fetch_episodes.py --out data/jc --limit 3

Повторный запуск пропускает уже скачанное, так что прерывать безопасно.
"""

import argparse
import csv
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))


def load_dotenv():
    """Подхватить .env из корня репозитория.

    Десктопное приложение Claude Code не наследует переменные окружения из
    шелла, поэтому export перед запуском до него не долетает. Файл .env
    закрыт .gitignore, так что учётные данные в репозиторий не попадут.
    Уже заданные переменные окружения имеют приоритет.
    """
    path = os.path.join(REPO, ".env")
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, val = line.partition("=")
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key and key not in os.environ:
                os.environ[key] = val

NOTES = os.path.normpath(os.path.join(HERE, "..", "notes"))
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"

SOURCE_RE = re.compile(r"^source_url: (\S+)", re.M)
DATE_RE = re.compile(r"^date: (\S+)", re.M)
TRACK_RE = re.compile(r'href="(https://journalclub\.io/track/[A-Za-z0-9]+)"[^>]*>\s*Read the Original Paper', re.S)


def read_episodes():
    """Слаг и дата каждого выпуска из заметок."""
    out = []
    for name in sorted(os.listdir(NOTES)):
        if not name.endswith(".md"):
            continue
        head = open(os.path.join(NOTES, name), encoding="utf-8").read(2000)
        url = SOURCE_RE.search(head)
        date = DATE_RE.search(head)
        if not url or not date:
            print(f"пропуск {name}: нет source_url или date", file=sys.stderr)
            continue
        slug = url.group(1).rstrip("/").rsplit("/", 1)[-1]
        out.append((date.group(1), slug))
    return out


def load_tokens(path):
    tokens = {}
    if not path:
        return tokens
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            if line.strip() and not line.startswith("#"):
                slug, _, tok = line.rstrip("\n").partition("\t")
                tokens[slug] = tok
    return tokens


def opener(cookie):
    """Не следовать редиректам автоматически — конечный адрес нужен нам самим."""
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None

    op = urllib.request.build_opener(NoRedirect)
    op.addheaders = [("User-Agent", UA)]
    if cookie:
        op.addheaders.append(("Cookie", cookie))
    return op


def get(op, url, follow=True, tries=3):
    """Вернуть (код, тело, конечный_url). Редиректы проходим вручную."""
    seen = 0
    while True:
        for attempt in range(tries):
            try:
                with op.open(url, timeout=60) as resp:
                    return resp.getcode(), resp.read().decode("utf-8", "replace"), url
            except urllib.error.HTTPError as e:
                if e.code in (301, 302, 303, 307, 308):
                    loc = e.headers.get("Location")
                    if not follow or not loc or seen >= 8:
                        return e.code, "", urllib.parse.urljoin(url, loc or url)
                    url = urllib.parse.urljoin(url, loc)
                    seen += 1
                    break
                if e.code in (429, 500, 502, 503, 504) and attempt < tries - 1:
                    time.sleep(2 ** attempt * 3)
                    continue
                return e.code, "", url
            except Exception as e:
                if attempt == tries - 1:
                    print(f"  сеть: {type(e).__name__}", file=sys.stderr)
                    return 0, "", url
                time.sleep(2 ** attempt * 3)
        else:
            return 0, "", url


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="data/jc", help="каталог для кэша и papers.csv")
    ap.add_argument("--limit", type=int, help="обработать только первые N выпусков")
    ap.add_argument("--delay", type=float, default=1.5, help="пауза между запросами, с")
    ap.add_argument("--tokens", default=os.environ.get("JC_TOKENS"),
                    help="TSV slug<TAB>token; по умолчанию из JC_TOKENS")
    args = ap.parse_args()

    load_dotenv()
    cookie = os.environ.get("JC_COOKIE", "")
    tokens = load_tokens(args.tokens)
    if not cookie and not tokens:
        sys.exit("нужны учётные данные подписки — без них страница выпуска\n"
                 "отдаёт только тизер. Любой из двух способов:\n"
                 f"  1) файл {os.path.join(REPO, '.env')} со строкой JC_COOKIE=...\n"
                 "  2) переменная окружения: export JC_COOKIE='...'")

    pages = os.path.join(args.out, "pages")
    os.makedirs(pages, exist_ok=True)
    op = opener(cookie)

    episodes = read_episodes()
    if args.limit:
        episodes = episodes[:args.limit]
    print(f"выпусков к обработке: {len(episodes)}")

    rows, hits, misses = [], 0, 0
    for i, (date, slug) in enumerate(episodes, 1):
        cached = os.path.join(pages, f"{date}.html")
        if os.path.exists(cached) and os.path.getsize(cached) > 2000:
            html = open(cached, encoding="utf-8").read()
        else:
            url = f"https://journalclub.io/episodes/{slug}"
            if slug in tokens:
                url += "?token=" + urllib.parse.quote(tokens[slug])
            code, html, _ = get(op, url)
            if code != 200 or len(html) < 2000:
                print(f"[{i}/{len(episodes)}] {date} — не получено (HTTP {code})")
                misses += 1
                time.sleep(args.delay)
                continue
            open(cached, "w", encoding="utf-8").write(html)
            time.sleep(args.delay)

        track = TRACK_RE.search(html)
        paper_url, publisher = "", ""
        if track:
            _, _, final = get(op, track.group(1), follow=True)
            if final and "journalclub.io" not in final:
                paper_url = final
                publisher = urllib.parse.urlparse(final).netloc
                hits += 1
            time.sleep(args.delay)

        rows.append({"date": date, "slug": slug,
                     "paper_url": paper_url, "publisher": publisher})
        print(f"[{i}/{len(episodes)}] {date} -> {publisher or 'ссылка не найдена'}")

    out_csv = os.path.join(args.out, "papers.csv")
    with open(out_csv, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["date", "slug", "paper_url", "publisher"])
        w.writeheader()
        w.writerows(rows)

    print(f"\nстраниц в кэше   : {len(rows)}")
    print(f"ссылок на статьи : {hits}")
    print(f"не получено      : {misses}")
    print(f"результат        : {out_csv}")


if __name__ == "__main__":
    main()
