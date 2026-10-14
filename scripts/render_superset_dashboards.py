"""Browser smoke tests and screenshots; requires an authenticated Playwright state.

The state contains a login session. Keep it OUTSIDE the repository.
python scripts/render_superset_dashboards.py --storage-state /private/.../session.json
"""
import argparse
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser()
parser.add_argument('--storage-state', required=True)
parser.add_argument('--base-url', default='http://localhost:8088')
args = parser.parse_args()
output = Path('reports/screenshots')
output.mkdir(parents=True, exist_ok=True)
results = []

with sync_playwright() as p:
    browser = p.chromium.launch(args=[
        '--enable-webgl', '--use-gl=angle', '--use-angle=swiftshader'])
    context = browser.new_context(viewport={'width':1600,'height':1100},
                                  storage_state=args.storage_state)
    for slug in ['metro-overview','metro-stations','metro-geography','metro-quality']:
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.goto(f'{args.base_url}/superset/dashboard/{slug}/',
                  wait_until='networkidle', timeout=90000)
        page.wait_for_timeout(2500)
        text = page.locator('body').inner_text()
        assert '/login' not in page.url, 'Session expired; supply a fresh authenticated state'
        assert not errors, errors
        assert 'Data error' not in text and 'An error occurred' not in text, text
        assert page.locator('[data-test-chart-id]').count() >= 8
        page.screenshot(path=str(output/f'{slug}.png'), full_page=True)
        results.append({'dashboard':slug,'status':'passed',
                        'charts':page.locator('[data-test-chart-id]').count()})
        page.close()

    # Exercise native filters through the actual UI, not only the data API.
    page=context.new_page()
    page.goto(f'{args.base_url}/superset/dashboard/metro-overview/',
              wait_until='networkidle',timeout=90000)
    page.get_by_role('combobox').first.click()
    page.locator('.ant-select-item-option-content').get_by_text('2025',exact=True).click()
    page.get_by_role('heading',name='Московское метро · Обзор').click()
    page.get_by_role('button',name='Apply filters',exact=True).click()
    page.wait_for_load_state('networkidle')
    page.wait_for_timeout(1500)
    # These expected values refer to this project's fixed 2026-09 CSV snapshot.
    assert '2.31' in page.locator('[data-test-chart-id]').filter(has_text='Входы, млрд').inner_text()
    page.screenshot(path=str(output/'metro-overview-filtered-2025.png'),full_page=True)
    page.get_by_role('combobox').nth(1).click()
    page.locator('.ant-select-item-option-content').get_by_text('II квартал',exact=True).click()
    page.get_by_role('heading',name='Московское метро · Обзор').click()
    page.get_by_role('button',name='Apply filters',exact=True).click()
    page.wait_for_load_state('networkidle')
    page.wait_for_timeout(1500)
    assert '0.59' in page.locator('[data-test-chart-id]').filter(has_text='Входы, млрд').inner_text()
    results.append({'test':'native year + quarter filters','status':'passed',
                    'year':2025,'quarter':'II квартал','incoming_billions_rounded':.59})
    browser.close()

Path('reports/browser-checks.json').write_text(
    json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(results,ensure_ascii=False,indent=2))
