# Stock quote transport

Production stock quotes use `https://trading-api.quanganh.org/v1/valuation/stocks/<symbol>/quote`
directly from the browser. The subsequent central API migration extends this
transport to the other REST resources. See `public-api-architecture.md` for the
current configuration and deployment order.

`NEXT_PUBLIC_API_BASE_URL` overrides the shared API base. Production defaults
to the public backend; development defaults to `/api`. This public URL is not a credential.
No database migration is required.

Quotes use a simple GET without cookies or custom headers, so no CORS preflight is
required. The backend must return an appropriate `Access-Control-Allow-Origin`
header.

Quote requests share the same in-flight request and retain successful results for
at most one second. Network/CORS failures, timeouts (eight seconds),
invalid JSON and HTTP errors return no quote; the next refresh tries again.
All quotes use `no-store`.

## Measurement before this change

On 2026-10-28, low-volume HTTP checks through Cloudflare EWR measured stock quote
TTFB of 602–1,644 ms through Vercel and 33–60 ms directly to the backend (three
requests per path). History cache hits through Vercel took 88–122 ms; a cache miss
took 1,563 ms. Both history paths returned identical content. These are samples
from one network location, not Vietnam browser timings or an isolated measurement
of Cloudflare overhead. Measure again from the target audience after deployment.

Verify a deployed stock page in browser Network: quotes, summary and history go to
the configured direct host. Check prices, orderbook and WebSocket updates on navigation.
