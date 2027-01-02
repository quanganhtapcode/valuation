"""Detailed Vietnam series: products, partners, industries, CPI items, tourists, budget lines.

Their history comes from SSI Research's macro workbook (October 2024), loaded once by
scripts/fetch/ssi_history.py under ``SSI:<code>``. Where AriStock has the same figure it is the
main source and goes on after 2024. GDP, industrial output, CPI items, visitors and transport go on from the reports of the
statistics office (scripts/fetch/nso.py, ``NSO:<code>``). The rest ends in 2024. Every AriStock page here agreed with
the workbook on the months both have.

Each line reads ``NAME row [page] | Vietnamese | English``: the row of the workbook sheet and the
end of the AriStock page name (``=`` when it is the Vietnamese product name without marks).
``code`` makes the standard code from NAME and ``raw`` the symbol the source is saved under.
``NAME=RAW`` gives a source another name, and ``=TOTAL`` is a total, whose code has no name.
"""
from __future__ import annotations

import re
from typing import NamedTuple
import unicodedata

OUTPUT, SPENDING, CAPITAL, TRADE, BUDGET, MONEY, MARKET = (
    'Input CS ' + name for name in ('Sản lượng', 'Tiêu dùng', 'Đầu tư', 'Thương mại', 'Tài khóa', 'Tiền tệ', 'Tài chính'))


class Cells(NamedTuple):
    """Where a series is in the workbook: a row under a row of dates, or a column beside a column of dates."""
    sheet: str
    dates: int | str
    values: int | str
    per_quarter: bool = False  # the workbook adds up from January


SSI: dict[str, Cells] = {}
PAGES: dict[str, str] = {}  # AriStock symbol -> page
LINES: dict[str, list[str]] = {}  # group -> lines for macro_series.GROUPS


def slug(text: str) -> str:
    plain = unicodedata.normalize('NFD', text.replace('đ', 'd').replace('Đ', 'D'))
    return re.sub(r'[^a-z0-9]+', '-', ''.join(c for c in plain if not unicodedata.combining(c)).lower()).strip('-')


def _lower(text: str) -> str:
    return text if text[1:2].isupper() else text[:1].lower() + text[1:]


def _add(group: str, text: str, sheet: str, dates: int | str, *, code: str = 'VN_{}_M', raw: str = 'VN_{}', unit: str = 'PCT',
         vi: str = '{}', en: str = '{}', page: str = '', symbol: str = '', factor: str = '', ssi_factor: str = '', per_quarter: bool = False, nso: bool = False,
         more: dict[str, str] | None = None) -> None:
    for line in text.strip().splitlines():
        spec, name_vi, name_en = [part.strip() for part in line.split('|')]
        short, cell, *pages = spec.split()
        short, _, other = short.partition('=')
        other = other or short
        full = code.format(short).replace('__', '_')
        saved = raw.format(other)
        sources = [f'Y:NSO:{saved}'] if nso else []
        if pages:
            ending = slug(name_vi) if pages[0] == '=' else pages[0]
            source = f'ARISTOCK:VN-{symbol.format(other) if symbol else (page + ending).upper()}'
            PAGES[source] = 'vn-' + page + ending
            sources.append(f'Y:{source}{factor}')
        if cell != '-':
            SSI[saved] = Cells(sheet, dates, int(cell) if cell.isdigit() else cell, per_quarter)
            sources.append(f'Y:SSI:{saved}{ssi_factor}')
        sources += [more[short]] if more and short in more else []
        LINES.setdefault(group, []).append(
            f"{full} {'+'.join(sources)} | {vi.format(name_vi if vi == '{}' or group == 'partners' else _lower(name_vi))} | {en.format(name_en)} | {unit}")


