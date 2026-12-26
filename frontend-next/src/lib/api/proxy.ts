import { isBulkExport, resolveCachePolicy } from './proxyPolicy';
import { apiError, proxyErrorPayload, proxyResponseHeaders } from './response';
import { backendApiPath } from './routes';
import { backendRequestHeaders } from './headers';

export async function proxyApiRequest(request: Request, apiPath: string, backendApi: string) {
    const method = request.method;
    const { searchParams } = new URL(request.url);
    const query = searchParams.toString();
    const policy = resolveCachePolicy(apiPath, searchParams);
    const visitor = request.headers.get('x-forwarded-for');
    let body: string | undefined;
    if (method === 'POST') {
        try {
            body = JSON.stringify(await request.json());
        } catch {
            return Response.json(apiError(400, 'Request body must be valid JSON'), {
                status: 400, headers: { 'Cache-Control': 'no-store' },
            });
        }
    }

    try {
        const upstreamStarted = performance.now();
        const response = await fetch(`${backendApi}/${backendApiPath(apiPath)}${query ? `?${query}` : ''}`, {
            method,
            headers: {
                ...backendRequestHeaders,
                'User-Agent': 'Next.js API Proxy',
                // The visitor's address, for download limits and the export log.
                ...(visitor ? { 'X-Forwarded-For': visitor } : {}),
                Accept: '*/*',
                ...(method === 'POST' ? { 'Content-Type': 'application/json' } : {}),
            },
            body,
            // Cache once at the CDN boundary. A second persistent fetch cache
            // could retain an upstream no-store response or extend its lifetime.
            cache: 'no-store',
            signal: AbortSignal.timeout(isBulkExport(apiPath) ? 120000 : 15000),
        });
        const headers = proxyResponseHeaders(response.headers,
            method === 'POST' || !response.ok ? 'no-store' : policy.responseCacheControl);
        headers.append('Server-Timing', `upstream;dur=${(performance.now() - upstreamStarted).toFixed(2)}`);
        headers.set('X-Proxy-Cache-Policy', `${policy.mode}:${policy.revalidateSeconds}`);

        if (!response.ok) {
            const payload: unknown = await response.json().catch(() => null);
            headers.set('Content-Type', 'application/json');
            headers.delete('ETag');
            headers.delete('Last-Modified');
            headers.delete('Content-Disposition');
            const error = proxyErrorPayload(response.status, payload);
            return Response.json(headers.get('X-API-Schema') === '2' ? { error: error.error } : error, {
                status: response.status, headers,
            });
        }
        // Preserve status and stream both JSON and downloads, including 204.
        return new Response(response.body, { status: response.status, headers });
    } catch (error) {
        const timedOut = error instanceof Error
            && (error.name === 'AbortError' || error.name === 'TimeoutError');
        if (!timedOut) console.error('API proxy request failed:', error);
        const status = timedOut ? 504 : 502;
        return Response.json(apiError(status, timedOut
            ? 'Backend request timed out' : 'Backend is unavailable'), {
            status, headers: { 'Cache-Control': 'no-store' },
        });
    }
}
