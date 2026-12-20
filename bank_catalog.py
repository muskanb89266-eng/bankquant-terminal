"""Searchable catalog of listed banks worldwide, grouped by country.

Used by the UI dropdowns so users can pick a bank by NAME instead of typing the
full Yahoo Finance ticker. To add a bank, append ("TICKER", "Bank name") to the
right country list below. Yahoo suffixes: .NS/.BO India, .L London, .T Tokyo,
.HK Hong Kong, .SS/.SZ China, .SI Singapore, .AX Australia, .TO Toronto,
.PA Paris, .DE Xetra, .MI Milan, .MC Madrid, .AS Amsterdam, .SW Swiss, .SA Brazil,
.JO Johannesburg, .SR Saudi.
"""
from __future__ import annotations

from typing import Dict, List, Tuple

# region code -> (country name, flag, [(ticker, bank name), ...])
CATALOG: Dict[str, Tuple[str, str, List[Tuple[str, str]]]] = {
    "IN": ("India", "🇮🇳", [
        ("HDFCBANK.NS", "HDFC Bank"), ("ICICIBANK.NS", "ICICI Bank"),
        ("SBIN.NS", "State Bank of India"), ("KOTAKBANK.NS", "Kotak Mahindra Bank"),
        ("AXISBANK.NS", "Axis Bank"), ("INDUSINDBK.NS", "IndusInd Bank"),
        ("BANKBARODA.NS", "Bank of Baroda"), ("PNB.NS", "Punjab National Bank"),
        ("CANBK.NS", "Canara Bank"), ("UNIONBANK.NS", "Union Bank of India"),
        ("IDFCFIRSTB.NS", "IDFC First Bank"), ("FEDERALBNK.NS", "Federal Bank"),
        ("YESBANK.NS", "Yes Bank"), ("BANDHANBNK.NS", "Bandhan Bank"),
        ("AUBANK.NS", "AU Small Finance Bank"), ("BANKINDIA.NS", "Bank of India"),
        ("INDIANB.NS", "Indian Bank"), ("IOB.NS", "Indian Overseas Bank"),
        ("IDBI.NS", "IDBI Bank"), ("RBLBANK.NS", "RBL Bank"),
        ("CUB.NS", "City Union Bank"), ("KARURVYSYA.NS", "Karur Vysya Bank"),
        ("SOUTHBANK.NS", "South Indian Bank"), ("UCOBANK.NS", "UCO Bank"),
        ("MAHABANK.NS", "Bank of Maharashtra"), ("CENTRALBK.NS", "Central Bank of India"),
        ("DCBBANK.NS", "DCB Bank"), ("UJJIVANSFB.NS", "Ujjivan Small Finance Bank"),
        ("EQUITASBNK.NS", "Equitas Small Finance Bank"),
        ("^NSEBANK", "Nifty Bank Index"),
    ]),
    "US": ("United States", "🇺🇸", [
        ("JPM", "JPMorgan Chase"), ("BAC", "Bank of America"), ("WFC", "Wells Fargo"),
        ("C", "Citigroup"), ("GS", "Goldman Sachs"), ("MS", "Morgan Stanley"),
        ("USB", "U.S. Bancorp"), ("PNC", "PNC Financial Services"),
        ("TFC", "Truist Financial"), ("COF", "Capital One Financial"),
        ("SCHW", "Charles Schwab"), ("BK", "Bank of New York Mellon"),
        ("STT", "State Street"), ("FITB", "Fifth Third Bancorp"),
        ("RF", "Regions Financial"), ("KEY", "KeyCorp"), ("HBAN", "Huntington Bancshares"),
        ("CFG", "Citizens Financial Group"), ("MTB", "M&T Bank"), ("ALLY", "Ally Financial"),
        ("XLF", "Financial Select Sector ETF (XLF)"), ("KBE", "SPDR S&P Bank ETF (KBE)"),
        ("KRE", "SPDR S&P Regional Banking ETF (KRE)"),
    ]),
    "GB": ("United Kingdom", "🇬🇧", [
        ("HSBA.L", "HSBC Holdings"), ("BARC.L", "Barclays"), ("LLOY.L", "Lloyds Banking Group"),
        ("NWG.L", "NatWest Group"), ("STAN.L", "Standard Chartered"),
        ("MTRO.L", "Metro Bank"), ("OSB.L", "OSB Group"), ("CBG.L", "Close Brothers Group"),
    ]),
    "EU": ("Europe (Eurozone)", "🇪🇺", [
        ("BNP.PA", "BNP Paribas"), ("GLE.PA", "Societe Generale"), ("ACA.PA", "Credit Agricole"),
        ("SAN.MC", "Banco Santander"), ("BBVA.MC", "BBVA"), ("INGA.AS", "ING Groep"),
        ("DBK.DE", "Deutsche Bank"), ("CBK.DE", "Commerzbank"),
        ("UCG.MI", "UniCredit"), ("ISP.MI", "Intesa Sanpaolo"),
    ]),
    "CH": ("Switzerland", "🇨🇭", [
        ("UBSG.SW", "UBS Group"), ("BAER.SW", "Julius Baer"), ("BCVN.SW", "Banque Cantonale Vaudoise"),
        ("EFGN.SW", "EFG International"), ("CMBN.SW", "Cembra Money Bank"),
    ]),
    "JP": ("Japan", "🇯🇵", [
        ("8306.T", "Mitsubishi UFJ Financial (MUFG)"), ("8316.T", "Sumitomo Mitsui Financial (SMFG)"),
        ("8411.T", "Mizuho Financial Group"), ("8308.T", "Resona Holdings"),
        ("8309.T", "Sumitomo Mitsui Trust Group"), ("7186.T", "Concordia Financial Group"),
        ("8331.T", "Chiba Bank"), ("8354.T", "Fukuoka Financial Group"),
    ]),
    "HK": ("Hong Kong", "🇭🇰", [
        ("0939.HK", "China Construction Bank"), ("1398.HK", "ICBC"), ("3988.HK", "Bank of China"),
        ("1288.HK", "Agricultural Bank of China"), ("3968.HK", "China Merchants Bank"),
        ("0005.HK", "HSBC Holdings (HK)"), ("0011.HK", "Hang Seng Bank"),
        ("2388.HK", "BOC Hong Kong Holdings"),
    ]),
    "CN": ("China (Mainland)", "🇨🇳", [
        ("601398.SS", "ICBC (A-share)"), ("601939.SS", "China Construction Bank (A-share)"),
        ("601288.SS", "Agricultural Bank of China (A-share)"), ("601988.SS", "Bank of China (A-share)"),
        ("600036.SS", "China Merchants Bank (A-share)"), ("601166.SS", "Industrial Bank"),
        ("600000.SS", "Shanghai Pudong Development Bank"), ("000001.SZ", "Ping An Bank"),
    ]),
    "SG": ("Singapore", "🇸🇬", [
        ("D05.SI", "DBS Group"), ("O39.SI", "OCBC"), ("U11.SI", "UOB"),
    ]),
    "AU": ("Australia", "🇦🇺", [
        ("CBA.AX", "Commonwealth Bank"), ("NAB.AX", "National Australia Bank"),
        ("WBC.AX", "Westpac"), ("ANZ.AX", "ANZ Group"), ("MQG.AX", "Macquarie Group"),
        ("BOQ.AX", "Bank of Queensland"), ("BEN.AX", "Bendigo and Adelaide Bank"),
    ]),
    "CA": ("Canada", "🇨🇦", [
        ("RY.TO", "Royal Bank of Canada"), ("TD.TO", "Toronto-Dominion Bank"),
        ("BMO.TO", "Bank of Montreal"), ("BNS.TO", "Bank of Nova Scotia (Scotiabank)"),
        ("CM.TO", "CIBC"), ("NA.TO", "National Bank of Canada"),
    ]),
    "BR": ("Brazil", "🇧🇷", [
        ("ITUB4.SA", "Itau Unibanco"), ("BBDC4.SA", "Banco Bradesco"),
        ("BBAS3.SA", "Banco do Brasil"), ("SANB11.SA", "Banco Santander Brasil"),
        ("BPAC11.SA", "BTG Pactual"),
    ]),
    "ZA": ("South Africa", "🇿🇦", [
        ("SBK.JO", "Standard Bank Group"), ("FSR.JO", "FirstRand"), ("ABG.JO", "Absa Group"),
        ("NED.JO", "Nedbank Group"), ("CPI.JO", "Capitec Bank"),
    ]),
    "ME": ("Middle East", "🇦🇪", [
        ("1120.SR", "Al Rajhi Bank"), ("1180.SR", "Saudi National Bank"), ("1010.SR", "Riyad Bank"),
        ("FAB.AE", "First Abu Dhabi Bank"), ("QNBK.QA", "Qatar National Bank"),
    ]),
}