_add('exports', '''
SEAFOOD 39 = | Hàng thủy sản | Seafood
FRUIT 40 = | Hàng rau quả | Fruit and vegetables
CASHEW 41 = | Hạt điều | Cashew nuts
COFFEE 42 = | Cà phê | Coffee
TEA 43 = | Chè | Tea
PEPPER 44 = | Hạt tiêu | Pepper
RICE 45 = | Gạo | Rice
CASSAVA 46 = | Sắn và các sản phẩm từ sắn | Cassava and products
CONFECTIONERY 48 = | Bánh kẹo và các sản phẩm từ ngũ cốc | Confectionery and cereal products
FEED 49 = | Thức ăn gia súc và nguyên liệu | Animal feed and materials
ORES 50 = | Quặng và khoáng sản khác | Ores and minerals
CEMENT 51 = | Clanhke và xi măng | Clinker and cement
COAL 52 than-cac-loai | Than | Coal
CRUDE_OIL 53 = | Dầu thô | Crude oil
FUEL 54 = | Xăng dầu các loại | Petroleum products
CHEMICALS 55 = | Hóa chất | Chemicals
CHEMICAL_PRODUCTS 56 = | Sản phẩm hóa chất | Chemical products
FERTILIZER 57 = | Phân bón các loại | Fertilizers
PLASTICS 58 = | Chất dẻo nguyên liệu | Plastic materials
PLASTIC_PRODUCTS 59 = | Sản phẩm từ chất dẻo | Plastic products
RUBBER 60 = | Cao su | Rubber
RUBBER_PRODUCTS 61 = | Sản phẩm từ cao su | Rubber products
BAGS 62 = | Túi xách, ví, vali, mũ, ô, dù | Bags, wallets, suitcases, hats, umbrellas
RATTAN 63 = | Sản phẩm mây, tre, cói và thảm | Rattan, bamboo, sedge and carpets
WOOD 64 = | Gỗ và sản phẩm gỗ | Wood and wood products
PAPER 66 = | Giấy và các sản phẩm từ giấy | Paper and paper products
YARN 67 = | Xơ, sợi dệt các loại | Fibres and yarns
TEXTILES 68 = | Hàng dệt, may | Textiles and garments
TECHNICAL_FABRIC 70 = | Vải mành, vải kỹ thuật khác | Technical fabrics
FOOTWEAR 71 = | Giày dép các loại | Footwear
GARMENT_MATERIALS 72 = | Nguyên phụ liệu dệt, may, da, giày | Textile, garment and leather materials
CERAMICS 73 = | Sản phẩm gốm, sứ | Ceramics
GLASS 74 = | Thủy tinh và các sản phẩm từ thủy tinh | Glass and glass products
GEMS 75 = | Đá quý, kim loại quý và sản phẩm | Precious stones and metals
STEEL 76 = | Sắt thép các loại | Iron and steel
STEEL_PRODUCTS 77 = | Sản phẩm từ sắt thép | Iron and steel products
ELECTRONICS 79 = | Máy vi tính, sản phẩm điện tử và linh kiện | Computers, electronics and parts
PHONES 80 = | Điện thoại các loại và linh kiện | Phones and parts
CAMERAS 81 = | Máy ảnh, máy quay phim và linh kiện | Cameras, camcorders and parts
MACHINERY 82 = | Máy móc, thiết bị, dụng cụ phụ tùng khác | Machinery, equipment and parts
CABLES 83 = | Dây điện và dây cáp điện | Electric wires and cables
VEHICLES 84 = | Phương tiện vận tải và phụ tùng | Vehicles and parts
FURNITURE 85 = | Sản phẩm nội thất từ chất liệu khác gỗ | Furniture not made of wood
TOYS 86 = | Đồ chơi, dụng cụ thể thao và bộ phận | Toys, sports equipment and parts
OTHER 87 = | Hàng hóa khác | Other goods
''', TRADE, 32, code='VN_EXPORT_{}_M', raw='VN_EXP_{}', unit='MU', vi='Xuất khẩu {}', en='Exports: {}', page='xk-', symbol='XK-{}')

