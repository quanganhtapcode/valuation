import { BACKEND_API } from '@/lib/api/backend.server';
import { proxyApiRequest } from '@/lib/api/proxy';

// Compatibility for clients that still use the old frontend URL.
export async function GET(request: Request) {
    return proxyApiRequest(request, 'market/p2p', BACKEND_API);
}
