"""Biano-format feed built straight from a site locale (for markets without a usable Bitrix feed, e.g. HU):
crawls the catalog sections of the locale (all pages), reads every product page (price, name, photos, params)
and writes the feed. Product codes are the site's item ids (dataLayer item_id). Usage: fix_feed_site.py hu
(reads config_hu.json). If anything looks wrong, the previous good file is kept."""
import re, sys, json, html, urllib.request, concurrent.futures as cf, xml.etree.ElementTree as ET, datetime, os
D = os.path.dirname(__file__) or '.'
M = sys.argv[1] if len(sys.argv) > 1 else 'hu'
C = json.load(open(os.path.join(D, f'config_{M}.json'), encoding='utf-8'))
UA = {'User-Agent': 'Mozilla/5.0 (biano-feed-builder)'}
esc = lambda x: html.escape(x, quote=False)
EAN = dict(json.load(open(os.path.join(D, 'config_cz.json'), encoding='utf-8')).get('ean', {}))
EAN.update(json.load(open(os.path.join(D, 'config_ceneo.json'), encoding='utf-8')).get('ean_extra', {}))
EAN.update(C.get('ean', {}))
PROMO = re.compile(r'[^.\n]*(' + C['promo'] + r')[^\n]*', re.I)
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
    imgs = list(dict.fromkeys(re.findall(r'/upload/iblock/[^"\' )]+\.(?:jpg|jpeg|png|webp)', h)))
    if not imgs: imgs = list(dict.fromkeys(re.findall(r'/upload/resize_cache/iblock/[^"\' )]+/570_570_0/[^"\' )]+\.jpg', h)))
    jpg = [i for i in imgs if i.lower().endswith(('.jpg', '.jpeg'))]
    imgs = jpg + [i for i in imgs if i not in jpg]  # JPEG first as the main photo
    iid = re.search(r'"item_id":"(\d+)"', h) or re.search(r"'EL':\{'ID':'(\d+)'", h) or re.search(r'Kod: (\d+)</span>', h)
    return dict(price=g('price'), cur=g('priceCurrency'), name=html.unescape(g('name')), desc=html.unescape(g('description')),
                sku=g('sku'), item_id=iid.group(1) if iid else '', imgs=[C['site'] + i for i in imgs[:10]],
                props=[(clean(a), clean(b)) for a, b in props])

def params(props):
    out = []
    for a, b in props:
        if not b or a in C['skip_params']: continue
        if C.get('skip_params_re') and re.search(C['skip_params_re'], a): continue
        b = C.get('value_fix', {}).get(a, {}).get(b, b)  # wrong-language values flagged by the aggregator
        if a in C['dims']:
            if not re.fullmatch(r'\d+(?:[.,]\d+)?', b): continue
            a, b = C['dims'][a], b.replace(',', '.') + ' mm'
        elif a == C['material_param']:
            parts = []
            for p in [x.strip() for x in b.split(',')]:
                m = C['material_fix'].get(p.lower(), p[:1].upper() + p[1:])
                if m and m not in parts: parts.append(m)
            if not parts: continue
            b = ', '.join(parts)
        out.append((a, b))
    return ''.join(f'\n<PARAM>\n<PARAM_NAME>{esc(a)}</PARAM_NAME>\n<VAL>{esc(b)}</VAL>\n</PARAM>' for a, b in out)

DELIV = ''.join(f'\n<DELIVERY>\n<DELIVERY_ID>{i}</DELIVERY_ID>\n<DELIVERY_PRICE>{p}</DELIVERY_PRICE>\n</DELIVERY>' for i, p in C['delivery'])
def fixname(n):
    for a, b in C['name_fix'].items(): n = n.replace(a, b)
    return n

