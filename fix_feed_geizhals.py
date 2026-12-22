"""Geizhals.at price list: takes docs/base_at.xml (live /at_de/ product pages, prices in EUR from the site, built by
fix_feed_site.py at) and writes docs/geizhals_at.csv (UTF-8, ';', one product per line, gross prices, shipping to
Austria). If anything looks wrong, the previous good file is kept."""
import re, sys, csv, json, os, datetime, xml.etree.ElementTree as ET
from decimal import Decimal
D = os.path.dirname(__file__) or '.'
C = json.load(open(os.path.join(D, 'config_geizhals.json'), encoding='utf-8'))
HEAD = ['Artikelnummer', 'Produktbezeichnung', 'Herstellername', 'Herstellerartikelnummer', 'EAN', 'Preis', 'Verfügbarkeit',
        'Versand AT', 'Deeplink', 'Kategorie', 'Beschreibung', 'Bild', 'Farbe']

FOREIGN = re.compile(C['untranslated'])

def german(desc):
    """Some site descriptions switch to Slovak half way: keep only the text before the first such sentence."""
    keep = []
    for s in re.split(r'(?<=[.!?])\s+', desc):
        if FOREIGN.search(s): break
        keep.append(s)
    return ' '.join(keep)

def main():
    items = ET.parse(os.path.join(D, C['source'])).getroot().findall('SHOPITEM')
    if len(items) < C['min_items']: sys.exit(f'source has only {len(items)} items, keeping old file')
    rows, log = [], []
    for it in items:
        g = lambda t: re.sub(r'\s+', ' ', it.findtext(t) or '').strip()
        iid, code, price = g('ITEM_ID'), g('PRODUCTNO'), g('PRICE_VAT')
        if iid in C['skip_item_ids']: log.append(f'skip {iid} {code}'); continue
        if not re.fullmatch(r'\d+(\.\d+)?', price) or Decimal(price) <= 0 or not g('URL'):
            log.append(f'drop {iid} {code}: no price/url'); continue
        if len(code) < 5: log.append(f'no manufacturer code {iid} ({g("PRODUCTNAME")})'); code = ''
        elif not g('EAN'): log.append(f'no EAN {iid} {code}')
        colour = next((p.findtext('VAL') for p in it.findall('PARAM') if p.findtext('PARAM_NAME') == 'Farbe'), '') or ''
        desc = german(g('DESCRIPTION'))
        if desc != g('DESCRIPTION'): log.append(f'description cut {iid} {code}: Slovak text on the site')
        rows.append([iid, g('PRODUCTNAME'), g('MANUFACTURER') or 'AM.PM', code, g('EAN'), f'{Decimal(price):.2f}', C['availability'],
                     C['shipping_at'], g('URL'), ' > '.join(p.strip() for p in g('CATEGORYTEXT').split('|')), desc,
                     g('IMGURL'), colour.strip()])
    if len(rows) < C['min_items']: sys.exit(f'result has only {len(rows)} items, keeping old file')
    path = os.path.join(D, C['out'])
    with open(path + '.tmp', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, delimiter=';', lineterminator='\n'); w.writerow(HEAD); w.writerows(rows)
    os.replace(path + '.tmp', path)
    with open(os.path.join(os.path.dirname(path), C['log']), 'w', encoding='utf-8') as f:
        f.write(f'{datetime.datetime.now(datetime.timezone.utc).isoformat()} items={len(rows)}\n' + '\n'.join(log) + '\n')
    print('geizhals_at', len(rows), 'items'); print('\n'.join(log))

if __name__ == '__main__':
    main()
