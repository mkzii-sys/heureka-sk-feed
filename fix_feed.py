"""Heureka SK feed fixer: takes the Bitrix feed, checks every product page on the site,
fixes price/category/params/delivery, adds products missing from the feed, writes docs/heureka.xml.
If anything looks wrong, the previous good file is kept."""
import re, sys, json, html, urllib.request, concurrent.futures as cf, xml.etree.ElementTree as ET, datetime, os
C = json.load(open(os.path.join(os.path.dirname(__file__) or '.', 'config.json'), encoding='utf-8'))
UA = {'User-Agent': 'Mozilla/5.0 (heureka-feed-fixer)'}
esc = lambda x: html.escape(x, quote=False)
def get(u, t=60):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read().decode('utf-8', 'ignore')
def clean(x): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', x))).strip()

def page(u):
    try: h = get(u, 40)
    except Exception as e: return None
    ld = re.search(r'"@type":\s*"Product",(.*?)</script>', h, re.S); ld = ld.group(1) if ld else ''
    g = lambda k: (re.search(rf'"{k}":\s*"(.*?)"\s*,', ld, re.S) or [None, ''])[1]
    props = re.findall(r'prop-title">(.*?)</div>\s*<div class="product-eu-collection__prop-value">(.*?)</div>', h, re.S) \
        or re.findall(r'product-props__item-title">(.*?)</div>\s*<div class="product-props__item-value">(.*?)</div>', h, re.S)
    imgs = list(dict.fromkeys(re.findall(r'/upload/iblock/[^"\' )]+\.(?:jpg|jpeg|png)', h)))
    if not imgs: imgs = list(dict.fromkeys(re.findall(r'/upload/resize_cache/iblock/[^"\' )]+/570_570_0/[^"\' )]+\.jpg', h)))
    iid = re.search(r'"item_id":"(\d+)"', h) or re.search(r"'EL':\{'ID':'(\d+)'", h) or re.search(r'(?:Kód|Kod|Code): (\d+)</span>', h)
    return dict(price=g('price'), avail=g('availability').split('/')[-1], name=html.unescape(g('name')), desc=html.unescape(g('description')),
                sku=g('sku'), item_id=iid.group(1) if iid else '', imgs=[C['site'] + i for i in imgs[:10]],
                props=[(clean(a), clean(b)) for a, b in props])

def params(props):
    out = []
    for a, b in props:
        if not b or a in C['skip_params']: continue
        if a == 'Produkt materiál':
            parts = []
            for p in [x.strip() for x in b.split(',')]:
                m = C['material_fix'].get(p.lower(), p)
                if m and m not in parts: parts.append(m)
            a, b = 'Materiál', ', '.join(parts)
        elif a == 'Záruka':
            b = {'2': '2 roky', '2 roky': '2 roky', '5': '5 rokov', '5 rokov': '5 rokov'}.get(b.strip())
            if not b: continue
        elif a.endswith('(mm)'): a, b = a.replace(' výrobku (mm)', ''), b + ' mm'
        out.append((a, b))
    return ''.join(f'\n<PARAM>\n<PARAM_NAME>{esc(a)}</PARAM_NAME>\n<VAL>{esc(b)}</VAL>\n</PARAM>' for a, b in out)

DELIV = ''.join(f'\n<DELIVERY>\n<DELIVERY_ID>{i}</DELIVERY_ID>\n<DELIVERY_PRICE>{p}</DELIVERY_PRICE>\n</DELIVERY>' for i, p in C['delivery'])
def fixcat(c):
    for a, b in C['category_fix'].items():
        if c.endswith(a): c = c[:-len(a)] + b
    return c
def fixname(n):
    for a, b in C['name_fix'].items(): n = n.replace(a, b)
    return n

def newcat(n):
    P = 'Heureka.sk|Bývanie a doplnky|'
    if 'inštalác' in n: return P + 'Sanita a vybavenie kúpeľní|WC a príslušenstvo|Kompletné WC súpravy'
    if n.startswith(('Nábytok', 'Skrinka')): return P + 'Nábytok|Kúpeľňový nábytok'
    if 'WC' in n or 'záchod' in n.lower(): return P + 'Sanita a vybavenie kúpeľní|WC a príslušenstvo|Záchody'
    if 'batéria' in n: return P + 'Sanita a vybavenie kúpeľní|Vodovodné batérie'
    if 'Háčik' in n or 'uterák' in n: return P + 'Bytové doplnky|Kúpeľňové doplnky|Držiaky na uteráky'
    return None

