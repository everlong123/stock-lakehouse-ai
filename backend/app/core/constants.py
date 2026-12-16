"""Shared constants for the Anchor platform."""

# Cho phép ghi kiểu dữ liệu dưới dạng tham chiếu được xử lý về sau.
from __future__ import annotations

# US stocks universe - ~300 liquid large/mid-cap tickers across sectors.
# Chosen for daily liquidity on Yahoo Finance (5-10+ year history available).
# Sources: S&P 500 / NASDAQ-100 / Dow 30 / popular ETFs / major ADRs.
# Danh sách mã thị trường Mỹ dùng chung; gồm cổ phiếu và một số quỹ ETF.
# Mỗi chuỗi là mã tra cứu; các ghi chú bên trong lưu dấu thay đổi mã.
US_SYMBOLS: list[str] = [
    "A",
    "AAL",
    "AAPL",
    "ABBV",
    "ABNB",
    "ABT",
    "ACAD",
    "ACHC",
    "ACI",
    "ACLS",
    "ADBE",
    "ADI",
    "ADM",
    "ADP",
    "AEE",
    "AEHR",
    "AEM",
    "AEO",
    "AEP",
    # AES: Yahoo chart only returned 1 bar (2026-12-04) on a 10y fetch.
    "AFL",
    "AG",
    "AGG",
    "AJG",
    # AKRO (Akorn) went private in 2023 - no successor ticker.
    "ALB",
    "ALK",
    "ALL",
    "ALLE",
    "ALLY",
    # ALXN (Alexion) was acquired by AstraZeneca in 2021 -> AZN.
    "AZN",
    "AMAT",
    "AMD",
    "AMGN",
    "AMP",
    "AMT",
    "AMZN",
    "AN",
    "ANET",
    "ANF",
    "AON",
    "AOS",
    "APA",
    "APD",
    "AR",
    "ARCB",
    "ARE",
    "ARKF",
    "ARKK",
    "ARKW",
    "ARM",
    "ARVN",
    "ASML",
    "ATO",
    # ATSG (Applied Signal Technology / ATS Corp) went private - no successor.
    "AU",
    "AVA",
    # AVB: Yahoo last bar 2026-08-14, no recent sessions.
    "AVGO",
    "AWK",
    "AWR",
    "AXP",
    "AYI",
    "AZO",
    "BA",
    "BAC",
    "BAX",
    "BBIO",
    "BBWI",
    "BBY",
    "BDN",
    "BDX",
    "BEAM",
    "BG",
    "BIIB",
    "BIL",
    "BIO",
    "BIP",
    "BITO",
    "BITQ",
    "BITX",
    "BJRI",
    "BNY",
    # BKH: Yahoo last bar 2026-11-23, no sessions in the last 7 days.
    "BKNG",
    "BLDR",
    "BLK",
    "BLMN",
    "BMRN",
    "BND",
    "BNDX",
    "BNTX",
    "BP",
    "BRO",
    "BRX",
    "BSX",
    # BTF: Yahoo last bar 2026-10-20, no recent sessions.
    "BURL",
    "BXP",
    "C",
    "CAG",
    "CAKE",
    "CAR",
    "CAT",
    "CBOE",
    "CBRL",
    "CC",
    "CCEP",
    "CCI",
    "CCJ",
    "CDE",
    "CDNS",
    "CELH",
    "CF",
    "CFG",
    "CHD",
    "CHE",
    # CHK -> EXE: Chesapeake Energy renamed to Expand Energy Corp in 2024.
    "EXE",
    "CHRW",
    "CHTR",
    "CINF",
    "CL",
    "CLH",
    "CMCSA",
    "CME",
    "CMG",
    "CMI",
    "CMS",
    "CNP",
    "CNX",
    "COF",
    "COP",
    "COR",
    "COST",
    "CPB",
    "CPRI",
    "CPT",
    "CRM",
    "CRSP",
    "CRWD",
    "CSCO",
    "CSX",
    "CTO",
    "CUZ",
    "CVX",
    "CWT",
    "D",
    "DAL",
    "DASH",
    "DD",
    "DDOG",
    "DE",
    "DEI",
    "DELL",
    "DG",
    "DGX",
    "DHR",
    "DIA",
    "DIN",
    "DIS",
    "DLR",
    "DLTR",
    "DOC",
    "DOCS",
    "DOCU",
    "DOV",
    "DOW",
    "DPZ",
    "DRI",
    "DTE",
    "DUK",
    "DVN",
    # EA: Yahoo last bar 2026-08-04 (likely take-private); no recent sessions.
    "EAT",
    "EBAY",
    "ECL",
    "ED",
    "EEM",
    "EFA",
    "EIX",
    "ELAN",
    "EMR",
    "ENB",
    "ENSG",
    "ENTG",
    "EOG",
    "EPD",
    "EQIX",
    "EQNR",
    # EQR: Yahoo last bar 2026-08-17, no recent sessions.
    "EQT",
    "ERIE",
    "ES",
    "ESS",
    "ESTC",
    "ETHE",
    "ETN",
    "ETR",
    "ETSY",
    "EW",
    "EXC",
    "EXEL",
    "EXP",
    "EXPE",
    "EXR",
    "F",
    "FAF",
    "FANG",
    "FAST",
    "FATE",
    "FCX",
    "FDX",
    "FE",
    "FICO",
    "FITB",
    "FLO",
    "FNF",
    "FNKO",
    "FNV",
    "FORM",
    "FOX",
    "FOXA",
    "FROG",
    "FRT",
    "FTNT",
    "GBTC",
    "GD",
    "GE",
    "GILD",
    "GIS",
    "GLBE",
    "GLD",
    "GM",
    "GNRC",
    "GOLD",
    "GOOG",
    "GOOGL",
    "GS",
    "GTLB",
    "GTY",
    "HALO",
    "HAS",
    "HBAN",
    "HD",
    "HDV",
    "HEI",
    "HIG",
    "HIW",
    "HL",
    "HON",
    "HPE",
    "HPQ",
    "HQY",
    "HR",
    "HRB",
    "HRL",
    "HST",
    "HSY",
    "HWM",
    "HYG",
    "IBM",
    "ICE",
    "ICL",
    "ICLR",
    "IDXX",
    "IEF",
    "ILMN",
    "IMVT",
    "INCY",
    "INTC",
    "INTU",
    "IOVA",
    # IPG -> OMC: Interpublic Group was acquired by Omnicom in 2025.
    "OMC",
    "IR",
    "IRON",
    "ISRG",
    "ITW",
    "IWM",
    "JACK",
    "JAZZ",
    "JBHT",
    "JBLU",
    "JNJ",
    "JPM",
    "KDP",
    "KEY",
    "KGC",
    "KHC",
    "KIM",
    "KLAC",
    "KMI",
    "KMX",
    "KNX",
    "KO",
    "KR",
    "KRC",
    "KRYS",
    "KSS",
    "KYMR",
    "LAC",
    "LCID",
    "LH",
    "LI",
    "LIN",
    "LLY",
    "LMT",
    "LNT",
    "LOW",
    "LQD",
    "LRCX",
    "LUV",
    "LYFT",
    "LYV",
    "M",
    "MA",
    "MAA",
    "MAC",
    "MAS",
    "MAT",
    "MBLY",
    "MCD",
    "MCHP",
    "MDT",
    "MEDP",
    "MELI",
    "MET",
    "META",
    "MGEE",
    "MGM",
    "MGNX",
    "MKTX",
    "MLM",
    "MMM",
    "MNDY",
    "MNST",
    "MO",
    "MOS",
    "MPC",
    "MPLX",
    "MPWR",
    "MRK",
    "MRNA",
    "MS",
    "MSFT",
    "MSI",
    "MTB",
    "MTCH",
    "MTD",
    "MTDR",
    "MTUM",
    "MU",
    "MUB",
    "NBIX",
    "NDAQ",
    "NEE",
    "NEM",
    "NEO",
    "NET",
    "NFG",
    "NFLX",
    "NGL",
    "NHI",
    "NI",
    "NIO",
    "NJR",
    "NKE",
    "NNN",
    "NOC",
    "NOW",
    "NRG",
    "NSC",
    "NTLA",
    "NTR",
    "NTRA",
    "NTRS",
    "NVAX",
    "NVDA",
    "NVMI",
    # NWE: Yahoo last bar 2026-11-13 and dropped unusable OHLC; no recent sessions.
    "NWS",
    "NWSA",
    "O",
    "OC",
    "OCGN",
    "ODFL",
    "OGE",
    "OGS",
    "OHI",
    "OKE",
    "OKTA",
    "OMC",
    "ON",
    "OR",
    "ORCL",
    "ORLY",
    "OUT",
    "OVV",
    "OXY",
    "PAA",
    "PAAS",
    "PANW",
    "PARA",
    "PAYC",
    "PBR",
    "PCAR",
    "PCG",
    # PEAK -> DOC: Healthpeak Properties changed its NYSE ticker to DOC.
    "DOC",
    "PEG",
    "PEP",
    "PFE",
    "PFGC",
    "PG",
    "PGR",
    "PH",
    "PINS",
    "PLD",
    "PLTR",
    "PM",
    "PNC",
    "PNR",
    "PNW",
    "POST",
    "POWL",
    "PPG",
    "PPL",
    "PR",
    "PRGO",
    "PRME",
    "PRU",
    "PSA",
    # PSNL: Yahoo returned no timestamps on 1y and 10y fetches.
    "PSX",
    "PTCT",
    "PTGX",
    "PVH",
    "PYPL",
    "PZZA",
    "QCOM",
    "QQQ",
    # QRVO: Yahoo last bar 2026-10-02, no recent sessions.
    "QSR",
    "QUAL",
    "RARE",
    "RBLX",
    "REG",
    "REGN",
    "REXR",
    "RF",
    "RGLD",
    "RIGL",
    "RIVN",
    "RJF",
    "RL",
    # ROKU: Yahoo last bar 2026-11-06, no recent sessions.
    "ROP",
    "ROST",
    "RRC",
    "RSG",
    "RTX",
    "RVMD",
    "S",
    "SAP",
    "SBUX",
    "SCHD",
    "SCHW",
    "SHEL",
    "SHOP",
    "SHW",
    "SHY",
    "SJM",
    "SKT",
    "SLB",
    "SLG",
    "SLV",
    "SNAP",
    "SNDR",
    "SNOW",
    "SNPS",
    "SO",
    "SOXL",
    "SPB",
    "SPG",
    "SPGI",
    "SPOT",
    "SPXU",
    "SPY",
    "SQM",
    "SQQQ",
    "SR",
    "SRE",
    "SSRM",
    "STLA",
    "STM",
    "STT",
    "SWK",
    "SWKS",
    "SWX",
    "SYF",
    "SYK",
    "SYY",
    "T",
    "TARS",
    "TDG",
    "TDY",
    "TEAM",
    "TFC",
    "TGT",
    "TGTX",
    "TIP",
    "TJX",
    "TLT",
    "TMO",
    "TMUS",
    "TPL",
    "TPR",
    "TQQQ",
    "TROX",
    "TRP",
    "TRV",
    "TSLA",
    "TSM",
    "TSN",
    "TTD",
    "TTE",
    "TW",
    "TWLO",
    "TXN",
    "TXRH",
    "TXT",
    "U",
    "UAL",
    "UBER",
    "UCTT",
    "UDR",
    "ULTA",
    "UNFI",
    "UNG",
    "UNH",
    "UNP",
    "UPRO",
    "UPS",
    "URA",
    "URBN",
    "USB",
    "USFD",
    "USMV",
    "USO",
    "UTHR",
    "UUUU",
    "UVV",
    "V",
    "VEA",
    "VEEV",
    "VFC",
    "VICI",
    "VIG",
    "VLO",
    "VMC",
    "VNO",
    "VNOM",
    "VOO",
    "VRSK",
    "VRTX",
    "VTEB",
    "VTI",
    "VTR",
    "VTV",
    "VUG",
    "VWO",
    "VZ",
    "WAT",
    # WBD (Warner Bros Discovery) stopped trading after 2026-10-05.
    "WCN",
    "WDAY",
    "WEC",
    "WELL",
    "WERN",
    "WEST",
    "WFC",
    "WING",
    "WM",
    "WMB",
    "WMT",
    "WOLF",
    "WPM",
    "WRB",
    "WTW",
    "XEL",
    "XOM",
    "XPEV",
    "XPO",
    "XRAY",
    "XYL",
    "YELP",
    "YPF",
    "YUM",
    "ZBH",
    "ZION",
    "ZM",
    "ZS",
    "ZTS",
]


