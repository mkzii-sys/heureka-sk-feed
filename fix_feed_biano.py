"""Biano SK feed builder: takes docs/heureka.xml (already checked against every product page on
ampm-store.com/sk_sk/ by fix_feed.py: live pages only, prices from the site, photos, params, delivery)
and adapts it to Biano's rules, writes docs/biano.xml.
If anything looks wrong, the previous good file is kept."""
import re, sys, json, os, datetime, xml.etree.ElementTree as ET
D = os.path.dirname(__file__) or '.'
C = json.load(open(os.path.join(D, 'config_biano.json'), encoding='utf-8'))

# Biano reads dimensions only with lower-case names (šírka, výška, dĺžka, hĺbka, priemer) and "number unit"
DIM = {'Šírka': 'šírka', 'Výška': 'výška', 'Hĺbka': 'hĺbka', 'Dĺžka': 'dĺžka', 'Priemer': 'priemer'}
PROMO = re.compile(r'[^.\n]*(▶|kúpte na oficiálnej|showroom|zľava pri platbe|doprava zdarma|www\.|https?://)[^\n]*', re.I)

def fix_param(m):
    name, val = m[1], m[2]
    if name in DIM and re.fullmatch(r'\d+(?:[.,]\d+)? (?:mm|cm|m)', val): name = DIM[name]
    return f'<PARAM>\n<PARAM_NAME>{name}</PARAM_NAME>\n<VAL>{val}</VAL>\n</PARAM>'

def fix_desc(m):
    d = PROMO.sub('', m[1]).strip()
    return f'<DESCRIPTION><![CDATA[{d}]]></DESCRIPTION>'

def main(src, out):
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
        it = re.sub(r'<CATEGORYTEXT>Heureka\.sk\|', '<CATEGORYTEXT>', it)
        it = re.sub(r'<PARAM>\s*<PARAM_NAME>(.*?)</PARAM_NAME>\s*<VAL>(.*?)</VAL>\s*</PARAM>', fix_param, it, flags=re.S)
        it = re.sub(r'<DESCRIPTION><!\[CDATA\[(.*?)\]\]></DESCRIPTION>', fix_desc, it, flags=re.S)
        if not re.search(r'<PRICE_VAT>\d+(\.\d+)?</PRICE_VAT>', it) or '<IMGURL>' not in it:
            log.append(f'drop {iid}: no price/image'); continue
        res.append('<SHOPITEM>' + it + '</SHOPITEM>')
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<SHOP>\n' + '\n'.join(res) + '\n</SHOP>\n'
    root = ET.fromstring(xml.encode('utf-8'))
    if len(root) < C['min_items']: sys.exit(f'result has only {len(root)} items, keeping old file')
    open(out + '.tmp', 'w', encoding='utf-8').write(xml); os.replace(out + '.tmp', out)
    open(os.path.join(os.path.dirname(out), 'log_biano.txt'), 'w', encoding='utf-8').write(
        f'{datetime.datetime.now(datetime.timezone.utc).isoformat()} items={len(root)}\n' + '\n'.join(log) + '\n')
    print(len(root), 'items'); print('\n'.join(log))

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'docs/heureka.xml', sys.argv[2] if len(sys.argv) > 2 else 'docs/biano.xml')
