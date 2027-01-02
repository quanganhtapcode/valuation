"""The standard macro series: one code of our own per indicator, whatever source it comes from.

Each line of a group reads ``CODE source[+source...] [| Vietnamese | English | unit]``.
The first source is the main one. The others only fill dates it lacks, and only when both agree
where they overlap (see scripts/fetch/macro_standard.py). ``*1000`` converts a source to the unit
of the series. Names and units come from the main source in macro_names unless the line gives them.

A code reads ``AREA_SUBJECT[_DETAIL][_MEASURE]_FREQUENCY``, as in VN_CPI_FOOD_YOY_M (see docs/macro-codes.md):

- AREA: a country (VN, US, CN, ...), EU, ASEAN, WORLD (also commodities) or FX (exchange rates).
- DETAIL: absent for the total. Maturities and currencies come here (1M, 10Y, USD).
- MEASURE: absent for a level in the unit of the series, else one of MEASURES.
- FREQUENCY: D daily or irregular, M monthly, Q quarterly, Y yearly; all but D are dated at the end of the period.

Codes used before January 2027 are in config/macro_renamed.csv and still work in downloads.
"""
from __future__ import annotations

import csv
from pathlib import Path
import re
from typing import NamedTuple

from backend.services import macro_aristock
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
    'KF': ('nghìn doanh nghiệp', 'thousand companies'), 'FIRMS': ('công ty', 'companies'), 'PEOPLE': ('lượt người', 'people'), 'CODES': ('mã', 'codes'),
    'IDX': ('chỉ số', 'index'), 'TIMES': ('lần', 'times'), 'DAYS': ('ngày', 'days'), 'PP': ('điểm %', 'percentage points'), 'BP': ('điểm cơ bản', 'basis points'),
    'LITRE': ('VND/lít', 'VND a litre'), 'KG': ('VND/kg', 'VND/kg'), 'KWH': ('VND/kWh', 'VND/kWh'), 'CYLINDER': ('VND/bình', 'VND a cylinder'),
    'TAEL': ('nghìn VND/lượng', 'thousand VND a tael'), 'TWD': ('TWD', 'TWD'), 'RUB': ('RUB', 'RUB'),
    'TONNE': ('USD/tấn', 'USD/tonne'), 'SHORTTON': ('USD/tấn Mỹ', 'USD/short ton'), 'USDKG': ('USD/kg', 'USD/kg'), 'OZ': ('USD/oz', 'USD/oz'),
    'BBL': ('USD/thùng', 'USD/bbl'), 'GALLON': ('USD/gallon', 'USD/gallon'), 'MMBTU': ('USD/MMBtu', 'USD/MMBtu'), 'MWH': ('EUR/MWh', 'EUR/MWh'),
    'CENTLB': ('cent Mỹ/lb', 'US cents/lb'), 'CENTBU': ('cent Mỹ/giạ', 'US cents/bushel'), 'SHEET': ('cent Mỹ/tấm', 'US cents a sheet'),
    'BOARD': ('USD/1.000 board feet', 'USD/1,000 board feet'), 'MYRT': ('MYR/tấn', 'MYR/tonne'),
    'CNYT': ('CNY/tấn', 'CNY/tonne'), 'CNYKG': ('CNY/kg', 'CNY/kg'), 'CNYG': ('CNY/gram', 'CNY/gram'), 'CNYBBL': ('CNY/thùng', 'CNY/bbl'),
    'CNY500': ('CNY/500 kg', 'CNY/500 kg'),
}
FREQUENCIES = {'D': ('', ''), 'M': ('tháng', 'monthly'), 'Q': ('quý', 'quarterly'), 'Y': ('năm', 'yearly')}


def _against_dollar(*codes: str) -> str:
    return ''.join(f'FX_USD{code}_D B:USD{code}\n' for code in codes)