# ── Global universe — 500+ tickers across regions/sectors ──────────────
# Curated for daily Yahoo Finance coverage (5-year history).
# Mix: US large/mid-cap, EU blue-chips, Japan/HK/China ADRs, EM, sectors ETFs.
# Tạo danh sách toàn cầu từ bản sao danh sách Mỹ rồi nối thêm các thị trường.
# Các nhóm bên dưới phân theo khu vực hoặc loại quỹ; hậu tố thường chỉ sàn.
GLOBAL_SYMBOLS: list[str] = list(US_SYMBOLS) + [
    # ── Europe (Germany) ───────────────────────────────────────────────
    # HEIA.DE -> HEIA.AS: Heineken's primary listing is Euronext Amsterdam.
    # The .DE suffix 404s on Yahoo; .AS returns the same series in EUR.
    "ADS.DE", "ALV.DE", "BAS.DE", "BAYN.DE", "BMW.DE", "BNR.DE", "CON.DE",
    "DB1.DE", "DBK.DE", "DHL.DE", "DTE.DE", "EOAN.DE", "FRE.DE", "HEIA.AS",
    "HEN3.DE", "IFX.DE", "LIN.DE", "MBG.DE", "MRK.DE", "MTX.DE", "MUV2.DE",
    "P911.DE", "PAH3.DE", "QIA.DE", "RWE.DE", "SAP.DE", "SIE.DE", "VOW3.DE",
    "VNA.DE", "ZAL.DE",

    # ── Europe (France) ────────────────────────────────────────────────
    "AI.PA", "AIR.PA", "BNP.PA", "BN.PA", "CA.PA", "CAP.PA", "CS.PA",
    "DG.PA", "EL.PA", "ENGI.PA", "EN.PA", "GLE.PA", "HO.PA", "MC.PA",
    "ML.PA", "OR.PA", "PUB.PA", "RNO.PA", "SAF.PA", "SAN.PA", "SGO.PA",
    "STLAM.MI", "SU.PA", "TTE.PA", "VIE.PA", "VIV.PA",
    # ── Europe (UK / Netherlands / Spain / Italy / Switzerland) ───────
    # PRTY.L (Party People) has no Yahoo listing; ROG.SW (Roche) trades as
    # RO.SW on the SIX Swiss Exchange.
    "SHEL.L", "AZN.L", "HSBA.L", "BP.L", "ULVR.L", "DGE.L", "GSK.L",
    "RIO.L", "BARC.L", "LSEG.L", "LLOY.L", "NG.L", "REL.L", "TSCO.L",
    "VOD.L", "ASML.AS", "AD.AS", "INGA.AS", "PHIA.AS", "UNA.AS",
    "SAN.MC", "IBE.MC", "ITX.MC", "TEF.MC", "ENI.MI", "ISP.MI", "ENEL.MI",
    "RACE.MI", "NESN.SW", "NOVN.SW", "RO.SW", "UBSG.SW", "ABBN.SW",

    # ── Japan (Yahoo uses .T suffix) ───────────────────────────────────
    "7203.T", "6758.T", "9984.T", "8306.T", "6861.T", "7974.T", "9433.T",
    "8035.T", "4063.T", "6501.T", "7267.T", "7751.T", "6902.T", "6367.T",
    "7741.T", "4502.T", "4503.T", "2802.T", "2914.T", "3407.T", "4452.T",
    "9020.T", "9022.T", "6098.T", "4661.T", "6954.T", "6981.T", "6594.T",
    "9432.T", "9434.T", "4689.T", "3659.T", "9983.T", "3382.T",
    "8411.T", "8316.T", "6752.T", "7269.T", "8801.T",

    # ── Hong Kong ──────────────────────────────────────────────────────
    # 823.HK -> 0823.HK: Link REIT's ticker is zero-padded on Yahoo.
    "0700.HK", "9988.HK", "3690.HK", "9618.HK", "1810.HK", "0941.HK",
    "1299.HK", "0005.HK", "0001.HK", "0016.HK", "0027.HK", "0066.HK",
    "0388.HK", "1398.HK", "0939.HK", "3988.HK", "2628.HK", "0823.HK",
    "2388.HK", "0023.HK",

    # ── China (ADRs) ───────────────────────────────────────────────────
    "BABA", "JD", "PDD", "BIDU", "NIO", "XPEV", "LI", "TME", "BILI",
    "NTES", "ZTO", "YUMC", "EDU", "TAL", "VIPS", "KC", "FUTU", "TIGR",
    "YMM", "NOAH",  # ACH: Yahoo last bar 2026-11-23, no sessions in the last 7 days.

    # ── India (ADRs) ───────────────────────────────────────────────────
    # TTM -> TTMI: "TTM" is TTM Technologies, but the bare ticker collided
    # with the old TTM Technologies ADR and now 404s on Yahoo. TTMI is the
    # live NYSE listing.
    "INFY", "WIT", "IBN", "HDB", "RDY", "TTMI", "SIFY", "MMYT",

    # ── Brazil / LatAm (ADRs) ──────────────────────────────────────────
    # ABV -> ABBV (AbbVie), ERJ -> EMBJ (Embraer): both ADRs were retired.
    # GOL (Gol Linhas) and SBSA (Santos Brasil) have no Yahoo listing left.
    "VALE", "ITUB", "BBD", "PBR", "ABBV", "EMBJ", "BSBR",
    "UGP", "LMT", "STNE",

    # ── Canada ──────────────────────────────────────────────────────────
    "SHOP", "RY.TO", "TD.TO", "ENB.TO", "BNS.TO", "BMO.TO", "CNR.TO",
    "CP.TO", "L.TO", "SU.TO", "BAM.TO", "MFC.TO", "FNV.TO", "ABX.TO",
    "GOLD", "TRI.TO", "WCN.TO", "QSR.TO", "MG.TO",

    # ── Australia ──────────────────────────────────────────────────────
    # NCM.AX -> NCMI (National CineMedia moved to NYSE only),
    # WPL.AX -> WDS.AX (Woodside Petroleum renamed to Woodside Energy).
    "BHP.AX", "CBA.AX", "CSL.AX", "NAB.AX", "WBC.AX", "ANZ.AX", "WES.AX",
    "MQG.AX", "FMG.AX", "TLS.AX", "WOW.AX", "COL.AX", "IAG.AX", "JHX.AX",
    "STO.AX", "NCMI", "WDS.AX", "RIO.AX", "TWE.AX", "REA.AX",

    # ── South Korea (Yahoo .KS suffix) ──────────────────────────────────
    "005930.KS", "000660.KS", "035420.KS", "051910.KS", "005380.KS",
    "006400.KS", "035720.KS", "028260.KS", "068270.KS", "003550.KS",
    "015760.KS", "033780.KS", "096770.KS", "017670.KS", "066570.KS",
    "003490.KS", "034730.KS", "032830.KS", "009150.KS", "010950.KS",

    # ── Taiwan ──────────────────────────────────────────────────────────
    "2330.TW", "2317.TW", "2454.TW", "2308.TW", "2881.TW", "2882.TW",
    "2885.TW", "2886.TW", "2891.TW", "2883.TW", "1101.TW", "1301.TW",
    "1303.TW", "1326.TW", "1590.TW", "2379.TW", "3008.TW", "3034.TW",
    "3037.TW", "3711.TW",

    # ── Sector / Thematic ETFs (US) ────────────────────────────────────
    "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLU", "XLB", "XLRE",
    "XLC", "VGT", "VHT", "VFH", "VDE", "VCR", "VDC", "VIS", "VPU", "VAW",
    "VNQ", "ARKK", "ARKW", "SOXL", "SOXS", "TQQQ", "SQQQ", "UVXY", "VXX",
    "GLD", "SLV", "USO", "UNG", "DBA", "DBC", "BNO", "AGG", "TLT", "SHY",
    "IEF", "LQD", "HYG", "JNK", "MUB", "BIL", "TIP", "SCHD", "VYM", "DGRO",
    "SPYV", "QUAL", "MTUM", "VLUE", "USMV", "VTV", "VUG", "IVW", "IWF",
    "IWD", "IWB", "IWM", "IWO", "IWN", "IWS", "IWP", "IWR", "IWV",
]

