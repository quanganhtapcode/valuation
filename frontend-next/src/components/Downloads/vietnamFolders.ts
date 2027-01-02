import type { Lang } from '@/lib/i18n/translations';

type Names = Record<Lang, string>;

const names = (vi: string, en: string, cn: string): Names => ({ vi, en, cn });

/** Folders of every Vietnam series. The macro page shows fewer, listed in backend/services/macro_page.py. Labels stand alone, as a closed picker hides the folder name. */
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
        goods: names('Giá gas, điện, gạo, heo, thép', 'Gas, electricity, rice, hog, steel', '燃气、电、米、猪、钢价格'),
    } },
    { name: names('Tiền tệ', 'Money', '货币金融'), groups: {
        rates: names('Lãi suất, trái phiếu', 'Interest rates, bonds', '利率、债券'),
        'policy-rates': names('Trần lãi suất, dự trữ', 'Rate caps, reserves', '利率上限、准备金'),
        'deposit-rates': names('Lãi suất tiền gửi', 'Deposit rates', '存款利率'),
        bonds: names('Đấu thầu trái phiếu', 'Bond auctions', '国债招标与交易'),
        money: names('Cung tiền, tín dụng, OMO', 'Money, credit, OMO', '货币、信贷、OMO'),
        omo: names('OMO: cầm cố theo kỳ hạn', 'OMO: reverse repos by term', 'OMO：逆回购分期限'),
        'omo-bills': names('OMO: tín phiếu theo kỳ hạn', 'OMO: bills by term', 'OMO：央票分期限'),
        'stock-market': names('Chứng khoán, margin', 'Stocks, margin loans', '股市、融资余额'),
        fx: names('Tỷ giá ra VND', 'Exchange rates to VND', '越南盾汇率'),
    } },
    { name: names('Xuất nhập khẩu', 'Trade', '进出口'), groups: {
        trade: names('Thương mại, FDI, BOP', 'Trade, FDI, BOP', '贸易、FDI、国际收支'),
        exports: names('Xuất khẩu theo mặt hàng', 'Exports by product', '出口商品'),
        imports: names('Nhập khẩu: nông sản, nhiên liệu', 'Imports: farm products, fuel', '进口：农产品、燃料'),
        'imports-industry': names('Nhập khẩu: vật liệu, máy móc', 'Imports: materials, machinery', '进口：材料、机械'),
        'goods-trade': names('Mặt hàng bổ sung', 'More products', '其他商品'),
        partners: names('Xuất nhập khẩu theo nước', 'Trade by country', '按国家进出口'),
        bop: names('Chi tiết cán cân thanh toán', 'Balance of payments in detail', '国际收支明细'),
    } },
    { name: names('FDI chi tiết', 'FDI in detail', 'FDI 明细'), groups: {
        'fdi-year': names('FDI đăng ký từ đầu năm', 'Registered FDI, year to date', '年内注册 FDI'),
        'fdi-total': names('FDI còn hiệu lực', 'FDI in force', '有效 FDI 存量'),
    } },
    { name: names('Ngân sách và dân số', 'Budget and population', '财政与人口'), groups: {
        fiscal: names('Ngân sách, nợ, thuế', 'Budget, debt, taxes', '财政、债务、税收'),
        'debt-year': names('Nợ công, nợ nước ngoài: năm', 'Public and external debt: yearly', '公共债务与外债：年度'),
        'debt-quarter': names('Nợ công: quý', 'Public debt: quarterly', '公共债务：季度'),
        jobs: names('Dân số, lao động', 'Population and jobs', '人口、就业'),
    } },
];
