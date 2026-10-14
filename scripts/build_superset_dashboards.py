"""Run inside the Superset container; creates only Metro Analytics-owned objects.

docker cp scripts/build_superset_dashboards.py metro_superset:/app/metro_dashboards.py
docker exec metro_superset /app/.venv/bin/python /app/metro_dashboards.py
"""
import json
import sqlite3
from datetime import datetime
from pathlib import Path

from superset.app import create_app

app = create_app()

CSS = """
.dashboard {background:#f3f6fb !important;}
.dashboard-content {background:#f3f6fb !important; padding:16px !important;}
.dashboard-component-chart-holder {border-radius:16px !important;
  border:1px solid #e4eaf2 !important; box-shadow:0 3px 14px rgba(25,45,75,.04);}
.chart-header {padding:16px 18px 4px !important;}
.header-title {font-weight:600 !important; color:#20324d !important; font-size:15px !important;}
.dashboard-markdown h1 {font-size:30px; font-weight:700; color:#172b4d; margin:4px 0 12px;}
.dashboard-markdown h2 {font-size:20px; color:#20324d; margin:8px 0;}
.dashboard-markdown p {color:#52637a; font-size:14px; line-height:1.65;}
.dashboard-markdown a {color:#2563eb; font-weight:600;}
.dashboard-markdown {padding:12px 20px;}
.big_number_total {color:#1e40af;}
"""
TOTAL = 'SUM(total_passengers)'
INCOMING = 'SUM(incoming_passengers)'
OUTGOING = 'SUM(outgoing_passengers)'
YOY = '(SUM(comparable_total)::float / NULLIF(SUM(previous_year_total),0) - 1)'
QOQ = '(SUM(comparable_qoq_total)::float / NULLIF(SUM(previous_quarter_total),0) - 1)'
LINE_COLORS = {
    'Сокольническая':'#d72c35', 'Замоскворецкая':'#27873e',
    'Арбатско-Покровская':'#1d4e9e', 'Филёвская':'#25a5dc',
    'Кольцевая':'#8c573a', 'Калужско-Рижская':'#e58224',
    'Таганско-Краснопресненская':'#854a96', 'Калининская':'#c39600',
    'Солнцевская':'#b89300', 'Серпуховско-Тимирязевская':'#7b8591',
    'Люблинско-Дмитровская':'#6c971f', 'Большая кольцевая':'#28a8a0',
    'Бутовская':'#7a9fbd', 'МЦК':'#bd464e', 'Монорельс':'#537abd',
    'Некрасовская':'#c27199', 'Троицкая':'#976b96', 'Каховская':'#428982',
    'Входы, млн':'#2563eb', 'Выходы, млн':'#0d9488',
    'Поток, млн событий':'#2563eb',
}


def metric(sql, label):
    return dict(expressionType='SQL', sqlExpression=sql, label=label,
                hasCustomLabel=True, optionName='metric_' + label)