_IMPORTS = dict(sheet=TRADE, dates=223, code='VN_IMPORT_{}_M', raw='VN_IMP_{}', unit='MU', vi='Nhập khẩu {}', en='Imports: {}', page='nk-', symbol='NK-{}')
_add('imports', '''
SEAFOOD 228 = | Hàng thủy sản | Seafood
MEAT - thit-va-cac-san-pham-tu-thit | Thịt và các sản phẩm từ thịt | Meat and meat products
MILK 229 = | Sữa và sản phẩm sữa | Milk and dairy products
FRUIT 230 = | Hàng rau quả | Fruit and vegetables
CASHEW 231 = | Hạt điều | Cashew nuts
WHEAT 232 = | Lúa mì | Wheat
CORN 233 = | Ngô | Corn
SOYBEANS 234 = | Đậu tương | Soybeans
FATS 235 = | Dầu mỡ động thực vật | Animal and vegetable fats and oils
CONFECTIONERY 236 = | Bánh kẹo và các sản phẩm từ ngũ cốc | Confectionery and cereal products
FOOD 237 = | Chế phẩm thực phẩm khác | Other food products
FEED 238 = | Thức ăn gia súc và nguyên liệu | Animal feed and materials
TOBACCO 239 = | Nguyên phụ liệu thuốc lá | Tobacco materials
ORES 241 = | Quặng và khoáng sản khác | Ores and minerals
COAL 242 than-cac-loai | Than | Coal
CRUDE_OIL 243 = | Dầu thô | Crude oil
FUEL 244 = | Xăng dầu các loại | Petroleum products
LPG 245 = | Khí đốt hóa lỏng | Liquefied petroleum gas
OIL_PRODUCTS 246 = | Sản phẩm khác từ dầu mỏ | Other oil products
CHEMICALS 247 = | Hóa chất | Chemicals
CHEMICAL_PRODUCTS 248 = | Sản phẩm hóa chất | Chemical products
PHARMA_MATERIALS 249 = | Nguyên phụ liệu dược phẩm | Pharmaceutical materials
PHARMA 250 = | Dược phẩm | Pharmaceuticals
COSMETICS 252 = | Chất thơm, mỹ phẩm và chế phẩm vệ sinh | Perfumes, cosmetics and toiletries
FERTILIZER 251 = | Phân bón các loại | Fertilizers
PESTICIDES 253 = | Thuốc trừ sâu và nguyên liệu | Pesticides and materials
''', **_IMPORTS)
_add('imports-industry', '''
PLASTICS 254 = | Chất dẻo nguyên liệu | Plastic materials
PLASTIC_PRODUCTS 255 = | Sản phẩm từ chất dẻo | Plastic products
RUBBER 256 = | Cao su | Rubber
RUBBER_PRODUCTS 257 = | Sản phẩm từ cao su | Rubber products
WOOD 258 = | Gỗ và sản phẩm gỗ | Wood and wood products
PAPER 259 = | Giấy các loại | Paper
PAPER_PRODUCTS 260 = | Sản phẩm từ giấy | Paper products
COTTON 261 = | Bông các loại | Cotton
YARN 262 = | Xơ, sợi dệt các loại | Fibres and yarns
FABRIC 263 = | Vải các loại | Fabrics
GARMENT_MATERIALS 264 = | Nguyên phụ liệu dệt, may, da, giày | Textile, garment and leather materials
GLASS 265 = | Thủy tinh và các sản phẩm từ thủy tinh | Glass and glass products
GEMS 266 = | Đá quý, kim loại quý và sản phẩm | Precious stones and metals
STEEL_SCRAP 267 = | Phế liệu sắt thép | Steel scrap
STEEL 268 = | Sắt thép các loại | Iron and steel
STEEL_PRODUCTS 269 = | Sản phẩm từ sắt thép | Iron and steel products
METALS 270 = | Kim loại thường khác | Other base metals
METAL_PRODUCTS 271 = | Sản phẩm từ kim loại thường khác | Products of other base metals
ELECTRONICS 272 = | Máy vi tính, sản phẩm điện tử và linh kiện | Computers, electronics and parts
APPLIANCES 273 = | Hàng điện gia dụng và linh kiện | Household appliances and parts
PHONES 274 = | Điện thoại các loại và linh kiện | Phones and parts
CAMERAS 275 = | Máy ảnh, máy quay phim và linh kiện | Cameras, camcorders and parts
MACHINERY 276 = | Máy móc, thiết bị, dụng cụ, phụ tùng khác | Machinery, equipment and parts
CABLES 277 = | Dây điện và dây cáp điện | Electric wires and cables
CARS 278 = | Ô tô nguyên chiếc các loại | Cars
CAR_PARTS 279 = | Linh kiện, phụ tùng ô tô | Car parts
MOTORBIKES 280 = | Xe máy và linh kiện, phụ tùng | Motorbikes and parts
VEHICLES 281 = | Phương tiện vận tải khác và phụ tùng | Other vehicles and parts
OTHER 282 = | Hàng hóa khác | Other goods
''', **_IMPORTS)

# The EU is left out of the history: SSI counts the UK in, AriStock does not.
_PARTNERS = '''
US {} hoa-ky | Mỹ | the US
CN {} trung-quoc | Trung Quốc | China
EU - eu27 | EU | the EU
JP {} nhat-ban | Nhật Bản | Japan
KR {} han-quoc | Hàn Quốc | South Korea
ASEAN {} asean | ASEAN | ASEAN
TW {} dai-loan | Đài Loan | Taiwan
HK {} | Hồng Kông | Hong Kong
IN {} | Ấn Độ | India
'''
_add('partners', _PARTNERS.format(419, 420, 421, 422, 418, 424, 423, 425), TRADE, 416, code='VN_EXPORT_{}_M', raw='VN_EXP_{}', unit='MU',
     vi='Xuất khẩu sang {}', en='Exports to {}', page='xkm-', ssi_factor='*1e-6', nso=True)