# All non-VN, non-crypto, non-index supported symbols = US_SYMBOLS
# Bản sao danh sách Mỹ cho nhóm mã được hỗ trợ này; không tự đồng bộ khi sửa danh sách gốc.
SUPPORTED_SYMBOLS: list[str] = list(US_SYMBOLS)

# Vietnam tickers (HOSE/HNX/UPCoM) — served via SSI iBoard (not yfinance).
# Top liquid names that the agent should accept as valid tickers even though
# they are not in US_SYMBOLS / GLOBAL_SYMBOLS. Without this list the
# Vietnamese-language agent path falls back to "AAPL" for any VN question
# because ``_extract_symbol`` only knows about GLOBAL_SYMBOLS.
# Các mã Việt Nam được nhận diện riêng và lấy dữ liệu qua SSI iBoard.
# Danh sách giúp nhận diện mã trong câu hỏi thay vì mặc định sang mã Mỹ.
VN_SYMBOLS: list[str] = [
    "VCB", "VHM", "VIC", "VNM", "MSN", "BID", "CTG", "HPG", "FPT",
    "MWG", "GAS", "SAB", "PLX", "VRE", "NVL", "POW", "HDB", "TCB",
    "MBB", "TPB", "SSI", "VCI", "HCM", "BCM", "VJC", "ACB", "SHB",
    "VPB", "EIB", "OCB", "LPB", "STB", "BMP", "DGC", "GMD", "PVT",
    "DPM", "DCM", "REE", "KDH", "NLG", "PC1", "PNJ", "FRT", "VGC",
    "CTR", "SBT", "HSG", "NKG", "GVR", "VCS", "TNH", "DHA", "DXG",
    "LDG", "KBC", "IDC", "SZC", "DIG", "CII", "PHR", "HDG", "HQC",
    "HNG", "PVD", "PVS", "PVC", "NSC", "PXS", "PVE", "PVB", "BFC",
    # PGS: SSI last bar 2026-12-01, no sessions in the last 7 days.
    # HAB: SSI last bar 2021-06-15, series stopped.
    "DBC", "TSC", "LIX", "NET", "VTO", "SGT", "VIB", "MSB", "CMG",
]

