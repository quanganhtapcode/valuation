"""Chinese names and units of the series on the Vietnam tab. Downloads stay in Vietnamese and English."""

NAMES = {
    (code if code.startswith('FX_') else 'VN_' + code): name
    for code, name in (line.split('|') for line in '''
CPI_YOY_M|CPI 同比（通胀）
CPI_CORE_YOY_M|核心通胀同比
PMI_M|制造业 PMI
IIP_YOY_M|工业生产同比
RETAIL_M|社会零售与服务总额
TOURISTS_M|国际游客
EXPORT_M|出口
IMPORT_M|进口
TRADE_BALANCE_M|贸易差额
FDI_M|当月实际到位 FDI
CREDIT_VS_DEC_M|信贷较年初增长（月末）
RESERVES_M|国际储备总额（含黄金）
GDP_YOY_Q|GDP 同比增长
GDP_YTD_YOY_Q|GDP 累计同比增长
INVEST_YOY_Q|全社会投资同比
BOP_OVERALL_Q|国际收支总差额
UNEMPLOYMENT_Q|失业率
WAGE_Q|劳动者月均收入
GDP_YOY_Y|全年 GDP 增长
GDP_CAPITA_Y|人均 GDP
CPI_AVG_YOY_Y|年均通胀
GOV_DEBT_PCT_GDP_Y|公共债务占 GDP 比重
TRADE_PCT_GDP_Y|贸易额占 GDP 比重
POPULATION_Y|人口
VNINDEX_D|VN-Index
VNINDEX_PE_D|VN-Index 市盈率（P/E）
FX_USDVND_VCB_SELL_D|美元卖出价（Vietcombank）
INTERBANK_ON_D|银行间隔夜利率
DEPOSIT_RATE_12M_D|12 个月存款利率（四大银行）
BOND_10Y_D|10 年期国债收益率
OMO_BALANCE_D|OMO：净投放余额
GOLD_SJC_SELL_D|SJC 金条卖出价
PETROL_RON95_D|RON 95-III 汽油（Petrolimex，1 区）
GDP_AGRI_YOY_Q|GDP：农林渔业，同比
GDP_INDUSTRY_YOY_Q|GDP：工业和建筑业，同比
GDP_SERVICES_YOY_Q|GDP：服务业，同比
GDP_VND_Q|当季 GDP（现价）
GDP_TARGET_YOY_Y|国会 GDP 增长目标
GDP_USD_Y|GDP（美元）
GNI_CAPITA_Y|人均国民总收入（GNI）
PRODUCTIVITY_Y|劳动生产率（PPP，2021 年价格）
AGRI_PCT_GDP_Y|农业占 GDP 比重
INDUSTRY_PCT_GDP_Y|工业和建筑业占 GDP 比重
SERVICES_PCT_GDP_Y|服务业占 GDP 比重
CONSUMPTION_PCT_GDP_Y|居民消费占 GDP 比重
CAPITAL_PCT_GDP_Y|资本形成占 GDP 比重
SAVINGS_PCT_GDP_Y|国民储蓄占 GDP 比重
GDP_MANUF_YOY_Q|GDP：制造业，同比
GDP_BUILDING_YOY_Q|GDP：建筑业，同比
GDP_ELEC_YOY_Q|GDP：电力和燃气，同比
GDP_MINING_YOY_Q|GDP：采矿业，同比
GDP_TRADE_YOY_Q|GDP：批发、零售和汽车维修，同比
GDP_TRANSPORT_YOY_Q|GDP：运输和仓储，同比
GDP_HOTEL_FOOD_YOY_Q|GDP：住宿和餐饮，同比
GDP_FINANCE_YOY_Q|GDP：金融、银行和保险，同比
GDP_PROPERTY_YOY_Q|GDP：房地产，同比
GDP_ICT_YOY_Q|GDP：信息和通信，同比
GDP_FARMING_YOY_Q|GDP：农业，同比
GDP_FISHERY_YOY_Q|GDP：渔业，同比
IIP_YTD_YOY_M|工业生产累计同比
RETAIL_YOY_M|社会零售同比
RETAIL_REAL_YTD_YOY_M|社会零售累计同比（剔除价格因素）
ELEC_OUTPUT_M|发电量
STEEL_OUTPUT_YOY_M|轧制钢材产量同比
CEMENT_OUTPUT_YOY_M|水泥产量同比
INVEST_YTD_Q|全社会投资累计
INVEST_PRIVATE_Q|当季投资：居民和民营企业
INVEST_STATE_BUDGET_Q|当季投资：国家预算
INVEST_FDI_Q|当季投资：外商直接投资
IIP_MANUF_YOY_M|工业：制造业，同比
IIP_MINING_YOY_M|工业：采矿业，同比
IIP_ELEC_YOY_M|工业：电力，同比
IIP_ELECTRONICS_YOY_M|工业：电子和计算机，同比
IIP_GARMENTS_YOY_M|工业：服装，同比
IIP_LEATHER_YOY_M|工业：皮革制品，同比
IIP_FOOD_YOY_M|工业：食品，同比
IIP_CARS_YOY_M|工业：汽车，同比
IIP_METALS_YOY_M|工业：基本金属，同比
IIP_MINERALS_YOY_M|工业：非金属矿物制品，同比
IIP_CHEMICALS_YOY_M|工业：化工，同比
IIP_REFINING_YOY_M|工业：焦炭和成品油，同比
FIRMS_NEW_M|当月新成立企业
FIRMS_BACK_M|当月恢复经营企业
FIRMS_LEFT_M|当月退出市场企业
FIRMS_DISSOLVED_M|当月解散企业
FIRMS_JOINED_YTD_M|新成立和恢复经营企业累计
FIRMS_LEFT_YTD_M|退出市场企业累计
TOURISTS_YTD_M|国际游客累计
TOURISTS_AIR_M|国际游客：航空入境
TOURISTS_CN_M|国际游客：中国
TOURISTS_KR_M|国际游客：韩国
TOURISTS_RU_M|国际游客：俄罗斯
TOURISTS_TW_M|国际游客：台湾
TOURISTS_US_M|国际游客：美国
TOURISTS_JP_M|国际游客：日本
TOURISTS_IN_M|国际游客：印度
PASSENGERS_M|旅客周转量
FREIGHT_M|货物周转量
CPI_MOM_M|CPI 环比
CPI_AVG_YOY_M|CPI 年内平均同比
CPI_VS_DEC_M|CPI 较上年 12 月
CPI_FOODSTUFF_YOY_M|CPI：副食品，同比
CPI_GRAINS_YOY_M|CPI：粮食，同比
CPI_EATING_OUT_YOY_M|CPI：在外餐饮，同比
CPI_HOUSING_YOY_M|CPI：住房和建材，同比
CPI_TRANSPORT_YOY_M|CPI：交通，同比
CPI_HEALTH_YOY_M|CPI：医疗，同比
CPI_EDUCATION_YOY_M|CPI：教育，同比
CPI_TARGET_AVG_YOY_Y|国会年均通胀目标
PPI_YOY_Y|生产者价格（PPI）年均
DIESEL_D|0.05S-II 柴油（Petrolimex，1 区）
ELEC_PRICE_D|平均零售电价（EVN）
GOLD_RING_SELL_D|PNJ 999.9 金戒指卖出价
GOLD_PREMIUM_D|SJC 黄金较国际金价溢价
HOG_D|生猪，全国均价
PADDY_D|湄公河三角洲田头鲜稻谷
RICE_EXPORT_PRICE_D|越南 5% 碎米出口价（FOB）
COFFEE_D|多乐省咖啡豆
PEPPER_D|黑胡椒
STEEL_REBAR_D|和发 D10 螺纹钢（北部）
INTERBANK_1W_D|银行间 1 周利率
INTERBANK_1M_D|银行间 1 个月利率
INTERBANK_3M_D|银行间 3 个月利率
OMO_RATE_D|OMO：逆回购利率
DEPOSIT_RATE_6M_D|6 个月存款利率（四大银行）
DEPOSIT_RATE_12M_PRIVATE_D|12 个月存款利率（大型民营银行平均）
REFI_RATE_M|再融资利率（政策利率）
DEPOSITS_VS_DEC_M|存款较年初增长
M2_VS_DEC_M|M2 较年初增长
CREDIT_M|信贷余额
DEPOSITS_HOUSEHOLD_M|居民存款
DEPOSITS_BUSINESS_M|企业存款
OMO_NET_D|OMO：单日净投放
INTERBANK_VOL_ON_D|银行间隔夜成交额
CREDIT_PRIVATE_PCT_GDP_Y|私营部门信贷占 GDP 比重
M2_YOY_Y|全年 M2 增长
BANK_NPL_Y|银行不良贷款率
FX_USDVND_CENTRAL_D|越南国家银行美元中间价
FX_USDVND_FREE_SELL_D|自由市场美元卖出价
FX_USDVND_FREE_GAP_D|自由市场美元较 Vietcombank 溢价
FX_EURVND_VCB_SELL_D|欧元卖出价（Vietcombank）
FX_JPYVND_VCB_SELL_D|日元卖出价（Vietcombank）
FX_CNYVND_VCB_SELL_D|人民币卖出价（Vietcombank）
FX_KRWVND_VCB_SELL_D|韩元卖出价（Vietcombank）
RESERVES_MONTHS_M|储备可支付进口月数
BOND_1Y_D|1 年期国债收益率
BOND_5Y_D|5 年期国债收益率
BOND_20Y_D|20 年期国债收益率
BOND_SPREAD_10Y_2Y_D|10 年期与 2 年期国债利差（HNX）
BOND_TRADED_OUTRIGHT_D|国债现券成交额
BOND_AUCTION_SOLD_M|当月国债中标额
BOND_AUCTION_COVER_M|国债招标投标倍数
CORP_BOND_ISSUED_M|企业债私募发行额
CORP_BOND_MATURING_M|企业债到期额
VNINDEX_PB_D|VN-Index 市净率（P/B）
VNINDEX_ABOVE_MA200_SHARE_D|VN-Index 中高于 200 日均线的股票占比
STOCK_CAP_D|全市场市值
HOSE_TRADED_SESSION_M|HOSE 日均成交额
FOREIGN_NET_BUY_M|外资净买入
BROKER_ACCOUNTS_NEW_M|当月新增境内个人账户
BROKER_ACCOUNTS_M|证券账户数
MARGIN_MARKET_Q|全市场融资余额（估算）
MARGIN_EQUITY_SHARE_Q|券商贷款与净资产之比（上限 200%）
MARGIN_FLOAT_SHARE_Q|融资余额占自由流通市值比重
EXPORT_YOY_M|出口同比
IMPORT_YOY_M|进口同比
TRADE_BALANCE_YTD_M|贸易差额累计
EXPORT_FDI_M|外资企业出口
EXPORT_DOMESTIC_M|内资企业出口
TRADE_BALANCE_FDI_M|外资企业贸易差额
TRADE_BALANCE_DOMESTIC_M|内资企业贸易差额
EXPORT_PCT_GDP_Y|商品和服务出口占 GDP 比重
IMPORT_PCT_GDP_Y|商品和服务进口占 GDP 比重
BOP_CURRENT_PCT_GDP_Y|经常账户占 GDP 比重
FDI_NET_PCT_GDP_Y|FDI 净流入占 GDP 比重
EXPORT_US_M|对美国出口
EXPORT_CN_M|对中国出口
EXPORT_EU_M|对欧盟出口
EXPORT_ASEAN_M|对东盟出口
EXPORT_KR_M|对韩国出口
EXPORT_JP_M|对日本出口
IMPORT_CN_M|自中国进口
IMPORT_KR_M|自韩国进口
IMPORT_ASEAN_M|自东盟进口
IMPORT_TW_M|自台湾进口
IMPORT_JP_M|自日本进口
IMPORT_US_M|自美国进口
EXPORT_ELECTRONICS_M|出口：计算机、电子产品及零件
EXPORT_MACHINERY_M|出口：机械设备及零件
EXPORT_PHONES_M|出口：手机及零件
EXPORT_TEXTILES_M|出口：纺织服装
EXPORT_FOOTWEAR_M|出口：鞋类
EXPORT_VEHICLES_M|出口：运输工具及零件
EXPORT_WOOD_M|出口：木材及木制品
EXPORT_SEAFOOD_M|出口：水产品
EXPORT_FRUIT_M|出口：果蔬
EXPORT_COFFEE_M|出口：咖啡
EXPORT_STEEL_M|出口：钢铁
EXPORT_RICE_M|出口：大米
IMPORT_ELECTRONICS_M|进口：计算机、电子产品及零件
IMPORT_MACHINERY_M|进口：机械设备及零件
IMPORT_FABRIC_M|进口：布料
IMPORT_METALS_M|进口：其他贱金属
IMPORT_PLASTICS_M|进口：塑料原料
IMPORT_STEEL_M|进口：钢铁
IMPORT_PHONES_M|进口：手机及零件
IMPORT_FUEL_M|进口：成品油
IMPORT_CRUDE_OIL_M|进口：原油
IMPORT_COAL_M|进口：煤炭
IMPORT_CHEMICALS_M|进口：化学品
IMPORT_CARS_M|进口：汽车整车
FDI_YTD_M|实际到位 FDI 累计
FDI_REG_M|当月注册 FDI
FDI_REG_YTD_M|注册 FDI 累计
FDI_REG_YTD_YOY_M|注册 FDI 累计同比
BOP_CURRENT_Q|经常账户
BOP_GOODS_Q|货物差额
BOP_SERVICES_Q|服务差额
BOP_INCOME_Q|投资收益净额
BOP_TRANSFERS_Q|经常转移净额
BOP_FINANCIAL_Q|金融账户
BOP_DIRECT_Q|直接投资净额
BOP_PORTFOLIO_Q|证券投资净额
BOP_OTHER_Q|其他投资净额
BOP_ERRORS_Q|误差与遗漏
BUDGET_REVENUE_YTD_M|财政收入累计
BUDGET_REVENUE_PLAN_SHARE_M|财政收入累计占全年预算比重
BUDGET_SPENDING_YTD_M|财政支出累计
INVEST_STATE_BUDGET_YTD_M|国家预算投资累计
BUDGET_REVENUE_Q|国家财政收入
BUDGET_SPENDING_Q|国家财政支出
BUDGET_SPENDING_INVEST_Q|发展投资支出
BUDGET_SPENDING_CURRENT_Q|经常性支出
BUDGET_SPENDING_INTEREST_Q|债务利息支出
BUDGET_TAX_VAT_Q|增值税收入
BUDGET_TAX_CORPORATE_Q|企业所得税收入
BUDGET_TAX_PERSONAL_Q|个人所得税收入
BUDGET_LAND_SALES_Q|土地使用费和国有住房出售收入
EXTERNAL_DEBT_PCT_GNI_Y|外债占国民总收入比重
DEBT_GOV_LEFT_HOME_Y|政府债务余额：内债
DEBT_GOV_LEFT_FOREIGN_Y|政府债务余额：外债
DEBT_GOV_PAID_Y|政府债务：当年偿付
UNEMPLOYMENT_YOUTH_Q|青年失业率
UNDEREMPLOYMENT_Q|就业不足率
LABOUR_FORCE_Q|劳动力人口
EMPLOYED_Q|就业人数
POPULATION_YOY_Y|人口增长率
POPULATION_URBAN_Y|城镇人口占比
POPULATION_65_Y|65 岁及以上人口占比
MIN_WAGE_Y|最低工资
JOBS_AGRI_Y|农业就业占比
'''.strip().splitlines())
}

# By the English unit of the catalog.
UNITS = {
    '%': '%', '% a year': '%/年', '% of GDP': '% GDP', 'GWh': 'GWh', 'USD': '美元', 'USD million': '百万美元',
    'USD/tonne': '美元/吨', 'VND': '越南盾', 'VND a litre': '越南盾/升', 'VND a month': '越南盾/月',
    'VND billion': '十亿越南盾', 'VND/kWh': '越南盾/kWh', 'VND/kg': '越南盾/公斤', 'basis points': '基点',
    'million passenger-km': '百万人公里', 'million people': '百万人', 'million tonne-km': '百万吨公里',
    'months': '个月', 'people': '人', 'points': '点', 'thousand VND a tael': '千越南盾/两',
    'thousand accounts': '千户', 'thousand companies': '千家', 'thousand people': '千人', 'times': '倍',
}
