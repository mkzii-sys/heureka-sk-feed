"""Ceneo-format feed for Onet Ads / Skąpiec (PL): takes the checked Biano PL feed (docs/biano_pl.xml: live
/pl_pl/ product pages only, prices in PLN from the site, photos, params) and writes docs/ceneo_pl.xml.
Product ids = site item ids (same as the old Bitrix ceneo_pl.xml). EAN by product code from config_cz.json
and config_ceneo.json. If anything looks wrong, the previous good file is kept."""
import re, sys, json, os, html, datetime, xml.etree.ElementTree as ET
from xml.sax.saxutils import quoteattr
D = os.path.dirname(__file__) or '.'
C = json.load(open(os.path.join(D, 'config_ceneo.json'), encoding='utf-8'))
EAN = dict(json.load(open(os.path.join(D, 'config_cz.json'), encoding='utf-8')).get('ean', {}))
EAN.update(C.get('ean_extra', {}))

def cdata(s): return '<![CDATA[' + (s or '').replace(']]>', ']]&gt;') + ']]>'

def avail(days):
    d = int(days or 0)
    return '1' if d <= 1 else '3' if d <= 3 else '7' if d <= 7 else '14'

def main():
    root = ET.parse(os.path.join(D, C['source'])).getroot()
    items = root.findall('SHOPITEM')
    if len(items) < C['min_items']: sys.exit(f'source has only {len(items)} items, keeping old file')
    out, log = [], []
    for it in items:
        g = lambda t: (it.findtext(t) or '').strip()
        iid = g('ITEM_ID')
        if iid in C['skip_item_ids']: log.append(f'skip {iid}'); continue
        price = g('PRICE_VAT')
        if not re.fullmatch(r'\d+(\.\d+)?', price) or not g('IMGURL'): log.append(f'drop {iid}: no price/image'); continue
        cat = g('CATEGORYTEXT')
        if cat.startswith(C['category_root_strip']): cat = cat[len(C['category_root_strip']):]
        cat = '/'.join(p.strip() for p in cat.split('|'))
        imgs = '<main url=%s/>' % quoteattr(g('IMGURL')) + ''.join('<i url=%s/>' % quoteattr(i.text.strip()) for i in it.findall('IMGURL_ALTERNATIVE')[:14])
        code = g('PRODUCTNO')
        attrs = [('Producent', g('MANUFACTURER') or 'AM.PM')]
        if code: attrs.append(('Kod_producenta', code))
        if code in EAN: attrs.append(('EAN', EAN[code]))
        else: log.append(f'no EAN {iid} {code}')
        for p in it.findall('PARAM'):
            n, v = (p.findtext('PARAM_NAME') or '').strip(), (p.findtext('VAL') or '').strip()
            if n and v: attrs.append((n[:1].upper() + n[1:], v))
        a = ''.join('<a name=%s>%s</a>' % (quoteattr(n), cdata(v)) for n, v in attrs)
        out.append('<o id=%s url=%s price=%s avail="%s" basket="1">\n<cat>%s</cat>\n<name>%s</name>\n<imgs>%s</imgs>\n<desc>%s</desc>\n<attrs>%s</attrs>\n</o>' % (
            quoteattr(iid), quoteattr(g('URL')), quoteattr(price), avail(g('DELIVERY_DATE')), cdata(cat), cdata(g('PRODUCTNAME')), imgs, cdata(g('DESCRIPTION')), a))
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<offers xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" version="1">\n<group name="other">\n'
           + '\n'.join(out) + '\n</group>\n</offers>\n')
    n = len(ET.fromstring(xml.encode('utf-8')).findall('.//o'))
    if n < C['min_items']: sys.exit(f'result has only {n} items, keeping old file')
    path = os.path.join(D, C['out'])
    open(path + '.tmp', 'w', encoding='utf-8').write(xml); os.replace(path + '.tmp', path)
    open(os.path.join(os.path.dirname(path), C['log']), 'w', encoding='utf-8').write(
        f'{datetime.datetime.now(datetime.timezone.utc).isoformat()} items={n}\n' + '\n'.join(log) + '\n')
    print('ceneo_pl', n, 'items'); print('\n'.join(log))

if __name__ == '__main__':
    main()