# Market Indexes (for benchmarking)
# Các chỉ số thị trường dùng làm mốc so sánh; dấu ^ là một phần của mã Yahoo.
MARKET_INDEXES: list[str] = [
    "^GSPC",   # S&P 500
    "^DJI",    # Dow Jones
    "^IXIC",   # NASDAQ
]

# Crypto (via Yahoo Finance) — kept for completeness
# Nhóm mã liên quan tiền mã hóa theo Yahoo; COIN là cổ phiếu, không phải cặp tiền.
CRYPTO_SYMBOLS: list[str] = [
    "BTC-USD",  # Bitcoin
    "ETH-USD",  # Ethereum
    "COIN",     # Coinbase
]

CRYPTO_PAIRS = frozenset(symbol for symbol in CRYPTO_SYMBOLS if symbol.endswith("-USD"))


# Đổi merged sang danh sách rồi trả về.
def configured_universe() -> list[str]:
    """Deduped tickers the product supports, in canonical order.

    GLOBAL_SYMBOLS already includes US plus international Yahoo listings.
    VN / crypto / indexes are merged on top so HOSE names and the three
    benchmarks are not dropped from refresh or the symbol picker.
    """
    # Trong biểu thức tạo merged, s lần lượt nhận từng phần tử của GLOBAL_SYMBOLS.
    merged: dict[str, None] = {s: None for s in GLOBAL_SYMBOLS}
    for group in (VN_SYMBOLS, CRYPTO_SYMBOLS, MARKET_INDEXES):
        for symbol in group:
            merged.setdefault(symbol, None)
    return list(merged)


