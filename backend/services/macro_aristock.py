"""The rest of AriStock's public macro pages, added in January 2027.

``LINES`` has the series only AriStock gives, one line each: ``CODE page[*factor] | Vietnamese | English | unit``.
``BACKUPS`` has the pages that repeat a series of another source: they join it as its last source, so they
only fill dates the others lack (see scripts/fetch/macro_standard.py).

Left out: the pages in ``SKIPPED``.
"""
from __future__ import annotations

import re

PAGES: dict[str, str] = {}  # symbol in macro_raw -> page
LINES: dict[str, list[str]] = {}  # group -> lines for macro_series.GROUPS

# No figures on the page (8-day OMO), or a yearly page that shows the year to date as if the year were over:
# those figures are in VN_GDP_YTD_YOY_Q, VN_CPI_AVG_YOY_M and VN_CPI_CORE_AVG_YOY_M.
SKIPPED = frozenset('vn-omo-repo-t8-won vn-omo-repo-t8-rate vn-omo-repo-t8-mat vn-gdp-a vn-cpi-a vn-core-a'.split())


def _source(spec: str) -> str:
    page, star, factor = spec.partition('*')
    symbol = 'ARISTOCK:' + page.upper()
    PAGES[symbol] = page
    return f'Y:{symbol}{star}{factor}'


def _add(group: str, text: str) -> None:
    for line in text.strip().splitlines():
        spec, rest = line.split('|', 1)
        code, page = spec.split()
        LINES.setdefault(group, []).append(f'{code} {_source(page)} |{rest}')


_add('growth', '''
VN_GDP_2015_USD_Y vn-gdp-real*1000 | GDP theo USD, giá cố định 2015 (IMF, năm cuối là dự báo) | GDP in US dollars, constant 2015 prices (IMF, last year is a forecast) | MU
VN_GDP_IMF_YOY_Y vn-gdp-fc | Tăng trưởng GDP theo IMF (năm cuối là dự báo) | GDP growth, IMF (last year is a forecast) | PCT
VN_GDP_TARGET_YOY_Y vn-gdp-target | Mục tiêu tăng trưởng GDP của Quốc hội | GDP growth target of the National Assembly | PCT
VN_GDP_TARGET_HIGH_YOY_Y vn-gdp-target-hi | Mục tiêu tăng trưởng GDP của Quốc hội, mức cao | GDP growth target of the National Assembly, upper end | PCT
''')
_add('activity', '''
VN_IIP_USD_M vn-ip-usd*1000 | Sản xuất công nghiệp, giá so sánh (World Bank) | Industrial production, constant prices (World Bank) | MU
VN_FIRMS_JOINED_YTD_M vn-dn-ytd | Doanh nghiệp thành lập mới và quay lại từ đầu năm | New and resuming companies, year to date | KF
VN_FIRMS_LEFT_YTD_M vn-dn-rutlui-ytd | Doanh nghiệp rút khỏi thị trường từ đầu năm | Companies leaving the market, year to date | KF
VN_FIRMS_PAUSED_M vn-dn-tamngung | Doanh nghiệp tạm ngừng kinh doanh có thời hạn | Companies suspending business for a set time | KF
VN_FIRMS_CLOSING_M vn-dn-chogt | Doanh nghiệp ngừng hoạt động chờ giải thể | Companies stopped and waiting to dissolve | KF
VN_RETAIL_OTHER_M vn-retail-other*1000 | Doanh thu dịch vụ khác | Other consumer services | BN
VN_RETAIL_GOODS_YOY_M vn-retail-goods-yoy | Bán lẻ hàng hóa so với cùng kỳ | Retail sales of goods, year over year | PCT
VN_RETAIL_HOTEL_FOOD_YOY_M vn-retail-accom-yoy | Lưu trú, ăn uống so với cùng kỳ | Accommodation and food services, year over year | PCT
VN_RETAIL_TRAVEL_YOY_M vn-retail-travel-yoy | Du lịch lữ hành so với cùng kỳ | Travel services, year over year | PCT
VN_RETAIL_OTHER_YOY_M vn-retail-other-yoy | Dịch vụ khác so với cùng kỳ | Other consumer services, year over year | PCT
VN_RETAIL_YTD_M vn-retail-ytd-lvl*1000 | Tổng mức bán lẻ và dịch vụ từ đầu năm | Retail sales and services, year to date | BN
VN_RETAIL_GOODS_YTD_M vn-retail-goods-ytd-lvl*1000 | Bán lẻ hàng hóa từ đầu năm | Retail sales of goods, year to date | BN
VN_RETAIL_HOTEL_FOOD_YTD_M vn-retail-accom-ytd-lvl*1000 | Doanh thu lưu trú, ăn uống từ đầu năm | Accommodation and food services, year to date | BN
VN_RETAIL_TRAVEL_YTD_M vn-retail-travel-ytd-lvl*1000 | Doanh thu du lịch lữ hành từ đầu năm | Travel services, year to date | BN
VN_RETAIL_OTHER_YTD_M vn-retail-other-ytd-lvl*1000 | Doanh thu dịch vụ khác từ đầu năm | Other consumer services, year to date | BN
VN_RETAIL_OTHER_YTD_YOY_M vn-retail-other-ytd | Dịch vụ khác, lũy kế so với cùng kỳ | Other consumer services, year to date against last year | PCT
VN_TOURISTS_YTD_M vn-visitors-ytd*1e6 | Khách quốc tế từ đầu năm | Tourist arrivals, year to date | PEOPLE
VN_TOURISTS_Y vn-visitors-a*1e6 | Khách quốc tế cả năm | Tourist arrivals, full year | PEOPLE
''')
_add('prices', '''
VN_CPI_2010_INDEX_M vn-cpi-index | Chỉ số giá tiêu dùng, 2010 = 100 (World Bank) | Consumer price index, 2010 = 100 (World Bank) | IDX
VN_CPI_IMF_AVG_YOY_Y vn-infl-fc | Lạm phát bình quân năm theo IMF (năm cuối là dự báo) | Average inflation, IMF (last year is a forecast) | PCT
VN_CPI_TARGET_AVG_YOY_Y vn-cpi-target | Mục tiêu lạm phát bình quân của Quốc hội | Average inflation target of the National Assembly | PCT
VN_PPI_YOY_Y vn-ppi-a | Giá sản xuất (PPI) bình quân năm | Producer prices (PPI), annual average | PCT
''')
_add('goods', '''
VN_PETROL_RON95V_D vn-ron95v | Xăng E10 RON 95-V (Petrolimex, vùng 1) | E10 RON 95-V petrol (Petrolimex, zone 1) | LITRE
VN_DIESEL_LOW_SULFUR_D vn-do0001 | Dầu diesel 0,001S-V (Petrolimex, vùng 1) | Diesel 0.001S-V (Petrolimex, zone 1) | LITRE
VN_KEROSENE_D vn-kerosene | Dầu hỏa 2-K (Petrolimex, vùng 1) | Kerosene 2-K (Petrolimex, zone 1) | LITRE
VN_LPG_12KG_D vn-lpg12-avg | Gas Petrolimex bình 12 kg, bình quân 3 miền | Petrolimex gas, 12 kg cylinder, average of 3 regions | CYLINDER
VN_LPG_12KG_HANOI_D vn-lpg12-hn | Gas Petrolimex bình 12 kg, Hà Nội | Petrolimex gas, 12 kg cylinder, Hanoi | CYLINDER
VN_LPG_12KG_DANANG_D vn-lpg12-dn | Gas Petrolimex bình 12 kg, Đà Nẵng | Petrolimex gas, 12 kg cylinder, Da Nang | CYLINDER
VN_LPG_12KG_HCMC_D vn-lpg12-hcm | Gas Petrolimex bình 12 kg, TP.HCM | Petrolimex gas, 12 kg cylinder, Ho Chi Minh City | CYLINDER
VN_LPG_48KG_D vn-lpg48-avg | Gas Petrolimex bình 48 kg, bình quân 3 miền | Petrolimex gas, 48 kg cylinder, average of 3 regions | CYLINDER
VN_LPG_48KG_HANOI_D vn-lpg48-hn | Gas Petrolimex bình 48 kg, Hà Nội | Petrolimex gas, 48 kg cylinder, Hanoi | CYLINDER
VN_LPG_48KG_DANANG_D vn-lpg48-dn | Gas Petrolimex bình 48 kg, Đà Nẵng | Petrolimex gas, 48 kg cylinder, Da Nang | CYLINDER
VN_LPG_48KG_HCMC_D vn-lpg48-hcm | Gas Petrolimex bình 48 kg, TP.HCM | Petrolimex gas, 48 kg cylinder, Ho Chi Minh City | CYLINDER
VN_ELEC_PRICE_FACTORY_D vn-elec-sx110 | Giá điện sản xuất từ 110 kV trở lên | Electricity price for factories, 110 kV and above | KWH
VN_ELEC_PRICE_ZONE_D vn-elec-kcn22 | Giá điện bán buôn khu công nghiệp 22–110 kV | Wholesale electricity price for industrial zones, 22–110 kV | KWH
VN_ELEC_PRICE_HOME_1_D vn-elec-hh1 | Giá điện sinh hoạt bậc 1 | Household electricity price, tier 1 | KWH
VN_ELEC_PRICE_HOME_2_D vn-elec-hh2 | Giá điện sinh hoạt bậc 2 | Household electricity price, tier 2 | KWH
VN_ELEC_PRICE_HOME_3_D vn-elec-hh3 | Giá điện sinh hoạt bậc 3 | Household electricity price, tier 3 | KWH
VN_ELEC_PRICE_HOME_4_D vn-elec-hh4 | Giá điện sinh hoạt bậc 4 | Household electricity price, tier 4 | KWH
VN_ELEC_PRICE_HOME_5_D vn-elec-hh5 | Giá điện sinh hoạt bậc 5 | Household electricity price, tier 5 | KWH
VN_ELEC_PRICE_HOME_6_D vn-elec-hh6 | Giá điện sinh hoạt bậc 6 | Household electricity price, tier 6 | KWH
VN_RICE_EXPORT_PRICE_25_D vn-rice-vn25 | Gạo Việt Nam 25% tấm xuất khẩu (FOB) | Vietnamese rice 25% broken, export price (FOB) | TONNE
VN_RICE_EXPORT_PRICE_JASMINE_D vn-rice-jasmine | Gạo Jasmine Việt Nam xuất khẩu (FOB) | Vietnamese Jasmine rice, export price (FOB) | TONNE
VN_PADDY_LONG_D vn-paddy-long | Lúa hạt dài tươi tại ruộng, Đồng bằng sông Cửu Long | Fresh long-grain paddy at the field, Mekong Delta | KG
VN_RICE_MILLED_D vn-rice-white1 | Gạo nguyên liệu xát trắng loại 1, Đồng bằng sông Cửu Long | Milled white rice grade 1, Mekong Delta | KG
VN_HOG_FARM_NORTH_D vn-hog-north | Heo hơi tại trại miền Bắc (bán buôn) | Live hogs at farms in the North (wholesale) | KG
VN_HOG_NORTH_D vn-hog-bac | Heo hơi, bình quân miền Bắc | Live hogs, average of the North | KG
VN_HOG_CENTRAL_D vn-hog-trung | Heo hơi, bình quân miền Trung và Tây Nguyên | Live hogs, average of the Centre and Highlands | KG
VN_HOG_SOUTH_D vn-hog-nam | Heo hơi, bình quân miền Nam | Live hogs, average of the South | KG
VN_STEEL_COIL_HPG_D vn-steel-hpg-coil | Thép cuộn CB240 Hòa Phát, miền Bắc | Hoa Phat CB240 steel coil, North | KG
VN_STEEL_COIL_VAS_D vn-steel-vas-coil | Thép cuộn CB240 VAS, miền Bắc | VAS CB240 steel coil, North | KG
VN_STEEL_REBAR_VAS_D vn-steel-vas-d10 | Thép thanh D10 VAS, miền Bắc | VAS D10 steel rebar, North | KG
VN_PANGASIUS_FRY_D vn-pangasius-fry | Cá tra giống 30–35 con/kg | Pangasius fingerlings, 30–35 per kg | KG
VN_SHRIMP_TIGER_D vn-shrimp-tiger | Tôm sú 40 con/kg tại ao | Black tiger shrimp, 40 per kg, at the pond | KG
VN_SQUID_D vn-squid | Mực ống 17–24 con/kg | Squid, 17–24 per kg | KG
VN_GOLD_WORLD_D vn-gold-world | Vàng thế giới quy đổi ra VND | World gold price converted to VND | TAEL
''')

