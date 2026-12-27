import { createLocalizedMetadata, type LocalizedPageProps } from '@/lib/i18n/routing';

export const generateMetadata = ({ params }: LocalizedPageProps) => createLocalizedMetadata(params, '/foreign', {
    vi: { title: 'Dòng Tiền Nước Ngoài: Mua/Bán Ròng Cổ Phiếu Việt Nam', description: 'Theo dõi giao dịch khối ngoại, giá trị mua bán ròng trong ngày và các cổ phiếu được khối ngoại giao dịch mạnh nhất.' },
    en: { title: 'Vietnam Foreign Investor Flow: Net Buying & Selling', description: 'Track foreign investor trading, intraday net value, and the Vietnamese stocks with the largest foreign net buying and selling.' },
    cn: { title: '越南股市外资流向：净买入与净卖出', description: '跟踪外资交易、当日净买卖额，以及外资净买入和净卖出最多的越南股票。' },
});

export default function ForeignLayout({ children }: { children: React.ReactNode }) { return <>{children}</>; }