# VN and GLOBAL share ticker strings. Keep one listing per symbol.
ALL_SYMBOLS: list[str] = configured_universe()
SUPPORTED_UNIVERSE: frozenset[str] = frozenset(ALL_SYMBOLS)


# Biến canonical giữ kết quả được chuyển về nơi gọi.
def require_supported_symbol(symbol: str) -> str:
    """Return the canonical ticker, or refuse symbols outside the 966 list.

    Train/predict used to say "no trained model" for dropped tickers (PSNL,
    HAB, …). That reads as "train it" instead of "not supported".
    """
    from app.core.exceptions import NotFoundError

    canonical = str(symbol).strip().upper()
    if canonical not in SUPPORTED_UNIVERSE:
        raise NotFoundError(
            f"{canonical} is not in the supported universe "
            f"({len(ALL_SYMBOLS)} tickers). It was dropped or never listed; "
            "forecast and training are not available."
        )
    return canonical


# ── Quote currency ───────────────────────────────────────────────────────
# The lakehouse stores raw prices with no currency column: Yahoo's daily bar
# endpoint does not return one, and the price scale differs by market by
# three orders of magnitude (AAPL ~330 USD vs VCB ~53,500 VND). Anything that
# labels a price has to know which unit it is in, otherwise every symbol is
# displayed as if it were Vietnamese dong.
#
# The mapping is derived from the exchange suffix Yahoo uses, which is the
# same suffix already carried in the symbol itself.
# Tra cứu tiền tệ báo giá theo phần sau dấu chấm trong mã Yahoo.
# Khóa là hậu tố sàn, giá trị là mã tiền tệ ISO; bảng giữ nguyên theo cấu hình.
_CURRENCY_BY_SUFFIX: dict[str, str] = {
    "VN": "VND",
    "T": "JPY",
    "HK": "HKD",
    "KS": "KRW",
    "SS": "CNY",
    "SZ": "CNY",
    "TW": "TWD",
    "DE": "EUR",
    "AS": "EUR",
    "PA": "EUR",
    "BR": "EUR",
    "MI": "EUR",
    "MC": "EUR",
    "LS": "EUR",
    "VI": "EUR",
    "HE": "EUR",
    "IR": "EUR",
    "SG": "EUR",
    "L": "GBP",
    "SW": "CHF",
    "TO": "CAD",
    "V": "CAD",
    "AX": "AUD",
    "NZ": "NZD",
    "SI": "SGD",
    "JO": "ZAR",
    "NS": "INR",
    "BO": "INR",
    "SA": "SAR",
    "ME": "SAR",
    "TA": "ILS",
    "ST": "SEK",
    "OL": "NOK",
    "CO": "DKK",
    "WA": "AUD",
    "AU": "AUD",
    "SE": "SEK",
    "IS": "EUR",
    "IL": "ILS",
    "MCX": "EUR",
}

