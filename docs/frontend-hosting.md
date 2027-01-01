# Frontend hosting on the VPS

`stock.quanganh.org` → Cloudflare (proxied) → Nginx → `valuation-web.service`
(Next.js on `127.0.0.1:3100`). Page rendering calls the backend directly at
`127.0.0.1:8000`; browsers keep using `trading-api.quanganh.org`.

## Publishing

`valuation-web-deploy.timer` checks `origin/main` every two minutes and publishes when
files under `frontend-next/` changed. Uncommitted work is never published. To publish
now, or to go back to an older commit:

```bash
automation/deploy_frontend.sh
automation/deploy_frontend.sh <commit>
```

The timer returns to `origin/main` within two minutes, so stop it first when staying on
an older commit: `systemctl stop valuation-web-deploy.timer`.

Each release is built in `/var/www/valuation-web/releases`, tested on port 3199, and only
then made live. A failed build leaves the current version running and is not retried until
the frontend changes or the script is run by hand. Three releases are kept. Hashed assets
of older releases stay in `/var/www/valuation-web/static` for 30 days for open tabs.

## Cloudflare HTML cache

Nginx marks public HTML as cacheable at Cloudflare for 60 seconds, then up to 10 more
minutes while a fresh copy is fetched. Router data (RSC), 404 and private responses are
not stored. Cloudflare only caches HTML with this Cache Rule:

- Match: hostname `stock.quanganh.org` and path starting with `/vi`, `/en` or `/cn`.
- Cache eligibility: eligible for cache.
- Edge TTL: use the cache-control header if present, bypass cache if not.
- Browser TTL: respect origin TTL. Without it Cloudflare may keep pages in browsers for hours.

`cf-cache-status: HIT` on a repeated page request shows that it works.

## Files and logs

- `automation/systemd/valuation-web*`: services, timer and public settings.
- `config/nginx/stock.quanganh.org.conf`: copy of the Nginx site.
- `config/nginx/valuation-web-cache.conf`: copy of its cache rules in `/etc/nginx/conf.d`.
- `journalctl -u valuation-web` and `journalctl -u valuation-web-deploy`.