ALL_REGIONS = "All regions"
REGION_NAMES = {code: f"{flag} {name}" for code, (name, flag, _) in CATALOG.items()}

# symbol -> display label, e.g. "🇮🇳 HDFC Bank  (HDFCBANK.NS)  ·  India"
SYMBOL_TO_LABEL: Dict[str, str] = {}
LABEL_TO_SYMBOL: Dict[str, str] = {}
SYMBOL_TO_REGION: Dict[str, str] = {}
for _code, (_country, _flag, _items) in CATALOG.items():
    for _sym, _name in _items:
        if _sym in SYMBOL_TO_LABEL:  # keep first occurrence if a ticker repeats
            continue
        _label = f"{_flag} {_name}  ({_sym})  ·  {_country}"
        SYMBOL_TO_LABEL[_sym] = _label
        LABEL_TO_SYMBOL[_label] = _sym
        SYMBOL_TO_REGION[_sym] = _code

ALL_LABELS: List[str] = list(LABEL_TO_SYMBOL.keys())


def region_options() -> List[str]:
    """Dropdown entries for the region filter: 'All regions' + one per country."""
    return [ALL_REGIONS] + [REGION_NAMES[c] for c in CATALOG]


def labels_for_region(region_display: str) -> List[str]:
    """Bank labels for a region display name from region_options()."""
    if region_display == ALL_REGIONS:
        return ALL_LABELS
    for code, disp in REGION_NAMES.items():
        if disp == region_display:
            return [SYMBOL_TO_LABEL[s] for s, _ in CATALOG[code][2] if SYMBOL_TO_LABEL.get(s)]
    return ALL_LABELS


def label_for(symbol: str) -> str:
    """Display label for a ticker (or the ticker itself if it is not in the catalog)."""
    return SYMBOL_TO_LABEL.get((symbol or "").upper(), (symbol or "").upper())


def to_symbol(value: str) -> str:
    """Turn a dropdown value (catalog label OR a custom typed ticker) into a ticker."""
    value = (value or "").strip()
    if value in LABEL_TO_SYMBOL:
        return LABEL_TO_SYMBOL[value]
    return value.upper()