_add('partners', _PARTNERS.format(456, 457, 458, 459, 455, 461, 460, 462), TRADE, 453, code='VN_IMPORT_{}_M', raw='VN_IMP_{}', unit='MU',
     vi='Nhập khẩu từ {}', en='Imports from {}', page='nkm-', ssi_factor='*1e-6', nso=True)

# {0} to {26}: rows of one block. The three blocks of the sheet list the sectors in the same order.
_SECTORS = '''
AGRI {0} | Nông, lâm nghiệp và thủy sản | Agriculture, forestry and fishery
FARMING {1} | Nông nghiệp | Agriculture
FORESTRY {2} | Lâm nghiệp | Forestry
FISHERY {3} | Thủy sản | Fishery
INDUSTRY {4} | Công nghiệp và xây dựng | Industry and construction
INDUSTRY_ONLY {5} | Công nghiệp | Industry
MINING {6} | Khai khoáng | Mining
MANUF {7} | Chế biến, chế tạo | Manufacturing
ELEC {8} | Sản xuất và phân phối điện, khí đốt | Electricity and gas
WATER {9} | Cung cấp nước, xử lý rác thải | Water supply and waste treatment
BUILDING {10} | Xây dựng | Construction
SERVICES {11} | Dịch vụ | Services
TRADE {12} | Bán buôn, bán lẻ, sửa chữa xe | Wholesale, retail and vehicle repair
TRANSPORT {13} | Vận tải, kho bãi | Transport and storage
HOTEL_FOOD {14} | Lưu trú và ăn uống | Accommodation and food services
ICT {15} | Thông tin và truyền thông | Information and communication
FINANCE {16} | Tài chính, ngân hàng, bảo hiểm | Finance, banking and insurance
PROPERTY {17} | Kinh doanh bất động sản | Real estate
SCIENCE {18} | Chuyên môn, khoa học, công nghệ | Professional, scientific and technical services
ADMIN {19} | Hành chính và dịch vụ hỗ trợ | Administrative and support services
STATE {20} | Quản lý nhà nước, quốc phòng, an ninh | Public administration and defence
EDUCATION {21} | Giáo dục và đào tạo | Education
HEALTH {22} | Y tế và trợ giúp xã hội | Health and social work
ARTS {23} | Nghệ thuật, vui chơi, giải trí | Arts and entertainment
OTHER {24} | Dịch vụ khác | Other services
HOUSEHOLDS {25} | Làm thuê trong hộ gia đình | Household employment
TAX {26} | Thuế sản phẩm trừ trợ cấp | Product taxes less subsidies
'''
_add('gdp-growth', _SECTORS.format(*range(53, 80)), OUTPUT, 48, nso=True, code='VN_GDP_{}_YOY_Q', raw='VN_GDP_{}_YOY',
     vi='GDP {}, so với cùng kỳ', en='GDP, {}, year over year')
_add('gdp-ytd', _SECTORS.format(*range(20, 47)), OUTPUT, 15, nso=True, code='VN_GDP_{}_YTD_YOY_Q', raw='VN_GDP_{}_YTD',
     vi='GDP {}, lũy kế so với cùng kỳ', en='GDP, {}, year to date against last year')
_add('gdp-value', '=TOTAL 83 | Tổng GDP | total\n' + _SECTORS.strip().format(*range(87, 114)), OUTPUT, 48, nso=True, code='VN_GDP_{}_VND_Q', raw='VN_GDP_{}_VND', unit='BN',
     vi='GDP {}, giá hiện hành, trong quý', en='GDP, {}, current prices, in the quarter', per_quarter=True)