def main(out):
    log = []
    src = get(C['source_feed'], 120)
    items = re.findall(r'<SHOPITEM>(.*?)</SHOPITEM>', src, re.S)
    if len(items) < C['min_items']: sys.exit(f'source feed has only {len(items)} items, keeping old file')
    urls = [re.search(r'<URL>(.*?)</URL>', i).group(1).strip() for i in items]
    with cf.ThreadPoolExecutor(6) as ex: pages = list(ex.map(page, urls))
    res = []
    for it, u, p in zip(items, urls, pages):
        iid = re.search(r'<ITEM_ID>(.*?)</', it).group(1)
        if iid in C['skip_item_ids']: log.append(f'skip {iid}'); continue
        if p is None or not p['price']: log.append(f'drop {iid}: page not available'); continue
        c = re.search(r'<CATEGORYTEXT>(.*?)</CATEGORYTEXT>', it).group(1); it = it.replace(c, fixcat(c))
        it = re.sub(r'<DELIVERY_DATE>.*?</DELIVERY_DATE>', f'<DELIVERY_DATE>{C["delivery_date"]}</DELIVERY_DATE>', it)
        it = re.sub(r'<PRICE_VAT>.*?</PRICE_VAT>', f'<PRICE_VAT>{p["price"]}</PRICE_VAT>', it)
        it = re.sub(r'<(PRODUCTNAME|PRODUCT)>(.*?)</\1>', lambda m: f'<{m[1]}>{fixname(m[2])}</{m[1]}>', it)
        it = re.sub(r'<PARAM>.*?</PARAM>|<DELIVERY>.*?</DELIVERY>', '', it, flags=re.S)
        it = it.replace('</DESCRIPTION>', '</DESCRIPTION>' + params(p['props']) + DELIV, 1)
        res.append('<SHOPITEM>' + it + '</SHOPITEM>')
    # products on the site that the Bitrix feed does not contain
    have = set(urls); cat = get(C['site'] + C['locale'] + 'catalog/')
    sections = sorted(set(re.findall(r'href="(' + C['locale'] + r'[a-z0-9-]+/)"', cat)) - {C['locale'] + x + '/' for x in
                      ['cart', 'catalog', 'contacts', 'favourites', 'information', 'partners', 'politics']})
    found = set()
    for s in sections:
        try: h = get(C['site'] + s)
        except Exception: continue
        found |= {C['site'] + x for x in re.findall(r'href="(' + C['locale'] + r'catalog/[^"#?]+/)"', h)}
    missing = sorted(found - have)
    with cf.ThreadPoolExecutor(6) as ex: mp = list(ex.map(page, missing))
    for u, p in zip(missing, mp):
        if not p or not p['price'] or not p['item_id'] or p['item_id'] in C['skip_item_ids']: continue
        name = fixname(p['name']); cat_ = newcat(name)
        if not cat_ or not p['imgs']: log.append(f'not added {p["item_id"]}: no category/image'); continue
        x = ['<SHOPITEM>', f'<ITEM_ID>{p["item_id"]}</ITEM_ID>', f'<CATEGORYTEXT>{esc(cat_)}</CATEGORYTEXT>']
        if p['sku'] in C['ean_overrides']: x.append(f'<EAN>{C["ean_overrides"][p["sku"]]}</EAN>')
        x += [f'<DELIVERY_DATE>{C["delivery_date"]}</DELIVERY_DATE>', f'<PRODUCTNAME>{esc(name)}</PRODUCTNAME>',
              f'<PRODUCT>{esc(name)}</PRODUCT>', f'<URL>{esc(u)}</URL>', f'<PRICE_VAT>{p["price"]}</PRICE_VAT>', f'<IMGURL>{esc(p["imgs"][0])}</IMGURL>']
        x += [f'<IMGURL_ALTERNATIVE>{esc(i)}</IMGURL_ALTERNATIVE>' for i in p['imgs'][1:]]
        x += ['<MANUFACTURER>AM.PM</MANUFACTURER>', '<DESCRIPTION><![CDATA[' + p['desc'].replace(']]>', '') + ']]></DESCRIPTION>' + params(p['props']) + DELIV, '</SHOPITEM>']
        res.append('\n'.join(x)); log.append(f'added {p["item_id"]}')
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<SHOP>\n' + '\n'.join(res) + '\n</SHOP>\n'
    root = ET.fromstring(xml.encode('utf-8'))
    if len(root) < C['min_items']: sys.exit(f'result has only {len(root)} items, keeping old file')
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out + '.tmp', 'w', encoding='utf-8').write(xml); os.replace(out + '.tmp', out)
    open(os.path.join(os.path.dirname(out), 'log.txt'), 'w', encoding='utf-8').write(
        f'{datetime.datetime.now(datetime.timezone.utc).isoformat()} items={len(root)}\n' + '\n'.join(log) + '\n')
    print(len(root), 'items'); print('\n'.join(log))

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'docs/heureka.xml')
