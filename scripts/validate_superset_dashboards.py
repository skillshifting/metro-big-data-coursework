"""Run inside Superset to validate saved chart queries as the existing admin."""
import json

from superset.app import create_app

app = create_app()
app.config['WTF_CSRF_ENABLED'] = False
with app.app_context():
    from superset.extensions import db
    from superset.models.slice import Slice

    admin = app.appbuilder.sm.find_user(username='admin')
    client = app.test_client()
    with client.session_transaction() as session:
        session['_user_id'] = str(admin.id)
        session['_fresh'] = True
    failed = []
    charts = db.session.query(Slice).filter(Slice.slice_name.like('МЕТРО · %')).all()
    for chart in charts:
        if chart.viz_type == 'deck_scatter':
            response=client.get('/superset/explore_json/',query_string={
                'form_data':json.dumps(json.loads(chart.params))})
            body=response.get_json() or {}
            if response.status_code != 200 or body.get('error'):
                failed.append((chart.slice_name,response.status_code,body))
                print('FAIL',failed[-1])
            else:
                print('PASS',chart.id,chart.slice_name,'features=',len(body.get('data',{}).get('features',[])))
            continue
        response = client.post('/api/v1/chart/data', json=json.loads(chart.query_context))
        body = response.get_json() or {}
        results = body.get('result', [])
        errors = [r.get('error') for r in results if r.get('error')]
        if response.status_code != 200 or errors or not results:
            failed.append((chart.slice_name, response.status_code, errors or body))
            print('FAIL', failed[-1])
        else:
            print('PASS', chart.id, chart.slice_name, 'rows=',len(results[0].get('data',[])))
    assert not failed, f'{len(failed)} charts failed'
    print(f'ALL {len(charts)} CHART QUERIES PASSED')
