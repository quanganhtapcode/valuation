// Notes (thuyết minh) use a different field family per kind of company:
// noc* ordinary, nob* banks, nos* securities firms, noi* insurers.
// In every section below the rows add up to the total the company reported.
import { NORMAL_NOTES_SECTIONS } from './sections';

type Item = [key: string, vi: string, en: string];
type Part = { title: [vi: string, en: string]; rows: Item[]; total: Item };

const SECURITIES: Part[] = [
    { title: ['Tài sản tài chính (giá gốc)', 'Financial assets (at cost)'], rows: [
        ['nos120', 'Ghi nhận qua lãi/lỗ (FVTPL)', 'At fair value through profit or loss (FVTPL)'],
        ['nos433', 'Giữ đến ngày đáo hạn (HTM)', 'Held to maturity (HTM)'],
        ['nos445', 'Cho vay và phải thu', 'Loans and receivables'],
        ['nos421', 'Sẵn sàng để bán (AFS)', 'Available for sale (AFS)'],
        ['nos127', 'Đầu tư dài hạn', 'Long-term investments'],
    ], total: ['nos119', 'Tổng tài sản tài chính', 'Total financial assets'] },
    { title: ['Cho vay khách hàng', 'Customer lending'], rows: [
        ['nos446', 'Cho vay ký quỹ (margin)', 'Margin loans'],
        ['nos447', 'Ứng trước tiền bán chứng khoán', 'Advances on securities sales'],
    ], total: ['nos445', 'Tổng cho vay', 'Total lending'] },
    { title: ['Danh mục FVTPL (giá gốc)', 'FVTPL portfolio (at cost)'], rows: [
        ['nos122', 'Cổ phiếu niêm yết', 'Listed shares'],
        ['nos123', 'Cổ phiếu chưa niêm yết', 'Unlisted shares'],
        ['nos124', 'Chứng chỉ quỹ', 'Fund certificates'],
        ['nos125', 'Trái phiếu', 'Bonds'],
        ['nos126', 'Đầu tư ngắn hạn khác', 'Other short-term investments'],
    ], total: ['nos120', 'Tổng danh mục FVTPL', 'Total FVTPL portfolio'] },
    { title: ['Doanh thu dịch vụ', 'Service revenue'], rows: [
        ['nos686', 'Môi giới chứng khoán', 'Brokerage'],
        ['nos690', 'Bảo lãnh, đại lý phát hành', 'Underwriting and issuance agency'],
        ['nos694', 'Tư vấn', 'Advisory'],
        ['nos695', 'Doanh thu khác', 'Other revenue'],
    ], total: ['nos685', 'Tổng doanh thu dịch vụ', 'Total service revenue'] },
    { title: ['Cổ tức và tiền lãi', 'Dividend and interest income'], rows: [
        ['nos681', 'Từ tài sản FVTPL', 'From FVTPL assets'],
        ['nos682', 'Từ tài sản HTM', 'From HTM assets'],
        ['nos684', 'Từ các khoản cho vay', 'From loans'],
        ['nos683', 'Từ tài sản AFS', 'From AFS assets'],
    ], total: ['nos680', 'Tổng cổ tức và tiền lãi', 'Total dividend and interest income'] },
    { title: ['Lãi/lỗ bán tài sản tài chính', 'Gain/loss on sale of financial assets'], rows: [
        ['nos653', 'Cổ phiếu niêm yết', 'Listed shares'],
        ['nos654', 'Cổ phiếu chưa niêm yết', 'Unlisted shares'],
        ['nos655', 'Chứng chỉ quỹ', 'Fund certificates'],
        ['nos656', 'Trái phiếu', 'Bonds'],
        ['nos657', 'Công cụ thị trường tiền tệ', 'Money market instruments'],
        ['nos658', 'Phái sinh niêm yết', 'Listed derivatives'],
        ['nos663', 'Đầu tư khác', 'Other investments'],
    ], total: ['nos652', 'Tổng lãi/lỗ', 'Total gain/loss'] },
    { title: ['Chi phí hoạt động', 'Operating expenses'], rows: [
        ['nos285', 'Môi giới, lưu ký', 'Brokerage and custody'],
        ['nos286', 'Đầu tư chứng khoán', 'Securities investment'],
        ['nos287', 'Dự phòng/(hoàn nhập)', 'Provision/(reversal)'],
        ['nos288', 'Vốn kinh doanh', 'Capital costs'],
        ['nos292', 'Tư vấn', 'Advisory'],
        ['nos293', 'Chi phí trực tiếp khác', 'Other direct expenses'],
        ['nos291', 'Chi phí khác', 'Other expenses'],
    ], total: ['nos284', 'Tổng chi phí hoạt động', 'Total operating expenses'] },
    { title: ['Chi phí tài chính', 'Financial expenses'], rows: [
        ['nos340', 'Lãi tiền vay', 'Interest on borrowings'],
        ['nos342', 'Lỗ thanh lý đầu tư', 'Loss on disposal of investments'],
        ['nos344', 'Lỗ tỷ giá đã thực hiện', 'Realised foreign exchange losses'],
        ['nos345', 'Lỗ tỷ giá chưa thực hiện', 'Unrealised foreign exchange losses'],
        ['nos346', 'Dự phòng giảm giá đầu tư', 'Provision for investments'],
        ['nos347', 'Chi phí tài chính khác', 'Other financial expenses'],
    ], total: ['nos339', 'Tổng chi phí tài chính', 'Total financial expenses'] },
    { title: ['Tiền gửi của khách hàng', 'Customer deposits'], rows: [
        ['nos396', 'Tiền gửi giao dịch chứng khoán', 'Securities trading deposits'],
        ['nos399', 'Tiền gửi tổng hợp', 'Pooled trading deposits'],
        ['nos400', 'Tiền gửi bù trừ, thanh toán', 'Clearing and settlement deposits'],
        ['nos403', 'Tiền gửi của tổ chức phát hành', 'Issuer deposits'],
    ], total: ['nos395', 'Tổng tiền gửi khách hàng', 'Total customer deposits'] },
    { title: ['Giá trị giao dịch của nhà đầu tư', 'Trading value of investors'], rows: [
        ['nos109', 'Cổ phiếu', 'Shares'], ['nos110', 'Trái phiếu', 'Bonds'], ['nos111', 'Chứng khoán khác', 'Other securities'],
    ], total: ['nos108', 'Tổng giá trị giao dịch', 'Total trading value'] },
    { title: ['Giá trị giao dịch tự doanh', 'Proprietary trading value'], rows: [
        ['nos101', 'Cổ phiếu', 'Shares'], ['nos102', 'Trái phiếu', 'Bonds'], ['nos103', 'Chứng khoán khác', 'Other securities'],
    ], total: ['nos100', 'Tổng giá trị giao dịch', 'Total trading value'] },
];