with app.app_context():
    from superset.extensions import db
    from superset.models.core import Database
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice
    from superset.connectors.sqla.models import SqlaTable

    # SQLite's backup API gives a consistent snapshot without stopping Superset.
    uri = app.config['SQLALCHEMY_DATABASE_URI']
    if uri.startswith('sqlite:///'):
        source = uri[len('sqlite:///'):].split('?')[0]
        backup = Path('/app/superset_home/metro_backups')
        backup.mkdir(exist_ok=True)
        with sqlite3.connect(source) as src, sqlite3.connect(
            backup / f"before_dashboards_{datetime.now():%Y%m%d_%H%M%S}.db"
        ) as dst:
            src.backup(dst)

    database = db.session.query(Database).filter_by(database_name='PostgreSQL').one()
    table = db.session.query(SqlaTable).filter_by(
        database_id=database.id, schema='mart', table_name='metro_dashboard_flow'
    ).one_or_none()
    if table is None:
        table = SqlaTable(database_id=database.id, schema='mart',
                          table_name='metro_dashboard_flow')
        db.session.add(table)
        db.session.flush()
    table.description = 'Одна строка: станция × линия × квартал. Входы + выходы не являются уникальными поездками.'
    table.fetch_metadata()
    labels = dict(station_name='Станция', line_name='Линия', line_short='Линия', year='Год',
                  quarter='Квартал', period_label='Период', district='Район', area='Округ',
                  incoming_passengers='Входы', outgoing_passengers='Выходы',
                  total_passengers='Входы + выходы', period_start='Начало квартала',
                  longitude='Долгота', latitude='Широта')
    for col in table.columns:
        col.verbose_name = labels.get(col.column_name)
    db.session.commit()
    table_id = table.id
    admin = app.appbuilder.sm.find_user(username='admin')

    def chart(key, title, kind, metrics, axis=None, groups=None, limit=1000,
              extra=None, columns=None, filters=None):
        name = f'МЕТРО · {key} · {title}'
        obj = db.session.query(Slice).filter(Slice.slice_name.like(f'МЕТРО · {key} · %')).one_or_none()
        if obj is None:
            obj = Slice(slice_name=name, owners=[admin],
                        datasource_id=table_id, datasource_type='table')
            db.session.add(obj)
        obj.slice_name = name
        obj.datasource_id = table.id
        obj.datasource_type = 'table'
        obj.viz_type = kind
        obj.description = title + '. Источник: открытые данные Москвы. Единица наблюдения: станция × линия × квартал.'
        form = dict(datasource=f'{table.id}__table', viz_type=kind,
                    adhoc_filters=filters or [], metrics=metrics,
                    groupby=groups or [], row_limit=limit,
                    color_scheme='supersetColors', show_legend=True,
                    legendType='scroll', legendOrientation='top',
                    rich_tooltip=True, y_axis_format=',.0f',
                    x_axis_time_format='%Y', xAxisLabelRotation=0,
                    x_axis_title='', y_axis_title='',
                    truncateXAxis=False, truncateYAxis=False,
                    y_axis_bounds=[0,None], show_value=False,
                    showTooltipTotal=True, showTooltipPercentage=False,
                    annotation_layers=[], extra_form_data={},
                    time_range='No filter', comparison_type='values',
                    order_desc=True)
        if kind == 'big_number_total':
            form.update(metric=metrics[0], header_font_size=.45,
                        subtitle_font_size=.10, y_axis_format=',.3s',
                        subheader='За выбранный период', show_metric_name=False)
            query_columns = []
            post = []
        elif kind == 'deck_scatter':
            form.update(spatial={'type':'latlong','lonCol':'longitude','latCol':'latitude'},
                        dimension='line_short',
                        point_radius_fixed={'type':'metric','value':metrics[0]},
                        point_unit='radius_m', multiplier=18,
                        min_radius=4,max_radius=22,
                        mapbox_style='mapbox://styles/mapbox/light-v11',
                        viewport={'longitude':37.62,'latitude':55.74,'zoom':9.5,
                                  'bearing':0,'pitch':0},
                        autozoom=False, global_opacity=.75,
                        tooltip_contents=['station_name','line_name','district'],
                        tooltip_trigger='hover', filter_nulls=True)
            query_columns=[]
            post=[]
        elif kind == 'table':
            form.update(query_mode='aggregate', groupby=columns or groups or [],
                        all_columns=[], percent_metrics=[],
                        include_search=True, page_length=12, show_cell_bars=True,
                        table_timestamp_format='%Y-%m-%d',
                        column_config={m['label']: {'d3NumberFormat': ',.0f'} for m in metrics})
            query_columns = columns or groups or []
            post = []
        elif kind == 'pie':
            query_columns = groups or []
            form.update(metric=metrics[0], donut=True, innerRadius=65,
                        outerRadius=85, show_labels=True,
                        label_type='key_percent', labels_outside=True,
                        number_format=',.3s', show_legend=False)
            post = []
        elif kind == 'heatmap_v2':
            query_columns = [axis] + (groups or [])
            form.update(x_axis=axis, y_axis=(groups or [])[0], metric=metrics[0],
                        linear_color_scheme='schemeBlues', normalize_across='heatmap',
                        show_legend=True, legendType='continuous',
                        show_values=False, xscale_interval=1,
                        yscale_interval=1, y_axis_format=',.3s')
            post = []
        else:
            query_columns = [axis] + (groups or [])
            form.update(x_axis=axis, xAxisForceCategorical=True,
                        x_axis_sort_asc=True, x_axis_sort=axis,
                        markerEnabled=kind.endswith('line'), markerSize=5,
                        area=kind.endswith('line'), opacity=.08,
                        zoomable=False, orientation='vertical',
                        sort_series_type='sum', sort_series_ascending=False)
            post = [dict(operation='pivot', options=dict(
                index=[axis], columns=groups or [],
                aggregates={m['label']: {'operator':'mean'} for m in metrics},
                drop_missing_columns=False)), dict(operation='flatten')]
        form.update(extra or {})
        if kind.startswith('echarts_') and not groups:
            sort_by = form.get('x_axis_sort',axis)
            post.append(dict(operation='sort',options={
                'by':sort_by,'ascending':form.get('x_axis_sort_asc',True)}))
        # Categorical periods are sorted chronologically, ranking bars by volume.
        orderby = [[axis, True]] if axis in ('period_label','quarter_num','year') else [[metrics[0],False]]
        query = dict(filters=[], extras={'having':'','where':''},
                     applied_time_extras={}, columns=query_columns, metrics=metrics,
                     orderby=orderby, row_limit=limit, series_limit=0,
                     order_desc=True, annotation_layers=[],
                     time_range='No filter', post_processing=post)
        if filters:
            query['filters'] = [dict(col=f['subject'], op=f['operator'], val=f['comparator'])
                                for f in filters if f.get('expressionType') == 'SIMPLE']
        context = dict(datasource={'id':table.id,'type':'table'}, force=False,
                       queries=[query], form_data=form, result_format='json',result_type='full')
        obj.params = json.dumps(form, ensure_ascii=False)
        obj.query_context = None if kind=='deck_scatter' else json.dumps(context, ensure_ascii=False)
        db.session.flush()
        return obj

    def m(sql=TOTAL, label='Входы + выходы'):
        return metric(sql, label)

    def fm(sql=TOTAL,label='Поток, млн событий'):
        return m(f'({sql}) / 1000000.0',label)

    def kpi(key, title, sql, label=None, fmt=',.3s', subtitle='За выбранный период'):
        return chart(key,title,'big_number_total',[m(sql,label or title)],
                     extra={'y_axis_format':fmt,'subheader':subtitle})

    def bar(key,title,axis,sql=TOTAL,label='Входы + выходы',limit=12):
        met = fm(sql,'Поток, млн событий')
        return chart(key,title+' · млн событий','echarts_timeseries_bar',[met],axis=axis,
                     limit=limit,extra={'orientation':'horizontal','show_legend':False,
                                       'x_axis_sort':met['label'],'x_axis_sort_asc':True,
                                       'y_axis_title_margin':8})

    nav = ('[Обзор](/superset/dashboard/metro-overview/) · '
           '[Станции и линии](/superset/dashboard/metro-stations/) · '
           '[География](/superset/dashboard/metro-geography/) · '
           '[Качество данных](/superset/dashboard/metro-quality/)')

    def dashboard(slug,title,intro,rows,default_year=None,filter_columns=None):
        obj = db.session.query(Dashboard).filter_by(slug=slug).one_or_none()
        if obj is None:
            obj = Dashboard(slug=slug, owners=[admin])
            db.session.add(obj)
        obj.dashboard_title = title
        obj.published = True
        obj.css = CSS
        obj.description = intro
        obj.created_by_fk = admin.id
        obj.changed_by_fk = admin.id
        position = {'DASHBOARD_VERSION_KEY':'v2',
                    'ROOT_ID':{'id':'ROOT_ID','type':'ROOT','children':['GRID_ID']},
                    'GRID_ID':{'id':'GRID_ID','type':'GRID','children':[], 'parents':['ROOT_ID']}}
        owned_charts = []

        def add_row(items):
            rid = f'ROW-{len(position)}'
            position['GRID_ID']['children'].append(rid)
            position[rid] = dict(id=rid,type='ROW',children=[],parents=['ROOT_ID','GRID_ID'],
                                 meta={'background':'BACKGROUND_TRANSPARENT'})
            for item in items:
                cid = f'COMP-{len(position)}'
                position[rid]['children'].append(cid)
                if isinstance(item[0], str):
                    text,width,height=item
                    position[cid]=dict(id=cid,type='MARKDOWN',children=[],
                        parents=['ROOT_ID','GRID_ID',rid],
                        meta=dict(code=text,width=width,height=height))
                else:
                    s,width,height=item
                    owned_charts.append(s)
                    # A concise title is shown on the card, not the internal prefix.
                    position[cid]=dict(id=cid,type='CHART',children=[],
                        parents=['ROOT_ID','GRID_ID',rid],
                        meta=dict(chartId=s.id,width=width,height=height,
                                  sliceName=s.slice_name.split(' · ',2)[-1],
                                  sliceNameOverride=s.slice_name.split(' · ',2)[-1],
                                  uuid=str(s.uuid)))

        add_row([(f'# {title}\n{intro}\n\n{nav}',12,20)])
        for row in rows:
            add_row(row)
        add_row([('**Как читать:** входы и выходы — зарегистрированные события, а не уникальные пассажиры. '
                  'Поток = входы + выходы. Данные квартальные; 2026 год представлен только I–II кварталами. '
                  'Источник: data.mos.ru, наборы 62743, 624 и 2278.',12,16)])
        obj.position_json = json.dumps(position,ensure_ascii=False)
        obj.slices = owned_charts
        filters=[]
        for col in filter_columns or ['year','quarter','line_name','station_name']:
            selected=[default_year] if col=='year' and default_year else []
            state = dict(value=selected or None, extraFormData={
                'filters':[dict(col=col,op='IN',val=selected)]} if selected else {},
                filterState={'value':selected or None,'label':str(default_year) if selected else None})
            filters.append(dict(id=f'NATIVE_FILTER-{slug}-{col}',name=labels.get(col,col),
                filterType='filter_select',targets=[dict(datasetId=table.id,column={'name':col})],
                defaultDataMask=state, cascadeParentIds=[],
                controlValues=dict(enableEmptyFilter=False,multiSelect=True,searchAllOptions=True,
                                   inverseSelection=False,defaultToFirstItem=False),
                scope={'rootPath':['ROOT_ID'],'excluded':[]},
                type='NATIVE_FILTER',description='Фильтрует все графики на этой странице'))
        obj.json_metadata=json.dumps(dict(native_filter_configuration=filters,
            color_scheme='supersetColors', refresh_frequency=0,
            cross_filters_enabled=False,
            label_colors=LINE_COLORS,
            chart_configuration={}, timed_refresh_immune_slices=[]),ensure_ascii=False)
        db.session.flush()
        print(f'CREATED /superset/dashboard/{slug}/ ({len(owned_charts)} charts)')

    dashboard('metro-overview','Московское метро · Обзор',
        'Пассажиропоток в динамике · I квартал 2021 — II квартал 2026. '
        'Выберите год или линию в панели фильтров, чтобы уточнить срез.', [
        [(kpi('O1','Входы, млрд',f'({INCOMING})/1e9',fmt=',.2f'),3,20),
         (kpi('O2','Выходы, млрд',f'({OUTGOING})/1e9',fmt=',.2f'),3,20),
         (kpi('O3','Станций в выборке','COUNT(DISTINCT station_id)',fmt=',.0f'),3,22),
         (kpi('O4','Рост год к году',YOY,fmt='+.1%',subtitle='Те же станции и кварталы'),3,22)],
        [(chart('O5','Как менялся поток по кварталам','echarts_timeseries_line',
                [fm(INCOMING,'Входы, млн'),fm(OUTGOING,'Выходы, млн')],axis='period_label',
                extra={'y_axis_title':'млн событий','y_axis_title_margin':36,'area':False}),12,48)],
        [(chart('O6','Сезонность · млн событий по кварталам','echarts_timeseries_bar',
                [fm()],axis='quarter_num',groups=['year'],
                extra={'x_axis_title':'Квартал','area':False}),6,42),
         (bar('O7','Линии с наибольшим потоком','line_short',limit=8),6,42)],
        [(chart('O8','Рост год к году · сопоставимые станции','echarts_timeseries_bar',
                [m(YOY,'Рост год к году')],axis='period_label',
                extra={'y_axis_format':'+.0%','y_axis_bounds':[None,None],
                       'show_legend':False}),8,38),
         (chart('O9','Станций с данными по годам','echarts_timeseries_bar',
                [m('COUNT(DISTINCT station_id)','Станций')],axis='year',
                extra={'show_legend':False,'y_axis_format':',.0f'}),4,38)],
        [('**Сравнение без искажений.** Рост рассчитывается по парам «станция + линия», '
          'присутствующим в обоих сравниваемых периодах. Новые станции не создают искусственный '
          'рост этого показателя. Номер квартала на диаграмме сезонности: 1 = I, 2 = II, 3 = III, 4 = IV.',12,16)]
    ])

    dashboard('metro-stations','Московское метро · Станции и линии',
        'Где сосредоточен поток и какие станции меняются быстрее. '
        'По умолчанию — последний полный год, 2025; период можно изменить.',[
        [(kpi('S1','Поток, млрд событий',f'({TOTAL})/1e9',fmt=',.2f'),3,22),
         (kpi('S2','Станций','COUNT(DISTINCT station_id)',fmt=',.0f'),3,22),
         (kpi('S3','Линий','COUNT(DISTINCT line_id)',fmt=',.0f'),3,22),
         (kpi('S4','Рост год к году',YOY,fmt='+.1%',subtitle='Сопоставимые станции'),3,22)],
        [(bar('S5','Топ-12 станций по потоку','station_name'),6,54),
         (bar('S6','Поток по линиям','line_short',limit=20),6,54)],
        [(chart('S7','Динамика линий · млн событий за квартал','echarts_timeseries_line',
                [fm()],axis='period_label',groups=['line_short'],
                extra={'area':False,'legendOrientation':'bottom'}),12,48)],
        [(chart('S9','Линии × кварталы · млн событий','heatmap_v2',
                [fm()],axis='period_label',groups=['line_short']),12,60)],
        [(chart('S8','Сравнение станций · входы, выходы и рост','table',
                [m(INCOMING,'Входы'),m(OUTGOING,'Выходы'),m(),m(YOY,'Рост год к году')],
                columns=['station_name','line_name'],
                extra={'column_config':{'Входы':{'d3NumberFormat':',.0f'},
                       'Выходы':{'d3NumberFormat':',.0f'},
                       'Входы + выходы':{'d3NumberFormat':',.0f'},
                       'Рост год к году':{'d3NumberFormat':'+.1%'}}}),12,52)],
        [('**Единица анализа.** В рейтинге станции с одинаковым названием объединены; '
          'в таблице показаны отдельно по линиям. Пассажиропоток не измеряет загрузку поездов '
          'или пропускную способность. Для адресного сравнения выберите станции в фильтре.',12,16)]
    ],default_year=2025)

    dashboard('metro-geography','Московское метро · География',
        'Территориальное распределение потока. Каждой паре «станция + линия» '
        'назначен основной район по числу вестибюлей, а не поток каждого отдельного выхода.',[
        [(kpi('G1','Поток, млрд событий',f'({TOTAL})/1e9',fmt=',.2f'),3,22),
         (kpi('G2','Районов с данными',"COUNT(DISTINCT NULLIF(district,'Без геопривязки'))",fmt=',.0f'),3,22),
         (kpi('G3','Географическое покрытие',
              '1.0 - SUM(missing_geo)::float / NULLIF(COUNT(*),0)',fmt='.1%',subtitle='Доля записей с районом'),3,22),
         (kpi('G4','Без района, млн событий',
              'SUM(CASE WHEN missing_geo=1 THEN total_passengers ELSE 0 END)/1e6',fmt=',.1f',subtitle='Не исключён из итогов'),3,22)],
        [(chart('G9','Географическая схема · размер круга отражает поток','deck_scatter',
                [fm()],extra={'subheader':'Координаты усреднены по вестибюлям'}),12,68)],
        [(bar('G5','Округа · распределение потока','area',limit=15),6,48),
         (bar('G6','Топ-12 районов по потоку','district'),6,48)],
        [(chart('G7','Динамика округов · млн событий за квартал','echarts_timeseries_line',[fm()],
                axis='period_label',groups=['area'],extra={'area':False,
                'legendOrientation':'bottom'}),12,46)],
        [(chart('G8','Географический справочник · станции и поток','table',
                [m(),m('AVG(longitude)','Долгота'),m('AVG(latitude)','Широта')],
                columns=['station_name','line_name','district','area'],
                extra={'column_config':{'Входы + выходы':{'d3NumberFormat':',.0f'},
                       'Долгота':{'d3NumberFormat':'.4f'},'Широта':{'d3NumberFormat':'.4f'}}}),12,52)],
        [('**Как читать схему.** Точки расположены по координатам вестибюлей; '
          'цвет обозначает линию, размер — поток. Фоновая карта Mapbox '
          'включается при настройке MAPBOX_API_KEY в .env.\n\n'
          '**Ограничение географии.** Используется актуальный справочник вестибюлей, '
          'а не исторические границы обслуживания. Основной район — условная привязка станции; '
          'это не место жительства пассажиров. «Без геопривязки» сохраняется в итогах.',12,24)]
    ],default_year=2025,filter_columns=['year','quarter','area','district','line_name'])

    dashboard('metro-quality','Московское метро · Качество данных',
        'Насколько полны данные и где интерпретация требует осторожности. '
        'Нулевой поток — сигнал для проверки, а не автоматически ошибка.',[
        [(kpi('Q1','Записей','COUNT(*)',fmt=',.0f',subtitle='Станция × линия × квартал'),3,22),
         (kpi('Q2','Кварталов','COUNT(DISTINCT period_start)',fmt=',.0f'),3,22),
         (kpi('Q3','Записей с нулём','SUM(zero_flow)',fmt=',.0f',subtitle='Нулевой вход или выход'),3,22),
         (kpi('Q4','Без геопривязки','SUM(missing_geo)',fmt=',.0f'),3,22)],
        [(chart('Q5','Покрытие по кварталам · станция × линия','echarts_timeseries_bar',
                [m('COUNT(*)','Записей')],axis='period_label',
                extra={'y_axis_format':',.0f','show_legend':False}),8,42),
         (chart('Q6','Нулевой поток по годам','echarts_timeseries_bar',
                [m('SUM(zero_flow)','Записей с нулём')],axis='year',
                extra={'y_axis_format':',.0f','show_legend':False}),4,42)],
        [(chart('Q7','Географическое покрытие по кварталам','echarts_timeseries_line',
                [m('1.0-SUM(missing_geo)::float/NULLIF(COUNT(*),0)','Покрытие')],
                axis='period_label',extra={'y_axis_format':'.0%',
                  'y_axis_bounds':[0,1],'show_legend':False}),12,36)],
        [(chart('Q8','Записи для проверки · нулевой вход или выход','table',
                [m(INCOMING,'Входы'),m(OUTGOING,'Выходы')],
                columns=['station_name','line_name','year','quarter'],
                filters=[dict(expressionType='SIMPLE',subject='zero_flow',
                             operator='==',comparator=1,clause='WHERE')]),12,48)],
        [('## Методика и ограничения\n'
          '- Источники: открытые данные Москвы. Период: 2021–2026; 2026 — только первое полугодие.\n'
          '- Гранулярность: квартал, станция, линия. Часы пик и будни/выходные не наблюдаются.\n'
          '- Рост год к году: одинаковые станции и кварталы; пропущенные наблюдения не заменяются нулями.\n'
          '- Исторические названия линий сохранены. Изменение покрытия не обязательно означает ошибку.\n'
          '- Архитектура: CSV → staging → core → mart → Apache Superset. '
          'Объём исходного набора небольшой; масштабируемость архитектуры не равна большому объёму данных.',12,38)]
    ])
    db.session.commit()
    print('DONE. Existing charts and draft dashboard preserved.')
