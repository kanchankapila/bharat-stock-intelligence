// Comprehensive NSE Stock List with Metadata
// This file contains all major NSE listed stocks with sector and industry information

export interface NSEStock {
  symbol: string;
  name: string;
  sector: string;
  industry: string;
  isin: string;
  listing_date?: string;
}

const nseStocksSeedData: NSEStock[] = [
  {
    "symbol": "20MICRONS",
    "name": "20 Microns Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE144J01027",
    "listing_date": "2008-10-06"
  },
  {
    "symbol": "21STCENMGM",
    "name": "21st Century Management Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE253B01015",
    "listing_date": "1995-05-03"
  },
  {
    "symbol": "360ONE",
    "name": "360 ONE WAM LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE466L01038",
    "listing_date": "2019-09-19"
  },
  {
    "symbol": "3BBLACKBIO",
    "name": "3B Blackbio Dx Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE994E01018",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "3IINFOLTD",
    "name": "3i Infotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE748C01038",
    "listing_date": "2021-10-22"
  },
  {
    "symbol": "3MINDIA",
    "name": "3M India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE470A01017",
    "listing_date": "2004-08-13"
  },
  {
    "symbol": "3PLAND",
    "name": "3P Land Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE105C01023",
    "listing_date": "1995-07-19"
  },
  {
    "symbol": "5PAISA",
    "name": "5Paisa Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE618L01018",
    "listing_date": "2017-11-16"
  },
  {
    "symbol": "63MOONS",
    "name": "63 moons technologies limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE111B01023",
    "listing_date": "2005-06-20"
  },
  {
    "symbol": "A2ZINFRA",
    "name": "A2Z Infra Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE619I01012",
    "listing_date": "2010-12-23"
  },
  {
    "symbol": "AAATECH",
    "name": "AAA Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0D0U01013",
    "listing_date": "2022-11-28"
  },
  {
    "symbol": "AADHARHFC",
    "name": "Aadhar Housing Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE883F01010",
    "listing_date": "2024-05-15"
  },
  {
    "symbol": "AAKASH",
    "name": "Aakash Exploration Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE087Z01024",
    "listing_date": "2020-09-29"
  },
  {
    "symbol": "AAREYDRUGS",
    "name": "Aarey Drugs & Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE198H01019",
    "listing_date": "2021-08-06"
  },
  {
    "symbol": "AARNAV",
    "name": "Aarnav Fashions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE750R01016",
    "listing_date": "2026-02-25"
  },
  {
    "symbol": "AARON",
    "name": "Aaron Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE721Z01010",
    "listing_date": "2020-11-06"
  },
  {
    "symbol": "AARTECH",
    "name": "Aartech Solonics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01C001026",
    "listing_date": "2023-07-10"
  },
  {
    "symbol": "AARTIDRUGS",
    "name": "Aarti Drugs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE767A01016",
    "listing_date": "2003-09-19"
  },
  {
    "symbol": "AARTIIND",
    "name": "Aarti Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE769A01020",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "AARTIPHARM",
    "name": "Aarti Pharmalabs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LRU01027",
    "listing_date": "2023-01-30"
  },
  {
    "symbol": "AARTISURF",
    "name": "Aarti Surfactants Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE09EO01013",
    "listing_date": "2020-07-14"
  },
  {
    "symbol": "AARVI",
    "name": "Aarvi Encon Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE754X01016",
    "listing_date": "2020-06-24"
  },
  {
    "symbol": "AAVAS",
    "name": "Aavas Financiers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE216P01012",
    "listing_date": "2018-10-08"
  },
  {
    "symbol": "ABAN",
    "name": "Aban Offshore Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE421A01028",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "ABANSENT",
    "name": "Abans Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE365O01028",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ABB",
    "name": "ABB India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE117A01022",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "ABBOTINDIA",
    "name": "Abbott India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE358A01014",
    "listing_date": "2010-01-08"
  },
  {
    "symbol": "ABCAPITAL",
    "name": "Aditya Birla Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE674K01013",
    "listing_date": "2017-09-01"
  },
  {
    "symbol": "ABCIND",
    "name": "ABC Industries India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE08PH01015",
    "listing_date": "2025-09-24"
  },
  {
    "symbol": "ABDL",
    "name": "Allied Blenders and Distillers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE552Z01027",
    "listing_date": "2024-07-02"
  },
  {
    "symbol": "ABFRL",
    "name": "Aditya Birla Fashion and Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE647O01011",
    "listing_date": "2013-07-17"
  },
  {
    "symbol": "ABINFRA",
    "name": "A B Infrabuild Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00YB01025",
    "listing_date": "2024-11-08"
  },
  {
    "symbol": "ABLBL",
    "name": "Aditya Birla Lifestyle Brands Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE14LE01019",
    "listing_date": "2025-06-23"
  },
  {
    "symbol": "ABMINTLLTD",
    "name": "ABM International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE251C01025",
    "listing_date": "2021-09-09"
  },
  {
    "symbol": "ABMKNO",
    "name": "ABM Knowledgeware Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE850B01026",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ABREL",
    "name": "Aditya Birla Real Estate Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE055A01016",
    "listing_date": "2003-06-27"
  },
  {
    "symbol": "ABSLAMC",
    "name": "Aditya Birla Sun Life AMC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE404A01024",
    "listing_date": "2021-10-11"
  },
  {
    "symbol": "ACC",
    "name": "ACC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE012A01025",
    "listing_date": "1996-11-20"
  },
  {
    "symbol": "ACCELYA",
    "name": "Accelya Solutions India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE793A01012",
    "listing_date": "1999-12-01"
  },
  {
    "symbol": "ACCURACY",
    "name": "Accuracy Shipping Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE648Z01023",
    "listing_date": "2020-12-11"
  },
  {
    "symbol": "ACE",
    "name": "Action Construction Equipment Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE731H01025",
    "listing_date": "2006-09-26"
  },
  {
    "symbol": "ACEINTEG",
    "name": "Ace Integrated Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE543V01017",
    "listing_date": "2022-11-04"
  },
  {
    "symbol": "ACI",
    "name": "Archean Chemical Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE128X01021",
    "listing_date": "2022-11-21"
  },
  {
    "symbol": "ACL",
    "name": "Andhra Cements Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE666E01020",
    "listing_date": "2023-05-10"
  },
  {
    "symbol": "ACMESOLAR",
    "name": "Acme Solar Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE622W01025",
    "listing_date": "2024-11-13"
  },
  {
    "symbol": "ACSTECH",
    "name": "ACS Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE366C01021",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ACUTAAS",
    "name": "Acutaas Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00FF01025",
    "listing_date": "2021-09-14"
  },
  {
    "symbol": "ADANIENSOL",
    "name": "Adani Energy Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE931S01010",
    "listing_date": "2015-07-31"
  },
  {
    "symbol": "ADANIENT",
    "name": "Adani Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE423A01024",
    "listing_date": "1997-06-04"
  },
  {
    "symbol": "ADANIGREEN",
    "name": "Adani Green Energy Limited",
    "sector": "Energy",
    "industry": "Renewable Energy",
    "isin": "INE364U01010",
    "listing_date": "2018-06-21"
  },
  {
    "symbol": "ADANIPORTS",
    "name": "Adani Ports and Special Economic Zone Limited",
    "sector": "Industrials",
    "industry": "Ports & Services",
    "isin": "INE742F01042",
    "listing_date": "1998-01-26"
  },
  {
    "symbol": "ADANIPOWER",
    "name": "Adani Power Limited",
    "sector": "Energy",
    "industry": "Power Generation",
    "isin": "INE814H01029",
    "listing_date": "2009-01-22"
  },
  {
    "symbol": "ADFFOODS",
    "name": "ADF Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE982B01027",
    "listing_date": "2010-09-15"
  },
  {
    "symbol": "ADL",
    "name": "Archidply Decor Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CHO01012",
    "listing_date": "2020-10-01"
  },
  {
    "symbol": "ADOR",
    "name": "Ador Welding Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE045A01017",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "ADROITINFO",
    "name": "Adroit Infotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE737B01033",
    "listing_date": "1997-08-13"
  },
  {
    "symbol": "ADSL",
    "name": "Allied Digital Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE102I01027",
    "listing_date": "2007-07-25"
  },
  {
    "symbol": "ADVAIT",
    "name": "Advait Energy Transitions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0ALI01010",
    "listing_date": "2026-01-20"
  },
  {
    "symbol": "ADVANCE",
    "name": "Advance Agrolife Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1B0W01010",
    "listing_date": "2025-10-08"
  },
  {
    "symbol": "ADVANIHOTR",
    "name": "Advani Hotels & Resorts (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE199C01026",
    "listing_date": "2007-06-25"
  },
  {
    "symbol": "ADVENTHTL",
    "name": "Advent Hotels International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE28GN01010",
    "listing_date": "2025-11-13"
  },
  {
    "symbol": "ADVENZYMES",
    "name": "Advanced Enzyme Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE837H01020",
    "listing_date": "2016-08-01"
  },
  {
    "symbol": "AEGISLOG",
    "name": "Aegis Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE208C01025",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "AEGISVOPAK",
    "name": "Aegis Vopak Terminals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0INX01018",
    "listing_date": "2025-06-02"
  },
  {
    "symbol": "AEPL",
    "name": "Artemis Electricals and Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE757T01025",
    "listing_date": "2026-03-12"
  },
  {
    "symbol": "AEQUS",
    "name": "Aequs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE947N01017",
    "listing_date": "2025-12-10"
  },
  {
    "symbol": "AEROENTER",
    "name": "Aeroflex Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE065D01027",
    "listing_date": "2022-11-21"
  },
  {
    "symbol": "AEROFLEX",
    "name": "Aeroflex Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE024001021",
    "listing_date": "2023-08-31"
  },
  {
    "symbol": "AERONEU",
    "name": "Aeroflex Neu Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE035801013",
    "listing_date": "2023-01-12"
  },
  {
    "symbol": "AETHER",
    "name": "Aether Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0BWX01014",
    "listing_date": "2022-06-03"
  },
  {
    "symbol": "AFCONS",
    "name": "Afcons Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE101I01011",
    "listing_date": "2024-11-04"
  },
  {
    "symbol": "AFFLE",
    "name": "Affle 3i Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00WC01027",
    "listing_date": "2019-08-08"
  },
  {
    "symbol": "AFFORDABLE",
    "name": "Affordable Robotic & Automation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE692Z01013",
    "listing_date": "2024-10-23"
  },
  {
    "symbol": "AFIL",
    "name": "Akme Fintrade (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE916Y01027",
    "listing_date": "2024-06-26"
  },
  {
    "symbol": "AFSL",
    "name": "Abans Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00ZE01026",
    "listing_date": "2022-12-23"
  },
  {
    "symbol": "AGARIND",
    "name": "Agarwal Industrial Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE204E01012",
    "listing_date": "2014-05-26"
  },
  {
    "symbol": "AGARWALEYE",
    "name": "Dr. Agarwal's Health Care Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE943P01029",
    "listing_date": "2025-02-04"
  },
  {
    "symbol": "AGI",
    "name": "AGI Greenpac Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE415A01038",
    "listing_date": "2000-05-31"
  },
  {
    "symbol": "AGIIL",
    "name": "Agi Infra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE976R01033",
    "listing_date": "2024-07-15"
  },
  {
    "symbol": "AGRITECH",
    "name": "Agri-Tech (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE449G01018",
    "listing_date": "2014-01-28"
  },
  {
    "symbol": "AGROPHOS",
    "name": "Agro Phos India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE740V01019",
    "listing_date": "2019-03-08"
  },
  {
    "symbol": "AHCL",
    "name": "Anlon Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0Y8W01025",
    "listing_date": "2025-09-03"
  },
  {
    "symbol": "AHLADA",
    "name": "Ahlada Engineers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00PV01013",
    "listing_date": "2021-01-28"
  },
  {
    "symbol": "AHLEAST",
    "name": "Asian Hotels (East) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE926K01017",
    "listing_date": "2010-08-11"
  },
  {
    "symbol": "AHLUCONT",
    "name": "Ahluwalia Contracts (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE758C01029",
    "listing_date": "2009-12-14"
  },
  {
    "symbol": "AHLWEST",
    "name": "Asian Hotels (West) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE915K01010",
    "listing_date": "2010-08-05"
  },
  {
    "symbol": "AIAENG",
    "name": "AIA Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE212H01026",
    "listing_date": "2005-12-14"
  },
  {
    "symbol": "AIIL",
    "name": "Authum Investment & Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE206F01022",
    "listing_date": "2024-04-23"
  },
  {
    "symbol": "AIRAN",
    "name": "Airan Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE645W01026",
    "listing_date": "2019-05-03"
  },
  {
    "symbol": "AIROLAM",
    "name": "Airo Lam limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE801L01010",
    "listing_date": "2021-10-13"
  },
  {
    "symbol": "AJANTPHARM",
    "name": "Ajanta Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE031B01049",
    "listing_date": "2000-05-29"
  },
  {
    "symbol": "AJAXENGG",
    "name": "Ajax Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE274Y01021",
    "listing_date": "2025-02-17"
  },
  {
    "symbol": "AJMERA",
    "name": "Ajmera Realty & Infra India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE298G01035",
    "listing_date": "2009-06-16"
  },
  {
    "symbol": "AJOONI",
    "name": "Ajooni Biotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE820Y01021",
    "listing_date": "2021-05-07"
  },
  {
    "symbol": "AKASH",
    "name": "Akash Infra-Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE737W01013",
    "listing_date": "2019-10-11"
  },
  {
    "symbol": "AKCAPIT",
    "name": "AK Capital Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE701G01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "AKG",
    "name": "Akg Exim Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00Y801016",
    "listing_date": "2021-02-16"
  },
  {
    "symbol": "AKI",
    "name": "AKI India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE642Z01026",
    "listing_date": "2023-04-06"
  },
  {
    "symbol": "AKSHAR",
    "name": "Akshar Spintex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE256Z01025",
    "listing_date": "2022-05-23"
  },
  {
    "symbol": "AKSHARCHEM",
    "name": "AksharChem India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE542B01011",
    "listing_date": "2017-03-28"
  },
  {
    "symbol": "AKSHOPTFBR",
    "name": "Aksh Optifibre Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE523B01011",
    "listing_date": "2000-08-18"
  },
  {
    "symbol": "AKUMS",
    "name": "Akums Drugs and Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE09XN01023",
    "listing_date": "2024-08-06"
  },
  {
    "symbol": "ALANKIT",
    "name": "Alankit Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE914E01040",
    "listing_date": "2015-06-30"
  },
  {
    "symbol": "ALBERTDAVD",
    "name": "Albert David Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE155C01010",
    "listing_date": "2016-06-14"
  },
  {
    "symbol": "ALEMBICLTD",
    "name": "Alembic Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE426A01027",
    "listing_date": "1999-09-22"
  },
  {
    "symbol": "ALGOQUANT",
    "name": "Algoquant Fintech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE598D01035",
    "listing_date": "2026-01-06"
  },
  {
    "symbol": "ALICON",
    "name": "Alicon Castalloy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE062D01024",
    "listing_date": "2006-09-29"
  },
  {
    "symbol": "ALIVUS",
    "name": "Alivus Life Sciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03Q201024",
    "listing_date": "2021-08-06"
  },
  {
    "symbol": "ALKALI",
    "name": "Alkali Metals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE773I01017",
    "listing_date": "2008-11-06"
  },
  {
    "symbol": "ALKEM",
    "name": "Alkem Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE540L01014",
    "listing_date": "2015-12-23"
  },
  {
    "symbol": "ALKYLAMINE",
    "name": "Alkyl Amines Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE150B01039",
    "listing_date": "2007-11-26"
  },
  {
    "symbol": "ALLCARGO",
    "name": "Allcargo Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE418H01029",
    "listing_date": "2006-06-23"
  },
  {
    "symbol": "ALLDIGI",
    "name": "Alldigi Tech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE835G01018",
    "listing_date": "2005-05-09"
  },
  {
    "symbol": "ALLTIME",
    "name": "All Time Plastics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0GV601021",
    "listing_date": "2025-08-14"
  },
  {
    "symbol": "ALMONDZ",
    "name": "Almondz Global Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE326B01035",
    "listing_date": "2008-06-16"
  },
  {
    "symbol": "ALOKINDS",
    "name": "Alok Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE270A01029",
    "listing_date": "2020-02-19"
  },
  {
    "symbol": "ALPA",
    "name": "Alpa Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE385I01010",
    "listing_date": "2007-08-06"
  },
  {
    "symbol": "ALPHAGEO",
    "name": "Alphageo (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE137C01018",
    "listing_date": "2007-05-11"
  },
  {
    "symbol": "AMAGI",
    "name": "Amagi Media Labs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE121R01077",
    "listing_date": "2026-01-21"
  },
  {
    "symbol": "AMANTA",
    "name": "Amanta Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE084K01015",
    "listing_date": "2025-09-09"
  },
  {
    "symbol": "AMBALALSA",
    "name": "Ambalal Sarabhai Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE432A01017",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "AMBER",
    "name": "Amber Enterprises India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE371P01015",
    "listing_date": "2018-01-30"
  },
  {
    "symbol": "AMBICAAGAR",
    "name": "Ambica Agarbathies & Aroma industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE792B01012",
    "listing_date": "2004-06-29"
  },
  {
    "symbol": "AMBIKCO",
    "name": "Ambika Cotton Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE540G01014",
    "listing_date": "2008-01-29"
  },
  {
    "symbol": "AMBUJACEM",
    "name": "Ambuja Cements Limited",
    "sector": "Materials",
    "industry": "Cement",
    "isin": "INE079A01024",
    "listing_date": "1994-11-11"
  },
  {
    "symbol": "AMDIND",
    "name": "AMD Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE005I01014",
    "listing_date": "2007-03-19"
  },
  {
    "symbol": "AEROPLANE",
    "name": "Amir Chand Jagdish Kumar (Exports) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE05TO01019",
    "listing_date": "2026-04-02"
  },
  {
    "symbol": "AMJLAND",
    "name": "Amj Land Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE606A01024",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "AMNPLST",
    "name": "Amines & Plasticizers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE275D01022",
    "listing_date": "2023-11-10"
  },
  {
    "symbol": "AMRUTANJAN",
    "name": "Amrutanjan Health Care Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE098F01031",
    "listing_date": "2015-01-02"
  },
  {
    "symbol": "ANANDRATHI",
    "name": "Anand Rathi Wealth Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE463V01026",
    "listing_date": "2021-12-14"
  },
  {
    "symbol": "ANANTRAJ",
    "name": "Anant Raj Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE242C01024",
    "listing_date": "2006-09-27"
  },
  {
    "symbol": "ANDHRAPAP",
    "name": "ANDHRA PAPER LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE435A01051",
    "listing_date": "2004-05-13"
  },
  {
    "symbol": "ANDHRSUGAR",
    "name": "The Andhra Sugars Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE715B01021",
    "listing_date": "1995-11-01"
  },
  {
    "symbol": "ANGELONE",
    "name": "Angel One Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE732I01021",
    "listing_date": "2020-10-05"
  },
  {
    "symbol": "ANIKINDS",
    "name": "Anik Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE087B01017",
    "listing_date": "2008-05-21"
  },
  {
    "symbol": "ANMOL",
    "name": "Anmol India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02AR01019",
    "listing_date": "2021-06-04"
  },
  {
    "symbol": "ANTELOPUS",
    "name": "Antelopus Selan Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE818A01017",
    "listing_date": "2006-09-26"
  },
  {
    "symbol": "ANTGRAPHIC",
    "name": "Antarctica Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE414B01021",
    "listing_date": "1997-12-31"
  },
  {
    "symbol": "ANTHEM",
    "name": "Anthem Biosciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CZ201020",
    "listing_date": "2025-07-21"
  },
  {
    "symbol": "ANUHPHR",
    "name": "Anuh Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE489G01022",
    "listing_date": "2024-12-20"
  },
  {
    "symbol": "ANUP",
    "name": "The Anup Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE294Z01018",
    "listing_date": "2019-03-01"
  },
  {
    "symbol": "ANURAS",
    "name": "Anupam Rasayan India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE930P01018",
    "listing_date": "2021-03-24"
  },
  {
    "symbol": "APARINDS",
    "name": "Apar Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE372A01015",
    "listing_date": "2004-07-12"
  },
  {
    "symbol": "APCL",
    "name": "Anjani Portland Cement Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE071F01012",
    "listing_date": "2017-04-10"
  },
  {
    "symbol": "APCOTEXIND",
    "name": "Apcotex Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE116A01032",
    "listing_date": "1995-09-06"
  },
  {
    "symbol": "APEX",
    "name": "Apex Frozen Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE346W01013",
    "listing_date": "2017-09-04"
  },
  {
    "symbol": "APLAPOLLO",
    "name": "APL Apollo Tubes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE702C01027",
    "listing_date": "2011-12-14"
  },
  {
    "symbol": "APLLTD",
    "name": "Alembic Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE901L01018",
    "listing_date": "2011-09-20"
  },
  {
    "symbol": "APOLLO",
    "name": "Apollo Micro Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE713T01028",
    "listing_date": "2018-01-22"
  },
  {
    "symbol": "APOLLOHOSP",
    "name": "Apollo Hospitals Enterprise Limited",
    "sector": "Healthcare",
    "industry": "Healthcare Services",
    "isin": "INE437A01024",
    "listing_date": "1992-01-07"
  },
  {
    "symbol": "APOLLOPIPE",
    "name": "Apollo Pipes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE126J01016",
    "listing_date": "2019-11-11"
  },
  {
    "symbol": "APOLLOTYRE",
    "name": "Apollo Tyres Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE438A01022",
    "listing_date": "1995-05-31"
  },
  {
    "symbol": "APOLSINHOT",
    "name": "Apollo Sindoori Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE451F01024",
    "listing_date": "2015-01-28"
  },
  {
    "symbol": "APTECHT",
    "name": "Aptech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE266F01018",
    "listing_date": "2002-09-27"
  },
  {
    "symbol": "APTUS",
    "name": "Aptus Value Housing Finance India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE852O01025",
    "listing_date": "2021-08-24"
  },
  {
    "symbol": "AQYLON",
    "name": "Aqylon Nexus Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE416A01051",
    "listing_date": "2024-04-01"
  },
  {
    "symbol": "ARCHIDPLY",
    "name": "Archidply Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE877I01016",
    "listing_date": "2008-07-04"
  },
  {
    "symbol": "ARCHIES",
    "name": "Archies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE731A01020",
    "listing_date": "1998-09-02"
  },
  {
    "symbol": "ARE&M",
    "name": "Amara Raja Energy & Mobility Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE885A01032",
    "listing_date": "2003-09-05"
  },
  {
    "symbol": "ARENTERP",
    "name": "Rajdarshan Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE610C01014",
    "listing_date": "1995-10-18"
  },
  {
    "symbol": "ARFIN",
    "name": "Arfin India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE784R01023",
    "listing_date": "2025-07-22"
  },
  {
    "symbol": "ARIES",
    "name": "Aries Agro Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE298I01015",
    "listing_date": "2008-01-11"
  },
  {
    "symbol": "ARIHANT",
    "name": "Arihant Foundations & Housing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE413D01011",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ARIHANTCAP",
    "name": "Arihant Capital Markets Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE420B01036",
    "listing_date": "2021-06-15"
  },
  {
    "symbol": "ARIHANTSUP",
    "name": "Arihant Superstructures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE643K01018",
    "listing_date": "2017-03-28"
  },
  {
    "symbol": "ARIS",
    "name": "Arisinfra Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0H9P01028",
    "listing_date": "2025-06-25"
  },
  {
    "symbol": "ARKADE",
    "name": "Arkade Developers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0QRL01017",
    "listing_date": "2024-09-24"
  },
  {
    "symbol": "ARMANFIN",
    "name": "Arman Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE109C01017",
    "listing_date": "2016-06-14"
  },
  {
    "symbol": "AROGRANITE",
    "name": "Aro Granite Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE210C01013",
    "listing_date": "2007-04-24"
  },
  {
    "symbol": "ARROWGREEN",
    "name": "Arrow Greentech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE570D01018",
    "listing_date": "2015-05-21"
  },
  {
    "symbol": "ARSSBL",
    "name": "Anand Rathi Share and Stock Brokers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE549H01021",
    "listing_date": "2025-09-30"
  },
  {
    "symbol": "ARTEMISMED",
    "name": "Artemis Medicare Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE025R01021",
    "listing_date": "2020-01-23"
  },
  {
    "symbol": "ARTNIRMAN",
    "name": "Art Nirman Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE738V01013",
    "listing_date": "2021-10-18"
  },
  {
    "symbol": "ARVEE",
    "name": "Arvee Laboratories (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE006Z01016",
    "listing_date": "2021-03-22"
  },
  {
    "symbol": "ARVIND",
    "name": "Arvind Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE034A01011",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "ARVINDFASN",
    "name": "Arvind Fashions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE955V01021",
    "listing_date": "2019-03-08"
  },
  {
    "symbol": "ARVSMART",
    "name": "Arvind SmartSpaces Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE034S01021",
    "listing_date": "2015-08-26"
  },
  {
    "symbol": "ASAHIINDIA",
    "name": "Asahi India Glass Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE439A01020",
    "listing_date": "1998-03-18"
  },
  {
    "symbol": "ASAHISONG",
    "name": "Asahi Songwon Colors Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE228I01012",
    "listing_date": "2011-08-29"
  },
  {
    "symbol": "ASAL",
    "name": "Automotive Stampings and Assemblies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE900C01027",
    "listing_date": "2002-03-12"
  },
  {
    "symbol": "ASALCBR",
    "name": "Associated Alcohols & Breweries Ltd.",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE073G01016",
    "listing_date": "2020-02-12"
  },
  {
    "symbol": "ASHAPURMIN",
    "name": "Ashapura Minechem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE348A01023",
    "listing_date": "1995-09-20"
  },
  {
    "symbol": "ASHIANA",
    "name": "Ashiana Housing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE365D01021",
    "listing_date": "2011-06-29"
  },
  {
    "symbol": "ASHIKAG",
    "name": "Ashika Global Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE094B01013",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ASHIMASYN",
    "name": "Ashima Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE440A01010",
    "listing_date": "1995-07-27"
  },
  {
    "symbol": "ASHOKA",
    "name": "Ashoka Buildcon Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE442H01029",
    "listing_date": "2010-10-14"
  },
  {
    "symbol": "ASHOKAMET",
    "name": "Ashoka Metcast Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE760Y01011",
    "listing_date": "2023-06-27"
  },
  {
    "symbol": "ASHOKLEY",
    "name": "Ashok Leyland Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automobiles",
    "isin": "INE208A01029",
    "listing_date": "1994-12-09"
  },
  {
    "symbol": "ASIANENE",
    "name": "Asian Energy Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE276G01015",
    "listing_date": "2021-12-09"
  },
  {
    "symbol": "ASIANHOTNR",
    "name": "Asian Hotels (North) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE363A01022",
    "listing_date": "2010-04-07"
  },
  {
    "symbol": "ASIANPAINT",
    "name": "Asian Paints Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE021A01026",
    "listing_date": "1995-05-31"
  },
  {
    "symbol": "ASIANTILES",
    "name": "Asian Granito India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE022I01019",
    "listing_date": "2007-08-23"
  },
  {
    "symbol": "ASKAUTOLTD",
    "name": "ASK Automotive Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE491J01022",
    "listing_date": "2023-11-15"
  },
  {
    "symbol": "ASMS",
    "name": "Bartronics India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE855F01042",
    "listing_date": "2023-02-09"
  },
  {
    "symbol": "ASPINWALL",
    "name": "Aspinwall and Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE991I01015",
    "listing_date": "2016-06-14"
  },
  {
    "symbol": "ASTAR",
    "name": "Asian Star Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE194D01017",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ASTEC",
    "name": "Astec LifeSciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE563J01010",
    "listing_date": "2009-11-25"
  },
  {
    "symbol": "ASTERDM",
    "name": "Aster DM Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE914M01019",
    "listing_date": "2018-02-26"
  },
  {
    "symbol": "ASTRAL",
    "name": "Astral Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE006I01046",
    "listing_date": "2007-03-20"
  },
  {
    "symbol": "ASTRAMICRO",
    "name": "Astra Microwave Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE386C01029",
    "listing_date": "2004-11-01"
  },
  {
    "symbol": "ASTRAZEN",
    "name": "AstraZeneca Pharma India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE203A01020",
    "listing_date": "2001-05-04"
  },
  {
    "symbol": "ASTRON",
    "name": "Astron Paper & Board Mill Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE646X01014",
    "listing_date": "2017-12-29"
  },
  {
    "symbol": "ATALREAL",
    "name": "Atal Realtech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0ALR01029",
    "listing_date": "2023-05-12"
  },
  {
    "symbol": "ATAM",
    "name": "Atam Valves Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE09KD01013",
    "listing_date": "2023-05-10"
  },
  {
    "symbol": "ATGL",
    "name": "Adani Total Gas Limited",
    "sector": "Energy",
    "industry": "Natural Gas",
    "isin": "INE399L01023",
    "listing_date": "2017-11-28"
  },
  {
    "symbol": "ATHERENERG",
    "name": "Ather Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LEZ01016",
    "listing_date": "2025-05-06"
  },
  {
    "symbol": "ATL",
    "name": "Allcargo Terminals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0NN701020",
    "listing_date": "2023-08-10"
  },
  {
    "symbol": "ATLANTAA",
    "name": "ATLANTAA LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE285H01022",
    "listing_date": "2006-09-25"
  },
  {
    "symbol": "ATLANTAELE",
    "name": "Atlanta Electricals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0Z4F01028",
    "listing_date": "2025-09-29"
  },
  {
    "symbol": "ATLASCYCLE",
    "name": "Atlas Cycles (Haryana) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE446A01025",
    "listing_date": "1996-10-23"
  },
  {
    "symbol": "ATUL",
    "name": "Atul Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE100A01010",
    "listing_date": "1998-05-06"
  },
  {
    "symbol": "ATULAUTO",
    "name": "Atul Auto Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE951D01028",
    "listing_date": "2013-06-26"
  },
  {
    "symbol": "AUBANK",
    "name": "AU Small Finance Bank Limited",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE949L01017",
    "listing_date": "2017-04-18"
  },
  {
    "symbol": "AURIGROW",
    "name": "Auri Grow India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE925Y01036",
    "listing_date": "2020-12-24"
  },
  {
    "symbol": "AURIONPRO",
    "name": "Aurionpro Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE132H01018",
    "listing_date": "2005-10-25"
  },
  {
    "symbol": "AUROPHARMA",
    "name": "Aurobindo Pharma Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals",
    "isin": "INE406A01037",
    "listing_date": "1997-03-03"
  },
  {
    "symbol": "AURUM",
    "name": "Aurum PropTech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE898S01029",
    "listing_date": "2015-08-19"
  },
  {
    "symbol": "AUSOMENT",
    "name": "Ausom Enterprise Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE218C01016",
    "listing_date": "1996-04-17"
  },
  {
    "symbol": "AUTOAXLES",
    "name": "Automotive Axles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE449A01011",
    "listing_date": "2003-05-29"
  },
  {
    "symbol": "AUTOIND",
    "name": "Autoline Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE718H01014",
    "listing_date": "2007-01-31"
  },
  {
    "symbol": "AVADHSUGAR",
    "name": "Avadh Sugar & Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE349W01017",
    "listing_date": "2017-07-28"
  },
  {
    "symbol": "AVAILFC",
    "name": "Available Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE325G01010",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "AVALON",
    "name": "Avalon Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LCL01028",
    "listing_date": "2023-04-18"
  },
  {
    "symbol": "AVANTEL",
    "name": "Avantel Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE005B01027",
    "listing_date": "2024-07-31"
  },
  {
    "symbol": "AVANTIFEED",
    "name": "Avanti Feeds Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE871C01038",
    "listing_date": "2015-04-15"
  },
  {
    "symbol": "AVG",
    "name": "AVG Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE680Z01018",
    "listing_date": "2023-05-12"
  },
  {
    "symbol": "AVL",
    "name": "Aditya Vision Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE679V01027",
    "listing_date": "2024-11-06"
  },
  {
    "symbol": "AVONMORE",
    "name": "Avonmore Capital & Management Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE323B01024",
    "listing_date": "2023-01-04"
  },
  {
    "symbol": "AVROIND",
    "name": "AVRO INDIA LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE652Z01025",
    "listing_date": "2022-04-07"
  },
  {
    "symbol": "AVTNPL",
    "name": "AVT Natural Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE488D01021",
    "listing_date": "2007-01-10"
  },
  {
    "symbol": "AWFIS",
    "name": "Awfis Space Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE108V01019",
    "listing_date": "2024-05-30"
  },
  {
    "symbol": "AWHCL",
    "name": "Antony Waste Handling Cell Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01BK01022",
    "listing_date": "2021-01-01"
  },
  {
    "symbol": "AWL",
    "name": "AWL Agri Business Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE699H01024",
    "listing_date": "2022-02-08"
  },
  {
    "symbol": "AXISBANK",
    "name": "Axis Bank Limited",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE238A01034",
    "listing_date": "1994-11-16"
  },
  {
    "symbol": "AXISCADES",
    "name": "AXISCADES Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE555B01013",
    "listing_date": "2000-12-21"
  },
  {
    "symbol": "AXITA",
    "name": "Axita Cotton Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02EZ01022",
    "listing_date": "2022-06-21"
  },
  {
    "symbol": "AYE",
    "name": "Aye Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE501X01029",
    "listing_date": "2026-02-16"
  },
  {
    "symbol": "AYMSYNTEX",
    "name": "AYM Syntex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE193B01039",
    "listing_date": "2015-08-14"
  },
  {
    "symbol": "AZAD",
    "name": "Azad Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02IJ01035",
    "listing_date": "2023-12-28"
  },
  {
    "symbol": "BAFNAPH",
    "name": "Bafna Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE878I01022",
    "listing_date": "2020-02-27"
  },
  {
    "symbol": "BAGFILMS",
    "name": "B.A.G Films and Media Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE116D01028",
    "listing_date": "2003-10-17"
  },
  {
    "symbol": "BAIDFIN",
    "name": "Baid Finserv Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE020D01022",
    "listing_date": "2023-01-20"
  },
  {
    "symbol": "BAJAJ-AUTO",
    "name": "Bajaj Auto Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automobiles",
    "isin": "INE917I01010",
    "listing_date": "1995-03-23"
  },
  {
    "symbol": "BAJAJCON",
    "name": "Bajaj Consumer Care Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE933K01021",
    "listing_date": "2010-08-18"
  },
  {
    "symbol": "BAJAJELEC",
    "name": "Bajaj Electricals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE193E01025",
    "listing_date": "2007-11-02"
  },
  {
    "symbol": "BAJAJFINSV",
    "name": "Bajaj Finserv Limited",
    "sector": "Financials",
    "industry": "Finance",
    "isin": "INE918I01026",
    "listing_date": "2008-11-05"
  },
  {
    "symbol": "BAJAJHCARE",
    "name": "Bajaj Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE411U01027",
    "listing_date": "2021-11-25"
  },
  {
    "symbol": "BAJAJHFL",
    "name": "Bajaj Housing Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE377Y01014",
    "listing_date": "2024-09-16"
  },
  {
    "symbol": "BAJAJHIND",
    "name": "Bajaj Hindusthan Sugar Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE306A01021",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "BAJAJHLDNG",
    "name": "Bajaj Holdings & Investment Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE118A01012",
    "listing_date": "1995-03-15"
  },
  {
    "symbol": "BAJAJINDEF",
    "name": "Indef Manufacturing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0O9T01021",
    "listing_date": "2025-02-21"
  },
  
  {
    "symbol": "BAJAJST",
    "name": "Bajaj Steel Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE704G01024",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BAJEL",
    "name": "Bajel Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0KQN01018",
    "listing_date": "2023-12-19"
  },
  {
    "symbol": "BAJFINANCE",
    "name": "Bajaj Finance Limited",
    "sector": "Financials",
    "industry": "Finance",
    "isin": "INE296A01032",
    "listing_date": "2007-08-17"
  },
  {
    "symbol": "BALAJEE",
    "name": "Shree Tirupati Balajee Agro Trading Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0S2G01011",
    "listing_date": "2024-09-12"
  },
  {
    "symbol": "BALAJITELE",
    "name": "Balaji Telefilms Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE794B01026",
    "listing_date": "2000-11-22"
  },
  {
    "symbol": "BALAMINES",
    "name": "Balaji Amines Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE050E01027",
    "listing_date": "2007-04-05"
  },
  {
    "symbol": "BALAXI",
    "name": "BALAXI PHARMACEUTICALS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE618N01022",
    "listing_date": "2015-11-30"
  },
  {
    "symbol": "BALKRISHNA",
    "name": "Balkrishna Paper Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE875R01011",
    "listing_date": "2015-07-28"
  },
  {
    "symbol": "BALKRISIND",
    "name": "Balkrishna Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE787D01026",
    "listing_date": "2006-01-27"
  },
  {
    "symbol": "BALMLAWRIE",
    "name": "Balmer Lawrie & Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE164A01016",
    "listing_date": "1995-07-06"
  },
  {
    "symbol": "BALPHARMA",
    "name": "Bal Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE083D01012",
    "listing_date": "2006-05-08"
  },
  {
    "symbol": "BALRAMCHIN",
    "name": "Balrampur Chini Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE119A01028",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "BALUFORGE",
    "name": "Balu Forge Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE011E01029",
    "listing_date": "2024-04-29"
  },
  {
    "symbol": "BANARBEADS",
    "name": "Banaras Beads Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE655B01011",
    "listing_date": "1995-07-07"
  },
  {
    "symbol": "BANARISUG",
    "name": "Bannari Amman Sugars Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE459A01010",
    "listing_date": "2003-05-28"
  },
  {
    "symbol": "BANCOINDIA",
    "name": "Banco Products (I) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE213C01025",
    "listing_date": "2006-12-22"
  },
  {
    "symbol": "BANDHANBNK",
    "name": "Bandhan Bank Limited",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE545U01014",
    "listing_date": "2015-03-23"
  },
  {
    "symbol": "BANG",
    "name": "Bang Overseas Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE863I01016",
    "listing_date": "2008-02-20"
  },
  {
    "symbol": "BANKA",
    "name": "Banka BioLoo Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE862Y01015",
    "listing_date": "2020-10-29"
  },
  {
    "symbol": "BANKBARODA",
    "name": "Bank of Baroda",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE028A01039",
    "listing_date": "1991-11-19"
  },
  {
    "symbol": "BANKINDIA",
    "name": "Bank of India",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE084A01016",
    "listing_date": "1994-05-27"
  },
  {
    "symbol": "BANSALWIRE",
    "name": "Bansal Wire Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0B9K01033",
    "listing_date": "2024-07-10"
  },
  {
    "symbol": "BANSWRAS",
    "name": "Banswara Syntex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE629D01020",
    "listing_date": "2007-04-11"
  },
  {
    "symbol": "BASF",
    "name": "BASF India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE373A01013",
    "listing_date": "1995-05-17"
  },
  {
    "symbol": "BASML",
    "name": "Bannari Amman Spinning Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE186H01022",
    "listing_date": "2005-11-14"
  },
  {
    "symbol": "BATAINDIA",
    "name": "Bata India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE176A01028",
    "listing_date": "2003-06-18"
  },
  {
    "symbol": "BATLIBOI",
    "name": "Batliboi Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE177C01022",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BAYERCROP",
    "name": "Bayer Cropscience Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE462A01022",
    "listing_date": "2010-01-08"
  },
  {
    "symbol": "BBL",
    "name": "Bharat Bijlee Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE464A01036",
    "listing_date": "2006-11-21"
  },
  {
    "symbol": "BBOX",
    "name": "Black Box Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE676A01027",
    "listing_date": "2003-07-22"
  },
  {
    "symbol": "BBTC",
    "name": "The Bombay Burmah Trading Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE050A01025",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "BBTCL",
    "name": "B&B Triplewall Containers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01EE01011",
    "listing_date": "2022-11-23"
  },
  {
    "symbol": "BCG",
    "name": "Brightcom Group Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE425B01027",
    "listing_date": "2015-05-08"
  },
  {
    "symbol": "BCLIND",
    "name": "Bcl Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE412G01024",
    "listing_date": "2021-03-04"
  },
  {
    "symbol": "BCONCEPTS",
    "name": "Brand Concepts Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE977Y01011",
    "listing_date": "2022-01-11"
  },
  {
    "symbol": "BCPL",
    "name": "BCPL Railway Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00SW01015",
    "listing_date": "2026-03-27"
  },
  {
    "symbol": "BDL",
    "name": "Bharat Dynamics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE171Z01026",
    "listing_date": "2018-03-23"
  },
  {
    "symbol": "BEARDSELL",
    "name": "Beardsell Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE520H01022",
    "listing_date": "2015-01-13"
  },
  {
    "symbol": "BECTORFOOD",
    "name": "Mrs. Bectors Food Specialities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE495P01020",
    "listing_date": "2020-12-24"
  },
  {
    "symbol": "BEDMUTHA",
    "name": "Bedmutha Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE844K01012",
    "listing_date": "2010-10-14"
  },
  {
    "symbol": "BEEKAY",
    "name": "Beekay Steel Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE213D01015",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BEL",
    "name": "Bharat Electronics Limited",
    "sector": "Industrials",
    "industry": "Defense & Aerospace",
    "isin": "INE263A01024",
    "listing_date": "1991-04-23"
  },
  {
    "symbol": "BELLACASA",
    "name": "Bella Casa Fashion & Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE344T01014",
    "listing_date": "2025-07-18"
  },
  {
    "symbol": "BELRISE",
    "name": "Belrise Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE894V01022",
    "listing_date": "2025-05-28"
  },
  {
    "symbol": "BEML",
    "name": "BEML Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE258A01024",
    "listing_date": "2003-11-05"
  },
  {
    "symbol": "BENGALASM",
    "name": "Bengal & Assam Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE083K01017",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BEPL",
    "name": "Bhansali Engineering Polymers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE922A01025",
    "listing_date": "2005-03-21"
  },
  {
    "symbol": "BERGEPAINT",
    "name": "Berger Paints (I) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE463A01038",
    "listing_date": "1999-11-24"
  },
  {
    "symbol": "BESTAGRO",
    "name": "Best Agrolife Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE052T01021",
    "listing_date": "2024-04-10"
  },
  {
    "symbol": "BETA",
    "name": "Beta Drugs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE351Y01019",
    "listing_date": "2025-11-24"
  },
  {
    "symbol": "BFINVEST",
    "name": "BF Investment Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE878K01010",
    "listing_date": "2011-01-14"
  },
  {
    "symbol": "BFUTILITIE",
    "name": "BF Utilities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE243D01012",
    "listing_date": "2007-05-03"
  },
  {
    "symbol": "BGRENERGY",
    "name": "BGR Energy Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE661I01014",
    "listing_date": "2008-01-03"
  },
  {
    "symbol": "BHAGCHEM",
    "name": "Bhagiradha Chemicals & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE414D01027",
    "listing_date": "2021-10-18"
  },
  {
    "symbol": "BHAGERIA",
    "name": "Bhageria Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE354C01027",
    "listing_date": "2016-03-02"
  },
  {
    "symbol": "BHAGYANGR",
    "name": "Bhagyanagar India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE458B01036",
    "listing_date": "2017-05-17"
  },
  {
    "symbol": "BHANDARI",
    "name": "Bhandari Hosiery Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE474E01029",
    "listing_date": "2017-01-30"
  },
  {
    "symbol": "BHARATCOAL",
    "name": "Bharat Coking Coal Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE05XR01022",
    "listing_date": "2026-01-19"
  },
  {
    "symbol": "BHARATFORG",
    "name": "Bharat Forge Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automotive Components",
    "isin": "INE465A01025",
    "listing_date": "1994-08-19"
  },
  {
    "symbol": "BHARATGEAR",
    "name": "Bharat Gears Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE561C01019",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "BHARATRAS",
    "name": "Bharat Rasayan Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE838B01021",
    "listing_date": "1995-10-11"
  },
  {
    "symbol": "BHARATSE",
    "name": "Bharat Seats Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE415D01024",
    "listing_date": "2025-03-24"
  },
  {
    "symbol": "BHARATWIRE",
    "name": "Bharat Wire Ropes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE316L01019",
    "listing_date": "2016-04-01"
  },
  {
    "symbol": "BHARTIARTL",
    "name": "Bharti Airtel Limited",
    "sector": "Telecommunications",
    "industry": "Telecom",
    "isin": "INE397D01024",
    "listing_date": "1999-11-25"
  },
  {
    "symbol": "BHARTIHEXA",
    "name": "Bharti Hexacom Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE343G01021",
    "listing_date": "2024-04-12"
  },
  {
    "symbol": "BHEL",
    "name": "Bharat Heavy Electricals Limited",
    "sector": "Industrials",
    "industry": "Electrical Equipment",
    "isin": "INE257A01026",
    "listing_date": "1992-08-20"
  },
  {
    "symbol": "BI",
    "name": "Bilcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE986A01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BIGBLOC",
    "name": "Bigbloc Construction Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE412U01025",
    "listing_date": "2016-09-02"
  },
  {
    "symbol": "BIKAJI",
    "name": "Bikaji Foods International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00E101023",
    "listing_date": "2022-11-16"
  },
  {
    "symbol": "BIL",
    "name": "Bhartiya International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE828A01016",
    "listing_date": "2000-04-12"
  },
  {
    "symbol": "BILVYAPAR",
    "name": "BIL VYAPAR LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE071A01013",
    "listing_date": "2006-09-27"
  },
  {
    "symbol": "BIMETAL",
    "name": "Bimetal Bearings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE469A01019",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BIOCON",
    "name": "Biocon Limited",
    "sector": "Healthcare",
    "industry": "Biotechnology",
    "isin": "INE376G01013",
    "listing_date": "2004-10-20"
  },
  {
    "symbol": "BIOFILCHEM",
    "name": "Biofil Chemicals & Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE829A01014",
    "listing_date": "1996-06-12"
  },
  {
    "symbol": "BIRLACABLE",
    "name": "Birla Cable Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE800A01015",
    "listing_date": "1995-12-06"
  },
  {
    "symbol": "BIRLACORPN",
    "name": "Birla Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE340A01012",
    "listing_date": "1995-04-12"
  },
  {
    "symbol": "BIRLAMONEY",
    "name": "Aditya Birla Money Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE865C01022",
    "listing_date": "2008-02-07"
  },
  {
    "symbol": "BIRLANU",
    "name": "BirlaNu Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE557A01011",
    "listing_date": "1995-04-26"
  },
  {
    "symbol": "BIRLAPREC",
    "name": "Birla Precision Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE372E01025",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BLACKBUCK",
    "name": "BLACKBUCK LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0UIZ01018",
    "listing_date": "2024-11-22"
  },
  {
    "symbol": "BLACKROSE",
    "name": "Black Rose Inds. Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE761G01016",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BLAL",
    "name": "BEML Land Assets Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0N7W01012",
    "listing_date": "2023-04-19"
  },
  {
    "symbol": "BLBLIMITED",
    "name": "BLB Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE791A01024",
    "listing_date": "2000-05-31"
  },
  {
    "symbol": "BLIL",
    "name": "Balmer Lawrie Investments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE525F01025",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BLISSGVS",
    "name": "Bliss GVS Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE416D01022",
    "listing_date": "2010-07-26"
  },
  {
    "symbol": "BLKASHYAP",
    "name": "B. L. Kashyap and Sons Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE350H01032",
    "listing_date": "2006-03-17"
  },
  {
    "symbol": "BLS",
    "name": "BLS International Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE153T01027",
    "listing_date": "2016-06-14"
  },
  {
    "symbol": "BLSE",
    "name": "BLS E-Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0NLT01028",
    "listing_date": "2024-02-06"
  },
  {
    "symbol": "BLUECHIP",
    "name": "Blue Chip India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE657B01025",
    "listing_date": "1997-03-12"
  },
  {
    "symbol": "BLUECOAST",
    "name": "Blue Coast Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE472B01011",
    "listing_date": "2000-02-16"
  },
  {
    "symbol": "BLUEDART",
    "name": "Blue Dart Express Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE233B01017",
    "listing_date": "2002-12-12"
  },
  {
    "symbol": "BLUEJET",
    "name": "Blue Jet Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0KBH01020",
    "listing_date": "2023-11-01"
  },
  {
    "symbol": "BLUESTARCO",
    "name": "Blue Star Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE472A01039",
    "listing_date": "2000-06-15"
  },
  {
    "symbol": "BLUESTONE",
    "name": "BlueStone Jewellery and Lifestyle Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE304W01038",
    "listing_date": "2025-08-19"
  },
  {
    "symbol": "BLUSPRING",
    "name": "Bluspring Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0U4101014",
    "listing_date": "2025-06-11"
  },
  {
    "symbol": "BMWVENTLTD",
    "name": "BMW Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE965W01036",
    "listing_date": "2025-10-01"
  },
  {
    "symbol": "BNAGROCHEM",
    "name": "BN Agrochem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00HZ01029",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BNALTD",
    "name": "B & A Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE489D01011",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BODALCHEM",
    "name": "Bodal Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE338D01028",
    "listing_date": "2011-08-22"
  },
  {
    "symbol": "BOHRAIND",
    "name": "Bohra Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE802W01023",
    "listing_date": "2022-10-27"
  },
  {
    "symbol": "BOMDYEING",
    "name": "Bombay Dyeing & Mfg Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE032A01023",
    "listing_date": "1995-04-26"
  },
  {
    "symbol": "BONLON",
    "name": "Bonlon Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0B9A01018",
    "listing_date": "2026-02-20"
  },
  {
    "symbol": "BORANA",
    "name": "Borana Weaves Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE16SF01016",
    "listing_date": "2025-05-27"
  },
  {
    "symbol": "BOROLTD",
    "name": "Borosil Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02PY01013",
    "listing_date": "2020-07-22"
  },
  {
    "symbol": "BORORENEW",
    "name": "BOROSIL RENEWABLES LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE666D01022",
    "listing_date": "2018-05-25"
  },
  {
    "symbol": "BOROSCI",
    "name": "Borosil Scientific Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02L001032",
    "listing_date": "2024-06-07"
  },
  {
    "symbol": "BOSCH-HCIL",
    "name": "BOSCH HOME COMFORT INDIA LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE782A01015",
    "listing_date": "2000-01-03"
  },
  {
    "symbol": "BOSCHLTD",
    "name": "Bosch Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automotive Components",
    "isin": "INE323A01026",
    "listing_date": "1991-08-13"
  },
  {
    "symbol": "BPCL",
    "name": "Bharat Petroleum Corporation Limited",
    "sector": "Energy",
    "industry": "Oil & Gas",
    "isin": "INE029A01011",
    "listing_date": "1991-11-15"
  },
  {
    "symbol": "BPL",
    "name": "BPL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE110A01019",
    "listing_date": "1995-06-14"
  },
  {
    "symbol": "BRIGADE",
    "name": "Brigade Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE791I01019",
    "listing_date": "2007-12-31"
  },
  {
    "symbol": "BRIGHOTEL",
    "name": "Brigade Hotel Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03NU01014",
    "listing_date": "2025-07-31"
  },
  {
    "symbol": "BRITANNIA",
    "name": "Britannia Industries Limited",
    "sector": "Consumer Staples",
    "industry": "Food & Beverages",
    "isin": "INE216A01030",
    "listing_date": "1997-09-16"
  },
  {
    "symbol": "BRNL",
    "name": "Bharat Road Network Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE727S01012",
    "listing_date": "2017-09-18"
  },
  {
    "symbol": "BROOKS",
    "name": "Brooks Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE650L01011",
    "listing_date": "2011-09-05"
  },
  {
    "symbol": "BSE",
    "name": "BSE Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE118H01025",
    "listing_date": "2017-02-03"
  },
  {
    "symbol": "BSHSL",
    "name": "Bombay Super Hybrid Seeds Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE032Z01020",
    "listing_date": "2020-10-28"
  },
  {
    "symbol": "BSL",
    "name": "BSL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE594B01012",
    "listing_date": "1995-07-27"
  },
  {
    "symbol": "BSOFT",
    "name": "BIRLASOFT LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE836A01035",
    "listing_date": "1999-11-24"
  },
  {
    "symbol": "BTML",
    "name": "Bodhi Tree Multimedia Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0EEJ01023",
    "listing_date": "2023-02-15"
  },
  {
    "symbol": "BTTL",
    "name": "Bhilwara Technical Textiles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE274K01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "BUILDPRO",
    "name": "Shankara Buildpro Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE24OJ01029",
    "listing_date": "2026-01-09"
  },
  {
    "symbol": "BUTTERFLY",
    "name": "Butterfly Gandhimathi Appliances Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE295F01017",
    "listing_date": "2014-04-28"
  },
  {
    "symbol": "BVCL",
    "name": "Barak Valley Cements Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE139I01011",
    "listing_date": "2007-11-23"
  },
  {
    "symbol": "BYKE",
    "name": "The Byke Hospitality Ltd",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE319B01014",
    "listing_date": "2015-04-15"
  },
  {
    "symbol": "CALSOFT",
    "name": "California Software Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE526B01014",
    "listing_date": "2000-06-28"
  },
  {
    "symbol": "CAMLINFINE",
    "name": "Camlin Fine Sciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE052I01032",
    "listing_date": "2015-01-20"
  },
  {
    "symbol": "CAMPUS",
    "name": "Campus Activewear Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE278Y01022",
    "listing_date": "2022-05-09"
  },
  {
    "symbol": "CAMS",
    "name": "Computer Age Management Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE596I01020",
    "listing_date": "2021-05-07"
  },
  {
    "symbol": "CANBK",
    "name": "Canara Bank",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE476A01022",
    "listing_date": "1994-05-27"
  },
  {
    "symbol": "CANFINHOME",
    "name": "Can Fin Homes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE477A01020",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "CANHLIFE",
    "name": "Canara HSBC Life Insurance Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01TY01017",
    "listing_date": "2025-10-17"
  },
  {
    "symbol": "CANTABIL",
    "name": "Cantabil Retail India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE068L01024",
    "listing_date": "2010-10-12"
  },
  {
    "symbol": "CAPACITE",
    "name": "Capacit'e Infraprojects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE264T01014",
    "listing_date": "2017-09-25"
  },
  {
    "symbol": "CAPILLARY",
    "name": "Capillary Technologies India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0ILV01024",
    "listing_date": "2025-11-21"
  },
  {
    "symbol": "CAPITALSFB",
    "name": "Capital Small Finance Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE646H01017",
    "listing_date": "2024-02-14"
  },
  {
    "symbol": "CAPLIPOINT",
    "name": "Caplin Point Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE475E01026",
    "listing_date": "2014-06-23"
  },
  {
    "symbol": "CAPTRUST",
    "name": "Capital Trust Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE707C01018",
    "listing_date": "2017-01-16"
  },
  {
    "symbol": "CARBORUNIV",
    "name": "Carborundum Universal Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE120A01034",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "CARERATING",
    "name": "CARE Ratings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE752H01013",
    "listing_date": "2012-12-26"
  },
  {
    "symbol": "CARRARO",
    "name": "Carraro India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0V7W01012",
    "listing_date": "2024-12-30"
  },
  {
    "symbol": "CARTRADE",
    "name": "Cartrade Tech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE290S01011",
    "listing_date": "2021-08-20"
  },
  {
    "symbol": "CARYSIL",
    "name": "CARYSIL LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE482D01024",
    "listing_date": "2021-01-14"
  },
  {
    "symbol": "CASTROLIND",
    "name": "Castrol India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE172A01027",
    "listing_date": "2014-03-14"
  },
  {
    "symbol": "CCAVENUE",
    "name": "AvenuesAI Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE483S01038",
    "listing_date": "2016-04-04"
  },
  {
    "symbol": "CCCL",
    "name": "Consolidated Construction Consortium Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE429I01024",
    "listing_date": "2007-10-15"
  },
  {
    "symbol": "CCHHL",
    "name": "Country Club Hospitality & Holidays Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE652F01027",
    "listing_date": "2015-02-03"
  },
  {
    "symbol": "CCL",
    "name": "CCL Products (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE421D01022",
    "listing_date": "2004-06-07"
  },
  {
    "symbol": "CDSL",
    "name": "Central Depository Services (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE736A01011",
    "listing_date": "2017-06-30"
  },
  {
    "symbol": "CEATLTD",
    "name": "CEAT Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE482A01020",
    "listing_date": "2008-02-01"
  },
  {
    "symbol": "CEIGALL",
    "name": "Ceigall India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0AG901020",
    "listing_date": "2024-08-08"
  },
  {
    "symbol": "CEINSYS",
    "name": "Ceinsys Tech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE016Q01014",
    "listing_date": "2026-02-19"
  },
  {
    "symbol": "CELEBRITY",
    "name": "Celebrity Fashions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE185H01016",
    "listing_date": "2006-01-12"
  },
  {
    "symbol": "CELLO",
    "name": "Cello World Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LMW01024",
    "listing_date": "2023-11-06"
  },
  {
    "symbol": "CEMPRO",
    "name": "Cemindia Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE686A01026",
    "listing_date": "1999-02-10"
  },
  {
    "symbol": "CENTENKA",
    "name": "Century Enka Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE485A01015",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "CENTEXT",
    "name": "Century Extrusions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE281A01026",
    "listing_date": "2004-07-20"
  },
  
  {
    "symbol": "CENTRALBK",
    "name": "Central Bank of India",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE483A01010",
    "listing_date": "2007-08-21"
  },
  {
    "symbol": "CENTRUM",
    "name": "Centrum Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE660C01027",
    "listing_date": "2018-04-04"
  },
  {
    "symbol": "CENTUM",
    "name": "Centum Electronics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE320B01020",
    "listing_date": "2007-10-05"
  },
  {
    "symbol": "CENTURYPLY",
    "name": "Century Plyboards (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE348B01021",
    "listing_date": "2006-03-23"
  },
  {
    "symbol": "CERA",
    "name": "Cera Sanitaryware Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE739E01017",
    "listing_date": "2007-11-02"
  },
  {
    "symbol": "CESC",
    "name": "CESC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE486A01021",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "CEWATER",
    "name": "Concord Enviro Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE037Z01029",
    "listing_date": "2024-12-27"
  },
  {
    "symbol": "CGCL",
    "name": "Capri Global Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE180C01042",
    "listing_date": "2010-10-29"
  },
  {
    "symbol": "CGPOWER",
    "name": "CG Power and Industrial Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE067A01029",
    "listing_date": "1995-03-01"
  },
  {
    "symbol": "CHALET",
    "name": "Chalet Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE427F01016",
    "listing_date": "2019-02-07"
  },
  {
    "symbol": "CHAMBLFERT",
    "name": "Chambal Fertilizers & Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE085A01013",
    "listing_date": "1995-06-14"
  },
  {
    "symbol": "CHEMBOND",
    "name": "Chembond Material Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE995D01025",
    "listing_date": "2019-11-20"
  },
  {
    "symbol": "CHEMBONDCH",
    "name": "Chembond Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0TGX01019",
    "listing_date": "2025-07-23"
  },
  {
    "symbol": "CHEMCON",
    "name": "Chemcon Speciality Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03YM01018",
    "listing_date": "2020-10-01"
  },
  {
    "symbol": "CHEMFAB",
    "name": "Chemfab Alkalis Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE783X01023",
    "listing_date": "2018-04-25"
  },
  {
    "symbol": "CHEMPLASTS",
    "name": "Chemplast Sanmar Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE488A01050",
    "listing_date": "2021-08-24"
  },
  {
    "symbol": "CHENNPETRO",
    "name": "Chennai Petroleum Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE178A01016",
    "listing_date": "2000-06-07"
  },
  {
    "symbol": "CHEVIOT",
    "name": "Cheviot Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE974B01016",
    "listing_date": "2022-06-20"
  },
  {
    "symbol": "CHOICEIN",
    "name": "Choice International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE102B01014",
    "listing_date": "2022-04-08"
  },
  {
    "symbol": "CHOLAFIN",
    "name": "Cholamandalam Investment and Finance Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE121A01024",
    "listing_date": "1996-05-15"
  },
  
  {
    "symbol": "CHOLAHLDNG",
    "name": "Cholamandalam Financial Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE149A01033",
    "listing_date": "2017-09-25"
  },
  {
    "symbol": "CIEINDIA",
    "name": "CIE Automotive India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE536H01010",
    "listing_date": "2007-08-30"
  },
  {
    "symbol": "CIFL",
    "name": "Capital India Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE345H01024",
    "listing_date": "2025-04-17"
  },
  {
    "symbol": "CINELINE",
    "name": "Cineline India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE704H01022",
    "listing_date": "2012-06-13"
  },
  {
    "symbol": "CINEVISTA",
    "name": "Cinevista Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE039B01026",
    "listing_date": "2000-05-02"
  },
  {
    "symbol": "CIPLA",
    "name": "Cipla Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals",
    "isin": "INE059A01026",
    "listing_date": "1993-01-13"
  },
  {
    "symbol": "CLCIND",
    "name": "CLC Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE376C01038",
    "listing_date": "2006-12-20"
  },
  {
    "symbol": "CLEAN",
    "name": "Clean Science and Technology Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE227W01023",
    "listing_date": "2021-07-19"
  },
  {
    "symbol": "CLEANMAX",
    "name": "Clean Max Enviro Energy Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE647U01026",
    "listing_date": "2026-03-02"
  },
  {
    "symbol": "CLEDUCATE",
    "name": "CL Educate Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE201M01029",
    "listing_date": "2017-03-31"
  },
  {
    "symbol": "CLSEL",
    "name": "Chaman Lal Setia Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE419D01026",
    "listing_date": "2021-05-12"
  },
  {
    "symbol": "CMPDI",
    "name": "Central Mine Planning & Design Institute Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE05HV01027",
    "listing_date": "2026-03-30"
  },
  {
    "symbol": "CMSINFO",
    "name": "CMS Info Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE925R01014",
    "listing_date": "2021-12-31"
  },
  {
    "symbol": "CNL",
    "name": "Creative Newtech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE985W01018",
    "listing_date": "2019-08-05"
  },
  {
    "symbol": "COALINDIA",
    "name": "Coal India Limited",
    "sector": "Energy",
    "industry": "Mining",
    "isin": "INE522F01014",
    "listing_date": "1997-12-15"
  },
  {
    "symbol": "COASTCORP",
    "name": "Coastal Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE377E01024",
    "listing_date": "2021-10-08"
  },
  {
    "symbol": "COCHINSHIP",
    "name": "Cochin Shipyard Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE704P01025",
    "listing_date": "2017-08-11"
  },
  {
    "symbol": "COCKERILL",
    "name": "John Cockerill India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE515A01019",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "COFFEEDAY",
    "name": "Coffee Day Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE335K01011",
    "listing_date": "2015-11-02"
  },
  {
    "symbol": "COFORGE",
    "name": "Coforge Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE591G01025",
    "listing_date": "2004-08-30"
  },
  {
    "symbol": "COHANCE",
    "name": "Cohance Lifesciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03QK01018",
    "listing_date": "2020-03-09"
  },
  {
    "symbol": "COLPAL",
    "name": "Colgate-Palmolive (India) Limited",
    "sector": "Consumer Staples",
    "industry": "Personal Care & Household",
    "isin": "INE259A01022",
    "listing_date": "1994-02-03"
  },
  {
    "symbol": "COMFINTE",
    "name": "Comfort Intech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE819A01049",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "COMPUSOFT",
    "name": "Compucom Software Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE453B01029",
    "listing_date": "2012-03-02"
  },
  {
    "symbol": "COMSYN",
    "name": "Commercial Syn Bags Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE073V01015",
    "listing_date": "2024-01-23"
  },
  {
    "symbol": "CONCOR",
    "name": "Container Corporation of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE111A01025",
    "listing_date": "1997-05-07"
  },
  {
    "symbol": "CONCORDBIO",
    "name": "Concord Biotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE338H01029",
    "listing_date": "2023-08-18"
  },
  {
    "symbol": "CONFIPET",
    "name": "Confidence Petroleum India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE552D01024",
    "listing_date": "2019-06-13"
  },
  {
    "symbol": "CONSOFINVT",
    "name": "Consolidated Finvest & Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE025A01027",
    "listing_date": "2005-03-29"
  },
  {
    "symbol": "CONTROLPR",
    "name": "Control Print Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE663B01015",
    "listing_date": "2016-06-24"
  },
  {
    "symbol": "CORALFINAC",
    "name": "Coral India Finance & Housing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE558D01021",
    "listing_date": "1996-03-25"
  },
  {
    "symbol": "CORDSCABLE",
    "name": "Cords Cable Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE792I01017",
    "listing_date": "2008-02-13"
  },
  {
    "symbol": "COROMANDEL",
    "name": "Coromandel International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE169A01031",
    "listing_date": "1995-05-31"
  },
  {
    "symbol": "CORONA",
    "name": "CORONA Remedies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02ZQ01018",
    "listing_date": "2025-12-15"
  },
  {
    "symbol": "COSMOFIRST",
    "name": "COSMO FIRST LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE757A01017",
    "listing_date": "1995-05-25"
  },
  {
    "symbol": "COUNCODOS",
    "name": "Country Condo's Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE695B01025",
    "listing_date": "2009-01-22"
  },
  {
    "symbol": "CPCAP",
    "name": "CP Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE521J01018",
    "listing_date": "2010-10-06"
  },
  {
    "symbol": "CPEDU",
    "name": "Career Point Edutech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0P6P01016",
    "listing_date": "2025-09-05"
  },
  {
    "symbol": "CPPLUS",
    "name": "Aditya Infotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE819V01029",
    "listing_date": "2025-08-05"
  },
  {
    "symbol": "CRAFTSMAN",
    "name": "Craftsman Automation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00LO01017",
    "listing_date": "2021-03-25"
  },
  {
    "symbol": "CRAMC",
    "name": "Canara Robeco Asset Management Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE218I01013",
    "listing_date": "2025-10-16"
  },
  {
    "symbol": "CREATIVEYE",
    "name": "Creative Eye Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE230B01021",
    "listing_date": "2000-12-20"
  },
  {
    "symbol": "CREDITACC",
    "name": "CREDITACCESS GRAMEEN LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE741K01010",
    "listing_date": "2018-08-23"
  },
  {
    "symbol": "CREST",
    "name": "Crest Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE559D01011",
    "listing_date": "2006-12-27"
  },
  {
    "symbol": "CRISIL",
    "name": "CRISIL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE007A01025",
    "listing_date": "1995-06-28"
  },
  {
    "symbol": "CRIZAC",
    "name": "Crizac Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0S4R01014",
    "listing_date": "2025-07-09"
  },
  {
    "symbol": "CROMPTON",
    "name": "Crompton Greaves Consumer Electricals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE299U01018",
    "listing_date": "2016-05-13"
  },
  {
    "symbol": "CROWN",
    "name": "Crown Lifters Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE491V01019",
    "listing_date": "2022-02-08"
  },
  {
    "symbol": "CSBBANK",
    "name": "CSB Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE679A01013",
    "listing_date": "2019-12-04"
  },
  {
    "symbol": "CSLFINANCE",
    "name": "CSL Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE718F01018",
    "listing_date": "2022-07-21"
  },
  {
    "symbol": "CTE",
    "name": "Cambridge Technology Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE627H01017",
    "listing_date": "2007-02-07"
  },
  {
    "symbol": "CUB",
    "name": "City Union Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE491A01021",
    "listing_date": "1998-08-25"
  },
  {
    "symbol": "CUBEXTUB",
    "name": "Cubex Tubings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE144D01012",
    "listing_date": "1996-04-24"
  },
  {
    "symbol": "CUMMINSIND",
    "name": "Cummins India Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automotive Components",
    "isin": "INE298A01020",
    "listing_date": "1997-03-18"
  },
  {
    "symbol": "CUPID",
    "name": "Cupid Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE509F01029",
    "listing_date": "2016-09-16"
  },
  {
    "symbol": "CURAA",
    "name": "Cura Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE117B01020",
    "listing_date": "2025-03-21"
  },
  {
    "symbol": "CYBERMEDIA",
    "name": "Cyber Media (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE278G01037",
    "listing_date": "2005-06-10"
  },
  {
    "symbol": "CYBERTECH",
    "name": "Cybertech Systems And Software Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE214A01019",
    "listing_date": "1999-01-27"
  },
  {
    "symbol": "CYIENT",
    "name": "Cyient Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE136B01020",
    "listing_date": "1998-09-30"
  },
  {
    "symbol": "CYIENTDLM",
    "name": "Cyient DLM Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE055S01018",
    "listing_date": "2023-07-10"
  },
  {
    "symbol": "DABUR",
    "name": "Dabur India Limited",
    "sector": "Consumer Staples",
    "industry": "Personal Care",
    "isin": "INE016A01026",
    "listing_date": "1994-02-18"
  },
  {
    "symbol": "DAICHI",
    "name": "Dai-Ichi Karkaria Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE928C01010",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "DALBHARAT",
    "name": "Dalmia Bharat Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00R701025",
    "listing_date": "2019-01-22"
  },
  {
    "symbol": "DALMIASUG",
    "name": "Dalmia Bharat Sugar and Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE495A01022",
    "listing_date": "1996-01-17"
  },
  {
    "symbol": "DAMCAPITAL",
    "name": "Dam Capital Advisors Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE284H01025",
    "listing_date": "2024-12-27"
  },
  {
    "symbol": "DAMODARIND",
    "name": "Damodar Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE497D01022",
    "listing_date": "2016-07-04"
  },
  {
    "symbol": "DANGEE",
    "name": "Dangee Dums Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE688Y01022",
    "listing_date": "2020-11-13"
  },
  {
    "symbol": "DATAMATICS",
    "name": "Datamatics Global Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE365B01017",
    "listing_date": "2004-05-07"
  },
  {
    "symbol": "DATAPATTNS",
    "name": "Data Patterns (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0IX101010",
    "listing_date": "2021-12-24"
  },
  {
    "symbol": "DAVANGERE",
    "name": "Davangere Sugar Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE179G01029",
    "listing_date": "2024-01-25"
  },
  {
    "symbol": "DBCORP",
    "name": "D.B.Corp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE950I01011",
    "listing_date": "2010-01-06"
  },
  {
    "symbol": "DBEIL",
    "name": "Deepak Builders & Engineers India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0OPA01027",
    "listing_date": "2024-10-28"
  },
  {
    "symbol": "DBL",
    "name": "Dilip Buildcon Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE917M01012",
    "listing_date": "2016-08-11"
  },
  {
    "symbol": "DBOL",
    "name": "Dhampur Bio Organics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0I3401014",
    "listing_date": "2022-09-08"
  },
  {
    "symbol": "DBREALTY",
    "name": "Valor Estate Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE879I01012",
    "listing_date": "2010-02-24"
  },
  {
    "symbol": "DBSTOCKBRO",
    "name": "DB (International) Stock Brokers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE921B01025",
    "listing_date": "2012-02-29"
  },
  {
    "symbol": "DCAL",
    "name": "Dishman Carbogen Amcis Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE385W01011",
    "listing_date": "2017-09-21"
  },
  {
    "symbol": "DCBBANK",
    "name": "DCB Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE503A01015",
    "listing_date": "2006-10-27"
  },
  {
    "symbol": "DCI",
    "name": "Dc Infotech And Communication Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0A1101019",
    "listing_date": "2022-10-19"
  },
  {
    "symbol": "DCM",
    "name": "DCM  Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE498A01018",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "DCMFINSERV",
    "name": "DCM Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE891B01012",
    "listing_date": "1997-05-21"
  },
  {
    "symbol": "DCMNVL",
    "name": "DCM Nouvelle Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE08KP01019",
    "listing_date": "2019-07-16"
  },
  {
    "symbol": "DCMSHRIRAM",
    "name": "DCM Shriram Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE499A01024",
    "listing_date": "1995-04-12"
  },
  {
    "symbol": "DCMSIL",
    "name": "DCM Shriram International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0OU201013",
    "listing_date": "2026-02-17"
  },
  {
    "symbol": "DCMSRIND",
    "name": "DCM Shriram Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE843D01027",
    "listing_date": "2021-12-24"
  },
  {
    "symbol": "DCW",
    "name": "DCW Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE500A01029",
    "listing_date": "1995-05-25"
  },
  {
    "symbol": "DCXINDIA",
    "name": "DCX Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0KL801015",
    "listing_date": "2022-11-11"
  },
  {
    "symbol": "DDEVPLSTIK",
    "name": "Ddev Plastiks Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0HR601026",
    "listing_date": "2025-01-15"
  },
  {
    "symbol": "DECCANCE",
    "name": "Deccan Cements Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE583C01021",
    "listing_date": "2007-08-02"
  },
  {
    "symbol": "DECNGOLD",
    "name": "Deccan Gold Mines Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE945F01025",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "DEEDEV",
    "name": "DEE Development Engineers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE841L01016",
    "listing_date": "2024-06-26"
  },
  {
    "symbol": "DEEPAKFERT",
    "name": "Deepak Fertilizers and Petrochemicals Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE501A01019",
    "listing_date": "2003-01-17"
  },
  {
    "symbol": "DEEPAKNTR",
    "name": "Deepak Nitrite Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE288B01029",
    "listing_date": "2010-09-29"
  },
  {
    "symbol": "DEEPINDS",
    "name": "Deep Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0FHS01024",
    "listing_date": "2021-04-27"
  },
  {
    "symbol": "DELHIVERY",
    "name": "Delhivery Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE148O01028",
    "listing_date": "2022-05-24"
  },
  {
    "symbol": "DELPHIFX",
    "name": "DELPHI WORLD MONEY LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE726L01027",
    "listing_date": "2011-06-28"
  },
  {
    "symbol": "DELTACORP",
    "name": "Delta Corp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE124G01033",
    "listing_date": "2007-11-02"
  },
  {
    "symbol": "DELTAMAGNT",
    "name": "Delta Manufacturing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE393A01011",
    "listing_date": "1995-10-18"
  },
  {
    "symbol": "DEN",
    "name": "Den Networks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE947J01015",
    "listing_date": "2009-11-24"
  },
  {
    "symbol": "DENORA",
    "name": "De Nora India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE244A01016",
    "listing_date": "1997-08-07"
  },
  {
    "symbol": "DENTA",
    "name": "Denta Water and Infra Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0R4L01018",
    "listing_date": "2025-01-29"
  },
  {
    "symbol": "DEVIT",
    "name": "Dev Information Technology Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE060X01034",
    "listing_date": "2022-02-15"
  },
  {
    "symbol": "DEVX",
    "name": "Dev Accelerator Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0VOV01021",
    "listing_date": "2025-09-17"
  },
  {
    "symbol": "DEVYANI",
    "name": "Devyani International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE872J01023",
    "listing_date": "2021-08-16"
  },
  {
    "symbol": "DGCONTENT",
    "name": "Digicontent Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03JI01017",
    "listing_date": "2019-06-18"
  },
  {
    "symbol": "DHAMPURSUG",
    "name": "Dhampur Sugar Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE041A01016",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "DHANBANK",
    "name": "Dhanlaxmi Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE680A01011",
    "listing_date": "2004-04-01"
  },
  {
    "symbol": "DHANUKA",
    "name": "Dhanuka Agritech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE435G01025",
    "listing_date": "2011-06-29"
  },
  {
    "symbol": "DHARMAJ",
    "name": "Dharmaj Crop Guard Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00OQ01016",
    "listing_date": "2022-12-08"
  },
  {
    "symbol": "DHRUV",
    "name": "Dhruv Consultancy Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE506Z01015",
    "listing_date": "2021-11-25"
  },
  {
    "symbol": "DHUNINV",
    "name": "Dhunseri Investments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE320L01011",
    "listing_date": "2011-03-18"
  },
  {
    "symbol": "DIACABS",
    "name": "Diamond Power Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE989C01038",
    "listing_date": "2023-09-15"
  },
  {
    "symbol": "DIAMINESQ",
    "name": "Diamines & Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE591D01014",
    "listing_date": "2023-09-25"
  },
  {
    "symbol": "DIAMONDYD",
    "name": "Prataap Snacks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE393P01035",
    "listing_date": "2017-10-05"
  },
  {
    "symbol": "DICIND",
    "name": "DIC India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE303A01010",
    "listing_date": "1995-08-30"
  },
  {
    "symbol": "DIFFNKG",
    "name": "Diffusion Engineers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE184O01015",
    "listing_date": "2024-10-04"
  },
  {
    "symbol": "DIGIDRIVE",
    "name": "Digidrive Distributors Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0PSC01024",
    "listing_date": "2024-01-10"
  },
  {
    "symbol": "DIGISPICE",
    "name": "DiGiSPICE Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE927C01020",
    "listing_date": "2008-05-27"
  },
  {
    "symbol": "DIGITIDE",
    "name": "Digitide Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0U4701011",
    "listing_date": "2025-06-11"
  },
  {
    "symbol": "DIGJAMLMTD",
    "name": "Digjam Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE731U01028",
    "listing_date": "2021-10-18"
  },
  {
    "symbol": "DISAQ",
    "name": "Disa India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE131C01011",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "DISHTV",
    "name": "Dish TV India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE836F01026",
    "listing_date": "2007-04-18"
  },
  {
    "symbol": "DIVGIITTS",
    "name": "Divgi Torqtransfer Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE753U01022",
    "listing_date": "2023-03-14"
  },
  {
    "symbol": "DIVISLAB",
    "name": "Divis Laboratories Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals",
    "isin": "INE361B01024",
    "listing_date": "1997-07-01"
  },
  {
    "symbol": "DIXON",
    "name": "Dixon Technologies (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE935N01020",
    "listing_date": "2017-09-18"
  },
  {
    "symbol": "DJML",
    "name": "DJ Mediaprint & Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0B1K01014",
    "listing_date": "2022-12-05"
  },
  {
    "symbol": "DLF",
    "name": "DLF Limited",
    "sector": "Real Estate",
    "industry": "Real Estate Development",
    "isin": "INE271C01023",
    "listing_date": "1997-11-10"
  },
  {
    "symbol": "DLINKINDIA",
    "name": "D-Link (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE250K01012",
    "listing_date": "2009-12-18"
  },
  {
    "symbol": "DMART",
    "name": "Avenue Supermarts Limited",
    "sector": "Consumer Discretionary",
    "industry": "Retail",
    "isin": "INE192R01011",
    "listing_date": "2017-03-16"
  },
  {
    "symbol": "DMCC",
    "name": "DMCC SPECIALITY CHEMICALS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE505A01010",
    "listing_date": "2021-12-01"
  },
  {
    "symbol": "DNAMEDIA",
    "name": "Diligent Media Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE016M01021",
    "listing_date": "2017-12-11"
  },
  {
    "symbol": "DODLA",
    "name": "Dodla Dairy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE021O01019",
    "listing_date": "2021-06-28"
  },
  {
    "symbol": "DOLATALGO",
    "name": "Dolat Algotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE966A01022",
    "listing_date": "2024-01-12"
  },
  {
    "symbol": "DOLLAR",
    "name": "Dollar Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE325C01035",
    "listing_date": "2017-04-21"
  },
  {
    "symbol": "DOLPHIN",
    "name": "Dolphin Offshore Enterprises (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE920A01037",
    "listing_date": "2023-08-21"
  },
  {
    "symbol": "DOMS",
    "name": "DOMS Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE321T01012",
    "listing_date": "2023-12-20"
  },
  {
    "symbol": "DONEAR",
    "name": "Donear Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE668D01028",
    "listing_date": "2006-12-20"
  },
  {
    "symbol": "DPABHUSHAN",
    "name": "D. P. Abhushan Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE266Y01019",
    "listing_date": "2020-11-03"
  },
  {
    "symbol": "DPSCLTD",
    "name": "DPSC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE360C01024",
    "listing_date": "2008-04-21"
  },
  {
    "symbol": "DPWIRES",
    "name": "D P Wires Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE864X01013",
    "listing_date": "2020-01-17"
  },
  {
    "symbol": "DRAGARWQ",
    "name": "Dr Agarwals Eye Hospital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE934C01018",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "DRCSYSTEMS",
    "name": "DRC Systems India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03RS01027",
    "listing_date": "2021-03-10"
  },
  {
    "symbol": "DREAMFOLKS",
    "name": "Dreamfolks Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JS101016",
    "listing_date": "2022-09-06"
  },
  {
    "symbol": "DREDGECORP",
    "name": "Dredging Corporation of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE506A01018",
    "listing_date": "2004-01-15"
  },
  {
    "symbol": "DRREDDY",
    "name": "Dr. Reddy's Laboratories Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals",
    "isin": "INE089A01031",
    "listing_date": "1992-10-05"
  },
  {
    "symbol": "DSFCL",
    "name": "DCM Shriram Fine Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0OFM01015",
    "listing_date": "2026-02-17"
  },
  {
    "symbol": "DSSL",
    "name": "Dynacons Systems & Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE417B01040",
    "listing_date": "2011-12-01"
  },
  {
    "symbol": "DTIL",
    "name": "Dhunseri Tea & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE341R01014",
    "listing_date": "2015-01-20"
  },
  {
    "symbol": "DUCON",
    "name": "Ducon Infratechnologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE741L01018",
    "listing_date": "2012-10-09"
  },
  {
    "symbol": "DVL",
    "name": "Dhunseri Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE477B01010",
    "listing_date": "2008-01-11"
  },
  {
    "symbol": "DWARKESH",
    "name": "Dwarikesh Sugar Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE366A01041",
    "listing_date": "2004-12-31"
  },
  {
    "symbol": "DYCL",
    "name": "Dynamic Cables Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE600Y01019",
    "listing_date": "2022-07-27"
  },
  {
    "symbol": "DYNAMATECH",
    "name": "Dynamatic Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE221B01012",
    "listing_date": "2006-09-14"
  },
  {
    "symbol": "DYNPRO",
    "name": "Dynemic Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE256H01015",
    "listing_date": "2017-07-19"
  },
  {
    "symbol": "E2E",
    "name": "E2E Networks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE255Z01027",
    "listing_date": "2022-04-12"
  },
  {
    "symbol": "EASEMYTRIP",
    "name": "Easy Trip Planners Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE07O001026",
    "listing_date": "2021-03-19"
  },
  {
    "symbol": "EASTSILK",
    "name": "Eastern Silk Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE962C01035",
    "listing_date": "1996-07-03"
  },
  {
    "symbol": "EBGNG",
    "name": "GNG Electronics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE18JU01028",
    "listing_date": "2025-07-30"
  },
  {
    "symbol": "ECLERX",
    "name": "eClerx Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE738I01010",
    "listing_date": "2007-12-31"
  },
  {
    "symbol": "ECOSMOBLTY",
    "name": "Ecos (India) Mobility & Hospitality Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE06HJ01020",
    "listing_date": "2024-09-04"
  },
  {
    "symbol": "EDELWEISS",
    "name": "Edelweiss Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE532F01054",
    "listing_date": "2007-12-12"
  },
  {
    "symbol": "EFCIL",
    "name": "EFC (I) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE886D01026",
    "listing_date": "2025-08-20"
  },
  {
    "symbol": "EICHERMOT",
    "name": "Eicher Motors Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automobiles",
    "isin": "INE066A01021",
    "listing_date": "1994-11-18"
  },
  {
    "symbol": "EIDPARRY",
    "name": "EID Parry India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE126A01031",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "EIEL",
    "name": "Enviro Infra Engineers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LLY01014",
    "listing_date": "2024-11-29"
  },
  {
    "symbol": "EIFFL",
    "name": "Euro India Fresh Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE546V01010",
    "listing_date": "2021-10-12"
  },
  {
    "symbol": "EIHAHOTELS",
    "name": "EIH Associated Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE276C01014",
    "listing_date": "2008-04-08"
  },
  {
    "symbol": "EIHOTEL",
    "name": "EIH Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE230A01023",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "EIMCOELECO",
    "name": "Eimco Elecon (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE158B01016",
    "listing_date": "1996-04-17"
  },
  {
    "symbol": "EKC",
    "name": "Everest Kanto Cylinder Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE184H01027",
    "listing_date": "2005-12-15"
  },
  {
    "symbol": "ELANTAS",
    "name": "Elantas Beck India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE280B01018",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ELCIDIN",
    "name": "EL CID Investments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE927X01018",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ELDEHSG",
    "name": "Eldeco Housing And Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE668G01021",
    "listing_date": "2022-04-12"
  },
  {
    "symbol": "ELECON",
    "name": "Elecon Engineering Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE205B01031",
    "listing_date": "2006-09-29"
  },
  {
    "symbol": "ELECTCAST",
    "name": "Electrosteel Castings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE086A01029",
    "listing_date": "2003-06-20"
  },
  {
    "symbol": "ELECTHERM",
    "name": "Electrotherm (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE822G01016",
    "listing_date": "2007-08-20"
  },
  {
    "symbol": "ELGIEQUIP",
    "name": "Elgi Equipments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE285A01027",
    "listing_date": "1995-11-22"
  },
  {
    "symbol": "ELGIRUBCO",
    "name": "Elgi Rubber Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE819L01012",
    "listing_date": "2011-08-10"
  },
  {
    "symbol": "ELIN",
    "name": "Elin Electronics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE050401020",
    "listing_date": "2022-12-30"
  },
  {
    "symbol": "ELITECON",
    "name": "Elitecon International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE669R01026",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ELLEN",
    "name": "Ellenbarrie Industrial Gases Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE236E01022",
    "listing_date": "2025-07-01"
  },
  {
    "symbol": "ELPROINTL",
    "name": "Elpro International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE579B01039",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "EMAMILTD",
    "name": "Emami Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE548C01032",
    "listing_date": "2006-08-03"
  },
  {
    "symbol": "EMAMIPAP",
    "name": "Emami Paper Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE830C01026",
    "listing_date": "2019-05-30"
  },
  {
    "symbol": "EMAMIREAL",
    "name": "Emami Realty Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE778K01012",
    "listing_date": "2010-07-28"
  },
  {
    "symbol": "EMBDL",
    "name": "Embassy Developments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE069I01010",
    "listing_date": "2007-03-23"
  },
  {
    "symbol": "EMCURE",
    "name": "Emcure Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE168P01015",
    "listing_date": "2024-07-10"
  },
  {
    "symbol": "EMIL",
    "name": "Electronics Mart India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02YR01019",
    "listing_date": "2022-10-17"
  },
  {
    "symbol": "EMKAY",
    "name": "Emkay Global Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE296H01011",
    "listing_date": "2006-04-28"
  },
  {
    "symbol": "EMMBI",
    "name": "Emmbi Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE753K01015",
    "listing_date": "2010-02-24"
  },
  {
    "symbol": "EMMVEE",
    "name": "Emmvee Photovoltaic Power Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1C6T01020",
    "listing_date": "2025-11-18"
  },
  {
    "symbol": "EMPOWER",
    "name": "Empower India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE507F01023",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "EMSLIMITED",
    "name": "EMS Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0OV601013",
    "listing_date": "2023-09-21"
  },
  {
    "symbol": "EMUDHRA",
    "name": "eMudhra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01QM01018",
    "listing_date": "2022-06-01"
  },
  {
    "symbol": "ENDURANCE",
    "name": "Endurance Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE913H01037",
    "listing_date": "2016-10-19"
  },
  {
    "symbol": "ENERGYDEV",
    "name": "Energy Development Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE306C01019",
    "listing_date": "2007-11-02"
  },
  {
    "symbol": "ENGINERSIN",
    "name": "Engineers India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE510A01028",
    "listing_date": "1997-08-20"
  },
  {
    "symbol": "ENIL",
    "name": "Entertainment Network (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE265F01028",
    "listing_date": "2006-02-15"
  },
  {
    "symbol": "ENRIN",
    "name": "Siemens Energy India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1NPP01017",
    "listing_date": "2025-06-19"
  },
  {
    "symbol": "ENTERO",
    "name": "Entero Healthcare Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE010601016",
    "listing_date": "2024-02-16"
  },
  {
    "symbol": "EPACK",
    "name": "EPACK Durable Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0G5901015",
    "listing_date": "2024-01-30"
  },
  {
    "symbol": "EPACKPEB",
    "name": "EPack Prefab Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0MLS01022",
    "listing_date": "2025-10-01"
  },
  {
    "symbol": "EPIGRAL",
    "name": "Epigral Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE071N01016",
    "listing_date": "2021-08-18"
  },
  {
    "symbol": "EPL",
    "name": "EPL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE255A01020",
    "listing_date": "2002-02-11"
  },
  {
    "symbol": "EQUIPPP",
    "name": "Equippp Social Impact Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE217G01035",
    "listing_date": "2021-05-19"
  },
  {
    "symbol": "EQUITASBNK",
    "name": "Equitas Small Finance Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE063P01018",
    "listing_date": "2020-11-02"
  },
  {
    "symbol": "ERIS",
    "name": "Eris Lifesciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE406M01024",
    "listing_date": "2017-06-29"
  },
  {
    "symbol": "ESABINDIA",
    "name": "Esab India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE284A01012",
    "listing_date": "1995-11-01"
  },
  {
    "symbol": "ESAFSFB",
    "name": "ESAF Small Finance Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE818W01011",
    "listing_date": "2023-11-10"
  },
  {
    "symbol": "ESCORTS",
    "name": "Escorts Kubota Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE042A01014",
    "listing_date": "1995-03-01"
  },
  {
    "symbol": "ESSARSHPNG",
    "name": "Essar Shipping Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE122M01019",
    "listing_date": "2011-11-15"
  },
  {
    "symbol": "ESSENTIA",
    "name": "Integra Essentia Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE418N01035",
    "listing_date": "2013-08-20"
  },
  {
    "symbol": "ESTER",
    "name": "Ester Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE778B01029",
    "listing_date": "2011-06-20"
  },
  {
    "symbol": "ETERNAL",
    "name": "ETERNAL LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE758T01015",
    "listing_date": "2021-07-23"
  },
  {
    "symbol": "ETHOSLTD",
    "name": "Ethos Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE04TZ01018",
    "listing_date": "2022-05-30"
  },
  {
    "symbol": "EUREKAFORB",
    "name": "Eureka Forbes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0KCE01017",
    "listing_date": "2024-09-11"
  },
  {
    "symbol": "EUROBOND",
    "name": "Euro Panel Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE505V01016",
    "listing_date": "2025-08-01"
  },
  {
    "symbol": "EUROPRATIK",
    "name": "Euro Pratik Sales Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE198501012",
    "listing_date": "2025-09-23"
  },
  {
    "symbol": "EUROTEXIND",
    "name": "Eurotex Industries and Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE022C01012",
    "listing_date": "1996-01-31"
  },
  {
    "symbol": "EVEREADY",
    "name": "Eveready Industries India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE128A01029",
    "listing_date": "2005-04-27"
  },
  {
    "symbol": "EVERESTIND",
    "name": "Everest Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE295A01018",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "EXCELINDUS",
    "name": "Excel Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE369A01029",
    "listing_date": "2004-06-16"
  },
  {
    "symbol": "EXCELSOFT",
    "name": "Excelsoft Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE606N01019",
    "listing_date": "2025-11-26"
  },
  {
    "symbol": "EXICOM",
    "name": "Exicom Tele-Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE777F01014",
    "listing_date": "2024-03-05"
  },
  {
    "symbol": "EXIDEIND",
    "name": "Exide Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE302A01020",
    "listing_date": "2003-06-17"
  },
  {
    "symbol": "EXPLEOSOL",
    "name": "Expleo Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE201K01015",
    "listing_date": "2009-10-26"
  },
  {
    "symbol": "EXXARO",
    "name": "Exxaro Tiles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0GFE01026",
    "listing_date": "2021-08-16"
  },
  {
    "symbol": "FABTECH",
    "name": "Fabtech Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0HF201011",
    "listing_date": "2025-10-07"
  },
  {
    "symbol": "FACT",
    "name": "Fertilizers and Chemicals Travancore Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE188A01015",
    "listing_date": "1995-04-12"
  },
  {
    "symbol": "FAIRCHEMOR",
    "name": "Fairchem Organics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0DNW01011",
    "listing_date": "2020-12-24"
  },
  {
    "symbol": "FAZE3Q",
    "name": "Faze Three Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE963C01033",
    "listing_date": "2022-11-18"
  },
  {
    "symbol": "FCL",
    "name": "Fineotex Chemical Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE045J01034",
    "listing_date": "2015-01-15"
  },
  {
    "symbol": "FCSSOFT",
    "name": "FCS Software Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE512B01022",
    "listing_date": "2005-09-21"
  },
  {
    "symbol": "FDC",
    "name": "FDC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE258B01022",
    "listing_date": "1997-08-07"
  },
  {
    "symbol": "FEDDERSHOL",
    "name": "Fedders Holding Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE417D01020",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "FEDERALBNK",
    "name": "The Federal Bank  Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE171A01029",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "FEDFINA",
    "name": "Fedbank Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE007N01010",
    "listing_date": "2023-11-30"
  },
  {
    "symbol": "FERMENTA",
    "name": "Fermenta Biotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE225B01021",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "FIBERWEB",
    "name": "Fiberweb (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE296C01020",
    "listing_date": "2022-02-16"
  },
  {
    "symbol": "FIEMIND",
    "name": "Fiem Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE737H01014",
    "listing_date": "2006-10-19"
  },
  {
    "symbol": "FILATEX",
    "name": "Filatex India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE816B01035",
    "listing_date": "2011-08-29"
  },
  {
    "symbol": "FILATFASH",
    "name": "Filatex Fashions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE185E01021",
    "listing_date": "2024-05-06"
  },
  {
    "symbol": "FINCABLES",
    "name": "Finolex Cables Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE235A01022",
    "listing_date": "1995-02-15"
  },
  {
    "symbol": "FINEORG",
    "name": "Fine Organic Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE686Y01026",
    "listing_date": "2018-07-02"
  },
  {
    "symbol": "FINKURVE",
    "name": "Finkurve Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE734I01027",
    "listing_date": "2025-10-01"
  },
  {
    "symbol": "FINOPB",
    "name": "Fino Payments Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02NC01014",
    "listing_date": "2021-11-12"
  },
  {
    "symbol": "FINPIPE",
    "name": "Finolex Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE183A01024",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "FIRSTCRY",
    "name": "Brainbees Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02RE01045",
    "listing_date": "2024-08-13"
  },
  {
    "symbol": "FISCHER",
    "name": "Fischer Medical Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE771F01041",
    "listing_date": "2025-07-10"
  },
  {
    "symbol": "FIVESTAR",
    "name": "Five-Star Business Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE128S01021",
    "listing_date": "2022-11-21"
  },
  {
    "symbol": "FLAIR",
    "name": "Flair Writing Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00Y201027",
    "listing_date": "2023-12-01"
  },
  {
    "symbol": "FLEXITUFF",
    "name": "Flexituff Ventures International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE060J01017",
    "listing_date": "2011-10-19"
  },
  {
    "symbol": "FLUOROCHEM",
    "name": "Gujarat Fluorochemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE09N301011",
    "listing_date": "2019-10-16"
  },
  {
    "symbol": "FMGOETZE",
    "name": "Federal-Mogul Goetze (India) Limited.",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE529A01010",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "FMNL",
    "name": "Future Market Networks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE360L01017",
    "listing_date": "2010-12-31"
  },
  {
    "symbol": "FOCUS",
    "name": "Focus Lighting and Fixtures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE593W01028",
    "listing_date": "2021-11-24"
  },
  {
    "symbol": "FOODSIN",
    "name": "Foods & Inns Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE976E01023",
    "listing_date": "2021-11-16"
  },
  {
    "symbol": "FORCEMOT",
    "name": "FORCE MOTORS LTD",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE451A01017",
    "listing_date": "2024-02-14"
  },
  {
    "symbol": "FORTIS",
    "name": "Fortis Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE061F01013",
    "listing_date": "2007-05-09"
  },
  {
    "symbol": "FOSECOIND",
    "name": "Foseco India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE519A01011",
    "listing_date": "2003-05-05"
  },
  {
    "symbol": "FRACTAL",
    "name": "Fractal Analytics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE212S01015",
    "listing_date": "2026-02-16"
  },
  {
    "symbol": "FRONTSP",
    "name": "Frontier Springs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE572D01014",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "FSL",
    "name": "Firstsource Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE684F01012",
    "listing_date": "2007-02-22"
  },
  {
    "symbol": "FUSION",
    "name": "Fusion Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE139R01012",
    "listing_date": "2022-11-15"
  },
  {
    "symbol": "GABRIEL",
    "name": "Gabriel India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE524A01029",
    "listing_date": "2005-04-20"
  },
  {
    "symbol": "GAEL",
    "name": "Gujarat Ambuja Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE036B01030",
    "listing_date": "2000-10-11"
  },
  {
    "symbol": "GAIL",
    "name": "GAIL (India) Limited",
    "sector": "Energy",
    "industry": "Oil & Gas",
    "isin": "INE129A01019",
    "listing_date": "1997-03-18"
  },
  {
    "symbol": "GALAPREC",
    "name": "Gala Precision Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0RE001014",
    "listing_date": "2024-09-09"
  },
  {
    "symbol": "GALAXYSURF",
    "name": "Galaxy Surfactants Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE600K01018",
    "listing_date": "2018-02-08"
  },
  {
    "symbol": "GALLANTT",
    "name": "Gallantt Ispat Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE297H01019",
    "listing_date": "2006-04-04"
  },
  {
    "symbol": "GANDHAR",
    "name": "Gandhar Oil Refinery (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE717W01049",
    "listing_date": "2023-11-30"
  },
  {
    "symbol": "GANDHITUBE",
    "name": "Gandhi Special Tubes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE524B01027",
    "listing_date": "2007-01-31"
  },
  {
    "symbol": "GANECOS",
    "name": "Ganesha Ecosphere Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE845D01014",
    "listing_date": "2015-03-09"
  },
  {
    "symbol": "GANESHBE",
    "name": "Ganesh Benzoplast Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE388A01029",
    "listing_date": "2021-09-16"
  },
  {
    "symbol": "GANESHCP",
    "name": "Ganesh Consumer Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE652V01016",
    "listing_date": "2025-09-29"
  },
  {
    "symbol": "GANESHHOU",
    "name": "GANESH HOUSING LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE460C01014",
    "listing_date": "2007-03-02"
  },
  {
    "symbol": "GANGAFORGE",
    "name": "Ganga Forging Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE691Z01023",
    "listing_date": "2021-07-06"
  },
  {
    "symbol": "GANGESSECU",
    "name": "Ganges Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE335W01016",
    "listing_date": "2017-07-28"
  },
  {
    "symbol": "GARFIBRES",
    "name": "Garware Technical Fibres Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE276A01018",
    "listing_date": "2007-04-03"
  },
  {
    "symbol": "GARUDA",
    "name": "Garuda Construction and Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JVO01026",
    "listing_date": "2024-10-15"
  },
  {
    "symbol": "GATECH",
    "name": "GACM Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE224E01028",
    "listing_date": "2016-07-25"
  },
  {
    "symbol": "GATECHDVR",
    "name": "GACM Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE224E01036",
    "listing_date": "2017-10-10"
  },
  {
    "symbol": "GATEWAY",
    "name": "Gateway Distriparks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE079J01017",
    "listing_date": "2022-03-22"
  },
  {
    "symbol": "GAUDIUMIVF",
    "name": "Gaudium IVF and Women Health Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0P8B01020",
    "listing_date": "2026-02-27"
  },
  {
    "symbol": "GAYAHWS",
    "name": "Gayatri Highways Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE287Z01012",
    "listing_date": "2018-06-28"
  },
  {
    "symbol": "GAYAPROJ",
    "name": "Gayatri Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE336H01023",
    "listing_date": "2011-08-22"
  },
  {
    "symbol": "GCSL",
    "name": "Gretex Corporate Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE199P01028",
    "listing_date": "2025-09-04"
  },
  {
    "symbol": "GEECEE",
    "name": "GeeCee Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE916G01016",
    "listing_date": "2006-10-04"
  },
  {
    "symbol": "GEEKAYWIRE",
    "name": "Geekay Wires Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE669X01032",
    "listing_date": "2020-03-06"
  },
  {
    "symbol": "GEMAROMA",
    "name": "Gem Aromatics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE06XZ01023",
    "listing_date": "2025-08-26"
  },
  {
    "symbol": "GENCON",
    "name": "Generic Engineering Construction and Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE854S01022",
    "listing_date": "2021-02-16"
  },
  {
    "symbol": "GENESYS",
    "name": "Genesys International Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE727B01026",
    "listing_date": "2003-01-23"
  },
  {
    "symbol": "GENUSPAPER",
    "name": "Genus Paper & Boards Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE949P01018",
    "listing_date": "2015-02-16"
  },
  {
    "symbol": "GENUSPOWER",
    "name": "Genus Power Infrastructures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE955D01029",
    "listing_date": "2005-07-08"
  },
  {
    "symbol": "GEOJITFSL",
    "name": "Geojit Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE007B01023",
    "listing_date": "2005-07-01"
  },
  {
    "symbol": "GESHIP",
    "name": "The Great Eastern Shipping Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE017A01032",
    "listing_date": "2006-11-27"
  },
  {
    "symbol": "GFLLIMITED",
    "name": "GFL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE538A01037",
    "listing_date": "1995-05-25"
  },
  {
    "symbol": "TIKONA",
    "name": "Tikona Communication Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE534A01028",
    "listing_date": "2019-07-22"
  },
  {
    "symbol": "GHCL",
    "name": "GHCL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE539A01019",
    "listing_date": "2003-07-31"
  },
  {
    "symbol": "GHCLTEXTIL",
    "name": "GHCL Textiles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0PA801013",
    "listing_date": "2023-06-12"
  },
  {
    "symbol": "GICHSGFIN",
    "name": "GIC Housing Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE289B01019",
    "listing_date": "1996-05-08"
  },
  {
    "symbol": "GICL",
    "name": "Globe International Carriers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE947T01022",
    "listing_date": "2026-02-18"
  },
  {
    "symbol": "GICRE",
    "name": "General Insurance Corporation of India",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE481Y01014",
    "listing_date": "2017-10-25"
  },
  {
    "symbol": "GILLANDERS",
    "name": "Gillanders Arbuthnot & Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE047B01011",
    "listing_date": "2009-12-14"
  },
  {
    "symbol": "GILLETTE",
    "name": "Gillette India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE322A01010",
    "listing_date": "2003-07-30"
  },
  {
    "symbol": "GINNIFILA",
    "name": "Ginni Filaments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE424C01010",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "GIPCL",
    "name": "Gujarat Industries Power Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE162A01010",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "GKENERGY",
    "name": "GK Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1AG301022",
    "listing_date": "2025-09-26"
  },
  {
    "symbol": "GKSL",
    "name": "Gujarat Kidney And Super Speciality Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0V0W01025",
    "listing_date": "2025-12-30"
  },
  {
    "symbol": "GKWLIMITED",
    "name": "GKW Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE528A01020",
    "listing_date": "2009-07-20"
  },
  {
    "symbol": "GLAND",
    "name": "Gland Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE068V01023",
    "listing_date": "2020-11-20"
  },
  {
    "symbol": "GLAXO",
    "name": "GlaxoSmithKline Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE159A01016",
    "listing_date": "2000-12-15"
  },
  {
    "symbol": "GLENMARK",
    "name": "Glenmark Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE935A01035",
    "listing_date": "2000-02-07"
  },
  {
    "symbol": "GLFL",
    "name": "Gujarat Lease Financing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE540A01017",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "GLOBAL",
    "name": "Global Education Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE291W01037",
    "listing_date": "2020-12-07"
  },
  {
    "symbol": "GLOBALE",
    "name": "Globale Tessile Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0URU01010",
    "listing_date": "2024-08-27"
  },
  {
    "symbol": "GLOBALVECT",
    "name": "Global Vectra Helicorp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE792H01019",
    "listing_date": "2006-10-27"
  },
  {
    "symbol": "GLOBE",
    "name": "GLOBE ENTERPRISES (INDIA) LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE581X01021",
    "listing_date": "2020-10-07"
  },
  {
    "symbol": "GLOBECIVIL",
    "name": "Globe Civil Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0V3U01015",
    "listing_date": "2025-07-01"
  },
  {
    "symbol": "GLOBUSSPR",
    "name": "Globus Spirits Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE615I01010",
    "listing_date": "2009-09-23"
  },
  {
    "symbol": "GLOSTERLTD",
    "name": "Gloster Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE350Z01018",
    "listing_date": "2024-04-26"
  },
  {
    "symbol": "GLOTTIS",
    "name": "Glottis Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0TQE01026",
    "listing_date": "2025-10-07"
  },
  {
    "symbol": "GMBREW",
    "name": "GM Breweries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE075D01018",
    "listing_date": "1995-08-23"
  },
  {
    "symbol": "GMDCLTD",
    "name": "Gujarat Mineral Development Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE131A01031",
    "listing_date": "1997-12-17"
  },
  {
    "symbol": "GMMPFAUDLR",
    "name": "GMM Pfaudler Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE541A01023",
    "listing_date": "2018-03-05"
  },
  {
    "symbol": "GMRAIRPORT",
    "name": "GMR AIRPORTS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE776C01039",
    "listing_date": "2006-08-21"
  },
  {
    "symbol": "GMRP&UI",
    "name": "GMR Power and Urban Infra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CU601026",
    "listing_date": "2022-03-23"
  },
  {
    "symbol": "GNA",
    "name": "GNA Axles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE934S01014",
    "listing_date": "2016-09-26"
  },
  {
    "symbol": "GNFC",
    "name": "Gujarat Narmada Valley Fertilizers and Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE113A01013",
    "listing_date": "1995-05-17"
  },
  {
    "symbol": "GNRL",
    "name": "Gujarat Natural Resources Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE207H01026",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "GOACARBON",
    "name": "Goa Carbon Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE426D01013",
    "listing_date": "2007-06-05"
  },
  {
    "symbol": "GOCLCORP",
    "name": "GOCL Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE077F01035",
    "listing_date": "2014-06-26"
  },
  {
    "symbol": "GOCOLORS",
    "name": "Go Fashion (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0BJS01011",
    "listing_date": "2021-11-30"
  },
  {
    "symbol": "GODAVARIB",
    "name": "Godavari Biorefineries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE497S01012",
    "listing_date": "2024-10-30"
  },
  {
    "symbol": "GODFRYPHLP",
    "name": "Godfrey Phillips India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE260B01028",
    "listing_date": "1996-07-24"
  },
  {
    "symbol": "GODIGIT",
    "name": "Go Digit General Insurance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03JT01014",
    "listing_date": "2024-05-23"
  },
  {
    "symbol": "GODREJAGRO",
    "name": "Godrej Agrovet Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE850D01014",
    "listing_date": "2017-10-16"
  },
  {
    "symbol": "GODREJCP",
    "name": "Godrej Consumer Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE102D01028",
    "listing_date": "2001-06-20"
  },
  {
    "symbol": "GODREJIND",
    "name": "Godrej Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE233A01035",
    "listing_date": "2003-02-25"
  },
  {
    "symbol": "GODREJPROP",
    "name": "Godrej Properties Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE484J01027",
    "listing_date": "2010-01-05"
  },
  {
    "symbol": "GOKEX",
    "name": "Gokaldas Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE887G01027",
    "listing_date": "2005-04-27"
  },
  {
    "symbol": "GOKUL",
    "name": "Gokul Refoils and Solvent Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE020J01029",
    "listing_date": "2008-06-04"
  },
  {
    "symbol": "GOKULAGRO",
    "name": "Gokul Agro Resources Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE314T01033",
    "listing_date": "2016-03-11"
  },
  {
    "symbol": "GOLDIAM",
    "name": "Goldiam International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE025B01025",
    "listing_date": "2005-08-29"
  },
  {
    "symbol": "GOLDTECH",
    "name": "AION-TECH SOLUTIONS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE805A01014",
    "listing_date": "2001-04-11"
  },
  {
    "symbol": "GOODLUCK",
    "name": "Goodluck India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE127I01024",
    "listing_date": "2015-01-08"
  },
  {
    "symbol": "GOODYEAR",
    "name": "Goodyear India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE533A01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "GOPAL",
    "name": "Gopal Snacks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0L9R01028",
    "listing_date": "2024-03-14"
  },
  {
    "symbol": "GOYALALUM",
    "name": "Goyal Aluminiums Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE705X01026",
    "listing_date": "2022-11-04"
  },
  {
    "symbol": "GPIL",
    "name": "Godawari Power And Ispat limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE177H01039",
    "listing_date": "2006-04-25"
  },
  {
    "symbol": "GPPL",
    "name": "Gujarat Pipavav Port Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE517F01014",
    "listing_date": "2010-09-09"
  },
  {
    "symbol": "GPTHEALTH",
    "name": "GPT Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE486R01017",
    "listing_date": "2024-02-29"
  },
  {
    "symbol": "GPTINFRA",
    "name": "GPT Infraprojects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE390G01014",
    "listing_date": "2016-07-11"
  },
  {
    "symbol": "GRADIENTE",
    "name": "Gradiente Infotainment Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE361K01017",
    "listing_date": "2026-05-08"
  },
  {
    "symbol": "GRANDOAK",
    "name": "Grand Oak Canyons Distillery Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE926B01016",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "GRANULES",
    "name": "Granules India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE101D01020",
    "listing_date": "2005-06-20"
  },
  {
    "symbol": "GRAPHITE",
    "name": "Graphite India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE371A01025",
    "listing_date": "2003-02-07"
  },
  {
    "symbol": "GRASIM",
    "name": "Grasim Industries Limited",
    "sector": "Materials",
    "industry": "Diversified",
    "isin": "INE047A01021",
    "listing_date": "1992-05-22"
  },
  {
    "symbol": "GRAUWEIL",
    "name": "Grauer & Weil India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE266D01021",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "GRAVISSHO",
    "name": "Graviss Hospitality Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE214F01026",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "GRAVITA",
    "name": "Gravita India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE024L01027",
    "listing_date": "2010-11-16"
  },
  {
    "symbol": "GREAVESCOT",
    "name": "Greaves Cotton Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE224A01026",
    "listing_date": "2004-09-09"
  },
  {
    "symbol": "GREENLAM",
    "name": "Greenlam Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE544R01021",
    "listing_date": "2015-03-02"
  },
  {
    "symbol": "GREENPANEL",
    "name": "Greenpanel Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE08ZM01014",
    "listing_date": "2019-10-23"
  },
  {
    "symbol": "GREENPLY",
    "name": "Greenply Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE461C01038",
    "listing_date": "1996-03-06"
  },
  {
    "symbol": "GREENPOWER",
    "name": "Orient Green Power Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE999K01014",
    "listing_date": "2010-10-08"
  },
  {
    "symbol": "GRINDWELL",
    "name": "Grindwell Norton Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE536A01023",
    "listing_date": "2006-09-11"
  },
  {
    "symbol": "GRINFRA",
    "name": "G R Infraprojects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE201P01022",
    "listing_date": "2021-07-19"
  },
  {
    "symbol": "GRMOVER",
    "name": "GRM Overseas Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE192H01020",
    "listing_date": "2022-09-07"
  },
  {
    "symbol": "GROBTEA",
    "name": "The Grob Tea Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE646C01018",
    "listing_date": "2016-07-14"
  },
  {
    "symbol": "GROWW",
    "name": "Billionbrains Garage Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0HOQ01053",
    "listing_date": "2025-11-12"
  },
  {
    "symbol": "GRPLTD",
    "name": "GRP Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE137I01015",
    "listing_date": "2015-02-12"
  },
  {
    "symbol": "GRSE",
    "name": "Garden Reach Shipbuilders & Engineers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE382Z01011",
    "listing_date": "2018-10-10"
  },
  {
    "symbol": "GRWRHITECH",
    "name": "Garware Hi-Tech Films Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE291A01017",
    "listing_date": "2022-02-03"
  },
  {
    "symbol": "GSFC",
    "name": "Gujarat State Fertilizers & Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE026A01025",
    "listing_date": "1995-09-06"
  },
  {
    "symbol": "GSLSU",
    "name": "Global Surfaces Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JSX01015",
    "listing_date": "2023-03-23"
  },
  {
    "symbol": "GSPCROP",
    "name": "GSP Crop Science Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE713R01022",
    "listing_date": "2026-03-24"
  },
  {
    "symbol": "GSS",
    "name": "GSS Infotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE871H01011",
    "listing_date": "2008-03-07"
  },
  {
    "symbol": "GTECJAINX",
    "name": "G-TEC JAINX EDUCATION LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE586X01012",
    "listing_date": "2020-11-13"
  },
  {
    "symbol": "GTL",
    "name": "GTL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE043A01012",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "GTLINFRA",
    "name": "GTL Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE221H01019",
    "listing_date": "2006-11-09"
  },
  {
    "symbol": "GTPL",
    "name": "GTPL Hathway Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE869I01013",
    "listing_date": "2017-07-04"
  },
  {
    "symbol": "GUFICBIO",
    "name": "Gufic Biosciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE742B01025",
    "listing_date": "2004-10-19"
  },
  {
    "symbol": "GUJALKALI",
    "name": "Gujarat Alkalies and Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE186A01019",
    "listing_date": "1997-08-07"
  },
  {
    "symbol": "GUJAPOLLO",
    "name": "Gujarat Apollo Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE826C01016",
    "listing_date": "2007-06-04"
  },
  {
    "symbol": "GUJENERGY",
    "name": "GUJARAT ENERGY LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE844O01030",
    "listing_date": "2015-09-15"
  },
  {
    "symbol": "GUJRAFFIA",
    "name": "Gujarat Raffia Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE610B01024",
    "listing_date": "1996-10-09"
  },
  {
    "symbol": "GUJTHEM",
    "name": "Gujarat Themis Biosyn Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE942C01045",
    "listing_date": "2025-02-25"
  },
  {
    "symbol": "GULFOILLUB",
    "name": "Gulf Oil Lubricants India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE635Q01029",
    "listing_date": "2014-07-31"
  },
  {
    "symbol": "GULFPETRO",
    "name": "GP Petroleums Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE586G01017",
    "listing_date": "2004-09-24"
  },
  {
    "symbol": "GULPOLY",
    "name": "Gulshan Polyols Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE255D01024",
    "listing_date": "2015-01-28"
  },
  {
    "symbol": "GVKPIL",
    "name": "GVK Power & Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE251H01024",
    "listing_date": "2006-02-27"
  },
  {
    "symbol": "GVPIL",
    "name": "GE Power India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE878A01011",
    "listing_date": "2000-04-19"
  },
  {
    "symbol": "GVPTECH",
    "name": "GVP Infotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE382T01030",
    "listing_date": "2022-09-06"
  },
  {
    "symbol": "GVT&D",
    "name": "GE Vernova T&D India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE200A01026",
    "listing_date": "2008-06-30"
  },
  {
    "symbol": "HAL",
    "name": "Hindustan Aeronautics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE066F01020",
    "listing_date": "2018-03-28"
  },
  {
    "symbol": "HALDER",
    "name": "Halder Venture Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE115S01010",
    "listing_date": "2026-01-19"
  },
  {
    "symbol": "HALDYNGL",
    "name": "Haldyn Glass Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE506D01020",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "HALEOSLABS",
    "name": "HALEOS LABS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE320X01016",
    "listing_date": "2017-08-17"
  },
  {
    "symbol": "HAPPSTMNDS",
    "name": "Happiest Minds Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE419U01012",
    "listing_date": "2020-09-17"
  },
  {
    "symbol": "HAPPYFORGE",
    "name": "Happy Forgings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE330T01021",
    "listing_date": "2023-12-27"
  },
  {
    "symbol": "HARDWYN",
    "name": "Hardwyn India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE626Z01029",
    "listing_date": "2022-04-12"
  },
  {
    "symbol": "HARIOMPIPE",
    "name": "Hariom Pipe Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00EV01017",
    "listing_date": "2022-04-13"
  },
  {
    "symbol": "HARRMALAYA",
    "name": "Harrisons  Malayalam Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE544A01019",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "HARSHA",
    "name": "Harsha Engineers International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JUS01029",
    "listing_date": "2022-09-26"
  },
  {
    "symbol": "HATHWAY",
    "name": "Hathway Cable & Datacom Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE982F01036",
    "listing_date": "2010-02-25"
  },
  {
    "symbol": "HATSUN",
    "name": "Hatsun Agro Product Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE473B01035",
    "listing_date": "2014-06-20"
  },
  {
    "symbol": "HAVELLS",
    "name": "Havells India Limited",
    "sector": "Consumer Discretionary",
    "industry": "Electrical Equipment",
    "isin": "INE176B01034",
    "listing_date": "2007-12-07"
  },
  {
    "symbol": "HAVISHA",
    "name": "Sri Havisha Hospitality and Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE293B01029",
    "listing_date": "2000-02-16"
  },
  {
    "symbol": "HAWKINCOOK",
    "name": "Hawkins Cookers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE979B01015",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "HBESD",
    "name": "HB Estate Developers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE640B01021",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "HBLENGINE",
    "name": "HBL Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE292B01021",
    "listing_date": "2007-01-04"
  },
  {
    "symbol": "HBSL",
    "name": "HB Stockholdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE550B01022",
    "listing_date": "2018-07-23"
  },
  {
    "symbol": "HCC",
    "name": "Hindustan Construction Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE549A01026",
    "listing_date": "2003-04-01"
  },
  {
    "symbol": "HCG",
    "name": "Healthcare Global Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE075I01017",
    "listing_date": "2016-03-30"
  },
  {
    "symbol": "HCL-INSYS",
    "name": "HCL Infosystems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE236A01020",
    "listing_date": "1997-01-01"
  },
  {
    "symbol": "HCLTECH",
    "name": "HCL Technologies Limited",
    "sector": "Information Technology",
    "industry": "IT Services",
    "isin": "INE860A01027",
    "listing_date": "1999-02-23"
  },
  {
    "symbol": "HDBFS",
    "name": "HDB Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE756I01012",
    "listing_date": "2025-07-02"
  },
  {
    "symbol": "HDFCAMC",
    "name": "HDFC Asset Management Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE127D01025",
    "listing_date": "2018-08-06"
  },
  {
    "symbol": "HDFCBANK",
    "name": "HDFC Bank Limited",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE040A01034",
    "listing_date": "1995-04-03"
  },
  {
    "symbol": "HDFCLIFE",
    "name": "HDFC Life Insurance Company Limited",
    "sector": "Financials",
    "industry": "Insurance",
    "isin": "INE795G01014",
    "listing_date": "2000-10-16"
  },
  {
    "symbol": "HEADSUP",
    "name": "Heads UP Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE759V01019",
    "listing_date": "2016-12-14"
  },
  {
    "symbol": "HEALTHX",
    "name": "Health X Platform Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE019J01013",
    "listing_date": "2010-10-05"
  },
  {
    "symbol": "HECPROJECT",
    "name": "HEC Infra Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE558R01013",
    "listing_date": "2021-12-30"
  },
  {
    "symbol": "HEGAM",
    "name": "HEG Advanced Materials Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE545A01024",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "HEIDELBERG",
    "name": "HeidelbergCement India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE578A01017",
    "listing_date": "1995-03-15"
  },
  {
    "symbol": "HEMIPROP",
    "name": "Hemisphere Properties India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0AJG01018",
    "listing_date": "2020-10-22"
  },
  {
    "symbol": "HERANBA",
    "name": "Heranba Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE694N01015",
    "listing_date": "2021-03-05"
  },
  {
    "symbol": "HERITGFOOD",
    "name": "Heritage Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE978A01027",
    "listing_date": "1996-11-27"
  },
  {
    "symbol": "HEROMOTOCO",
    "name": "Hero MotoCorp Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automobiles",
    "isin": "INE158A01026",
    "listing_date": "1999-05-06"
  },
  {
    "symbol": "HESTERBIO",
    "name": "Hester Biosciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE782E01017",
    "listing_date": "2015-03-13"
  },
  {
    "symbol": "HEXATRADEX",
    "name": "Hexa Tradex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE750M01017",
    "listing_date": "2012-04-20"
  },
  {
    "symbol": "HEXT",
    "name": "Hexaware Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE093A01041",
    "listing_date": "2025-02-19"
  },
  {
    "symbol": "HFCL",
    "name": "HFCL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE548A01028",
    "listing_date": "2011-03-09"
  },
  {
    "symbol": "HGINFRA",
    "name": "H.G. Infra Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE926X01010",
    "listing_date": "2018-03-09"
  },
  {
    "symbol": "HGM",
    "name": "HandsOn Global Management (HGM) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE596H01014",
    "listing_date": "2006-09-27"
  },
  {
    "symbol": "HGS",
    "name": "Hinduja Global Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE170I01016",
    "listing_date": "2007-06-19"
  },
  {
    "symbol": "HIKAL",
    "name": "Hikal Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE475B01022",
    "listing_date": "2001-02-14"
  },
  {
    "symbol": "HILINFRA",
    "name": "Highway Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00RL01028",
    "listing_date": "2025-08-12"
  },
  {
    "symbol": "HILTON",
    "name": "Hilton Metal Forging Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE788H01017",
    "listing_date": "2007-05-24"
  },
  {
    "symbol": "HIMATSEIDE",
    "name": "Himatsingka Seide Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE049A01027",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "HINDALCO",
    "name": "Hindalco Industries Limited",
    "sector": "Materials",
    "industry": "Metals & Mining",
    "isin": "INE038A01020",
    "listing_date": "1991-09-30"
  },
  {
    "symbol": "HINDCOMPOS",
    "name": "Hindustan Composites Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE310C01029",
    "listing_date": "1996-05-08"
  },
  {
    "symbol": "HINDCON",
    "name": "Hindcon Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE642Y01029",
    "listing_date": "2021-07-05"
  },
  {
    "symbol": "HINDCOPPER",
    "name": "Hindustan Copper Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE531E01026",
    "listing_date": "2010-09-15"
  },
  {
    "symbol": "HINDOILEXP",
    "name": "Hindustan Oil Exploration Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE345A01011",
    "listing_date": "2003-09-23"
  },
  {
    "symbol": "HINDPETRO",
    "name": "Hindustan Petroleum Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE094A01015",
    "listing_date": "1998-06-17"
  },
  {
    "symbol": "HINDUNILVR",
    "name": "Hindustan Unilever Limited",
    "sector": "Consumer Staples",
    "industry": "Personal Care & Household",
    "isin": "INE030A01027",
    "listing_date": "1993-08-02"
  },
  {
    "symbol": "HINDWAREAP",
    "name": "Hindware Home Innovation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE05AN01011",
    "listing_date": "2019-12-26"
  },
  {
    "symbol": "HINDZINC",
    "name": "Hindustan Zinc Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE267A01025",
    "listing_date": "2006-11-21"
  },
  {
    "symbol": "HIRECT",
    "name": "Hind Rectifiers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE835D01023",
    "listing_date": "2006-12-26"
  },
  {
    "symbol": "HISARMETAL",
    "name": "Hisar Metal Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE598C01011",
    "listing_date": "2017-01-05"
  },
  {
    "symbol": "HITECH",
    "name": "Hi-Tech Pipes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE106T01025",
    "listing_date": "2018-05-07"
  },
  {
    "symbol": "HITECHCORP",
    "name": "Hitech Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE120D01012",
    "listing_date": "2007-12-20"
  },
  {
    "symbol": "HITECHGEAR",
    "name": "The Hi-Tech Gears Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE127B01011",
    "listing_date": "2002-01-21"
  },
  {
    "symbol": "HLEGLAS",
    "name": "HLE Glascoat Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE461D01028",
    "listing_date": "2023-02-09"
  },
  {
    "symbol": "HLVLTD",
    "name": "HLV LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE102A01024",
    "listing_date": "1995-07-19"
  },
  {
    "symbol": "HMAAGRO",
    "name": "HMA Agro Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0ECP01024",
    "listing_date": "2023-07-04"
  },
  {
    "symbol": "HMVL",
    "name": "Hindustan Media Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE871K01015",
    "listing_date": "2010-07-21"
  },
  {
    "symbol": "HNDFDS",
    "name": "Hindustan Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE254N01026",
    "listing_date": "2023-06-06"
  },
  {
    "symbol": "HOMEFIRST",
    "name": "Home First Finance Company India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE481N01025",
    "listing_date": "2021-02-03"
  },
  {
    "symbol": "HONASA",
    "name": "Honasa Consumer Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0J5401028",
    "listing_date": "2023-11-07"
  },
  {
    "symbol": "HONAUT",
    "name": "Honeywell Automation India Limited",
    "sector": "Industrials",
    "industry": "Electrical Equipment",
    "isin": "INE671A01010",
    "listing_date": "1995-07-14"
  },
  {
    "symbol": "HONDAPOWER",
    "name": "Honda India Power Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE634A01018",
    "listing_date": "2003-04-01"
  },
  {
    "symbol": "HPAL",
    "name": "HP Adhesives Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0GSL01024",
    "listing_date": "2021-12-27"
  },
  {
    "symbol": "HPIL",
    "name": "Hindprakash Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE05X901010",
    "listing_date": "2022-11-07"
  },
  {
    "symbol": "HPL",
    "name": "HPL Electric & Power Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE495S01016",
    "listing_date": "2016-10-04"
  },
  {
    "symbol": "HSCL",
    "name": "Himadri Speciality Chemical Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE019C01026",
    "listing_date": "2007-03-02"
  },
  {
    "symbol": "HTMEDIA",
    "name": "HT Media Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE501G01024",
    "listing_date": "2005-09-01"
  },
  {
    "symbol": "HUBTOWN",
    "name": "Hubtown Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE703H01016",
    "listing_date": "2007-02-07"
  },
  {
    "symbol": "HUDCO",
    "name": "Housing & Urban Development Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE031A01017",
    "listing_date": "2017-05-19"
  },
  {
    "symbol": "HUHTAMAKI",
    "name": "Huhtamaki India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE275B01026",
    "listing_date": "2004-10-01"
  },
  {
    "symbol": "HYBRIDFIN",
    "name": "Hybrid Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE965B01022",
    "listing_date": "2022-12-05"
  },
  {
    "symbol": "HYUNDAI",
    "name": "Hyundai Motor India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0V6F01027",
    "listing_date": "2024-10-22"
  },
  {
    "symbol": "IBULLSLTD",
    "name": "Indiabulls Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE126M01010",
    "listing_date": "2011-08-18"
  },
  {
    "symbol": "ICDSLTD",
    "name": "ICDS Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE613B01010",
    "listing_date": "1999-11-17"
  },
  {
    "symbol": "ICEMAKE",
    "name": "Ice Make Refrigeration Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE520Y01019",
    "listing_date": "2020-10-12"
  },
  {
    "symbol": "ICICIAMC",
    "name": "ICICI Prudential Asset Management Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE346A01027",
    "listing_date": "2025-12-19"
  },
  {
    "symbol": "ICICIBANK",
    "name": "ICICI Bank Limited",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE090A01021",
    "listing_date": "1992-01-23"
  },
  {
    "symbol": "ICICIGI",
    "name": "ICICI Lombard General Insurance Company",
    "sector": "Financials",
    "industry": "Insurance",
    "isin": "INE765G01017",
    "listing_date": "2008-12-10"
  },
  {
    "symbol": "ICICILIFE",
    "name": "ICICI Life Insurance Limited",
    "sector": "Financials",
    "industry": "Insurance",
    "isin": "INE726G01019",
    "listing_date": "2016-10-28"
  },
  {
    "symbol": "ICIL",
    "name": "Indo Count Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE483B01026",
    "listing_date": "2005-09-12"
  },
  {
    "symbol": "ICRA",
    "name": "ICRA Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE725G01011",
    "listing_date": "2007-04-13"
  },
  {
    "symbol": "IDBI",
    "name": "IDBI Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE008A01015",
    "listing_date": "1995-09-20"
  },
  {
    "symbol": "IDEA",
    "name": "Idea Cellular Limited",
    "sector": "Telecommunications",
    "industry": "Telecom",
    "isin": "INE669E01016",
    "listing_date": "2007-10-25"
  },
  {
    "symbol": "IDEAFORGE",
    "name": "Ideaforge Technology Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE349Y01013",
    "listing_date": "2023-07-07"
  },
  {
    "symbol": "IDFCFIRSTB",
    "name": "IDFC FIRST Bank Limited",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE092T01019",
    "listing_date": "2015-10-23"
  },
  {
    "symbol": "IEX",
    "name": "Indian Energy Exchange Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE022Q01020",
    "listing_date": "2017-10-23"
  },
  {
    "symbol": "IFBAGRO",
    "name": "IFB Agro Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE076C01018",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "IFBIND",
    "name": "IFB Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE559A01017",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "IFCI",
    "name": "IFCI Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE039A01010",
    "listing_date": "1995-04-26"
  },
  {
    "symbol": "IFGLEXPOR",
    "name": "IFGL Refractories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE133Y01011",
    "listing_date": "2017-11-14"
  },
  {
    "symbol": "IGARASHI",
    "name": "Igarashi Motors India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE188B01013",
    "listing_date": "2003-10-09"
  },
  {
    "symbol": "IGCL",
    "name": "Indogulf Cropsciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE05J901018",
    "listing_date": "2025-07-03"
  },
  {
    "symbol": "IGIL",
    "name": "International Gemological Institute Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0Q9301021",
    "listing_date": "2024-12-20"
  },
  {
    "symbol": "IGL",
    "name": "Indraprastha Gas Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE203G01027",
    "listing_date": "2003-12-26"
  },
  {
    "symbol": "IGPL",
    "name": "IG Petrochemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE204A01010",
    "listing_date": "2007-01-29"
  },
  {
    "symbol": "IIFL",
    "name": "IIFL Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE530B01024",
    "listing_date": "2005-05-17"
  },
  {
    "symbol": "IIFLCAPS",
    "name": "IIFL Capital Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE489L01022",
    "listing_date": "2019-09-20"
  },
  {
    "symbol": "IITL",
    "name": "Industrial Investment Trust Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE886A01014",
    "listing_date": "2010-08-17"
  },
  {
    "symbol": "IKIO",
    "name": "IKIO Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LOJ01019",
    "listing_date": "2023-06-16"
  },
  {
    "symbol": "IKS",
    "name": "Inventurus Knowledge Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE115Q01022",
    "listing_date": "2024-12-19"
  },
  {
    "symbol": "IMAGICAA",
    "name": "Imagicaaworld Entertainment Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE172N01012",
    "listing_date": "2015-04-06"
  },
  {
    "symbol": "IMFA",
    "name": "Indian Metals & Ferro Alloys Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE919H01018",
    "listing_date": "2010-07-23"
  },
  {
    "symbol": "IMPAL",
    "name": "India Motor Parts and Accessories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE547E01014",
    "listing_date": "2005-10-07"
  },
  {
    "symbol": "INA",
    "name": "Insolation Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LGX01024",
    "listing_date": "2026-03-09"
  },
  {
    "symbol": "INCREDIBLE",
    "name": "INCREDIBLE INDUSTRIES LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE452L01012",
    "listing_date": "2016-07-01"
  },
  {
    "symbol": "INDBANK",
    "name": "Indbank Merchant Banking Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE841B01017",
    "listing_date": "2008-10-08"
  },
  {
    "symbol": "INDGN",
    "name": "Indegene Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE065X01017",
    "listing_date": "2024-05-13"
  },
  {
    "symbol": "INDHOTEL",
    "name": "The Indian Hotels Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE053A01029",
    "listing_date": "1996-07-03"
  },
  {
    "symbol": "INDIACEM",
    "name": "The India Cements Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE383A01012",
    "listing_date": "2000-05-31"
  },
  {
    "symbol": "INDIAGLYCO",
    "name": "India Glycols Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE560A01023",
    "listing_date": "2005-07-01"
  },
  {
    "symbol": "INDIAMART",
    "name": "Indiamart Intermesh Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE933S01016",
    "listing_date": "2019-07-04"
  },
  {
    "symbol": "INDIANB",
    "name": "Indian Bank",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE562A01011",
    "listing_date": "2007-03-01"
  },
  {
    "symbol": "INDIANCARD",
    "name": "Indian Card Clothing Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE061A01014",
    "listing_date": "1997-01-08"
  },
  {
    "symbol": "INDIANHUME",
    "name": "Indian Hume Pipe Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE323C01030",
    "listing_date": "1995-08-30"
  },
  {
    "symbol": "INDIASHLTR",
    "name": "India Shelter Finance Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE922K01024",
    "listing_date": "2023-12-20"
  },
  {
    "symbol": "INDIGO",
    "name": "InterGlobe Aviation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE646L01027",
    "listing_date": "2015-11-10"
  },
  {
    "symbol": "INDIGOPNTS",
    "name": "Indigo Paints Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE09VQ01012",
    "listing_date": "2021-02-02"
  },
  {
    "symbol": "INDIQUBE",
    "name": "Indiqube Spaces Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE06ST01018",
    "listing_date": "2025-07-30"
  },
  {
    "symbol": "INDNIPPON",
    "name": "India Nippon Electricals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE092B01025",
    "listing_date": "1997-05-07"
  },
  {
    "symbol": "INDOAMIN",
    "name": "Indo Amines Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE760F01028",
    "listing_date": "2022-04-29"
  },
  {
    "symbol": "INDOBORAX",
    "name": "Indo Borax & Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE803D01021",
    "listing_date": "2022-03-29"
  },
  {
    "symbol": "INDOCO",
    "name": "Indoco Remedies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE873D01024",
    "listing_date": "2005-01-14"
  },
  {
    "symbol": "INDOFARM",
    "name": "Indo Farm Equipment Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE622H01018",
    "listing_date": "2025-01-07"
  },
  {
    "symbol": "INDORAMA",
    "name": "Indo Rama Synthetics (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE156A01020",
    "listing_date": "2003-06-20"
  },
  {
    "symbol": "INDOSTAR",
    "name": "IndoStar Capital Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE896L01010",
    "listing_date": "2018-05-21"
  },
  {
    "symbol": "INDOTECH",
    "name": "Indo Tech Transformers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE332H01014",
    "listing_date": "2006-03-16"
  },
  {
    "symbol": "INDOTHAI",
    "name": "Indo Thai Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE337M01021",
    "listing_date": "2011-11-02"
  },
  {
    "symbol": "INDOUS",
    "name": "Indo Us Biotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE250Z01010",
    "listing_date": "2024-09-27"
  },
  {
    "symbol": "INDOWIND",
    "name": "Indowind Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE227G01018",
    "listing_date": "2007-09-14"
  },
  {
    "symbol": "INDPRUD",
    "name": "Industrial & Prudential Investment Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE620D01011",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "INDRAMEDCO",
    "name": "Indraprastha Medical Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE681B01017",
    "listing_date": "1997-04-17"
  },
  {
    "symbol": "INDSWFTLAB",
    "name": "Ind-Swift Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE915B01019",
    "listing_date": "1997-07-02"
  },
  {
    "symbol": "INDTERRAIN",
    "name": "Indian Terrain Fashions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE611L01021",
    "listing_date": "2011-03-11"
  },
  
  {
    "symbol": "INDUSINDBK",
    "name": "IndusInd Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE095A01012",
    "listing_date": "1998-01-28"
  },
  {
    "symbol": "INDUSTOWER",
    "name": "Indus Towers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE121J01017",
    "listing_date": "2012-12-28"
  },
  {
    "symbol": "INFOBEAN",
    "name": "InfoBeans Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE344S01016",
    "listing_date": "2019-07-15"
  },
  {
    "symbol": "INFOMEDIA",
    "name": "Infomedia Press Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE669A01022",
    "listing_date": "2006-10-12"
  },
  {
    "symbol": "INFY",
    "name": "Infosys Limited",
    "sector": "Information Technology",
    "industry": "IT Services",
    "isin": "INE009A01021",
    "listing_date": "1993-07-14"
  },
  {
    "symbol": "INGERRAND",
    "name": "Ingersoll Rand (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE177A01018",
    "listing_date": "1999-04-15"
  },
  {
    "symbol": "INNOVACAP",
    "name": "Innova Captab Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0DUT01020",
    "listing_date": "2023-12-29"
  },
  {
    "symbol": "INNOVANA",
    "name": "Innovana Thinklabs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE403Y01018",
    "listing_date": "2024-12-17"
  },
  {
    "symbol": "INNOVISION",
    "name": "Innovision Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0ADB01012",
    "listing_date": "2026-03-23"
  },
  {
    "symbol": "INOXGREEN",
    "name": "Inox Green Energy Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE510W01014",
    "listing_date": "2022-11-23"
  },
  {
    "symbol": "INOXINDIA",
    "name": "INOX India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE616N01034",
    "listing_date": "2023-12-21"
  },
  {
    "symbol": "INOXWIND",
    "name": "Inox Wind Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE066P01011",
    "listing_date": "2015-04-09"
  },
  {
    "symbol": "INSECTICID",
    "name": "Insecticides (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE070I01018",
    "listing_date": "2007-05-30"
  },
  {
    "symbol": "INSPIRISYS",
    "name": "Inspirisys Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE020G01017",
    "listing_date": "2006-10-30"
  },
  {
    "symbol": "INTELLECT",
    "name": "Intellect Design Arena Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE306R01017",
    "listing_date": "2014-12-18"
  },
  {
    "symbol": "INTENTECH",
    "name": "Intense Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE781A01025",
    "listing_date": "2017-03-23"
  },
  {
    "symbol": "INTERARCH",
    "name": "Interarch Building Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00M901026",
    "listing_date": "2024-08-26"
  },
  {
    "symbol": "INTLCONV",
    "name": "International Conveyors Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE575C01027",
    "listing_date": "2021-09-16"
  },
  {
    "symbol": "INVENTURE",
    "name": "Inventure Growth & Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE878H01024",
    "listing_date": "2011-08-04"
  },
  {
    "symbol": "INVPRECQ",
    "name": "Investment & Precision Castings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE155E01016",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "IOB",
    "name": "Indian Overseas Bank",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE565A01014",
    "listing_date": "2000-12-07"
  },
  {
    "symbol": "IOC",
    "name": "Indian Oil Corporation Limited",
    "sector": "Energy",
    "industry": "Oil & Gas",
    "isin": "INE242A01010",
    "listing_date": "1995-11-09"
  },
  {
    "symbol": "IOLCP",
    "name": "IOL Chemicals and Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE485C01029",
    "listing_date": "2010-11-08"
  },
  {
    "symbol": "IONEXCHANG",
    "name": "ION Exchange (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE570A01022",
    "listing_date": "2022-02-22"
  },
  {
    "symbol": "IPCALAB",
    "name": "IPCA Laboratories Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals",
    "isin": "INE571A01038",
    "listing_date": "1996-09-26"
  },
  {
    "symbol": "IPL",
    "name": "India Pesticides Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0D6701023",
    "listing_date": "2021-07-05"
  },
  {
    "symbol": "IRB",
    "name": "IRB Infrastructure Developers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE821I01022",
    "listing_date": "2008-02-25"
  },
  {
    "symbol": "IRCON",
    "name": "Ircon International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE962Y01021",
    "listing_date": "2018-09-28"
  },
  {
    "symbol": "IRCTC",
    "name": "Indian Railway Catering And Tourism Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE335Y01020",
    "listing_date": "2019-10-14"
  },
  {
    "symbol": "IREDA",
    "name": "Indian Renewable Energy Development Agency Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE202E01016",
    "listing_date": "2023-11-29"
  },
  {
    "symbol": "IRFC",
    "name": "Indian Railway Finance Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE053F01010",
    "listing_date": "2021-01-29"
  },
  {
    "symbol": "IRIS",
    "name": "IRIS RegTech Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE864K01010",
    "listing_date": "2021-11-08"
  },
  {
    "symbol": "IRISDOREME",
    "name": "Iris Clothings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01GN01025",
    "listing_date": "2021-02-22"
  },
  {
    "symbol": "IRMENERGY",
    "name": "IRM Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE07U701015",
    "listing_date": "2023-10-26"
  },
  {
    "symbol": "ISFT",
    "name": "Intrasoft Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE566K01011",
    "listing_date": "2010-04-12"
  },
  {
    "symbol": "ISGEC",
    "name": "Isgec Heavy Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE858B01029",
    "listing_date": "2021-05-05"
  },
  {
    "symbol": "ISHANCH",
    "name": "Ishan Dyes and Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE561M01018",
    "listing_date": "2025-03-24"
  },
  {
    "symbol": "ITC",
    "name": "ITC Limited",
    "sector": "Consumer Staples",
    "industry": "Diversified",
    "isin": "INE154A01025",
    "listing_date": "1991-08-13"
  },
  {
    "symbol": "ITCHOTELS",
    "name": "ITC Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE379A01028",
    "listing_date": "2025-01-29"
  },
  {
    "symbol": "ITDC",
    "name": "India Tourism Development Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE353K01014",
    "listing_date": "2016-12-30"
  },
  {
    "symbol": "ITI",
    "name": "ITI Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE248A01017",
    "listing_date": "2003-09-15"
  },
  {
    "symbol": "IVALUE",
    "name": "Ivalue Infosolutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE056801025",
    "listing_date": "2025-09-25"
  },
  {
    "symbol": "IVC",
    "name": "IL&FS Investment Managers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE050B01023",
    "listing_date": "1999-09-15"
  },
  {
    "symbol": "IVP",
    "name": "IVP Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE043C01018",
    "listing_date": "1995-09-13"
  },
  {
    "symbol": "IWP",
    "name": "The Indian Wood Products Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE586E01020",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "IXIGO",
    "name": "Le Travenues Technology Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0HV901016",
    "listing_date": "2024-06-18"
  },
  {
    "symbol": "IZMO",
    "name": "IZMO Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE848A01014",
    "listing_date": "2007-02-05"
  },
  {
    "symbol": "J&KBANK",
    "name": "The Jammu & Kashmir Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE168A01041",
    "listing_date": "1998-07-22"
  },
  {
    "symbol": "JAGRAN",
    "name": "Jagran Prakashan Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE199G01027",
    "listing_date": "2006-02-22"
  },
  {
    "symbol": "JAGSNPHARM",
    "name": "Jagsonpal Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE048B01035",
    "listing_date": "2000-03-01"
  },
  {
    "symbol": "JAIBALAJI",
    "name": "Jai Balaji Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE091G01026",
    "listing_date": "2003-12-09"
  },
  {
    "symbol": "JAICORPLTD",
    "name": "Jai Corp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE070D01027",
    "listing_date": "1997-11-26"
  },
  {
    "symbol": "JAINREC",
    "name": "Jain Resource Recycling Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0YD401026",
    "listing_date": "2025-10-01"
  },
  {
    "symbol": "JAIPURKURT",
    "name": "Nandani Creation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE696V01013",
    "listing_date": "2021-09-02"
  },
  {
    "symbol": "JAMNAAUTO",
    "name": "Jamna Auto Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE039C01032",
    "listing_date": "2010-12-10"
  },
  {
    "symbol": "JARO",
    "name": "Jaro Institute of Technology Management and Research Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00YJ01010",
    "listing_date": "2025-09-30"
  },
  {
    "symbol": "JASH",
    "name": "Jash Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE039O01029",
    "listing_date": "2019-10-30"
  },
  {
    "symbol": "JAYAGROGN",
    "name": "Jayant Agro Organics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE785A01026",
    "listing_date": "1996-04-17"
  },
  {
    "symbol": "JAYBARMARU",
    "name": "Jay Bharat Maruti Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE571B01036",
    "listing_date": "1996-01-03"
  },
  {
    "symbol": "JAYKAY",
    "name": "Jaykay Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE903A01025",
    "listing_date": "2025-12-03"
  },
  {
    "symbol": "JAYNECOIND",
    "name": "Jayaswal Neco Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE854B01010",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "JAYSREETEA",
    "name": "Jayshree Tea & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE364A01020",
    "listing_date": "1995-02-15"
  },
  {
    "symbol": "JBMA",
    "name": "JBM Auto Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE927D01051",
    "listing_date": "2004-12-17"
  },
  {
    "symbol": "JETFREIGHT",
    "name": "Jet Freight Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE982V01025",
    "listing_date": "2021-12-21"
  },
  {
    "symbol": "JGCHEM",
    "name": "J.G.Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0MB501011",
    "listing_date": "2024-03-13"
  },
  {
    "symbol": "JHS",
    "name": "JHS Svendgaard Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE544H01014",
    "listing_date": "2006-10-21"
  },
  {
    "symbol": "JINDALPHOT",
    "name": "Jindal Photo Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE796G01012",
    "listing_date": "2005-04-07"
  },
  {
    "symbol": "JINDALPOLY",
    "name": "Jindal Poly Films Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE197D01010",
    "listing_date": "2002-01-21"
  },
  {
    "symbol": "JINDALSAW",
    "name": "Jindal Saw Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE324A01032",
    "listing_date": "2003-04-29"
  },
  {
    "symbol": "JINDALSTEL",
    "name": "Jindal Steel & Power Limited",
    "sector": "Materials",
    "industry": "Steel",
    "isin": "INE749A01030",
    "listing_date": "2005-03-23"
  },
  {
    "symbol": "JINDRILL",
    "name": "Jindal Drilling And Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE742C01031",
    "listing_date": "2006-12-22"
  },
  {
    "symbol": "JINDWORLD",
    "name": "Jindal Worldwide Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE247D01039",
    "listing_date": "2010-11-25"
  },
  {
    "symbol": "JIOFIN",
    "name": "Jio Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE758E01017",
    "listing_date": "2023-08-21"
  },
  
  {
    "symbol": "JISLDVREQS",
    "name": "Jain Irrigation Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "IN9175A01010",
    "listing_date": "2011-11-30"
  },
  {
    "symbol": "JISLJALEQS",
    "name": "Jain Irrigation Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE175A01038",
    "listing_date": "2001-08-13"
  },
  {
    "symbol": "JITFINFRA",
    "name": "JITF Infralogistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE863T01013",
    "listing_date": "2017-02-27"
  },
  {
    "symbol": "JKCEMENT",
    "name": "JK Cement Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE823G01014",
    "listing_date": "2006-03-14"
  },
  {
    "symbol": "JKIL",
    "name": "J.Kumar Infraprojects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE576I01022",
    "listing_date": "2008-02-12"
  },
  {
    "symbol": "JKIPL",
    "name": "Jinkushal Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1FF001016",
    "listing_date": "2025-10-03"
  },
  {
    "symbol": "JKLAKSHMI",
    "name": "JK Lakshmi Cement Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE786A01032",
    "listing_date": "2006-06-19"
  },
  {
    "symbol": "JKPAPER",
    "name": "JK Paper Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE789E01012",
    "listing_date": "2005-06-16"
  },
  {
    "symbol": "JKTYRE",
    "name": "JK Tyre & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE573A01042",
    "listing_date": "2007-03-19"
  },
  {
    "symbol": "JLHL",
    "name": "Jupiter Life Line Hospitals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE682M01020",
    "listing_date": "2023-09-18"
  },
  {
    "symbol": "JMA",
    "name": "Jullundur Motor Agency (Delhi) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE412C01023",
    "listing_date": "2015-03-16"
  },
  {
    "symbol": "JMFINANCIL",
    "name": "JM Financial Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE780C01023",
    "listing_date": "2006-10-10"
  },
  {
    "symbol": "JNKINDIA",
    "name": "JNK India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0OAF01028",
    "listing_date": "2024-04-30"
  },
  {
    "symbol": "JOCIL",
    "name": "Jocil Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE839G01010",
    "listing_date": "2008-10-08"
  },
  {
    "symbol": "JPOLYINVST",
    "name": "Jindal Poly Investment and Finance Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE147P01019",
    "listing_date": "2013-11-11"
  },
  {
    "symbol": "JPPOWER",
    "name": "Jaiprakash Power Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE351F01018",
    "listing_date": "2005-04-18"
  },
  {
    "symbol": "JSFB",
    "name": "Jana Small Finance Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE953L01027",
    "listing_date": "2024-02-14"
  },
  {
    "symbol": "JSL",
    "name": "Jindal Stainless Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE220G01021",
    "listing_date": "2003-11-17"
  },
  {
    "symbol": "JSLL",
    "name": "Jeena Sikho Lifecare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0J5801029",
    "listing_date": "2025-08-11"
  },
  {
    "symbol": "JSWCEMENT",
    "name": "JSW Cement Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE718I01012",
    "listing_date": "2025-08-14"
  },
  {
    "symbol": "JSWDULUX",
    "name": "JSW Dulux Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE133A01029",
    "listing_date": "2001-06-28"
  },
  {
    "symbol": "JSWENERGY",
    "name": "JSW Energy Limited",
    "sector": "Energy",
    "industry": "Power Generation",
    "isin": "INE121E01018",
    "listing_date": "2006-11-06"
  },
  {
    "symbol": "JSWHL",
    "name": "JSW Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE824G01012",
    "listing_date": "2005-06-21"
  },
  {
    "symbol": "JSWINFRA",
    "name": "JSW Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE880J01026",
    "listing_date": "2023-10-03"
  },
  {
    "symbol": "JSWSTEEL",
    "name": "JSW Steel Limited",
    "sector": "Materials",
    "industry": "Steel",
    "isin": "INE019A01038",
    "listing_date": "1994-02-16"
  },
  {
    "symbol": "JTEKTINDIA",
    "name": "Jtekt India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE643A01035",
    "listing_date": "2004-01-12"
  },
  {
    "symbol": "JTLIND",
    "name": "JTL INDUSTRIES LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE391J01032",
    "listing_date": "2023-06-12"
  },
  {
    "symbol": "JUBLCPL",
    "name": "Jubilant Agri and Consumer Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03CC01015",
    "listing_date": "2025-02-14"
  },
  {
    "symbol": "JUBLFOOD",
    "name": "Jubilant Foodworks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE797F01020",
    "listing_date": "2010-02-08"
  },
  {
    "symbol": "JUBLINGREA",
    "name": "Jubilant Ingrevia Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0BY001018",
    "listing_date": "2021-03-19"
  },
  {
    "symbol": "JUBLPHARMA",
    "name": "Jubilant Pharmova Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE700A01033",
    "listing_date": "2003-06-16"
  },
  {
    "symbol": "JUNIPER",
    "name": "Juniper Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE696F01016",
    "listing_date": "2024-02-28"
  },
  {
    "symbol": "JUSTDIAL",
    "name": "Just Dial Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE599M01018",
    "listing_date": "2013-06-05"
  },
  {
    "symbol": "JWL",
    "name": "Jupiter Wagons Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE209L01016",
    "listing_date": "2010-10-18"
  },
  {
    "symbol": "JYOTHYLAB",
    "name": "Jyothy Labs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE668F01031",
    "listing_date": "2007-12-19"
  },
  {
    "symbol": "JYOTICNC",
    "name": "Jyoti CNC Automation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE980O01024",
    "listing_date": "2024-01-16"
  },
  {
    "symbol": "JYOTISTRUC",
    "name": "Jyoti Structures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE197A01024",
    "listing_date": "1995-07-19"
  },
  {
    "symbol": "KABRAEXTRU",
    "name": "Kabra Extrusion Technik Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE900B01029",
    "listing_date": "1995-09-06"
  },
  {
    "symbol": "KAJARIACER",
    "name": "Kajaria Ceramics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE217B01036",
    "listing_date": "2004-06-01"
  },
  {
    "symbol": "KAKATCEM",
    "name": "Kakatiya Cement Sugar & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE437B01014",
    "listing_date": "1995-12-13"
  },
  {
    "symbol": "KALAMANDIR",
    "name": "Sai Silks (Kalamandir) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE438K01021",
    "listing_date": "2023-09-27"
  },
  {
    "symbol": "KALPATARU",
    "name": "Kalpataru Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE227J01012",
    "listing_date": "2025-07-01"
  },
  {
    "symbol": "KALYANI",
    "name": "Kalyani Commercials Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE610E01010",
    "listing_date": "2017-02-13"
  },
  {
    "symbol": "KALYANIFRG",
    "name": "Kalyani Forge Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE314G01014",
    "listing_date": "2007-12-20"
  },
  {
    "symbol": "KALYANKJIL",
    "name": "Kalyan Jewellers India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE303R01014",
    "listing_date": "2021-03-26"
  },
  {
    "symbol": "KAMAHOLD",
    "name": "Kama Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE411F01010",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "KAMATHOTEL",
    "name": "Kamat Hotels (I) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE967C01018",
    "listing_date": "1996-05-29"
  },
  {
    "symbol": "KAMDHENU",
    "name": "Kamdhenu Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE390H01020",
    "listing_date": "2006-05-09"
  },
  {
    "symbol": "KAMOPAINTS",
    "name": "Kamdhenu Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0BTI01037",
    "listing_date": "2023-01-24"
  },
  {
    "symbol": "KANANIIND",
    "name": "Kanani Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE879E01037",
    "listing_date": "2011-12-14"
  },
  {
    "symbol": "KANCHI",
    "name": "Kanchi Karpooram Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE081G01019",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "KANORICHEM",
    "name": "Kanoria Chemicals & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE138C01024",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "KANPRPLA",
    "name": "Kanpur Plastipack Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE694E01014",
    "listing_date": "2021-01-01"
  },
  {
    "symbol": "KANSAINER",
    "name": "Kansai Nerolac Paints Limited",
    "sector": "Consumer Discretionary",
    "industry": "Paints",
    "isin": "INE531A01024",
    "listing_date": "1996-11-11"
  },
  {
    "symbol": "KAPSTON",
    "name": "Kapston Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE542Z01036",
    "listing_date": "2020-05-27"
  },
  {
    "symbol": "KARMAENG",
    "name": "Karma Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE725L01011",
    "listing_date": "2011-06-28"
  },
  {
    "symbol": "KARURVYSYA",
    "name": "Karur Vysya Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE036D01028",
    "listing_date": "2000-07-26"
  },
  {
    "symbol": "KAUSHALYA",
    "name": "Kaushalya Infrastructure Development Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE234I01028",
    "listing_date": "2007-12-14"
  },
  {
    "symbol": "KAVDEFENCE",
    "name": "Kavveri Defence & Wireless Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE641C01019",
    "listing_date": "2008-01-29"
  },
  {
    "symbol": "KAYA",
    "name": "Kaya Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE587G01015",
    "listing_date": "2015-08-14"
  },
  {
    "symbol": "KAYNES",
    "name": "Kaynes Technology India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE918Z01012",
    "listing_date": "2022-11-22"
  },
  {
    "symbol": "KCP",
    "name": "KCP Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE805C01028",
    "listing_date": "1997-04-09"
  },
  {
    "symbol": "KCPSUGIND",
    "name": "KCP Sugar and Industries Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE790B01024",
    "listing_date": "1997-06-11"
  },
  {
    "symbol": "KDDL",
    "name": "KDDL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE291D01011",
    "listing_date": "2016-03-23"
  },
  {
    "symbol": "KEC",
    "name": "KEC International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE389H01022",
    "listing_date": "2006-03-10"
  },
  {
    "symbol": "KECL",
    "name": "Kirloskar Electric Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE134B01017",
    "listing_date": "2010-03-09"
  },
  {
    "symbol": "KEEPLEARN",
    "name": "DSJ Keep Learning Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE055C01020",
    "listing_date": "1995-03-01"
  },
  {
    "symbol": "KEI",
    "name": "KEI Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE878B01027",
    "listing_date": "2006-03-23"
  },
  {
    "symbol": "KELLTONTEC",
    "name": "Kellton Tech Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE164B01030",
    "listing_date": "2016-03-02"
  },
  {
    "symbol": "KENNAMET",
    "name": "Kennametal India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE717A01029",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "KERNEX",
    "name": "Kernex Microsystems (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE202H01019",
    "listing_date": "2005-12-20"
  },
  {
    "symbol": "KESORAMIND",
    "name": "Kesoram Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE087A01019",
    "listing_date": "1995-09-06"
  },
  {
    "symbol": "KEYFINSERV",
    "name": "Keynote Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE681C01015",
    "listing_date": "1996-06-26"
  },
  {
    "symbol": "KFINTECH",
    "name": "Kfin Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE138Y01010",
    "listing_date": "2022-12-29"
  },
  {
    "symbol": "KHADIM",
    "name": "Khadim India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE834I01025",
    "listing_date": "2017-11-14"
  },
  {
    "symbol": "KHAICHEM",
    "name": "Khaitan Chemicals & Fertilizers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE745B01028",
    "listing_date": "2020-10-30"
  },
  {
    "symbol": "KHAITANLTD",
    "name": "Khaitan (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE731C01018",
    "listing_date": "1995-12-20"
  },
  {
    "symbol": "KHANDSE",
    "name": "Khandwala Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE060B01014",
    "listing_date": "2001-02-07"
  },
  {
    "symbol": "KICL",
    "name": "Kalyani Investment Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE029L01018",
    "listing_date": "2011-01-14"
  },
  {
    "symbol": "KILITCH",
    "name": "Kilitch Drugs (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE729D01010",
    "listing_date": "2010-09-29"
  },
  {
    "symbol": "KIMS",
    "name": "Krishna Institute of Medical Sciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE967H01025",
    "listing_date": "2021-06-28"
  },
  {
    "symbol": "KINGFA",
    "name": "Kingfa Science & Technology (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE473D01015",
    "listing_date": "2016-11-15"
  },
  {
    "symbol": "KIOCL",
    "name": "KIOCL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE880L01014",
    "listing_date": "2016-11-29"
  },
  {
    "symbol": "KIRANVYPAR",
    "name": "Kiran Vyapar Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE555P01013",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "KIRIINDUS",
    "name": "Kiri Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE415I01015",
    "listing_date": "2008-04-22"
  },
  {
    "symbol": "KIRLFER",
    "name": "Kirloskar Ferrous Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE884B01025",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "KIRLOSBROS",
    "name": "Kirloskar Brothers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE732A01036",
    "listing_date": "2010-04-20"
  },
  {
    "symbol": "KIRLOSENG",
    "name": "Kirloskar Oil Engines Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE146L01010",
    "listing_date": "2010-12-24"
  },
  {
    "symbol": "KIRLOSIND",
    "name": "Kirloskar Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE250A01039",
    "listing_date": "2010-06-24"
  },
  {
    "symbol": "KIRLPNU",
    "name": "Kirloskar Pneumatic Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE811A01038",
    "listing_date": "2023-04-26"
  },
  {
    "symbol": "KISSHT",
    "name": "OnEMI Technology Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE12F801023",
    "listing_date": "2026-05-08"
  },
  {
    "symbol": "KITEX",
    "name": "Kitex Garments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE602G01020",
    "listing_date": "2012-09-25"
  },
  {
    "symbol": "KKCL",
    "name": "Kewal Kiran Clothing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE401H01017",
    "listing_date": "2006-04-13"
  },
  {
    "symbol": "KLBRENG-B",
    "name": "Kilburn Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE338F01015",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "KMEW",
    "name": "Knowledge Marine & Engineering Works Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CJD01037",
    "listing_date": "2024-11-14"
  },
  {
    "symbol": "KMSUGAR",
    "name": "K.M.Sugar Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE157H01023",
    "listing_date": "2007-05-31"
  },
  {
    "symbol": "KNAGRI",
    "name": "KN Agri Resources Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0KNW01016",
    "listing_date": "2025-12-09"
  },
  {
    "symbol": "KNRCON",
    "name": "KNR Constructions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE634I01029",
    "listing_date": "2008-02-18"
  },
  {
    "symbol": "KOHINOOR",
    "name": "Kohinoor Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE080B01012",
    "listing_date": "1999-10-20"
  },
  {
    "symbol": "KOKUYOCMLN",
    "name": "Kokuyo Camlin Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE760A01029",
    "listing_date": "2008-07-28"
  },
  {
    "symbol": "KOLTEPATIL",
    "name": "Kolte - Patil Developers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE094I01018",
    "listing_date": "2007-12-13"
  },
  {
    "symbol": "KOPRAN",
    "name": "Kopran Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE082A01010",
    "listing_date": "1999-06-09"
  },
  
  {
    "symbol": "KOTAKBANK",
    "name": "Kotak Mahindra Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE237A01036",
    "listing_date": "1995-12-20"
  },
  {
    "symbol": "KOTARISUG",
    "name": "Kothari Sugars And Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE419A01022",
    "listing_date": "2004-12-13"
  },
  {
    "symbol": "KOTHARIPET",
    "name": "Kothari Petrochemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE720A01015",
    "listing_date": "1996-11-02"
  },
  {
    "symbol": "KOTHARIPRO",
    "name": "Kothari Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE823A01017",
    "listing_date": "1998-06-03"
  },
  {
    "symbol": "KOTIC",
    "name": "Kothari Industrial Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE972A01020",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "KOTYARK",
    "name": "Kotyark Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0J0B01017",
    "listing_date": "2026-03-12"
  },
  {
    "symbol": "KOVAI",
    "name": "Kovai Medical Center & Hospital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE177F01017",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "KPEL",
    "name": "K.P. Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE127T01021",
    "listing_date": "2024-11-14"
  },
  {
    "symbol": "KPIGREEN",
    "name": "KPI Green Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE542W01025",
    "listing_date": "2021-07-27"
  },
  {
    "symbol": "KPIL",
    "name": "Kalpataru Projects International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE220B01022",
    "listing_date": "2000-12-15"
  },
  {
    "symbol": "KPITTECH",
    "name": "KPIT Technologies Limited",
    "sector": "Information Technology",
    "industry": "IT Services",
    "isin": "INE04I401011",
    "listing_date": "2006-01-09"
  },
  {
    "symbol": "KPL",
    "name": "Kwality Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE552U01010",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "KPRMILL",
    "name": "K.P.R. Mill Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE930H01031",
    "listing_date": "2007-08-28"
  },
  {
    "symbol": "KRBL",
    "name": "KRBL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE001B01026",
    "listing_date": "2002-01-21"
  },
  {
    "symbol": "KREBSBIO",
    "name": "Krebs Biochemicals and Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE268B01013",
    "listing_date": "1996-01-03"
  },
  {
    "symbol": "KRIDHANINF",
    "name": "Kridhan Infra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE524L01026",
    "listing_date": "2015-12-11"
  },
  {
    "symbol": "KRISHANA",
    "name": "Krishana Phoschem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE506W01020",
    "listing_date": "2019-08-22"
  },
  {
    "symbol": "KRISHIVAL",
    "name": "Krishival Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0GGO01015",
    "listing_date": "2025-06-20"
  },
  {
    "symbol": "KRISHNADEF",
    "name": "Krishna Defence And Allied Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0J5601015",
    "listing_date": "2025-12-30"
  },
  {
    "symbol": "KRITI",
    "name": "Kriti Industries (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE479D01038",
    "listing_date": "2021-11-01"
  },
  {
    "symbol": "KRITIKA",
    "name": "Kritika Wires Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00Z501029",
    "listing_date": "2022-05-04"
  },
  {
    "symbol": "KRITINUT",
    "name": "Kriti Nutrients Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE798K01010",
    "listing_date": "2022-10-07"
  },
  {
    "symbol": "KRN",
    "name": "KRN Heat Exchanger and Refrigeration Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0Q3J01015",
    "listing_date": "2024-10-03"
  },
  {
    "symbol": "KRONOX",
    "name": "Kronox Lab Sciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0ATZ01017",
    "listing_date": "2024-06-10"
  },
  {
    "symbol": "KROSS",
    "name": "Kross Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0O6601022",
    "listing_date": "2024-09-16"
  },
  {
    "symbol": "KRSNAA",
    "name": "Krsnaa Diagnostics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE08LI01020",
    "listing_date": "2021-08-16"
  },
  {
    "symbol": "KRYSTAL",
    "name": "Krystal Integrated Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0QN801017",
    "listing_date": "2024-03-21"
  },
  {
    "symbol": "KSB",
    "name": "Ksb Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE999A01023",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "KSCL",
    "name": "Kaveri Seed Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE455I01029",
    "listing_date": "2007-10-04"
  },
  {
    "symbol": "KSHINTL",
    "name": "KSH International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE987S01020",
    "listing_date": "2025-12-23"
  },
  {
    "symbol": "KSHITIJPOL",
    "name": "Kshitij Polyline Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE013801027",
    "listing_date": "2022-07-27"
  },
  {
    "symbol": "KSL",
    "name": "Kalyani Steels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE907A01026",
    "listing_date": "2010-05-19"
  },
  {
    "symbol": "KSOLVES",
    "name": "Ksolves India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0D6I01023",
    "listing_date": "2022-09-23"
  },
  {
    "symbol": "KSR",
    "name": "KSR Footwear Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1SPP01016",
    "listing_date": "2025-11-27"
  },
  {
    "symbol": "KTKBANK",
    "name": "The Karnataka Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE614B01018",
    "listing_date": "2000-05-10"
  },
  {
    "symbol": "KUANTUM",
    "name": "Kuantum Papers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE529I01021",
    "listing_date": "2019-10-23"
  },
  {
    "symbol": "KWIL",
    "name": "Kwality Wall's (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE2KCE01013",
    "listing_date": "2026-02-16"
  },
  {
    "symbol": "LAGNAM",
    "name": "Lagnam Spintex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE548Z01017",
    "listing_date": "2021-09-30"
  },
  {
    "symbol": "LAHOTIOV",
    "name": "Lahoti Overseas Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE515C01023",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "MONTEIL",
    "name": "Lorenzini Apparels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE740X01023",
    "listing_date": "2023-04-10"
  },
  {
    "symbol": "LALPATHLAB",
    "name": "Dr. Lal Path Labs Ltd.",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE600L01024",
    "listing_date": "2015-12-23"
  },
  {
    "symbol": "LAMBODHARA",
    "name": "Lambodhara Textiles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE112F01022",
    "listing_date": "2015-02-04"
  },
  {
    "symbol": "LANCORHOL",
    "name": "Lancor Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE572G01025",
    "listing_date": "2024-03-12"
  },
  {
    "symbol": "LANDMARK",
    "name": "Landmark Cars Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE559R01029",
    "listing_date": "2022-12-23"
  },
  {
    "symbol": "LANDSMILL",
    "name": "Landsmill Green Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE688J01023",
    "listing_date": "2009-08-03"
  },
  {
    "symbol": "LAOPALA",
    "name": "La Opala RG Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE059D01020",
    "listing_date": "2007-03-16"
  },
  
  {
    "symbol": "LASA",
    "name": "Lasa Supergenerics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE670X01014",
    "listing_date": "2017-09-21"
  },
  {
    "symbol": "LATENTVIEW",
    "name": "Latent View Analytics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0I7C01011",
    "listing_date": "2021-11-23"
  },
  {
    "symbol": "LATTEYS",
    "name": "Latteys Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE262Z01023",
    "listing_date": "2023-05-23"
  },
  {
    "symbol": "LAURUSLABS",
    "name": "Laurus Labs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE947Q01028",
    "listing_date": "2016-12-19"
  },
  {
    "symbol": "LAXMICOT",
    "name": "Laxmi Cotspin Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE801V01019",
    "listing_date": "2021-11-12"
  },
  {
    "symbol": "LAXMIDENTL",
    "name": "Laxmi Dental Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0WO601020",
    "listing_date": "2025-01-20"
  },
  {
    "symbol": "LAXMIINDIA",
    "name": "Laxmi India Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE06WU01026",
    "listing_date": "2025-08-05"
  },
  {
    "symbol": "LCCINFOTEC",
    "name": "LCC Infotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE938A01021",
    "listing_date": "2000-03-02"
  },
  {
    "symbol": "LEMERITE",
    "name": "Le Merite Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0G1L01025",
    "listing_date": "2025-12-12"
  },
  {
    "symbol": "LEMONTREE",
    "name": "Lemon Tree Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE970X01018",
    "listing_date": "2018-04-09"
  },
  {
    "symbol": "LENSKART",
    "name": "Lenskart Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE956O01016",
    "listing_date": "2025-11-10"
  },
  {
    "symbol": "LEXUS",
    "name": "Lexus Granito (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE500X01013",
    "listing_date": "2023-03-13"
  },
  {
    "symbol": "LFIC",
    "name": "Lakshmi Finance & Industrial Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE850E01012",
    "listing_date": "2015-04-15"
  },
  {
    "symbol": "LGBBROSLTD",
    "name": "LG Balakrishnan & Bros Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE337A01034",
    "listing_date": "2010-03-30"
  },
  {
    "symbol": "LGEINDIA",
    "name": "LG Electronics India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE324D01010",
    "listing_date": "2025-10-14"
  },
  {
    "symbol": "LGHL",
    "name": "Laxmi Goldorna House Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE258Y01016",
    "listing_date": "2023-11-10"
  },
  {
    "symbol": "LIBAS",
    "name": "Libas Consumer Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE908V01012",
    "listing_date": "2019-07-23"
  },
  {
    "symbol": "LIBERTSHOE",
    "name": "Liberty Shoes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE557B01019",
    "listing_date": "1995-09-27"
  },
  {
    "symbol": "LICHSGFIN",
    "name": "LIC Housing Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE115A01026",
    "listing_date": "1998-07-29"
  },
  {
    "symbol": "LICI",
    "name": "Life Insurance Corporation of India",
    "sector": "Financials",
    "industry": "Insurance",
    "isin": "INE0J1Y01017",
    "listing_date": "2000-05-18"
  },
  {
    "symbol": "LIKHITHA",
    "name": "Likhitha Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE060901027",
    "listing_date": "2020-10-15"
  },
  {
    "symbol": "LINC",
    "name": "Linc Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE802B01027",
    "listing_date": "2015-03-09"
  },
  {
    "symbol": "LINCOLN",
    "name": "Lincoln Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE405C01035",
    "listing_date": "2015-12-17"
  },
  {
    "symbol": "LINDEINDIA",
    "name": "Linde India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE473A01011",
    "listing_date": "1999-06-16"
  },
  {
    "symbol": "LLOYDSENGG",
    "name": "LLOYDS ENGINEERING WORKS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE093R01011",
    "listing_date": "2016-07-18"
  },
  {
    "symbol": "LLOYDSENT",
    "name": "Lloyds Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE080I01025",
    "listing_date": "2024-10-17"
  },
  {
    "symbol": "LLOYDSME",
    "name": "Lloyds Metals And Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE281B01032",
    "listing_date": "2023-07-17"
  },
  {
    "symbol": "LMW",
    "name": "LMW Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE269B01029",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "LODHA",
    "name": "Macrotech Developers Limited",
    "sector": "Real Estate",
    "industry": "Real Estate Development",
    "isin": "INE670K01029",
    "listing_date": "2021-10-05"
  },
  {
    "symbol": "LOKESHMACH",
    "name": "Lokesh Machines Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE397H01017",
    "listing_date": "2006-05-05"
  },
  {
    "symbol": "LORDSCHLO",
    "name": "Lords Chloro Alkali Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE846D01012",
    "listing_date": "2023-08-28"
  },
  {
    "symbol": "LOTUSDEV",
    "name": "Sri Lotus Developers and Realty Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0V9Q01010",
    "listing_date": "2025-08-06"
  },
  {
    "symbol": "LOTUSEYE",
    "name": "Lotus Eye Hospital and Institute Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE947I01017",
    "listing_date": "2008-07-11"
  },
  {
    "symbol": "LOVABLE",
    "name": "Lovable Lingerie Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE597L01014",
    "listing_date": "2011-03-24"
  },
  {
    "symbol": "LOYALTEX",
    "name": "Loyal Textile Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE970D01010",
    "listing_date": "2022-08-11"
  },
  {
    "symbol": "LPDC",
    "name": "Landmark Property Development Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE197J01017",
    "listing_date": "2008-08-12"
  },
  {
    "symbol": "LT",
    "name": "Larsen & Toubro Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE018A01030",
    "listing_date": "2004-06-23"
  },
  {
    "symbol": "LTF",
    "name": "L&T Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE498L01015",
    "listing_date": "2011-08-12"
  },
  
  {
    "symbol": "LTFOODS",
    "name": "LT Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE818H01020",
    "listing_date": "2006-12-18"
  },
  
  {
    "symbol": "LTM",
    "name": "LTM Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE214T01019",
    "listing_date": "2016-07-21"
  },
  {
    "symbol": "LTTS",
    "name": "L&T Technology Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE010V01017",
    "listing_date": "2016-09-23"
  },
  {
    "symbol": "LUMAXIND",
    "name": "Lumax Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE162B01018",
    "listing_date": "1995-09-06"
  },
  {
    "symbol": "LUMAXTECH",
    "name": "Lumax Auto Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE872H01027",
    "listing_date": "2007-01-16"
  },
  {
    "symbol": "LUPIN",
    "name": "Lupin Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE326A01037",
    "listing_date": "2001-09-10"
  },
  {
    "symbol": "LUXIND",
    "name": "Lux Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE150G01020",
    "listing_date": "2015-11-30"
  },
  {
    "symbol": "LXCHEM",
    "name": "Laxmi Organic Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE576O01020",
    "listing_date": "2021-03-25"
  },
  {
    "symbol": "LYKALABS",
    "name": "Lyka Labs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE933A01014",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "AURUS",
    "name": "AURUS GEM CORPORATION LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE142K01011",
    "listing_date": "2013-11-05"
  },
  {
    "symbol": "M&M",
    "name": "Mahindra & Mahindra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE101A01026",
    "listing_date": "1996-01-03"
  },
  {
    "symbol": "M&MFIN",
    "name": "Mahindra & Mahindra Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE774D01024",
    "listing_date": "2006-03-17"
  },
  {
    "symbol": "MAANALU",
    "name": "Maan Aluminium Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE215I01027",
    "listing_date": "2007-10-22"
  },
  {
    "symbol": "MACPOWER",
    "name": "Macpower CNC Machines Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE155Z01011",
    "listing_date": "2020-08-19"
  },
  {
    "symbol": "MADHAV",
    "name": "Madhav Marbles and Granites Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE925C01016",
    "listing_date": "2007-12-20"
  },
  {
    "symbol": "MADHAVIPL",
    "name": "Madhav Infra Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE631R01026",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "MADHUCON",
    "name": "Madhucon Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE378D01032",
    "listing_date": "2006-10-05"
  },
  {
    "symbol": "MADRASFERT",
    "name": "Madras Fertilizers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE414A01015",
    "listing_date": "1997-07-25"
  },
  {
    "symbol": "MAFATIND",
    "name": "Mafatlal Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE270B01035",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "MAGADSUGAR",
    "name": "Magadh Sugar & Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE347W01011",
    "listing_date": "2017-07-28"
  },
  {
    "symbol": "MAGNUM",
    "name": "Magnum Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE387I01016",
    "listing_date": "2007-09-20"
  },
  {
    "symbol": "MAHABANK",
    "name": "Bank of Maharashtra",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE457A01014",
    "listing_date": "2004-04-12"
  },
  {
    "symbol": "MAHAPEXLTD",
    "name": "Maha Rashtra Apex Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE843B01013",
    "listing_date": "1998-01-21"
  },
  {
    "symbol": "MAHASTEEL",
    "name": "Mahamaya Steel Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE451L01014",
    "listing_date": "2016-07-01"
  },
  {
    "symbol": "MAHEPC",
    "name": "Mahindra EPC Irrigation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE215D01010",
    "listing_date": "2020-02-14"
  },
  {
    "symbol": "MAHESHWARI",
    "name": "Maheshwari Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE263W01010",
    "listing_date": "2019-04-15"
  },
  
  {
    "symbol": "MAHLIFE",
    "name": "Mahindra Lifespace Developers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE813A01018",
    "listing_date": "2000-05-10"
  },
  {
    "symbol": "MAHLOG",
    "name": "Mahindra Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE766P01016",
    "listing_date": "2017-11-10"
  },
  {
    "symbol": "BAJAJNIV",
    "name": "Maharashtra Scooters Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE288A01013",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "MAHSEAMLES",
    "name": "Maharashtra Seamless Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE271B01025",
    "listing_date": "2004-08-25"
  },
  {
    "symbol": "MAITHANALL",
    "name": "Maithan Alloys Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE683C01011",
    "listing_date": "2011-07-05"
  },
  {
    "symbol": "MAJESAUT",
    "name": "Majestic Auto Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE201B01022",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "MALLCOM",
    "name": "Mallcom (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE389C01015",
    "listing_date": "2022-02-02"
  },
  {
    "symbol": "MALUPAPER",
    "name": "Malu Paper Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE383H01017",
    "listing_date": "2006-04-05"
  },
  {
    "symbol": "MAMATA",
    "name": "Mamata Machinery Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0TO701015",
    "listing_date": "2024-12-27"
  },
  {
    "symbol": "MANAKALUCO",
    "name": "Manaksia Aluminium Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE859Q01017",
    "listing_date": "2015-03-30"
  },
  {
    "symbol": "MANAKCOAT",
    "name": "Manaksia Coated Metals & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE830Q01018",
    "listing_date": "2015-03-30"
  },
  {
    "symbol": "MANAKSIA",
    "name": "Manaksia Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE015D01022",
    "listing_date": "2008-01-08"
  },
  {
    "symbol": "MANAKSTEEL",
    "name": "Manaksia Steels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE824Q01011",
    "listing_date": "2015-03-30"
  },
  {
    "symbol": "MANALIPETC",
    "name": "Manali Petrochemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE201A01024",
    "listing_date": "2006-12-06"
  },
  {
    "symbol": "MANAPPURAM",
    "name": "Manappuram Finance Limited",
    "sector": "Financials",
    "industry": "Finance",
    "isin": "INE522D01027",
    "listing_date": "2008-10-17"
  },
  {
    "symbol": "MANBA",
    "name": "Manba Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE939X01013",
    "listing_date": "2024-09-30"
  },
  {
    "symbol": "MANCREDIT",
    "name": "Mangal Credit and Fincorp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE545L01039",
    "listing_date": "2024-08-16"
  },
  {
    "symbol": "MANGALAM",
    "name": "Mangalam Drugs And Organics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE584F01014",
    "listing_date": "2005-05-23"
  },
  {
    "symbol": "MANGLMCEM",
    "name": "Mangalam Cement Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE347A01017",
    "listing_date": "1996-01-03"
  },
  {
    "symbol": "MANINDS",
    "name": "Man Industries (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE993A01026",
    "listing_date": "2005-06-24"
  },
  {
    "symbol": "MANINFRA",
    "name": "Man Infraconstruction Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE949H01023",
    "listing_date": "2010-03-11"
  },
  {
    "symbol": "MANKIND",
    "name": "Mankind Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE634S01028",
    "listing_date": "2023-05-09"
  },
  {
    "symbol": "MANOMAY",
    "name": "Manomay Tex India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE784W01015",
    "listing_date": "2023-01-18"
  },
  {
    "symbol": "MANORAMA",
    "name": "Manorama Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00VM01036",
    "listing_date": "2022-07-01"
  },
  {
    "symbol": "MANORG",
    "name": "Mangalam Organics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE370D01013",
    "listing_date": "2021-11-02"
  },
  {
    "symbol": "MANUGRAPH",
    "name": "Manugraph India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE867A01022",
    "listing_date": "2006-09-14"
  },
  {
    "symbol": "MANYAVAR",
    "name": "Vedant Fashions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE825V01034",
    "listing_date": "2022-02-16"
  },
  {
    "symbol": "MAPMYINDIA",
    "name": "C.E. Info Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0BV301023",
    "listing_date": "2021-12-21"
  },
  {
    "symbol": "MARALOVER",
    "name": "Maral Overseas Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE882A01013",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "MARATHON",
    "name": "Marathon Nextgen Realty Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE182D01020",
    "listing_date": "2016-09-29"
  },
  {
    "symbol": "MARICO",
    "name": "Marico Limited",
    "sector": "Consumer Staples",
    "industry": "Personal Care",
    "isin": "INE196A01026",
    "listing_date": "1996-03-01"
  },
  {
    "symbol": "MARINE",
    "name": "Marine Electricals (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01JE01028",
    "listing_date": "2020-12-02"
  },
  {
    "symbol": "MARKOLINES",
    "name": "Markolines Pavement Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0FW001016",
    "listing_date": "2025-10-14"
  },
  {
    "symbol": "MARKSANS",
    "name": "Marksans Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE750C01026",
    "listing_date": "2002-01-21"
  },
  {
    "symbol": "MARSONS",
    "name": "Marsons Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE415B01044",
    "listing_date": "2026-03-13"
  },
  {
    "symbol": "MARUTI",
    "name": "Maruti Suzuki India Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automobiles",
    "isin": "INE585B01010",
    "listing_date": "2003-10-09"
  },
  {
    "symbol": "MASFIN",
    "name": "MAS Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE348L01012",
    "listing_date": "2017-10-18"
  },
  {
    "symbol": "MASKINVEST",
    "name": "Mask Investments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE885F01015",
    "listing_date": "2016-10-14"
  },
  {
    "symbol": "MASTEK",
    "name": "Mastek Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE759A01021",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "MASTERTR",
    "name": "Master Trust Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE677D01037",
    "listing_date": "2024-11-12"
  },
  {
    "symbol": "MATRIMONY",
    "name": "Matrimony.Com Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE866R01028",
    "listing_date": "2017-09-21"
  },
  {
    "symbol": "MAWANASUG",
    "name": "Mawana Sugars Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE636A01039",
    "listing_date": "2009-03-20"
  },
  {
    "symbol": "MAXESTATES",
    "name": "Max Estates Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03EI01018",
    "listing_date": "2023-10-30"
  },
  {
    "symbol": "MAXHEALTH",
    "name": "Max Healthcare Institute Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE027H01010",
    "listing_date": "2020-08-21"
  },
  {
    "symbol": "MAXIND",
    "name": "Max India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CG601016",
    "listing_date": "2020-08-28"
  },
  {
    "symbol": "MAYURUNIQ",
    "name": "Mayur Uniquoters Ltd",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE040D01038",
    "listing_date": "2012-09-25"
  },
  {
    "symbol": "MAZDA",
    "name": "Mazda Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE885E01042",
    "listing_date": "2016-11-01"
  },
  {
    "symbol": "MAZDOCK",
    "name": "Mazagon Dock Shipbuilders Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE249Z01020",
    "listing_date": "2020-10-12"
  },
  {
    "symbol": "MBAPL",
    "name": "Madhya Bharat Agro Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE900L01028",
    "listing_date": "2019-08-22"
  },
  {
    "symbol": "MBEL",
    "name": "M & B Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE08N601015",
    "listing_date": "2025-08-06"
  },
  {
    "symbol": "MBLINFRA",
    "name": "MBL Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE912H01013",
    "listing_date": "2010-01-11"
  },
  {
    "symbol": "MCCHRLS-B",
    "name": "Mac Charles India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE435D01014",
    "listing_date": "2026-04-20"
  },
  
  {
    "symbol": "MCL",
    "name": "Madhav Copper Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE813V01022",
    "listing_date": "2020-08-19"
  },
  {
    "symbol": "MCLEODRUSS",
    "name": "Mcleod Russel India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE942G01012",
    "listing_date": "2005-07-29"
  },
  {
    "symbol": "MCLOUD",
    "name": "Magellanic Cloud Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE613C01026",
    "listing_date": "2025-02-07"
  },
  {
    "symbol": "MCX",
    "name": "Multi Commodity Exchange of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE745G01043",
    "listing_date": "2012-03-09"
  },
  {
    "symbol": "MEDANTA",
    "name": "Global Health Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE474Q01031",
    "listing_date": "2022-11-16"
  },
  {
    "symbol": "MEDIASSIST",
    "name": "Medi Assist Healthcare Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE456Z01021",
    "listing_date": "2024-01-23"
  },
  {
    "symbol": "MEDICAMEQ",
    "name": "Medicamen Biotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE646B01010",
    "listing_date": "2021-10-27"
  },
  {
    "symbol": "MEDICO",
    "name": "Medico Remedies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE630Y01024",
    "listing_date": "2022-05-26"
  },
  {
    "symbol": "MEDPLUS",
    "name": "Medplus Health Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE804L01022",
    "listing_date": "2021-12-23"
  },
  {
    "symbol": "MEESHO",
    "name": "Meesho Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0VDM01015",
    "listing_date": "2025-12-10"
  },
  {
    "symbol": "MEGASTAR",
    "name": "Megastar Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00EM01016",
    "listing_date": "2022-02-16"
  },
  {
    "symbol": "MEIL",
    "name": "Mangal Electrical Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0PKD01011",
    "listing_date": "2025-08-28"
  },
  {
    "symbol": "MENNPIS",
    "name": "Menon Pistons Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE650G01029",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "MENONBE",
    "name": "Menon Bearings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE071D01033",
    "listing_date": "2015-03-09"
  },
  {
    "symbol": "MERCANTILE",
    "name": "Mercantile Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE689O01013",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "METROBRAND",
    "name": "Metro Brands Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE317I01021",
    "listing_date": "2021-12-22"
  },
  {
    "symbol": "METROGLOBL",
    "name": "Metroglobal Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE085D01033",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "METROPOLIS",
    "name": "Metropolis Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE112L01020",
    "listing_date": "2019-04-15"
  },
  {
    "symbol": "MFML",
    "name": "Mahalaxmi Fabric Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0US801024",
    "listing_date": "2024-08-27"
  },
  {
    "symbol": "MFSL",
    "name": "Max Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE180A01020",
    "listing_date": "2000-05-17"
  },
  {
    "symbol": "MGEL",
    "name": "Mangalam Global Enterprise Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0APB01032",
    "listing_date": "2020-12-23"
  },
  {
    "symbol": "MGL",
    "name": "Mahanagar Gas Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE002S01010",
    "listing_date": "2016-07-01"
  },
  {
    "symbol": "MHLXMIRU",
    "name": "Mahalaxmi Rubtech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE112D01035",
    "listing_date": "2022-01-27"
  },
  {
    "symbol": "MHRIL",
    "name": "Mahindra Holidays & Resorts India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE998I01010",
    "listing_date": "2009-07-16"
  },
  {
    "symbol": "MICEL",
    "name": "MIC Electronics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE287C01037",
    "listing_date": "2021-12-17"
  },
  {
    "symbol": "MIDHANI",
    "name": "Mishra Dhatu Nigam Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE099Z01011",
    "listing_date": "2018-04-04"
  },
  {
    "symbol": "MIDWESTLTD",
    "name": "Midwest Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0XAD01024",
    "listing_date": "2025-10-24"
  },
  {
    "symbol": "MINDACORP",
    "name": "Minda Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE842C01021",
    "listing_date": "2014-10-16"
  },
  {
    "symbol": "MINDTECK",
    "name": "Mindteck (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE110B01017",
    "listing_date": "2016-08-02"
  },
  {
    "symbol": "ONIDA",
    "name": "Onida Electronics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE831A01028",
    "listing_date": "2004-05-24"
  },
  {
    "symbol": "MIRZAINT",
    "name": "Mirza International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE771A01026",
    "listing_date": "1999-04-28"
  },
  {
    "symbol": "MITCON",
    "name": "MITCON Consultancy & Engineering Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE828O01033",
    "listing_date": "2022-03-17"
  },
  {
    "symbol": "MITTAL",
    "name": "Mittal Life Style Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE997Y01027",
    "listing_date": "2020-04-29"
  },
  {
    "symbol": "MKPL",
    "name": "M K Proteins Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE964W01021",
    "listing_date": "2023-06-13"
  },
  {
    "symbol": "MMFL",
    "name": "MM Forgings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE227C01017",
    "listing_date": "2006-12-20"
  },
  {
    "symbol": "MMP",
    "name": "MMP Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE511Y01018",
    "listing_date": "2020-01-09"
  },
  {
    "symbol": "MMTC",
    "name": "MMTC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE123F01029",
    "listing_date": "2012-04-09"
  },
  {
    "symbol": "MMWL",
    "name": "Media Matrix Worldwide Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE200D01020",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "MOBIKWIK",
    "name": "One Mobikwik Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0HLU01028",
    "listing_date": "2024-12-18"
  },
  {
    "symbol": "MODINATUR",
    "name": "Modi Naturals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE537F01012",
    "listing_date": "2025-12-11"
  },
  {
    "symbol": "MODIRUBBER",
    "name": "Modi Rubber Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE832A01018",
    "listing_date": "1996-02-07"
  },
  {
    "symbol": "MODIS",
    "name": "Modis Navnirman Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0L0L01012",
    "listing_date": "2025-11-14"
  },
  {
    "symbol": "MODISONLTD",
    "name": "MODISON LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE737D01021",
    "listing_date": "2021-05-03"
  },
  {
    "symbol": "MODTHREAD",
    "name": "Modern Threads (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE794W01014",
    "listing_date": "1995-11-22"
  },
  {
    "symbol": "MOHITIND",
    "name": "Mohit Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE954E01012",
    "listing_date": "2013-03-14"
  },
  {
    "symbol": "MOIL",
    "name": "MOIL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE490G01020",
    "listing_date": "2010-12-15"
  },
  {
    "symbol": "MOKSH",
    "name": "Moksh Ornaments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE514Y01020",
    "listing_date": "2021-05-21"
  },
  {
    "symbol": "MOL",
    "name": "Meghmani Organics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CT101020",
    "listing_date": "2021-08-18"
  },
  {
    "symbol": "MOLDTECH",
    "name": "Mold-Tek Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE835B01035",
    "listing_date": "2016-07-07"
  },
  {
    "symbol": "MOLDTKPAC",
    "name": "Mold-Tek Packaging Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE893J01029",
    "listing_date": "2015-02-23"
  },
  {
    "symbol": "MONARCH",
    "name": "Monarch Networth Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE903D01011",
    "listing_date": "2022-01-06"
  },
  {
    "symbol": "MONEYBOXX",
    "name": "Moneyboxx Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE296Q01012",
    "listing_date": "2025-10-15"
  },
  {
    "symbol": "MONTECARLO",
    "name": "Monte Carlo Fashions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE950M01013",
    "listing_date": "2014-12-19"
  },
  {
    "symbol": "MOREPENLAB",
    "name": "Morepen Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE083A01026",
    "listing_date": "1999-11-24"
  },
  {
    "symbol": "MOSCHIP",
    "name": "Moschip Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE935B01025",
    "listing_date": "2025-02-05"
  },
  {
    "symbol": "MOTHERSON",
    "name": "Samvardhana Motherson International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE775A01035",
    "listing_date": "1996-08-14"
  },
  {
    "symbol": "MOTILALOFS",
    "name": "Motilal Oswal Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE338I01027",
    "listing_date": "2007-09-11"
  },
  {
    "symbol": "MOTISONS",
    "name": "Motisons Jewellers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0FRK01020",
    "listing_date": "2023-12-26"
  },
  {
    "symbol": "MOTOGENFIN",
    "name": "The Motor & General Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE861B01023",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "MPHASIS",
    "name": "Mphasis Limited",
    "sector": "Information Technology",
    "industry": "IT Services",
    "isin": "INE356A01018",
    "listing_date": "2006-10-20"
  },
  {
    "symbol": "MPSLTD",
    "name": "MPS Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE943D01017",
    "listing_date": "2002-01-21"
  },
  {
    "symbol": "MRF",
    "name": "MRF Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE883A01011",
    "listing_date": "1996-09-18"
  },
  {
    "symbol": "MRPL",
    "name": "Mangalore Refinery and Petrochemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE103A01014",
    "listing_date": "2005-01-07"
  },
  {
    "symbol": "MSPL",
    "name": "MSP Steel & Power Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE752G01015",
    "listing_date": "2005-07-18"
  },
  {
    "symbol": "MSTCLTD",
    "name": "Mstc Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE255X01014",
    "listing_date": "2019-03-29"
  },
  {
    "symbol": "MSUMI",
    "name": "Motherson Sumi Wiring India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0FS801015",
    "listing_date": "2022-03-28"
  },
  {
    "symbol": "MTARTECH",
    "name": "Mtar Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE864I01014",
    "listing_date": "2021-03-15"
  },
  {
    "symbol": "MTEDUCARE",
    "name": "MT Educare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE472M01018",
    "listing_date": "2012-04-12"
  },
  {
    "symbol": "MTNL",
    "name": "Mahanagar Telephone Nigam Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE153A01019",
    "listing_date": "1999-02-17"
  },
  {
    "symbol": "MUFIN",
    "name": "Mufin Green Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE08KJ01020",
    "listing_date": "2023-11-06"
  },
  {
    "symbol": "MUFTI",
    "name": "Credo Brands Marketing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE220Q01020",
    "listing_date": "2023-12-27"
  },
  {
    "symbol": "MUKANDLTD",
    "name": "Mukand Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE304A01026",
    "listing_date": "2004-02-23"
  },
  {
    "symbol": "MUKKA",
    "name": "Mukka Proteins Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CG401037",
    "listing_date": "2024-03-07"
  },
  {
    "symbol": "MUKTAARTS",
    "name": "Mukta Arts Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE374B01019",
    "listing_date": "2000-09-12"
  },
  {
    "symbol": "MUNJALAU",
    "name": "Munjal Auto Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE672B01032",
    "listing_date": "2006-07-19"
  },
  {
    "symbol": "MUNJALSHOW",
    "name": "Munjal Showa Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE577A01027",
    "listing_date": "2003-05-12"
  },
  {
    "symbol": "MURUDCERA",
    "name": "Murudeshwar Ceramics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE692B01014",
    "listing_date": "2004-05-28"
  },
  {
    "symbol": "MUTHOOTCAP",
    "name": "Muthoot Capital Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE296G01013",
    "listing_date": "2015-08-24"
  },
  {
    "symbol": "MUTHOOTFIN",
    "name": "Muthoot Finance Limited",
    "sector": "Financials",
    "industry": "Finance",
    "isin": "INE414G01012",
    "listing_date": "2008-03-21"
  },
  {
    "symbol": "MUTHOOTMF",
    "name": "Muthoot Microfin Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE046W01019",
    "listing_date": "2023-12-26"
  },
  {
    "symbol": "MVGJL",
    "name": "Manoj Vaibhav Gems N Jewellers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0KNT01012",
    "listing_date": "2023-10-03"
  },
  {
    "symbol": "MWL",
    "name": "Mangalam Worldwide Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JYY01029",
    "listing_date": "2025-09-18"
  },
  {
    "symbol": "NACLIND",
    "name": "NACL Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE295D01020",
    "listing_date": "2017-04-07"
  },
  {
    "symbol": "NAGREEKCAP",
    "name": "Nagreeka Capital & Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE245I01016",
    "listing_date": "2007-09-18"
  },
  {
    "symbol": "NAGREEKEXP",
    "name": "Nagreeka Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE123B01028",
    "listing_date": "2007-06-18"
  },
  {
    "symbol": "NAHARCAP",
    "name": "Nahar Capital and Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE049I01012",
    "listing_date": "2008-03-11"
  },
  {
    "symbol": "NAHARINDUS",
    "name": "Nahar Industrial Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE289A01011",
    "listing_date": "2005-12-15"
  },
  {
    "symbol": "NAHARPOLY",
    "name": "Nahar Poly Films Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE308A01027",
    "listing_date": "2007-03-23"
  },
  {
    "symbol": "NAHARSPING",
    "name": "Nahar Spinning Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE290A01027",
    "listing_date": "2007-03-23"
  },
  {
    "symbol": "NAM-INDIA",
    "name": "Nippon Life India Asset Management Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE298J01013",
    "listing_date": "2017-11-06"
  },
  {
    "symbol": "NARMADA",
    "name": "Narmada Agrobase Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE117Z01029",
    "listing_date": "2022-10-27"
  },
  {
    "symbol": "NATCAPSUQ",
    "name": "Natural Capsules Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE936B01015",
    "listing_date": "2025-02-14"
  },
  {
    "symbol": "NATCOPHARM",
    "name": "Natco Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE987B01026",
    "listing_date": "1995-12-27"
  },
  {
    "symbol": "NATHBIOGEN",
    "name": "Nath Bio-Genes (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE448G01010",
    "listing_date": "2014-01-28"
  },
  {
    "symbol": "NATIONALUM",
    "name": "National Aluminium Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE139A01034",
    "listing_date": "1999-04-28"
  },
  {
    "symbol": "NATIONSTD",
    "name": "National Standard (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE166R01015",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "NAUKRI",
    "name": "Info Edge (India) Limited",
    "sector": "Information Technology",
    "industry": "Internet Services",
    "isin": "INE663F01032",
    "listing_date": "2006-10-25"
  },
  {
    "symbol": "NAVA",
    "name": "NAVA LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE725A01030",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "NAVINFLUOR",
    "name": "Navin Fluorine International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE048G01026",
    "listing_date": "2007-06-01"
  },
  {
    "symbol": "NAVKARCORP",
    "name": "Navkar Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE278M01019",
    "listing_date": "2015-09-09"
  },
  {
    "symbol": "NAVKARURB",
    "name": "Navkar Urbanstructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE268H01044",
    "listing_date": "2025-01-17"
  },
  {
    "symbol": "NAVNETEDUL",
    "name": "Navneet Education Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE060A01024",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "NAZARA",
    "name": "Nazara Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE418L01047",
    "listing_date": "2021-03-30"
  },
  {
    "symbol": "NBCC",
    "name": "NBCC (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE095N01031",
    "listing_date": "2012-04-12"
  },
  {
    "symbol": "NBIFIN",
    "name": "N. B. I. Industrial Finance Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE365I01020",
    "listing_date": "2016-11-23"
  },
  {
    "symbol": "NCC",
    "name": "NCC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE868B01028",
    "listing_date": "2003-10-14"
  },
  {
    "symbol": "NCLIND",
    "name": "NCL Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE732C01016",
    "listing_date": "2007-04-03"
  },
  {
    "symbol": "NDGL",
    "name": "Naga Dhunseri Group Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE756C01015",
    "listing_date": "2016-08-29"
  },
  {
    "symbol": "NDL",
    "name": "Nandan Denim Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE875G01048",
    "listing_date": "2012-03-23"
  },
  {
    "symbol": "NDLVENTURE",
    "name": "NDL Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE353A01023",
    "listing_date": "2007-04-24"
  },
  {
    "symbol": "NDRAUTO",
    "name": "Ndr Auto Components Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE07OG01012",
    "listing_date": "2020-07-30"
  },
  {
    "symbol": "NDTV",
    "name": "New Delhi Television Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE155G01029",
    "listing_date": "2004-05-19"
  },
  {
    "symbol": "NEAGI",
    "name": "Neelamalai Agro Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE605D01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "NECCLTD",
    "name": "North Eastern Carrying Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE553C01016",
    "listing_date": "2016-03-02"
  },
  {
    "symbol": "NECLIFE",
    "name": "Nectar Lifesciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE023H01027",
    "listing_date": "2005-07-18"
  },
  {
    "symbol": "NELCAST",
    "name": "Nelcast Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE189I01024",
    "listing_date": "2007-06-27"
  },
  {
    "symbol": "NELCO",
    "name": "NELCO Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE045B01015",
    "listing_date": "2003-05-28"
  },
  {
    "symbol": "NEOGEN",
    "name": "Neogen Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE136S01016",
    "listing_date": "2019-05-08"
  },
  {
    "symbol": "NEPHROPLUS",
    "name": "Nephrocare Health Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE428V01029",
    "listing_date": "2025-12-17"
  },
  {
    "symbol": "NESCO",
    "name": "Nesco Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE317F01035",
    "listing_date": "2008-04-08"
  },
  
  {
    "symbol": "NESTLEIND",
    "name": "Nestle India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE239A01024",
    "listing_date": "2023-08-01"
  },
  {
    "symbol": "NETWEB",
    "name": "Netweb Technologies India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0NT901020",
    "listing_date": "2023-07-27"
  },
  {
    "symbol": "NETWORK18",
    "name": "Network18 Media & Investments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE870H01013",
    "listing_date": "2007-02-02"
  },
  {
    "symbol": "NEUEON",
    "name": "Neueon Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE333I01044",
    "listing_date": "2013-09-11"
  },
  {
    "symbol": "NEULANDLAB",
    "name": "Neuland Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE794A01010",
    "listing_date": "2008-10-13"
  },
  {
    "symbol": "NEWGEN",
    "name": "Newgen Software Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE619B01017",
    "listing_date": "2018-01-29"
  },
  {
    "symbol": "NEXTMEDIA",
    "name": "Next Mediaworks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE747B01016",
    "listing_date": "2001-04-04"
  },
  {
    "symbol": "NFL",
    "name": "National Fertilizers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE870D01012",
    "listing_date": "2006-12-28"
  },
  {
    "symbol": "NGIL",
    "name": "Nakoda Group of Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE236Y01012",
    "listing_date": "2021-08-20"
  },
  {
    "symbol": "NGLFINE",
    "name": "NGL Fine-Chem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE887E01022",
    "listing_date": "2022-07-08"
  },
  {
    "symbol": "NH",
    "name": "Narayana Hrudayalaya Ltd.",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE410P01011",
    "listing_date": "2016-01-06"
  },
  {
    "symbol": "NHPC",
    "name": "NHPC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE848E01016",
    "listing_date": "2009-09-01"
  },
  {
    "symbol": "NIACL",
    "name": "The New India Assurance Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE470Y01017",
    "listing_date": "2017-11-13"
  },
  {
    "symbol": "NIBE",
    "name": "NIBE Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE149O01018",
    "listing_date": "2025-02-07"
  },
  {
    "symbol": "NIBL",
    "name": "NRB Industrial Bearings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE047O01014",
    "listing_date": "2013-04-09"
  },
  {
    "symbol": "NIFTYBEES",
    "name": "Nifty Bees ETF",
    "sector": "Financials",
    "industry": "ETF",
    "isin": "INE254A01007",
    "listing_date": "2002-01-29"
  },
  {
    "symbol": "NIITLTD",
    "name": "NIIT Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE161A01038",
    "listing_date": "2004-08-16"
  },
  {
    "symbol": "NIITMTS",
    "name": "NIIT Learning Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE342G01023",
    "listing_date": "2023-08-08"
  },
  {
    "symbol": "NILAINFRA",
    "name": "Nila Infrastructures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE937C01029",
    "listing_date": "2015-05-21"
  },
  {
    "symbol": "NILASPACES",
    "name": "Nila Spaces Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00S901012",
    "listing_date": "2018-12-28"
  },
  {
    "symbol": "NILE",
    "name": "Nile Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE445D01013",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "NILKAMAL",
    "name": "Nilkamal Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE310A01015",
    "listing_date": "1995-11-01"
  },
  {
    "symbol": "NIMBSPROJ",
    "name": "Nimbus Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE875B01015",
    "listing_date": "2026-04-06"
  },
  {
    "symbol": "NINSYS",
    "name": "NINtec Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE395U01014",
    "listing_date": "2023-02-21"
  },
  {
    "symbol": "NIPPOBATRY",
    "name": "Indo-National Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE567A01028",
    "listing_date": "1999-10-06"
  },
  {
    "symbol": "NIRAJ",
    "name": "Niraj Cement Structurals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE368I01016",
    "listing_date": "2020-10-01"
  },
  {
    "symbol": "NIRAJISPAT",
    "name": "Niraj Ispat Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE326T01011",
    "listing_date": "2016-10-27"
  },
  {
    "symbol": "NIRLON",
    "name": "Nirlon Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE910A01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "NITCO",
    "name": "Nitco Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE858F01012",
    "listing_date": "2006-03-21"
  },
  {
    "symbol": "NITINSPIN",
    "name": "Nitin Spinners Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE229H01012",
    "listing_date": "2006-02-02"
  },
  {
    "symbol": "NITIRAJ",
    "name": "Nitiraj Engineers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE439T01012",
    "listing_date": "2021-04-22"
  },
  {
    "symbol": "NITTAGELA",
    "name": "Nitta Gelatin India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE265B01019",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "NIVABUPA",
    "name": "Niva Bupa Health Insurance Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE995S01015",
    "listing_date": "2024-11-14"
  },
  {
    "symbol": "NKIND",
    "name": "NK Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE542C01019",
    "listing_date": "1995-07-07"
  },
  {
    "symbol": "NLCINDIA",
    "name": "NLC India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE589A01014",
    "listing_date": "2000-08-23"
  },
  {
    "symbol": "NMDC",
    "name": "NMDC Limited",
    "sector": "Materials",
    "industry": "Metals & Mining",
    "isin": "INE584A01023",
    "listing_date": "1993-09-08"
  },
  {
    "symbol": "NOCIL",
    "name": "NOCIL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE163A01018",
    "listing_date": "1996-01-17"
  },
  {
    "symbol": "NOIDATOLL",
    "name": "Noida Toll Bridge Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE781B01015",
    "listing_date": "2002-12-06"
  },
  {
    "symbol": "NORBTEAEXP",
    "name": "Norben Tea & Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE369C01017",
    "listing_date": "1996-06-26"
  },
  {
    "symbol": "NORTHARC",
    "name": "Northern Arc Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE850M01015",
    "listing_date": "2024-09-24"
  },
  {
    "symbol": "NOVAAGRI",
    "name": "Nova Agritech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02H701025",
    "listing_date": "2024-01-31"
  },
  {
    "symbol": "EVONILE",
    "name": "Evonile Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE234A01025",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "NPST",
    "name": "Network People Services Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0FFK01017",
    "listing_date": "2025-04-30"
  },
  {
    "symbol": "NRAIL",
    "name": "N R Agarwal Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE740D01017",
    "listing_date": "2017-04-05"
  },
  {
    "symbol": "NRBBEARING",
    "name": "NRB Bearing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE349A01021",
    "listing_date": "2000-03-08"
  },
  {
    "symbol": "NRL",
    "name": "Nupur Recyclers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JM501013",
    "listing_date": "2023-01-12"
  },
  {
    "symbol": "NSIL",
    "name": "Nalwa Sons Investments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE023A01030",
    "listing_date": "2003-11-17"
  },
  {
    "symbol": "NSLNISP",
    "name": "NMDC Steel Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0NNS01018",
    "listing_date": "2023-02-20"
  },
  {
    "symbol": "NTPC",
    "name": "NTPC Limited",
    "sector": "Energy",
    "industry": "Power Generation",
    "isin": "INE733E01010",
    "listing_date": "1997-11-03"
  },
  {
    "symbol": "NTPCGREEN",
    "name": "NTPC Green Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0ONG01011",
    "listing_date": "2024-11-27"
  },
  {
    "symbol": "NUCLEUS",
    "name": "Nucleus Software Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE096B01018",
    "listing_date": "2002-12-19"
  },
  {
    "symbol": "NURECA",
    "name": "Nureca Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0DSF01015",
    "listing_date": "2021-02-25"
  },
  {
    "symbol": "NUVAMA",
    "name": "Nuvama Wealth Management Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE531F01023",
    "listing_date": "2023-09-26"
  },
  {
    "symbol": "NUVOCO",
    "name": "Nuvoco Vistas Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE118D01016",
    "listing_date": "2021-08-23"
  },
  {
    "symbol": "NYKAA",
    "name": "FSN E-Commerce Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE388Y01029",
    "listing_date": "2021-11-10"
  },
  {
    "symbol": "OAL",
    "name": "Oriental Aromatics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE959C01023",
    "listing_date": "2019-07-11"
  },
  {
    "symbol": "OBCL",
    "name": "Orissa Bengal Carrier Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE426Z01016",
    "listing_date": "2022-04-07"
  },
  
  {
    "symbol": "OBEROIRLTY",
    "name": "Oberoi Realty Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE093I01010",
    "listing_date": "2010-10-20"
  },
  {
    "symbol": "OCCLLTD",
    "name": "OCCL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0PK601023",
    "listing_date": "2024-10-29"
  },
  {
    "symbol": "ODIGMA",
    "name": "Odigma Consultancy Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE054301028",
    "listing_date": "2024-12-12"
  },
  {
    "symbol": "OFSS",
    "name": "Oracle Financial Services Software Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE881D01027",
    "listing_date": "2002-06-28"
  },
  {
    "symbol": "OIL",
    "name": "Oil India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE274J01014",
    "listing_date": "2009-09-30"
  },
  {
    "symbol": "OILCOUNTUB",
    "name": "Oil Country Tubular Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE591A01010",
    "listing_date": "1995-08-30"
  },
  {
    "symbol": "OLAELEC",
    "name": "Ola Electric Mobility Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LXG01040",
    "listing_date": "2024-08-09"
  },
  {
    "symbol": "OLECTRA",
    "name": "Olectra Greentech Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automobiles",
    "isin": "INE260D01016",
    "listing_date": "2016-10-21"
  },
  {
    "symbol": "OMAXAUTO",
    "name": "Omax Autos Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE090B01011",
    "listing_date": "2003-02-20"
  },
  {
    "symbol": "OMAXE",
    "name": "Omaxe Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE800H01010",
    "listing_date": "2007-08-09"
  },
  {
    "symbol": "OMFREIGHT",
    "name": "Om Freight Forwarders Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1BZC01019",
    "listing_date": "2025-10-08"
  },
  {
    "symbol": "OMINFRAL",
    "name": "OM INFRA LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE239D01028",
    "listing_date": "2011-06-17"
  },
  {
    "symbol": "OMNI",
    "name": "Omnitech Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0UH301010",
    "listing_date": "2026-03-05"
  },
  {
    "symbol": "OMPOWER",
    "name": "Om Power Transmission Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE25E901019",
    "listing_date": "2026-04-17"
  },
  {
    "symbol": "ONELIFECAP",
    "name": "Onelife Capital Advisors Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE912L01015",
    "listing_date": "2011-10-17"
  },
  {
    "symbol": "ONEPOINT",
    "name": "One Point One Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE840Y01029",
    "listing_date": "2019-05-09"
  },
  {
    "symbol": "ONESOURCE",
    "name": "Onesource Specialty Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE013P01021",
    "listing_date": "2025-01-24"
  },
  {
    "symbol": "ONGC",
    "name": "Oil & Natural Gas Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE213A01029",
    "listing_date": "1995-07-19"
  },
  {
    "symbol": "ONMOBILE",
    "name": "OnMobile Global Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE809I01019",
    "listing_date": "2008-02-19"
  },
  {
    "symbol": "ONWARDTEC",
    "name": "Onward Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE229A01017",
    "listing_date": "2001-03-07"
  },
  {
    "symbol": "OPTIEMUS",
    "name": "Optiemus Infracom Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE350C01017",
    "listing_date": "2017-08-08"
  },
  {
    "symbol": "ORBTEXP",
    "name": "Orbit Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE231G01010",
    "listing_date": "2013-11-05"
  },
  {
    "symbol": "ORCHASP",
    "name": "Orchasp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE215B01022",
    "listing_date": "2025-02-07"
  },
  {
    "symbol": "ORCHPHARMA",
    "name": "Orchid Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE191A01027",
    "listing_date": "2020-11-02"
  },
  {
    "symbol": "ORICONENT",
    "name": "Oricon Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE730A01022",
    "listing_date": "2015-07-24"
  },
  {
    "symbol": "ORIENTALTL",
    "name": "Oriental Trimex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE998H01012",
    "listing_date": "2007-03-07"
  },
  {
    "symbol": "ORIENTBELL",
    "name": "Orient Bell Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE607D01018",
    "listing_date": "2007-02-14"
  },
  {
    "symbol": "ORIENTCEM",
    "name": "Orient Cement Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE876N01018",
    "listing_date": "2013-07-12"
  },
  {
    "symbol": "ORIENTCER",
    "name": "ORIENT CERATECH LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE569C01020",
    "listing_date": "2005-12-15"
  },
  {
    "symbol": "ORIENTELEC",
    "name": "Orient Electric Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE142Z01019",
    "listing_date": "2018-05-14"
  },
  {
    "symbol": "ORIENTHOT",
    "name": "Oriental Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE750A01020",
    "listing_date": "1998-08-27"
  },
  {
    "symbol": "ORIENTLTD",
    "name": "Orient Press Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE609C01024",
    "listing_date": "2010-03-03"
  },
  {
    "symbol": "ORIENTPPR",
    "name": "Orient Paper & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE592A01026",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "ORIENTTECH",
    "name": "Orient Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0PPK01015",
    "listing_date": "2024-08-28"
  },
  {
    "symbol": "ORISSAMINE",
    "name": "The Orissa Minerals Development Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE725E01024",
    "listing_date": "2010-09-29"
  },
  {
    "symbol": "ORKLAINDIA",
    "name": "Orkla India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE16NZ01023",
    "listing_date": "2025-11-06"
  },
  {
    "symbol": "ORTINGLOBE",
    "name": "ORTIN GLOBAL LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE749B01020",
    "listing_date": "2021-03-30"
  },
  {
    "symbol": "OSIAHYPER",
    "name": "Osia Hyper Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE06IR01021",
    "listing_date": "2022-12-01"
  },
  {
    "symbol": "OSWALAGRO",
    "name": "Oswal Agro Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE142A01012",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "OSWALGREEN",
    "name": "Oswal Greentech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE143A01010",
    "listing_date": "1996-08-28"
  },
  {
    "symbol": "OSWALPUMPS",
    "name": "Oswal Pumps Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0BYP01024",
    "listing_date": "2025-06-20"
  },
  {
    "symbol": "OSWALSEEDS",
    "name": "ShreeOswal Seeds And Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00IK01029",
    "listing_date": "2023-02-28"
  },
  {
    "symbol": "PACEDIGITK",
    "name": "Pace Digitek Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0S3G01027",
    "listing_date": "2025-10-06"
  },
  {
    "symbol": "PAGEIND",
    "name": "Page Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE761H01022",
    "listing_date": "2007-03-16"
  },
  {
    "symbol": "PAISALO",
    "name": "Paisalo Digital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE420C01059",
    "listing_date": "2011-10-17"
  },
  {
    "symbol": "PAKKA",
    "name": "PAKKA LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE551D01018",
    "listing_date": "2023-07-11"
  },
  {
    "symbol": "PALASHSECU",
    "name": "Palash Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE471W01019",
    "listing_date": "2017-07-28"
  },
  {
    "symbol": "PALREDTEC",
    "name": "Palred Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE218G01033",
    "listing_date": "2016-05-09"
  },
  {
    "symbol": "PANACEABIO",
    "name": "Panacea Biotec Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE922B01023",
    "listing_date": "1996-04-17"
  },
  {
    "symbol": "PANACHE",
    "name": "Panache Digilife Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE895W01019",
    "listing_date": "2020-01-06"
  },
  {
    "symbol": "PANAMAPET",
    "name": "Panama Petrochem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE305C01029",
    "listing_date": "2011-09-30"
  },
  {
    "symbol": "PANSARI",
    "name": "Pansari Developers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE697V01011",
    "listing_date": "2021-10-18"
  },
  {
    "symbol": "PAR",
    "name": "Par Drugs And Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE04LG01015",
    "listing_date": "2021-09-16"
  },
  {
    "symbol": "PARACABLES",
    "name": "Paramount Communications Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE074B01023",
    "listing_date": "2007-01-03"
  },
  {
    "symbol": "PARADEEP",
    "name": "Paradeep Phosphates Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE088F01024",
    "listing_date": "2022-05-27"
  },
  {
    "symbol": "PARAGMILK",
    "name": "Parag Milk Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE883N01014",
    "listing_date": "2016-05-19"
  },
  {
    "symbol": "PARAS",
    "name": "Paras Defence and Space Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE045601023",
    "listing_date": "2021-10-01"
  },
  {
    "symbol": "PARASPETRO",
    "name": "Paras Petrofils Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE162C01024",
    "listing_date": "1996-02-14"
  },
  {
    "symbol": "PARKHOSPS",
    "name": "Park Medi World Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE119201023",
    "listing_date": "2025-12-17"
  },
  {
    "symbol": "PARKHOTELS",
    "name": "Apeejay Surrendra Park Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE988S01028",
    "listing_date": "2024-02-12"
  },
  {
    "symbol": "PARSVNATH",
    "name": "Parsvnath Developers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE561H01026",
    "listing_date": "2006-11-30"
  },
  {
    "symbol": "PASHUPATI",
    "name": "Pashupati Cotspin Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE124Y01028",
    "listing_date": "2025-07-17"
  },
  {
    "symbol": "PASUPTAC",
    "name": "Pasupati Acrylon Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE818B01023",
    "listing_date": "2021-10-12"
  },
  {
    "symbol": "PATANJALI",
    "name": "Patanjali Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE619A01035",
    "listing_date": "2020-01-24"
  },
  {
    "symbol": "PATELENG",
    "name": "Patel Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE244B01030",
    "listing_date": "2005-02-24"
  },
  {
    "symbol": "PATELRMART",
    "name": "Patel Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0R8B01010",
    "listing_date": "2025-08-26"
  },
  {
    "symbol": "PATINTLOG",
    "name": "Patel Integrated Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE529D01014",
    "listing_date": "2008-01-11"
  },
  {
    "symbol": "PAUSHAKLTD",
    "name": "Paushak Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE111F01024",
    "listing_date": "2025-12-01"
  },
  {
    "symbol": "PAVNAIND",
    "name": "Pavna Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE07S101038",
    "listing_date": "2023-06-01"
  },
  {
    "symbol": "PAYTM",
    "name": "One97 Communications Limited",
    "sector": "Information Technology",
    "industry": "Fintech",
    "isin": "INE982J01020",
    "listing_date": "2021-11-18"
  },
  {
    "symbol": "PCBL",
    "name": "PCBL Chemical Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE602A01031",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "PCJEWELLER",
    "name": "PC Jeweller Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE785M01021",
    "listing_date": "2012-12-27"
  },
  {
    "symbol": "PDMJEPAPER",
    "name": "Pudumjee Paper Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE865T01018",
    "listing_date": "2016-03-30"
  },
  {
    "symbol": "PDSL",
    "name": "PDS Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE111Q01021",
    "listing_date": "2014-10-21"
  },
  {
    "symbol": "PEARLPOLY",
    "name": "Pearl Polymers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE844A01013",
    "listing_date": "1995-10-11"
  },
  {
    "symbol": "PENIND",
    "name": "Pennar Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE932A01024",
    "listing_date": "2010-11-25"
  },
  {
    "symbol": "PENINLAND",
    "name": "Peninsula Land Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE138A01028",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "PERSISTENT",
    "name": "Persistent Systems Limited",
    "sector": "Information Technology",
    "industry": "IT Services",
    "isin": "INE262H01021",
    "listing_date": "2007-08-13"
  },
  {
    "symbol": "PETRONET",
    "name": "Petronet LNG Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE347G01014",
    "listing_date": "2004-03-26"
  },
  {
    "symbol": "PFC",
    "name": "Power Finance Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE134E01011",
    "listing_date": "2007-02-23"
  },
  {
    "symbol": "PFIZER",
    "name": "Pfizer Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE182A01018",
    "listing_date": "1999-04-28"
  },
  {
    "symbol": "PFOCUS",
    "name": "Prime Focus Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE367G01038",
    "listing_date": "2006-06-20"
  },
  {
    "symbol": "PFS",
    "name": "PTC India Financial Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE560K01014",
    "listing_date": "2011-03-30"
  },
  {
    "symbol": "PGEL",
    "name": "PG Electroplast Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE457L01029",
    "listing_date": "2011-09-26"
  },
  {
    "symbol": "PGHH",
    "name": "Procter & Gamble Hygiene and Health Care Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE179A01014",
    "listing_date": "2004-07-07"
  },
  {
    "symbol": "PGHL",
    "name": "Procter & Gamble Health Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE199A01012",
    "listing_date": "1996-04-24"
  },
  {
    "symbol": "PGIL",
    "name": "Pearl Global Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE940H01022",
    "listing_date": "2007-02-15"
  },
  {
    "symbol": "PHOENIXLTD",
    "name": "The Phoenix Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE211B01039",
    "listing_date": "2007-04-23"
  },
  {
    "symbol": "PICCADIL",
    "name": "Piccadily Agro Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE546C01010",
    "listing_date": "2025-07-02"
  },
  {
    "symbol": "PIDILITIND",
    "name": "Pidilite Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE318A01026",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "PIGL",
    "name": "Power & Instrumentation (Gujarat) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE557Z01018",
    "listing_date": "2023-05-17"
  },
  {
    "symbol": "PIIND",
    "name": "PI Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE603J01030",
    "listing_date": "2011-06-15"
  },
  {
    "symbol": "PILANIINVS",
    "name": "Pilani Investment and Industries Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE417C01014",
    "listing_date": "2015-12-08"
  },
  {
    "symbol": "PILITA",
    "name": "PIL ITALICA LIFESTYLE LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE600A01035",
    "listing_date": "2013-10-07"
  },
  {
    "symbol": "PINELABS",
    "name": "Pine Labs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE15B701018",
    "listing_date": "2025-11-14"
  },
  {
    "symbol": "PIONEEREMB",
    "name": "Pioneer Embroideries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE156C01018",
    "listing_date": "2006-05-16"
  },
  {
    "symbol": "PIONRINV",
    "name": "Pioneer Investcorp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE746D01014",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "PIRAMALFIN",
    "name": "Piramal Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE202B01038",
    "listing_date": "2025-11-07"
  },
  {
    "symbol": "PITTIENG",
    "name": "Pitti Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE450D01021",
    "listing_date": "2007-02-02"
  },
  {
    "symbol": "PIXTRANS",
    "name": "Pix Transmissions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE751B01018",
    "listing_date": "2022-04-28"
  },
  {
    "symbol": "PKTEA",
    "name": "The Peria Karamalai Tea & Produce Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE431F01018",
    "listing_date": "2015-08-19"
  },
  {
    "symbol": "PLASTIBLEN",
    "name": "Plastiblends India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE083C01022",
    "listing_date": "2006-12-28"
  },
  {
    "symbol": "PLATIND",
    "name": "Platinum Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0PT501018",
    "listing_date": "2024-03-05"
  },
  {
    "symbol": "PLAZACABLE",
    "name": "Plaza Wires Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0INJ01017",
    "listing_date": "2023-10-12"
  },
  {
    "symbol": "PML",
    "name": "Paul Merchants Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE291E01019",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "PNB",
    "name": "Punjab National Bank",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE160A01022",
    "listing_date": "1994-05-27"
  },
  {
    "symbol": "PNBGILTS",
    "name": "PNB Gilts Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE859A01011",
    "listing_date": "2000-09-18"
  },
  {
    "symbol": "PNBHOUSING",
    "name": "PNB Housing Finance Limited",
    "sector": "Financials",
    "industry": "Finance",
    "isin": "INE572E01012",
    "listing_date": "2006-09-29"
  },
  {
    "symbol": "PNC",
    "name": "Pritish Nandy Communications Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE392B01011",
    "listing_date": "2000-12-11"
  },
  {
    "symbol": "PNCINFRA",
    "name": "PNC Infratech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE195J01029",
    "listing_date": "2015-05-26"
  },
  {
    "symbol": "PNGJL",
    "name": "P N Gadgil Jewellers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE953R01016",
    "listing_date": "2024-09-17"
  },
  {
    "symbol": "PNGSREVA",
    "name": "PNGS Reva Diamond Jewellery Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1RDG01013",
    "listing_date": "2026-03-04"
  },
  {
    "symbol": "POCL",
    "name": "Pondy Oxides & Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE063E01061",
    "listing_date": "2023-03-06"
  },
  {
    "symbol": "PODDARMENT",
    "name": "Poddar Pigments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE371C01013",
    "listing_date": "2016-11-22"
  },
  {
    "symbol": "POKARNA",
    "name": "Pokarna Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE637C01025",
    "listing_date": "2016-07-07"
  },
  
  {
    "symbol": "POLICYBZR",
    "name": "PB Fintech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE417T01026",
    "listing_date": "2021-11-15"
  },
  {
    "symbol": "POLYCAB",
    "name": "Polycab India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE455K01017",
    "listing_date": "2019-04-16"
  },
  {
    "symbol": "POLYMED",
    "name": "Poly Medicure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE205C01021",
    "listing_date": "2011-12-07"
  },
  {
    "symbol": "POLYPLEX",
    "name": "Polyplex Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE633B01018",
    "listing_date": "2003-04-11"
  },
  {
    "symbol": "PONNIERODE",
    "name": "Ponni Sugars (Erode) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE838E01017",
    "listing_date": "2002-04-16"
  },
  {
    "symbol": "POONAWALLA",
    "name": "Poonawalla Fincorp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE511C01022",
    "listing_date": "2004-04-27"
  },
  {
    "symbol": "POWERGRID",
    "name": "Power Grid Corporation of India Limited",
    "sector": "Energy",
    "industry": "Power",
    "isin": "INE752E01010",
    "listing_date": "2006-10-23"
  },
  {
    "symbol": "POWERICA",
    "name": "Powerica Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE921L01032",
    "listing_date": "2026-04-02"
  },
  {
    "symbol": "POWERINDIA",
    "name": "Hitachi Energy India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE07Y701011",
    "listing_date": "2020-03-30"
  },
  {
    "symbol": "POWERMECH",
    "name": "Power Mech Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE211R01019",
    "listing_date": "2015-08-26"
  },
  {
    "symbol": "PPAP",
    "name": "PPAP Automotive Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE095I01015",
    "listing_date": "2008-01-11"
  },
  {
    "symbol": "PPL",
    "name": "Prakash Pipes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE050001010",
    "listing_date": "2019-06-14"
  },
  {
    "symbol": "PPLPHARMA",
    "name": "Piramal Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0DK501011",
    "listing_date": "2022-10-19"
  },
  {
    "symbol": "PRABHA",
    "name": "Prabha Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0I0M01023",
    "listing_date": "2025-03-19"
  },
  {
    "symbol": "PRADPME",
    "name": "Pradeep Metals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE770A01010",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "PRAENG",
    "name": "Prajay Engineers Syndicate Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE505C01016",
    "listing_date": "2007-01-02"
  },
  {
    "symbol": "PRAJIND",
    "name": "Praj Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE074A01025",
    "listing_date": "1995-10-11"
  },
  {
    "symbol": "PRAKASH",
    "name": "Prakash Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE603A01013",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "PRAKASHSTL",
    "name": "Prakash Steelage Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE696K01024",
    "listing_date": "2010-08-25"
  },
  {
    "symbol": "PRAVEG",
    "name": "Praveg Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE722B01019",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "PRAXIS",
    "name": "Praxis Home Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE546Y01022",
    "listing_date": "2018-01-31"
  },
  {
    "symbol": "PRECAM",
    "name": "Precision Camshafts Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE484I01029",
    "listing_date": "2016-02-08"
  },
  {
    "symbol": "PRECOT",
    "name": "Precot Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE283A01014",
    "listing_date": "2005-08-19"
  },
  {
    "symbol": "PRECWIRE",
    "name": "Precision Wires India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE372C01037",
    "listing_date": "1995-09-06"
  },
  {
    "symbol": "PREMCO",
    "name": "Premco Global Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE001E01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "PREMEXPLN",
    "name": "Premier Explosives Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE863B01029",
    "listing_date": "2016-06-17"
  },
  {
    "symbol": "PREMIER",
    "name": "Premier Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE342A01018",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "PREMIERENE",
    "name": "Premier Energies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0BS701011",
    "listing_date": "2024-09-03"
  },
  {
    "symbol": "PREMIERPOL",
    "name": "Premier Polyfilm Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE309M01020",
    "listing_date": "1995-12-13"
  },
  {
    "symbol": "PRESTIGE",
    "name": "Prestige Estates Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE811K01011",
    "listing_date": "2010-10-27"
  },
  {
    "symbol": "PRICOLLTD",
    "name": "Pricol Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE726V01018",
    "listing_date": "2017-02-10"
  },
  {
    "symbol": "PRIMESECU",
    "name": "Prime Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE032B01021",
    "listing_date": "2005-06-17"
  },
  {
    "symbol": "PRIMO",
    "name": "Primo Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE607A01022",
    "listing_date": "2025-04-22"
  },
  {
    "symbol": "PRINCEPIPE",
    "name": "Prince Pipes And Fittings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE689W01016",
    "listing_date": "2019-12-30"
  },
  {
    "symbol": "PRITI",
    "name": "Priti International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE974Z01015",
    "listing_date": "2022-03-02"
  },
  {
    "symbol": "PRITIKAUTO",
    "name": "Pritika Auto Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE583R01029",
    "listing_date": "2021-08-10"
  },
  {
    "symbol": "PRIVISCL",
    "name": "Privi Speciality Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE959A01019",
    "listing_date": "2015-05-08"
  },
  {
    "symbol": "PROSTARM",
    "name": "Prostarm Info Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0BX301013",
    "listing_date": "2025-06-03"
  },
  {
    "symbol": "PROTEAN",
    "name": "Protean eGov Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE004A01022",
    "listing_date": "2025-02-06"
  },
  {
    "symbol": "PROZONER",
    "name": "Prozone Realty Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE195N01013",
    "listing_date": "2012-09-12"
  },
  {
    "symbol": "PRSMJOHNSN",
    "name": "Prism Johnson Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE010A01011",
    "listing_date": "2003-08-20"
  },
  {
    "symbol": "PRUDENT",
    "name": "Prudent Corporate Advisory Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00F201020",
    "listing_date": "2022-05-20"
  },
  {
    "symbol": "PRUDMOULI",
    "name": "Prudential Sugar Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE024D01016",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "PSB",
    "name": "Punjab & Sind Bank",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE608A01012",
    "listing_date": "2010-12-30"
  },
  {
    "symbol": "PSPPROJECT",
    "name": "PSP Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE488V01015",
    "listing_date": "2017-05-29"
  },
  {
    "symbol": "PTC",
    "name": "PTC India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE877F01012",
    "listing_date": "2004-04-07"
  },
  {
    "symbol": "PTCIL",
    "name": "PTC Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE596F01018",
    "listing_date": "2023-06-09"
  },
  {
    "symbol": "PTL",
    "name": "PTL Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE034D01049",
    "listing_date": "2007-01-29"
  },
  {
    "symbol": "PUNJABCHEM",
    "name": "Punjab Chemicals & Crop Protection Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE277B01014",
    "listing_date": "2007-03-08"
  },
  {
    "symbol": "PURVA",
    "name": "Puravankara Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE323I01011",
    "listing_date": "2007-08-30"
  },
  {
    "symbol": "PVP",
    "name": "PVP Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE362A01016",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "PVRINOX",
    "name": "PVR INOX Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE191H01014",
    "listing_date": "2006-01-04"
  },
  {
    "symbol": "PVSL",
    "name": "Popular Vehicles and Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE772T01024",
    "listing_date": "2024-03-19"
  },
  {
    "symbol": "PWL",
    "name": "Physicswallah Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LP301011",
    "listing_date": "2025-11-18"
  },
  {
    "symbol": "PYRAMID",
    "name": "Pyramid Technoplast Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0MIS01010",
    "listing_date": "2023-08-29"
  },
  {
    "symbol": "QPOWER",
    "name": "Quality Power Electrical Equipments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0SII01026",
    "listing_date": "2025-02-24"
  },
  {
    "symbol": "QUADFUTURE",
    "name": "Quadrant Future Tek Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LRY01011",
    "listing_date": "2025-01-14"
  },
  {
    "symbol": "QUESS",
    "name": "Quess Corp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE615P01015",
    "listing_date": "2016-07-12"
  },
  {
    "symbol": "QUICKHEAL",
    "name": "Quick Heal Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE306L01010",
    "listing_date": "2016-02-18"
  },
  {
    "symbol": "QUINT",
    "name": "Quint Digital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE641R01017",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "QUINTEGRA",
    "name": "Quintegra Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE033B01011",
    "listing_date": "2000-12-20"
  },
  {
    "symbol": "RACE",
    "name": "Race Eco Chain Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE084Q01012",
    "listing_date": "2023-05-09"
  },
  {
    "symbol": "RACLGEAR",
    "name": "RACL Geartech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE704B01017",
    "listing_date": "2024-11-27"
  },
  {
    "symbol": "RADAAN",
    "name": "Radaan Mediaworks India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE874F01027",
    "listing_date": "2003-02-27"
  },
  {
    "symbol": "RADHIKAJWE",
    "name": "Radhika Jeweltech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE583V01021",
    "listing_date": "2022-07-18"
  },
  {
    "symbol": "RADIANTCMS",
    "name": "Radiant Cash Management Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE855R01021",
    "listing_date": "2023-01-04"
  },
  {
    "symbol": "RADICO",
    "name": "Radico Khaitan Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE944F01028",
    "listing_date": "2003-06-18"
  },
  {
    "symbol": "RADIOCITY",
    "name": "Music Broadcast Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE919I01024",
    "listing_date": "2017-03-17"
  },
  {
    "symbol": "RAILTEL",
    "name": "Railtel Corporation Of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0DD101019",
    "listing_date": "2021-02-26"
  },
  {
    "symbol": "RAIN",
    "name": "Rain Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE855B01025",
    "listing_date": "2008-03-03"
  },
  {
    "symbol": "RAINBOW",
    "name": "Rainbow Childrens Medicare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE961O01016",
    "listing_date": "2022-05-10"
  },
  {
    "symbol": "RAJMET",
    "name": "Rajnandini Metal Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00KV01022",
    "listing_date": "2021-02-16"
  },
  {
    "symbol": "RAJOOENG",
    "name": "Rajoo Engineers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE535F01024",
    "listing_date": "2025-05-29"
  },
  {
    "symbol": "RAJPALAYAM",
    "name": "Rajapalayam Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE296E01026",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "RAJRATAN",
    "name": "Rajratan Global Wire Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE451D01029",
    "listing_date": "2020-05-22"
  },
  {
    "symbol": "RAJRILTD",
    "name": "Raj Rayon Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE533D01032",
    "listing_date": "2022-03-16"
  },
  {
    "symbol": "RAJSREESUG",
    "name": "Rajshree Sugars & Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE562B01019",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "RAJTV",
    "name": "Raj Television Network Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE952H01027",
    "listing_date": "2007-03-16"
  },
  {
    "symbol": "RALLIS",
    "name": "Rallis India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE613A01020",
    "listing_date": "1999-04-01"
  },
  {
    "symbol": "RAMANEWS",
    "name": "Shree Rama Newsprint Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE278B01020",
    "listing_date": "2006-09-20"
  },
  {
    "symbol": "RAMAPHO",
    "name": "Rama Phosphates Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE809A01032",
    "listing_date": "2022-08-05"
  },
  {
    "symbol": "RAMASTEEL",
    "name": "Rama Steel Tubes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE230R01035",
    "listing_date": "2015-08-19"
  },
  {
    "symbol": "RAMCOCEM",
    "name": "The Ramco Cements Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE331A01037",
    "listing_date": "1997-04-09"
  },
  {
    "symbol": "RAMCOIND",
    "name": "Ramco Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE614A01028",
    "listing_date": "1996-11-06"
  },
  {
    "symbol": "RAMCOSYS",
    "name": "Ramco Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE246B01019",
    "listing_date": "2000-04-12"
  },
  {
    "symbol": "RAMKY",
    "name": "Ramky Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE874I01013",
    "listing_date": "2010-10-08"
  },
  {
    "symbol": "RAMRAT",
    "name": "Ram Ratna Wires Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE207E01023",
    "listing_date": "2022-07-29"
  },
  {
    "symbol": "RANASUG",
    "name": "Rana Sugars Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE625B01014",
    "listing_date": "2005-02-24"
  },
  {
    "symbol": "RANEHOLDIN",
    "name": "Rane Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE384A01010",
    "listing_date": "1997-09-24"
  },
  {
    "symbol": "RATEGAIN",
    "name": "Rategain Travel Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CLI01024",
    "listing_date": "2021-12-17"
  },
  {
    "symbol": "RATNAMANI",
    "name": "Ratnamani Metals & Tubes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE703B01027",
    "listing_date": "2006-05-09"
  },
  {
    "symbol": "RATNAVEER",
    "name": "Ratnaveer Precision Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE05CZ01011",
    "listing_date": "2023-09-11"
  },
  {
    "symbol": "RAYMOND",
    "name": "Raymond Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE301A01014",
    "listing_date": "1995-10-18"
  },
  {
    "symbol": "RAYMONDLSL",
    "name": "Raymond Lifestyle Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02ID01020",
    "listing_date": "2024-09-05"
  },
  {
    "symbol": "RAYMONDREL",
    "name": "Raymond Realty Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1SY401010",
    "listing_date": "2025-07-01"
  },
  {
    "symbol": "RBA",
    "name": "Restaurant Brands Asia Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE07T201019",
    "listing_date": "2020-12-14"
  },
  {
    "symbol": "RBLBANK",
    "name": "RBL Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE976G01028",
    "listing_date": "2016-08-31"
  },
  {
    "symbol": "RBZJEWEL",
    "name": "RBZ Jewellers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0PEQ01016",
    "listing_date": "2023-12-27"
  },
  {
    "symbol": "RCF",
    "name": "Rashtriya Chemicals and Fertilizers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE027A01015",
    "listing_date": "1998-01-07"
  },
  {
    "symbol": "RCOM",
    "name": "Reliance Communications Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE330H01018",
    "listing_date": "2006-03-06"
  },
  {
    "symbol": "RECLTD",
    "name": "REC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE020B01018",
    "listing_date": "2008-03-12"
  },
  {
    "symbol": "REDINGTON",
    "name": "Redington Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE891D01026",
    "listing_date": "2007-02-15"
  },
  {
    "symbol": "REDTAPE",
    "name": "Redtape Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LXT01019",
    "listing_date": "2023-08-11"
  },
  {
    "symbol": "REFEX",
    "name": "Refex Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE056I01025",
    "listing_date": "2009-12-03"
  },
  {
    "symbol": "REGAAL",
    "name": "Regaal Resources Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0MHO01029",
    "listing_date": "2025-08-20"
  },
  {
    "symbol": "REGENCERAM",
    "name": "Regency Ceramics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE277C01012",
    "listing_date": "1996-06-05"
  },
  {
    "symbol": "RELAXO",
    "name": "Relaxo Footwears Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE131B01039",
    "listing_date": "2011-06-17"
  },
  {
    "symbol": "RELCHEMQ",
    "name": "Reliance Chemotex Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE750D01016",
    "listing_date": "2022-05-25"
  },
  {
    "symbol": "RELIABLE",
    "name": "Reliable Data Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE375Y01018",
    "listing_date": "2024-07-10"
  },
  {
    "symbol": "RELIANCE",
    "name": "Reliance Industries Limited",
    "sector": "Energy",
    "industry": "Oil & Gas",
    "isin": "INE002A01018",
    "listing_date": "1997-11-13"
  },
  {
    "symbol": "RELIGARE",
    "name": "Religare Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE621H01010",
    "listing_date": "2007-11-21"
  },
  {
    "symbol": "RELINFRA",
    "name": "Reliance Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE036A01016",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "RELTD",
    "name": "Ravindra Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE206N01018",
    "listing_date": "2024-07-30"
  },
  {
    "symbol": "REMSONSIND",
    "name": "Remsons Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE474C01023",
    "listing_date": "1996-01-31"
  },
  {
    "symbol": "RENUKA",
    "name": "Shree Renuka Sugars Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE087H01022",
    "listing_date": "2005-10-31"
  },
  {
    "symbol": "REPCOHOME",
    "name": "Repco Home Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE612J01015",
    "listing_date": "2013-04-01"
  },
  {
    "symbol": "REPL",
    "name": "Rudrabhishek Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE364Z01019",
    "listing_date": "2020-12-14"
  },
  {
    "symbol": "REPRO",
    "name": "Repro India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE461B01014",
    "listing_date": "2005-12-22"
  },
  {
    "symbol": "RESPONIND",
    "name": "Responsive Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE688D01026",
    "listing_date": "2010-10-29"
  },
  {
    "symbol": "RETAIL",
    "name": "JHS Svendgaard Retail Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03DD01011",
    "listing_date": "2024-06-26"
  },
  {
    "symbol": "RGL",
    "name": "Renaissance Global Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE722H01024",
    "listing_date": "2007-12-12"
  },
  {
    "symbol": "RHETAN",
    "name": "Rhetan TMT Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0KKN01029",
    "listing_date": "2025-09-26"
  },
  {
    "symbol": "RHIM",
    "name": "RHI MAGNESITA INDIA LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE743M01012",
    "listing_date": "2012-03-12"
  },
  {
    "symbol": "RHL",
    "name": "Robust Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE508K01013",
    "listing_date": "2023-04-25"
  },
  {
    "symbol": "RICOAUTO",
    "name": "Rico Auto Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE209B01025",
    "listing_date": "2003-05-12"
  },
  {
    "symbol": "RIIL",
    "name": "Reliance Industrial Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE046A01015",
    "listing_date": "1995-11-29"
  },
  {
    "symbol": "RISHABH",
    "name": "Rishabh Instruments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0N2P01017",
    "listing_date": "2023-09-11"
  },
  {
    "symbol": "RITCO",
    "name": "Ritco Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01EG01016",
    "listing_date": "2022-04-12"
  },
  {
    "symbol": "RITES",
    "name": "RITES Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE320J01015",
    "listing_date": "2018-07-02"
  },
  {
    "symbol": "RKDL",
    "name": "Ravi Kumar Distilleries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE722J01012",
    "listing_date": "2010-12-27"
  },
  {
    "symbol": "RKEC",
    "name": "RKEC Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE786W01010",
    "listing_date": "2020-12-18"
  },
  {
    "symbol": "RKFORGE",
    "name": "Ramkrishna Forgings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE399G01023",
    "listing_date": "2004-05-05"
  },
  {
    "symbol": "RKSWAMY",
    "name": "R K Swamy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0NQ801033",
    "listing_date": "2024-03-12"
  },
  {
    "symbol": "RMC",
    "name": "RMC Switchgears Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE655V01019",
    "listing_date": "2026-04-01"
  },
  {
    "symbol": "RMDRIP",
    "name": "R M Drip and Sprinklers Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE219Y01026",
    "listing_date": "2025-07-30"
  },
  {
    "symbol": "RML",
    "name": "Rane (Madras) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE050H01012",
    "listing_date": "2005-08-30"
  },
  {
    "symbol": "RNBDENIMS",
    "name": "R&B Denims Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE012Q01039",
    "listing_date": "2025-09-04"
  },
  {
    "symbol": "ROHLTD",
    "name": "Royal Orchid Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE283H01019",
    "listing_date": "2006-02-06"
  },
  {
    "symbol": "ROLEXRINGS",
    "name": "Rolex Rings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE645S01024",
    "listing_date": "2021-08-09"
  },
  {
    "symbol": "ROLLT",
    "name": "Rollatainers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE927A01040",
    "listing_date": "2016-11-22"
  },
  {
    "symbol": "RAJCC",
    "name": "Raj Oil Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE294G01026",
    "listing_date": "2020-10-06"
  },
  {
    "symbol": "ROSSARI",
    "name": "Rossari Biotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02A801020",
    "listing_date": "2020-07-23"
  },
  {
    "symbol": "ROSSELLIND",
    "name": "Rossell India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE847C01020",
    "listing_date": "2012-09-25"
  },
  {
    "symbol": "ROSSTECH",
    "name": "Rossell Techsys Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0OJW01016",
    "listing_date": "2024-12-09"
  },
  {
    "symbol": "ROTO",
    "name": "Roto Pumps Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE535D01037",
    "listing_date": "2022-04-21"
  },
  {
    "symbol": "ROUTE",
    "name": "ROUTE MOBILE LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE450U01017",
    "listing_date": "2020-09-21"
  },
  {
    "symbol": "RPEL",
    "name": "Raghav Productivity Enhancers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE912T01018",
    "listing_date": "2024-08-08"
  },
  {
    "symbol": "RPGLIFE",
    "name": "RPG Life Sciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE105J01010",
    "listing_date": "2008-06-10"
  },
  {
    "symbol": "RPOWER",
    "name": "Reliance Power Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE614G01033",
    "listing_date": "2008-02-11"
  },
  {
    "symbol": "RPPINFRA",
    "name": "R.P.P. Infra Projects Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE324L01013",
    "listing_date": "2010-12-06"
  },
  {
    "symbol": "RPPL",
    "name": "Rajshree Polypack Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE760W01023",
    "listing_date": "2021-11-26"
  },
  {
    "symbol": "RPSGVENT",
    "name": "RPSG VENTURES LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE425Y01011",
    "listing_date": "2019-01-25"
  },
  {
    "symbol": "RPTECH",
    "name": "Rashi Peripherals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0J1F01024",
    "listing_date": "2024-02-14"
  },
  {
    "symbol": "RRIL",
    "name": "RRIL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE951M01037",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "RRKABEL",
    "name": "R R Kabel Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE777K01022",
    "listing_date": "2023-09-20"
  },
  {
    "symbol": "RSDFIN",
    "name": "RSD Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE616F01022",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "RSL",
    "name": "Rajputana Stainless Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE313L01016",
    "listing_date": "2026-03-19"
  },
  {
    "symbol": "RSSOFTWARE",
    "name": "R. S. Software (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE165B01029",
    "listing_date": "1999-05-19"
  },
  {
    "symbol": "RSWM",
    "name": "RSWM Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE611A01016",
    "listing_date": "1995-02-15"
  },
  {
    "symbol": "RSYSTEMS",
    "name": "R Systems International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE411H01032",
    "listing_date": "2006-04-26"
  },
  {
    "symbol": "RTNINDIA",
    "name": "RattanIndia Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE834M01019",
    "listing_date": "2012-07-30"
  },
  {
    "symbol": "RTNPOWER",
    "name": "RattanIndia Power Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE399K01017",
    "listing_date": "2009-10-30"
  },
  {
    "symbol": "RUBFILA",
    "name": "Rubfila International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE642C01025",
    "listing_date": "2024-08-08"
  },
  {
    "symbol": "RUBICON",
    "name": "Rubicon Research Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE506V01022",
    "listing_date": "2025-10-16"
  },
  {
    "symbol": "RUBYMILLS",
    "name": "The Ruby Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE301D01026",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "RUCHINFRA",
    "name": "Ruchi Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE413B01023",
    "listing_date": "1996-10-16"
  },
  {
    "symbol": "RUCHIRA",
    "name": "Ruchira Papers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE803H01014",
    "listing_date": "2006-12-20"
  },
  {
    "symbol": "RUDRA",
    "name": "Rudra Global Infra Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE027T01023",
    "listing_date": "2025-12-19"
  },
  {
    "symbol": "RUPA",
    "name": "Rupa & Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE895B01021",
    "listing_date": "2011-12-07"
  },
  {
    "symbol": "RUSHIL",
    "name": "Rushil Decor Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE573K01025",
    "listing_date": "2011-07-07"
  },
  {
    "symbol": "RUSTOMJEE",
    "name": "Keystone Realtors Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE263M01029",
    "listing_date": "2022-11-24"
  },
  {
    "symbol": "RVHL",
    "name": "Ravinder Heights Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE09E501017",
    "listing_date": "2020-12-18"
  },
  {
    "symbol": "RVNL",
    "name": "Rail Vikas Nigam Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE415G01027",
    "listing_date": "2019-04-11"
  },
  {
    "symbol": "RVTH",
    "name": "Revathi Equipment India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0DAB01012",
    "listing_date": "2024-09-11"
  },
  {
    "symbol": "S&SPOWER",
    "name": "S&S Power Switchgears Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE902B01017",
    "listing_date": "1995-09-27"
  },
  {
    "symbol": "SAATVIKGL",
    "name": "Saatvik Green Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE13B501022",
    "listing_date": "2025-09-26"
  },
  
  {
    "symbol": "SADBHAV",
    "name": "Sadbhav Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE226H01026",
    "listing_date": "2006-03-01"
  },
  {
    "symbol": "SADBHIN",
    "name": "Sadbhav Infrastructure Project Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE764L01010",
    "listing_date": "2015-09-16"
  },
  {
    "symbol": "SADHNANIQ",
    "name": "Sadhana Nitrochem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE888C01040",
    "listing_date": "2023-05-05"
  },
  {
    "symbol": "SAFARI",
    "name": "Safari Industries (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE429E01023",
    "listing_date": "2019-09-12"
  },
  {
    "symbol": "SAGARDEEP",
    "name": "Sagardeep Alloys Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE976T01013",
    "listing_date": "2019-01-25"
  },
  {
    "symbol": "SAGCEM",
    "name": "Sagar Cements Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE229C01021",
    "listing_date": "2007-01-29"
  },
  {
    "symbol": "SAGILITY",
    "name": "SAGILITY LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0W2G01015",
    "listing_date": "2024-11-12"
  },
  {
    "symbol": "SAHLIBHFI",
    "name": "Shalibhadra Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE861D01011",
    "listing_date": "2026-04-10"
  },
  {
    "symbol": "SAHYADRI",
    "name": "Sahyadri Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE280H01015",
    "listing_date": "2023-04-06"
  },
  {
    "symbol": "SAIL",
    "name": "Steel Authority of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE114A01011",
    "listing_date": "1995-07-06"
  },
  {
    "symbol": "SAILIFE",
    "name": "Sai Life Sciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE570L01029",
    "listing_date": "2024-12-18"
  },
  {
    "symbol": "SAIPARENT",
    "name": "Sai Parenterals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0H9F01037",
    "listing_date": "2026-04-02"
  },
  {
    "symbol": "SAKAR",
    "name": "Sakar Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE732S01012",
    "listing_date": "2019-04-11"
  },
  {
    "symbol": "SAKHTISUG",
    "name": "Sakthi Sugars Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE623A01011",
    "listing_date": "1995-09-06"
  },
  {
    "symbol": "SAKSOFT",
    "name": "Saksoft Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE667G01023",
    "listing_date": "2005-05-09"
  },
  {
    "symbol": "SAKUMA",
    "name": "Sakuma Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE190H01024",
    "listing_date": "2006-03-08"
  },
  {
    "symbol": "SALASAR",
    "name": "Salasar Techno Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE170V01027",
    "listing_date": "2017-07-25"
  },
  {
    "symbol": "SALONA",
    "name": "Salona Cotspin Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE498E01010",
    "listing_date": "2016-06-16"
  },
  {
    "symbol": "SALSTEEL",
    "name": "S.A.L. Steel Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE658G01014",
    "listing_date": "2004-11-24"
  },
  {
    "symbol": "SALZERELEC",
    "name": "Salzer Electronics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE457F01013",
    "listing_date": "2015-12-02"
  },
  {
    "symbol": "SAMBHAAV",
    "name": "Sambhaav Media Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE699B01027",
    "listing_date": "1996-06-05"
  },
  {
    "symbol": "SAMBHV",
    "name": "Sambhv Steel Tubes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE12NJ01018",
    "listing_date": "2025-07-02"
  },
  {
    "symbol": "SAMHI",
    "name": "Samhi Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE08U801020",
    "listing_date": "2023-09-22"
  },
  {
    "symbol": "SAMMAANCAP",
    "name": "Sammaan Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE148I01020",
    "listing_date": "2013-07-23"
  },
  {
    "symbol": "SAMPANN",
    "name": "Sampann Utpadan India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE735M01018",
    "listing_date": "2012-07-27"
  },
  {
    "symbol": "SANATHAN",
    "name": "Sanathan Textiles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JPD01013",
    "listing_date": "2024-12-27"
  },
  {
    "symbol": "SANDESH",
    "name": "The Sandesh Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE583B01015",
    "listing_date": "2002-11-26"
  },
  {
    "symbol": "SANDHAR",
    "name": "Sandhar Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE278H01035",
    "listing_date": "2018-04-02"
  },
  {
    "symbol": "SANDUMA",
    "name": "Sandur Manganese & Iron Ores Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE149K01016",
    "listing_date": "2023-09-07"
  },
  {
    "symbol": "SANGAMIND",
    "name": "Sangam (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE495C01010",
    "listing_date": "1996-07-17"
  },
  {
    "symbol": "SANGHVIMOV",
    "name": "Sanghvi Movers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE989A01032",
    "listing_date": "2007-01-24"
  },
  {
    "symbol": "AGASTYAEN",
    "name": "Agastya Energy and Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE753W01010",
    "listing_date": "2019-07-15"
  },
  {
    "symbol": "SANOFI",
    "name": "Sanofi India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE058A01010",
    "listing_date": "2003-05-19"
  },
  {
    "symbol": "SANOFICONR",
    "name": "Sanofi Consumer Healthcare India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0UOS01011",
    "listing_date": "2024-09-13"
  },
  {
    "symbol": "SANSERA",
    "name": "Sansera Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE953O01021",
    "listing_date": "2021-09-24"
  },
  {
    "symbol": "SANSTAR",
    "name": "Sanstar Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE08NE01025",
    "listing_date": "2024-07-26"
  },
  {
    "symbol": "SAPPHIRE",
    "name": "Sapphire Foods India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE806T01020",
    "listing_date": "2021-11-18"
  },
  {
    "symbol": "SAPPL",
    "name": "Shree Ajit Pulp & Paper Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE185C01017",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SARDAEN",
    "name": "Sarda Energy & Minerals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE385C01021",
    "listing_date": "2009-12-03"
  },
  {
    "symbol": "SAREGAMA",
    "name": "Saregama India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE979A01025",
    "listing_date": "1997-07-30"
  },
  {
    "symbol": "SARLAPOLY",
    "name": "Sarla Performance Fibers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE453D01025",
    "listing_date": "2007-01-19"
  },
  {
    "symbol": "SARVESHWAR",
    "name": "Sarveshwar Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE324X01026",
    "listing_date": "2022-12-08"
  },
  {
    "symbol": "SASKEN",
    "name": "Sasken Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE231F01020",
    "listing_date": "2005-09-09"
  },
  {
    "symbol": "SATIA",
    "name": "Satia Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE170E01023",
    "listing_date": "2019-07-17"
  },
  {
    "symbol": "SATIN",
    "name": "Satin Creditcare Network Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE836B01017",
    "listing_date": "2015-08-26"
  },
  {
    "symbol": "SAURASHCEM",
    "name": "Saurashtra Cement Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE626A01014",
    "listing_date": "2024-02-27"
  },
  {
    "symbol": "SAYAJIHOTL",
    "name": "Sayaji Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE318C01014",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SBC",
    "name": "SBC Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE04AK01028",
    "listing_date": "2021-11-23"
  },
  {
    "symbol": "SBCL",
    "name": "Shivalik Bimetal Controls Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE386D01027",
    "listing_date": "2021-06-24"
  },
  {
    "symbol": "SBFC",
    "name": "SBFC Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE423Y01016",
    "listing_date": "2023-08-16"
  },
  {
    "symbol": "SBGLP",
    "name": "Suratwwala Business Group Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE05ST01028",
    "listing_date": "2023-02-10"
  },
  {
    "symbol": "SBICARD",
    "name": "SBI Cards and Payment Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE018E01016",
    "listing_date": "2020-03-16"
  },
  {
    "symbol": "SBILIFE",
    "name": "SBI Life Insurance Company Limited",
    "sector": "Financials",
    "industry": "Insurance",
    "isin": "INE123W01016",
    "listing_date": "2017-05-03"
  },
  {
    "symbol": "SBIN",
    "name": "State Bank of India",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE062A01020",
    "listing_date": "1991-08-13"
  },
  {
    "symbol": "SCANSTL",
    "name": "Scan Steels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE099G01011",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SCHAEFFLER",
    "name": "Schaeffler India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE513A01022",
    "listing_date": "2000-11-29"
  },
  {
    "symbol": "SCHAND",
    "name": "S Chand And Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE807K01035",
    "listing_date": "2017-05-09"
  },
  {
    "symbol": "SCHNEIDER",
    "name": "Schneider Electric Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE839M01018",
    "listing_date": "2012-03-20"
  },
  {
    "symbol": "SCI",
    "name": "Shipping Corporation Of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE109A01011",
    "listing_date": "1997-08-13"
  },
  {
    "symbol": "SCILAL",
    "name": "Shipping Corporation of India Land and Assets Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0PB301013",
    "listing_date": "2024-03-19"
  },
  {
    "symbol": "SCODATUBES",
    "name": "Scoda Tubes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE090501011",
    "listing_date": "2025-06-04"
  },
  {
    "symbol": "SCPL",
    "name": "Sheetal Cool Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE501Y01019",
    "listing_date": "2022-11-22"
  },
  {
    "symbol": "SDBL",
    "name": "Som Distilleries & Breweries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE480C01038",
    "listing_date": "2014-03-18"
  },
  {
    "symbol": "SEAMECLTD",
    "name": "Seamec Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE497B01018",
    "listing_date": "1995-06-28"
  },
  {
    "symbol": "SECMARK",
    "name": "SecMark Consultancy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0BTM01013",
    "listing_date": "2023-10-16"
  },
  {
    "symbol": "SECURKLOUD",
    "name": "SECUREKLOUD TECHNOLOGIES LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE650K01021",
    "listing_date": "2014-01-29"
  },
  {
    "symbol": "SEDEMAC",
    "name": "SEDEMAC Mechatronics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00XB01019",
    "listing_date": "2026-03-11"
  },
  {
    "symbol": "SEIL",
    "name": "Shanti Educational Initiatives Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE440T01028",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SEJALLTD",
    "name": "Sejal Glass Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE955I01044",
    "listing_date": "2021-12-13"
  },
  {
    "symbol": "SELMC",
    "name": "SEL Manufacturing Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE105I01020",
    "listing_date": "2021-10-26"
  },
  {
    "symbol": "SEMAC",
    "name": "Semac Construction Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE617A01013",
    "listing_date": "2005-08-11"
  },
  {
    "symbol": "SENCO",
    "name": "Senco Gold Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE602W01027",
    "listing_date": "2023-07-14"
  },
  {
    "symbol": "SENORES",
    "name": "Senores Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0RB801010",
    "listing_date": "2024-12-30"
  },
  {
    "symbol": "SEPC",
    "name": "SEPC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE964H01014",
    "listing_date": "2008-02-20"
  },
  {
    "symbol": "SERVOTECH",
    "name": "Servotech Renewable Power System Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE782X01033",
    "listing_date": "2021-09-02"
  },
  {
    "symbol": "SESHAPAPER",
    "name": "Seshasayee Paper and Boards Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE630A01024",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "SETCO",
    "name": "Setco Automotive Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE878E01021",
    "listing_date": "2016-07-01"
  },
  {
    "symbol": "SETL",
    "name": "Standard Engineering Technology Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0M4D01010",
    "listing_date": "2025-01-13"
  },
  {
    "symbol": "SEYAIND",
    "name": "Seya Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE573R01012",
    "listing_date": "2019-07-11"
  },
  {
    "symbol": "SFL",
    "name": "Sheela Foam Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE916U01025",
    "listing_date": "2016-12-09"
  },
  {
    "symbol": "SGFIN",
    "name": "SG Finserve Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE618R01015",
    "listing_date": "2025-08-05"
  },
  {
    "symbol": "SGIL",
    "name": "Synergy Green Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00QT01015",
    "listing_date": "2021-07-28"
  },
  {
    "symbol": "SGL",
    "name": "STL Global Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE353H01010",
    "listing_date": "2006-04-10"
  },
  {
    "symbol": "SGMART",
    "name": "SG Mart Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE385F01024",
    "listing_date": "2025-09-12"
  },
  {
    "symbol": "SHADOWFAX",
    "name": "Shadowfax Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE12UN01015",
    "listing_date": "2026-01-28"
  },
  {
    "symbol": "SHAH",
    "name": "Shah Metacorp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE482J01021",
    "listing_date": "2010-10-27"
  },
  {
    "symbol": "SHAHALLOYS",
    "name": "Shah Alloys Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE640C01011",
    "listing_date": "2005-06-16"
  },
  {
    "symbol": "SHAILY",
    "name": "Shaily Engineering Plastics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE151G01028",
    "listing_date": "2022-04-04"
  },
  {
    "symbol": "SHAKTIPUMP",
    "name": "Shakti Pumps (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE908D01010",
    "listing_date": "2015-01-29"
  },
  {
    "symbol": "SHALBY",
    "name": "Shalby Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE597J01018",
    "listing_date": "2017-12-15"
  },
  {
    "symbol": "SHALPAINTS",
    "name": "Shalimar Paints Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE849C01026",
    "listing_date": "2008-03-03"
  },
  {
    "symbol": "SHANKARA",
    "name": "Shankara Building Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE274V01019",
    "listing_date": "2017-04-05"
  },
  {
    "symbol": "SHANTI",
    "name": "Shanti Overseas (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE933X01016",
    "listing_date": "2021-09-16"
  },
  {
    "symbol": "SHANTIGEAR",
    "name": "Shanthi Gears Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE631A01022",
    "listing_date": "1996-01-17"
  },
  {
    "symbol": "SHANTIGOLD",
    "name": "Shanti Gold International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE06ZD01017",
    "listing_date": "2025-08-01"
  },
  {
    "symbol": "SHARDACROP",
    "name": "Sharda Cropchem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE221J01015",
    "listing_date": "2014-09-23"
  },
  {
    "symbol": "SHARDAMOTR",
    "name": "Sharda Motor Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE597I01028",
    "listing_date": "2015-09-03"
  },
  {
    "symbol": "SHARDUL",
    "name": "Shardul Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE037B01020",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SHAREINDIA",
    "name": "Share India Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE932X01026",
    "listing_date": "2020-09-21"
  },
  {
    "symbol": "SHBAJRG",
    "name": "Shri Bajrang Alliance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE402H01015",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SHEKHAWATI",
    "name": "Shekhawati Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE268L01046",
    "listing_date": "2011-01-12"
  },
  {
    "symbol": "SHEMAROO",
    "name": "Shemaroo Entertainment Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE363M01019",
    "listing_date": "2014-10-01"
  },
  {
    "symbol": "SHILCTECH",
    "name": "Shilchar Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE024F01011",
    "listing_date": "2025-11-24"
  },
  {
    "symbol": "SHILPAMED",
    "name": "Shilpa Medicare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE790G01031",
    "listing_date": "2009-12-03"
  },
  {
    "symbol": "SHINDL",
    "name": "Sharat Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE220Z01013",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SHIVALIK",
    "name": "Shivalik Rasayan Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE788J01021",
    "listing_date": "2021-12-09"
  },
  {
    "symbol": "SHIVAMAUTO",
    "name": "Shivam Autotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE637H01024",
    "listing_date": "2006-11-21"
  },
  {
    "symbol": "SHIVAMILLS",
    "name": "Shiva Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE644Y01017",
    "listing_date": "2018-02-26"
  },
  {
    "symbol": "SHIVATEX",
    "name": "Shiva Texyarn Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE705C01020",
    "listing_date": "2017-12-26"
  },
  {
    "symbol": "SHIVAUM",
    "name": "Shiv Aum Steels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE719F01016",
    "listing_date": "2025-11-14"
  },
  {
    "symbol": "SHK",
    "name": "S H Kelkar and Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE500L01026",
    "listing_date": "2015-11-16"
  },
  {
    "symbol": "SHOPERSTOP",
    "name": "Shoppers Stop Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE498B01024",
    "listing_date": "2005-05-23"
  },
  {
    "symbol": "SHRADHA",
    "name": "Shradha Realty Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE715Y01031",
    "listing_date": "2020-10-22"
  },
  {
    "symbol": "SHREDIGCEM",
    "name": "Shree Digvijay Cement Co.Ltd",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE232A01011",
    "listing_date": "2020-01-28"
  },
  {
    "symbol": "SHREECEM",
    "name": "SHREE CEMENT LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE070A01015",
    "listing_date": "1995-04-26"
  },
  {
    "symbol": "SHREEJISPG",
    "name": "Shreeji Shipping Global Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1B6101010",
    "listing_date": "2025-08-26"
  },
  {
    "symbol": "SHREEPUSHK",
    "name": "Shree Pushkar Chemicals & Fertilisers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE712K01011",
    "listing_date": "2015-09-10"
  },
  {
    "symbol": "SHREERAMA",
    "name": "Shree Rama Multi-Tech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE879A01019",
    "listing_date": "2000-03-13"
  },
  {
    "symbol": "SHREYANIND",
    "name": "Shreyans Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE231C01019",
    "listing_date": "1996-11-06"
  },
  {
    "symbol": "SHRIKRISH",
    "name": "Shri Krishna Devcon Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE997I01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SHRINGARMS",
    "name": "Shringar House of Mangalsutra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1B3L01017",
    "listing_date": "2025-09-17"
  },
  {
    "symbol": "SHRIPISTON",
    "name": "Shriram Pistons & Rings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE526E01018",
    "listing_date": "2016-06-02"
  },
  {
    "symbol": "SHRIRAMFIN",
    "name": "Shriram Finance Limited",
    "sector": "Financials",
    "industry": "Finance",
    "isin": "INE721A01047",
    "listing_date": "2007-12-11"
  },
  {
    "symbol": "SHRIRAMPPS",
    "name": "Shriram Properties Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE217L01019",
    "listing_date": "2021-12-20"
  },
  {
    "symbol": "SHYAMCENT",
    "name": "Shyam Century Ferrous Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE979R01011",
    "listing_date": "2015-07-28"
  },
  {
    "symbol": "SHYAMMETL",
    "name": "Shyam Metalics and Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE810G01011",
    "listing_date": "2021-06-24"
  },
  {
    "symbol": "SHYAMTEL",
    "name": "Shyam Telecom Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE635A01023",
    "listing_date": "2006-11-06"
  },
  {
    "symbol": "SICAGEN",
    "name": "Sicagen India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE176J01011",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SICALLOG",
    "name": "Sical Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE075B01020",
    "listing_date": "2023-10-12"
  },
  {
    "symbol": "SIEMENS",
    "name": "Siemens Limited",
    "sector": "Industrials",
    "industry": "Electrical Equipment",
    "isin": "INE003A01024",
    "listing_date": "1992-11-02"
  },
  {
    "symbol": "SIGACHI",
    "name": "Sigachi Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0D0K01022",
    "listing_date": "2021-11-15"
  },
  {
    "symbol": "SIGIND",
    "name": "Signet Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE529F01035",
    "listing_date": "2018-08-29"
  },
  {
    "symbol": "SIGMA",
    "name": "Sigma Solve Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0A0S01028",
    "listing_date": "2023-06-09"
  },
  {
    "symbol": "SIGMAADV",
    "name": "SIGMA ADVANCED SYSTEMS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE933B01012",
    "listing_date": "2007-07-19"
  },
  {
    "symbol": "SIGNATURE",
    "name": "Signatureglobal (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE903U01023",
    "listing_date": "2023-09-27"
  },
  {
    "symbol": "SIGNPOST",
    "name": "Signpost India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0KGZ01021",
    "listing_date": "2024-02-14"
  },
  {
    "symbol": "SIKA",
    "name": "Sika Interplant Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE438E01032",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SIKKO",
    "name": "Sikko Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE112X01025",
    "listing_date": "2021-10-22"
  },
  {
    "symbol": "SIL",
    "name": "Standard Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE173A01025",
    "listing_date": "2004-01-27"
  },
  {
    "symbol": "SILGO",
    "name": "Silgo Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01II01013",
    "listing_date": "2021-03-03"
  },
  {
    "symbol": "SILINV",
    "name": "SIL Investments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE923A01015",
    "listing_date": "1996-05-22"
  },
  {
    "symbol": "CRESTO",
    "name": "CRESTO TECHNO LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE203Y01012",
    "listing_date": "2020-07-08"
  },
  {
    "symbol": "SILVERTUC",
    "name": "Silver Touch Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE625X01026",
    "listing_date": "2022-05-12"
  },
  {
    "symbol": "SIMPLEXINF",
    "name": "Simplex Infrastructures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE059B01024",
    "listing_date": "2004-03-09"
  },
  {
    "symbol": "SINCLAIR",
    "name": "Sinclairs Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE985A01022",
    "listing_date": "2024-04-10"
  },
  {
    "symbol": "SINDHUTRAD",
    "name": "Sindhu Trade Links Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE325D01025",
    "listing_date": "2023-06-20"
  },
  {
    "symbol": "SINGERIND",
    "name": "Singer India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE638A01035",
    "listing_date": "2026-03-19"
  },
  {
    "symbol": "SINTERCOM",
    "name": "Sintercom India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE129Z01016",
    "listing_date": "2020-10-07"
  },
  {
    "symbol": "SIRCA",
    "name": "Sirca Paints India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE792Z01011",
    "listing_date": "2019-07-22"
  },
  {
    "symbol": "SIS",
    "name": "SIS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE285J01028",
    "listing_date": "2017-08-10"
  },
  {
    "symbol": "SIYSIL",
    "name": "Siyaram Silk Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE076B01028",
    "listing_date": "2007-01-29"
  },
  {
    "symbol": "SJS",
    "name": "S.J.S. Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE284S01014",
    "listing_date": "2021-11-15"
  },
  {
    "symbol": "SJVN",
    "name": "SJVN Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE002L01015",
    "listing_date": "2010-05-20"
  },
  {
    "symbol": "SKFINDIA",
    "name": "SKF India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE640A01023",
    "listing_date": "1999-01-27"
  },
  {
    "symbol": "SKFINDUS",
    "name": "SKF India (Industrial) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE2J8701016",
    "listing_date": "2025-12-05"
  },
  {
    "symbol": "SKIPPER",
    "name": "Skipper Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE439E01022",
    "listing_date": "2015-05-27"
  },
  {
    "symbol": "SKMEGGPROD",
    "name": "SKM Egg Products Export (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE411D01023",
    "listing_date": "1997-03-14"
  },
  {
    "symbol": "SKYGOLD",
    "name": "SKY GOLD AND DIAMONDS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01IU01018",
    "listing_date": "2023-01-06"
  },
  {
    "symbol": "SMARTLINK",
    "name": "Smartlink Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE178C01020",
    "listing_date": "2001-04-11"
  },
  {
    "symbol": "SMARTWORKS",
    "name": "Smartworks Coworking Spaces Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0NAZ01010",
    "listing_date": "2025-07-17"
  },
  {
    "symbol": "SMCGLOBAL",
    "name": "SMC Global Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE103C01036",
    "listing_date": "2021-02-24"
  },
  {
    "symbol": "SMLMAH",
    "name": "SML Mahindra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE294B01019",
    "listing_date": "2003-08-29"
  },
  {
    "symbol": "SMLT",
    "name": "Sarthak Metals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE017W01010",
    "listing_date": "2021-11-25"
  },
  {
    "symbol": "SMSPHARMA",
    "name": "SMS Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE812G01025",
    "listing_date": "2007-02-28"
  },
  {
    "symbol": "SNOWMAN",
    "name": "Snowman Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE734N01019",
    "listing_date": "2014-09-12"
  },
  {
    "symbol": "SOBHA",
    "name": "Sobha Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE671H01015",
    "listing_date": "2006-12-20"
  },
  {
    "symbol": "SOFTTECH",
    "name": "Softtech Engineers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE728Z01015",
    "listing_date": "2022-02-25"
  },
  {
    "symbol": "SOLARA",
    "name": "Solara Active Pharma Sciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE624Z01016",
    "listing_date": "2018-06-27"
  },
  {
    "symbol": "SOLARINDS",
    "name": "Solar Industries India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE343H01029",
    "listing_date": "2006-04-03"
  },
  {
    "symbol": "SOLARWORLD",
    "name": "Solarworld Energy Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0TY101024",
    "listing_date": "2025-09-30"
  },
  {
    "symbol": "SOLEX",
    "name": "Solex Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE880Y01017",
    "listing_date": "2025-10-08"
  },
  {
    "symbol": "SOMANYCERA",
    "name": "Somany Ceramics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE355A01028",
    "listing_date": "1995-11-22"
  },
  {
    "symbol": "SOMATEX",
    "name": "Soma Textiles & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE314C01013",
    "listing_date": "1996-08-14"
  },
  {
    "symbol": "SOMICONVEY",
    "name": "Somi Conveyor Beltings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE323J01019",
    "listing_date": "2016-07-18"
  },
  {
    "symbol": "SONACOMS",
    "name": "Sona BLW Precision Forgings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE073K01018",
    "listing_date": "2021-06-24"
  },
  {
    "symbol": "SONAL",
    "name": "Sonal Mercantile Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE321M01017",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SONAMLTD",
    "name": "SONAM LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00LM01029",
    "listing_date": "2022-04-07"
  },
  {
    "symbol": "SONATSOFTW",
    "name": "Sonata Software Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE269A01021",
    "listing_date": "1999-07-28"
  },
  {
    "symbol": "SOTL",
    "name": "Savita Oil Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE035D01020",
    "listing_date": "1995-06-28"
  },
  {
    "symbol": "SOUTHBANK",
    "name": "The South Indian Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE683A01023",
    "listing_date": "1998-12-08"
  },
  {
    "symbol": "SOUTHWEST",
    "name": "South West Pinnacle Exploration Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE980Y01015",
    "listing_date": "2019-04-18"
  },
  {
    "symbol": "SPAL",
    "name": "S. P. Apparels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE212I01024",
    "listing_date": "2016-08-12"
  },
  {
    "symbol": "SPANDANA",
    "name": "Spandana Sphoorty Financial Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE572J01011",
    "listing_date": "2019-08-19"
  },
  {
    "symbol": "SPARC",
    "name": "Sun Pharma Advanced Research Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE232I01014",
    "listing_date": "2007-07-18"
  },
  {
    "symbol": "SPCENET",
    "name": "Spacenet Enterprises India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE970N01027",
    "listing_date": "2017-01-10"
  },
  {
    "symbol": "SPECIALITY",
    "name": "Speciality Restaurants Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE247M01014",
    "listing_date": "2012-05-30"
  },
  {
    "symbol": "SPECTRUM",
    "name": "Spectrum Electrical Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01EO01010",
    "listing_date": "2025-03-28"
  },
  {
    "symbol": "SPENCERS",
    "name": "Spencer's Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE020801028",
    "listing_date": "2019-01-25"
  },
  {
    "symbol": "SPIC",
    "name": "Southern Petrochemicals Industries Corporation  Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE147A01011",
    "listing_date": "1996-01-10"
  },
  {
    "symbol": "SPLIL",
    "name": "SPL Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE978G01016",
    "listing_date": "2005-07-26"
  },
  {
    "symbol": "SPLPETRO",
    "name": "Supreme Petrochem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE663A01033",
    "listing_date": "2022-05-24"
  },
  {
    "symbol": "SPMLINFRA",
    "name": "SPML Infra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE937A01023",
    "listing_date": "1996-02-14"
  },
  {
    "symbol": "SPORTKING",
    "name": "Sportking India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE885H01029",
    "listing_date": "2022-08-24"
  },
  {
    "symbol": "SRD",
    "name": "Shankar Lal Rampal Dye-Chem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01NE01012",
    "listing_date": "2024-10-09"
  },
  {
    "symbol": "SREEL",
    "name": "Sreeleathers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE099F01013",
    "listing_date": "2014-01-01"
  },
  {
    "symbol": "SRF",
    "name": "SRF Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE647A01010",
    "listing_date": "2003-08-18"
  },
  {
    "symbol": "SRGHFL",
    "name": "SRG Housing Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE559N01010",
    "listing_date": "2023-08-21"
  },
  {
    "symbol": "SRHHYPOLTD",
    "name": "Sree Rayalaseema Hi-Strength Hypo Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE917H01012",
    "listing_date": "2007-05-08"
  },
  {
    "symbol": "SRM",
    "name": "SRM Contractors Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0R6Z01013",
    "listing_date": "2024-04-03"
  },
  {
    "symbol": "SRTL",
    "name": "Shree Ram Twistex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE19GK01015",
    "listing_date": "2026-03-02"
  },
  
  {
    "symbol": "SSDL",
    "name": "Saraswati Saree Depot Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0PQ101010",
    "listing_date": "2024-08-20"
  },
  {
    "symbol": "SSWL",
    "name": "Steel Strips Wheels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE802C01033",
    "listing_date": "2005-06-06"
  },
  {
    "symbol": "STALLION",
    "name": "Stallion India Fluorochemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0RYC01010",
    "listing_date": "2025-01-23"
  },
  {
    "symbol": "STANLEY",
    "name": "Stanley Lifestyles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01A001028",
    "listing_date": "2024-06-28"
  },
  {
    "symbol": "STAR",
    "name": "Strides Pharma Science Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE939A01011",
    "listing_date": "2000-02-02"
  },
  {
    "symbol": "STARCEMENT",
    "name": "Star Cement Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE460H01021",
    "listing_date": "2017-06-16"
  },
  {
    "symbol": "STARHEALTH",
    "name": "Star Health and Allied Insurance Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE575P01011",
    "listing_date": "2021-12-10"
  },
  {
    "symbol": "STARPAPER",
    "name": "Star Paper Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE733A01018",
    "listing_date": "1995-09-13"
  },
  {
    "symbol": "STARTECK",
    "name": "Starteck Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE992I01013",
    "listing_date": "2022-05-04"
  },
  {
    "symbol": "STCINDIA",
    "name": "The State Trading Corporation of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE655A01013",
    "listing_date": "2003-04-01"
  },
  {
    "symbol": "STEELCAS",
    "name": "Steelcast Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE124E01038",
    "listing_date": "2021-11-23"
  },
  {
    "symbol": "STEELCITY",
    "name": "Steel City Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE395H01011",
    "listing_date": "2019-06-27"
  },
  {
    "symbol": "STEELXIND",
    "name": "STEEL EXCHANGE INDIA LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE503B01021",
    "listing_date": "2017-07-20"
  },
  {
    "symbol": "STEL",
    "name": "Stel Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE577L01016",
    "listing_date": "2011-02-09"
  },
  {
    "symbol": "STERTOOLS",
    "name": "Sterling Tools Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE334A01023",
    "listing_date": "2006-02-02"
  },
  {
    "symbol": "STLNETWORK",
    "name": "STL Networks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1VXE01018",
    "listing_date": "2025-09-04"
  },
  {
    "symbol": "STLTECH",
    "name": "Sterlite Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE089C01029",
    "listing_date": "2000-12-08"
  },
  {
    "symbol": "STOVEKRAFT",
    "name": "Stove Kraft Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00IN01015",
    "listing_date": "2021-02-05"
  },
  {
    "symbol": "STUDDS",
    "name": "Studds Accessories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00Q601028",
    "listing_date": "2025-11-07"
  },
  {
    "symbol": "STYL",
    "name": "Seshaasai Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE04VU01023",
    "listing_date": "2025-09-30"
  },
  {
    "symbol": "STYLAMIND",
    "name": "Stylam Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE239C01020",
    "listing_date": "2021-08-02"
  },
  {
    "symbol": "STYLEBAAZA",
    "name": "Baazar Style Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01FR01028",
    "listing_date": "2024-09-06"
  },
  {
    "symbol": "STYRENIX",
    "name": "Styrenix Performance Materials Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE189B01011",
    "listing_date": "1995-03-29"
  },
  {
    "symbol": "SUBEXLTD",
    "name": "Subex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE754A01055",
    "listing_date": "2020-11-05"
  },
  {
    "symbol": "SUBROS",
    "name": "Subros Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE287B01021",
    "listing_date": "2005-07-13"
  },
  {
    "symbol": "SUDARCOLOR",
    "name": "Sudarshan Colorants India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE492A01029",
    "listing_date": "1995-06-14"
  },
  {
    "symbol": "SUDARSCHEM",
    "name": "Sudarshan Chemical Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE659A01023",
    "listing_date": "1995-05-25"
  },
  {
    "symbol": "SUDEEPPHRM",
    "name": "Sudeep Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0QPI01025",
    "listing_date": "2025-11-28"
  },
  {
    "symbol": "SUKHJITS",
    "name": "Sukhjit Starch & Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE450E01029",
    "listing_date": "2022-11-07"
  },
  {
    "symbol": "SULA",
    "name": "Sula Vineyards Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE142Q01026",
    "listing_date": "2022-12-22"
  },
  {
    "symbol": "SUMEETINDS",
    "name": "Sumeet Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE235C01036",
    "listing_date": "2010-12-10"
  },
  {
    "symbol": "SUMICHEM",
    "name": "Sumitomo Chemical India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE258G01013",
    "listing_date": "2020-01-27"
  },
  {
    "symbol": "SUMIT",
    "name": "Sumit Woods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE748Z01013",
    "listing_date": "2019-07-30"
  },
  {
    "symbol": "SUMMITSEC",
    "name": "Summit Securities Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE519C01017",
    "listing_date": "2011-01-28"
  },
  {
    "symbol": "SUNCLAY",
    "name": "Sundaram Clayton Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0Q3R01026",
    "listing_date": "2023-12-29"
  },
  {
    "symbol": "SUNDARAM",
    "name": "Sundaram Multi Pap Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE108E01023",
    "listing_date": "2010-06-02"
  },
  {
    "symbol": "SUNDARMFIN",
    "name": "Sundaram Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE660A01013",
    "listing_date": "1998-01-07"
  },
  {
    "symbol": "SUNDRMBRAK",
    "name": "Sundaram Brake Linings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE073D01013",
    "listing_date": "1996-07-17"
  },
  {
    "symbol": "SUNDRMFAST",
    "name": "Sundram Fasteners Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE387A01021",
    "listing_date": "2000-06-07"
  },
  {
    "symbol": "SUNDROP",
    "name": "Sundrop Brands Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE209A01019",
    "listing_date": "2002-12-06"
  },
  {
    "symbol": "SUNFLAG",
    "name": "Sunflag Iron And Steel Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE947A01014",
    "listing_date": "2005-09-29"
  },
  {
    "symbol": "SUNPHARMA",
    "name": "Sun Pharmaceutical Industries Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals",
    "isin": "INE044A01036",
    "listing_date": "1994-03-23"
  },
  {
    "symbol": "SUNTECK",
    "name": "Sunteck Realty Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE805D01034",
    "listing_date": "2009-11-13"
  },
  {
    "symbol": "SUNTV",
    "name": "Sun TV Network Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE424H01027",
    "listing_date": "2006-04-24"
  },
  {
    "symbol": "SUPERHOUSE",
    "name": "Superhouse Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE712B01010",
    "listing_date": "2014-09-26"
  },
  {
    "symbol": "SUPERSPIN",
    "name": "Super Spinning Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE662A01027",
    "listing_date": "2004-07-08"
  },
  {
    "symbol": "SUPRAJIT",
    "name": "Suprajit Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE399C01030",
    "listing_date": "2005-02-18"
  },
  {
    "symbol": "SUPREME",
    "name": "Supreme Holdings & Hospitality (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE822E01011",
    "listing_date": "2025-02-03"
  },
  {
    "symbol": "SUPREMEIND",
    "name": "Supreme Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE195A01028",
    "listing_date": "1995-07-19"
  },
  {
    "symbol": "SUPREMEINF",
    "name": "Supreme Infrastructure India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE550H01011",
    "listing_date": "2007-10-18"
  },
  {
    "symbol": "SUPRIYA",
    "name": "Supriya Lifescience Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE07RO01027",
    "listing_date": "2021-12-28"
  },
  {
    "symbol": "SURAJEST",
    "name": "Suraj Estate Developers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE843S01025",
    "listing_date": "2023-12-26"
  },
  {
    "symbol": "SURAJLTD",
    "name": "Suraj Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE713C01016",
    "listing_date": "2024-08-29"
  },
  {
    "symbol": "SURAKSHA",
    "name": "Suraksha Diagnostic Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE877V01027",
    "listing_date": "2024-12-06"
  },
  {
    "symbol": "SURANASOL",
    "name": "Surana Solar Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE272L01022",
    "listing_date": "2011-01-07"
  },
  {
    "symbol": "SURANAT&P",
    "name": "Surana Telecom and Power Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE130B01031",
    "listing_date": "2002-05-22"
  },
  {
    "symbol": "SURYALA",
    "name": "Suryalata Spinning Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE132C01027",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "SURYALAXMI",
    "name": "Suryalakshmi Cotton Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE713B01026",
    "listing_date": "2005-06-15"
  },
  {
    "symbol": "SURYAROSNI",
    "name": "Surya Roshni Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE335A01020",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "SURYODAY",
    "name": "Suryoday Small Finance Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE428Q01011",
    "listing_date": "2021-03-26"
  },
  {
    "symbol": "SUTLEJTEX",
    "name": "Sutlej Textiles and Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE645H01027",
    "listing_date": "2006-12-14"
  },
  {
    "symbol": "SUVEN",
    "name": "Suven Life Sciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE495B01038",
    "listing_date": "2003-10-23"
  },
  {
    "symbol": "SUVIDHAA",
    "name": "Suvidhaa Infoserve Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE018401013",
    "listing_date": "2021-03-31"
  },
  {
    "symbol": "SUYOG",
    "name": "Suyog Telematics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE442P01014",
    "listing_date": "2024-08-20"
  },
  {
    "symbol": "SUZLON",
    "name": "Suzlon Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE040H01021",
    "listing_date": "2005-10-19"
  },
  {
    "symbol": "SVLL",
    "name": "Shree Vasu Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00CE01017",
    "listing_date": "2023-04-21"
  },
  {
    "symbol": "SVPGLOB",
    "name": "SVP GLOBAL TEXTILES LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE308E01029",
    "listing_date": "2021-07-14"
  },
  {
    "symbol": "SWANCORP",
    "name": "SWAN CORP LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE665A01038",
    "listing_date": "2012-05-29"
  },
  {
    "symbol": "SWANDEF",
    "name": "Swan Defence and Heavy Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE542F01020",
    "listing_date": "2025-01-20"
  },
  {
    "symbol": "SWARAJENG",
    "name": "Swaraj Engines Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE277A01016",
    "listing_date": "1995-12-06"
  },
  {
    "symbol": "SWELECTES",
    "name": "Swelect Energy Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE409B01013",
    "listing_date": "2006-05-09"
  },
  {
    "symbol": "SWIGGY",
    "name": "Swiggy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00H001014",
    "listing_date": "2024-11-13"
  },
  {
    "symbol": "SWSOLAR",
    "name": "Sterling and Wilson Renewable Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00M201021",
    "listing_date": "2019-08-20"
  },
  {
    "symbol": "SYMPHONY",
    "name": "Symphony Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE225D01027",
    "listing_date": "2011-06-15"
  },
  {
    "symbol": "SYNCOMF",
    "name": "Syncom Formulations (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE312C01025",
    "listing_date": "2022-11-18"
  },
  {
    "symbol": "SYNGENE",
    "name": "Syngene International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE398R01022",
    "listing_date": "2015-08-11"
  },
  {
    "symbol": "SYRMA",
    "name": "Syrma SGS Technology Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0DYJ01015",
    "listing_date": "2022-08-26"
  },
  {
    "symbol": "SYSTMTXC",
    "name": "Systematix Corporate Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE356B01024",
    "listing_date": "2025-10-06"
  },
  {
    "symbol": "TAALTECH",
    "name": "Taal Tech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE524T01029",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "TAINWALCHM",
    "name": "Tainwala Chemical and Plastic (I) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE123C01018",
    "listing_date": "1995-07-27"
  },
  {
    "symbol": "KRISHNAGVK",
    "name": "Krishna GVK Luxury Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE586B01026",
    "listing_date": "2000-12-20"
  },
  {
    "symbol": "TAKE",
    "name": "Take Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE142I01023",
    "listing_date": "2007-08-27"
  },
  {
    "symbol": "TALBROAUTO",
    "name": "Talbros Automotive Components Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE187D01029",
    "listing_date": "2006-09-29"
  },
  {
    "symbol": "TAMBOLIIN",
    "name": "Tamboli Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE864J01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "TANLA",
    "name": "Tanla Platforms Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE483C01032",
    "listing_date": "2007-01-05"
  },
  {
    "symbol": "TARACHAND",
    "name": "Tara Chand InfraLogistic Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE555Z01020",
    "listing_date": "2024-04-16"
  },
  {
    "symbol": "TARAPUR",
    "name": "Tarapur Transformers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE747K01017",
    "listing_date": "2010-05-18"
  },
  {
    "symbol": "TARC",
    "name": "TARC Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0EK901012",
    "listing_date": "2020-12-18"
  },
  {
    "symbol": "TARIL",
    "name": "Transformers And Rectifiers (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE763I01026",
    "listing_date": "2007-12-28"
  },
  {
    "symbol": "TARMAT",
    "name": "Tarmat Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE924H01018",
    "listing_date": "2007-07-09"
  },
  {
    "symbol": "TARSONS",
    "name": "Tarsons Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE144Z01023",
    "listing_date": "2021-11-26"
  },
  {
    "symbol": "TASTYBITE",
    "name": "Tasty Bite Eatables Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE488B01017",
    "listing_date": "2017-03-23"
  },
  {
    "symbol": "TATACAP",
    "name": "Tata Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE976I01016",
    "listing_date": "2025-10-13"
  },
  {
    "symbol": "TATACHEM",
    "name": "Tata Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE092A01019",
    "listing_date": "1999-04-01"
  },
  {
    "symbol": "TATACOMM",
    "name": "Tata Communications Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE151A01013",
    "listing_date": "1995-04-12"
  },
  {
    "symbol": "TATACONSUM",
    "name": "TATA CONSUMER PRODUCTS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE192A01025",
    "listing_date": "1998-11-18"
  },
  {
    "symbol": "TATAELXSI",
    "name": "Tata Elxsi Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE670A01012",
    "listing_date": "2003-09-17"
  },
  {
    "symbol": "TATAINVEST",
    "name": "Tata Investment Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE672A01026",
    "listing_date": "1998-06-24"
  },
  
  {
    "symbol": "TATAPOWER",
    "name": "Tata Power Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE245A01021",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "TATASTEEL",
    "name": "Tata Steel Limited",
    "sector": "Materials",
    "industry": "Steel",
    "isin": "INE081A01020",
    "listing_date": "1991-08-13"
  },
  {
    "symbol": "TATATECH",
    "name": "Tata Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE142M01025",
    "listing_date": "2023-11-30"
  },
  {
    "symbol": "TATVA",
    "name": "Tatva Chintan Pharma Chem Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0GK401011",
    "listing_date": "2021-07-29"
  },
  {
    "symbol": "TBOTEK",
    "name": "TBO Tek Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE673O01025",
    "listing_date": "2024-05-15"
  },
  {
    "symbol": "TBZ",
    "name": "Tribhovandas Bhimji Zaveri Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE760L01018",
    "listing_date": "2012-05-09"
  },
  {
    "symbol": "TCC",
    "name": "TCC Concept Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE887D01024",
    "listing_date": "2026-02-25"
  },
  {
    "symbol": "TCI",
    "name": "Transport Corporation of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE688A01022",
    "listing_date": "2002-01-21"
  },
  {
    "symbol": "TCIEXP",
    "name": "TCI Express Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE586V01016",
    "listing_date": "2016-12-15"
  },
  {
    "symbol": "TCIFINANCE",
    "name": "TCI Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE911B01018",
    "listing_date": "1997-05-21"
  },
  {
    "symbol": "TCPLPACK",
    "name": "TCPL Packaging Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE822C01015",
    "listing_date": "2017-10-17"
  },
  {
    "symbol": "TCS",
    "name": "Tata Consultancy Services Limited",
    "sector": "Information Technology",
    "industry": "IT Services",
    "isin": "INE467B01029",
    "listing_date": "1991-08-13"
  },
  {
    "symbol": "TDPOWERSYS",
    "name": "TD Power Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE419M01035",
    "listing_date": "2011-09-08"
  },
  {
    "symbol": "TEAMGTY",
    "name": "Team India Guaranty Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE289C01025",
    "listing_date": "2002-06-11"
  },
  {
    "symbol": "TEAMLEASE",
    "name": "Teamlease Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE985S01024",
    "listing_date": "2016-02-12"
  },
  {
    "symbol": "TECHM",
    "name": "Tech Mahindra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE669C01036",
    "listing_date": "2006-08-28"
  },
  {
    "symbol": "TECHNOE",
    "name": "Techno Electric & Engineering Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE285K01026",
    "listing_date": "2018-12-04"
  },
  {
    "symbol": "TECHNVISN",
    "name": "TechNVision Ventures Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE314H01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "TECILCHEM",
    "name": "TECIL Chemicals and Hydro Power Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE014B01011",
    "listing_date": "1995-12-06"
  },
  {
    "symbol": "TEGA",
    "name": "Tega Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE011K01018",
    "listing_date": "2021-12-13"
  },
  {
    "symbol": "TEJASNET",
    "name": "Tejas Networks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE010J01012",
    "listing_date": "2017-06-27"
  },
  {
    "symbol": "TEMBO",
    "name": "Tembo Global Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE869Y01028",
    "listing_date": "2021-04-23"
  },
  {
    "symbol": "TENNIND",
    "name": "Tenneco Clean Air India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE19RI01016",
    "listing_date": "2025-11-19"
  },
  {
    "symbol": "TERASOFT",
    "name": "Tera Software Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE482B01010",
    "listing_date": "2016-12-29"
  },
  {
    "symbol": "TEXINFRA",
    "name": "Texmaco Infrastructure & Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE435C01024",
    "listing_date": "2004-09-09"
  },
  {
    "symbol": "TEXMOPIPES",
    "name": "Texmo Pipes and Products Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE141K01013",
    "listing_date": "2010-03-10"
  },
  {
    "symbol": "TEXRAIL",
    "name": "Texmaco Rail & Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE621L01012",
    "listing_date": "2011-03-03"
  },
  {
    "symbol": "TFCILTD",
    "name": "Tourism Finance Corporation of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE305A01023",
    "listing_date": "2000-07-26"
  },
  {
    "symbol": "TFL",
    "name": "Transwarranty Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE804H01012",
    "listing_date": "2007-02-26"
  },
  {
    "symbol": "TGBHOTELS",
    "name": "TGB Banquets And Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE797H01018",
    "listing_date": "2007-05-17"
  },
  {
    "symbol": "THACKER",
    "name": "Thacker & Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE077P01034",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "THAKDEV",
    "name": "Thakkers Developers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE403F01017",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "THANGAMAYL",
    "name": "Thangamayil Jewellery Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE085J01014",
    "listing_date": "2010-02-19"
  },
  {
    "symbol": "THEINVEST",
    "name": "The Investment Trust Of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE924D01017",
    "listing_date": "2017-08-02"
  },
  {
    "symbol": "THEJO",
    "name": "Thejo Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE121N01019",
    "listing_date": "2023-10-10"
  },
  {
    "symbol": "THELEELA",
    "name": "Leela Palaces Hotels & Resorts Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0AQ201015",
    "listing_date": "2025-06-02"
  },
  {
    "symbol": "THEMISMED",
    "name": "Themis Medicare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE083B01024",
    "listing_date": "2007-04-02"
  },
  {
    "symbol": "THERMAX",
    "name": "Thermax Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE152A01029",
    "listing_date": "1995-08-30"
  },
  {
    "symbol": "THOMASCOOK",
    "name": "Thomas Cook  (India)  Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE332A01027",
    "listing_date": "2000-06-07"
  },
  {
    "symbol": "THOMASCOTT",
    "name": "Thomas Scott (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE480M01011",
    "listing_date": "2012-01-30"
  },
  {
    "symbol": "THYROCARE",
    "name": "Thyrocare Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE594H01019",
    "listing_date": "2016-05-09"
  },
  {
    "symbol": "TI",
    "name": "Tilaknagar Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE133E01013",
    "listing_date": "2010-07-16"
  },
  {
    "symbol": "TICL",
    "name": "Twamev Construction and Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE388G01026",
    "listing_date": "2023-10-16"
  },
  {
    "symbol": "TIGERLOGS",
    "name": "Tiger Logistics (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE906O01029",
    "listing_date": "2025-09-18"
  },
  {
    "symbol": "TIIL",
    "name": "Technocraft Industries (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE545H01011",
    "listing_date": "2007-02-12"
  },
  {
    "symbol": "TIINDIA",
    "name": "Tube Investments of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE974X01010",
    "listing_date": "2017-11-02"
  },
  {
    "symbol": "TIJARIA",
    "name": "Tijaria Polypipes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE440L01017",
    "listing_date": "2011-10-14"
  },
  {
    "symbol": "TIL",
    "name": "TIL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE806C01018",
    "listing_date": "1995-09-27"
  },
  {
    "symbol": "TIMETECHNO",
    "name": "Time Technoplast Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE508G01029",
    "listing_date": "2007-06-13"
  },
  {
    "symbol": "TIMEX",
    "name": "Timex Group India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE064A01026",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "TIMKEN",
    "name": "Timken India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE325A01013",
    "listing_date": "2007-02-06"
  },
  {
    "symbol": "TINNARUBR",
    "name": "Tinna Rubber and Infrastructure Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE015C01016",
    "listing_date": "2025-04-17"
  },
  {
    "symbol": "TIPSFILMS",
    "name": "Tips Films Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0LQS01015",
    "listing_date": "2022-10-06"
  },
  {
    "symbol": "TIPSMUSIC",
    "name": "Tips Music Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE716B01029",
    "listing_date": "2000-11-10"
  },
  {
    "symbol": "TIRUMALCHM",
    "name": "Thirumalai Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE338A01024",
    "listing_date": "2003-05-14"
  },
  {
    "symbol": "TIRUPATIFL",
    "name": "Tirupati Forge Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE319Y01024",
    "listing_date": "2020-08-04"
  },
  {
    "symbol": "TITAGARH",
    "name": "TITAGARH RAIL SYSTEMS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE615H01020",
    "listing_date": "2008-04-21"
  },
  {
    "symbol": "TITAN",
    "name": "Titan Company Limited",
    "sector": "Consumer Discretionary",
    "industry": "Consumer Goods",
    "isin": "INE280A01028",
    "listing_date": "2003-11-04"
  },
  {
    "symbol": "TMB",
    "name": "Tamilnad Mercantile Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE668A01016",
    "listing_date": "2022-09-15"
  },
  {
    "symbol": "TMCV",
    "name": "Tata Motors Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE1TAE01010",
    "listing_date": "2025-11-12"
  },
  {
    "symbol": "TMPV",
    "name": "Tata Motors Passenger Vehicles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE155A01022",
    "listing_date": "1998-07-22"
  },
  {
    "symbol": "TNPETRO",
    "name": "Tamilnadu PetroProducts Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE148A01019",
    "listing_date": "1999-10-27"
  },
  {
    "symbol": "TNPL",
    "name": "Tamil Nadu Newsprint & Papers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE107A01015",
    "listing_date": "1996-02-14"
  },
  {
    "symbol": "TNTELE",
    "name": "Tamilnadu Telecommunication Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE141D01018",
    "listing_date": "2003-02-04"
  },
  {
    "symbol": "TOKYOPLAST",
    "name": "Tokyo Plast International Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE932C01012",
    "listing_date": "1995-10-11"
  },
  {
    "symbol": "TOLINS",
    "name": "Tolins Tyres Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0RWQ01014",
    "listing_date": "2024-09-16"
  },
  {
    "symbol": "TORNTPHARM",
    "name": "Torrent Pharmaceuticals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE685A01028",
    "listing_date": "2002-11-25"
  },
  {
    "symbol": "TORNTPOWER",
    "name": "Torrent Power Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE813H01021",
    "listing_date": "2006-11-28"
  },
  {
    "symbol": "TOTAL",
    "name": "Total Transport Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE336X01012",
    "listing_date": "2020-08-28"
  },
  {
    "symbol": "TOUCHWOOD",
    "name": "Touchwood Entertainment Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE486Y01013",
    "listing_date": "2020-01-21"
  },
  {
    "symbol": "TPHQ",
    "name": "Teamo Productions HQ Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE065J01024",
    "listing_date": "2009-01-30"
  },
  {
    "symbol": "TPLPLASTEH",
    "name": "TPL Plastech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE413G01022",
    "listing_date": "2015-05-20"
  },
  {
    "symbol": "TRACXN",
    "name": "Tracxn Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0HMF01019",
    "listing_date": "2022-10-20"
  },
  {
    "symbol": "TRANSPEK",
    "name": "Transpek Industry Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE687A01016",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "TRANSRAILL",
    "name": "Transrail Lighting Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE454P01035",
    "listing_date": "2024-12-27"
  },
  {
    "symbol": "TRANSWORLD",
    "name": "TRANSWORLD SHIPPING LINES LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE757B01015",
    "listing_date": "1995-03-01"
  },
  {
    "symbol": "TRAVELFOOD",
    "name": "Travel Food Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE103V01028",
    "listing_date": "2025-07-14"
  },
  {
    "symbol": "TREEHOUSE",
    "name": "Tree House Education & Accessories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE040M01013",
    "listing_date": "2011-08-26"
  },
  {
    "symbol": "TREJHARA",
    "name": "TREJHARA SOLUTIONS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00CA01015",
    "listing_date": "2018-12-28"
  },
  {
    "symbol": "TREL",
    "name": "Transindia Real Estate Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0O3901029",
    "listing_date": "2023-08-10"
  },
  {
    "symbol": "TRENT",
    "name": "Trent Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE849A01020",
    "listing_date": "2004-06-07"
  },
  {
    "symbol": "TRF",
    "name": "TRF Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE391D01019",
    "listing_date": "2010-03-26"
  },
  {
    "symbol": "TRIDENT",
    "name": "Trident Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE064C01022",
    "listing_date": "2001-02-21"
  },
  {
    "symbol": "TRIGYN",
    "name": "Trigyn Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE948A01012",
    "listing_date": "1998-04-09"
  },
  {
    "symbol": "TRITURBINE",
    "name": "Triveni Turbine Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE152M01016",
    "listing_date": "2011-10-28"
  },
  {
    "symbol": "TRIVENI",
    "name": "Triveni Engineering & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE256C01024",
    "listing_date": "2005-12-13"
  },
  {
    "symbol": "TRU",
    "name": "TruCap Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE615R01029",
    "listing_date": "2023-06-20"
  },
  {
    "symbol": "TRUALT",
    "name": "TruAlt Bioenergy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0MWH01014",
    "listing_date": "2025-10-03"
  },
  {
    "symbol": "TSFINV",
    "name": "TSF INVESTMENTS LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE202Z01029",
    "listing_date": "2018-03-26"
  },
  {
    "symbol": "TTKHLTCARE",
    "name": "TTK Healthcare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE910C01018",
    "listing_date": "2015-12-02"
  },
  {
    "symbol": "TTKPRESTIG",
    "name": "TTK Prestige Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE690A01028",
    "listing_date": "1999-12-22"
  },
  {
    "symbol": "TTL",
    "name": "T T Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE592B01024",
    "listing_date": "2007-02-22"
  },
  {
    "symbol": "TTML",
    "name": "Tata Teleservices (Maharashtra) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE517B01013",
    "listing_date": "2000-10-20"
  },
  {
    "symbol": "TVSELECT",
    "name": "TVS Electronics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE236G01019",
    "listing_date": "2003-12-26"
  },
  {
    "symbol": "TVSHLTD",
    "name": "TVS Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE105A01035",
    "listing_date": "2012-10-23"
  },
  {
    "symbol": "TVSMOTOR",
    "name": "TVS Motor Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE494B01023",
    "listing_date": "2000-08-02"
  },
  {
    "symbol": "TVSSCS",
    "name": "TVS Supply Chain Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE395N01027",
    "listing_date": "2023-08-23"
  },
  {
    "symbol": "TVSSRICHAK",
    "name": "TVS Srichakra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE421C01016",
    "listing_date": "2007-02-13"
  },
  {
    "symbol": "TVTODAY",
    "name": "TV Today Network Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE038F01029",
    "listing_date": "2004-01-16"
  },
  {
    "symbol": "TVVISION",
    "name": "TV Vision Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE871L01013",
    "listing_date": "2016-09-15"
  },
  {
    "symbol": "UBL",
    "name": "United Breweries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE686F01025",
    "listing_date": "2008-07-28"
  },
  {
    "symbol": "UCAL",
    "name": "UCAL LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE139B01016",
    "listing_date": "1995-09-13"
  },
  {
    "symbol": "UCOBANK",
    "name": "UCO Bank",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE691A01018",
    "listing_date": "1994-05-27"
  },
  {
    "symbol": "UDS",
    "name": "Updater Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE851I01011",
    "listing_date": "2023-10-04"
  },
  {
    "symbol": "UEL",
    "name": "Ujaas Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE899L01030",
    "listing_date": "2024-04-16"
  },
  {
    "symbol": "UFBL",
    "name": "United Foodbrands Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE382M01027",
    "listing_date": "2021-04-07"
  },
  {
    "symbol": "UFLEX",
    "name": "UFLEX Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE516A01017",
    "listing_date": "1995-08-23"
  },
  {
    "symbol": "UFO",
    "name": "UFO Moviez India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE527H01019",
    "listing_date": "2015-05-14"
  },
  {
    "symbol": "UGARSUGAR",
    "name": "The Ugar Sugar Works Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE071E01023",
    "listing_date": "2010-08-23"
  },
  {
    "symbol": "UGROCAP",
    "name": "Ugro Capital Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE583D01011",
    "listing_date": "2021-08-11"
  },
  {
    "symbol": "UJJIVANSFB",
    "name": "Ujjivan Small Finance Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE551W01018",
    "listing_date": "2019-12-12"
  },
  {
    "symbol": "ULTRACEMCO",
    "name": "UltraTech Cement Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE481G01011",
    "listing_date": "2004-08-24"
  },
  {
    "symbol": "ULTRAMAR",
    "name": "Ultramarine & Pigments Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE405A01021",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "UMAEXPORTS",
    "name": "Uma Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0GIU01018",
    "listing_date": "2022-04-07"
  },
  {
    "symbol": "UMESLTD",
    "name": "Usha Martin Education & Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE240C01028",
    "listing_date": "2010-07-12"
  },
  {
    "symbol": "MROTEK",
    "name": "UMIYA BUILDCON LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE398B01018",
    "listing_date": "2000-11-01"
  },
  {
    "symbol": "UNICHEMLAB",
    "name": "Unichem Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE351A01035",
    "listing_date": "2001-02-07"
  },
  {
    "symbol": "UNIDT",
    "name": "United Drilling Tools Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE961D01019",
    "listing_date": "2020-09-25"
  },
  {
    "symbol": "UNIECOM",
    "name": "Unicommerce Esolutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE00U401027",
    "listing_date": "2024-08-13"
  },
  {
    "symbol": "UNIENTER",
    "name": "Uniphos Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE037A01022",
    "listing_date": "2004-01-23"
  },
  {
    "symbol": "UNIINFO",
    "name": "Uniinfo Telecom Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE481Z01011",
    "listing_date": "2022-01-12"
  },
  {
    "symbol": "UNIMECH",
    "name": "Unimech Aerospace and Manufacturing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0U3I01011",
    "listing_date": "2024-12-31"
  },
  {
    "symbol": "UNIONBANK",
    "name": "Union Bank of India",
    "sector": "Financials",
    "industry": "Banks",
    "isin": "INE692A01016",
    "listing_date": "1994-05-27"
  },
  {
    "symbol": "UNIPARTS",
    "name": "Uniparts India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE244O01017",
    "listing_date": "2022-12-12"
  },
  {
    "symbol": "UNITDSPR",
    "name": "United Spirits Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE854D01024",
    "listing_date": "2001-09-27"
  },
  {
    "symbol": "UNITECH",
    "name": "Unitech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE694A01020",
    "listing_date": "1999-09-08"
  },
  {
    "symbol": "UNITEDPOLY",
    "name": "United Polyfab Gujarat Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE368U01029",
    "listing_date": "2021-12-31"
  },
  {
    "symbol": "UNITEDTEA",
    "name": "The United Nilgiri Tea Estates Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE458F01011",
    "listing_date": "2015-01-28"
  },
  {
    "symbol": "UNIVAFOODS",
    "name": "Univa Foods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE275F01019",
    "listing_date": "1996-04-03"
  },
  {
    "symbol": "UNIVASTU",
    "name": "Univastu India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE562X01013",
    "listing_date": "2020-06-22"
  },
  {
    "symbol": "UNIVCABLES",
    "name": "Universal Cables Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE279A01012",
    "listing_date": "1995-05-17"
  },
  {
    "symbol": "UNIVPHOTO",
    "name": "Universus Photo Imagings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03V001013",
    "listing_date": "2020-02-14"
  },
  {
    "symbol": "UNOMINDA",
    "name": "UNO Minda Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE405E01023",
    "listing_date": "2007-02-02"
  },
  {
    "symbol": "UPL",
    "name": "UPL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE628A01036",
    "listing_date": "2004-01-23"
  },
  {
    "symbol": "URAVIDEF",
    "name": "Uravi Defence and Technology Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE568Z01015",
    "listing_date": "2023-07-05"
  },
  {
    "symbol": "URBANCO",
    "name": "Urban Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CAZ01013",
    "listing_date": "2025-09-17"
  },
  {
    "symbol": "URJA",
    "name": "Urja Global Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE550C01020",
    "listing_date": "2017-03-28"
  },
  {
    "symbol": "USHAMART",
    "name": "Usha Martin Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE228A01035",
    "listing_date": "2000-10-11"
  },
  {
    "symbol": "USK",
    "name": "Udayshivakumar Infra Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0N0Y01013",
    "listing_date": "2023-04-03"
  },
  {
    "symbol": "UTIAMC",
    "name": "UTI Asset Management Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE094J01016",
    "listing_date": "2020-10-12"
  },
  {
    "symbol": "UTKARSHBNK",
    "name": "Utkarsh Small Finance Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE735W01017",
    "listing_date": "2023-07-21"
  },
  {
    "symbol": "UTLSOLAR",
    "name": "Fujiyama Power Systems Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE12UR01024",
    "listing_date": "2025-11-20"
  },
  {
    "symbol": "UTTAMSUGAR",
    "name": "Uttam Sugar Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE786F01031",
    "listing_date": "2006-04-10"
  },
  {
    "symbol": "UYFINCORP",
    "name": "U. Y. Fincorp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE152C01025",
    "listing_date": "2024-10-03"
  },
  {
    "symbol": "V2RETAIL",
    "name": "V2 Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE945H01021",
    "listing_date": "2007-07-04"
  },
  {
    "symbol": "VADILALIND",
    "name": "Vadilal Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE694D01016",
    "listing_date": "2011-06-15"
  },
  {
    "symbol": "VAIBHAVGBL",
    "name": "Vaibhav Global Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE884A01027",
    "listing_date": "2004-04-05"
  },
  {
    "symbol": "VAISHALI",
    "name": "Vaishali Pharma Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE972X01022",
    "listing_date": "2020-01-15"
  },
  {
    "symbol": "VAKRANGEE",
    "name": "Vakrangee Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE051B01021",
    "listing_date": "2006-04-03"
  },
  {
    "symbol": "VALIANTLAB",
    "name": "Valiant Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JWS01017",
    "listing_date": "2023-10-06"
  },
  {
    "symbol": "VALIANTORG",
    "name": "Valiant Organics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE565V01010",
    "listing_date": "2021-07-23"
  },
  {
    "symbol": "VARDHACRLC",
    "name": "Vardhman Acrylics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE116G01013",
    "listing_date": "2003-09-30"
  },
  {
    "symbol": "VARDMNPOLY",
    "name": "Vardhman Polytex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE835A01029",
    "listing_date": "2003-05-12"
  },
  {
    "symbol": "VARROC",
    "name": "Varroc Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE665L01035",
    "listing_date": "2018-07-06"
  },
  {
    "symbol": "VASCONEQ",
    "name": "Vascon Engineers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE893I01013",
    "listing_date": "2010-02-15"
  },
  {
    "symbol": "VASWANI",
    "name": "Vaswani Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE590L01019",
    "listing_date": "2011-09-20"
  },
  {
    "symbol": "VBL",
    "name": "Varun Beverages Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE200M01039",
    "listing_date": "2016-11-08"
  },
  {
    "symbol": "VCL",
    "name": "Vaxtex Cotfab Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE098201036",
    "listing_date": "2022-04-19"
  },
  {
    "symbol": "VEDL",
    "name": "Vedanta Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE205A01025",
    "listing_date": "1998-05-13"
  },
  {
    "symbol": "VEEDOL",
    "name": "Veedol Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE484C01030",
    "listing_date": "2007-01-16"
  },
  {
    "symbol": "VELJAN",
    "name": "Veljan Denison Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE232E01013",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "VENKEYS",
    "name": "Venky's (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE398A01010",
    "listing_date": "2003-07-28"
  },
  {
    "symbol": "VENTIVE",
    "name": "Ventive Hospitality Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE781S01027",
    "listing_date": "2024-12-30"
  },
  {
    "symbol": "VENUSPIPES",
    "name": "Venus Pipes & Tubes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JA001018",
    "listing_date": "2022-05-24"
  },
  {
    "symbol": "VENUSREM",
    "name": "Venus Remedies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE411B01019",
    "listing_date": "2006-12-20"
  },
  {
    "symbol": "VERANDA",
    "name": "Veranda Learning Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0IQ001011",
    "listing_date": "2022-04-11"
  },
  {
    "symbol": "VERTOZ",
    "name": "Vertoz Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE188Y01031",
    "listing_date": "2020-05-14"
  },
  {
    "symbol": "VESUVIUS",
    "name": "Vesuvius India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE386A01023",
    "listing_date": "2002-10-04"
  },
  {
    "symbol": "VETO",
    "name": "Veto Switchgears And Cables Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE918N01018",
    "listing_date": "2015-04-29"
  },
  {
    "symbol": "VGL",
    "name": "VARVEE GLOBAL LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE273D01035",
    "listing_date": "2006-11-21"
  },
  {
    "symbol": "VGUARD",
    "name": "V-Guard Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE951I01027",
    "listing_date": "2008-03-13"
  },
  {
    "symbol": "VHL",
    "name": "Vardhman Holdings Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE701A01023",
    "listing_date": "2005-06-30"
  },
  {
    "symbol": "VHLTD",
    "name": "Viceroy Hotels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE048C01025",
    "listing_date": "2024-04-03"
  },
  {
    "symbol": "VIDHIING",
    "name": "Vidhi Specialty Food Ingredients Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE632C01026",
    "listing_date": "2016-03-02"
  },
  {
    "symbol": "VIDYAWIRES",
    "name": "Vidya Wires Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE14UN01029",
    "listing_date": "2025-12-10"
  },
  {
    "symbol": "VIJAYA",
    "name": "Vijaya Diagnostic Centre Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE043W01024",
    "listing_date": "2021-09-14"
  },
  {
    "symbol": "VIJIFIN",
    "name": "Viji Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE159N01027",
    "listing_date": "2016-07-11"
  },
  {
    "symbol": "VIKASECO",
    "name": "Vikas EcoTech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE806A01020",
    "listing_date": "2011-12-12"
  },
  {
    "symbol": "VIKASLIFE",
    "name": "Vikas Lifecare Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE161L01027",
    "listing_date": "2019-05-08"
  },
  {
    "symbol": "VIKRAMSOLR",
    "name": "Vikram Solar Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE078V01014",
    "listing_date": "2025-08-26"
  },
  {
    "symbol": "VIKRAN",
    "name": "Vikran Engineering Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01R501028",
    "listing_date": "2025-09-03"
  },
  {
    "symbol": "VIMTALABS",
    "name": "Vimta Labs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE579C01029",
    "listing_date": "2005-12-15"
  },
  {
    "symbol": "VINATIORGA",
    "name": "Vinati Organics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE410B01037",
    "listing_date": "2009-07-28"
  },
  {
    "symbol": "VINCOFE",
    "name": "Vintage Coffee And Beverages Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE498Q01014",
    "listing_date": "2024-10-18"
  },
  {
    "symbol": "VINDHYATEL",
    "name": "Vindhya Telelinks Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE707A01012",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "VINEETLAB",
    "name": "Vineet Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE505Y01010",
    "listing_date": "2021-06-15"
  },
  {
    "symbol": "VINNY",
    "name": "Vinny Overseas Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01KI01027",
    "listing_date": "2022-11-28"
  },
  {
    "symbol": "VINYLINDIA",
    "name": "Vinyl Chemicals (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE250B01029",
    "listing_date": "2008-07-21"
  },
  {
    "symbol": "VIPCLOTHNG",
    "name": "VIP Clothing Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE450G01024",
    "listing_date": "2007-08-06"
  },
  {
    "symbol": "VIPIND",
    "name": "VIP Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE054A01027",
    "listing_date": "2005-03-02"
  },
  {
    "symbol": "VIPULLTD",
    "name": "Vipul Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE946H01037",
    "listing_date": "2015-04-23"
  },
  {
    "symbol": "VIRINCHI",
    "name": "Virinchi Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE539B01017",
    "listing_date": "2023-05-03"
  },
  {
    "symbol": "VISAKAIND",
    "name": "Visaka Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE392A01021",
    "listing_date": "1996-08-28"
  },
  {
    "symbol": "VISACHROME",
    "name": "VISA Chrome Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE286H01012",
    "listing_date": "2006-03-17"
  },
  {
    "symbol": "VISHNU",
    "name": "Vishnu Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE270I01022",
    "listing_date": "2015-03-05"
  },
  {
    "symbol": "VISHWARAJ",
    "name": "Vishwaraj Sugar Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE430N01022",
    "listing_date": "2019-10-15"
  },
  {
    "symbol": "VITAL",
    "name": "Vital Chemtech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0L4K01016",
    "listing_date": "2026-03-11"
  },
  {
    "symbol": "VIVIDHA",
    "name": "Visagar Polytex Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE370E01029",
    "listing_date": "2013-05-21"
  },
  {
    "symbol": "VIVIMEDLAB",
    "name": "Vivimed Labs Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE526G01021",
    "listing_date": "2005-08-17"
  },
  {
    "symbol": "VIYASH",
    "name": "Viyash Scientific Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE807F01027",
    "listing_date": "2016-03-10"
  },
  {
    "symbol": "VLEGOV",
    "name": "VL E-Governance & IT Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE03HW01020",
    "listing_date": "2023-08-14"
  },
  {
    "symbol": "VLSFINANCE",
    "name": "VLS Finance Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE709A01018",
    "listing_date": "1995-05-25"
  },
  {
    "symbol": "VMART",
    "name": "V-Mart Retail Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE665J01013",
    "listing_date": "2013-02-20"
  },
  {
    "symbol": "VMM",
    "name": "Vishal Mega Mart Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01EA01019",
    "listing_date": "2024-12-18"
  },
  {
    "symbol": "VMSTMT",
    "name": "VMS TMT Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0SJA01013",
    "listing_date": "2025-09-24"
  },
  
  {
    "symbol": "VOLTAMP",
    "name": "Voltamp Transformers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE540H01012",
    "listing_date": "2006-09-20"
  },
  {
    "symbol": "VOLTAS",
    "name": "Voltas Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE226A01021",
    "listing_date": "1995-04-12"
  },
  {
    "symbol": "VPRPL",
    "name": "Vishnu Prakash R Punglia Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0AE001013",
    "listing_date": "2023-09-05"
  },
  {
    "symbol": "VRAJ",
    "name": "Vraj Iron and Steel Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0S2V01010",
    "listing_date": "2024-07-03"
  },
  {
    "symbol": "VRLLOG",
    "name": "VRL Logistics Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE366I01010",
    "listing_date": "2015-04-30"
  },
  {
    "symbol": "VSSL",
    "name": "Vardhman Special Steels Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE050M01012",
    "listing_date": "2012-05-17"
  },
  {
    "symbol": "VSTIND",
    "name": "VST Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE710A01016",
    "listing_date": "2003-09-05"
  },
  {
    "symbol": "VSTL",
    "name": "Vibhor Steel Tubes Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0QTF01015",
    "listing_date": "2024-02-20"
  },
  {
    "symbol": "VSTTILLERS",
    "name": "V.S.T Tillers Tractors Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE764D01017",
    "listing_date": "2011-06-20"
  },
  {
    "symbol": "VTL",
    "name": "Vardhman Textiles Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE825A01020",
    "listing_date": "2003-01-14"
  },
  {
    "symbol": "WAAREEENER",
    "name": "Waaree Energies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE377N01017",
    "listing_date": "2024-10-28"
  },
  {
    "symbol": "WAAREEINDO",
    "name": "Indosolar Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE866K01023",
    "listing_date": "2010-09-29"
  },
  {
    "symbol": "WAAREERTL",
    "name": "Waaree Renewable Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE299N01021",
    "listing_date": "2025-04-09"
  },
  {
    "symbol": "WABAG",
    "name": "VA Tech Wabag Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE956G01038",
    "listing_date": "2010-10-13"
  },
  {
    "symbol": "WAKEFIT",
    "name": "Wakefit Innovations Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0E7301029",
    "listing_date": "2025-12-15"
  },
  {
    "symbol": "WALCHANNAG",
    "name": "Walchandnagar Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE711A01022",
    "listing_date": "1996-09-18"
  },
  {
    "symbol": "WANBURY",
    "name": "Wanbury Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE107F01022",
    "listing_date": "2007-01-29"
  },
  {
    "symbol": "WCIL",
    "name": "Western Carriers (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0CJF01024",
    "listing_date": "2024-09-24"
  },
  {
    "symbol": "WEALTH",
    "name": "Wealth First Portfolio Managers Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE658T01017",
    "listing_date": "2021-01-20"
  },
  {
    "symbol": "WEBELSOLAR",
    "name": "Websol Energy System Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE855C01023",
    "listing_date": "2007-05-15"
  },
  {
    "symbol": "WEIZMANIND",
    "name": "Weizmann Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE080A01014",
    "listing_date": "1995-05-10"
  },
  {
    "symbol": "WEL",
    "name": "Wonder Electricals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE02WG01024",
    "listing_date": "2022-01-17"
  },
  {
    "symbol": "WELCORP",
    "name": "Welspun Corp Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE191B01025",
    "listing_date": "2005-05-24"
  },
  {
    "symbol": "WELENT",
    "name": "Welspun Enterprises Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE625G01013",
    "listing_date": "2004-11-04"
  },
  {
    "symbol": "WELINV",
    "name": "Welspun Investments and Commercials Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE389K01018",
    "listing_date": "2010-09-20"
  },
  {
    "symbol": "WELSPLSOL",
    "name": "Welspun Specialty Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE731F01037",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "WELSPUNLIV",
    "name": "Welspun Living Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE192B01031",
    "listing_date": "2003-12-04"
  },
  {
    "symbol": "WENDT",
    "name": "Wendt (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE274C01019",
    "listing_date": "2006-08-07"
  },
  {
    "symbol": "WESTLIFE",
    "name": "WESTLIFE FOODWORLD LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE274F01020",
    "listing_date": "2023-06-05"
  },
  {
    "symbol": "WEWIN",
    "name": "WE WIN LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE082W01014",
    "listing_date": "2022-06-15"
  },
  {
    "symbol": "WEWORK",
    "name": "WeWork India Management Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE085001019",
    "listing_date": "2025-10-10"
  },
  {
    "symbol": "WHEELS",
    "name": "Wheels India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE715A01015",
    "listing_date": "2000-04-07"
  },
  {
    "symbol": "WHIRLPOOL",
    "name": "Whirlpool of India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE716A01013",
    "listing_date": "2010-04-06"
  },
  {
    "symbol": "WILLAMAGOR",
    "name": "Williamson Magor & Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE210A01017",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "WIMPLAST",
    "name": "Wim Plast Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE015B01018",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "WINDLAS",
    "name": "Windlas Biotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0H5O01029",
    "listing_date": "2021-08-16"
  },
  {
    "symbol": "WINDMACHIN",
    "name": "Windsor Machines Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE052A01021",
    "listing_date": "2011-08-17"
  },
  {
    "symbol": "WIPL",
    "name": "The Western India Plywoods Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE215F01023",
    "listing_date": "2017-04-17"
  },
  {
    "symbol": "WIPRO",
    "name": "Wipro Limited",
    "sector": "Information Technology",
    "industry": "IT Services",
    "isin": "INE075A01022",
    "listing_date": "1994-09-14"
  },
  {
    "symbol": "WOCKPHARMA",
    "name": "Wockhardt Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE049B01025",
    "listing_date": "2000-02-23"
  },
  {
    "symbol": "WONDERLA",
    "name": "Wonderla Holidays Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE066O01014",
    "listing_date": "2014-05-09"
  },
  {
    "symbol": "WORTHPERI",
    "name": "Worth Peripherals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE196Y01018",
    "listing_date": "2020-08-04"
  },
  {
    "symbol": "WPIL",
    "name": "WPIL Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE765D01022",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "WSI",
    "name": "W S Industries (I) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE100D01014",
    "listing_date": "2007-08-01"
  },
  {
    "symbol": "WSTCSTPAPR",
    "name": "West Coast Paper Mills Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE976A01021",
    "listing_date": "2001-01-17"
  },
  {
    "symbol": "XCHANGING",
    "name": "Xchanging Solutions Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE692G01013",
    "listing_date": "2005-03-09"
  },
  {
    "symbol": "XELPMOC",
    "name": "Xelpmoc Design And Tech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE01P501012",
    "listing_date": "2019-02-04"
  },
  {
    "symbol": "XPROINDIA",
    "name": "Xpro India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE445C01015",
    "listing_date": "2004-04-27"
  },
  {
    "symbol": "XTGLOBAL",
    "name": "Xtglobal Infotech Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE547B01028",
    "listing_date": "2024-09-16"
  },
  {
    "symbol": "YASHO",
    "name": "Yasho Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE616Z01012",
    "listing_date": "2023-08-21"
  },
  {
    "symbol": "YATHARTH",
    "name": "Yatharth Hospital & Trauma Care Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JO301016",
    "listing_date": "2023-08-07"
  },
  {
    "symbol": "YATRA",
    "name": "Yatra Online Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE0JR601024",
    "listing_date": "2023-09-28"
  },
  {
    "symbol": "YESBANK",
    "name": "Yes Bank Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE528G01035",
    "listing_date": "2005-07-12"
  },
  {
    "symbol": "YUKEN",
    "name": "Yuken India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE384C01016",
    "listing_date": "2021-09-02"
  },
  {
    "symbol": "ZAGGLE",
    "name": "Zaggle Prepaid Ocean Services Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE07K301024",
    "listing_date": "2023-09-22"
  },
  {
    "symbol": "ZEEL",
    "name": "Zee Entertainment Enterprises Limited",
    "sector": "Media & Entertainment",
    "industry": "Media & Broadcasting",
    "isin": "INE256A01028",
    "listing_date": "1999-01-21"
  },
  {
    "symbol": "ZEELEARN",
    "name": "Zee Learn Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE565L01011",
    "listing_date": "2010-12-20"
  },
  {
    "symbol": "ZEEMEDIA",
    "name": "Zee Media Corporation Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE966H01019",
    "listing_date": "2007-01-10"
  },
  {
    "symbol": "ZENITHEXPO",
    "name": "Zenith Exports Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE058B01018",
    "listing_date": "1996-07-10"
  },
  {
    "symbol": "ZENITHSTL",
    "name": "Zenith Steel Pipes & Industries Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE318D01020",
    "listing_date": "2007-04-30"
  },
  {
    "symbol": "ZENSARTECH",
    "name": "Zensar Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE520A01027",
    "listing_date": "2003-07-09"
  },
  {
    "symbol": "ZENTEC",
    "name": "Zen Technologies Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE251B01027",
    "listing_date": "2015-03-30"
  },
  {
    "symbol": "ZFCVINDIA",
    "name": "ZF Commercial Vehicle Control Systems India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE342J01019",
    "listing_date": "2008-10-01"
  },
  {
    "symbol": "ZFSTEERING",
    "name": "ZF Steering Gear (India) Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE116C01012",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ZIMLAB",
    "name": "Zim Laboratories Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE518E01015",
    "listing_date": "2022-11-25"
  },
  {
    "symbol": "ZODIAC",
    "name": "Zodiac Energy Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE761Y01019",
    "listing_date": "2021-12-14"
  },
  {
    "symbol": "ZODIACLOTH",
    "name": "Zodiac Clothing Company Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE206B01013",
    "listing_date": "1995-09-27"
  },
  {
    "symbol": "ZOTA",
    "name": "Zota Health Care LImited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE358U01012",
    "listing_date": "2019-08-19"
  },
  {
    "symbol": "ZSARACOM",
    "name": "Saraswati Commercial India Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE967G01019",
    "listing_date": "2026-04-20"
  },
  {
    "symbol": "ZUARI",
    "name": "Zuari Agro Chemicals Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE840M01016",
    "listing_date": "2012-11-27"
  },
  {
    "symbol": "ZUARIIND",
    "name": "ZUARI INDUSTRIES LIMITED",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE217A01012",
    "listing_date": "1995-04-12"
  },
  {
    "symbol": "ZYDUSLIFE",
    "name": "Zydus Lifesciences Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE010B01027",
    "listing_date": "2000-04-18"
  },
  {
    "symbol": "ZYDUSWELL",
    "name": "Zydus Wellness Limited",
    "sector": "Unknown",
    "industry": "Unknown",
    "isin": "INE768C01028",
    "listing_date": "2009-11-13"
  },
  {
    "symbol": "AASTHA",
    "name": "Aastha Spintex Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textile - Spinning",
    "isin": "INE2FMX01012",
    "listing_date": "2026-07-06"
  },
  {
    "symbol": "ACGL",
    "name": "Automobile Corporation of Goa Limited",
    "sector": "Consumer Discretionary",
    "industry": "Auto Ancillaries - Bus Body",
    "isin": "INE451C01013",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ADDIND",
    "name": "Addi Industries Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE757C01021",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ADVIKCA",
    "name": "Advik Capital Limited",
    "sector": "Industrials",
    "industry": "Electric Equipment",
    "isin": "INE178T01024",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "AGL",
    "name": "Allcargo Global Limited",
    "sector": "Industrials",
    "industry": "Ground Freight & Logistics Services",
    "isin": "INE1YPB01014",
    "listing_date": "2026-07-03"
  },
  {
    "symbol": "ALPINETEX",
    "name": "Alpine Texworld Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles",
    "isin": "INE1JCQ01037",
    "listing_date": "2026-07-21"
  },
  {
    "symbol": "ALUFLUOR",
    "name": "Alufluoride Limited",
    "sector": "Materials",
    "industry": "Commodity Chemicals",
    "isin": "INE058F01019",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "AMAL",
    "name": "Amal Limited",
    "sector": "Materials",
    "industry": "Speciality Chemicals",
    "isin": "INE841D01013",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "AMARJOTHI",
    "name": "Amarjothi Spinning Mills Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE484D01012",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ANNAPURNA",
    "name": "Annapurna Swadisht Limited",
    "sector": "Consumer Staples",
    "industry": "Consumer Food",
    "isin": "INE0MGM01017",
    "listing_date": "2026-08-12"
  },
  {
    "symbol": "ANSALAPI",
    "name": "Ansal Properties & Infrastructure Limited",
    "sector": "Real Estate",
    "industry": "Construction - Residential & Commercial Complexes",
    "isin": "INE436A01026",
    "listing_date": "2006-01-27"
  },
  {
    "symbol": "ANSALBU",
    "name": "Ansal Buildwell Limited",
    "sector": "Real Estate",
    "industry": "Construction - Residential & Commercial Complexes",
    "isin": "INE030C01015",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ARCL",
    "name": "ARCL Organics Limited",
    "sector": "Materials",
    "industry": "Chemicals",
    "isin": "INE372M01010",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ARDEE",
    "name": "Ardee Industries Limited",
    "sector": "Materials",
    "industry": "Metals - Non Ferrous",
    "isin": "INE0XNF01022",
    "listing_date": "2026-08-12"
  },
  {
    "symbol": "ARHAM",
    "name": "Arham Technologies Limited",
    "sector": "Consumer Discretionary",
    "industry": "Electronic Goods",
    "isin": "INE0L2Y01011",
    "listing_date": "2026-10-30"
  },
  {
    "symbol": "ARYAMAN",
    "name": "Aryaman Financial Services Limited",
    "sector": "Financials",
    "industry": "Finance - Investment",
    "isin": "INE032E01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ASIANTNE",
    "name": "Asian Tea & Exports Limited",
    "sector": "Consumer Staples",
    "industry": "Tea/Coffee",
    "isin": "INE822B01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "AUSTENG",
    "name": "Austin Engineering Company  Limited",
    "sector": "Consumer Discretionary",
    "industry": "Auto Ancillaries - Bearings",
    "isin": "INE759F01012",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "AVANCE",
    "name": "Avance Technologies Limited",
    "sector": "Information Technology",
    "industry": "IT Services & Consulting",
    "isin": "INE758A01072",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "AXTEL",
    "name": "Axtel Industries Limited",
    "sector": "Industrials",
    "industry": "Engineering - Industrial Equipments",
    "isin": "INE767C01012",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "AZADIND",
    "name": "Azad India Mobility Limited",
    "sector": "Materials",
    "industry": "Iron & Steel",
    "isin": "INE566M01025",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "BAHETI",
    "name": "Baheti Recycling Industries Limited",
    "sector": "Materials",
    "industry": "Aluminium & Aluminium Products",
    "isin": "INE029Q01017",
    "listing_date": "2026-11-06"
  },
  {
    "symbol": "BENARAS",
    "name": "Benares Hotels Limited",
    "sector": "Consumer Discretionary",
    "industry": "Hotel, Resort & Restaurants",
    "isin": "INE664D01019",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "BLEL",
    "name": "Behari Lal Engineering Limited",
    "sector": "Materials",
    "industry": "Metals - Castings/Forgings",
    "isin": "INE1EEM01017",
    "listing_date": "2026-08-19"
  },
  {
    "symbol": "BLUECLOUDS",
    "name": "Blue Cloud Softech Solutions Limited",
    "sector": "Information Technology",
    "industry": "Information Technology Services",
    "isin": "INE373T01047",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "BPLPHARMA",
    "name": "Bharat Parenterals Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals & Drugs",
    "isin": "INE365Y01019",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "BRAHMINFRA",
    "name": "Brahmaputra Infrastructure Limited",
    "sector": "Industrials",
    "industry": "Construction - Infrastructure",
    "isin": "INE320I01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "BRAHMVIRAT",
    "name": "BRAHM VIRAT INDUSTRIES CORPORATION LIMITED",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE467D01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "BRIGHTBR",
    "name": "Bright Brothers Limited",
    "sector": "Materials",
    "industry": "Plastic Products - Others",
    "isin": "INE630D01010",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "CFEL",
    "name": "Confidence Futuristic Energetech Limited",
    "sector": "Industrials",
    "industry": "Trading",
    "isin": "INE700F01024",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "CGVAK",
    "name": "CG Vak Software & Exports Limited",
    "sector": "Information Technology",
    "industry": "IT Services & Consulting",
    "isin": "INE084D01010",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "CHEMCRUX",
    "name": "Chemcrux Enterprises Limited",
    "sector": "Materials",
    "industry": "Speciality Chemicals",
    "isin": "INE298W01016",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "CMLL",
    "name": "Caliber Mining and Logistics Limited",
    "sector": "Materials",
    "industry": "Coal",
    "isin": "INE11XY01018",
    "listing_date": "2026-07-24"
  },
  {
    "symbol": "CMRGREEN",
    "name": "CMR Green Technologies Limited",
    "sector": "Materials",
    "industry": "Metals - Non Ferrous",
    "isin": "INE00WV01027",
    "listing_date": "2026-06-10"
  },
  {
    "symbol": "COMPEAU",
    "name": "Competent Automobiles Company Limited",
    "sector": "Industrials",
    "industry": "Trading",
    "isin": "INE823B01015",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "CORDELIA",
    "name": "Waterways Leisure Tourism Limited",
    "sector": "Consumer Discretionary",
    "industry": "Leisure Services",
    "isin": "INE0LZF01039",
    "listing_date": "2026-07-01"
  },
  {
    "symbol": "CPL",
    "name": "Captain Polyplast Limited",
    "sector": "Materials",
    "industry": "Plastic Products - Others",
    "isin": "INE536P01021",
    "listing_date": "2026-07-23"
  },
  {
    "symbol": "CRAVATEX",
    "name": "Cravatex Limited",
    "sector": "Industrials",
    "industry": "Trading",
    "isin": "INE145E01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "CRSL",
    "name": "Cressanda Railway Solutions Limited",
    "sector": "Information Technology",
    "industry": "IT Services & Consulting",
    "isin": "INE716D01033",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "CSM",
    "name": "CSM Technologies Limited",
    "sector": "Information Technology",
    "industry": "IT Services & Consulting",
    "isin": "INE0ZK601013",
    "listing_date": "2026-07-02"
  },
  {
    "symbol": "DEEP",
    "name": "Deep Polymers Limited",
    "sector": "Materials",
    "industry": "Chemicals",
    "isin": "INE00IY01012",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "DHABRIYA",
    "name": "Dhabriya Polywood Limited",
    "sector": "Materials",
    "industry": "Plastic Products",
    "isin": "INE260R01016",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "DHARAN",
    "name": "DHARAN INFRA-EPC LIMITED",
    "sector": "Real Estate",
    "industry": "Construction - Real Estate",
    "isin": "INE278R01034",
    "listing_date": "2018-04-02"
  },
  {
    "symbol": "DHATRE",
    "name": "Dhatre Udyog Limited",
    "sector": "Materials",
    "industry": "Iron & Steel",
    "isin": "INE715T01031",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "DHOOTTRANS",
    "name": "Dhoot Transmission Limited",
    "sector": "Consumer Discretionary",
    "industry": "Auto Ancillaries - Auto, Truck & Motorcycle Parts",
    "isin": "INE01NH01023",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "DOLLEX",
    "name": "Dollex Agrotech Limited",
    "sector": "Consumer Staples",
    "industry": "Sugar",
    "isin": "INE0JHH01011",
    "listing_date": "2026-09-11"
  },
  {
    "symbol": "DSKULKARNI",
    "name": "DS Kulkarni Developers Limited",
    "sector": "Real Estate",
    "industry": "Construction & Contracting - Housing",
    "isin": "INE891A01022",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "EASTWEST",
    "name": "East West Freight Carriers Limited",
    "sector": "Financials",
    "industry": "Finance - Investment",
    "isin": "INE595R01023",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "EBIX",
    "name": "EBIX Limited",
    "sector": "Information Technology",
    "industry": "Software - Application",
    "isin": "INE432F01032",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ECORECO",
    "name": "Eco Recycling Limited",
    "sector": "Information Technology",
    "industry": "Software",
    "isin": "INE316A01038",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "EKI",
    "name": "EKI Energy Services Limited",
    "sector": "Industrials",
    "industry": "Diversified",
    "isin": "INE0CPR01018",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "EMPIND",
    "name": "Empire Industries Limited",
    "sector": "Materials",
    "industry": "Glass & Glass Products",
    "isin": "INE515H01014",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ENKEIWHEL",
    "name": "Enkei Wheels (India) Limited",
    "sector": "Consumer Discretionary",
    "industry": "Auto Ancillaries",
    "isin": "INE130L01014",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ESFL",
    "name": "Essen Speciality Films Limited",
    "sector": "Materials",
    "industry": "Plastic Products",
    "isin": "INE0ITO01014",
    "listing_date": "2026-11-13"
  },
  {
    "symbol": "FREDUN",
    "name": "Fredun Pharmaceuticals Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals & Drugs",
    "isin": "INE194R01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "GKB",
    "name": "GKB Ophthalmics Limited",
    "sector": "Healthcare",
    "industry": "Medical Equipment/Supplies/Accessories",
    "isin": "INE265D01015",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "GYFTR",
    "name": "Gyftr Limited",
    "sector": "Financials",
    "industry": "Finance - Investment",
    "isin": "INE724A01017",
    "listing_date": "2026-07-10"
  },
  {
    "symbol": "HAMPTON",
    "name": "Hampton Sky Realty Limited",
    "sector": "Real Estate",
    "industry": "Real Estate Operations",
    "isin": "INE299D01022",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "HAZOOR",
    "name": "Hazoor Multi Projects Limited",
    "sector": "Real Estate",
    "industry": "Construction - Residential & Commercial Complexes",
    "isin": "INE550F01049",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "HBPOR",
    "name": "HB Portfolio Limited",
    "sector": "Financials",
    "industry": "Finance - Investment",
    "isin": "INE638B01025",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "HEXAGON",
    "name": "Hexagon Nutrition Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals & Drugs",
    "isin": "INE0JUI01012",
    "listing_date": "2026-06-12"
  },
  {
    "symbol": "HINDADH",
    "name": "Hindustan Adhesives Limited",
    "sector": "Materials",
    "industry": "Plastics - Self Adhesive Tapes",
    "isin": "INE074C01013",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "HINDALUMI",
    "name": "Hind Aluminium Industries Limited",
    "sector": "Materials",
    "industry": "Aluminium & Aluminium Products",
    "isin": "INE227B01019",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "HRYNSHP",
    "name": "Hariyana Ship Breakers Limited",
    "sector": "Industrials",
    "industry": "Shipping",
    "isin": "INE400G01011",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "INDOKEM",
    "name": "Indokem Limited",
    "sector": "Materials",
    "industry": "Speciality Chemicals",
    "isin": "INE716F01012",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "INDOMIM",
    "name": "INDO-MIM Limited",
    "sector": "Materials",
    "industry": "Metals - Castings/Forgings",
    "isin": "INE084101034",
    "listing_date": "2026-07-30"
  },
  {
    "symbol": "IPRINGLTD",
    "name": "IP Rings Limited",
    "sector": "Consumer Discretionary",
    "industry": "Auto Ancillaries - Pistons",
    "isin": "INE558A01019",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ISTLTD",
    "name": "I S T Limited",
    "sector": "Consumer Discretionary",
    "industry": "Auto Parts",
    "isin": "INE684B01029",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ITL",
    "name": "ITL Industries Limited",
    "sector": "Industrials",
    "industry": "Engineering - Industrial Equipments",
    "isin": "INE478D01014",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "JENBURPH",
    "name": "Jenburkt Pharmaceuticals Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals & Drugs",
    "isin": "INE354A01013",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "JNPR",
    "name": "Juniper Green Energy Limited",
    "sector": "Utilities",
    "industry": "Renewables",
    "isin": "INE05C901015",
    "listing_date": "2026-08-06"
  },
  {
    "symbol": "JYOTIRES",
    "name": "Jyoti Resins & Adhesives Limited",
    "sector": "Materials",
    "industry": "Speciality Chemicals",
    "isin": "INE577D01013",
    "listing_date": "2026-10-08"
  },
  {
    "symbol": "KAMANWALA",
    "name": "Kamanwala Housing Construction Limited",
    "sector": "Real Estate",
    "industry": "Construction - Residential & Commercial Complexes",
    "isin": "INE344D01018",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "KANCOTEA",
    "name": "Kanco Tea & Industries Limited",
    "sector": "Consumer Staples",
    "industry": "Tea/Coffee",
    "isin": "INE398L01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "KDGREEN",
    "name": "KD Green Industries Limited",
    "sector": "Industrials",
    "industry": "Trading",
    "isin": "INE348N01042",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "KJMCFIN",
    "name": "KJMC Financial Services Limited",
    "sector": "Financials",
    "industry": "Finance - NBFC",
    "isin": "INE533C01018",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "KMCSHIL",
    "name": "K M C Speciality Hospitals (India) Limited",
    "sector": "Healthcare",
    "industry": "Hospital & Healthcare Services",
    "isin": "INE879K01018",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "KNACK",
    "name": "Knack Packaging Limited",
    "sector": "Materials",
    "industry": "Packaging - Sacks and Bags",
    "isin": "INE17QZ01016",
    "listing_date": "2026-07-08"
  },
  {
    "symbol": "KSE",
    "name": "KSE Limited",
    "sector": "Consumer Staples",
    "industry": "Consumer Food",
    "isin": "INE953E01022",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "KUSUMGAR",
    "name": "Kusumgar Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles",
    "isin": "INE0ISX01025",
    "listing_date": "2026-07-15"
  },
  {
    "symbol": "LADDERUP",
    "name": "Ladderup Finance Limited",
    "sector": "Financials",
    "industry": "Finance - NBFC",
    "isin": "INE519D01015",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "LAKSHMIMIL",
    "name": "Lakshmi Mills Company Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE938C01019",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "LASERPOWER",
    "name": "Laser Power & Infra Limited",
    "sector": "Industrials",
    "industry": "Transmission Towers / Equipments",
    "isin": "INE17IR01028",
    "listing_date": "2026-07-16"
  },
  {
    "symbol": "LCL",
    "name": "Lohia Corp Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textile - Machinery",
    "isin": "INE0QJW01029",
    "listing_date": "2026-07-30"
  },
  {
    "symbol": "LEAPIND",
    "name": "LEAP India Limited",
    "sector": "Industrials",
    "industry": "Logistics",
    "isin": "INE00GO01025",
    "listing_date": "2026-08-14"
  },
  {
    "symbol": "LEENEE",
    "name": "Lee & Nee Softwares Exports Limited",
    "sector": "Information Technology",
    "industry": "Software",
    "isin": "INE791B01014",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "LKPSEC",
    "name": "LKP Securities Limited",
    "sector": "Financials",
    "industry": "Finance - Stock Broking",
    "isin": "INE341H01023",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "LOTUSCHO",
    "name": "Lotus Chocolate Company Limited",
    "sector": "Consumer Staples",
    "industry": "Consumer Food",
    "isin": "INE026D01011",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MAKERSL",
    "name": "Makers Laboratories Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals & Drugs",
    "isin": "INE987A01010",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MANIPALHOS",
    "name": "Manipal Health Enterprises Limited",
    "sector": "Healthcare",
    "industry": "Hospital & Healthcare Services",
    "isin": "INE459N01021",
    "listing_date": "2026-08-05"
  },
  {
    "symbol": "MEDICAPQ",
    "name": "Medi Caps Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals & Drugs",
    "isin": "INE442D01010",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MERCURYEV",
    "name": "Mercury Ev-Tech Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automobile - Passenger Cars",
    "isin": "INE763M01028",
    "listing_date": "2026-06-02"
  },
  {
    "symbol": "MIIL",
    "name": "Meghna Infracon Infrastructure Limited",
    "sector": "Financials",
    "industry": "Finance - Stock Broking",
    "isin": "INE898Q01015",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MILKYMIST",
    "name": "Milky Mist Dairy Food Limited",
    "sector": "Consumer Staples",
    "industry": "Consumer Food",
    "isin": "INE00IT01020",
    "listing_date": "2026-08-18"
  },
  {
    "symbol": "MINALIND",
    "name": "Minal Industries Limited",
    "sector": "Consumer Discretionary",
    "industry": "Diamond  &  Jewellery",
    "isin": "INE097E01028",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MKEXIM",
    "name": "M.K. Exim (India) Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE227F01010",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MLKFOOD",
    "name": "Milkfood Limited",
    "sector": "Consumer Staples",
    "industry": "Consumer Food",
    "isin": "INE588G01021",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MOHITE",
    "name": "Mohite Industries Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE154B01023",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MOLBIO",
    "name": "Molbio Diagnostics Limited",
    "sector": "Healthcare",
    "industry": "Medical Equipment/Supplies/Accessories",
    "isin": "INE869T01028",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MSL",
    "name": "Mangalam Seeds Limited",
    "sector": "Consumer Staples",
    "industry": "Agriculture",
    "isin": "INE829S01016",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "MVELECTRO",
    "name": "MV Electrosystems Limited",
    "sector": "Industrials",
    "industry": "Electric Equipment - Switchgears",
    "isin": "INE0OWZ01020",
    "listing_date": "2026-08-06"
  },
  {
    "symbol": "MYSORPETRO",
    "name": "Mysore Petro Chemicals Limited",
    "sector": "Materials",
    "industry": "Commodity Chemicals",
    "isin": "INE741A01011",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "NICCOPAR",
    "name": "Nicco Parks & Resorts Limited",
    "sector": "Consumer Discretionary",
    "industry": "Amusement Parks/Recreation/Club",
    "isin": "INE653C01022",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "NTCIND",
    "name": "NTC Industries Limited",
    "sector": "Consumer Staples",
    "industry": "Cigarettes/Tobacco",
    "isin": "INE920C01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ODYCORP",
    "name": "Odyssey Corporation Limited",
    "sector": "Financials",
    "industry": "Finance - Investment",
    "isin": "INE839E01023",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ONEGLOBAL",
    "name": "One Global Service Provider Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE670O01013",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ONIXSOLAR",
    "name": "Onix Solar Energy Limited",
    "sector": "Materials",
    "industry": "Metals - Non Ferrous",
    "isin": "INE173M01012",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "OPTIFIN",
    "name": "Optimus Finance Limited",
    "sector": "Financials",
    "industry": "Finance - NBFC",
    "isin": "INE031G01022",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ORIRAIL",
    "name": "Oriental Rail Infrastructure Limited",
    "sector": "Industrials",
    "industry": "Railways Wagons",
    "isin": "INE457G01029",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ORTEL",
    "name": "Ortel Communications Limited",
    "sector": "Media & Entertainment",
    "industry": "TV Broadcasting & Software Production",
    "isin": "INE849L01019",
    "listing_date": "2015-03-19"
  },
  {
    "symbol": "PACIFICI",
    "name": "Pacific Industries Limited",
    "sector": "Materials",
    "industry": "Ceramics/Marble/Granite/Sanitaryware",
    "isin": "INE883C01025",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "PANORAMA",
    "name": "Panorama Studios International Limited",
    "sector": "Media & Entertainment",
    "industry": "Film Production, Distribution & Entertainment",
    "isin": "INE258R01028",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "PARIN",
    "name": "Parin Enterprises Limited",
    "sector": "Consumer Staples",
    "industry": "Household & Personal Products",
    "isin": "INE00U801010",
    "listing_date": "2026-09-25"
  },
  {
    "symbol": "PARNAXLAB",
    "name": "Parnax Lab Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals & Drugs",
    "isin": "INE383L01019",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "PERMAGN",
    "name": "Permanent Magnets Limited",
    "sector": "Industrials",
    "industry": "Electric Equipment",
    "isin": "INE418E01018",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "PHOENXINTL",
    "name": "Phoenix International Limited",
    "sector": "Consumer Discretionary",
    "industry": "Leather",
    "isin": "INE245B01011",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "POEL",
    "name": "POCL Enterprises Limited",
    "sector": "Materials",
    "industry": "Commodity Chemicals",
    "isin": "INE035S01028",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "POLYSPIN",
    "name": "Polyspin Exports Limited",
    "sector": "Materials",
    "industry": "Plastic Products",
    "isin": "INE914G01029",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "PRISMX",
    "name": "Prismx Global Ventures Limited",
    "sector": "Financials",
    "industry": "Finance - Investment",
    "isin": "INE286N01028",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "QMSMEDI",
    "name": "QMS Medical Allied Services Limited",
    "sector": "Healthcare",
    "industry": "Medical Equipment/Supplies/Accessories",
    "isin": "INE0FMW01018",
    "listing_date": "2026-06-18"
  },
  {
    "symbol": "RAMBHAJO",
    "name": "Advit Jewels Limited",
    "sector": "Consumer Discretionary",
    "industry": "Diamond  &  Jewellery",
    "isin": "INE1SJO01012",
    "listing_date": "2026-07-01"
  },
  {
    "symbol": "RIR",
    "name": "RIR Power Electronics Limited",
    "sector": "Industrials",
    "industry": "Electronics - Components",
    "isin": "INE302D01024",
    "listing_date": "2026-07-16"
  },
  {
    "symbol": "RRECL",
    "name": "RDB Real Estate Constructions Limited",
    "sector": "Real Estate",
    "industry": "Real Estate Services",
    "isin": "INE0AK901016",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "RTSPOWR",
    "name": "RTS Power Corporation Limited",
    "sector": "Industrials",
    "industry": "Electric Equipment",
    "isin": "INE005C01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SAICAPI",
    "name": "Sai Capital Limited",
    "sector": "Financials",
    "industry": "Capital Markets",
    "isin": "INE531X01018",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SAYAJIIND",
    "name": "Sayaji Industries Limited",
    "sector": "Consumer Staples",
    "industry": "Food Processing",
    "isin": "INE327G01032",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SBIFUNDS",
    "name": "SBI Funds Management Limited",
    "sector": "Financials",
    "industry": "Finance - Investment",
    "isin": "INE640G01020",
    "listing_date": "2026-07-21"
  },
  {
    "symbol": "SEKURITIND",
    "name": "Saint Gobain Sekurit India Limited",
    "sector": "Materials",
    "industry": "Glass & Glass Products",
    "isin": "INE068B01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SGLRES",
    "name": "SGL Resources Limited",
    "sector": "Consumer Discretionary",
    "industry": "Photographic Products",
    "isin": "INE967B01028",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SGRL",
    "name": "Shree Ganesh Remedies Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals & Drugs",
    "isin": "INE414Y01015",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SHILGRAVQ",
    "name": "Shilp Gravures Limited",
    "sector": "Industrials",
    "industry": "Engineering - Industrial Equipments",
    "isin": "INE960A01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SHIPROCKET",
    "name": "Shiprocket Limited",
    "sector": "Information Technology",
    "industry": "Online Services",
    "isin": "INE0FOO01011",
    "listing_date": "2026-08-19"
  },
  {
    "symbol": "SHIVAAGRO",
    "name": "Shiva Global Agro Industries Limited",
    "sector": "Materials",
    "industry": "Fertilizers",
    "isin": "INE960E01019",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SHIVACEM",
    "name": "Shiva Cement Limited",
    "sector": "Materials",
    "industry": "Cement",
    "isin": "INE555C01029",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SHRADDHA",
    "name": "Shraddha Prime Projects Limited",
    "sector": "Real Estate",
    "industry": "Real Estate - Development",
    "isin": "INE311M01018",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SHRJAGP",
    "name": "Shri Jagdamba Polymers Limited",
    "sector": "Materials",
    "industry": "Packaging Materials-Plastic Products",
    "isin": "INE564J01026",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SHUKRAMED",
    "name": "Shukra Medtech Limited",
    "sector": "Healthcare",
    "industry": "Pharmaceuticals & Drugs",
    "isin": "INE551C01044",
    "listing_date": "2026-08-14"
  },
  {
    "symbol": "SRIKPRIND",
    "name": "Sri KPR Industries Limited",
    "sector": "Materials",
    "industry": "Other Construction Materials",
    "isin": "INE009C01019",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "STLSTRINF",
    "name": "Steel Strips Infrastructures Limited",
    "sector": "Real Estate",
    "industry": "Construction - Real Estate",
    "isin": "INE205F01016",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SUMEDHA",
    "name": "Sumedha Fiscal Services Limited",
    "sector": "Financials",
    "industry": "Finance - Investment",
    "isin": "INE886B01012",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SUNRAKSHAK",
    "name": "Sunrakshakk Industries India Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE671K01027",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SUNSHIEL",
    "name": "Sunshield Chemicals Limited",
    "sector": "Materials",
    "industry": "Speciality Chemicals",
    "isin": "INE199E01014",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SUPTANERY",
    "name": "Super Tannery Limited",
    "sector": "Consumer Discretionary",
    "industry": "Leather",
    "isin": "INE460D01038",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SVGLOBAL",
    "name": "S V Global Mill Limited",
    "sector": "Real Estate",
    "industry": "Real Estate Rental, Development & Operations",
    "isin": "INE159L01013",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SWARAJ",
    "name": "Swaraj Suiting Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles",
    "isin": "INE0GMR01016",
    "listing_date": "2026-08-13"
  },
  {
    "symbol": "SWARNSAR",
    "name": "Swarnsarita Jewels India Limited",
    "sector": "Consumer Discretionary",
    "industry": "Diamond  &  Jewellery",
    "isin": "INE967A01012",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "SWISSMLTRY",
    "name": "Swiss Military Consumer Goods Limited",
    "sector": "Consumer Discretionary",
    "industry": "Computer Peripherals",
    "isin": "INE010C01025",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "TANAA",
    "name": "Taneja Aerospace & Aviation Limited",
    "sector": "Industrials",
    "industry": "Aerospace & Defence",
    "isin": "INE692C01020",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "TECHNOCRAF",
    "name": "Technocraft Ventures Limited",
    "sector": "Industrials",
    "industry": "Construction - Infrastructure",
    "isin": "INE1D0W01018",
    "listing_date": "2026-08-14"
  },
  {
    "symbol": "TGVSL",
    "name": "TGV Sraac Limited",
    "sector": "Materials",
    "industry": "Commodity Chemicals",
    "isin": "INE284B01028",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "TOYAMSL",
    "name": "Toyam Sports Limited",
    "sector": "Financials",
    "industry": "Finance - Stock Broking",
    "isin": "INE457P01020",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "TRANSCOR",
    "name": "Transcorp International Limited",
    "sector": "Consumer Discretionary",
    "industry": "Travel Services",
    "isin": "INE330E01023",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "TRITONV",
    "name": "Triton Valves Limited",
    "sector": "Industrials",
    "industry": "Engineering - Industrial Equipments",
    "isin": "INE440G01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "TURTLEMINT",
    "name": "Turtlemint Fintech Solutions Limited",
    "sector": "Financials",
    "industry": "Multiline Insurance & Brokers",
    "isin": "INE0OC301013",
    "listing_date": "2026-06-29"
  },
  {
    "symbol": "TUTIALKA",
    "name": "Tuticorin Alkali Chemicals & Fertilizers Limited",
    "sector": "Materials",
    "industry": "Commodity Chemicals",
    "isin": "INE400A01014",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "UDAYJEW",
    "name": "Uday Jewellery Industries Limited",
    "sector": "Consumer Discretionary",
    "industry": "Diamond  &  Jewellery",
    "isin": "INE551B01012",
    "listing_date": "2026-09-25"
  },
  {
    "symbol": "VADILENT",
    "name": "Vadilal Enterprises Limited",
    "sector": "Consumer Staples",
    "industry": "Consumer Food",
    "isin": "INE693D01018",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "VAML",
    "name": "Vedanta Aluminium Metal Limited",
    "sector": "Materials",
    "industry": "Aluminium & Aluminium Products",
    "isin": "INE1CDF01017",
    "listing_date": "2026-06-15"
  },
  {
    "symbol": "VEDAVAAG",
    "name": "VEDAVAAG Systems Limited",
    "sector": "Information Technology",
    "industry": "IT Services & Consulting",
    "isin": "INE359B01010",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "VEDPOWER",
    "name": "Vedanta Power Limited",
    "sector": "Utilities",
    "industry": "Power Generation/Distribution",
    "isin": "INE694L01019",
    "listing_date": "2026-06-15"
  },
  {
    "symbol": "VGCL",
    "name": "Vibrant Global Capital Limited",
    "sector": "Financials",
    "industry": "Finance - Investment",
    "isin": "INE761Q01015",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "VIJSOLX",
    "name": "Vijay Solvex Limited",
    "sector": "Consumer Staples",
    "industry": "Vegetable Oils & Products",
    "isin": "INE362D01010",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "VIRTUALG",
    "name": "Virtual Global Education Limited",
    "sector": "Consumer Staples",
    "industry": "Education & Training Services",
    "isin": "INE247C01023",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "VISL",
    "name": "Vedanta Iron and Steel Limited",
    "sector": "Materials",
    "industry": "Iron & Steel",
    "isin": "INE1CLE01013",
    "listing_date": "2026-06-15"
  },
  {
    "symbol": "VIVIANA",
    "name": "Viviana Power Tech Limited",
    "sector": "Industrials",
    "industry": "Engineering",
    "isin": "INE0MEG01014",
    "listing_date": "2026-06-02"
  },
  {
    "symbol": "VIVOBIOT",
    "name": "Vivo Bio Tech Limited",
    "sector": "Healthcare",
    "industry": "Biotechnology & Medical Research",
    "isin": "INE380K01017",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "VOEPL",
    "name": "Virtuoso Optoelectronics Limited",
    "sector": "Consumer Discretionary",
    "industry": "Air Conditioners",
    "isin": "INE0I0T01010",
    "listing_date": "2026-07-01"
  },
  {
    "symbol": "VOGL",
    "name": "Vedanta Oil and Gas Limited",
    "sector": "Energy",
    "industry": "Refineries",
    "isin": "INE704J01044",
    "listing_date": "2026-06-15"
  },
  {
    "symbol": "VOITHPAPR",
    "name": "Voith Paper Fabrics India Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles",
    "isin": "INE285C01015",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "VTMLTD",
    "name": "VTM Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE222F01029",
    "listing_date": "2026-09-23"
  },
  {
    "symbol": "WARDINMOBI",
    "name": "Wardwizard Innovations & Mobility Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automobile - 2 & 3 Wheelers",
    "isin": "INE945P01024",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "XTRANET",
    "name": "Xtranet Technologies Limited",
    "sector": "Information Technology",
    "industry": "IT Services & Consulting",
    "isin": "INE0NG701011",
    "listing_date": "2026-07-30"
  },
  {
    "symbol": "YOGI",
    "name": "Yogi Limited",
    "sector": "Financials",
    "industry": "Finance - NBFC",
    "isin": "INE290E01011",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "AGSTRA",
    "name": "AGS Transact Technologies Limited",
    "sector": "Information Technology",
    "industry": "Online Services",
    "isin": "INE583L01014",
    "listing_date": "2022-01-31"
  },
  {
    "symbol": "ANDREWYU",
    "name": "Andrew Yule & Company Limited",
    "sector": "Industrials",
    "industry": "Diversified",
    "isin": "INE449C01025",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "ANKITMETAL",
    "name": "Ankit Metal & Power Limited",
    "sector": "Materials",
    "industry": "Iron & Steel",
    "isin": "INE106I01010",
    "listing_date": "2013-03-14"
  },
  {
    "symbol": "ARSHIYA",
    "name": "Arshiya Limited",
    "sector": "Industrials",
    "industry": "Ground Freight & Logistics Services",
    "isin": "INE968D01022",
    "listing_date": "2009-12-14"
  },
  {
    "symbol": "BURNPUR",
    "name": "Burnpur Cement Limited",
    "sector": "Materials",
    "industry": "Cement",
    "isin": "INE817H01022",
    "listing_date": "2008-01-03"
  },
  {
    "symbol": "FEL",
    "name": "Future Enterprises Limited",
    "sector": "Consumer Discretionary",
    "industry": "Retailing",
    "isin": "INE623B01027",
    "listing_date": "2001-11-05"
  },
  {
    "symbol": "FLFL",
    "name": "Future Lifestyle Fashions Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE452O01016",
    "listing_date": "2013-10-01"
  },
  {
    "symbol": "GENSOL",
    "name": "Gensol Engineering Limited",
    "sector": "Industrials",
    "industry": "Engineering - Industrial Equipments",
    "isin": "INE06H201014",
    "listing_date": "2023-07-03"
  },
  {
    "symbol": "GOLDENTOBC",
    "name": "Golden Tobacco Limited",
    "sector": "Consumer Staples",
    "industry": "Cigarettes/Tobacco",
    "isin": "INE973A01010",
    "listing_date": "1995-02-08"
  },
  {
    "symbol": "HDIL",
    "name": "Housing Development and Infrastructure Limited",
    "sector": "Real Estate",
    "industry": "Construction - Residential & Commercial Complexes",
    "isin": "INE191I01012",
    "listing_date": "2007-07-24"
  },
  {
    "symbol": "HMT",
    "name": "HMT Limited",
    "sector": "Consumer Discretionary",
    "industry": "Automobile - Tractors",
    "isin": "INE262A01018",
    "listing_date": "2003-08-29"
  },
  {
    "symbol": "IL&FSENGG",
    "name": "IL&FS Engineering and Construction Company Limited",
    "sector": "Industrials",
    "industry": "Construction - Infrastructure",
    "isin": "INE369I01014",
    "listing_date": "2007-10-25"
  },
  {
    "symbol": "IL&FSTRANS",
    "name": "IL&FS Transportation Networks Limited",
    "sector": "Industrials",
    "industry": "Infrastructure",
    "isin": "INE975G01012",
    "listing_date": "2010-03-30"
  },
  {
    "symbol": "LAKPRE",
    "name": "Lakshmi Precision Screws Limited",
    "sector": "Consumer Discretionary",
    "industry": "Fasteners",
    "isin": "INE651C01018",
    "listing_date": "2006-09-26"
  },
  {
    "symbol": "LANCER",
    "name": "Lancer Container Lines Limited",
    "sector": "Industrials",
    "industry": "Courier Services",
    "isin": "INE359U01028",
    "listing_date": "2026-10-14"
  },
  {
    "symbol": "MEP",
    "name": "MEP Infrastructure Developers Limited",
    "sector": "Industrials",
    "industry": "Infrastructure",
    "isin": "INE776I01010",
    "listing_date": "2015-05-06"
  },
  {
    "symbol": "MORARJEE",
    "name": "Morarjee Textiles Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE161G01027",
    "listing_date": "2012-09-14"
  },
  {
    "symbol": "RAJESHEXPO",
    "name": "Rajesh Exports Limited",
    "sector": "Consumer Discretionary",
    "industry": "Diamond  &  Jewellery",
    "isin": "INE343B01030",
    "listing_date": "2000-02-09"
  },
  {
    "symbol": "RHFL",
    "name": "Reliance Home Finance Limited",
    "sector": "Financials",
    "industry": "Finance - Housing",
    "isin": "INE217K01011",
    "listing_date": "2017-09-22"
  },
  {
    "symbol": "SANWARIA",
    "name": "Sanwaria Consumer Limited",
    "sector": "Consumer Staples",
    "industry": "Vegetable Oils & Products",
    "isin": "INE890C01046",
    "listing_date": "2006-03-27"
  },
  {
    "symbol": "SETUINFRA",
    "name": "Setubandhan Infrastructure Limited",
    "sector": "Industrials",
    "industry": "Construction - Infrastructure",
    "isin": "INE023M01027",
    "listing_date": "2011-10-04"
  },
  {
    "symbol": "SHRENIK",
    "name": "Shrenik Limited",
    "sector": "Industrials",
    "industry": "Trading",
    "isin": "INE632X01030",
    "listing_date": "2019-08-02"
  },
  {
    "symbol": "SIMBHALS",
    "name": "Simbhaoli Sugars Limited",
    "sector": "Consumer Staples",
    "industry": "Sugar",
    "isin": "INE748T01016",
    "listing_date": "2016-03-14"
  },
  {
    "symbol": "SITINET",
    "name": "Siti Networks Limited",
    "sector": "Media & Entertainment",
    "industry": "TV Broadcasting & Software Production",
    "isin": "INE965H01011",
    "listing_date": "2007-01-10"
  },
  {
    "symbol": "SUPREMEENG",
    "name": "Supreme Engineering Limited",
    "sector": "Materials",
    "industry": "Iron & Steel",
    "isin": "INE319Z01021",
    "listing_date": "2020-12-04"
  },
  {
    "symbol": "VISHAL",
    "name": "Vishal Fabrics Limited",
    "sector": "Consumer Discretionary",
    "industry": "Textiles & Apparel",
    "isin": "INE755Q01025",
    "listing_date": "2026-08-17"
  },
  {
    "symbol": "WATERBASE",
    "name": "Waterbase Limited",
    "sector": "Consumer Staples",
    "industry": "Aquaculture",
    "isin": "INE054C01015",
    "listing_date": "2026-08-17"
  }
];

// Static metadata is a bootstrap cache, not a listing authority. These symbols are absent
// from the official NSE equity master as of 2026-10-16 (aliases, renamed/delisted listings,
// and one ETF). Keep their historical DB rows, but never seed them as active instruments.
const INACTIVE_OR_NON_EQUITY = new Set([
  'AURIGROW', 'BAJAJINSUR', 'CCAVENUE', 'CENTRALBANK', 'CHOLAFINSV', 'CLCIND',
  'GFSTEELS', 'HEG', 'INDUSIND', 'JIOFINANCIAL', 'KOTAK', 'LARSEN', 'LASA', 'LTFH',
  'LTIM', 'LYPSAGEMS', 'MAHINDRA', 'MCDOWELL', 'NESTLE', 'NIFTYBEES', 'OBEROI',
  'POLICYBAZAAR', 'SANGINITA', 'SELMC', 'SILLYMONKS', 'SRTRANSFIN', 'TATAMOTORS',
  'UNIVAFOODS', 'VODAFONE',
]);

export const nseStocksData: NSEStock[] = nseStocksSeedData.filter(
  stock => !INACTIVE_OR_NON_EQUITY.has(stock.symbol),
);

export function getNSEStockBySymbol(symbol: string): NSEStock | undefined {
  return nseStocksData.find(s => s.symbol.toUpperCase() === symbol.toUpperCase());
}

export function getNSEStocksBySector(sector: string): NSEStock[] {
  return nseStocksData.filter(s => s.sector.toLowerCase() === sector.toLowerCase());
}

export function getNSEStocksByIndustry(industry: string): NSEStock[] {
  return nseStocksData.filter(s => s.industry.toLowerCase() === industry.toLowerCase());
}

export function searchNSEStocks(query: string): NSEStock[] {
  if (!query) return [];
  const lowerQuery = query.toLowerCase();
  return nseStocksData.filter(s => 
    s.symbol.toLowerCase().includes(lowerQuery) || 
    s.name.toLowerCase().includes(lowerQuery)
  );
}

export function getAllNSEStocks(): NSEStock[] {
  return nseStocksData;
}