_RATES = {'large': ('LARGE4', 'bình quân MBB, ACB, TCB, VPB', 'average of MBB, ACB, TCB, VPB'),
          'other': ('REST', 'bình quân các ngân hàng còn lại', 'average of the remaining banks'),
          'jsb': ('PRIVATE', 'bình quân ngân hàng cổ phần lớn', 'average of large private banks'),
          'listed': ('LISTED', 'bình quân ngân hàng niêm yết', 'average of listed banks'),
          'big4': ('BIG4', 'nhóm Big 4', 'Big 4 banks'), 'max': ('HIGHEST', 'cao nhất thị trường', 'highest on the market')}
_add('deposit-rates', '\n'.join(
    f'VN_DEPOSIT_RATE_{months}M_{_RATES[kind][0]}_D vn-dep{months}-{kind} | Lãi suất tiền gửi {months} tháng, {_RATES[kind][1]}'
    f' | {months}-month deposit rate, {_RATES[kind][2]} | RATE'
    for months, kinds in ((1, 'large other'), (3, 'large other'), (6, 'large other jsb listed'), (9, 'big4 large other'),
                          (12, 'large other jsb listed max'))
    for kind in kinds.split()) + '''
VN_DEPOSIT_RATE_12M_Y vn-dep-rate-a | Lãi suất tiền gửi 12 tháng (ADB) | 12-month deposit rate (ADB) | RATE
''')
_add('policy-rates', '''
VN_OVERNIGHT_LENDING_RATE_D vn-on-lending-rate | Lãi suất cho vay qua đêm của NHNN | State Bank overnight lending rate | RATE
VN_DEPOSIT_CAP_UNDER_1M_D vn-dep-cap-lt1m | Trần lãi suất tiền gửi không kỳ hạn và dưới 1 tháng | Deposit rate cap, demand and under 1 month | RATE
VN_DEPOSIT_CAP_1M_6M_D vn-dep-cap-1-6m | Trần lãi suất tiền gửi từ 1 đến dưới 6 tháng | Deposit rate cap, 1 to under 6 months | RATE
VN_LENDING_CAP_D vn-lend-cap | Trần lãi suất cho vay ngắn hạn, lĩnh vực ưu tiên | Short-term lending rate cap, priority sectors | RATE
VN_RESERVE_RATIO_12M_D vn-rrr-vnd-ge12 | Tỷ lệ dự trữ bắt buộc, tiền gửi VND từ 12 tháng | Reserve requirement, VND deposits of 12 months and over | PCT
VN_RESERVE_RATIO_FX_D vn-rrr-fx-lt12 | Tỷ lệ dự trữ bắt buộc, tiền gửi ngoại tệ dưới 12 tháng | Reserve requirement, foreign currency deposits under 12 months | PCT
VN_RESERVE_RATIO_FX_12M_D vn-rrr-fx-ge12 | Tỷ lệ dự trữ bắt buộc, tiền gửi ngoại tệ từ 12 tháng | Reserve requirement, foreign currency deposits of 12 months and over | PCT
VN_RESERVE_INTEREST_D vn-rr-int-vnd | Lãi suất NHNN trả cho dự trữ bắt buộc bằng VND | Interest on required reserves in VND | RATE
VN_RESERVE_INTEREST_EXCESS_D vn-xr-int-vnd | Lãi suất NHNN trả cho tiền gửi vượt dự trữ bằng VND | Interest on excess reserves in VND | RATE
VN_RESERVE_INTEREST_FX_D vn-rr-int-fx | Lãi suất NHNN trả cho dự trữ bắt buộc bằng ngoại tệ | Interest on required reserves in foreign currency | RATE
VN_RESERVE_INTEREST_FX_EXCESS_D vn-xr-int-fx | Lãi suất NHNN trả cho tiền gửi vượt dự trữ bằng ngoại tệ | Interest on excess reserves in foreign currency | RATE
VN_INTERBANK_SPREAD_USD_ON_D vn-on-spread | Chênh lệch lãi suất qua đêm VND và USD | Overnight rate gap between VND and USD | PP
VN_INTERBANK_VOL_D vn-ib-turnover*1000 | Doanh số liên ngân hàng VND trong ngày | Interbank VND turnover in the day | BN
VN_INTERBANK_ON_SHARE_D vn-ib-on-share | Tỷ trọng giao dịch qua đêm trong doanh số liên ngân hàng | Overnight share of interbank turnover | PCT
''')
_add('bonds', '''
VN_BOND_HNX_5Y_D vn-gb-5y | Lợi suất trái phiếu chính phủ 5 năm (HNX) | 5-year government bond yield (HNX) | RATE
VN_BOND_HNX_10Y_D vn-gb-10y | Lợi suất trái phiếu chính phủ 10 năm (HNX) | 10-year government bond yield (HNX) | RATE
VN_BOND_SPREAD_10Y_2Y_D vn-gb-10y2y | Chênh lệch lợi suất 10 năm và 2 năm (HNX) | 10-year less 2-year yield (HNX) | BP
VN_BOND_SPREAD_10Y_2Y_ADB_D vn-gb-spread-abo | Chênh lệch lợi suất 10 năm và 2 năm (ADB) | 10-year less 2-year yield (ADB) | BP
VN_BOND_REPO_RATE_14D_D vn-repo14d | Lãi suất repo trái phiếu chính phủ khoảng 14 ngày (HNX) | Government bond repo rate, about 14 days (HNX) | RATE
VN_BOND_AUCTION_RATE_5Y_D vn-gb-auc-5y | Lãi suất trúng thầu trái phiếu chính phủ 5 năm | Auction rate, 5-year government bond | RATE
VN_BOND_AUCTION_RATE_10Y_D vn-gb-auc-10y | Lãi suất trúng thầu trái phiếu chính phủ 10 năm | Auction rate, 10-year government bond | RATE
VN_BOND_AUCTION_OFFERED_M vn-gb-auc-offered*1000 | Trái phiếu chính phủ gọi thầu trong tháng | Government bonds offered in the month | BN
VN_BOND_AUCTION_SOLD_M vn-gb-auc-won*1000 | Trái phiếu chính phủ trúng thầu trong tháng | Government bonds sold in the month | BN
VN_BOND_AUCTION_COVER_M vn-gb-auc-cover | Đặt thầu so với gọi thầu trái phiếu chính phủ | Bids to offer, government bond auctions | TIMES
VN_BOND_TRADED_D vn-gb-turnover | Giao dịch trái phiếu chính phủ thứ cấp, gồm repo | Government bonds traded, with repos | BN
VN_BOND_TRADED_OUTRIGHT_D vn-gb-outright | Giao dịch trái phiếu chính phủ thứ cấp, mua bán hẳn | Government bonds traded outright | BN
''')
_add('money', '''
VN_M2_YOY_Y vn-m2-growth-a | Tăng trưởng cung tiền M2 cả năm | Full-year M2 growth | PCT
VN_M2_ADB_PCT_GDP_Y vn-m2-gdp | Cung tiền M2 so với GDP (ADB) | Money supply M2 to GDP (ADB) | GDP
VN_CREDIT_DOMESTIC_PCT_GDP_Y vn-dc-gdp | Tổng tín dụng nội địa so với GDP | Domestic credit to GDP | GDP
VN_DEPOSITS_HOUSEHOLD_VS_DEC_M vn-dep-dancu-ytd | Tăng trưởng tiền gửi dân cư từ đầu năm | Household deposit growth since January | PCT
VN_DEPOSITS_VS_DEC_Q vn-deposit-ytd | Tăng trưởng huy động từ đầu năm tại ngày chốt báo cáo quý | Deposit growth, year to date at the quarterly reporting cutoff | PCT
VN_RESERVES_SDR_M vn-res-sdr | Quyền rút vốn đặc biệt (SDR) trong dự trữ | Special drawing rights (SDR) in reserves | MU
VN_RESERVES_Y vn-reserves-a*1000 | Dự trữ ngoại hối cuối năm | Foreign exchange reserves, year end | MU
''')

