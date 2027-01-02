import type { Lang } from '@/lib/i18n/translations';

type Names = Record<Lang, string>;
type ApiGroup = { id: string; label: [string, string] };
export type GroupFolder = { name: string; groups: { id: string; label: string }[] };

const names = (vi: string, en: string, cn: string): Names => ({ vi, en, cn });

/** Folders of the Vietnam indicators. Labels stand alone, as a closed picker hides the folder name. */
export const vietnamFolders: { name: Names; groups: Record<string, Names> }[] = [
    { name: names('GDP', 'GDP', 'GDP'), groups: {
        growth: names('GDP chung', 'GDP, main figures', 'GDP 主要指标'),
        'gdp-growth': names('GDP ngành: từng quý', 'GDP by sector: quarterly', 'GDP 分行业：单季'),
        'gdp-ytd': names('GDP ngành: lũy kế', 'GDP by sector: year to date', 'GDP 分行业：累计'),
        'gdp-value': names('GDP ngành: giá trị', 'GDP by sector: value', 'GDP 分行业：金额'),
    } },
    { name: names('Sản xuất và đầu tư', 'Output and investment', '生产与投资'), groups: {
        activity: names('Sản xuất, bán lẻ, đầu tư', 'Output, retail, investment', '生产、零售、投资'),
        iip: names('Công nghiệp: từng tháng', 'Industry: monthly', '工业：单月'),
        'iip-ytd': names('Công nghiệp: lũy kế', 'Industry: year to date', '工业：累计'),
        invest: names('Vốn đầu tư, FDI', 'Investment, FDI', '投资来源、FDI'),
    } },
    { name: names('Du lịch và vận tải', 'Tourism and transport', '旅游与运输'), groups: {
        tourists: names('Khách quốc tế', 'Foreign visitors', '国际游客'),
        transport: names('Vận tải', 'Transport', '客货运输'),
    } },
    { name: names('Giá cả', 'Prices', '物价'), groups: {
        prices: names('CPI, xăng, vàng, nông sản', 'CPI, fuel, gold, farm prices', 'CPI、燃油、黄金、农产品'),
        cpi: names('CPI theo nhóm hàng', 'CPI by item', 'CPI 分项'),
    } },
    { name: names('Tiền tệ', 'Money', '货币金融'), groups: {
        rates: names('Lãi suất, trái phiếu', 'Interest rates, bonds', '利率、债券'),
        money: names('Cung tiền, tín dụng, OMO', 'Money, credit, OMO', '货币、信贷、OMO'),
        fx: names('Tỷ giá USD/VND', 'USD/VND rates', '美元/越南盾汇率'),
    } },
    { name: names('Xuất nhập khẩu', 'Trade', '进出口'), groups: {
        trade: names('Thương mại, FDI, BOP', 'Trade, FDI, BOP', '贸易、FDI、国际收支'),
        exports: names('Xuất khẩu theo mặt hàng', 'Exports by product', '出口商品'),
        imports: names('Nhập khẩu: nông sản, nhiên liệu', 'Imports: farm products, fuel', '进口：农产品、燃料'),
        'imports-industry': names('Nhập khẩu: vật liệu, máy móc', 'Imports: materials, machinery', '进口：材料、机械'),
        partners: names('Xuất nhập khẩu theo nước', 'Trade by country', '按国家进出口'),
    } },
    { name: names('Ngân sách và dân số', 'Budget and population', '财政与人口'), groups: {
        fiscal: names('Ngân sách, nợ, thuế', 'Budget, debt, taxes', '财政、债务、税收'),
        jobs: names('Dân số, lao động', 'Population and jobs', '人口、就业'),
    } },
];

/** Groups the API offers, in folders. One it adds later still shows, in the last folder. */
export function groupFolders(groups: ApiGroup[], lang: Lang): GroupFolder[] {
    const left = new Map(groups.filter(group => group.id !== 'overview').map(group => [group.id, group]));
    const found = vietnamFolders.map(folder => ({
        name: folder.name[lang],
        groups: Object.entries(folder.groups).filter(([id]) => left.delete(id)).map(([id, label]) => ({ id, label: label[lang] })),
    }));
    found.push({ name: names('Khác', 'Other', '其他')[lang], groups: [...left.values()].map(({ id, label }) => ({ id, label: label[lang === 'vi' ? 0 : 1] })) });
    return found.filter(folder => folder.groups.length > 0);
}
