"""The standard macro series: one code of our own per indicator, whatever source it comes from.

Each line of a group reads ``CODE frequency source[+source...] [| Vietnamese | English | unit]``.
The first source is the main one. The others only fill dates it lacks, and only when both agree
where they overlap (see scripts/fetch/macro_standard.py). ``*1000`` converts a source to the unit
of the series. Names and units come from the main source in macro_names unless the line gives them.

Codes start with the country (VN, US, CN, ...) except exchange rates (USDVND) and world
commodities (GOLD). ``_YOY`` is against the same period last year, ``_YTD`` from the start of the
year, and ``_M``/``_Y`` a monthly or yearly version of a series that also exists more often.
Frequencies: D daily or irregular, M monthly, Q quarterly, Y yearly; all but D are dated at the
end of the period.
"""
from __future__ import annotations

import re
from typing import NamedTuple

from backend.services.macro_detail import LINES
from backend.services.macro_names import CROSS_CURRENCIES, ECB_CURRENCIES, MACRO_SERIES

PREFIXES = {'E': 'ECONOMICS:', 'F': 'FIREANT:', 'V': 'ARISTOCK:VN-', 'R': 'ARISTOCK:', 'A': 'ALGO:VN_', 'W': 'WB:', 'P': 'PINK:',
            'C': 'CROSS:', 'B': 'ECB:', 'S': 'SSI:', 'N': 'NSO:', 'K': 'CALC:', 'Y': ''}
PROVIDERS = {'ECONOMICS': 'TradingView', 'TVC': 'TradingView', 'FX_IDC': 'TradingView', 'FIREANT': 'FireAnt', 'ARISTOCK': 'AriStock',
             'ALGO': 'Algolab', 'WB': 'World Bank', 'PINK': 'World Bank', 'ECB': 'ECB', 'SSI': 'SSI Research',
             'NSO': 'Cục Thống kê (NSO)', 'CALC': 'Tính từ số liệu gốc'}
UNITS = {
    'BN': ('tỷ VND', 'VND billion'), 'MU': ('triệu USD', 'USD million'), 'USD': ('USD', 'USD'), 'VND': ('VND', 'VND'),
    'PCT': ('%', '%'), 'RATE': ('%/năm', '% a year'), 'MP': ('triệu người', 'million people'), 'KP': ('nghìn người', 'thousand people'),
    'PKM': ('triệu lượt khách.km', 'million passenger-km'), 'TKM': ('triệu tấn.km', 'million tonne-km'),
    'PROJECTS': ('dự án', 'projects'), 'GDP': ('% GDP', '% of GDP'), 'PT': ('điểm', 'points'),
    'GWH': ('GWh', 'GWh'), 'BPD': ('nghìn thùng/ngày', 'thousand bbl/day'),
}
FREQUENCIES = {'D': ('', ''), 'M': ('tháng', 'monthly'), 'Q': ('quý', 'quarterly'), 'Y': ('năm', 'yearly')}


def _against_dollar(*codes: str) -> str:
    return ''.join(f'USD{code} D B:USD{code}\n' for code in codes)