_INDUSTRIES = '''
MINING {0} | Khai khoáng | mining
COAL {1} | Khai thác than | coal mining
OIL_GAS {2} | Khai thác dầu thô và khí đốt | crude oil and natural gas
METAL_ORE {3} | Khai thác quặng kim loại | metal ores
OTHER_MINING {4} | Khai khoáng khác | other mining
MINING_SERVICES {5} | Dịch vụ hỗ trợ khai khoáng | mining support services
MANUF {6} | Chế biến, chế tạo | manufacturing
FOOD {7} | Chế biến thực phẩm | food
DRINKS {8} | Sản xuất đồ uống | beverages
TOBACCO {9} | Sản xuất thuốc lá | tobacco
TEXTILES {10} | Dệt | textiles
GARMENTS {11} | Sản xuất trang phục | garments
LEATHER {12} | Sản xuất da và sản phẩm liên quan | leather products
WOOD {13} | Chế biến gỗ | wood products
PAPER {14} | Sản xuất giấy | paper
PRINTING {15} | In, sao chép bản ghi | printing
REFINING {16} | Than cốc, dầu mỏ tinh chế | coke and refined oil
CHEMICALS {17} | Sản xuất hóa chất | chemicals
PHARMA {18} | Sản xuất thuốc, dược liệu | pharmaceuticals
RUBBER_PLASTIC {19} | Sản phẩm cao su và plastic | rubber and plastics
MINERALS {20} | Sản phẩm khoáng phi kim loại (xi măng, kính...) | non-metallic minerals
METALS {21} | Sản xuất kim loại | basic metals
METAL_PRODUCTS {22} | Sản phẩm từ kim loại đúc sẵn | fabricated metal products
ELECTRONICS {23} | Điện tử, máy vi tính, quang học | electronics and computers
ELECTRICAL {24} | Sản xuất thiết bị điện | electrical equipment
MACHINERY {25} | Sản xuất máy móc, thiết bị | machinery
CARS {26} | Sản xuất xe có động cơ | motor vehicles
VEHICLES {27} | Phương tiện vận tải khác | other vehicles
FURNITURE {28} | Sản xuất giường, tủ, bàn, ghế | furniture
OTHER_MANUF {29} | Chế biến, chế tạo khác | other manufacturing
REPAIR {30} | Sửa chữa, lắp đặt máy móc | machinery repair and installation
ELEC {31} | Sản xuất và phân phối điện | electricity
WATER_WASTE {32} | Cung cấp nước, xử lý rác thải | water supply and waste treatment
WATER {33} | Khai thác và cung cấp nước | water supply
SEWAGE {34} | Thoát nước, xử lý nước thải | sewage
WASTE {35} | Thu gom, xử lý rác thải, tái chế | waste collection and recycling
'''
_add('iip', _INDUSTRIES.format(*range(170, 206)), OUTPUT, 168, nso=True, code='VN_IIP_{}_YOY_M', raw='VN_IIP_{}_YOY', vi='IIP {}, so với cùng kỳ', en='Industrial output, {}, year over year',
     more={'MANUF': 'F:MANUFACTURING_YOY', 'MINING': 'F:MINING_YOY'})
_add('iip-ytd', _INDUSTRIES.format(*range(131, 167)), OUTPUT, 129, nso=True, code='VN_IIP_{}_YTD_YOY_M', raw='VN_IIP_{}_YTD', vi='IIP {}, lũy kế so với cùng kỳ',
     en='Industrial output, {}, year to date against last year')

_ITEMS = '''
FOOD_ALL {0} | Hàng ăn và dịch vụ ăn uống | food and catering
GRAINS {1} | Lương thực | grains
FOODSTUFF {2} | Thực phẩm | foodstuff
EATING_OUT {3} | Ăn uống ngoài gia đình | eating out
DRINKS {4} | Đồ uống và thuốc lá | drinks and tobacco
CLOTHES {5} | May mặc, mũ nón, giày dép | clothing and footwear
HOUSING {6} | Nhà ở và vật liệu xây dựng | housing and building materials
APPLIANCES {7} | Thiết bị và đồ dùng gia đình | household goods
HEALTH {8} | Thuốc và dịch vụ y tế | health
HEALTH_SERVICES {9} | Dịch vụ y tế | health services
TRANSPORT=TRAFFIC {10} | Giao thông | transport
TELECOM {11} | Bưu chính viễn thông | post and telecoms
EDUCATION {12} | Giáo dục | education
SCHOOLING {13} | Dịch vụ giáo dục | education services
CULTURE {14} | Văn hóa, giải trí và du lịch | culture, entertainment and travel
OTHER {15} | Hàng hóa và dịch vụ khác | other goods and services
'''
_add('cpi', _ITEMS.format(*range(25, 41)), SPENDING, 23, nso=True, code='VN_CPI_{}_YOY_M', raw='VN_CPI_{}_YOY', vi='CPI {}, so với cùng kỳ', en='CPI, {}, year over year')
_add('cpi', _ITEMS.format(*range(45, 61)), SPENDING, 23, nso=True, code='VN_CPI_{}_WEIGHT_M', raw='VN_CPI_{}_WEIGHT', vi='Quyền số CPI {}', en='CPI weight, {}')

