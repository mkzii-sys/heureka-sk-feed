# Heureka SK feed

Every 2 hours GitHub Actions takes https://ampm-store.com/bitrix/catalog_export/heureka.xml,
checks each product page on ampm-store.com/sk_sk/, fixes the feed for Heureka.sk and publishes it:

https://mkzii-sys.github.io/heureka-sk-feed/heureka.xml

Settings: `config.json` (excluded items, delivery, category and material fixes). Last run log: `docs/log.txt`.

## CZ feed
`fix_feed_cz.py` + `config_cz.json` build `docs/heureka_cz.xml` from the /cz_cz/ catalog (Bitrix has no CZ feed):
section → Heureka.cz category, prices in CZK from product pages, params, free DPD/DHL delivery, EAN by SKU (from Base).
Feed URL: https://mkzii-sys.github.io/heureka-sk-feed/heureka_cz.xml

## Biano SK feed
`fix_feed_biano.py` + `config_biano.json` build `docs/biano.xml` from the checked `docs/heureka.xml` (same run, every 2 hours):
only live product pages, prices from the site, same product codes as before, Heureka CPC removed, dimensions as Biano
params (`šírka`/`výška`/`hĺbka`, `500 mm`), promo text stripped from descriptions. Log: `docs/log_biano.txt`.
Feed URL: https://mkzii-sys.github.io/heureka-sk-feed/biano.xml