# A group must fit in one download: at most 50 codes and, with all their history, 100,000 rows.
GROUPS = {
    'growth': '''
VN_GDP_YOY_Y W:NY_GDP_MKTP_KD_ZG+F:GDP_GROWTH_FULL_YEAR+V:GDP-YTD | Tăng trưởng GDP cả năm | Full-year GDP growth | PCT
VN_GDP_YOY_Q E:VNGDPYY
VN_GDP_YTD_YOY_Q V:GDP-YTD+S:VN_GDP_YTD
VN_GDP_USD_Y W:NY_GDP_MKTP_CD*1e-6 | GDP theo USD | GDP in US dollars | MU
VN_GDP_VND_Y W:NY_GDP_MKTP_CN*1e-9 | GDP theo VND | GDP in dong | BN
VN_GDP_CAPITA_Y W:NY_GDP_PCAP_CD | GDP bình quân đầu người | GDP per capita | USD
VN_GDP_CAPITA_PPP_Y W:NY_GDP_PCAP_PP_CD | GDP bình quân đầu người theo sức mua (PPP) | GDP per capita, PPP | USD
VN_GDP_CAPITA_2015_Y E:VNGDPPC | GDP bình quân đầu người, giá cố định 2015 | GDP per capita, constant 2015 prices | USD
VN_GDP_CAPITA_YOY_Y W:NY_GDP_PCAP_KD_ZG
VN_GDP_DEFLATOR_YOY_Y W:NY_GDP_DEFL_KD_ZG
VN_GNI_Y E:VNGNP*1e-9 | Tổng thu nhập quốc dân (GNI) | Gross national income (GNI) | BN
VN_GNI_CAPITA_Y W:NY_GNP_PCAP_CD
VN_AGRI_PCT_GDP_Y W:NV_AGR_TOTL_ZS
VN_INDUSTRY_PCT_GDP_Y W:NV_IND_TOTL_ZS
VN_MANUF_PCT_GDP_Y W:NV_IND_MANF_ZS
VN_SERVICES_PCT_GDP_Y W:NV_SRV_TOTL_ZS
VN_CONSUMPTION_Y W:NE_CON_PRVT_CN*1e-9+F:CONSUMER_SPENDING | Tiêu dùng hộ gia đình | Household consumption | BN
VN_CONSUMPTION_PCT_GDP_Y W:NE_CON_PRVT_ZS | Tiêu dùng hộ gia đình so với GDP | Household consumption to GDP
VN_GOV_CONSUMPTION_PCT_GDP_Y W:NE_CON_GOVT_ZS | Tiêu dùng chính phủ so với GDP | Government consumption to GDP
VN_CAPITAL_PCT_GDP_Y W:NE_GDI_TOTL_ZS | Tích lũy tài sản so với GDP | Gross capital formation to GDP
VN_SAVINGS_PCT_GDP_Y W:NY_GNS_ICTR_ZS | Tiết kiệm quốc gia so với GDP | Gross savings to GDP
VN_RND_PCT_GDP_Y W:GB_XPD_RSDV_GD_ZS | Chi nghiên cứu và phát triển so với GDP | R&D spending to GDP
VN_FIXED_INVEST_Y E:VNGFCF*1e-9 | Đầu tư tài sản cố định | Fixed asset investment | BN
VN_INVENTORY_CHANGE_Y F:INVENTORY_CHANGE
VN_PRODUCTIVITY_Y W:SL_GDP_PCAP_EM_KD
''',
    'activity': '''
VN_PMI_M V:PMI+F:PMI
VN_IIP_YOY_M E:VNIPYY+A:IIP_IIP_YOY
VN_IIP_MOM_M A:IIP_IIP_MOM
VN_IIP_YTD_YOY_M V:IIP-YTD+S:VN_IIP_YTD
VN_STEEL_OUTPUT_YOY_M V:STEEL-YOY
VN_CEMENT_OUTPUT_YOY_M V:CEMENT-YOY
VN_ELEC_OUTPUT_YOY_M V:ELEC-YOY
VN_ELEC_OUTPUT_M N:VN_ELEC_OUTPUT+F:ELECTRICITY | Sản lượng điện | Electricity production | GWH
VN_ELEC_USE_CAPITA_Y W:EG_USE_ELEC_KH_PC
VN_ELEC_RENEWABLE_Y W:EG_ELC_RNEW_ZS
VN_OIL_OUTPUT_M N:VN_OIL_OUTPUT+F:CRUDE_OIL_OUTPUT | Sản lượng dầu thô | Crude oil production | BPD
VN_CAR_REGISTRATIONS_M F:CAR_REGISTRATIONS
VN_RETAIL_M V:RETAIL*1000 |||BN
VN_RETAIL_YOY_M E:VNRSYY
VN_RETAIL_GOODS_M V:RETAIL-GOODS*1000 |||BN
VN_RETAIL_HOTEL_FOOD_M V:RETAIL-ACCOM*1000 |||BN
VN_RETAIL_TRAVEL_M V:RETAIL-TRAVEL*1000 |||BN
VN_TOURISTS_M E:VNTA
VN_INVEST_YTD_Q V:INV-TOTAL-YTD*1000+S:VN_INVEST_YTD*1000 |||BN
VN_INVEST_YOY_Q V:INV-TOTAL-YOY
VN_INVEST_STATE_BUDGET_YTD_M N:VN_STATE_INVEST_YTD+V:INV-STATE-YTD*1000 | Vốn đầu tư từ ngân sách từ đầu năm | State budget investment, year to date | BN
VN_FIRMS_NEW_M V:DN-MOI
VN_FIRMS_BACK_M V:DN-QUAYLAI
VN_FIRMS_LEFT_M V:DN-RUTLUI
VN_FIRMS_DISSOLVED_M V:DN-GIAITHE
''',
    'prices': '''
VN_CPI_YOY_M E:VNIRYY+S:VN_CPI_YOY+A:CPI_YOY_HEADLINE_CPI_YOY | CPI so với cùng kỳ (lạm phát) | CPI, year over year (inflation)
VN_CPI_MOM_M A:CPI_MOM_HEADLINE_CPI
VN_CPI_VS_DEC_M V:CPI-YTD+K:VN_CPI_YTD
VN_CPI_AVG_YOY_M V:CPI-AVG
VN_CPI_AVG_YOY_Y W:FP_CPI_TOTL_ZG+V:CPI-AVG
VN_CPI_CORE_YOY_M E:VNCIR | Lạm phát cơ bản so với cùng kỳ | Core inflation, year over year
VN_CPI_CORE_AVG_YOY_M V:CORE-AVG
VN_CPI_FOOD_YOY_M E:VNFI | CPI thực phẩm so với cùng kỳ | Food inflation, year over year
VN_CPI_INDEX_M E:VNCPI
VN_CPI_TRANSPORT_INDEX_M F:CPI_TRANSPORT
VN_PPI_INDEX_Q E:VNPPI
VN_PETROL_RON95_D V:RON95
VN_PETROL_E5_D V:E5RON92
VN_DIESEL_D V:DO005
VN_PETROL_USD_M E:VNGASP
VN_ELEC_PRICE_D V:ELEC-PRICE
VN_GOLD_SJC_SELL_D V:GOLD-SJC
VN_GOLD_SJC_BUY_D V:GOLD-SJC-BUY
VN_GOLD_RING_SELL_D V:GOLD-RING
VN_GOLD_RING_BUY_D V:GOLD-RING-BUY
VN_GOLD_PREMIUM_D V:GOLD-PREMIUM
VN_PADDY_D V:PADDY
VN_RICE_EXPORT_PRICE_D V:RICE-VN5
VN_COFFEE_D V:COFFEE-DL
VN_PEPPER_D V:PEPPER
VN_HOG_D V:HOG-ALL
VN_STEEL_REBAR_D V:STEEL-HPG-D10
VN_SHRIMP_D V:SHRIMP-WHITE
VN_PANGASIUS_D V:PANGASIUS
''',
    'rates': '''
VN_REFI_RATE_M E:VNINTR+A:KEY_RATES_LAI_SUAT_TAI_CAP_VON+V:REFI-RATE | Lãi suất tái cấp vốn (lãi suất chính sách) | Refinancing rate (policy rate)
VN_REDISCOUNT_RATE_M A:KEY_RATES_LAI_SUAT_TAI_CHIET_KHAU+V:REDISCOUNT-RATE | Lãi suất tái chiết khấu | Rediscount rate
VN_RESERVE_RATIO_D V:RRR-VND-LT12
VN_INTERBANK_ON_D A:VNIBOR_VND_VNIBOR_VND_ON | Lãi suất liên ngân hàng qua đêm | Interbank rate, overnight
VN_INTERBANK_1W_D A:VNIBOR_VND_VNIBOR_VND_1_WEEK | Lãi suất liên ngân hàng 1 tuần | Interbank rate, 1 week
VN_INTERBANK_2W_D F:INTERBANK_2W
VN_INTERBANK_1M_D A:VNIBOR_VND_VNIBOR_VND_1_MONTH | Lãi suất liên ngân hàng 1 tháng | Interbank rate, 1 month
VN_INTERBANK_3M_D E:VNINBR+A:VNIBOR_VND_VNIBOR_VND_3_MONTH | Lãi suất liên ngân hàng 3 tháng | Interbank rate, 3 months
VN_INTERBANK_6M_D F:INTERBANK_6M
VN_INTERBANK_9M_D F:INTERBANK_9M
VN_BOND_3M_D V:GB-3M
VN_BOND_1Y_D V:GB-1Y
VN_BOND_2Y_D V:GB-2Y
VN_BOND_3Y_D V:GB-3Y
VN_BOND_5Y_D Y:TVC:VN05Y
VN_BOND_7Y_D V:GB-7Y
VN_BOND_10Y_D Y:TVC:VN10Y
VN_BOND_15Y_D V:GB-15Y
VN_BOND_20Y_D V:GB-20Y
VN_DEPOSIT_RATE_1M_D V:DEP1-BIG4
VN_DEPOSIT_RATE_3M_D V:DEP3-BIG4
VN_DEPOSIT_RATE_6M_D V:DEP6-BIG4
VN_DEPOSIT_RATE_12M_D V:DEP12-BIG4
VN_DEPOSIT_RATE_12M_ACB_D A:DEPOSIT_ACB_12M
VN_DEPOSIT_RATE_12M_AGRIBANK_D A:DEPOSIT_AGRIBANK_12M
VN_DEPOSIT_RATE_12M_BID_D A:DEPOSIT_BID_12M
VN_DEPOSIT_RATE_12M_CTG_D A:DEPOSIT_CTG_12M
VN_DEPOSIT_RATE_12M_MBB_D A:DEPOSIT_MBB_12M
VN_DEPOSIT_RATE_12M_VCB_D A:DEPOSIT_VCB_12M
VN_DEPOSIT_RATE_Y E:VNDIR | Lãi suất tiền gửi bình quân năm | Deposit rate, annual average
VN_LENDING_RATE_Y W:FR_INR_LEND
VN_REAL_RATE_Y W:FR_INR_RINR
''',
    'money': '''
VN_M2_M V:M2*1000 | Cung tiền M2 | Money supply M2 | BN
VN_M2_Y E:VNM2*1e-9+F:M2+V:M2*1000 | Cung tiền M2, cuối năm | Money supply M2, year end | BN
VN_M2_VS_DEC_M V:M2-YTD
VN_M2_PCT_GDP_Y W:FM_LBL_BMNY_GD_ZS
VN_M1_Y E:VNM1*1e-9 | Cung tiền M1, cuối năm | Money supply M1, year end | BN
VN_M0_Y E:VNM0*1e-9 | Cung tiền M0, cuối năm | Money supply M0, year end | BN
VN_CREDIT_M V:CREDIT-M*1000 |||BN
VN_CREDIT_VS_DEC_Q V:CREDIT-YTD | Tăng trưởng tín dụng từ đầu năm tại ngày chốt báo cáo quý | Credit growth, year to date at the quarterly reporting cutoff
VN_CREDIT_VS_DEC_M V:CREDIT-M-YTD+S:VN_CREDIT_GROWTH_YTD | Tăng trưởng tín dụng từ đầu năm đến cuối tháng | Credit growth, year to date at month end
VN_CREDIT_PRIVATE_PCT_GDP_Y W:FS_AST_PRVT_GD_ZS | Tín dụng khu vực tư nhân so với GDP | Credit to the private sector to GDP
VN_DEPOSITS_VS_DEC_M K:VN_DEPOSIT_GROWTH_YTD+S:VN_DEPOSIT_GROWTH_YTD | Tăng trưởng huy động từ đầu năm, từng tháng | Deposit growth, year to date, by month | PCT
VN_DEPOSITS_M V:DEPOSITS*1000 |||BN
VN_DEPOSITS_HOUSEHOLD_M V:DEP-DANCU*1000 |||BN
VN_DEPOSITS_BUSINESS_M V:DEP-TCKT*1000 |||BN
VN_BANK_NPL_Y W:FB_AST_NPER_ZS
VN_BANK_CAPITAL_Y W:FB_BNK_CAPA_ZS
VN_RESERVES_FX_M E:VNFER*1e-6 | Dự trữ ngoại hối, không tính vàng | Foreign exchange reserves, without gold | MU
VN_RESERVES_M V:RES-TOTAL
VN_RESERVES_GOLD_M V:RES-GOLD
VN_RESERVES_MONTHS_M V:RESERVES-COVER
VN_RESERVES_MONTHS_Y W:FI_RES_TOTL_MO
VN_OMO_NET_D V:OMO-NET
VN_OMO_LENDING_D V:OMO-REPO-OUT
VN_OMO_BILLS_D V:OMO-BILL-OUT
VN_OMO_BALANCE_D V:OMO-LIQ-OUT
VN_OMO_RATE_D V:OMO-REPO-RATE
VN_INTERBANK_VOL_ON_D F:INTERBANK_VOLUME_ON
VN_INTERBANK_VOL_1W_D F:INTERBANK_VOLUME_1W
VN_INTERBANK_VOL_2W_D F:INTERBANK_VOLUME_2W
VN_INTERBANK_VOL_1M_D F:INTERBANK_VOLUME_1M
VN_INTERBANK_VOL_3M_D F:INTERBANK_VOLUME_3M
VN_INTERBANK_VOL_6M_D F:INTERBANK_VOLUME_6M
VN_INTERBANK_VOL_9M_D F:INTERBANK_VOLUME_9M
VN_CORP_BOND_ISSUED_M A:GRP_CORP_BOND_ISSUANCE
VN_CORP_BOND_MATURING_M A:GRP_CORP_BOND_MATURITY
VN_BROKER_ACCOUNTS_M V:ACCOUNTS-TOTAL
VN_BROKER_ACCOUNTS_NEW_M V:ACCOUNTS-NEW
VN_MARGIN_LOANS_Q V:MARGIN-LOANS*1000 |||BN
VN_FOREIGN_NET_BUY_M V:FOREIGN-NET-M*1000 |||BN
VN_STOCK_CAP_HOSE_D V:HOSE-MCAP*1000 |||BN
VN_STOCK_CAP_Y W:CM_MKT_LCAP_CD*1e-6 |||MU
VN_STOCK_CAP_PCT_GDP_Y W:CM_MKT_LCAP_GD_ZS
''',
    'fx': '''
FX_USDVND_D Y:FX_IDC:USDVND | Tỷ giá USD/VND | USD/VND exchange rate
FX_USDVND_CENTRAL_D A:FX_RATE_TY_GIA_SBV_TRUNG_TAM
FX_USDVND_INTERBANK_D A:FX_RATE_TY_GIA_LIEN_NGAN_HANG
FX_USDVND_VCB_SELL_D A:FX_RATE_GIA_BAN_NHTM_VCB
FX_USDVND_FREE_SELL_D A:FX_RATE_TY_GIA_TU_DO+V:USDVND-FREE | Tỷ giá USD tự do, bán ra | Free-market USD rate, selling
FX_USDVND_BANK_BUY_D S:USDVND_BANK_BUY+V:USDVND-VCB-BUY | Tỷ giá USD ngân hàng thương mại mua vào | Commercial bank USD rate, buying | VND
FX_USDVND_CEILING_D S:USDVND_CEILING+K:USDVND_CEILING | Tỷ giá USD trần | USD rate, upper limit | VND
FX_USDVND_FREE_BUY_D V:USDVND-FREE-BUY+S:USDVND_FREE_BUY
FX_USDVND_Y W:PA_NUS_FCRF
FX_USDVND_PPP_Y W:PA_NUS_PPP
''',
    'fx-cross': ''.join(f'FX_{code}VND_D C:{code}VND\n' for code in CROSS_CURRENCIES),
    'fx-world': '''
FX_USD_INDEX_D Y:DX-Y.NYB
FX_USD_NEER_D R:WD-USD-NEER
FX_EURUSD_D Y:EURUSD=X
''' + _against_dollar('GBP', 'CHF', 'CAD', 'AUD', 'NZD', 'SEK', 'NOK', 'DKK'),
    'fx-asia': '''
FX_USDJPY_D Y:USDJPY=X
FX_USDCNY_D Y:USDCNY=X
FX_USDTHB_D Y:USDTHB=X
FX_USDKRW_D Y:USDKRW=X
FX_USDSGD_D Y:USDSGD=X
''' + _against_dollar('HKD', 'MYR', 'IDR', 'PHP', 'INR'),
    'fx-other': _against_dollar('BRL', 'MXN', 'ZAR', 'TRY', 'PLN', 'CZK', 'HUF', 'ILS'),
    'trade': '''
VN_EXPORT_M V:XNK-X-TOTAL+E:VNEXP*1e-6 | Xuất khẩu | Exports
VN_IMPORT_M V:XNK-M-TOTAL+E:VNIMP*1e-6 | Nhập khẩu | Imports
VN_TRADE_BALANCE_M V:XNK-B-TOTAL+E:VNBOT*1e-6 | Cán cân thương mại | Trade balance
VN_EXPORT_FDI_M V:XNK-X-FDI+S:VN_EXPORTS_FDI
VN_EXPORT_DOMESTIC_M V:XNK-X-DOM+S:VN_EXPORTS_DOMESTIC
VN_IMPORT_FDI_M V:XNK-M-FDI+S:VN_IMPORTS_FDI
VN_IMPORT_DOMESTIC_M V:XNK-M-DOM+S:VN_IMPORTS_DOMESTIC
VN_EXPORT_PCT_GDP_Y W:NE_EXP_GNFS_ZS | Xuất khẩu hàng hóa và dịch vụ so với GDP | Exports of goods and services to GDP
VN_IMPORT_PCT_GDP_Y W:NE_IMP_GNFS_ZS | Nhập khẩu hàng hóa và dịch vụ so với GDP | Imports of goods and services to GDP
VN_TRADE_PCT_GDP_Y W:NE_TRD_GNFS_ZS | Độ mở thương mại so với GDP | Trade openness to GDP
VN_EXPORT_HITECH_Y W:TX_VAL_TECH_CD*1e-6 |||MU
VN_EXPORT_HITECH_SHARE_Y W:TX_VAL_TECH_MF_ZS
VN_TERMS_OF_TRADE_Y E:VNTOT | Tỷ số giá xuất khẩu trên giá nhập khẩu | Terms of trade (export to import prices)
VN_FDI_YTD_M E:VNFDI*1e-6+V:FDI-REAL-YTD*1000 | FDI thực hiện từ đầu năm | FDI disbursed, year to date | MU
VN_FDI_REG_YTD_M V:FDI-REG-YTD*1000 |||MU
VN_FDI_M V:FDI-M-REAL+S:VN_FDI
VN_FDI_REG_M V:FDI-M-REG
VN_FDI_NET_Y W:BX_KLT_DINV_CD_WD*1e-6 |||MU
VN_FDI_NET_PCT_GDP_Y W:BX_KLT_DINV_WD_GD_ZS
VN_BOP_CURRENT_Q V:BOP-CA | Cán cân vãng lai (BOP) | Current account (BOP)
VN_BOP_CURRENT_PCT_GDP_Y E:VNCAG
VN_BOP_GOODS_Q V:BOP-GOODS
VN_BOP_SERVICES_Q V:BOP-SERV
VN_BOP_FINANCIAL_Q V:BOP-FA
VN_BOP_DIRECT_Q V:BOP-DI
VN_BOP_PORTFOLIO_Q V:BOP-PI
VN_BOP_ERRORS_Q V:BOP-EO
VN_BOP_OVERALL_Q V:BOP-OVERALL
''',
    'fiscal': '''
VN_BUDGET_REVENUE_Q V:BUD-REV-TOTAL+S:VN_BUDGET_REVENUE
VN_BUDGET_TAX_Q V:BUD-REV-TAX+S:VN_BUDGET_TAX
VN_BUDGET_SPENDING_Q V:BUD-EXP-TOTAL+S:VN_BUDGET_SPENDING
VN_BUDGET_SPENDING_CURRENT_Q V:BUD-EXP-CURRENT+S:VN_BUDGET_CURRENT
VN_BUDGET_SPENDING_INVEST_Q V:BUD-EXP-INVEST+S:VN_BUDGET_INVEST
VN_BUDGET_SPENDING_INTEREST_Q V:BUD-EXP-INTEREST+S:VN_BUDGET_INTEREST
VN_GOV_CONSUMPTION_Y E:VNGSP*1e-9 | Chi tiêu dùng của chính phủ | Government consumption spending | BN
VN_GOV_DEBT_PCT_GDP_Y E:VNGDG
VN_GOV_DEBT_GUARANTEED_Y V:DEBT-GG-OUT
VN_EXTERNAL_DEBT_VND_Y V:DEBT-EXT-OUT
VN_EXTERNAL_DEBT_USD_Y E:VNED*1e-6 |||MU
VN_EXTERNAL_DEBT_PCT_GNI_Y W:DT_DOD_DECT_GN_ZS
VN_EXTERNAL_DEBT_SHORT_Y W:DT_DOD_DSTC_CD*1e-6 |||MU
VN_EXTERNAL_DEBT_SERVICE_Y W:DT_TDS_DECT_EX_ZS
VN_TAX_RATE_CORPORATE_Y F:CORPORATE_TAX
VN_TAX_RATE_PERSONAL_Y F:INCOME_TAX
VN_TAX_RATE_VAT_Y F:VAT
VN_SOCIAL_INSURANCE_Y F:SOCIAL_INSURANCE
VN_SOCIAL_INSURANCE_FIRM_Y F:SOCIAL_INSURANCE_COMPANY
VN_SOCIAL_INSURANCE_WORKER_Y F:SOCIAL_INSURANCE_EMPLOYEE
''',
    'jobs': '''
VN_POPULATION_Y E:VNPOP*1e-6 |||MP
VN_POPULATION_YOY_Y W:SP_POP_GROW
VN_POPULATION_URBAN_Y W:SP_URB_TOTL_IN_ZS
VN_POPULATION_15_64_Y W:SP_POP_1564_TO_ZS
VN_POPULATION_65_Y W:SP_POP_65UP_TO_ZS
VN_BIRTHS_PER_WOMAN_Y W:SP_DYN_TFRT_IN
VN_LIFE_EXPECTANCY_Y W:SP_DYN_LE00_IN
VN_LABOUR_FORCE_Q V:LF-Q
VN_LABOUR_PARTICIPATION_Q F:LABOUR_PARTICIPATION
VN_EMPLOYED_Q F:EMPLOYED
VN_UNEMPLOYED_Q N:VN_UNEMPLOYED+F:UNEMPLOYED | Số người thất nghiệp | Unemployed people | MP
VN_UNEMPLOYMENT_Q E:VNUR
VN_UNEMPLOYMENT_YOUTH_Q F:YOUTH_UNEMPLOYMENT
VN_UNDEREMPLOYMENT_Q V:UNDEREMP-Q
VN_WAGE_Q E:VNWAG+V:INCOME-Q*1e6 | Thu nhập bình quân tháng của lao động | Average monthly income of workers
VN_MIN_WAGE_Y E:VNMW
VN_JOBS_AGRI_Y W:SL_AGR_EMPL_ZS
VN_JOBS_INDUSTRY_Y W:SL_IND_EMPL_ZS
VN_JOBS_SERVICES_Y W:SL_SRV_EMPL_ZS
VN_GINI_Y W:SI_POV_GINI
VN_POVERTY_Y W:SI_POV_NAHC
VN_INTERNET_USERS_Y W:IT_NET_USER_ZS
VN_CORRUPTION_Y F:CORRUPTION_INDEX
''',
    'commodities': '''
WORLD_GOLD_D Y:GC=F
WORLD_SILVER_D Y:SI=F
WORLD_OIL_BRENT_D Y:BZ=F
WORLD_OIL_WTI_D Y:CL=F
WORLD_GAS_US_D Y:NG=F
WORLD_COPPER_D Y:HG=F
WORLD_ALUMINIUM_D Y:ALI=F
WORLD_STEEL_HRC_D Y:HRC=F
''',
    'farm': '''
WORLD_RICE_ROUGH_D Y:ZR=F
WORLD_CORN_D Y:ZC=F
WORLD_SOYBEANS_D Y:ZS=F
WORLD_WHEAT_D Y:ZW=F
WORLD_COFFEE_ARABICA_D Y:KC=F
WORLD_SUGAR_D Y:SB=F
WORLD_COTTON_D Y:CT=F
''',
    'commodities-month': ''.join(
        f'WORLD_{code}_M P:{source or code}\n' for code, _, source in (item.partition('=') for item in '''
OIL_AVG=CRUDE_AVG OIL_BRENT=CRUDE_BRENT OIL_DUBAI=CRUDE_DUBAI OIL_WTI=CRUDE_WTI COAL_AUSTRALIA COAL_SOUTH_AFRICA GAS_US GAS_EUROPE
LNG_JAPAN COCOA COFFEE_ARABICA COFFEE_ROBUSTA TEA COCONUT_OIL FISH_MEAL PALM_OIL SOYBEANS SOYBEAN_OIL SOYBEAN_MEAL CORN=MAIZE
RICE_VIETNAM=RICE_VIETNAM_5 RICE_THAI_5 RICE_THAI_25 WHEAT=WHEAT_US BEEF CHICKEN SUGAR LOGS_MALAYSIA SAWNWOOD_MALAYSIA COTTON
RUBBER_TSR20 RUBBER_RSS3 DAP UREA POTASH PHOSPHATE ALUMINIUM IRON_ORE COPPER LEAD TIN NICKEL ZINC GOLD SILVER PLATINUM'''.split())
    ),
    'us-china': '''
US_POLICY_RATE_M E:USINTR
US_FED_EFFECTIVE_RATE_D R:US-EFFR
US_BOND_3M_D Y:^IRX
US_BOND_2Y_D R:US-UST2Y
US_BOND_5Y_D R:US-UST5Y
US_BOND_10Y_D Y:^TNX
US_CPI_YOY_M E:USIRYY
US_CPI_CORE_YOY_M E:USCIR
US_PPI_YOY_M E:USPPIYY
US_GDP_YOY_Q E:USGDPYY
US_GDP_QOQ_Q E:USGDPQQ
US_UNEMPLOYMENT_M E:USUR
US_PAYROLLS_CHANGE_M E:USNFP*0.001 |||KP
US_JOBLESS_CLAIMS_M E:USIJC*0.001 |||KP
US_RETAIL_YOY_M E:USRSYY
US_IIP_YOY_M E:USIPYY
US_PMI_ISM_M E:USBCOI
US_CONSUMER_SENTIMENT_M E:USCCI
US_M2_M E:USM2*1e-6 |||MU
CN_GDP_YOY_Q E:CNGDPYY
CN_CPI_YOY_M E:CNIRYY
CN_PPI_YOY_M R:CN-PPI-YOY
CN_PMI_M R:CN-PMI-MFG
CN_PMI_SERVICES_M R:CN-PMI-NONMFG
CN_IIP_YOY_M E:CNIPYY
CN_RETAIL_YOY_M E:CNRSYY
CN_EXPORTS_YOY_M E:CNEXPYY
CN_TRADE_BALANCE_M E:CNBOT*1e-6 |||MU
CN_RESERVES_FX_M E:CNFER*1e-6 |||MU
CN_LPR_M E:CNINTR
CN_BOND_10Y_D R:WD-GB-CN-10Y
''',
    'countries': '''
WORLD_CPI_YOY_M R:WD-CPI-YOY
ASEAN_PMI_M R:ASEAN-PMI
EU_CPI_CORE_YOY_M R:EU-HICP-CORE
EU_UNEMPLOYMENT_M E:EUUR
JP_UNEMPLOYMENT_M E:JPUR
JP_BOND_10Y_D R:WD-GB-JP-10Y
''' + ''.join(
        f'{land}_{name}_{frequency} E:{land}{code}\n'
        for land in ('EU', 'GB', 'JP', 'KR', 'TW', 'TH', 'ID', 'MY', 'PH', 'SG', 'IN', 'AU')
        for name, frequency, code in (('POLICY_RATE', 'M', 'INTR'), ('CPI_YOY', 'Q' if land == 'AU' else 'M', 'IRYY'), ('GDP_YOY', 'Q', 'GDPYY'))
    ),
    'stocks': '''
US_SP500_D Y:^GSPC
US_NASDAQ_D Y:^IXIC
US_DOW_D Y:^DJI
US_VIX_D Y:^VIX
JP_NIKKEI225_D Y:^N225
HK_HANGSENG_D Y:^HSI
CN_SHANGHAI_D Y:000001.SS
KR_KOSPI_D Y:^KS11
DE_DAX_D R:WD-IDX-DAX
GB_FTSE100_D R:WD-IDX-FTSE
EU_STOXX50_D R:WD-IDX-SX5E
''',
}
for _lists in (LINES, macro_aristock.LINES):
    for _group, _detail in _lists.items():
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
    'goods': ('Giá gas, điện, gạo, heo, thép', 'Gas, electricity, rice, hog and steel prices'),
    'rates': ('Lãi suất, trái phiếu', 'Interest rates, bonds'),
    'policy-rates': ('Trần lãi suất, dự trữ bắt buộc', 'Rate caps, reserve requirements'),
    'deposit-rates': ('Lãi suất tiền gửi theo nhóm ngân hàng', 'Deposit rates by group of banks'),
    'bonds': ('Đấu thầu, giao dịch trái phiếu', 'Bond auctions and trading'),
    'money': ('Tiền tệ, tín dụng, OMO', 'Money, credit, OMO'),
    'omo': ('OMO: cầm cố theo kỳ hạn', 'OMO: reverse repos by term'),
    'omo-bills': ('OMO: tín phiếu theo kỳ hạn', 'OMO: bills by term'),
    'stock-market': ('Chứng khoán Việt Nam, margin', 'Vietnam stocks, margin loans'),
    'trade': ('Thương mại, FDI, BOP', 'Trade, FDI, BOP'),
    'exports': ('Xuất khẩu theo mặt hàng', 'Exports by product'),
    'imports': ('Nhập khẩu: nông sản, nhiên liệu, hóa chất', 'Imports: farm products, fuel, chemicals'),
    'imports-industry': ('Nhập khẩu: vật liệu, máy móc, xe, điện tử', 'Imports: materials, machinery, vehicles, electronics'),
    'goods-trade': ('Xuất nhập khẩu: mặt hàng bổ sung', 'Trade: more products'),
    'partners': ('Xuất nhập khẩu theo nước', 'Trade by partner country'),
    'bop': ('Chi tiết cán cân thanh toán', 'Balance of payments in detail'),
    'fdi-year': ('FDI đăng ký từ đầu năm theo ngành, nước, tỉnh', 'Registered FDI, year to date, by sector, country, province'),
    'fdi-total': ('FDI còn hiệu lực theo ngành, nước, tỉnh', 'FDI in force by sector, country, province'),
    'fiscal': ('Ngân sách, nợ, thuế', 'Budget, debt, taxes'),
    'debt-year': ('Nợ công, nợ nước ngoài: theo năm', 'Public and external debt: yearly'),
    'debt-quarter': ('Nợ công: theo quý', 'Public debt: quarterly'),
    'jobs': ('Dân số, lao động', 'Population and jobs'),
    'fx': ('Tỷ giá USD/VND', 'USD/VND rates'),
    'fx-cross': ('Tỷ giá ngoại tệ khác ra VND', 'Other currencies to VND'),
    'fx-world': ('USD với các đồng tiền lớn', 'USD against major currencies'),
    'fx-asia': ('USD với tiền châu Á', 'USD against Asian currencies'),
    'fx-other': ('USD với tiền các nước khác', 'USD against other currencies'),
    'commodities': ('Năng lượng, kim loại', 'Energy and metals'),
    'farm': ('Nông sản thế giới', 'World farm products'),
    'energy-day': ('Dầu, khí, than: thêm sàn và giá giao ngay', 'Oil, gas, coal: more exchanges and spot prices'),
    'metals-day': ('Kim loại, thép: thêm sàn và giá giao ngay', 'Metals and steel: more exchanges and spot prices'),
    'farm-day': ('Nông sản, sữa, gỗ, giấy: thêm sàn', 'Farm products, milk, wood, paper: more exchanges'),
    'chemicals-day': ('Cao su, nhựa, phân bón, hóa chất', 'Rubber, plastics, fertiliser, chemicals'),
    'freight': ('Cước tàu, chỉ số hàng hóa', 'Freight rates, commodity index'),
    'commodities-month': ('Hàng hóa theo tháng từ 1960', 'Commodities, monthly since 1960'),
    'us-china': ('Mỹ, Trung Quốc', 'US and China'),
    'europe-japan': ('Châu Âu, Nhật Bản, dự báo IMF', 'Europe, Japan, IMF forecasts'),
    'countries': ('Các nước khác', 'Other countries'),
    'stocks': ('Chứng khoán thế giới', 'World stock indexes'),
}