_TENORS = {**{f't{days}': (f'{days}D', f'{days} ngày', f'{days}-day') for days in (7, 8, 14, 21, 28, 35, 56, 63, 91, 105, 140)},
           'tx': ('UNSPLIT', 'chưa tách kỳ hạn', 'term not given')}


def _omo(page: str, code: str, vi: str, en: str, tenors: str) -> str:
    """Volume sold, rate and volume falling due, by term. Auctions of a term come and go, so these series have gaps."""
    lines = []
    for tenor in tenors.split():
        part, name_vi, name_en = _TENORS[tenor]
        for ending, what, (word_vi, word_en), unit in (
                ('won', 'SOLD', ('trúng thầu', 'sold'), 'BN'), ('rate', 'RATE', ('lãi suất', 'rate'), 'RATE'), ('mat', 'DUE', ('đáo hạn', 'falling due'), 'BN')):
            if f'vn-omo-{page}-{tenor}-{ending}' in _NO_RATE | SKIPPED:
                continue
            lines.append(f'VN_OMO_{code}_{part}_{what}_D vn-omo-{page}-{tenor}-{ending} | OMO: {vi} {name_vi}, {word_vi} | OMO: {en}, {name_en}, {word_en} | {unit}')
    return '\n'.join(lines)


_NO_RATE = {'vn-omo-repo-tx-rate', 'vn-omo-bill-t140-rate', 'vn-omo-bill-tx-rate'}
_add('omo', '''
VN_OMO_NET_WEEK_D vn-omo-net-w | OMO: bơm hút ròng trong tuần | OMO: net injection in the week | BN
VN_OMO_NET_M vn-omo-net-m | OMO: bơm hút ròng | OMO: net injection | BN
VN_OMO_REPO_NET_D vn-omo-net-repo | OMO: bơm hút ròng qua cầm cố | OMO: net injection through reverse repos | BN
VN_OMO_REPO_SOLD_D vn-omo-repo-won | OMO: cầm cố, trúng thầu | OMO: reverse repo, sold | BN
VN_OMO_REPO_DUE_D vn-omo-repo-mat | OMO: cầm cố, đáo hạn | OMO: reverse repo, falling due | BN
''' + _omo('repo', 'REPO', 'cầm cố', 'reverse repo', 't7 t8 t14 t21 t28 t35 t56 t63 t91 t105 tx'))
_add('omo-bills', '''
VN_OMO_BILLS_NET_D vn-omo-net-bill | OMO: bơm hút ròng qua tín phiếu | OMO: net injection through bills | BN
VN_OMO_BILLS_SOLD_D vn-omo-bill-won | OMO: tín phiếu, trúng thầu | OMO: bills, sold | BN
VN_OMO_BILLS_RATE_D vn-omo-bill-rate | OMO: tín phiếu, lãi suất bình quân | OMO: bills, average rate | RATE
VN_OMO_BILLS_DUE_D vn-omo-bill-mat | OMO: tín phiếu, đáo hạn | OMO: bills, falling due | BN
''' + _omo('bill', 'BILLS', 'tín phiếu', 'bills', 't7 t14 t28 t56 t91 t140 tx'))
_add('stock-market', '''
VN_VNINDEX_D wd-idx-vnindex | VN-Index | VN-Index | PT
VN_VN30_D wd-idx-vn30 | VN30 | VN30 | PT
VN_HNXINDEX_D wd-idx-hnx | HNX-Index | HNX-Index | PT
VN_HNX30_D wd-idx-hnx30 | HNX30 | HNX30 | PT
VN_UPCOMINDEX_D wd-idx-upcom | UPCoM-Index | UPCoM-Index | PT
VN_VNINDEX_PE_D vn-index-pe | P/E của VN-Index | VN-Index P/E | TIMES
VN_VNINDEX_PB_D vn-index-pb | P/B của VN-Index | VN-Index P/B | TIMES
VN_VNINDEX_DIVIDEND_D vn-index-dy | Tỷ suất cổ tức của VN-Index | VN-Index dividend yield | PCT
VN_VNINDEX_ABOVE_MA200_SHARE_D vn-breadth-ma200 | Tỷ lệ cổ phiếu VN-Index trên đường MA200 | VN-Index stocks above their 200-day average | PCT
VN_STOCK_CAP_D vn-mcap-all*1000 | Vốn hóa toàn thị trường | Market value of all exchanges | BN
VN_STOCK_CAP_FLOAT_Q vn-ffcap*1000 | Vốn hóa cổ phiếu tự do chuyển nhượng | Free-float market value | BN
VN_HOSE_TRADED_M vn-hose-turnover-m*1000 | Giá trị giao dịch HOSE trong tháng | HOSE turnover in the month | BN
VN_HOSE_TRADED_SESSION_M vn-hose-adv-m*1000 | Giá trị giao dịch HOSE bình quân phiên | HOSE turnover, average per session | BN
VN_HOSE_FOREIGN_NET_BUY_M vn-hose-foreign-m*1000 | Khối ngoại mua ròng trên HOSE | Foreign net buying on HOSE | BN
VN_FOREIGN_CODES_NEW_M vn-foreign-codes-new | Mã giao dịch cấp mới cho nhà đầu tư nước ngoài | New trading codes for foreign investors | CODES
VN_MARGIN_MARKET_Q vn-margin-est*1000 | Dư nợ margin toàn thị trường (ước tính) | Margin loans of the whole market (estimate) | BN
VN_MARGIN_FLOAT_SHARE_Q vn-margin-ffcap | Dư nợ margin so với vốn hóa tự do chuyển nhượng | Margin loans to free-float market value | PCT
VN_MARGIN_FLOAT_HOSE_SHARE_Q vn-margin-ffcap-hose | Dư nợ margin so với vốn hóa tự do chuyển nhượng HOSE | Margin loans to HOSE free-float market value | PCT
VN_MARGIN_CAP_SHARE_Q vn-margin-cap | Dư nợ margin so với tổng vốn hóa | Margin loans to total market value | PCT
VN_MARGIN_LOANS_QOQ_Q vn-margin-qoq | Dư nợ cho vay công ty chứng khoán so với quý trước | Brokers' loans against the quarter before | PCT
VN_MARGIN_LOANS_YOY_Q vn-margin-yoy | Dư nợ cho vay công ty chứng khoán so với cùng kỳ | Brokers' loans, year over year | PCT
VN_MARGIN_EQUITY_SHARE_Q vn-margin-equity | Dư nợ cho vay so với vốn chủ công ty chứng khoán (trần 200%) | Brokers' loans to their equity (limit 200%) | PCT
VN_MARGIN_SESSIONS_Q vn-margin-liq | Dư nợ cho vay so với giao dịch bình quân phiên HOSE | Brokers' loans to average HOSE turnover per session | DAYS
VN_BROKER_EQUITY_Q vn-sec-equity*1000 | Vốn chủ sở hữu công ty chứng khoán niêm yết | Equity of listed brokers | BN
VN_BROKER_REPORTS_Q vn-margin-n | Số công ty chứng khoán đã có báo cáo quý | Brokers with a quarterly report out | FIRMS
''')
_add('trade', '''
VN_TRADE_BALANCE_FDI_M vn-xnk-b-fdi | Cán cân thương mại của khu vực FDI | Trade balance, FDI sector | MU
VN_TRADE_BALANCE_DOMESTIC_M vn-xnk-b-dom | Cán cân thương mại của khu vực trong nước | Trade balance, domestic sector | MU
VN_EXPORT_YOY_M vn-export-yoy | Xuất khẩu so với cùng kỳ | Exports, year over year | PCT
VN_IMPORT_YOY_M vn-import-yoy | Nhập khẩu so với cùng kỳ | Imports, year over year | PCT
VN_EXPORT_YTD_M vn-export-ytd*1000 | Xuất khẩu từ đầu năm | Exports, year to date | MU
VN_IMPORT_YTD_M vn-import-ytd*1000 | Nhập khẩu từ đầu năm | Imports, year to date | MU
VN_TRADE_BALANCE_YTD_M vn-trade-bal-ytd*1000 | Cán cân thương mại từ đầu năm | Trade balance, year to date | MU
VN_EXPORT_HALF_MONTH_D vn-export-half*1000 | Xuất khẩu từng nửa tháng (Hải quan) | Exports in each half month (Customs) | MU
VN_IMPORT_HALF_MONTH_D vn-import-half*1000 | Nhập khẩu từng nửa tháng (Hải quan) | Imports in each half month (Customs) | MU
VN_FDI_REG_YTD_YOY_M vn-fdi-reg-yoy | FDI đăng ký, lũy kế so với cùng kỳ | Registered FDI, year to date against last year | PCT
VN_BOP_CURRENT_IMF_PCT_GDP_Y vn-ca-fc | Cán cân vãng lai so với GDP theo IMF (năm cuối là dự báo) | Current account to GDP, IMF (last year is a forecast) | GDP
''')
_add('partners', '''
VN_EXPORT_NL_M vn-xkm-ha-lan | Xuất khẩu sang Hà Lan | Exports to the Netherlands | MU
VN_EXPORT_MX_M vn-xkm-mexico | Xuất khẩu sang Mexico | Exports to Mexico | MU
VN_IMPORT_TH_M vn-nkm-thai-lan | Nhập khẩu từ Thái Lan | Imports from Thailand | MU
VN_IMPORT_MY_M vn-nkm-malaysia | Nhập khẩu từ Malaysia | Imports from Malaysia | MU
VN_IMPORT_ID_M vn-nkm-indonesia | Nhập khẩu từ Indonesia | Imports from Indonesia | MU
''')
_add('goods-trade', '''
VN_EXPORT_CINNAMON_M vn-xk-que-va-hoa-que | Xuất khẩu quế và hoa quế | Exports: Cinnamon | MU
VN_EXPORT_CASSAVA_ROOT_M vn-xk-san-va-cac-san-pham-tu-san--san | Xuất khẩu sắn (chưa chế biến) | Exports: Cassava, unprocessed | MU
VN_EXPORT_FATS_OILS_M vn-xk-dau-mo-dong-thuc-vat | Xuất khẩu dầu mỡ động thực vật | Exports: Animal and vegetable fats and oils | MU
VN_EXPORT_FOOD_OTHER_M vn-xk-che-pham-thuc-pham-khac | Xuất khẩu chế phẩm thực phẩm khác | Exports: Other food preparations | MU
VN_EXPORT_WOOD_PRODUCTS_M vn-xk-go-va-san-pham-go--san-pham-go | Xuất khẩu sản phẩm gỗ | Exports: Wood products | MU
VN_EXPORT_FABRIC_M vn-xk-hang-det-may--vai-cac-loai | Xuất khẩu vải các loại | Exports: Fabrics | MU
VN_EXPORT_TEXTILE_MADE_UP_M vn-xk-san-pham-det-da-hoan-thien-khac | Xuất khẩu sản phẩm dệt đã hoàn thiện khác | Exports: Other made-up textiles | MU
VN_EXPORT_METALS_OTHER_M vn-xk-kim-loai-thuong-khac | Xuất khẩu kim loại thường khác | Exports: Other base metals | MU
VN_EXPORT_METAL_PRODUCTS_OTHER_M vn-xk-san-pham-tu-kim-loai-thuong-khac | Xuất khẩu sản phẩm từ kim loại thường khác | Exports: Products of other base metals | MU
VN_EXPORT_APPLIANCES_M vn-xk-hang-dien-gia-dung-va-linh-kien | Xuất khẩu hàng điện gia dụng và linh kiện | Exports: Home appliances and parts | MU
VN_IMPORT_CASSAVA_M vn-nk-san-va-cac-san-pham-tu-san | Nhập khẩu sắn và các sản phẩm từ sắn | Imports: Cassava and products | MU
VN_IMPORT_TOYS_SPORT_M vn-nk-do-choi-dung-cu-the-thao-va-bo-phan | Nhập khẩu đồ chơi, dụng cụ thể thao | Imports: Toys and sports goods | MU
''')
_add('bop', '''
VN_BOP_CURRENT_CAPITAL_Q vn-bop-ckab | Cán cân vãng lai và cán cân vốn (BOP) | Current and capital accounts (BOP) | MU
VN_BOP_GOODS_EXPORT_Q vn-bop-goods-x | Xuất khẩu hàng hóa, giá FOB (BOP) | Goods exports, FOB (BOP) | MU
VN_BOP_GOODS_IMPORT_Q vn-bop-goods-m | Nhập khẩu hàng hóa, giá FOB (BOP) | Goods imports, FOB (BOP) | MU
VN_BOP_SERVICES_EXPORT_Q vn-bop-serv-x | Xuất khẩu dịch vụ (BOP) | Services exports (BOP) | MU
VN_BOP_SERVICES_IMPORT_Q vn-bop-serv-m | Nhập khẩu dịch vụ (BOP) | Services imports (BOP) | MU
VN_BOP_INCOME_Q vn-bop-inc1 | Thu nhập đầu tư ròng (BOP) | Net investment income (BOP) | MU
VN_BOP_INCOME_IN_Q vn-bop-inc1-x | Thu nhập đầu tư, thu về (BOP) | Investment income received (BOP) | MU
VN_BOP_INCOME_OUT_Q vn-bop-inc1-m | Thu nhập đầu tư, trả ra (BOP) | Investment income paid (BOP) | MU
VN_BOP_TRANSFERS_Q vn-bop-inc2 | Chuyển giao vãng lai ròng (BOP) | Net current transfers (BOP) | MU
VN_BOP_TRANSFERS_IN_Q vn-bop-inc2-x | Chuyển giao vãng lai, nhận về (BOP) | Current transfers received (BOP) | MU
VN_BOP_TRANSFERS_OUT_Q vn-bop-inc2-m | Chuyển giao vãng lai, chuyển đi (BOP) | Current transfers paid (BOP) | MU
VN_BOP_DIRECT_OUT_Q vn-bop-di-a | Đầu tư trực tiếp ra nước ngoài (BOP) | Direct investment abroad (BOP) | MU
VN_BOP_DIRECT_IN_Q vn-bop-di-l | Đầu tư trực tiếp vào Việt Nam (BOP) | Direct investment in Vietnam (BOP) | MU
VN_BOP_PORTFOLIO_OUT_Q vn-bop-pi-a | Đầu tư gián tiếp ra nước ngoài (BOP) | Portfolio investment abroad (BOP) | MU
VN_BOP_PORTFOLIO_IN_Q vn-bop-pi-l | Đầu tư gián tiếp vào Việt Nam (BOP) | Portfolio investment in Vietnam (BOP) | MU
VN_BOP_OTHER_Q vn-bop-oi | Đầu tư khác ròng (BOP) | Net other investment (BOP) | MU
VN_BOP_OTHER_OUT_Q vn-bop-oi-a | Đầu tư khác, tài sản có (BOP) | Other investment, assets (BOP) | MU
VN_BOP_DEPOSITS_OUT_Q vn-bop-oi-a-dep | Tiền gửi ở nước ngoài (BOP) | Currency and deposits abroad (BOP) | MU
VN_BOP_DEPOSITS_OUT_BANKS_Q vn-bop-oi-a-dep-bank | Tiền gửi ở nước ngoài của tổ chức tín dụng (BOP) | Currency and deposits abroad, banks (BOP) | MU
VN_BOP_DEPOSITS_OUT_HOMES_Q vn-bop-oi-a-dep-hh | Tiền và tiền gửi ngoại tệ của dân cư (BOP) | Currency and deposits abroad, households (BOP) | MU
VN_BOP_RECEIVABLES_Q vn-bop-oi-a-oth | Phải thu khác, tài sản có (BOP) | Other receivables, assets (BOP) | MU
VN_BOP_OTHER_IN_Q vn-bop-oi-l | Đầu tư khác, tài sản nợ (BOP) | Other investment, liabilities (BOP) | MU
VN_BOP_DEPOSITS_IN_Q vn-bop-oi-l-dep | Tiền gửi của người nước ngoài (BOP) | Foreigners' currency and deposits (BOP) | MU
VN_BOP_DEPOSITS_IN_BANKS_Q vn-bop-oi-l-dep-bank | Tiền gửi của người nước ngoài tại tổ chức tín dụng (BOP) | Foreigners' deposits at banks (BOP) | MU
VN_BOP_DEPOSITS_IN_HOMES_Q vn-bop-oi-l-dep-hh | Tiền gửi, tài sản nợ của dân cư (BOP) | Currency and deposits, household liabilities (BOP) | MU
VN_BOP_LOANS_Q vn-bop-oi-l-loan | Vay, trả nợ nước ngoài ròng (BOP) | Net foreign borrowing (BOP) | MU
VN_BOP_LOANS_SHORT_Q vn-bop-oi-l-loan-s | Vay nước ngoài ngắn hạn ròng (BOP) | Net short-term foreign borrowing (BOP) | MU
VN_BOP_LOANS_LONG_Q vn-bop-oi-l-loan-l | Vay nước ngoài dài hạn ròng (BOP) | Net long-term foreign borrowing (BOP) | MU
VN_BOP_LOANS_LONG_GOV_Q vn-bop-oi-l-loan-l-gov | Vay nước ngoài dài hạn ròng của Chính phủ (BOP) | Net long-term foreign borrowing, government (BOP) | MU
VN_BOP_LOANS_LONG_PRIVATE_Q vn-bop-oi-l-loan-l-pri | Vay nước ngoài dài hạn ròng của tư nhân (BOP) | Net long-term foreign borrowing, private (BOP) | MU
VN_BOP_RESERVES_ALL_Q vn-bop-rel | Dự trữ và các mục liên quan (BOP) | Reserves and related items (BOP) | MU
VN_BOP_RESERVES_Q vn-bop-res | Thay đổi tài sản dự trữ (BOP) | Change in reserve assets (BOP) | MU
''')

