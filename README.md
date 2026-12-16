# Heureka SK feed

Every 2 hours GitHub Actions takes https://ampm-store.com/bitrix/catalog_export/heureka.xml,
checks each product page on ampm-store.com/sk_sk/, fixes the feed for Heureka.sk and publishes it:

https://mkzii-sys.github.io/heureka-sk-feed/heureka.xml

Settings: `config.json` (excluded items, delivery, category and material fixes). Last run log: `docs/log.txt`.