_add('tourists', '''
AIR 109 | đến bằng đường không | by air
SEA 110 | đến bằng đường biển | by sea
ROAD 111 | đến bằng đường bộ | by road
ASIA 113 | từ châu Á | from Asia
KR 114 | từ Hàn Quốc | from South Korea
CN 115 | từ Trung Quốc | from China
JP 116 | từ Nhật Bản | from Japan
TW 117 | từ Đài Loan | from Taiwan
MY 118 | từ Malaysia | from Malaysia
TH 119 | từ Thái Lan | from Thailand
SG 120 | từ Singapore | from Singapore
PH 121 | từ Philippines | from the Philippines
ID 122 | từ Indonesia | from Indonesia
KH 123 | từ Campuchia | from Cambodia
LA 124 | từ Lào | from Laos
IN - | từ Ấn Độ | from India
AMERICAS 128 | từ châu Mỹ | from the Americas
US 129 | từ Mỹ | from the US
CA 130 | từ Canada | from Canada
EUROPE 132 | từ châu Âu | from Europe
RU 133 | từ Nga | from Russia
GB 134 | từ Anh | from the UK
FR 135 | từ Pháp | from France
DE 136 | từ Đức | from Germany
SE 137 | từ Thụy Điển | from Sweden
IT 138 | từ Ý | from Italy
NL 139 | từ Hà Lan | from the Netherlands
DK 140 | từ Đan Mạch | from Denmark
ES 142 | từ Tây Ban Nha | from Spain
CH 143 | từ Thụy Sĩ | from Switzerland
NO 144 | từ Na Uy | from Norway
BE 145 | từ Bỉ | from Belgium
OCEANIA 148 | từ châu Úc | from Oceania
AU 149 | từ Úc | from Australia
NZ 150 | từ New Zealand | from New Zealand
AFRICA 152 | từ châu Phi | from Africa
''', SPENDING, 106, code='VN_TOURISTS_{}_M', raw='VN_TOURISTS_{}', unit='KP', nso=True, vi='Khách quốc tế {}', en='Foreign visitors {}')

_MODES = '''
=TOTAL {0} | Tổng số | total
DOMESTIC {1} | Trong nước | domestic
ABROAD {2} | Ngoài nước | international
RAIL {3} | Đường sắt | rail
SEA {4} | Đường biển | sea
RIVER {5} | Đường sông | inland waterway
ROAD {6} | Đường bộ | road
AIR {7} | Đường không | air
'''
_add('transport', _MODES.format(333, 335, 336, *range(338, 343)), SPENDING, 331, code='VN_PASSENGERS_{}_M', raw='VN_PASSENGERS_{}', unit='PKM', nso=True,
     vi='Vận chuyển hành khách: {}', en='Passenger transport, {}')
_add('transport', _MODES.format(345, 347, 348, *range(350, 355)), SPENDING, 331, code='VN_FREIGHT_{}_M', raw='VN_FREIGHT_{}', unit='TKM', nso=True,
     vi='Vận chuyển hàng hóa: {}', en='Freight transport, {}')

_add('activity', '''
RETAIL_REAL_YTD_YOY=RETAIL_REAL_YTD 65 | Bán lẻ và dịch vụ, lũy kế so với cùng kỳ, đã trừ tăng giá | Retail sales, year to date against last year, without price rises
''', SPENDING, 64, nso=True)
_add('activity', '''
RETAIL_YTD_YOY=RETAIL_YTD 66 retail-ytd | Bán lẻ và dịch vụ, lũy kế so với cùng kỳ | Retail sales, year to date against last year
RETAIL_GOODS_YTD_YOY=RETAIL_GOODS_YTD 67 retail-goods-ytd | Bán lẻ hàng hóa, lũy kế so với cùng kỳ | Retail sales of goods, year to date against last year
RETAIL_HOTEL_FOOD_YTD_YOY=RETAIL_HOTEL_FOOD_YTD 68 retail-accom-ytd | Lưu trú và ăn uống, lũy kế so với cùng kỳ | Accommodation and food services, year to date against last year
RETAIL_TRAVEL_YTD_YOY=RETAIL_TRAVEL_YTD 69 retail-travel-ytd | Du lịch lữ hành, lũy kế so với cùng kỳ | Travel services, year to date against last year
''', SPENDING, 64)