_FDI = {
    'sec-cong-nghiep-che-bien-che-tao': ('MANUF', 'chế biến, chế tạo', 'manufacturing'),
    'sec-hoat-dong-kinh-doanh-bat-dong-san': ('PROPERTY', 'bất động sản', 'real estate'),
    'sec-xay-dung': ('BUILDING', 'xây dựng', 'construction'),
    'sec-dich-vu-luu-tru-va-an-uong': ('HOTEL_FOOD', 'lưu trú, ăn uống', 'accommodation and food'),
    'sec-hoat-dong-chuyen-mon-khoa-hoc-cong-nghe': ('SCIENCE', 'chuyên môn, khoa học, công nghệ', 'professional, scientific and technical services'),
    'sec-ban-buon-va-ban-le-sua-chua-o-to-mo-to-x': ('TRADE', 'bán buôn, bán lẻ, sửa chữa xe', 'wholesale, retail and vehicle repair'),
    'sec-san-xuat-phan-phoi-dien-khi-nuoc-dieu-ho': ('ELEC', 'điện, khí, nước', 'electricity, gas and steam'),
    'sec-van-tai-kho-bai': ('TRANSPORT', 'vận tải, kho bãi', 'transport and storage'),
    'sec-cap-nuoc-va-xu-ly-chat-thai': ('WATER', 'cấp nước, xử lý chất thải', 'water supply and waste treatment'),
    'sec-thong-tin-va-truyen-thong': ('ICT', 'thông tin, truyền thông', 'information and communication'),
    'sec-khai-khoang': ('MINING', 'khai khoáng', 'mining'),
    'cont-chau-a': ('ASIA', 'từ châu Á', 'from Asia'), 'cont-chau-au': ('EUROPE', 'từ châu Âu', 'from Europe'),
    'cont-chau-my': ('AMERICAS', 'từ châu Mỹ', 'from the Americas'), 'cont-chau-phi': ('AFRICA', 'từ châu Phi', 'from Africa'),
    'cont-chau-dai-duong': ('OCEANIA', 'từ châu Đại Dương', 'from Oceania'),
    'ctry-han-quoc': ('KR', 'từ Hàn Quốc', 'from South Korea'), 'ctry-hong-kong': ('HK', 'từ Hồng Kông', 'from Hong Kong'),
    'ctry-singapore': ('SG', 'từ Singapore', 'from Singapore'), 'ctry-nhat-ban': ('JP', 'từ Nhật Bản', 'from Japan'),
    'ctry-trung-quoc': ('CN', 'từ Trung Quốc', 'from China'), 'ctry-dai-loan': ('TW', 'từ Đài Loan', 'from Taiwan'),
    'ctry-malaysia': ('MY', 'từ Malaysia', 'from Malaysia'), 'ctry-indonesia': ('ID', 'từ Indonesia', 'from Indonesia'),
    'ctry-thai-lan': ('TH', 'từ Thái Lan', 'from Thailand'), 'ctry-ha-lan': ('NL', 'từ Hà Lan', 'from the Netherlands'),
    'ctry-dan-mach': ('DK', 'từ Đan Mạch', 'from Denmark'),
    'ctry-quan-dao-virgin-thuoc-anh': ('VG', 'từ quần đảo Virgin thuộc Anh', 'from the British Virgin Islands'),
    'prov-bac-ninh': ('BACNINH', 'vào Bắc Ninh', 'into Bac Ninh'), 'prov-tp-ho-chi-minh': ('HCMC', 'vào TP.HCM', 'into Ho Chi Minh City'),
    'prov-thai-nguyen': ('THAINGUYEN', 'vào Thái Nguyên', 'into Thai Nguyen'), 'prov-dong-nai': ('DONGNAI', 'vào Đồng Nai', 'into Dong Nai'),
    'prov-tay-ninh': ('TAYNINH', 'vào Tây Ninh', 'into Tay Ninh'), 'prov-hai-phong': ('HAIPHONG', 'vào Hải Phòng', 'into Hai Phong'),
    'prov-ha-noi': ('HANOI', 'vào Hà Nội', 'into Hanoi'), 'prov-phu-tho': ('PHUTHO', 'vào Phú Thọ', 'into Phu Tho'),
    'prov-ninh-binh': ('NINHBINH', 'vào Ninh Bình', 'into Ninh Binh'), 'prov-nghe-an': ('NGHEAN', 'vào Nghệ An', 'into Nghe An'),
    'prov-hung-yen': ('HUNGYEN', 'vào Hưng Yên', 'into Hung Yen'), 'prov-thanh-hoa': ('THANHHOA', 'vào Thanh Hóa', 'into Thanh Hoa'),
}
# The site lists the ten largest of each kind, so the two lists differ a little.
_ONLY_TOTAL = {'sec-khai-khoang', 'ctry-thai-lan', 'ctry-quan-dao-virgin-thuoc-anh', 'prov-hung-yen', 'prov-thanh-hoa'}
_ONLY_YEAR = {'sec-cap-nuoc-va-xu-ly-chat-thai', 'ctry-indonesia', 'ctry-dan-mach', 'prov-phu-tho', 'prov-nghe-an'}
_add('fdi-year', '\n'.join(f'VN_FDI_REG_{code}_YTD_M vn-fdi-reg-{page} | FDI đăng ký từ đầu năm, {vi} | Registered FDI, year to date, {en} | MU'
                           for page, (code, vi, en) in _FDI.items() if page not in _ONLY_TOTAL))