# Xác định đơn vị báo giá từ mã để tránh hiển thị giá bằng sai tiền tệ.
# Xác định đơn vị tiền theo thị trường của mã để định dạng các giá trị giá.
def currency_for_symbol(symbol: str) -> str:
    """The quote currency of a symbol, as an ISO code.

    WHY: prices in this lakehouse are unitless. VCB trades near 53,500 and
    AAPL near 330, and both are "close". Showing VCB's price without a unit
    is as misleading as showing AAPL's in dong, so the unit has to come from
    the symbol's market, not from a global default.

    Resolution order:

    1. An explicit Yahoo suffix (``AAPL`` has none, ``0001.HK`` has ``.HK``).
    2. The currency embedded in a pair ticker (``BTC-USD`` -> ``USD``).
    3. A Vietnamese ticker from :data:`VN_SYMBOLS` -> ``VND``.
    4. A crypto ticker -> ``USD``.
    5. A US ticker from :data:`US_SYMBOLS` -> ``USD``.
    6. Anything else -> ``USD``.

    Step 5 is the one that needs a list rather than a rule: Yahoo's suffix
    table has no entry for US equities, because they carry no suffix at all.
    """
    # Chuẩn hóa khoảng trắng và chữ hoa; mã rỗng mặc định dùng USD.
    sym = (symbol or "").strip().upper()
    if not sym:
        return "USD"

    # Ưu tiên phần sau dấu gạch ngang nếu gồm đúng ba chữ cái, ví dụ BTC-USD.
    # A crypto pair carries its quote currency in the ticker: "BTC-USD".
    if "-" in sym:
        tail = sym.rsplit("-", 1)[1]
        if len(tail) == 3 and tail.isalpha():
            return tail

    # Tiếp theo tra hậu tố sau dấu chấm cuối trong bảng tiền tệ.
    # An index or a suffixed ticker: the suffix names the exchange.
    if "." in sym:
        suffix = sym[sym.rindex(".") + 1:]
        currency = _CURRENCY_BY_SUFFIX.get(suffix)
        if currency:
            return currency

    # Các mã trùng FRT, NET, DBC ưu tiên USD; sau đó xét mã Việt Nam và crypto.
    # Các trường hợp còn lại mặc định USD, kể cả hậu tố không có trong bảng.
    # Bare FRT/NET/DBC are bound to their US instruments by the Yahoo
    # provider and existing lakehouse history. HDB is bound to Vietnam.
    if sym in {"FRT", "NET", "DBC"}:
        return "USD"
    if sym in VN_SYMBOLS:
        return "VND"
    if sym in CRYPTO_SYMBOLS:
        return "USD"
    return "USD"


