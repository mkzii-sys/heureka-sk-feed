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
Delivery time in all feeds (Heureka and Biano): 4 days (`delivery_date` in configs).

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
