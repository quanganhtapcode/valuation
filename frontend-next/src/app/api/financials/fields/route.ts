import { BACKEND_API } from '@/lib/api/backend.server';
import { proxyApiRequest } from '@/lib/api/proxy';

export async function GET(request: Request) {
    return proxyApiRequest(request, 'financials/fields', BACKEND_API);
}