def section_urls(slug, log):
    L, site, found, n = C['locale'], C['site'], [], 1
    while n <= 30:
        try: h = get(f'{site}{L}{slug}/' + (f'?PAGEN_1={n}' if n > 1 else ''))
        except Exception as e: log.append(f'section {slug} page {n} failed: {e}'); break
        new = [x for x in dict.fromkeys(re.findall(r'href="(' + L + r'catalog/[^"#?]+/)"', h)) if x not in found]
        if not new: break
        found += new
        if f'PAGEN_1={n + 1}' not in h: break
        n += 1
    return found

def main():
    log, site = [], C['site']
    seccat = {}  # product url -> category, first (most specific) section wins
    for slug, cat in C['sections']:
        for x in section_urls(slug, log): seccat.setdefault(site + x, cat)
    urls = sorted(seccat)
    with cf.ThreadPoolExecutor(6) as ex: pages = list(ex.map(page, urls))
    res, seen = [], set()
    for u, p in zip(urls, pages):
        if not p or not p['price'] or not p['item_id']: log.append(f'drop {u}: page not available'); continue
        if p['item_id'] in C['skip_item_ids'] or p['item_id'] in seen: continue
        if p['cur'] and p['cur'] != C['currency']: log.append(f'drop {p["item_id"]}: currency {p["cur"]}'); continue
        if not p['imgs']: log.append(f'drop {p["item_id"]}: no image'); continue
        if ' ' in u or len(u) > 300: log.append(f'drop {p["item_id"]}: bad url'); continue
        seen.add(p['item_id']); name = C.get('name_override', {}).get(p['item_id']) or fixname(p['name'])
        desc = PROMO.sub('', p['desc']).replace(']]>', '').strip()
        # site text missing, only a collection name, or not translated yet -> prepared translation (by product code)
        if (len(desc) < C.get('desc_min_len', 0) or p['sku'] in C.get('desc_force', [])) and C.get('desc_hu', {}).get(p['sku']):
            desc = C['desc_hu'][p['sku']].replace(']]>', '')
        x = ['<SHOPITEM>', f'<ITEM_ID>{p["item_id"]}</ITEM_ID>', f'<CATEGORYTEXT>{esc(seccat[u])}</CATEGORYTEXT>',
             f'<DELIVERY_DATE>{C["delivery_date"]}</DELIVERY_DATE>', f'<PRODUCTNAME>{esc(name)}</PRODUCTNAME>',
             f'<PRODUCT>{esc(name)}</PRODUCT>', f'<URL>{esc(u)}</URL>', f'<PRICE_VAT>{p["price"]}</PRICE_VAT>',
             f'<IMGURL>{esc(p["imgs"][0])}</IMGURL>']
        x += [f'<IMGURL_ALTERNATIVE>{esc(i)}</IMGURL_ALTERNATIVE>' for i in p['imgs'][1:]]
        if p['sku']: x.append(f'<PRODUCTNO>{esc(p["sku"])}</PRODUCTNO>')
        ean = EAN.get(p['sku'])
        if ean: x.append(f'<EAN>{ean}</EAN>')
        x += ['<MANUFACTURER>AM.PM</MANUFACTURER>', '<DESCRIPTION><![CDATA[' + desc + ']]></DESCRIPTION>'
              + params(p['props']) + DELIV, '</SHOPITEM>']
        res.append('\n'.join(x))
    xml = '<?xml version="1.0" encoding="UTF-8"?>\n<SHOP>\n' + '\n'.join(res) + '\n</SHOP>\n'
    root = ET.fromstring(xml.encode('utf-8'))
    if len(root) < C['min_items']: sys.exit(f'result has only {len(root)} items, keeping old file\n' + '\n'.join(log))
    out = os.path.join(D, C['out'])
    open(out + '.tmp', 'w', encoding='utf-8').write(xml); os.replace(out + '.tmp', out)
    open(os.path.join(os.path.dirname(out), C['log']), 'w', encoding='utf-8').write(
        f'{datetime.datetime.now(datetime.timezone.utc).isoformat()} items={len(root)}\n' + '\n'.join(log) + '\n')
    print(M, len(root), 'items'); print('\n'.join(log))

if __name__ == '__main__':
    main()
