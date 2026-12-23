# Heureka SK feed

Every 2 hours GitHub Actions takes https://ampm-store.com/bitrix/catalog_export/heureka.xml,
checks each product page on ampm-store.com/sk_sk/, fixes the feed for Heureka.sk and publishes it:

https://mkzii-sys.github.io/heureka-sk-feed/heureka.xml

Settings: `config.json` (excluded items, delivery, category and material fixes). Last run log: `docs/log.txt`.

## CZ feed
`fix_feed_cz.py` + `config_cz.json` build `docs/heureka_cz.xml` from the /cz_cz/ catalog (Bitrix has no CZ feed):
section → Heureka.cz category, prices in CZK from product pages, params, free DPD/DHL delivery, EAN by SKU (from Base).
Feed URL: https://mkzii-sys.github.io/heureka-sk-feed/heureka_cz.xml

## Biano feeds (SK, CZ, PL)
Delivery time in all feeds (Heureka and Biano): 3 days (`delivery_date` in configs).

- SK: `fix_feed_biano.py sk` builds `docs/biano.xml` from the checked `docs/heureka.xml`.
- CZ: `fix_feed_biano.py cz` builds `docs/biano_cz.xml` from `docs/heureka_cz.xml`.
  Both: same product codes, Heureka CPC removed, dimensions as Biano params (lower-case name, `500 mm`),
  promo text stripped from descriptions. Settings: `config_biano.json`.
- PL: `fix_feed_pl.py` + `config_pl.json` crawl the /pl_pl/ catalog (prices in PLN from product pages, photos, params,
  free courier delivery) and build `docs/biano_pl.xml`; product codes = site item ids, as in the old Bitrix PL feed.

Feed URLs:
https://mkzii-sys.github.io/heureka-sk-feed/biano.xml
https://mkzii-sys.github.io/heureka-sk-feed/biano_cz.xml
https://mkzii-sys.github.io/heureka-sk-feed/biano_pl.xml

## Favi.sk feed
`fix_feed_biano.py favi_sk` builds `docs/favi.xml` from the checked `docs/heureka.xml` (Heureka format, which Favi reads):
same product codes as the site (`item_id` in dataLayer, used by the FAVI pixel), dimensions as params, no Heureka CPC.
Feed URL: https://mkzii-sys.github.io/heureka-sk-feed/favi.xml

## Ceneo PL feed (Onet Ads / Skąpiec)
`fix_feed_ceneo.py` + `config_ceneo.json` build `docs/ceneo_pl.xml` (Ceneo format) from `docs/biano_pl.xml`:
product ids = site item ids (as in the old Bitrix ceneo_pl.xml), prices in PLN from the site, all photos, params,
EAN by product code (`config_cz.json` → `ean`, plus `config_ceneo.json` → `ean_extra`). Log: `docs/log_ceneo_pl.txt`.
Feed URL: https://mkzii-sys.github.io/heureka-sk-feed/ceneo_pl.xml

## HU feeds (Biano HU, Favi HU) and Favi CZ
- `fix_feed_site.py hu` + `config_hu.json` crawl the /hu_hu/ catalog (all pages of each section, prices in HUF from
  product pages, photos, params, EAN by product code, free courier delivery) and build `docs/biano_hu.xml`.
- `fix_feed_biano.py favi_hu` → `docs/favi_hu.xml` (from biano_hu.xml), `fix_feed_biano.py favi_cz` → `docs/favi_cz.xml` (from heureka_cz.xml).

Feed URLs:
https://mkzii-sys.github.io/heureka-sk-feed/biano_hu.xml
https://mkzii-sys.github.io/heureka-sk-feed/favi_hu.xml
https://mkzii-sys.github.io/heureka-sk-feed/favi_cz.xml

Note (21 Dec 2026): CZ and PL product pages no longer carry `"item_id"` in the HTML, so the crawlers also read the
item id from `'EL':{'ID':'…'}` / "Kód: …". The CZ and PL crawlers now also follow section pages (`?PAGEN_1=2…`).

## Árukereső HU feed
`fix_feed_arukereso.py` + `config_arukereso.json` build `docs/arukereso_hu.xml` from `docs/biano_hu.xml`: gross and net
price (VAT 27%), free delivery, EAN by product code. Left out: products whose name on /hu_hu/ is still in Slovak and sets
without a manufacturer code. They are listed in `docs/log_arukereso_hu.txt`; translated products come back by themselves.
Feed URL: https://mkzii-sys.github.io/heureka-sk-feed/arukereso_hu.xml

## Geizhals AT price list
`fix_feed_site.py at` + `config_at.json` crawl the /at_de/ catalog (prices in EUR) into `docs/base_at.xml`;
`fix_feed_geizhals.py` + `config_geizhals.json` turn it into `docs/geizhals_at.csv` (UTF-8, `;`, free shipping to Austria,
Slovak tails cut from descriptions). Log: `docs/log_geizhals_at.txt`.
Feed URL: https://mkzii-sys.github.io/heureka-sk-feed/geizhals_at.csv

### HU: правки по таблице Favi (23.12.2026)
config_hu.json: `name_override` (25 товаров со словацкими названиями на сайте, по item_id), `desc_hu` + `desc_min_len`/`desc_force` (венгерские описания из ai-visibility/hu-opisaniya.xlsx по артикулу, если на сайте описание короче 80 знаков или не переведено), `value_fix` (Anyag/Garancia на венгерском), `skip_params_re` (убирает параметр со ссылкой на Alza). Действует на biano_hu, favi_hu и arukereso_hu.
