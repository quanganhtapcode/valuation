// Cloudflare Worker for www.quanganh.org (route: www.quanganh.org/*).
// The site runs on Google Sites, which has no fields for the search description,
// canonical link, structured data or sitemap, so this adds them on the way out.
// It is not run by the stock platform: paste it into the Cloudflare dashboard.

const SITE = 'https://www.quanganh.org';

const PAGES = {
    '/': {
        title: 'Anh Quang Le (Lê Quang Anh) – Finance Researcher, Vietnam',
        description: 'Anh Quang Le (Lê Quang Anh) researches digital finance, banking and Vietnam’s stock market. Publications, working papers, projects and CV.',
    },
    '/research': {
        title: 'Research – Anh Quang Le (Lê Quang Anh)',
        description: 'Research by Anh Quang Le on digital finance, financial inclusion, banking and trading in Vietnam’s stock market.',
    },
    '/cv': {
        title: 'CV – Anh Quang Le (Lê Quang Anh)',
        description: 'Curriculum vitae of Anh Quang Le: education, publications, projects, certificates and awards in finance and economics.',
    },
};

const PROFILE = {
    '@context': 'https://schema.org',
    '@type': 'ProfilePage',
    url: `${SITE}/`,
    mainEntity: {
        '@type': 'Person',
        '@id': `${SITE}/#person`,
        name: 'Anh Quang Le',
        alternateName: ['Lê Quang Anh', 'Quang Anh'],
        url: `${SITE}/`,
        description: PAGES['/'].description,
        alumniOf: [
            { '@type': 'CollegeOrUniversity', name: 'University of St. Francis' },
            { '@type': 'CollegeOrUniversity', name: 'VNU University of Economics and Business' },
        ],
        knowsAbout: ['Digital finance', 'Banking', 'Financial inclusion', 'Market microstructure', 'Vietnam stock market'],
        sameAs: [
            'https://orcid.org/0009-0007-7751-9352',
            'https://scholar.google.com/citations?user=JayxRIEAAAAJ',
            'https://github.com/quanganhtapcode',
            'https://stock.quanganh.org/en/contact',
            'https://sites.google.com/view/anhqle',
        ],
    },
};

const SITEMAP = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${Object.keys(PAGES).map(path => `  <url><loc>${SITE}${path}</loc></url>`).join('\n')}
</urlset>
`;

export function addTags(html, path) {
    const { title, description } = PAGES[path];
    const profile = path === '/' ? `<script type="application/ld+json">${JSON.stringify(PROFILE)}</script>` : '';
    return html
        .replace(/<title([^>]*)>[^<]*<\/title>/, (_, attributes) => `<title${attributes}>${title}</title>`)
        .replace(/(<meta (?:property="og:title"|itemprop="name") content=")[^"]*"/g, (_, start) => `${start}${title}"`)
        .replace(/(<meta (?:property="og:description"|itemprop="description") content=")[^"]*"/g, (_, start) => `${start}${description}"`)
        .replace('</head>', () => `<meta name="description" content="${description}"><link rel="canonical" href="${SITE}${path}">${profile}</head>`);
}

export default {
    async fetch(request) {
        const url = new URL(request.url);
        const path = url.pathname.replace(/\/+$/, '') || '/';
        if (path === '/sitemap.xml') return new Response(SITEMAP, { headers: { 'content-type': 'application/xml; charset=utf-8' } });
        // Google Sites serves the front page at both / and /home.
        if (path === '/home') return Response.redirect(`${SITE}/${url.search}`, 301);

        const response = await fetch(request);
        const isPage = request.method === 'GET' && response.status === 200 && (response.headers.get('content-type') || '').includes('text/html');
        if (!isPage || !Object.hasOwn(PAGES, path)) return response;

        const headers = new Headers(response.headers);
        for (const name of ['content-length', 'content-encoding', 'etag']) headers.delete(name);
        return new Response(addTags(await response.text(), path), { status: 200, headers });
    },
};