_add('fdi-total', '\n'.join(f'VN_FDI_STOCK_{code}_M vn-fdi-cum-{page} | FDI còn hiệu lực, {vi} | FDI in force, {en} | MU'
                            for page, (code, vi, en) in _FDI.items() if page not in _ONLY_YEAR))

_add('fiscal', '''
VN_BUDGET_REVENUE_YTD_M vn-rev-ytd*1000 | Thu ngân sách từ đầu năm | Budget revenue, year to date | BN
VN_BUDGET_REVENUE_PLAN_SHARE_M vn-rev-pct | Thu ngân sách từ đầu năm so với dự toán cả năm | Budget revenue since January to the plan for the year | PCT
VN_BUDGET_SPENDING_YTD_M vn-exp-ytd*1000 | Chi ngân sách từ đầu năm | Budget spending, year to date | BN
VN_BUDGET_TAX_FARMLAND_Q vn-bud-rev-agriland | Thu thuế sử dụng đất nông nghiệp | Farm land use tax revenue | BN
VN_BUDGET_SPENDING_WAGE_REFORM_Q vn-bud-exp-wage | Chi cải cách tiền lương | Spending on wage reform | BN
VN_BUDGET_SPENDING_RESERVE_Y vn-bud-exp-reserve | Chi dự phòng | Spending from reserves | BN
VN_BUDGET_SPENDING_EXTRA_Y vn-bud-exp-extra | Chi từ nguồn tăng, giảm thu | Spending from revenue above or below plan | BN
VN_GOV_DEBT_IMF_PCT_GDP_Y vn-debt-fc | Nợ chính phủ so với GDP theo IMF (năm cuối là dự báo) | Government debt to GDP, IMF (last year is a forecast) | GDP
''')
_FLOWS = {'out': ('LEFT', 'dư nợ', 'outstanding'), 'draw': ('DRAWN', 'rút vốn', 'drawn'), 'borrow': ('DRAWN', 'vay', 'borrowed'),
          'pay': ('PAID', 'trả nợ', 'paid'), 'prin': ('PRINCIPAL', 'trả gốc', 'principal paid'), 'int': ('INTEREST', 'trả lãi và phí', 'interest and fees paid')}
_DEBTS = {'gd': ('GOV', 'Nợ Chính phủ', 'Government debt'), 'gg': ('GUAR', 'Nợ Chính phủ bảo lãnh', 'Government-guaranteed debt'),
          'ld': ('LOCAL', 'Nợ chính quyền địa phương', 'Local government debt'), 'ext': ('EXT', 'Nợ nước ngoài của quốc gia', 'External debt of the country')}
_PARTS = {'': ('', '', ''), 'ext': ('_FOREIGN', ', nước ngoài', ', foreign'), 'dom': ('_HOME', ', trong nước', ', domestic'),
          'dom-bond': ('_BONDS', ', trái phiếu trong nước', ', domestic bonds'), 'dom-fund': ('_FUNDS', ', vay quỹ nhà nước', ', from state funds'),
          'dom-treasury': ('_TREASURY', ', vay ngân quỹ nhà nước', ', from the treasury'),
          'gov': ('_GOV', ', của Chính phủ', ', government'), 'corp': ('_FIRMS', ', của doanh nghiệp', ', companies')}


def _debt(page: str, frequency: str, kinds: dict[str, str], flows: str = 'out draw pay prin int') -> str:
    lines = []
    for kind, parts in kinds.items():
        for flow in flows.split():
            flow = 'borrow' if kind == 'ld' and flow == 'draw' else flow
            for part in ['', *parts.split()]:
                name = '-'.join(filter(None, (page, kind, flow, part)))
                if name in ('vn-debt-gg-out', 'vn-debt-ext-out'):  # VN_GOV_DEBT_GUARANTEED_Y and VN_EXTERNAL_DEBT_VND_Y
                    continue
                code = f'VN_DEBT_{_DEBTS[kind][0]}_{_FLOWS[flow][0]}{_PARTS[part][0]}_{frequency}'
                lines.append(f'{code} {name} | {_DEBTS[kind][1]}: {_FLOWS[flow][1]}{_PARTS[part][1]} | {_DEBTS[kind][2]}: {_FLOWS[flow][2]}{_PARTS[part][2]} | BN')
    return '\n'.join(lines)


_add('debt-year', _debt('vn-debt', 'Y', {'gd': 'ext dom', 'gg': 'ext dom', 'ld': '', 'ext': 'gov corp'}))
_add('debt-quarter', _debt('vn-debtq', 'Q', {'gd': 'ext dom dom-bond dom-fund dom-treasury', 'gg': 'ext dom', 'ld': ''}))
_add('jobs', '''
VN_LABOUR_FORCE_Y vn-lf-a | Lực lượng lao động (ILO) | Labour force (ILO) | MP
VN_UNEMPLOYMENT_ILO_Y vn-unemp-a | Tỷ lệ thất nghiệp (ILO) | Unemployment rate (ILO) | PCT
''')
_add('fx', '''
FX_USDVND_AVG_M vn-usdvnd-m | Tỷ giá USD/VND bình quân tháng (World Bank) | USD/VND, monthly average (World Bank) | VND
FX_USDVND_FREE_GAP_D vn-usd-free-spread | USD tự do cao hơn Vietcombank | Free-market USD rate above Vietcombank | PCT
FX_USDVND_BAND_D vn-fx-band | Biên độ tỷ giá USD/VND (cộng trừ) | USD/VND trading band (plus or minus) | PCT
''' + '\n'.join(f'FX_{code}VND_VCB_SELL_D vn-{code.lower()}vnd-vcb | Tỷ giá {code} Vietcombank bán ra | {code} selling rate at Vietcombank | VND'
                for code in 'EUR JPY CNY GBP AUD SGD KRW THB'.split()))