const INSURERS: Part[] = [
    { title: ['Phí bảo hiểm gốc', 'Direct insurance premiums'], rows: [
        ['noi151', 'Nhân thọ', 'Life'], ['noi152', 'Phi nhân thọ', 'Non-life'],
    ], total: ['noi150', 'Tổng phí bảo hiểm', 'Total premiums'] },
    { title: ['Bồi thường và chi trả đáo hạn', 'Claims and maturity payments'], rows: [
        ['noi189', 'Nhân thọ', 'Life'], ['noi190', 'Phi nhân thọ', 'Non-life'],
    ], total: ['noi188', 'Tổng chi trả', 'Total payments'] },
    { title: ['Dự phòng nghiệp vụ bảo hiểm', 'Insurance reserves'], rows: [
        ['noi104', 'Dự phòng phí', 'Unearned premium reserve'],
        ['noi118', 'Dự phòng bồi thường', 'Claims reserve'],
        ['noi132', 'Dự phòng dao động lớn', 'Catastrophe reserve'],
        ['noi146', 'Dự phòng khác', 'Other reserves'],
    ], total: ['noi103', 'Tổng dự phòng nghiệp vụ', 'Total insurance reserves'] },
    { title: ['Đầu tư giữ đến ngày đáo hạn', 'Held-to-maturity investments'], rows: [
        ['noi302', 'Ngắn hạn', 'Short-term'], ['noi303', 'Dài hạn', 'Long-term'],
    ], total: ['noi301', 'Tổng đầu tư', 'Total investments'] },
    { title: ['Doanh thu tài chính', 'Financial income'], rows: [
        ['noi227', 'Lãi tiền gửi', 'Interest on deposits'],
        ['noi228', 'Lãi trái phiếu, tín phiếu', 'Interest on bonds and bills'],
        ['noi230', 'Cổ tức', 'Dividends'],
        ['noi232', 'Lãi tỷ giá', 'Foreign exchange gains'],
        ['noi236', 'Lãi đầu tư chứng khoán', 'Gains on securities'],
        ['noi237', 'Doanh thu tài chính khác', 'Other financial income'],
    ], total: ['noi226', 'Tổng doanh thu tài chính', 'Total financial income'] },
    { title: ['Chi phí tài chính', 'Financial expenses'], rows: [
        ['noi246', 'Chi phí lãi vay', 'Interest expense'],
        ['noi247', 'Chia lãi cho chủ hợp đồng', 'Profit share for policyholders'],
        ['noi239', 'Dự phòng chia lãi', 'Provision for profit share'],
        ['noi241', 'Lỗ thanh lý đầu tư', 'Loss on disposal of investments'],
        ['noi242', 'Lỗ bán ngoại tệ', 'Loss on sale of foreign currency'],
        ['noi243', 'Lỗ tỷ giá', 'Foreign exchange losses'],
        ['noi248', 'Dự phòng/(hoàn nhập)', 'Provision/(reversal)'],
        ['noi249', 'Chi phí khác', 'Other expenses'],
    ], total: ['noi238', 'Tổng chi phí tài chính', 'Total financial expenses'] },
    { title: ['Chi phí quản lý doanh nghiệp', 'General and administrative expenses'], rows: [
        ['noi251', 'Nhân công', 'Staff'],
        ['noi256', 'Dịch vụ mua ngoài', 'External services'],
        ['noi253', 'Khấu hao', 'Depreciation'],
        ['noi252', 'Nguyên liệu, vật liệu', 'Materials'],
        ['noi254', 'Thuế, phí và lệ phí', 'Taxes, fees and charges'],
        ['noi255', 'Dự phòng', 'Provisions'],
        ['noi257', 'Chi phí khác bằng tiền', 'Other cash expenses'],
    ], total: ['noi250', 'Tổng chi phí quản lý', 'Total administrative expenses'] },
];

const build = (parts: Part[], lang: 'vi' | 'en') => {
    const at = lang === 'vi' ? 1 : 2;
    return parts.map(part => ({
        title: part.title[at - 1],
        rows: [...part.rows, part.total].map(item => ({ key: item[0], label: item[at]!, isTotal: item === part.total })),
    }));
};

/** Pick the note layout from the fields that hold data; null means the ordinary or bank layout applies. */
export function specialNotes(rows: Record<string, unknown>[], lang: 'vi' | 'en') {
    const has = (parts: { rows: { key: string }[] }[]) =>
        parts.some(part => part.rows.some(({ key }) => rows.some(row => Math.abs(Number(row[key] ?? 0)) > 0.01)));
    if (has(NORMAL_NOTES_SECTIONS)) return null;
    return [SECURITIES, INSURERS].map(parts => build(parts, lang)).find(has) ?? null;
}