# A group must fit in one download: at most 50 codes and, with all their history, 100,000 rows.
GROUPS = {
    'growth': '''
VN_GDP_GROWTH Y W:NY_GDP_MKTP_KD_ZG+F:GDP_GROWTH_FULL_YEAR+V:GDP-YTD | Tăng trưởng GDP cả năm | Full-year GDP growth | PCT
VN_GDP_YOY Q E:VNGDPYY
VN_GDP_YTD Q V:GDP-YTD+S:VN_GDP_YTD
VN_GDP_USD Y W:NY_GDP_MKTP_CD*1e-6 | GDP theo USD | GDP in US dollars | MU
VN_GDP_VND Y W:NY_GDP_MKTP_CN*1e-9 | GDP theo VND | GDP in dong | BN
VN_GDP_CAPITA Y W:NY_GDP_PCAP_CD | GDP bình quân đầu người | GDP per capita | USD
VN_GDP_CAPITA_PPP Y W:NY_GDP_PCAP_PP_CD | GDP bình quân đầu người theo sức mua (PPP) | GDP per capita, PPP | USD
VN_GDP_CAPITA_2015 Y E:VNGDPPC | GDP bình quân đầu người, giá cố định 2015 | GDP per capita, constant 2015 prices | USD
VN_GDP_CAPITA_GROWTH Y W:NY_GDP_PCAP_KD_ZG
VN_GDP_DEFLATOR Y W:NY_GDP_DEFL_KD_ZG
VN_GNI_VND Y E:VNGNP*1e-9 | Tổng thu nhập quốc dân (GNI) | Gross national income (GNI) | BN
VN_GNI_CAPITA Y W:NY_GNP_PCAP_CD
VN_AGRI_GDP Y W:NV_AGR_TOTL_ZS
VN_INDUSTRY_GDP Y W:NV_IND_TOTL_ZS
VN_MANUF_GDP Y W:NV_IND_MANF_ZS
VN_SERVICES_GDP Y W:NV_SRV_TOTL_ZS
VN_CONSUMPTION_VND Y W:NE_CON_PRVT_CN*1e-9+F:CONSUMER_SPENDING | Tiêu dùng hộ gia đình | Household consumption | BN
VN_CONSUMPTION_GDP Y W:NE_CON_PRVT_ZS | Tiêu dùng hộ gia đình so với GDP | Household consumption to GDP
VN_GOV_CONSUMPTION_GDP Y W:NE_CON_GOVT_ZS | Tiêu dùng chính phủ so với GDP | Government consumption to GDP
VN_CAPITAL_GDP Y W:NE_GDI_TOTL_ZS | Tích lũy tài sản so với GDP | Gross capital formation to GDP
VN_SAVINGS_GDP Y W:NY_GNS_ICTR_ZS | Tiết kiệm quốc gia so với GDP | Gross savings to GDP
VN_RND_GDP Y W:GB_XPD_RSDV_GD_ZS | Chi nghiên cứu và phát triển so với GDP | R&D spending to GDP
VN_FIXED_INVEST Y E:VNGFCF*1e-9 | Đầu tư tài sản cố định | Fixed asset investment | BN
VN_INVENTORY_CHANGE Y F:INVENTORY_CHANGE
VN_PRODUCTIVITY Y W:SL_GDP_PCAP_EM_KD
''',
    'activity': '''
VN_PMI M V:PMI+F:PMI
VN_IIP_YOY M E:VNIPYY+A:IIP_IIP_YOY
VN_IIP_MOM M A:IIP_IIP_MOM
VN_IIP_YTD M V:IIP-YTD+S:VN_IIP_YTD
VN_MANUF_YOY M N:VN_IIP_MANUF_YOY+S:VN_IIP_MANUF_YOY+F:MANUFACTURING_YOY | Công nghiệp chế biến, chế tạo so với cùng kỳ | Manufacturing output, year over year | PCT
VN_MINING_YOY M N:VN_IIP_MINING_YOY+S:VN_IIP_MINING_YOY+F:MINING_YOY | Khai khoáng so với cùng kỳ | Mining output, year over year | PCT
VN_STEEL_YOY M V:STEEL-YOY
VN_CEMENT_YOY M V:CEMENT-YOY
VN_ELEC_YOY M V:ELEC-YOY
VN_ELEC_OUTPUT M N:VN_ELEC_OUTPUT+F:ELECTRICITY | Sản lượng điện | Electricity production | GWH
VN_ELEC_CAPITA Y W:EG_USE_ELEC_KH_PC
VN_ELEC_RENEWABLE Y W:EG_ELC_RNEW_ZS
VN_OIL_OUTPUT M N:VN_OIL_OUTPUT+F:CRUDE_OIL_OUTPUT | Sản lượng dầu thô | Crude oil production | BPD
VN_CAR_SALES M F:CAR_REGISTRATIONS
VN_RETAIL M V:RETAIL*1000 |||BN
VN_RETAIL_YOY M E:VNRSYY
VN_RETAIL_GOODS M V:RETAIL-GOODS*1000 |||BN
VN_RETAIL_HOTEL_FOOD M V:RETAIL-ACCOM*1000 |||BN
VN_RETAIL_TRAVEL M V:RETAIL-TRAVEL*1000 |||BN
VN_TOURISTS M E:VNTA
VN_INVEST_YTD Q V:INV-TOTAL-YTD*1000+S:VN_INVEST_YTD*1000 |||BN
VN_INVEST_YOY Q V:INV-TOTAL-YOY
VN_STATE_INVEST_YTD M N:VN_STATE_INVEST_YTD+V:INV-STATE-YTD*1000 | Vốn đầu tư từ ngân sách từ đầu năm | State budget investment, year to date | BN
VN_FIRMS_NEW M V:DN-MOI
VN_FIRMS_BACK M V:DN-QUAYLAI
VN_FIRMS_LEFT M V:DN-RUTLUI
VN_FIRMS_DISSOLVED M V:DN-GIAITHE
''',
    'prices': '''
VN_CPI_YOY M E:VNIRYY+S:VN_CPI_YOY+A:CPI_YOY_HEADLINE_CPI_YOY | CPI so với cùng kỳ (lạm phát) | CPI, year over year (inflation)
VN_CPI_MOM M A:CPI_MOM_HEADLINE_CPI
VN_CPI_YTD M V:CPI-YTD+K:VN_CPI_YTD
VN_CPI_AVG M V:CPI-AVG
VN_CPI_Y Y W:FP_CPI_TOTL_ZG+V:CPI-AVG
VN_CPI_CORE_YOY M E:VNCIR | Lạm phát cơ bản so với cùng kỳ | Core inflation, year over year
VN_CPI_CORE_AVG M V:CORE-AVG
VN_CPI_FOOD_YOY M E:VNFI | CPI thực phẩm so với cùng kỳ | Food inflation, year over year
VN_CPI_INDEX M E:VNCPI
VN_CPI_TRANSPORT M F:CPI_TRANSPORT
VN_PPI Q E:VNPPI
VN_PETROL_RON95 D V:RON95
VN_PETROL_E5 D V:E5RON92
VN_DIESEL D V:DO005
VN_PETROL_USD M E:VNGASP
VN_ELEC_PRICE D V:ELEC-PRICE
VN_GOLD_SJC_SELL D V:GOLD-SJC
VN_GOLD_SJC_BUY D V:GOLD-SJC-BUY
VN_GOLD_RING_SELL D V:GOLD-RING
VN_GOLD_RING_BUY D V:GOLD-RING-BUY
VN_GOLD_PREMIUM D V:GOLD-PREMIUM
VN_PADDY D V:PADDY
VN_RICE_EXPORT D V:RICE-VN5
VN_COFFEE D V:COFFEE-DL
VN_PEPPER D V:PEPPER
VN_HOG D V:HOG-ALL
VN_STEEL_REBAR D V:STEEL-HPG-D10
VN_SHRIMP D V:SHRIMP-WHITE
VN_PANGASIUS D V:PANGASIUS
''',
    'rates': '''
VN_REFI_RATE M E:VNINTR+A:KEY_RATES_LAI_SUAT_TAI_CAP_VON+V:REFI-RATE | Lãi suất tái cấp vốn (lãi suất chính sách) | Refinancing rate (policy rate)
VN_REDISCOUNT_RATE M A:KEY_RATES_LAI_SUAT_TAI_CHIET_KHAU+V:REDISCOUNT-RATE | Lãi suất tái chiết khấu | Rediscount rate
VN_RESERVE_RATIO D V:RRR-VND-LT12
VN_INTERBANK_ON D A:VNIBOR_VND_VNIBOR_VND_ON | Lãi suất liên ngân hàng qua đêm | Interbank rate, overnight
VN_INTERBANK_1W D A:VNIBOR_VND_VNIBOR_VND_1_WEEK | Lãi suất liên ngân hàng 1 tuần | Interbank rate, 1 week
VN_INTERBANK_2W D F:INTERBANK_2W
VN_INTERBANK_1M D A:VNIBOR_VND_VNIBOR_VND_1_MONTH | Lãi suất liên ngân hàng 1 tháng | Interbank rate, 1 month
VN_INTERBANK_3M D E:VNINBR+A:VNIBOR_VND_VNIBOR_VND_3_MONTH | Lãi suất liên ngân hàng 3 tháng | Interbank rate, 3 months
VN_INTERBANK_6M D F:INTERBANK_6M
VN_INTERBANK_9M D F:INTERBANK_9M
VN_BOND_3M D V:GB-3M
VN_BOND_1Y D V:GB-1Y
VN_BOND_2Y D V:GB-2Y
VN_BOND_3Y D V:GB-3Y
VN_BOND_5Y D Y:TVC:VN05Y
VN_BOND_7Y D V:GB-7Y
VN_BOND_10Y D Y:TVC:VN10Y
VN_BOND_15Y D V:GB-15Y
VN_BOND_20Y D V:GB-20Y
VN_DEPOSIT_1M D V:DEP1-BIG4
VN_DEPOSIT_3M D V:DEP3-BIG4
VN_DEPOSIT_6M D V:DEP6-BIG4
VN_DEPOSIT_12M D V:DEP12-BIG4
VN_DEPOSIT_12M_ACB D A:DEPOSIT_ACB_12M
VN_DEPOSIT_12M_AGRIBANK D A:DEPOSIT_AGRIBANK_12M
VN_DEPOSIT_12M_BID D A:DEPOSIT_BID_12M
VN_DEPOSIT_12M_CTG D A:DEPOSIT_CTG_12M
VN_DEPOSIT_12M_MBB D A:DEPOSIT_MBB_12M
VN_DEPOSIT_12M_VCB D A:DEPOSIT_VCB_12M
VN_DEPOSIT_Y Y E:VNDIR | Lãi suất tiền gửi bình quân năm | Deposit rate, annual average
VN_LENDING_Y Y W:FR_INR_LEND
VN_REAL_RATE_Y Y W:FR_INR_RINR
''',
    'money': '''
VN_M2 M V:M2*1000 | Cung tiền M2 | Money supply M2 | BN
VN_M2_Y Y E:VNM2*1e-9+F:M2+V:M2*1000 | Cung tiền M2, cuối năm | Money supply M2, year end | BN
VN_M2_YTD M V:M2-YTD
VN_M2_GDP Y W:FM_LBL_BMNY_GD_ZS
VN_M1_Y Y E:VNM1*1e-9 | Cung tiền M1, cuối năm | Money supply M1, year end | BN
VN_M0_Y Y E:VNM0*1e-9 | Cung tiền M0, cuối năm | Money supply M0, year end | BN
VN_CREDIT M V:CREDIT-M*1000 |||BN
VN_CREDIT_YTD Q V:CREDIT-YTD | Tăng trưởng tín dụng từ đầu năm tại ngày chốt báo cáo quý | Credit growth, year to date at the quarterly reporting cutoff
VN_CREDIT_CALC_YTD M V:CREDIT-M-YTD+S:VN_CREDIT_GROWTH_YTD | Tăng trưởng tín dụng từ đầu năm đến cuối tháng | Credit growth, year to date at month end
VN_CREDIT_PRIVATE_GDP Y W:FS_AST_PRVT_GD_ZS | Tín dụng khu vực tư nhân so với GDP | Credit to the private sector to GDP
VN_DEPOSIT_GROWTH_YTD M K:VN_DEPOSIT_GROWTH_YTD+S:VN_DEPOSIT_GROWTH_YTD | Tăng trưởng huy động từ đầu năm, từng tháng | Deposit growth, year to date, by month | PCT
VN_DEPOSITS M V:DEPOSITS*1000 |||BN
VN_DEPOSITS_HOUSEHOLD M V:DEP-DANCU*1000 |||BN
VN_DEPOSITS_BUSINESS M V:DEP-TCKT*1000 |||BN
VN_BANK_NPL Y W:FB_AST_NPER_ZS
VN_BANK_CAPITAL Y W:FB_BNK_CAPA_ZS
VN_FX_RESERVES M E:VNFER*1e-6 | Dự trữ ngoại hối, không tính vàng | Foreign exchange reserves, without gold | MU
VN_RESERVES M V:RES-TOTAL
VN_RESERVES_GOLD M V:RES-GOLD
VN_RESERVES_MONTHS M V:RESERVES-COVER
VN_RESERVES_MONTHS_Y Y W:FI_RES_TOTL_MO
VN_OMO_NET D V:OMO-NET
VN_OMO_LENDING D V:OMO-REPO-OUT
VN_OMO_BILLS D V:OMO-BILL-OUT
VN_OMO_BALANCE D V:OMO-LIQ-OUT
VN_OMO_RATE D V:OMO-REPO-RATE
VN_INTERBANK_VOL_ON D F:INTERBANK_VOLUME_ON
VN_INTERBANK_VOL_1W D F:INTERBANK_VOLUME_1W
VN_INTERBANK_VOL_2W D F:INTERBANK_VOLUME_2W
VN_INTERBANK_VOL_1M D F:INTERBANK_VOLUME_1M
VN_INTERBANK_VOL_3M D F:INTERBANK_VOLUME_3M
VN_INTERBANK_VOL_6M D F:INTERBANK_VOLUME_6M
VN_INTERBANK_VOL_9M D F:INTERBANK_VOLUME_9M
VN_CORP_BOND_ISSUED M A:GRP_CORP_BOND_ISSUANCE
VN_CORP_BOND_MATURING M A:GRP_CORP_BOND_MATURITY
VN_BROKER_ACCOUNTS M V:ACCOUNTS-TOTAL
VN_BROKER_ACCOUNTS_NEW M V:ACCOUNTS-NEW
VN_MARGIN_LOANS Q V:MARGIN-LOANS*1000 |||BN
VN_FOREIGN_NET_BUY M V:FOREIGN-NET-M*1000 |||BN
VN_HOSE_CAP D V:HOSE-MCAP*1000 |||BN
VN_STOCK_CAP_Y Y W:CM_MKT_LCAP_CD*1e-6 |||MU
VN_STOCK_CAP_GDP Y W:CM_MKT_LCAP_GD_ZS
''',
    'fx': '''
USDVND D Y:FX_IDC:USDVND | Tỷ giá USD/VND | USD/VND exchange rate
USDVND_CENTRAL D A:FX_RATE_TY_GIA_SBV_TRUNG_TAM
USDVND_INTERBANK D A:FX_RATE_TY_GIA_LIEN_NGAN_HANG
USDVND_VCB_SELL D A:FX_RATE_GIA_BAN_NHTM_VCB
USDVND_FREE_SELL D A:FX_RATE_TY_GIA_TU_DO+V:USDVND-FREE | Tỷ giá USD tự do, bán ra | Free-market USD rate, selling
USDVND_BANK_BUY D S:USDVND_BANK_BUY+V:USDVND-VCB-BUY | Tỷ giá USD ngân hàng thương mại mua vào | Commercial bank USD rate, buying | VND
USDVND_CEILING D S:USDVND_CEILING+K:USDVND_CEILING | Tỷ giá USD trần | USD rate, upper limit | VND
USDVND_FREE_BUY D V:USDVND-FREE-BUY+S:USDVND_FREE_BUY
USDVND_Y Y W:PA_NUS_FCRF
USDVND_PPP Y W:PA_NUS_PPP
''',
    'fx-cross': ''.join(f'{code}VND D C:{code}VND\n' for code in CROSS_CURRENCIES),
    'fx-world': '''
USD_INDEX D Y:DX-Y.NYB
USD_NEER D R:WD-USD-NEER
EURUSD D Y:EURUSD=X
''' + _against_dollar('GBP', 'CHF', 'CAD', 'AUD', 'NZD', 'SEK', 'NOK', 'DKK'),
    'fx-asia': '''
USDJPY D Y:USDJPY=X
USDCNY D Y:USDCNY=X
USDTHB D Y:USDTHB=X
USDKRW D Y:USDKRW=X
USDSGD D Y:USDSGD=X
''' + _against_dollar('HKD', 'MYR', 'IDR', 'PHP', 'INR'),
    'fx-other': _against_dollar('BRL', 'MXN', 'ZAR', 'TRY', 'PLN', 'CZK', 'HUF', 'ILS'),
    'trade': '''
VN_EXPORTS M V:XNK-X-TOTAL+E:VNEXP*1e-6 | Xuất khẩu | Exports
VN_IMPORTS M V:XNK-M-TOTAL+E:VNIMP*1e-6 | Nhập khẩu | Imports
VN_TRADE_BALANCE M V:XNK-B-TOTAL+E:VNBOT*1e-6 | Cán cân thương mại | Trade balance
VN_EXPORTS_FDI M V:XNK-X-FDI+S:VN_EXPORTS_FDI
VN_EXPORTS_DOMESTIC M V:XNK-X-DOM+S:VN_EXPORTS_DOMESTIC
VN_IMPORTS_FDI M V:XNK-M-FDI+S:VN_IMPORTS_FDI
VN_IMPORTS_DOMESTIC M V:XNK-M-DOM+S:VN_IMPORTS_DOMESTIC
VN_EXPORTS_GDP Y W:NE_EXP_GNFS_ZS | Xuất khẩu hàng hóa và dịch vụ so với GDP | Exports of goods and services to GDP
VN_IMPORTS_GDP Y W:NE_IMP_GNFS_ZS | Nhập khẩu hàng hóa và dịch vụ so với GDP | Imports of goods and services to GDP
VN_TRADE_GDP Y W:NE_TRD_GNFS_ZS | Độ mở thương mại so với GDP | Trade openness to GDP
VN_HITECH_EXPORTS Y W:TX_VAL_TECH_CD*1e-6 |||MU
VN_HITECH_SHARE Y W:TX_VAL_TECH_MF_ZS
VN_TERMS_OF_TRADE Y E:VNTOT | Tỷ số giá xuất khẩu trên giá nhập khẩu | Terms of trade (export to import prices)
VN_FDI_YTD M E:VNFDI*1e-6+V:FDI-REAL-YTD*1000 | FDI thực hiện từ đầu năm | FDI disbursed, year to date | MU
VN_FDI_REG_YTD M V:FDI-REG-YTD*1000 |||MU
VN_FDI M V:FDI-M-REAL+S:VN_FDI
VN_FDI_REG M V:FDI-M-REG
VN_FDI_NET_Y Y W:BX_KLT_DINV_CD_WD*1e-6 |||MU
VN_FDI_GDP Y W:BX_KLT_DINV_WD_GD_ZS
VN_BOP_CURRENT Q V:BOP-CA | Cán cân vãng lai (BOP) | Current account (BOP)
VN_BOP_CURRENT_GDP Y E:VNCAG
VN_BOP_GOODS Q V:BOP-GOODS
VN_BOP_SERVICES Q V:BOP-SERV
VN_BOP_FINANCIAL Q V:BOP-FA
VN_BOP_DIRECT Q V:BOP-DI
VN_BOP_PORTFOLIO Q V:BOP-PI
VN_BOP_ERRORS Q V:BOP-EO
VN_BOP_OVERALL Q V:BOP-OVERALL
''',
    'fiscal': '''
VN_BUDGET_REVENUE Q V:BUD-REV-TOTAL+S:VN_BUDGET_REVENUE
VN_BUDGET_TAX Q V:BUD-REV-TAX+S:VN_BUDGET_TAX
VN_BUDGET_SPENDING Q V:BUD-EXP-TOTAL+S:VN_BUDGET_SPENDING
VN_BUDGET_CURRENT Q V:BUD-EXP-CURRENT+S:VN_BUDGET_CURRENT
VN_BUDGET_INVEST Q V:BUD-EXP-INVEST+S:VN_BUDGET_INVEST
VN_BUDGET_INTEREST Q V:BUD-EXP-INTEREST+S:VN_BUDGET_INTEREST
VN_GOV_CONSUMPTION Y E:VNGSP*1e-9 | Chi tiêu dùng của chính phủ | Government consumption spending | BN
VN_GOV_DEBT_GDP Y E:VNGDG
VN_GUARANTEED_DEBT Y V:DEBT-GG-OUT
VN_EXTERNAL_DEBT_VND Y V:DEBT-EXT-OUT
VN_EXTERNAL_DEBT Y E:VNED*1e-6 |||MU
VN_EXTERNAL_DEBT_GNI Y W:DT_DOD_DECT_GN_ZS
VN_EXTERNAL_DEBT_SHORT Y W:DT_DOD_DSTC_CD*1e-6 |||MU
VN_DEBT_SERVICE Y W:DT_TDS_DECT_EX_ZS
VN_TAX_CORPORATE Y F:CORPORATE_TAX
VN_TAX_INCOME Y F:INCOME_TAX
VN_TAX_VAT Y F:VAT
VN_SOCIAL_INSURANCE Y F:SOCIAL_INSURANCE
VN_SOCIAL_INSURANCE_FIRM Y F:SOCIAL_INSURANCE_COMPANY
VN_SOCIAL_INSURANCE_WORKER Y F:SOCIAL_INSURANCE_EMPLOYEE
''',
    'jobs': '''
VN_POPULATION Y E:VNPOP*1e-6 |||MP
VN_POP_GROWTH Y W:SP_POP_GROW
VN_POP_URBAN Y W:SP_URB_TOTL_IN_ZS
VN_POP_15_64 Y W:SP_POP_1564_TO_ZS
VN_POP_65 Y W:SP_POP_65UP_TO_ZS
VN_BIRTHS_PER_WOMAN Y W:SP_DYN_TFRT_IN
VN_LIFE_EXPECTANCY Y W:SP_DYN_LE00_IN
VN_LABOUR_FORCE Q V:LF-Q
VN_LABOUR_PARTICIPATION Q F:LABOUR_PARTICIPATION
VN_EMPLOYED Q F:EMPLOYED
VN_UNEMPLOYED Q N:VN_UNEMPLOYED+F:UNEMPLOYED | Số người thất nghiệp | Unemployed people | MP
VN_UNEMPLOYMENT Q E:VNUR
VN_UNEMPLOYMENT_YOUTH Q F:YOUTH_UNEMPLOYMENT
VN_UNDEREMPLOYMENT Q V:UNDEREMP-Q
VN_WAGE Q E:VNWAG+V:INCOME-Q*1e6 | Thu nhập bình quân tháng của lao động | Average monthly income of workers
VN_MIN_WAGE Y E:VNMW
VN_JOBS_AGRI Y W:SL_AGR_EMPL_ZS
VN_JOBS_INDUSTRY Y W:SL_IND_EMPL_ZS
VN_JOBS_SERVICES Y W:SL_SRV_EMPL_ZS
VN_GINI Y W:SI_POV_GINI
VN_POVERTY Y W:SI_POV_NAHC
VN_INTERNET_USERS Y W:IT_NET_USER_ZS
VN_CORRUPTION Y F:CORRUPTION_INDEX
''',
    'commodities': '''
GOLD D Y:GC=F
SILVER D Y:SI=F
OIL_BRENT D Y:BZ=F
OIL_WTI D Y:CL=F
NATURAL_GAS D Y:NG=F
COPPER D Y:HG=F
ALUMINIUM D Y:ALI=F
STEEL_HRC D Y:HRC=F
''',
    'farm': '''
RICE_ROUGH D Y:ZR=F
CORN D Y:ZC=F
SOYBEANS D Y:ZS=F
WHEAT D Y:ZW=F
COFFEE_ARABICA D Y:KC=F
SUGAR D Y:SB=F
COTTON D Y:CT=F
''',
    'commodities-month': ''.join(
        f'{code}_M M P:{source or code}\n' for code, _, source in (item.partition('=') for item in '''
OIL_AVG=CRUDE_AVG OIL_BRENT=CRUDE_BRENT OIL_DUBAI=CRUDE_DUBAI OIL_WTI=CRUDE_WTI COAL_AUSTRALIA COAL_SOUTH_AFRICA GAS_US GAS_EUROPE
LNG_JAPAN COCOA COFFEE_ARABICA COFFEE_ROBUSTA TEA COCONUT_OIL FISH_MEAL PALM_OIL SOYBEANS SOYBEAN_OIL SOYBEAN_MEAL CORN=MAIZE
RICE_VIETNAM=RICE_VIETNAM_5 RICE_THAI_5 RICE_THAI_25 WHEAT=WHEAT_US BEEF CHICKEN SUGAR LOGS_MALAYSIA SAWNWOOD_MALAYSIA COTTON
RUBBER_TSR20 RUBBER_RSS3 DAP UREA POTASH PHOSPHATE ALUMINIUM IRON_ORE COPPER LEAD TIN NICKEL ZINC GOLD SILVER PLATINUM'''.split())
    ),
    'us-china': '''
US_FED_RATE M E:USINTR
US_FED_EFFECTIVE D R:US-EFFR
US_BOND_3M D Y:^IRX
US_BOND_2Y D R:US-UST2Y
US_BOND_5Y D R:US-UST5Y
US_BOND_10Y D Y:^TNX
US_CPI_YOY M E:USIRYY
US_CPI_CORE_YOY M E:USCIR
US_PPI_YOY M E:USPPIYY
US_GDP_YOY Q E:USGDPYY
US_GDP_QOQ Q E:USGDPQQ
US_UNEMPLOYMENT M E:USUR
US_PAYROLLS M E:USNFP*0.001 |||KP
US_JOBLESS_CLAIMS M E:USIJC*0.001 |||KP
US_RETAIL_YOY M E:USRSYY
US_IIP_YOY M E:USIPYY
US_PMI_ISM M E:USBCOI
US_CONSUMER_SENTIMENT M E:USCCI
US_M2 M E:USM2*1e-6 |||MU
CN_GDP_YOY Q E:CNGDPYY
CN_CPI_YOY M E:CNIRYY
CN_PPI_YOY M R:CN-PPI-YOY
CN_PMI M R:CN-PMI-MFG
CN_PMI_SERVICES M R:CN-PMI-NONMFG
CN_IIP_YOY M E:CNIPYY
CN_RETAIL_YOY M E:CNRSYY
CN_EXPORTS_YOY M E:CNEXPYY
CN_TRADE_BALANCE M E:CNBOT*1e-6 |||MU
CN_FX_RESERVES M E:CNFER*1e-6 |||MU
CN_LPR M E:CNINTR
CN_BOND_10Y D R:WD-GB-CN-10Y
''',
    'countries': '''
WORLD_CPI_YOY M R:WD-CPI-YOY
ASEAN_PMI M R:ASEAN-PMI
EU_CPI_CORE_YOY M R:EU-HICP-CORE
EU_UNEMPLOYMENT M E:EUUR
JP_UNEMPLOYMENT M E:JPUR
JP_BOND_10Y D R:WD-GB-JP-10Y
''' + ''.join(
        f'{land}_{name} {frequency} E:{land}{code}\n'
        for land in ('EU', 'GB', 'JP', 'KR', 'TW', 'TH', 'ID', 'MY', 'PH', 'SG', 'IN', 'AU')
        for name, frequency, code in (('POLICY_RATE', 'M', 'INTR'), ('CPI_YOY', 'Q' if land == 'AU' else 'M', 'IRYY'), ('GDP_YOY', 'Q', 'GDPYY'))
    ),
    'stocks': '''
US_SP500 D Y:^GSPC
US_NASDAQ D Y:^IXIC
US_DOW D Y:^DJI
US_VIX D Y:^VIX
JP_NIKKEI225 D Y:^N225
HK_HANGSENG D Y:^HSI
CN_SHANGHAI D Y:000001.SS
KR_KOSPI D Y:^KS11
DE_DAX D R:WD-IDX-DAX
GB_FTSE100 D R:WD-IDX-FTSE
EU_STOXX50 D R:WD-IDX-SX5E
''',
}
for _group, _detail in LINES.items():
    GROUPS[_group] = GROUPS.get(_group, '\n') + '\n'.join(_detail) + '\n'


