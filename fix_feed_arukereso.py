"""Árukereső.hu feed: takes docs/biano_hu.xml (live /hu_hu/ product pages, prices in HUF from the site) and
writes docs/arukereso_hu.xml. Dropped (see the log): products whose Hungarian name is not translated on the site
yet (they come back by themselves once it is) and sets without a manufacturer code (Árukereső requires one).
If anything looks wrong, the previous good file is kept."""
import re, sys, json, os, datetime, xml.etree.ElementTree as ET
from decimal import Decimal, ROUND_HALF_UP
from xml.sax.saxutils import escape
D = os.path.dirname(__file__) or '.'
C = json.load(open(os.path.join(D, 'config_arukereso.json'), encoding='utf-8'))
UNTRANSLATED = re.compile(C['untranslated'])

def tag(name, value): return f'<{name}>{escape(value)}</{name}>'

def main():
    items = ET.parse(os.path.join(D, C['source'])).getroot().findall('SHOPITEM')
    if len(items) < C['min_items']: sys.exit(f'source has only {len(items)} items, keeping old file')
    out, log = [], []
    for it in items:
        g = lambda t: (it.findtext(t) or '').strip()
        iid, code, name, price = g('ITEM_ID'), g('PRODUCTNO'), g('PRODUCTNAME'), g('PRICE_VAT')
        if iid in C['skip_item_ids']: log.append(f'skip {iid} {code}'); continue
        if len(code) < 5: log.append(f'drop {iid}: no manufacturer code ({name})'); continue
        if UNTRANSLATED.search(name): log.append(f'drop {iid} {code}: name not in Hungarian ({name})'); continue
        if not re.fullmatch(r'\d+(\.\d+)?', price) or Decimal(price) <= 0 or not g('IMGURL'):
            log.append(f'drop {iid} {code}: no price/image'); continue
        net = (Decimal(price) * 100 / (100 + C['vat'])).quantize(Decimal('0.01'), ROUND_HALF_UP)
        ean = g('EAN') or C['ean_extra'].get(code, '')
        desc = g('DESCRIPTION')
        if UNTRANSLATED.search(desc): desc = ''; log.append(f'no description {iid} {code}: not in Hungarian')
        x = ['<product>', tag('identifier', iid), tag('manufacturer', g('MANUFACTURER') or 'AM.PM'), tag('name', name),
             tag('category', ' > '.join(p.strip() for p in g('CATEGORYTEXT').split('|'))), tag('product_url', g('URL')),
             tag('price', price), tag('net_price', str(net)), tag('image_url', g('IMGURL'))]
        alt = [i.text.strip() for i in it.findall('IMGURL_ALTERNATIVE') if i.text]
        if alt: x.append(tag('image_url_2', alt[0]))
        if desc: x.append(tag('description', desc))
        x += [tag('productnumber', code), tag('delivery_time', g('DELIVERY_DATE') or '3'), tag('delivery_cost', C['delivery_cost'])]
        if ean: x.append(tag('ean_code', ean))
        else: log.append(f'no EAN {iid} {code}')
        attrs = [(p.findtext('PARAM_NAME') or '', p.findtext('VAL') or '') for p in it.findall('PARAM')]
        attrs = [(a[:1].upper() + a[1:], b) for a, b in attrs if a and b]
        if attrs:
            x.append('<attributes>' + ''.join('<attribute>' + tag('attribute_name', a) + tag('attribute_value', b) + '</attribute>'
                                              for a, b in attrs) + '</attributes>')
        out.append('\n'.join(x + ['</product>']))
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<products>\n' + '\n'.join(out) + '\n</products>\n'
    n = len(ET.fromstring(xml.encode('utf-8')))
    if n < C['min_items']: sys.exit(f'result has only {n} items, keeping old file')
    path = os.path.join(D, C['out'])
    with open(path + '.tmp', 'w', encoding='utf-8') as f: f.write(xml)
    os.replace(path + '.tmp', path)
    with open(os.path.join(os.path.dirname(path), C['log']), 'w', encoding='utf-8') as f:
        f.write(f'{datetime.datetime.now(datetime.timezone.utc).isoformat()} items={n}\n' + '\n'.join(log) + '\n')
    print('arukereso_hu', n, 'items'); print('\n'.join(log))

if __name__ == '__main__':
    main()