_add('fx-world', '''
FX_USD_INDEX_FUTURES_D wd-dxy-fut | Chỉ số USD, hợp đồng tương lai (ICE) | US dollar index futures (ICE) | PT
FX_GBPUSD_D wd-fx-gbpusd | GBP/USD | GBP/USD | USD
FX_AUDUSD_D wd-fx-audusd | AUD/USD | AUD/USD | USD
FX_BTCUSD_D wd-btc | Bitcoin | Bitcoin | USD
FX_ETHUSD_D wd-eth | Ethereum | Ethereum | USD
''')
_add('fx-asia', 'FX_USDTWD_D wd-fx-usdtwd | USD/TWD | USD/TWD | TWD')
_add('fx-other', 'FX_USDRUB_D wd-fx-usdrub | USD/RUB | USD/RUB | RUB')

# Futures on Chinese exchanges end in _CN; the same goods elsewhere keep their own codes.
_add('energy-day', '''
WORLD_OIL_BRENT_SPOT_D cm-brent-spot | Dầu Brent giao ngay | Brent crude, spot | BBL
WORLD_OIL_WTI_SPOT_D cm-wti-spot | Dầu WTI giao ngay | WTI crude, spot | BBL
WORLD_OIL_CN_D cm-sc-ine | Dầu thô (Thượng Hải) | Crude oil (Shanghai) | CNYBBL
WORLD_FUEL_OIL_SG_D cm-fo | Dầu nhiên liệu Singapore | Fuel oil, Singapore | TONNE
WORLD_FUEL_OIL_CN_D cm-fu-shfe | Dầu nhiên liệu lưu huỳnh cao (Thượng Hải) | High-sulphur fuel oil (Shanghai) | CNYT
WORLD_FUEL_OIL_LOW_SULFUR_CN_D cm-lu-ine | Dầu nhiên liệu lưu huỳnh thấp (Thượng Hải) | Low-sulphur fuel oil (Shanghai) | CNYT
WORLD_HEATING_OIL_D cm-heating-oil | Dầu đốt lò (NYMEX) | Heating oil (NYMEX) | GALLON
WORLD_HEATING_OIL_SPOT_D cm-heating-spot | Dầu đốt lò giao ngay (New York) | Heating oil, spot (New York) | GALLON
WORLD_JET_FUEL_SPOT_D cm-jet-spot | Nhiên liệu bay giao ngay (vịnh Mexico) | Jet fuel, spot (US Gulf) | GALLON
WORLD_PETROL_D cm-rbob | Xăng RBOB (NYMEX) | RBOB petrol (NYMEX) | GALLON
WORLD_PETROL_SPOT_D cm-gasoline-spot | Xăng giao ngay (New York) | Petrol, spot (New York) | GALLON
WORLD_GAS_US_SPOT_D cm-gas-spot | Khí tự nhiên Henry Hub giao ngay | Henry Hub natural gas, spot | MMBTU
WORLD_GAS_EUROPE_D cm-ttf | Khí tự nhiên TTF Hà Lan | TTF natural gas, Netherlands | MWH
WORLD_LPG_CN_D cm-lpg-cn | Khí hóa lỏng LPG (Đại Liên) | LPG (Dalian) | CNYT
WORLD_PROPANE_SPOT_D cm-propane-spot | Propan giao ngay (Texas) | Propane, spot (Texas) | GALLON
WORLD_COKE_CN_D cm-coke | Than cốc (Đại Liên) | Coke (Dalian) | CNYT
WORLD_COKING_COAL_CN_D cm-coking-coal | Than mỡ luyện cốc (Đại Liên) | Coking coal (Dalian) | CNYT
WORLD_BITUMEN_CN_D cm-bitumen | Nhựa đường (Thượng Hải) | Bitumen (Shanghai) | CNYT
''')
_add('metals-day', '''
WORLD_GOLD_SPOT_D cm-gold-spot | Vàng giao ngay | Gold, spot | OZ
WORLD_GOLD_CN_D cm-au-shfe | Vàng (Thượng Hải) | Gold (Shanghai) | CNYG
WORLD_SILVER_SPOT_D cm-silver-spot | Bạc giao ngay | Silver, spot | OZ
WORLD_SILVER_CN_D cm-ag-shfe | Bạc (Thượng Hải) | Silver (Shanghai) | CNYKG
WORLD_PLATINUM_D cm-platinum | Bạch kim (NYMEX) | Platinum (NYMEX) | OZ
WORLD_PLATINUM_SPOT_D cm-platinum-spot | Bạch kim giao ngay | Platinum, spot | OZ
WORLD_PALLADIUM_D cm-palladium | Paladi (NYMEX) | Palladium (NYMEX) | OZ
WORLD_COPPER_LME_D cm-copper | Đồng (London, 3 tháng) | Copper (LME, 3 months) | TONNE
WORLD_COPPER_CN_D cm-cu-shfe | Đồng (Thượng Hải) | Copper (Shanghai) | CNYT
WORLD_ALUMINIUM_LME_D cm-alu-lme | Nhôm (London, 3 tháng) | Aluminium (LME, 3 months) | TONNE
WORLD_ALUMINIUM_SPOT_D cm-alu | Nhôm giao ngay | Aluminium, spot | TONNE
WORLD_ALUMINIUM_CN_D cm-al-shfe | Nhôm (Thượng Hải) | Aluminium (Shanghai) | CNYT
WORLD_ALUMINA_CN_D cm-alumina | Alumina (Thượng Hải) | Alumina (Shanghai) | CNYT
WORLD_NICKEL_LME_D cm-nickel | Niken (London, 3 tháng) | Nickel (LME, 3 months) | TONNE
WORLD_NICKEL_CN_D cm-ni-shfe | Niken (Thượng Hải) | Nickel (Shanghai) | CNYT
WORLD_ZINC_D cm-zinc | Kẽm | Zinc | TONNE
WORLD_ZINC_CN_D cm-zn-shfe | Kẽm (Thượng Hải) | Zinc (Shanghai) | CNYT
WORLD_LEAD_LME_D cm-lead | Chì (London, 3 tháng) | Lead (LME, 3 months) | TONNE
WORLD_LEAD_CN_D cm-pb-shfe | Chì (Thượng Hải) | Lead (Shanghai) | CNYT
WORLD_TIN_LME_D cm-tin | Thiếc (London, 3 tháng) | Tin (LME, 3 months) | TONNE
WORLD_TIN_CN_D cm-sn-shfe | Thiếc (Thượng Hải) | Tin (Shanghai) | CNYT
WORLD_SILICON_CN_D cm-si-gfex | Silic công nghiệp (Quảng Châu) | Industrial silicon (Guangzhou) | CNYT
WORLD_POLYSILICON_CN_D cm-polysilicon | Silic đa tinh thể (Quảng Châu) | Polysilicon (Guangzhou) | CNYT
WORLD_LITHIUM_CN_D cm-lc-gfex | Lithium carbonate (Quảng Châu) | Lithium carbonate (Guangzhou) | CNYT
WORLD_IRON_ORE_D cm-iron | Quặng sắt 62% | Iron ore 62% | TONNE
WORLD_IRON_ORE_CN_D cm-iron-dce | Quặng sắt (Đại Liên) | Iron ore (Dalian) | CNYT
WORLD_IRON_ORE_QINGDAO_D cm-iron-qd | Quặng sắt 62% giao ngay (Thanh Đảo) | Iron ore 62%, spot (Qingdao) | TONNE
WORLD_SILICOMANGANESE_CN_D cm-simn | Hợp kim silico mangan (Trịnh Châu) | Silicomanganese (Zhengzhou) | CNYT
WORLD_FERROSILICON_CN_D cm-fesi | Hợp kim fero silic (Trịnh Châu) | Ferrosilicon (Zhengzhou) | CNYT
WORLD_STEEL_HRC_CN_D cm-hrc-shfe | Thép cuộn cán nóng (Thượng Hải) | Hot-rolled coil steel (Shanghai) | CNYT
WORLD_STEEL_HRC_EXPORT_CN_D cm-hrc-export | Thép cuộn cán nóng xuất khẩu từ Thượng Hải | Hot-rolled coil steel exported from Shanghai | TONNE
WORLD_STEEL_REBAR_CN_D cm-rebar-shfe | Thép thanh vằn (Thượng Hải) | Steel rebar (Shanghai) | CNYT
WORLD_STEEL_WIRE_CN_D cm-wire-shfe | Thép dây cán nóng (Thượng Hải) | Steel wire rod (Shanghai) | CNYT
WORLD_STEEL_STAINLESS_CN_D cm-ss-shfe | Thép không gỉ (Thượng Hải) | Stainless steel (Shanghai) | CNYT
''')
_add('farm-day', '''
WORLD_RICE_THAI_5_D vn-rice-th5 | Gạo Thái Lan 5% tấm xuất khẩu (FOB) | Thai rice 5% broken, export price (FOB) | TONNE
WORLD_CORN_CN_D cm-corn-dce | Ngô (Đại Liên) | Corn (Dalian) | CNYT
WORLD_OATS_D cm-oats*100 | Yến mạch (CBOT) | Oats (CBOT) | CENTBU
WORLD_SOYBEANS_CN_D cm-soy-dce | Đậu tương số 1 (Đại Liên) | Soybeans no. 1 (Dalian) | CNYT
WORLD_SOYBEAN_MEAL_D cm-soymeal | Khô đậu tương (CBOT) | Soybean meal (CBOT) | SHORTTON
WORLD_SOYBEAN_MEAL_CN_D cm-soymeal-dce | Khô đậu tương (Đại Liên) | Soybean meal (Dalian) | CNYT
WORLD_SOYBEAN_OIL_D cm-soyoil*100 | Dầu đậu tương (CBOT) | Soybean oil (CBOT) | CENTLB
WORLD_SOYBEAN_OIL_CN_D cm-soyoil-dce | Dầu đậu tương (Đại Liên) | Soybean oil (Dalian) | CNYT
WORLD_PALM_OIL_D cm-palm-oil | Dầu cọ thô (Malaysia) | Crude palm oil (Malaysia) | MYRT
WORLD_PALM_OIL_CN_D cm-palm-dce | Dầu cọ (Đại Liên) | Palm oil (Dalian) | CNYT
WORLD_COCOA_D cm-cocoa | Ca cao | Cocoa | TONNE
WORLD_SUGAR_WHITE_CN_D cm-white-sugar | Đường trắng (Trịnh Châu) | White sugar (Zhengzhou) | CNYT
WORLD_ORANGE_JUICE_D cm-oj | Nước cam cô đặc (ICE) | Orange juice (ICE) | CENTLB
WORLD_HOG_US_D cm-hog-us | Lợn nạc (CME) | Lean hogs (CME) | CENTLB
WORLD_HOG_CN_D cm-hog-cn | Lợn hơi (Đại Liên) | Live hogs (Dalian) | CNYT
WORLD_CATTLE_D cm-cattle-us | Bò sống (CME) | Live cattle (CME) | CENTLB
WORLD_CATTLE_FEEDER_D cm-feeder-us | Bò trung chuyển (CME) | Feeder cattle (CME) | CENTLB
WORLD_EGGS_CN_D cm-eggs-cn | Trứng gà (Đại Liên) | Eggs (Dalian) | CNY500
WORLD_MILK_POWDER_WHOLE_D cm-wmp-gdt | Sữa bột nguyên kem (đấu giá GDT) | Whole milk powder (GDT auction) | TONNE
WORLD_MILK_POWDER_SKIM_D cm-smp-gdt | Sữa bột gầy (đấu giá GDT) | Skim milk powder (GDT auction) | TONNE
WORLD_MILK_POWDER_SKIM_US_D cm-nfdm-us | Sữa bột gầy (CME) | Skim milk powder (CME) | CENTLB
WORLD_COTTON_CN_D cm-cotton-cn | Bông (Trịnh Châu) | Cotton (Zhengzhou) | CNYT
WORLD_COTTON_YARN_CN_D cm-cotton-yarn | Sợi bông (Trịnh Châu) | Cotton yarn (Zhengzhou) | CNYT
WORLD_LUMBER_D cm-lumber | Gỗ xẻ (CME) | Lumber (CME) | BOARD
WORLD_PLYWOOD_M cm-plywood | Gỗ dán | Plywood | SHEET
WORLD_PULP_CN_D cm-pulp | Bột giấy (Thượng Hải) | Wood pulp (Shanghai) | CNYT
WORLD_PAPER_CN_D cm-offset-paper | Giấy in offset (Thượng Hải) | Offset paper (Shanghai) | CNYT
''')
_add('chemicals-day', '''
WORLD_RUBBER_CN_D cm-rubber | Cao su thiên nhiên Thượng Hải, quy ra USD | Natural rubber, Shanghai, in US dollars | TONNE
WORLD_RUBBER_TOKYO_D cm-rubber-tcm | Cao su Tokyo, quy ra USD | Rubber, Tokyo, in US dollars | USDKG
WORLD_RUBBER_TSR20_CN_D cm-tsr20 | Cao su TSR20 (Thượng Hải) | TSR20 rubber (Shanghai) | CNYT
WORLD_RUBBER_SYNTHETIC_CN_D cm-br-rubber | Cao su tổng hợp BR (Thượng Hải) | Butadiene rubber (Shanghai) | CNYT
WORLD_UREA_US_D cm-urea-us | Urê (vịnh Mexico) | Urea (US Gulf) | SHORTTON
WORLD_UREA_CN_D cm-urea-cn | Urê (Trịnh Châu) | Urea (Zhengzhou) | CNYT
WORLD_TSP_M cm-tsp-wb | Phân lân TSP | Triple superphosphate | TONNE
WORLD_LLDPE_CN_D cm-lldpe | Nhựa LLDPE (Đại Liên) | LLDPE plastic (Dalian) | CNYT
WORLD_PVC_CN_D cm-pvc | Nhựa PVC (Đại Liên) | PVC plastic (Dalian) | CNYT
WORLD_PP_CN_D cm-pp | Nhựa PP (Đại Liên) | PP plastic (Dalian) | CNYT
WORLD_PET_CN_D cm-pet | Hạt nhựa PET chai (Trịnh Châu) | Bottle-grade PET (Zhengzhou) | CNYT
WORLD_POLYESTER_CN_D cm-psf | Xơ polyester (Trịnh Châu) | Polyester staple fibre (Zhengzhou) | CNYT
WORLD_PTA_CN_D cm-pta | PTA, nguyên liệu polyester (Trịnh Châu) | PTA (Zhengzhou) | CNYT
WORLD_MEG_CN_D cm-meg | Ethylene glycol (Đại Liên) | Ethylene glycol (Dalian) | CNYT
WORLD_METHANOL_CN_D cm-methanol | Methanol (Trịnh Châu) | Methanol (Zhengzhou) | CNYT
WORLD_PARAXYLENE_CN_D cm-px | Paraxylen (Trịnh Châu) | Paraxylene (Zhengzhou) | CNYT
WORLD_BENZENE_CN_D cm-benzene | Benzen (Đại Liên) | Benzene (Dalian) | CNYT
WORLD_STYRENE_CN_D cm-styrene | Styren (Đại Liên) | Styrene (Dalian) | CNYT
WORLD_CAUSTIC_SODA_CN_D cm-caustic | Xút (Trịnh Châu) | Caustic soda (Zhengzhou) | CNYT
WORLD_SODA_ASH_CN_D cm-soda | Soda ash (Trịnh Châu) | Soda ash (Zhengzhou) | CNYT
WORLD_GLASS_CN_D cm-glass | Kính nổi (Trịnh Châu) | Float glass (Zhengzhou) | CNYT
''')
_add('freight', '''
WORLD_FREIGHT_DRY_D cm-bdi | Cước hàng rời Baltic (BDI) | Baltic Dry Index (BDI) | PT
WORLD_FREIGHT_CAPESIZE_D cm-bci | Cước tàu Capesize (BCI) | Capesize freight (BCI) | PT
WORLD_FREIGHT_PANAMAX_D cm-bpi | Cước tàu Panamax (BPI) | Panamax freight (BPI) | PT
WORLD_FREIGHT_SUPRAMAX_D cm-bsi | Cước tàu Supramax (BSI) | Supramax freight (BSI) | PT
WORLD_FREIGHT_CRUDE_D cm-bdti | Cước tàu dầu thô (BDTI) | Dirty tanker freight (BDTI) | PT
WORLD_FREIGHT_PRODUCTS_D cm-bcti | Cước tàu dầu sản phẩm (BCTI) | Clean tanker freight (BCTI) | PT
WORLD_FREIGHT_BOXES_EU_D cm-scfis-eu | Cước container Thượng Hải đi châu Âu (SCFIS) | Container freight, Shanghai to Europe (SCFIS) | PT
WORLD_COMMODITY_INDEX_D cm-gsci | Chỉ số hàng hóa S&P GSCI | S&P GSCI commodity index | PT
''')
_add('us-china', '''
US_LEADING_INDEX_M us-cli | Mỹ: chỉ số dẫn báo (OECD) | US: leading indicator (OECD) | PT
US_GDP_BEA_QOQ_Q us-gdp-q | Mỹ: GDP so với quý trước, quy năm (BEA) | US: GDP on the quarter before, annualised (BEA) | PCT
US_GDP_IMF_YOY_Y us-gdp-fc | Mỹ: tăng trưởng GDP theo IMF (năm cuối là dự báo) | US: GDP growth, IMF (last year is a forecast) | PCT
US_CPI_INDEX_M us-cpi-index | Mỹ: chỉ số giá tiêu dùng, 1982–84 = 100 | US: consumer price index, 1982–84 = 100 | IDX
US_PAYROLLS_M us-payroll | Mỹ: việc làm phi nông nghiệp | US: nonfarm payrolls | KP
US_FED_TARGET_HIGH_D us-fed-upper | Mỹ: lãi suất mục tiêu của Fed, mức trên | US: Fed target rate, upper end | RATE
US_FED_TARGET_LOW_D us-fed-lower | Mỹ: lãi suất mục tiêu của Fed, mức dưới | US: Fed target rate, lower end | RATE
US_BOND_3M_PAR_D us-ust3m | Mỹ: lợi suất trái phiếu chính phủ 3 tháng (Bộ Tài chính) | US: 3-month Treasury yield (Treasury) | RATE
US_BOND_1Y_D us-ust1y | Mỹ: lợi suất trái phiếu chính phủ 1 năm | US: 1-year Treasury yield | RATE
US_BOND_3Y_D us-ust3y | Mỹ: lợi suất trái phiếu chính phủ 3 năm | US: 3-year Treasury yield | RATE
US_BOND_20Y_D us-ust20y | Mỹ: lợi suất trái phiếu chính phủ 20 năm | US: 20-year Treasury yield | RATE
US_BOND_SPREAD_10Y_2Y_D us-10y2y | Mỹ: chênh lệch lợi suất 10 năm và 2 năm | US: 10-year less 2-year Treasury yield | PP
CN_LEADING_INDEX_M cn-cli | Trung Quốc: chỉ số dẫn báo (OECD) | China: leading indicator (OECD) | PT
CN_GDP_IMF_YOY_Y cn-gdp-fc | Trung Quốc: tăng trưởng GDP theo IMF (năm cuối là dự báo) | China: GDP growth, IMF (last year is a forecast) | PCT
CN_BOND_1Y_D wd-gb-cn-1y | Trung Quốc: lợi suất trái phiếu chính phủ 1 năm | China: 1-year government bond yield | RATE
CN_BOND_3Y_D wd-gb-cn-3y | Trung Quốc: lợi suất trái phiếu chính phủ 3 năm | China: 3-year government bond yield | RATE
CN_BOND_5Y_D wd-gb-cn-5y | Trung Quốc: lợi suất trái phiếu chính phủ 5 năm | China: 5-year government bond yield | RATE
CN_BOND_30Y_D wd-gb-cn-30y | Trung Quốc: lợi suất trái phiếu chính phủ 30 năm | China: 30-year government bond yield | RATE
''')
_add('europe-japan', '''
EU_SENTIMENT_M eu-esi | Khu vực euro: niềm tin kinh tế (ESI) | Euro area: economic sentiment (ESI) | PT
EU_GDP_IMF_YOY_Y eu-gdp-fc | Khu vực euro: tăng trưởng GDP theo IMF (năm cuối là dự báo) | Euro area: GDP growth, IMF (last year is a forecast) | PCT
EU_CPI_ENERGY_YOY_M eu-hicp-nrg | Khu vực euro: giá năng lượng so với cùng kỳ | Euro area: energy prices, year over year | PCT
EU_CPI_SERVICES_YOY_M eu-hicp-serv | Khu vực euro: giá dịch vụ so với cùng kỳ | Euro area: services prices, year over year | PCT
EU_DEPOSIT_RATE_D eu-dfr | Khu vực euro: lãi suất tiền gửi của ECB | Euro area: ECB deposit rate | RATE
EU_M3_YOY_M eu-m3 | Khu vực euro: cung tiền M3 so với cùng kỳ | Euro area: money supply M3, year over year | PCT
JP_BOND_1Y_D wd-gb-jp-1y | Nhật Bản: lợi suất trái phiếu chính phủ 1 năm | Japan: 1-year government bond yield | RATE
JP_BOND_3Y_D wd-gb-jp-3y | Nhật Bản: lợi suất trái phiếu chính phủ 3 năm | Japan: 3-year government bond yield | RATE
JP_BOND_5Y_D wd-gb-jp-5y | Nhật Bản: lợi suất trái phiếu chính phủ 5 năm | Japan: 5-year government bond yield | RATE
JP_BOND_20Y_D wd-gb-jp-20y | Nhật Bản: lợi suất trái phiếu chính phủ 20 năm | Japan: 20-year government bond yield | RATE
WORLD_GDP_IMF_YOY_Y wd-gdp-fc | Thế giới: tăng trưởng GDP theo IMF (năm cuối là dự báo) | World: GDP growth, IMF (last year is a forecast) | PCT
WORLD_CPI_IMF_YOY_Y wd-infl-fc | Thế giới: lạm phát theo IMF (năm cuối là dự báo) | World: inflation, IMF (last year is a forecast) | PCT
ASEAN_GDP_IMF_YOY_Y wd-asean-fc | ASEAN-5: tăng trưởng GDP theo IMF (năm cuối là dự báo) | ASEAN-5: GDP growth, IMF (last year is a forecast) | PCT
''')
_add('stocks', '''
FR_CAC40_D wd-idx-cac | CAC 40 (Pháp) | CAC 40 (France) | PT
IN_SENSEX_D wd-idx-sensex | BSE Sensex (Ấn Độ) | BSE Sensex (India) | PT
MY_KLCI_D wd-idx-klci | KLCI (Malaysia) | KLCI (Malaysia) | PT
SG_STI_D wd-idx-sti | Straits Times (Singapore) | Straits Times (Singapore) | PT
TH_SET_D wd-idx-set | SET (Thái Lan) | SET (Thailand) | PT
PH_PSEI_D wd-idx-psei | PSEi (Philippines) | PSEi (Philippines) | PT
''')

