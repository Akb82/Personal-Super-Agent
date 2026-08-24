# JournalClub.io — персональная база знаний

Конспекты ежедневной рассылки [JournalClub.io](https://journalclub.io):
каждое письмо разбирает одну научную статью. Здесь по каждому выпуску есть
структурированная заметка своими словами — суть, метод, результаты,
ограничения и честная оценка применимости к моим проектам.

Заметки написаны пересказом, а не копированием: текст письма и абзацы статей
не воспроизводятся, цитата допускается не более одной на заметку и короче
15 слов.

## Покрытие

| | |
|---|---|
| Период | 2026-01-10 — 2026-08-22 |
| Выпусков | 225 |
| Пропущенных дней | 0 |
| Заметок | 225 |
| Обновлено | 2026-08-22 |

Источник: письма от `noreply@newsletter.journalclub.io` (запрос
`from:noreply@newsletter.journalclub.io in:anywhere`). Даты берутся из
заголовка письма; в двух случаях (2026-02-09 и 2026-02-26) дата в теле
письма расходится с заголовком — приоритет отдан заголовку.

## Структура

```
journalclub/
├── index.csv          # date, title, topic, gmail_message_id, note_path
├── notes/             # YYYY-MM-DD.md — по одной заметке на выпуск
├── errors.md          # письма с аномалиями
├── validate.py        # проверка целостности index.csv и заметок
└── README.md
```

Формат заметки — YAML-шапка (`date`, `title`, `topics`, `gmail_message_id`,
`source_url`, `relevance`) и пять разделов: **Суть**, **Метод**,
**Результаты**, **Ограничения**, **Применимость**. Если письмо не приводит
числовых результатов, в разделе «Результаты» это сказано прямо — цифры не
додумываются.

Проверка целостности:

```bash
python3 journalclub/validate.py --expected 225 --check-notes
```

## Словарь тем

43 категории, по одной-две на выпуск (в скобках — число выпусков):

machine-learning (48), deep-learning (29), computer-vision (24),
physics-simulation (20), materials-chemistry (16), cybersecurity (16),
nlp-llm (15), clinical-health (14), hci-human-factors (13),
governance-policy (13), time-series (12), medical-imaging (12),
manufacturing-industry (12), generative-models (12), data-management (12),
llm-agents (11), finance-economics (11), computing-hardware (11),
wireless-iot (10), robotics (10), anomaly-detection (10), privacy (9),
networking (9), software-engineering (8), energy-power-systems (8),
information-retrieval (7), edge-computing (6), earth-climate-science (6),
bioinformatics (6), uav-drones (5), transportation-traffic (5),
surveillance-video (5), renewables (5), cloud-hpc (5), climate-weather (5),
agriculture (5), quantum (4), federated-learning (4), cryptography (4),
civil-infrastructure (4), autonomous-driving (3), ai-governance (3),
adversarial-ml (3)

## Заметки по проектам

Поле `relevance` в шапке заметки. Одна заметка может относиться к нескольким
проектам, поэтому сумма больше 225.

| Проект | Заметок | Область |
|---|---:|---|
| `ai-infra` | 97 | ЦОДы, GPU-кластеры, планирование нагрузок, edge, LLM |
| `telecom-networks` | 70 | FWA, Wi-Fi, магистральные сети, RDMA, радио |
| `energy` | 53 | солнце, ветер, гидро, сети, потери, накопители |
| `transport-city` | 43 | трафик, платные дороги, видеонаблюдение, ANPR, LEZ |
| `finance` | 32 | прогнозирование, фрод, оценка компаний |
| `ai-governance` | 25 | регулирование ИИ, аудит, ответственность |
| — (`none`) | 33 | прямого применения нет |

Заметок хотя бы с одним проектом: **192 из 225** (85%).

## Доступ к полным выпускам по подписке

Заметки собраны по письмам. Полные выпуски — видео, аудио и ссылка на
оригинальную статью — доступны на journalclub.io по подписке.

**Учётные данные.** Токен доступа в каждом письме свой; постоянен только
идентификатор аккаунта. Поэтому в `source_url` заметок токен намеренно
вырезан. В репозиторий учётные данные не коммитятся — за этим следит
`.gitignore`.

**Выгрузка.** `tools/fetch_episodes.py` берёт слаги из `notes/*.md`,
скачивает страницы выпусков и разрешает ссылку «Read the Original Paper»
в конечный адрес статьи у издателя:

```bash
export JC_COOKIE='...'      # cookie сессии из браузера, один ключ на все выпуски
python3 journalclub/tools/fetch_episodes.py --out data/jc --limit 3   # проба
python3 journalclub/tools/fetch_episodes.py --out data/jc             # все 225
```

Результат — `data/jc/papers.csv` (date, slug, paper_url, publisher) и кэш
страниц. Повторный запуск пропускает уже скачанное.

**Сетевые требования.** Скрипту нужен доступ к `journalclub.io` и к сайтам
издателей. В облачных сессиях с ограничивающей сетевой политикой он не
отработает — запускать локально либо расширить список разрешённых доменов
в настройках окружения.