_add('invest', '''
STATE_BUDGET AV | Vốn ngân sách nhà nước | state budget
STATE_LOANS AX | Vốn tín dụng theo kế hoạch nhà nước | state credit
STATE_OTHER_LOANS AY | Vốn vay khác của khu vực nhà nước | other state loans
STATE_FIRMS AZ | Vốn của doanh nghiệp nhà nước | state-owned firms
PRIVATE BA | Vốn của dân cư và tư nhân | households and private firms
FDI BB | Vốn FDI | foreign direct investment
OTHER BC | Vốn huy động khác | other
''', CAPITAL, 'AT', code='VN_INVEST_{}_Q', raw='VN_INVEST_{}', unit='BN', vi='Đầu tư toàn xã hội: {}, trong quý',
     en='Investment: {}, in the quarter', ssi_factor='*1000', per_quarter=True, nso=True)
_add('invest', '''
REG_NEW=NEW D fdi-m-new | Vốn FDI đăng ký cấp mới trong tháng | FDI registered by new projects, in the month
REG_ADDED=ADDED E fdi-m-adj | Vốn FDI đăng ký tăng thêm trong tháng | FDI added to existing projects, in the month
REG_SHARES=SHARES F fdi-m-gv | Vốn FDI góp vốn, mua cổ phần trong tháng | FDI through share purchases, in the month
''', CAPITAL, 'A', code='VN_FDI_{}_M', raw='VN_FDI_{}', unit='MU')
_add('invest', '''
PROJECTS_NEW G fdi-m-n | Số dự án FDI cấp mới trong tháng | New FDI projects, in the month
PROJECTS_ADDED H | Số dự án FDI tăng vốn trong tháng | FDI projects adding capital, in the month
''', CAPITAL, 'A', code='VN_FDI_{}_M', raw='VN_FDI_{}', unit='PROJECTS')

_add('fiscal', '''
REVENUE_CURRENT=CURRENT_REVENUE 30 bud-rev-current | Thu thường xuyên | Current revenue
TAX_CORPORATE=TAX_PROFIT 32 bud-rev-cit | Thu thuế thu nhập doanh nghiệp | Corporate income tax revenue
TAX_PERSONAL 33 bud-rev-pit | Thu thuế thu nhập cá nhân | Personal income tax revenue
TAX_VAT=TAX_VALUE_ADDED 38 bud-rev-vat | Thu thuế giá trị gia tăng | Value added tax revenue
TAX_EXCISE 39 bud-rev-excise | Thu thuế tiêu thụ đặc biệt hàng trong nước | Excise tax revenue on domestic goods
TAX_TRADE 42 bud-rev-trade | Thu thuế xuất nhập khẩu, tiêu thụ đặc biệt và môi trường hàng nhập khẩu | Taxes on exports and imports
TAX_ENVIRONMENT 43 bud-rev-env | Thu thuế bảo vệ môi trường | Environmental tax revenue
TAX_RESOURCES 40 bud-rev-resource | Thu thuế tài nguyên | Natural resources tax revenue
TAX_LAND 34 bud-rev-landhouse | Thu thuế sử dụng đất phi nông nghiệp | Non-farm land use tax revenue
REGISTRATION 36 bud-rev-regfee | Thu lệ phí trước bạ | Registration fee revenue
LOTTERY 44 bud-rev-lottery | Thu xổ số kiến thiết | Lottery revenue
NON_TAX 45 bud-rev-nontax | Thu phí, lệ phí và thu ngoài thuế | Fees and non-tax revenue
FEES 46 bud-rev-fees | Thu phí, lệ phí | Fees and charges
LAND_RENT 47 bud-rev-landrent | Thu tiền thuê đất, thuê mặt nước | Land and water rent
LAND_SALES 49 bud-rev-capital | Thu bán nhà ở, tiền sử dụng đất | Land use fees and state housing sales
REVENUE_OTHER=OTHER_REVENUE 48 bud-rev-other | Thu khác | Other revenue
GRANTS 50 bud-rev-grants | Viện trợ không hoàn lại | Grants
''', BUDGET, 28, code='VN_BUDGET_{}_Q', raw='VN_BUDGET_{}', unit='BN', per_quarter=True)
_add('fiscal', '''
SPENDING_EDUCATION=EDUCATION 65 bud-exp-edu | Chi giáo dục, đào tạo, dạy nghề | Spending on education and training
SPENDING_SCIENCE=SCIENCE 70 bud-exp-sci | Chi khoa học, công nghệ | Spending on science and technology
''', BUDGET, 57, code='VN_BUDGET_{}_Q', raw='VN_BUDGET_{}', unit='BN', per_quarter=True)

