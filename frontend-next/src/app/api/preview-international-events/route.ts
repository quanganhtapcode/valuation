import snapshot from './snapshot.json';

export function GET(request: Request) {
    const params = new URL(request.url).searchParams;
    const from = params.get('fromDate') ?? '';
    const to = params.get('toDate') ?? '';
    const events = snapshot.events.filter(event => {
        const day = event.date.replaceAll('-', '');
        return from <= day && day <= to;
    });
    return Response.json({ events, sources: snapshot.sources });
}
