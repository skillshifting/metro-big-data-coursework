<div align="center">

# Московское метро · Аналитика пассажиропотока

**От открытых данных Москвы — до интерактивных дашбордов.**

Хранилище данных, аналитические витрины и визуализация пассажиропотока Московского метрополитена.

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![dbt](https://img.shields.io/badge/dbt-аналитические_витрины-FF694B?style=flat-square&logo=dbt&logoColor=white)
![Apache Superset](https://img.shields.io/badge/Apache_Superset-дашборды-20A6C9?style=flat-square&logo=apachesuperset&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)

[Дашборды](#дашборды) · [Запуск](#запуск) · [Архитектура](#архитектура) · [План проекта](ROADMAP.md)

| Дашборды | Визуализации | Кварталы | Названия станций |
|:---:|:---:|:---:|:---:|
| **4** | **35** | **22** | **263** |

</div>

## Дашборды

### 01 / Общая картина

Ключевые показатели, квартальная динамика, сезонность и сопоставимый рост год к году — на одном экране.

[![Обзор пассажиропотока: показатели, динамика и сезонность](reports/screenshots/metro-overview.png)](reports/screenshots/metro-overview.png)

<p align="center"><sub>Реальный скриншот Apache Superset · I квартал 2021 — II квартал 2026</sub></p>

### 02–03 / От станции до карты города

<table>
  <tr>
    <td width="50%" valign="top">
      <strong>Станции и линии</strong><br>
      Рейтинги станций, динамика линий и тепловая карта.
      <br><br>
      <a href="reports/screenshots/metro-stations.png"><img src="reports/screenshots/metro-stations.png" alt="Дашборд станций и линий метро" width="100%"></a>
    </td>
    <td width="50%" valign="top">
      <strong>География пассажиропотока</strong><br>
      Станции на карте, округа и наиболее загруженные районы.
      <br><br>
      <a href="reports/screenshots/metro-geography.png"><img src="reports/screenshots/metro-geography.png" alt="Географическая схема станций и распределение потока по районам" width="100%"></a>
    </td>
  </tr>
</table>

<p align="center"><sub>Нажмите на скриншот, чтобы открыть его в полном размере.</sub></p>

<details>
<summary><strong>04 / Качество данных — полнота периодов, нулевые значения и геопривязка</strong></summary>

![Дашборд контроля качества данных](reports/screenshots/metro-quality.png)

</details>

<details>
<summary><strong>Фильтры в действии — обзор за 2025 год</strong></summary>

Срезы по году, кварталу, линии и станции позволяют перейти от общей истории к конкретной выборке.

![Обзор пассажиропотока с применённым фильтром за 2025 год](reports/screenshots/metro-overview-filtered-2025.png)

</details>

## Запуск

Для **уже настроенного проекта** с заполненной БД и сохранёнными Docker volumes:

```bash
docker compose up -d
```

Откройте [Apache Superset](http://localhost:8088) и войдите под существующей учётной записью.

| Дашборд | Что внутри |
|---|---|
| [Обзор](http://localhost:8088/superset/dashboard/metro-overview/) | Входы и выходы, сезонность, рост год к году |
| [Станции и линии](http://localhost:8088/superset/dashboard/metro-stations/) | Рейтинги, тепловая карта, сравнение линий |
| [География](http://localhost:8088/superset/dashboard/metro-geography/) | Карта станций, районы и округа |
| [Качество данных](http://localhost:8088/superset/dashboard/metro-quality/) | Полнота, нулевой поток, географическое покрытие |

Выберите значения в панели слева и нажмите **Apply filters**. Фильтры разных страниц независимы; на страницах станций и географии изначально выбран 2025 год.

> Это не установка с нуля: нужны настроенный `.env`, заполненный `core` и инициализированный Superset. Для фоновой карты задайте `MAPBOX_API_KEY` в `.env` и пересоздайте сервис: `docker compose up -d --no-deps superset`. Не добавляйте `.env` в Git.

## Архитектура

```text
Открытые данные Москвы · CSV
            │
            ▼
    staging · очищенные исходные данные
            │
            ▼
       core · сущности и связи
            │
            ▼
       mart · аналитические витрины
            │
            ▼
    Apache Superset · 4 дашборда
```

**PostgreSQL 16** хранит данные, **dbt** формирует аналитические таблицы, **Apache Superset** отвечает за визуализацию, **Docker Compose** запускает инфраструктуру.

<details>
<summary><strong>Аналитические витрины</strong></summary>

| Таблица в схеме `mart` | Назначение |
|---|---|
| `passenger_flow_by_station` | Поток по станциям |
| `passenger_flow_by_line` | Поток по линиям |
| `passenger_flow_by_period` | Поток по годам и кварталам |
| `passenger_flow_change_by_period` | Изменение относительно предыдущего квартала |
| `passenger_flow_by_district` | Поток по районам Москвы |
| `passenger_flow_station_ranking` | Рейтинг станций |

Эти таблицы формирует dbt. Отдельная SQL-витрина `mart.metro_dashboard_flow` управляется файлом [`sql/04_dashboard_view.sql`](sql/04_dashboard_view.sql): одна строка на **станцию × линию × квартал**, календарь, география, сопоставимые наблюдения и признаки качества.

</details>

## Данные и методика

Источники — [портал открытых данных правительства Москвы](https://data.mos.ru):

- [Пассажиропоток по станциям](https://data.mos.ru/opendata/62743).
- [Входы и выходы вестибюлей](https://data.mos.ru/opendata/624).
- [Справочник станций](https://data.mos.ru/opendata/2278).

Снимок проекта содержит **6 448 строк фактов** за **I квартал 2021 — II квартал 2026**.

> **Как читать показатели.** Входы и выходы — зарегистрированные события, а не уникальные пассажиры. Поток = входы + выходы, не число поездок. Рост год к году считается только по сопоставимым парам «станция + линия». Неполный 2026 год нельзя напрямую сравнивать с полным 2025.

Район станции определяется по большинству её вестибюлей на линии, координаты — по их среднему положению. Записи без геопривязки сохраняются в итогах; нулевой поток не объявляется автоматически ошибкой. Источник не содержит часов пик, дней недели или загрузки поездов. Объём данных небольшой: проект демонстрирует архитектуру аналитического хранилища, а не масштаб Spark/Hadoop.

<details>
<summary><strong>Повторная сборка дашбордов и проверки</strong></summary>

Выполняйте команды из корня проекта. Требуются заполненный `core`, подключение Superset с именем `PostgreSQL` и пользователь `admin`.

```bash
docker exec -i metro_postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/04_dashboard_view.sql
docker cp scripts/build_superset_dashboards.py metro_superset:/app/metro_dashboards.py
docker exec metro_superset /app/.venv/bin/python /app/metro_dashboards.py
```

Сборщик обновляет только собственные объекты с ключами `МЕТРО · …` и `metro-…`, без дубликатов. Ручные изменения этих объектов заменяются. Перед сборкой создаётся резервная копия SQLite в `/app/superset_home/metro_backups/` внутри volume.

```bash
docker exec -i metro_postgres sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/05_validate_dashboard.sql
docker cp scripts/validate_superset_dashboards.py metro_superset:/app/validate_metro.py
docker exec metro_superset /app/.venv/bin/python /app/validate_metro.py
```

По сохранённому отчёту проверок **35 из 35 запросов прошли**. Браузерные результаты — [`reports/browser-checks.json`](reports/browser-checks.json), скриншоты — [`reports/screenshots/`](reports/screenshots/).

Для повторной браузерной проверки установите зависимости из `requirements-dashboard-tests.txt` и Chromium (`python -m playwright install chromium`). После входа в Superset сохраните свежий Playwright storage state **вне репозитория**:

```bash
python scripts/render_superset_dashboards.py --storage-state /absolute/private/path/session.json
```

Storage state содержит авторизацию: не передавайте его другим и удаляйте после проверки. Проверка рассчитана на исходный CSV-снимок и десктоп 1600×1100. При обновлении Superset отдельно проверяйте совместимость географической визуализации: она использует legacy API.

</details>

---

Курсовая работа по анализу пассажиропотока с использованием технологий хранения и обработки данных. Хранилище и аналитика реализованы; оформление курсовой — следующий этап. Подробный план — в [ROADMAP.md](ROADMAP.md).
