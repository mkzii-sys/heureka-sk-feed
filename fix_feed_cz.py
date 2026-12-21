"""Heureka CZ feed builder: Bitrix has no CZ feed, so it crawls the /cz_cz/ catalog sections,
reads every product page (price in CZK, name, photos, params) and writes docs/heureka_cz.xml.
If anything looks wrong, the previous good file is kept."""
import re, sys, json, html, urllib.request, concurrent.futures as cf, xml.etree.ElementTree as ET, datetime, os
C = json.load(open(os.path.join(os.path.dirname(__file__) or '.', 'config_cz.json'), encoding='utf-8'))
UA = {'User-Agent': 'Mozilla/5.0 (heureka-feed-fixer)'}
esc = lambda x: html.escape(x, quote=False)
def get(u, t=60):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read().decode('utf-8', 'ignore')
def clean(x): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', x))).strip()

def page(u):
    try: h = get(u, 40)
    except Exception: return None
    ld = re.search(r'"@type":\s*"Product",(.*?)</script>', h, re.S); ld = ld.group(1) if ld else ''
    g = lambda k: (re.search(rf'"{k}":\s*"(.*?)"\s*,', ld, re.S) or [None, ''])[1]
    props = re.findall(r'prop-title">(.*?)</div>\s*<div class="product-eu-collection__prop-value">(.*?)</div>', h, re.S) \
        or re.findall(r'product-props__item-title">(.*?)</div>\s*<div class="product-props__item-value">(.*?)</div>', h, re.S)
    imgs = list(dict.fromkeys(re.findall(r'/upload/iblock/[^"\' )]+\.(?:jpg|jpeg|png)', h)))
    if not imgs: imgs = list(dict.fromkeys(re.findall(r'/upload/resize_cache/iblock/[^"\' )]+/570_570_0/[^"\' )]+\.jpg', h)))
    iid = re.search(r'"item_id":"(\d+)"', h) or re.search(r"'EL':\{'ID':'(\d+)'", h) or re.search(r'(?:Kód|Kod|Code): (\d+)</span>', h)
    return dict(price=g('price'), cur=g('priceCurrency'), avail=g('availability').split('/')[-1], name=html.unescape(g('name')),
                desc=html.unescape(g('description')), sku=g('sku'), item_id=iid.group(1) if iid else '',
                imgs=[C['site'] + i for i in imgs[:10]], props=[(clean(a), clean(b)) for a, b in props])

def params(props):
    out = []
    for a, b in props:
        if not b or a in C['skip_params']: continue
        if a == 'Produkt materiál':
            parts = []
            for p in [x.strip() for x in b.split(',')]:
                m = C['material_fix'].get(p.lower(), p)
                if m and m not in parts: parts.append(m)
            if not parts: continue
            a, b = 'Materiál', ', '.join(parts)
        elif a == 'Záruka':
            n = re.match(r'\d+', b.strip())
            if not n: continue
            n = int(n.group()); b = f'{n} ' + ('rok' if n == 1 else 'roky' if n < 5 else 'let')
        elif a.endswith('(mm)'): a, b = re.sub(r' výrobku \(mm\)| \(mm\)', '', a), b + ' mm'
        a = C.get('param_name_fix', {}).get(a, a)
        out.append((a, b))
    return ''.join(f'\n<PARAM>\n<PARAM_NAME>{esc(a)}</PARAM_NAME>\n<VAL>{esc(b)}</VAL>\n</PARAM>' for a, b in out)

DELIV = ''.join(f'\n<DELIVERY>\n<DELIVERY_ID>{i}</DELIVERY_ID>\n<DELIVERY_PRICE>{p}</DELIVERY_PRICE>\n</DELIVERY>' for i, p in C['delivery'])
def fixname(n):
    for a, b in C['name_fix'].items(): n = n.replace(a, b)
    return n

def main(out):
    log, L, site = [], C['locale'], C['site']
    seccat = {}  # product url -> category, first (most specific) section wins
    for slug, cat in C['sections']:
        n = 1
        while n <= 30:  # all pages of the section (?PAGEN_1=2, 3, ...)
            try: h = get(f'{site}{L}{slug}/' + (f'?PAGEN_1={n}' if n > 1 else ''))
            except Exception as e: log.append(f'section {slug} page {n} failed: {e}'); break
            xs = re.findall(r'href="(' + L + r'catalog/[^"#?]+/)"', h)
            if n > 1 and all(site + x in seccat for x in xs): break
            for x in xs: seccat.setdefault(site + x, cat)
            if f'PAGEN_1={n + 1}' not in h: break
            n += 1
    urls = sorted(seccat)
    with cf.ThreadPoolExecutor(6) as ex: pages = list(ex.map(page, urls))
    res, seen = [], set()
    for u, p in zip(urls, pages):
        if not p or not p['price'] or not p['item_id']: log.append(f'drop {u}: page not available'); continue
        if p['item_id'] in C['skip_item_ids'] or p['item_id'] in seen: continue
        if p['cur'] and p['cur'] != 'CZK': log.append(f'drop {p["item_id"]}: currency {p["cur"]}'); continue
        if not p['imgs']: log.append(f'drop {p["item_id"]}: no image'); continue
        seen.add(p['item_id']); name = fixname(p['name']); cat = seccat[u]
        for k, c in C['name_rules']:
            if k in name.lower(): cat = c; break
        x = ['<SHOPITEM>', f'<ITEM_ID>{p["item_id"]}</ITEM_ID>', f'<CATEGORYTEXT>{esc(C["category_prefix"] + cat)}</CATEGORYTEXT>']
        if p['sku'] in C['ean']: x.append(f'<EAN>{C["ean"][p["sku"]]}</EAN>')
        dd = C['delivery_date_in_stock'] if p['avail'] == 'InStock' else C['delivery_date_other']
        x += [f'<DELIVERY_DATE>{dd}</DELIVERY_DATE>', f'<PRODUCTNAME>{esc(name)}</PRODUCTNAME>', f'<PRODUCT>{esc(name)}</PRODUCT>',
              f'<URL>{esc(u)}</URL>', f'<PRICE_VAT>{p["price"]}</PRICE_VAT>', f'<IMGURL>{esc(p["imgs"][0])}</IMGURL>']
        x += [f'<IMGURL_ALTERNATIVE>{esc(i)}</IMGURL_ALTERNATIVE>' for i in p['imgs'][1:]]
        if p['sku']: x.append(f'<PRODUCTNO>{esc(p["sku"])}</PRODUCTNO>')
        x += ['<MANUFACTURER>AM.PM</MANUFACTURER>', '<DESCRIPTION><![CDATA[' + p['desc'].replace(']]>', '') + ']]></DESCRIPTION>'
              + params(p['props']) + DELIV, '</SHOPITEM>']
        res.append('\n'.join(x))
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<SHOP>\n' + '\n'.join(res) + '\n</SHOP>\n'
    root = ET.fromstring(xml.encode('utf-8'))
    if len(root) < C['min_items']: sys.exit(f'result has only {len(root)} items, keeping old file\n' + '\n'.join(log))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out + '.tmp', 'w', encoding='utf-8').write(xml); os.replace(out + '.tmp', out)
    open(os.path.join(os.path.dirname(out), 'log_cz.txt'), 'w', encoding='utf-8').write(
        f'{datetime.datetime.now(datetime.timezone.utc).isoformat()} items={len(root)}\n' + '\n'.join(log) + '\n')
    print(len(root), 'items'); print('\n'.join(log))

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'docs/heureka_cz.xml')