AREAS = frozenset('VN US CN EU GB JP KR TW TH ID MY PH SG IN AU HK DE FR ASEAN WORLD FX'.split())
# Ending of a code before its frequency -> (Vietnamese, English). Without one, the value is a level in the unit of the series.
MEASURES = {
    'YTD_YOY': ('lũy kế từ đầu năm so với cùng kỳ năm trước', 'year to date against the same months last year'),
    'AVG_YOY': ('bình quân từ đầu năm so với cùng kỳ năm trước', 'average since January against the same months last year'),
    'YOY': ('so với cùng kỳ năm trước', 'against the same period last year'),
    'QOQ': ('so với quý trước', 'against the quarter before'),
    'MOM': ('so với tháng trước', 'against the month before'),
    'VS_DEC': ('so với cuối tháng 12 năm trước', 'against the end of last December'),
    'YTD': ('số cộng dồn từ đầu năm', 'sum since January'),
    'PCT_GDP': ('so với GDP', 'share of GDP'),
    'PCT_GNI': ('so với GNI', 'share of GNI'),
    'SHARE': ('tỷ trọng', 'share'),
    'WEIGHT': ('quyền số', 'weight'),
    'INDEX': ('chỉ số', 'index'),
}
CODE = re.compile(r'([A-Z]+)(_[A-Z0-9]+)+_([DMQY])')
MAX_CODE = 32  # the longest name of a Stata variable