# Biến sym giữ kết quả được chuyển về nơi gọi.
def yahoo_ticker(symbol: str) -> str:
    """Resolve the dataset identity before querying a Yahoo endpoint."""
    sym = symbol.strip().upper()
    # The configured listing takes precedence over historical aliases (e.g. PLD).
    if sym in SUPPORTED_UNIVERSE:
        return f"{sym}.VN" if currency_for_symbol(sym) == "VND" else sym
    # Additional VN codes accepted by the historical Yahoo HTTP endpoint.
    vn_aliases = {"VND", "PDR", "IMP", "KDC", "DRC", "IDJ", "ITA", "JVC", "LSG",
                  "MSH", "MBC", "FCN", "CTC", "SMT", "KSC", "BVH", "PNVN", "DHG"}
    if sym in vn_aliases:
        return f"{sym}.VN"
    return sym


# Currency symbols used for display. The lakehouse itself always stores the
# ISO code; this is only for rendering.
# Ánh xạ mã ISO sang ký hiệu để hiển thị; không thay đổi đơn vị lưu trữ.
CURRENCY_DISPLAY: dict[str, str] = {
    "VND": "₫",
    "USD": "$",
    "EUR": "€",
    "GBP": "£",
    "JPY": "¥",
    "HKD": "HK$",
    "KRW": "₩",
    "CNY": "¥",
    "TWD": "NT$",
    "CHF": "CHF",
    "CAD": "C$",
    "AUD": "A$",
    "NZD": "NZ$",
    "SGD": "S$",
    "ZAR": "R",
    "INR": "₹",
    "SAR": "﷼",
    "ILS": "₪",
    "SEK": "kr",
    "NOK": "kr",
    "DKK": "kr",
}

