"""Biano feed builder for SK and CZ: takes the checked Heureka feed of the market (docs/heureka.xml or
docs/heureka_cz.xml: live product pages only, prices from the site, photos, params, delivery) and adapts it
to Biano's rules. Usage: fix_feed_biano.py sk|cz. If anything looks wrong, the previous good file is kept."""
import re, sys, json, os, datetime, xml.etree.ElementTree as ET
D = os.path.dirname(__file__) or '.'
M = sys.argv[1] if len(sys.argv) > 1 else 'sk'
C = json.load(open(os.path.join(D, 'config_biano.json'), encoding='utf-8'))[M]
# Biano reads dimensions only with lower-case names and "number unit" values
PROMO = re.compile(r'[^.\n]*(▶|kúpte na oficiálnej|kupte na oficiálních|showroom|zľava pri platbe|sleva při platbě|doprava zdarma|www\.|https?://)[^\n]*', re.I)

def fix_param(m):
    name, val = m[1], m[2]
    if name in C['dims'] and re.fullmatch(r'\d+(?:[.,]\d+)? (?:mm|cm|m)', val): name = C['dims'][name]
    return f'<PARAM>\n<PARAM_NAME>{name}</PARAM_NAME>\n<VAL>{val}</VAL>\n</PARAM>'

def fix_desc(m):
    return '<DESCRIPTION><![CDATA[' + PROMO.sub('', m[1]).strip() + ']]></DESCRIPTION>'

def main():
    src, out = os.path.join(D, C['source']), os.path.join(D, C['out'])
    x = open(src, encoding='utf-8').read()
    items = re.findall(r'<SHOPITEM>(.*?)</SHOPITEM>', x, re.S)
    if len(items) < C['min_items']: sys.exit(f'source has only {len(items)} items, keeping old file')
    res, log = [], []
    for it in items:
        iid = re.search(r'<ITEM_ID>(.*?)</', it).group(1)
        if iid in C['skip_item_ids']: log.append(f'skip {iid}'); continue
        url = re.search(r'<URL>(.*?)</URL>', it).group(1)
        if ' ' in url or len(url) > 300: log.append(f'drop {iid}: bad url'); continue
        it = re.sub(r'\s*<HEUREKA_CPC>.*?</HEUREKA_CPC>', '', it)
        it = re.sub(r'<CATEGORYTEXT>Heureka\.(sk|cz)\s*\|\s*', '<CATEGORYTEXT>', it)
        it = re.sub(r'<DELIVERY_DATE>.*?</DELIVERY_DATE>', f'<DELIVERY_DATE>{C["delivery_date"]}</DELIVERY_DATE>', it)
        it = re.sub(r'<PARAM>\s*<PARAM_NAME>(.*?)</PARAM_NAME>\s*<VAL>(.*?)</VAL>\s*</PARAM>', fix_param, it, flags=re.S)
        it = re.sub(r'<DESCRIPTION><!\[CDATA\[(.*?)\]\]></DESCRIPTION>', fix_desc, it, flags=re.S)
        if not re.search(r'<PRICE_VAT>\d+(\.\d+)?</PRICE_VAT>', it) or '<IMGURL>' not in it:
            log.append(f'drop {iid}: no price/image'); continue
        res.append('<SHOPITEM>' + it + '</SHOPITEM>')
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<SHOP>\n' + '\n'.join(res) + '\n</SHOP>\n'
    root = ET.fromstring(xml.encode('utf-8'))
    if len(root) < C['min_items']: sys.exit(f'result has only {len(root)} items, keeping old file')
    open(out + '.tmp', 'w', encoding='utf-8').write(xml); os.replace(out + '.tmp', out)
    open(os.path.join(os.path.dirname(out), C['log']), 'w', encoding='utf-8').write(
        f'{datetime.datetime.now(datetime.timezone.utc).isoformat()} items={len(root)}\n' + '\n'.join(log) + '\n')
    print(M, len(root), 'items'); print('\n'.join(log))

if __name__ == '__main__':
    main()