class Series(NamedTuple):
    frequency: str
    sources: tuple[tuple[str, float], ...]  # (symbol in macro_raw, factor), main source first
    group: str
    vi: str
    en: str
    unit: tuple[str, str]


def provider(symbol: str) -> str:
    if symbol.startswith('CROSS:'):
        return 'TradingView, ' + ('ECB' if symbol[6:9] in ECB_CURRENCIES else 'Yahoo Finance')
    return PROVIDERS.get(symbol.partition(':')[0], 'Yahoo Finance') if ':' in symbol else 'Yahoo Finance'


def updater(symbol: str) -> str:
    """The script that brings new figures of a source; the SSI workbook is loaded by hand."""
    prefix = symbol.partition(':')[0] if ':' in symbol else ''
    return 'scripts/fetch/' + {'': 'macro_history.py', 'FIREANT': 'fireant_macro.py', 'SSI': 'ssi_history.py'}.get(prefix, 'vietnam_macro.py')


def check_code(code: str) -> str:
    """The frequency of a code that follows the convention; ValueError for any other."""
    match = CODE.fullmatch(code)
    if not match or match[1] not in AREAS or len(code) > MAX_CODE:
        raise ValueError(f'Nonstandard macro code {code}')
    return match[3]


# The frequency is added to every name, so the source's own wording of it goes.
_FREQUENCY_WORDS = re.compile(r',? bình quân tháng$| theo (tháng|quý|năm)$|, (monthly average|monthly|quarterly|annual)$'
                              r'| \(World Bank, (năm|annual)\)$')