# The page has the same names, with Chinese ones, in marketDatasets.ts.
GROUP_NAMES = {
    'growth': ('GDP, chỉ tiêu chung', 'GDP, main figures'),
    'gdp-growth': ('GDP theo ngành: tăng trưởng từng quý', 'GDP by sector: quarterly growth'),
    'gdp-ytd': ('GDP theo ngành: tăng trưởng lũy kế', 'GDP by sector: year-to-date growth'),
    'gdp-value': ('GDP theo ngành: giá trị', 'GDP by sector: value'),
    'activity': ('Sản xuất, bán lẻ, đầu tư', 'Output, retail, investment'),
    'iip': ('Sản xuất công nghiệp theo ngành: từng tháng', 'Industrial output by industry: monthly'),
    'iip-ytd': ('Sản xuất công nghiệp theo ngành: lũy kế', 'Industrial output by industry: year to date'),
    'invest': ('Vốn đầu tư theo nguồn, FDI', 'Investment by source, FDI'),
    'tourists': ('Khách quốc tế theo nước', 'Foreign visitors by country'),
    'transport': ('Vận tải hành khách, hàng hóa', 'Passenger and freight transport'),
    'prices': ('CPI, xăng, vàng, nông sản', 'CPI, fuel, gold, farm prices'),
    'cpi': ('CPI theo nhóm hàng, quyền số', 'CPI by item, with weights'),
    'rates': ('Lãi suất, trái phiếu', 'Interest rates, bonds'),
    'money': ('Tiền tệ, tín dụng, OMO', 'Money, credit, OMO'),
    'trade': ('Thương mại, FDI, BOP', 'Trade, FDI, BOP'),
    'exports': ('Xuất khẩu theo mặt hàng', 'Exports by product'),
    'imports': ('Nhập khẩu: nông sản, nhiên liệu, hóa chất', 'Imports: farm products, fuel, chemicals'),
    'imports-industry': ('Nhập khẩu: vật liệu, máy móc, xe, điện tử', 'Imports: materials, machinery, vehicles, electronics'),
    'partners': ('Xuất nhập khẩu theo nước', 'Trade by partner country'),
    'fiscal': ('Ngân sách, nợ, thuế', 'Budget, debt, taxes'),
    'jobs': ('Dân số, lao động', 'Population and jobs'),
    'fx': ('Tỷ giá USD/VND', 'USD/VND rates'),
    'fx-cross': ('Tỷ giá ngoại tệ khác ra VND', 'Other currencies to VND'),
    'fx-world': ('USD với các đồng tiền lớn', 'USD against major currencies'),
    'fx-asia': ('USD với tiền châu Á', 'USD against Asian currencies'),
    'fx-other': ('USD với tiền các nước khác', 'USD against other currencies'),
    'commodities': ('Năng lượng, kim loại', 'Energy and metals'),
    'farm': ('Nông sản thế giới', 'World farm products'),
    'commodities-month': ('Hàng hóa theo tháng từ 1960', 'Commodities, monthly since 1960'),
    'us-china': ('Mỹ, Trung Quốc', 'US and China'),
    'countries': ('Các nước khác', 'Other countries'),
    'stocks': ('Chứng khoán thế giới', 'World stock indexes'),
}


