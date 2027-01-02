"""What the Vietnam tab shows: sections in folders, each with the few series that answer its question.

The page is for reading. Everything else stays in Master and Downloads: figures that hardly move (rate
caps, reserve ratios), the same figure told twice (buying and selling price, value and year to date),
histories that are short, ended or full of gaps, and long breakdowns beyond their largest lines.
"""

Names = tuple[str, str, str]


def _codes(text: str) -> tuple[str, ...]:
    return tuple(code if code.startswith('FX_') else 'VN_' + code for code in text.split())


OVERVIEW = _codes('''
    CPI_YOY_M CPI_CORE_YOY_M PMI_M IIP_YOY_M RETAIL_M TOURISTS_M
    EXPORT_M IMPORT_M TRADE_BALANCE_M FDI_M CREDIT_VS_DEC_M RESERVES_M
    GDP_YOY_Q GDP_YTD_YOY_Q INVEST_YOY_Q BOP_OVERALL_Q UNEMPLOYMENT_Q WAGE_Q
    GDP_YOY_Y GDP_CAPITA_Y CPI_AVG_YOY_Y GOV_DEBT_PCT_GDP_Y TRADE_PCT_GDP_Y POPULATION_Y
    VNINDEX_D VNINDEX_PE_D FX_USDVND_VCB_SELL_D INTERBANK_ON_D DEPOSIT_RATE_12M_D BOND_10Y_D
    OMO_BALANCE_D GOLD_SJC_SELL_D PETROL_RON95_D
''')

