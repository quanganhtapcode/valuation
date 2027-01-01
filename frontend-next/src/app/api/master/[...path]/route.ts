import { relayMaster } from '@/lib/api/master.server';

export const dynamic = 'force-dynamic';

type Context = { params: Promise<{ path: string[] }> };

export async function GET(request: Request, { params }: Context) {
    return relayMaster(request, (await params).path);
}

export async function POST(request: Request, { params }: Context) {
    return relayMaster(request, (await params).path);
}