# Each page agreed with the series on the dates both had in January 2027.
BACKUPS: dict[str, list[str]] = {}
for _line in '''
VN_IIP_YOY_M vn-iip-yoy
VN_IIP_MOM_M vn-iip-mom
VN_RETAIL_YOY_M vn-retail-yoy
VN_GDP_YOY_Q vn-gdp-q
VN_GDP_YOY_Y vn-gdp-growth-a
VN_GDP_USD_Y vn-gdp-usd*1000
VN_GDP_CAPITA_Y vn-gdp-pc
VN_CAPITAL_PCT_GDP_Y vn-gcf-a
VN_CPI_YOY_M vn-cpi-yoy
VN_CPI_MOM_M vn-cpi-mom
VN_CPI_AVG_YOY_Y vn-infl-a
VN_TOURISTS_M vn-visitors*1e6
VN_EXPORT_M vn-export-wb*1000 vn-export*1000
VN_IMPORT_M vn-import-wb*1000 vn-import*1000
VN_EXPORT_HK_M vn-xkm-hong-kong
VN_FDI_NET_Y vn-fdi-a*1000
VN_BOP_CURRENT_PCT_GDP_Y vn-ca-a
VN_RESERVES_FX_M vn-res-fx
VN_RESERVES_MONTHS_Y vn-reserves-cover-a
VN_CREDIT_PRIVATE_PCT_GDP_Y vn-credit-gdp
VN_BANK_NPL_Y vn-npl-a
VN_LENDING_RATE_Y vn-lend-rate-a
VN_REAL_RATE_Y vn-real-rate-a
VN_INTERBANK_ON_D vn-ib-on
VN_INTERBANK_1W_D vn-ib-1w
VN_INTERBANK_2W_D vn-ib-2w
VN_INTERBANK_1M_D vn-ib-1m
VN_INTERBANK_3M_D vn-ib-3m
VN_INTERBANK_6M_D vn-ib-6m
VN_INTERBANK_9M_D vn-ib-9m
VN_EXTERNAL_DEBT_USD_Y vn-extdebt-a*1000
VN_UNEMPLOYMENT_Q vn-unemp-q
VN_EMPLOYED_Q vn-emp-q
VN_POPULATION_Y vn-pop-a
FX_USDVND_D vn-usdvnd-mkt
FX_USDVND_CENTRAL_D vn-usdvnd-central
FX_USDVND_VCB_SELL_D vn-usdvnd-vcb
FX_USD_INDEX_D wd-dxy
FX_EURUSD_D wd-fx-eurusd eu-eurusd
FX_USDJPY_D wd-fx-usdjpy
FX_USDCNY_D cn-usdcny
FX_USDTHB_D wd-fx-usdthb
FX_USDKRW_D wd-fx-usdkrw
FX_USDSGD_D wd-fx-usdsgd
FX_USDHKD_D wd-fx-usdhkd
FX_USDMYR_D wd-fx-usdmyr
FX_USDIDR_D wd-fx-usdidr
FX_USDPHP_D wd-fx-usdphp
FX_USDINR_D wd-fx-usdinr
WORLD_OIL_BRENT_D cm-brent
WORLD_OIL_WTI_D cm-wti
WORLD_GAS_US_D cm-gas
WORLD_GOLD_D cm-gold
WORLD_SILVER_D cm-silver
WORLD_COPPER_D cm-copper-comex
WORLD_STEEL_HRC_D cm-hrc-us
WORLD_RICE_ROUGH_D cm-rice-cbot
WORLD_WHEAT_D cm-wheat*100
WORLD_CORN_D cm-corn*100
WORLD_SOYBEANS_D cm-soy*100
WORLD_COFFEE_ARABICA_D cm-coffee*100
WORLD_SUGAR_D cm-sugar
WORLD_COTTON_D cm-cotton
WORLD_OIL_DUBAI_M cm-dubai-wb
WORLD_LNG_JAPAN_M cm-lng-jp
WORLD_COAL_AUSTRALIA_M cm-coal-nc
WORLD_COAL_SOUTH_AFRICA_M cm-coal-za
WORLD_COFFEE_ROBUSTA_M cm-robusta-wb
WORLD_BEEF_M cm-beef-wb
WORLD_CHICKEN_M cm-chicken-wb
WORLD_FISH_MEAL_M cm-fishmeal-wb
WORLD_LOGS_MALAYSIA_M cm-logs-my
WORLD_SAWNWOOD_MALAYSIA_M cm-sawn-my
WORLD_COTTON_M cm-cotton-a-wb
WORLD_RUBBER_RSS3_M cm-rss3-wb
WORLD_UREA_M cm-urea-wb
WORLD_DAP_M cm-dap-wb
WORLD_PHOSPHATE_M cm-phosrock-wb
WORLD_POTASH_M cm-kcl-wb
US_CPI_YOY_M us-cpi-yoy us-cpi-oecd
US_CPI_CORE_YOY_M us-core-cpi-yoy
US_UNEMPLOYMENT_M us-unemp
US_PAYROLLS_CHANGE_M us-payroll-chg
US_BOND_10Y_D us-ust10y
US_M2_M us-m2*1000
US_SP500_D us-spx
US_NASDAQ_D wd-idx-ixic
US_DOW_D wd-idx-dji
US_VIX_D us-vix
JP_NIKKEI225_D wd-idx-n225
KR_KOSPI_D wd-idx-kospi
CN_IIP_YOY_M cn-iip-yoy
CN_RETAIL_YOY_M cn-retail-yoy
CN_GDP_YOY_Q cn-gdp-q
CN_CPI_YOY_M cn-cpi-yoy cn-cpi-oecd
CN_LPR_M cn-lpr
CN_SHANGHAI_D cn-shcomp
EU_GDP_YOY_Q eu-gdp-q
EU_CPI_YOY_M eu-hicp
EU_UNEMPLOYMENT_M eu-unemp
'''.strip().splitlines():
    _code, *_pages = _line.split()
    BACKUPS[_code] = [_source(page) for page in _pages]

# Terms of an auction that may not come back for months: a gap is not a fault.
EVENTS = re.compile(r'VN_OMO_(REPO|BILLS)_(\d+D_|UNSPLIT_)?(SOLD|RATE|DUE)_D|VN_BOND_AUCTION_RATE_\w+_D')
# Terms not sold since 2023, a budget line that ended that year, and the sixth electricity tier, gone since November 2026.
ENDED = ('VN_ELEC_PRICE_HOME_6_D', 'VN_BUDGET_SPENDING_WAGE_REFORM_Q', *(f'VN_OMO_BILLS_{term}_{what}_D' for term in ('56D', '91D') for what in ('SOLD', 'RATE', 'DUE')),
         'VN_OMO_BILLS_140D_SOLD_D', 'VN_OMO_BILLS_140D_DUE_D')
# Monthly, quarterly and yearly figures, and second sources: every few days is enough.
_slow = [line.split()[1] for lines in LINES.values() for line in lines
         if not line.split()[0].endswith('_D') or EVENTS.fullmatch(line.split()[0])]
SLOW = frozenset(source[2:].partition('*')[0] for source in (*_slow, *(source for sources in BACKUPS.values() for source in sources)))