def _parse(line: str, group: str) -> tuple[str, Series]:
    spec, *given = [part.strip() for part in line.split('|')]
    code, sources = spec.split()
    frequency = check_code(code)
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
    for item in macro_aristock.BACKUPS.get(code, ()):
        symbol, _, factor = item.partition(':')[2].partition('*')
        parsed.append((symbol, float(factor or 1)))
    return code, Series(frequency, tuple(parsed), group, vi, en, UNITS[given[2]] if given[2] else unit)


# {code before January 2027: code now}. Downloads accept both; files only have the new one.
with (Path(__file__).resolve().parents[2] / 'config/macro_renamed.csv').open(encoding='utf-8', newline='') as _file:
    ALIASES: dict[str, str] = {row['old']: row['new'] for row in csv.DictReader(_file)}

SERIES: dict[str, Series] = {}
for _group, _lines in GROUPS.items():
    for _line in _lines.strip().splitlines():
        _code, _series = _parse(_line, _group)
        if _code in SERIES:
            raise ValueError(f'Duplicate macro code {_code}')
        SERIES[_code] = _series

# Rates that hold until the next decision. Some sources list only the months with a meeting.
HELD = frozenset(code for code in SERIES if code.endswith('_POLICY_RATE_M')) | {'VN_REFI_RATE_M', 'VN_REDISCOUNT_RATE_M'}

# Live sources that gave no new figure for over two years; the 2024 workbook (SSI:) never gets any.
_STOPPED = {'VN_BUDGET_SPENDING_EDUCATION_Q', 'VN_BUDGET_SPENDING_SCIENCE_Q', 'VN_DEPOSIT_RATE_Y', *macro_aristock.ENDED}
ENDED = frozenset(code for code, series in SERIES.items()
                  if code in _STOPPED or all(symbol.startswith('SSI:') for symbol, _ in series.sources))