class Series(NamedTuple):
    frequency: str
    sources: tuple[tuple[str, float], ...]  # (symbol in macro_prices, factor), main source first
    group: str
    vi: str
    en: str
    unit: tuple[str, str]


def provider(symbol: str) -> str:
    if symbol.startswith('CROSS:'):
        return 'TradingView, ' + ('ECB' if symbol[6:9] in ECB_CURRENCIES else 'Yahoo Finance')
    return PROVIDERS.get(symbol.partition(':')[0], 'Yahoo Finance') if ':' in symbol else 'Yahoo Finance'


# The frequency is added to every name, so the source's own wording of it goes.
_FREQUENCY_WORDS = re.compile(r',? bình quân tháng$| theo (tháng|quý|năm)$|, (monthly average|monthly|quarterly|annual)$'
                              r'| \(World Bank, (năm|annual)\)$')


def _parse(line: str, group: str) -> tuple[str, Series]:
    spec, *given = [part.strip() for part in line.split('|')]
    code, frequency, sources = spec.split()
    parsed = []
    for item in sources.split('+'):
        symbol, _, factor = item.partition('*')
        prefix, _, rest = symbol.partition(':')
        parsed.append((PREFIXES[prefix] + rest, float(factor or 1)))
    vi, en, unit = MACRO_SERIES.get(parsed[0][0], ('', '', ('', '')))
    given += [''] * (3 - len(given))
    vi, en = given[0] or _FREQUENCY_WORDS.sub('', vi), given[1] or _FREQUENCY_WORDS.sub('', en)
    if frequency != 'D':
        word_vi, word_en = FREQUENCIES[frequency]
        vi = vi if vi.endswith(f' {word_vi}') else f'{vi} · {word_vi}'
        en = en if re.search(r'(in the month|monthly change|annual average|year end)$', en) else f'{en} · {word_en}'
    return code, Series(frequency, tuple(parsed), group, vi, en, UNITS[given[2]] if given[2] else unit)


# Retired download codes map to one canonical series, never to duplicate rows.
ALIASES = {'VN_CREDIT_GROWTH_YTD': 'VN_CREDIT_CALC_YTD'}

SERIES: dict[str, Series] = {}
for _group, _lines in GROUPS.items():
    for _line in _lines.strip().splitlines():
        _code, _series = _parse(_line, _group)
        if _code in SERIES:
            raise ValueError(f'Duplicate macro code {_code}')
        SERIES[_code] = _series

# Rates that hold until the next decision. Some sources list only the months with a meeting.
HELD = frozenset(code for code in SERIES if code.endswith('_POLICY_RATE')) | {'US_FED_RATE', 'VN_REFI_RATE', 'VN_REDISCOUNT_RATE'}

# Live sources that gave no new figure for over two years; the 2024 workbook (SSI:) never gets any.
_STOPPED = {'VN_BUDGET_EDUCATION', 'VN_BUDGET_SCIENCE', 'VN_DEPOSIT_Y'}
ENDED = frozenset(code for code, series in SERIES.items()
                  if code in _STOPPED or all(symbol.startswith('SSI:') for symbol, _ in series.sources))