# Folder: {section: (names, codes)}. Names are Vietnamese, English and Chinese.
FOLDERS: dict[Names, dict[str, tuple[Names, tuple[str, ...]]]] = {
    ('Tăng trưởng', 'Growth', '经济增长'): {
        'growth': (('GDP', 'GDP', 'GDP'), _codes('''
            GDP_YOY_Q GDP_YTD_YOY_Q GDP_AGRI_YOY_Q GDP_INDUSTRY_YOY_Q GDP_SERVICES_YOY_Q GDP_VND_Q
            GDP_YOY_Y GDP_TARGET_YOY_Y GDP_USD_Y GDP_CAPITA_Y GNI_CAPITA_Y PRODUCTIVITY_Y
            AGRI_PCT_GDP_Y INDUSTRY_PCT_GDP_Y SERVICES_PCT_GDP_Y
            CONSUMPTION_PCT_GDP_Y CAPITAL_PCT_GDP_Y SAVINGS_PCT_GDP_Y''')),
        'gdp-growth': (('GDP theo ngành', 'GDP by sector', 'GDP 分行业'), _codes('''
            GDP_MANUF_YOY_Q GDP_BUILDING_YOY_Q GDP_ELEC_YOY_Q GDP_MINING_YOY_Q
            GDP_TRADE_YOY_Q GDP_TRANSPORT_YOY_Q GDP_HOTEL_FOOD_YOY_Q GDP_FINANCE_YOY_Q
            GDP_PROPERTY_YOY_Q GDP_ICT_YOY_Q GDP_FARMING_YOY_Q GDP_FISHERY_YOY_Q''')),
        'activity': (('Sản xuất, bán lẻ, đầu tư', 'Output, retail, investment', '生产、零售、投资'), _codes('''
            PMI_M IIP_YOY_M IIP_YTD_YOY_M RETAIL_M RETAIL_YOY_M RETAIL_REAL_YTD_YOY_M
            ELEC_OUTPUT_M STEEL_OUTPUT_YOY_M CEMENT_OUTPUT_YOY_M
            INVEST_YOY_Q INVEST_YTD_Q INVEST_PRIVATE_Q INVEST_STATE_BUDGET_Q INVEST_FDI_Q''')),
        'iip': (('Công nghiệp theo ngành', 'Industry by sector', '工业分行业'), _codes('''
            IIP_MANUF_YOY_M IIP_MINING_YOY_M IIP_ELEC_YOY_M IIP_ELECTRONICS_YOY_M IIP_GARMENTS_YOY_M
            IIP_LEATHER_YOY_M IIP_FOOD_YOY_M IIP_CARS_YOY_M IIP_METALS_YOY_M IIP_MINERALS_YOY_M
            IIP_CHEMICALS_YOY_M IIP_REFINING_YOY_M''')),
        'firms': (('Doanh nghiệp vào, ra', 'Firms opening and closing', '企业进入与退出'), _codes('''
            FIRMS_NEW_M FIRMS_BACK_M FIRMS_LEFT_M FIRMS_DISSOLVED_M FIRMS_JOINED_YTD_M FIRMS_LEFT_YTD_M''')),
        'tourists': (('Du lịch, vận tải', 'Tourism, transport', '旅游、运输'), _codes('''
            TOURISTS_M TOURISTS_YTD_M TOURISTS_AIR_M TOURISTS_CN_M TOURISTS_KR_M TOURISTS_RU_M
            TOURISTS_TW_M TOURISTS_US_M TOURISTS_JP_M TOURISTS_IN_M PASSENGERS_M FREIGHT_M''')),
    },
    ('Giá cả', 'Prices', '物价'): {
        'prices': (('Lạm phát', 'Inflation', '通胀'), _codes('''
            CPI_YOY_M CPI_MOM_M CPI_CORE_YOY_M CPI_AVG_YOY_M CPI_VS_DEC_M CPI_FOODSTUFF_YOY_M
            CPI_GRAINS_YOY_M CPI_EATING_OUT_YOY_M CPI_HOUSING_YOY_M CPI_TRANSPORT_YOY_M
            CPI_HEALTH_YOY_M CPI_EDUCATION_YOY_M CPI_AVG_YOY_Y CPI_TARGET_AVG_YOY_Y PPI_YOY_Y''')),
        'goods': (('Xăng, điện, vàng, nông sản', 'Fuel, electricity, gold, farm prices', '燃油、电、黄金、农产品'), _codes('''
            PETROL_RON95_D DIESEL_D ELEC_PRICE_D GOLD_SJC_SELL_D GOLD_RING_SELL_D GOLD_PREMIUM_D
            HOG_D PADDY_D RICE_EXPORT_PRICE_D COFFEE_D PEPPER_D STEEL_REBAR_D''')),
    },
    ('Tiền tệ và thị trường', 'Money and markets', '货币与市场'): {
        'rates': (('Lãi suất', 'Interest rates', '利率'), _codes('''
            INTERBANK_ON_D INTERBANK_1W_D INTERBANK_1M_D INTERBANK_3M_D OMO_RATE_D
            DEPOSIT_RATE_6M_D DEPOSIT_RATE_12M_D DEPOSIT_RATE_12M_PRIVATE_D BOND_10Y_D REFI_RATE_M''')),
        'money': (('Tín dụng, cung tiền, OMO', 'Credit, money supply, OMO', '信贷、货币供应、OMO'), _codes('''
            CREDIT_VS_DEC_M DEPOSITS_VS_DEC_M M2_VS_DEC_M CREDIT_M DEPOSITS_HOUSEHOLD_M DEPOSITS_BUSINESS_M
            OMO_NET_D OMO_BALANCE_D INTERBANK_VOL_ON_D
            CREDIT_PRIVATE_PCT_GDP_Y M2_YOY_Y BANK_NPL_Y''')),
        'fx': (('Tỷ giá, dự trữ ngoại hối', 'Exchange rates, reserves', '汇率、外汇储备'), _codes('''
            FX_USDVND_VCB_SELL_D FX_USDVND_CENTRAL_D FX_USDVND_FREE_SELL_D FX_USDVND_FREE_GAP_D
            FX_EURVND_VCB_SELL_D FX_JPYVND_VCB_SELL_D FX_CNYVND_VCB_SELL_D FX_KRWVND_VCB_SELL_D
            RESERVES_M RESERVES_MONTHS_M''')),
        'bonds': (('Trái phiếu', 'Bonds', '债券'), _codes('''
            BOND_1Y_D BOND_5Y_D BOND_10Y_D BOND_20Y_D BOND_SPREAD_10Y_2Y_D BOND_TRADED_OUTRIGHT_D
            BOND_AUCTION_SOLD_M BOND_AUCTION_COVER_M CORP_BOND_ISSUED_M CORP_BOND_MATURING_M''')),
        'stock-market': (('Chứng khoán, margin', 'Stocks, margin loans', '股市、融资余额'), _codes('''
            VNINDEX_D VNINDEX_PE_D VNINDEX_PB_D VNINDEX_ABOVE_MA200_SHARE_D STOCK_CAP_D
            HOSE_TRADED_SESSION_M FOREIGN_NET_BUY_M BROKER_ACCOUNTS_NEW_M BROKER_ACCOUNTS_M
            MARGIN_MARKET_Q MARGIN_EQUITY_SHARE_Q MARGIN_FLOAT_SHARE_Q''')),
    },
    ('Thương mại và vốn ngoại', 'Trade and foreign capital', '贸易与外资'): {
        'trade': (('Xuất nhập khẩu', 'Exports and imports', '进出口'), _codes('''
            EXPORT_M IMPORT_M TRADE_BALANCE_M EXPORT_YOY_M IMPORT_YOY_M TRADE_BALANCE_YTD_M
            EXPORT_FDI_M EXPORT_DOMESTIC_M TRADE_BALANCE_FDI_M TRADE_BALANCE_DOMESTIC_M
            EXPORT_PCT_GDP_Y IMPORT_PCT_GDP_Y TRADE_PCT_GDP_Y
            BOP_CURRENT_PCT_GDP_Y FDI_NET_PCT_GDP_Y''')),
        'partners': (('Xuất nhập khẩu theo nước', 'Trade by country', '按国家进出口'), _codes('''
            EXPORT_US_M EXPORT_CN_M EXPORT_EU_M EXPORT_ASEAN_M EXPORT_KR_M EXPORT_JP_M
            IMPORT_CN_M IMPORT_KR_M IMPORT_ASEAN_M IMPORT_TW_M IMPORT_JP_M IMPORT_US_M''')),
        'exports': (('Mặt hàng xuất khẩu', 'Main exports', '主要出口商品'), _codes('''
            EXPORT_ELECTRONICS_M EXPORT_MACHINERY_M EXPORT_PHONES_M EXPORT_TEXTILES_M EXPORT_FOOTWEAR_M
            EXPORT_VEHICLES_M EXPORT_WOOD_M EXPORT_SEAFOOD_M EXPORT_FRUIT_M EXPORT_COFFEE_M
            EXPORT_STEEL_M EXPORT_RICE_M''')),
        'imports': (('Mặt hàng nhập khẩu', 'Main imports', '主要进口商品'), _codes('''
            IMPORT_ELECTRONICS_M IMPORT_MACHINERY_M IMPORT_FABRIC_M IMPORT_METALS_M IMPORT_PLASTICS_M
            IMPORT_STEEL_M IMPORT_PHONES_M IMPORT_FUEL_M IMPORT_CRUDE_OIL_M IMPORT_COAL_M
            IMPORT_CHEMICALS_M IMPORT_CARS_M''')),
        'bop': (('FDI, cán cân thanh toán', 'FDI, balance of payments', 'FDI、国际收支'), _codes('''
            FDI_M FDI_YTD_M FDI_REG_M FDI_REG_YTD_M FDI_REG_YTD_YOY_M
            BOP_OVERALL_Q BOP_CURRENT_Q BOP_GOODS_Q BOP_SERVICES_Q BOP_INCOME_Q BOP_TRANSFERS_Q
            BOP_FINANCIAL_Q BOP_DIRECT_Q BOP_PORTFOLIO_Q BOP_OTHER_Q BOP_ERRORS_Q''')),
    },
    ('Ngân sách và dân số', 'Budget and population', '财政与人口'): {
        'fiscal': (('Ngân sách, nợ công', 'Budget, public debt', '财政、公共债务'), _codes('''
            BUDGET_REVENUE_YTD_M BUDGET_REVENUE_PLAN_SHARE_M BUDGET_SPENDING_YTD_M INVEST_STATE_BUDGET_YTD_M
            BUDGET_REVENUE_Q BUDGET_SPENDING_Q BUDGET_SPENDING_INVEST_Q BUDGET_SPENDING_CURRENT_Q
            BUDGET_SPENDING_INTEREST_Q BUDGET_TAX_VAT_Q BUDGET_TAX_CORPORATE_Q BUDGET_TAX_PERSONAL_Q
            BUDGET_LAND_SALES_Q GOV_DEBT_PCT_GDP_Y EXTERNAL_DEBT_PCT_GNI_Y DEBT_GOV_LEFT_HOME_Y
            DEBT_GOV_LEFT_FOREIGN_Y DEBT_GOV_PAID_Y''')),
        'jobs': (('Lao động, dân số', 'Jobs, population', '就业、人口'), _codes('''
            UNEMPLOYMENT_Q UNEMPLOYMENT_YOUTH_Q UNDEREMPLOYMENT_Q WAGE_Q LABOUR_FORCE_Q EMPLOYED_Q
            POPULATION_Y POPULATION_YOY_Y POPULATION_URBAN_Y POPULATION_65_Y MIN_WAGE_Y JOBS_AGRI_Y''')),
    },
}

SECTIONS = {'overview': OVERVIEW} | {
    key: codes for sections in FOLDERS.values() for key, (_, codes) in sections.items()}
