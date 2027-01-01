import 'server-only';
import { BACKEND_API } from '@/lib/api/backend.server';

const PRIVATE = {
    // no-transform keeps Next from compressing large files on the way.
    'Cache-Control': 'private, no-store, no-transform',
    'CDN-Cache-Control': 'private, no-store',
    'Cloudflare-CDN-Cache-Control': 'private, no-store',
    'X-Robots-Tag': 'noindex, nofollow',
    'X-Content-Type-Options': 'nosniff',
};

/**
 * Pass a request on to the backend's private /master routes, which do every permission check.
 * Going through this site keeps the session cookie on one host and out of reach of scripts.
 */
export async function askMaster(path: string, incoming: Headers, init: { method?: string; body?: string; signal?: AbortSignal } = {}): Promise<Response> {
    const headers = new Headers({ 'Accept-Encoding': 'identity' });
    for (const name of ['content-type', 'cookie', 'origin', 'x-csrf-token', 'x-real-ip']) {
        const value = incoming.get(name);
        if (value) headers.set(name, value);
    }
    headers.set('X-Forwarded-Host', incoming.get('x-forwarded-host') ?? incoming.get('host') ?? '');
    return fetch(`${BACKEND_API}/master/${path}`, { ...init, headers, cache: 'no-store', redirect: 'manual' });
}

export async function relayMaster(request: Request, path: string[]): Promise<Response> {
    if (!path.every(part => /^[a-z0-9]+$/.test(part))) return new Response(null, { status: 404, headers: PRIVATE });
    let answer: Response;
    try {
        answer = await askMaster(path.join('/'), request.headers, {
            method: request.method, signal: request.signal,
            body: request.method === 'POST' ? await request.text() : undefined,
        });
    } catch {
        return Response.json({ error: { code: 'OFFLINE', message: '' } }, { status: 502, headers: PRIVATE });
    }
    const headers = new Headers(PRIVATE);
    for (const name of ['content-type', 'content-length', 'content-disposition']) {
        const value = answer.headers.get(name);
        if (value) headers.set(name, value);
    }
    for (const cookie of answer.headers.getSetCookie()) headers.append('Set-Cookie', cookie);
    return new Response(answer.body, { status: answer.status, headers });
}