_add('rates', 'INTERBANK_USD_ON H | Lãi suất liên ngân hàng USD qua đêm | US dollar interbank rate, overnight', MONEY, 'A', code='VN_{}_D', unit='RATE')
_add('rates', '''
6M_STATE=BIG4_6M P | Lãi suất tiền gửi 6 tháng, nhóm ngân hàng quốc doanh | 6-month deposit rate, state-owned banks
6M_LARGE=LARGE_6M Q | Lãi suất tiền gửi 6 tháng, nhóm ngân hàng cổ phần lớn | 6-month deposit rate, large private banks
6M_OTHER=OTHER_6M R | Lãi suất tiền gửi 6 tháng, nhóm ngân hàng khác | 6-month deposit rate, other banks
13M_STATE=BIG4_13M T | Lãi suất tiền gửi 13 tháng, nhóm ngân hàng quốc doanh | 13-month deposit rate, state-owned banks
13M_LARGE=LARGE_13M U | Lãi suất tiền gửi 13 tháng, nhóm ngân hàng cổ phần lớn | 13-month deposit rate, large private banks
13M_OTHER=OTHER_13M V | Lãi suất tiền gửi 13 tháng, nhóm ngân hàng khác | 13-month deposit rate, other banks
''', MONEY, 'K', code='VN_DEPOSIT_RATE_{}_D', raw='VN_DEPOSIT_{}', unit='RATE')
_add('rates', '\n'.join(f'{years}Y {column} | Lợi suất trái phiếu chính phủ {years} năm theo tuần (VBMA) | {years}-year government bond yield, weekly (VBMA)'
                        for years, column in ((1, 'AD'), (2, 'AE'), (3, 'AF'), (5, 'AH'), (7, 'AI'), (10, 'AJ'), (15, 'AK'))),
     MARKET, 'T', code='VN_BOND_VBMA_{}_D', raw='VN_BOND_WEEK_{}', unit='RATE', ssi_factor='*100')
_add('fx', '''
SBV_BUY AN | Tỷ giá USD Ngân hàng Nhà nước mua vào | State Bank USD rate, buying
SBV_SELL AO | Tỷ giá USD Ngân hàng Nhà nước bán ra | State Bank USD rate, selling
''', MONEY, 'AK', code='FX_USDVND_{}_D', raw='USDVND_{}', unit='VND')

# More history for codes that macro_series defines itself.
for _code, _cells in {
    'VN_CREDIT_GROWTH_YTD': Cells(MONEY, 'BZ', 'CB'),
    'VN_DEPOSIT_GROWTH_YTD': Cells(MONEY, 'BZ', 'CC'),
    'USDVND_CEILING': Cells(MONEY, 'AK', 'AM'), 'USDVND_BANK_BUY': Cells(MONEY, 'AK', 'AP'),
    'USDVND_FREE_BUY': Cells(MONEY, 'AK', 'AR'), 'VN_FDI': Cells(CAPITAL, 'A', 'B'),
    'VN_GDP_YTD': Cells(OUTPUT, 15, 16), 'VN_IIP_YTD': Cells(OUTPUT, 129, 130),
    'VN_INVEST_YTD': Cells(CAPITAL, 'AT', 'AU'), 'VN_CPI_YOY': Cells(SPENDING, 23, 24),
    'VN_EXPORTS_FDI': Cells(TRADE, 32, 35), 'VN_EXPORTS_DOMESTIC': Cells(TRADE, 32, 34),
    'VN_IMPORTS_FDI': Cells(TRADE, 223, 226), 'VN_IMPORTS_DOMESTIC': Cells(TRADE, 223, 225),
    **{f'VN_BUDGET_{name}': Cells(BUDGET, dates, row, True) for name, dates, row in (
        ('REVENUE', 28, 29), ('TAX', 28, 31), ('SPENDING', 57, 58), ('CURRENT', 57, 59), ('INVEST', 57, 80), ('INTEREST', 57, 77))},
}.items():
    SSI[_code] = _cells