# Intervals - only 1d is collected (single-interval lakehouse)
# Khoảng thời gian dữ liệu đang được thu thập: một nến mỗi ngày.
SUPPORTED_INTERVALS: list[str] = ["1d"]

# Các cột dữ liệu giá và khối lượng: mã, thời điểm, OHLC, giá điều chỉnh,
# khối lượng cùng nguồn và thời điểm nạp dữ liệu.
OHLCV_COLUMNS: list[str] = [
    "symbol",
    "timestamp",
    "open",
    "high",
    "low",
    "close",
    "adj_close",
    "volume",
    "source",
    "ingestion_time",
]

# Phân vùng lớp Bronze theo mã, năm và tháng để tổ chức dữ liệu.
BRONZE_PARTITION_COLUMNS: list[str] = ["symbol", "year", "month"]

# Các đặc trưng lớp Gold gồm biến động giá/khối lượng, trung bình động,
# chỉ báo kỹ thuật, thống kê cửa sổ trượt và giá trị trễ của các kỳ trước.
GOLD_FEATURE_COLUMNS: list[str] = [
    "return",
    "log_return",
    "price_change",
    "volume_change",
    "sma_5",
    "sma_10",
    "sma_20",
    "sma_50",
    "ema_12",
    "ema_26",
    "rsi_14",
    "macd",
    "macd_signal",
    "macd_hist",
    "bb_middle",
    "bb_upper",
    "bb_lower",
    "rolling_std_20",
    "rolling_min_20",
    "rolling_max_20",
    "volume_ma_20",
    "close_lag_1",
    "close_lag_2",
    "return_lag_1",
    "volume_lag_1",
    "market_return",
    "excess_return",
]

# Các mục tiêu dự báo cho kỳ tiếp theo: giá đóng cửa, lợi suất và hướng giá.
GOLD_TARGET_COLUMNS: list[str] = [
    "target_close_next",
    "target_return_next",
    "target_direction_next",
]

# Tập cột đầu vào được chọn cho mô hình hồi quy tuyến tính.
LINEAR_REGRESSION_FEATURES: list[str] = [
    "close",
    "volume",
    "return",
    "sma_5",
    "sma_10",
    "sma_20",
    "sma_50",
    "ema_12",
    "ema_26",
    "rsi_14",
    "macd",
    "macd_signal",
    "macd_hist",
    "bb_middle",
    "bb_upper",
    "bb_lower",
    "rolling_std_20",
    "close_lag_1",
    "close_lag_2",
    "return_lag_1",
    "volume_lag_1",
    "market_return",
    "excess_return",
]

# Tập cột đầu vào được chọn cho mô hình LSTM xử lý chuỗi thời gian.
LSTM_FEATURE_COLUMNS: list[str] = [
    "close",
    "volume",
    "return",
    "sma_20",
    "ema_12",
    "rsi_14",
    "macd",
    "bb_middle",
    "rolling_std_20",
    "market_return",
]

# Thông báo giới hạn sử dụng kết quả phân tích và dự báo.
ACADEMIC_DISCLAIMER = (
    "Kết quả phân tích và dự báo mang tính tham khảo, "
    "không phải khuyến nghị đầu tư và không cam kết lợi nhuận tương lai."
)

# Chuyển ký hiệu khoảng thời gian sang tần suất tương ứng của pandas.
# B biểu thị ngày làm việc, không tự loại trừ ngày nghỉ của sàn.
INTERVAL_TO_PANDAS_FREQ: dict[str, str] = {
    "1d": "B",
    "1h": "h",
    "15m": "15min",
    "5m": "5min",
}

# Số nến ước tính trong một năm theo khoảng thời gian, dựa trên 252 phiên.
# Các hệ số nội ngày giả định phiên giao dịch dài 6,5 giờ.
INTERVAL_BARS_PER_YEAR: dict[str, int] = {
    "1d": 252,
    "1h": 252 * 6.5,
    "15m": 252 * 26,
    "5m": 252 * 78,
}
