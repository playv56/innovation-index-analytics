"""The index structure of the demo data and how it changes from edition to edition."""

from __future__ import annotations

from dataclasses import dataclass

PILLARS = {
    "1": "Institutions",
    "2": "Human capital and research",
    "3": "Infrastructure",
    "4": "Market sophistication",
    "5": "Business sophistication",
    "6": "Knowledge and technology outputs",
    "7": "Creative outputs",
}

SUB_PILLARS = {
    "1.1": "Institutional environment",
    "1.2": "Regulatory environment",
    "1.3": "Business environment",
    "2.1": "Education",
    "2.2": "Tertiary education",
    "2.3": "Research and development (R&D)",
    "3.1": "Information and communication technologies (ICTs)",
    "3.2": "General infrastructure",
    "3.3": "Ecological sustainability",
    "4.1": "Credit",
    "4.2": "Investment",
    "4.3": "Trade, diversification and market scale",
    "5.1": "Knowledge workers",
    "5.2": "Innovation linkages",
    "5.3": "Knowledge absorption",
    "6.1": "Knowledge creation",
    "6.2": "Knowledge impact",
    "6.3": "Knowledge diffusion",
    "7.1": "Intangible assets",
    "7.2": "Creative goods and services",
    "7.3": "Online creativity",
}

#: Relative weight inside the parent, where it is not 1.
WEIGHTS = {"7.1": 2.0}

SOURCES = {
    "stats": "Fennel Statistical Office, Common Indicators Database",
    "govern": "Lanternfield Institute, Governance Review",
    "survey": "Copperline Executive Survey",
    "learn": "Orchard Learning Survey",
    "science": "Quillmark Science Index",
    "patent": "Bluewater Patent Register",
    "trade": "Tidewater Trade Database",
    "finance": "Greywell Capital Monitor",
    "digital": "Beaconridge Digital Access Review",
    "energy": "Millbrook Energy Agency, Yearly Balances",
    "nature": "Sagebrush Environmental Panel",
    "media": "Paperbark Media Panel",
    "firms": "Ironwood Business Register",
}


@dataclass(frozen=True)
class Spec:
    """One series. `low` and `high` bound the raw value; `log` spreads values by ratio."""

    key: str
    name: str
    description: str
    source: str
    low: float
    high: float
    log: bool = False
    lower_is_better: bool = False


def _index(key: str, name: str, description: str, source: str) -> Spec:
    return Spec(key, name, description, source, 12, 94)


def _share(
    key: str, name: str, description: str, source: str, low: float, high: float, **kw: bool
) -> Spec:
    return Spec(key, name, description, source, low, high, **kw)


def _ratio(key: str, name: str, description: str, source: str, low: float, high: float) -> Spec:
    return Spec(key, name, description, source, low, high, log=True)


#: Every series that appears in any edition.
SPECS = [
    _index("political_stability", "Political and operational stability", "How likely political disruption is, scored by country analysts.", "govern"),
    _index("operating_stability", "Operational stability for businesses", "How likely firms are to have their work disrupted, scored by country analysts.", "govern"),
    _index("public_services", "Government effectiveness", "Quality of public services and of the civil service.", "govern"),
    _index("regulation_quality", "Regulatory quality", "How well rules support private activity.", "govern"),
    _index("legal_certainty", "Rule of law", "Confidence that contracts and rights are enforced.", "govern"),
    _share("redundancy_cost", "Cost of redundancy dismissal, weeks of salary", "Notice period and severance pay when a post is closed. Lower is better.", "stats", 8, 62, lower_is_better=True),
    _index("policy_predictability", "Policy stability for doing business", "Whether managers can plan around stable policy.", "survey"),
    _share("days_to_start", "Time to start a business, days", "Working days needed to register a company. Lower is better.", "firms", 2, 60, lower_is_better=True),
    _index("insolvency", "Ease of resolving insolvency", "Speed, cost and recovery rate of insolvency cases.", "firms"),
    _share("education_spending", "Expenditure on education, % GDP", "Public money spent on education at all levels.", "learn", 1.6, 7.8),
    _share("spending_per_pupil", "Government funding/pupil, secondary, % GDP/cap", "Average public cost of one secondary school place.", "learn", 6, 34),
    _share("school_years", "School life expectancy, years", "Years a child entering school can expect to spend there.", "learn", 7, 20),
    _share("test_scores", "PISA scales in reading, maths and science", "Average result of 15-year-olds in a shared test.", "learn", 320, 580),
    _share("pupils_per_teacher", "Pupil–teacher ratio, secondary", "Average class load in secondary schools. Lower is better.", "learn", 7, 36, lower_is_better=True),
    _share("tertiary_enrolment", "Tertiary enrolment, % gross", "Students in tertiary education relative to the age group.", "learn", 8, 98),
    _share("stem_graduates", "Graduates in science and engineering, %", "Graduates in science, technology and engineering.", "learn", 9, 42),
    _ratio("incoming_students", "Tertiary inbound mobility, %", "Students who moved to the economy to study.", "learn", 0.6, 24),
    _ratio("researchers", "Researchers, FTE/mn pop.", "Full-time equivalent research staff.", "science", 90, 8200),
    _ratio("rd_spending", "Gross expenditure on R&D, % GDP", "Research and development by all sectors.", "science", 0.12, 4.9),
    _ratio("top_rd_firms", "Global corporate R&D investors, top 3, mn USD", "Average research budget of the three largest investors.", "firms", 6, 900),
    _index("university_quality", "University ranking, average of top 3", "Average score of the three best ranked universities.", "science"),
    _index("digital_access", "ICT access", "Availability of fixed and mobile connections.", "digital"),
    _index("digital_use", "ICT use", "Share of people and firms that go online, combined into one score.", "digital"),
    _index("online_government", "Government's online service", "Range and quality of government services offered online.", "digital"),
    _index("participation_official", "E-participation", "Use of online tools to consult the public.", "stats"),
    _index("participation_panel", "E-participation", "Use of online tools to consult the public.", "media"),
    _ratio("electricity", "Electricity output, GWh/mn pop.", "Electricity generated in a year per resident.", "energy", 480, 15500),
    _index("logistics", "Logistics performance", "Quality of transport links, customs and tracking.", "trade"),
    _share("capital_formation", "Gross capital formation, % GDP", "Investment in buildings, machines and other fixed assets.", "stats", 13, 39),
    _ratio("energy_productivity", "GDP/unit of energy use", "Economic output for each unit of primary energy.", "energy", 4, 26),
    _share("low_carbon", "Low-carbon energy use, %", "Part of the energy supply that comes from low-carbon sources.", "energy", 3, 74),
    _index("environment", "Environmental performance", "Air, water, waste and habitat results in one score.", "nature"),
    _ratio("green_certificates", "ISO 14001 environment/bn PPP$ GDP", "Certified sites relative to the size of the economy.", "firms", 0.3, 14),
    _index("credit_access", "Ease of getting credit", "Strength of credit registers and lender rights.", "finance"),
    _index("startup_finance", "Finance for startups and scaleups", "Whether young firms can find finance, judged by local experts.", "survey"),
    _share("credit_to_firms", "Domestic credit to private sector, % GDP", "Bank lending and bonds held by private firms.", "finance", 14, 178),
    _ratio("microfinance", "Loans from microfinance institutions, % GDP", "Outstanding small loans from microfinance lenders.", "finance", 0.05, 5.5),
    _share("market_value", "Market capitalization, % GDP", "Value of listed domestic companies.", "finance", 9, 165),
    _ratio("vc_investors", "Venture capital investors, deals/bn PPP$ GDP", "Deals by investors based in the economy.", "finance", 0.03, 2.4),
    _ratio("vc_recipients", "Venture capital recipients, deals/bn PPP$ GDP", "Deals that funded firms based in the economy.", "finance", 0.03, 2.1),
    _share("tariffs", "Applied tariff rate, weighted avg., %", "Average import duty, weighted by trade. Lower is better.", "trade", 0.8, 14, lower_is_better=True),
    _index("industry_spread", "Domestic industry diversification", "How evenly output is spread across industries.", "stats"),
    _ratio("market_size", "Domestic market scale, bn PPP$", "Economic output at purchasing power parity.", "stats", 30, 9000),
    _share("knowledge_jobs", "Knowledge-intensive employment, %", "Managers, professionals and technicians.", "stats", 8, 58),
    _share("staff_training", "Firms offering formal training, %", "Firms with a training plan for permanent staff.", "firms", 9, 72),
    _ratio("rd_by_firms", "GERD performed by business, % GDP", "Research done inside companies.", "science", 0.02, 3.8),
    _share("rd_funded_by_firms", "GERD financed by business, %", "Part of national research paid for by companies.", "science", 6, 76),
    _share("women_degrees", "Females employed w/advanced degrees, %", "Employed women with a degree, relative to all employed people.", "stats", 3, 32),
    _index("university_industry", "University–industry R&D collaboration", "How often firms and universities work together, judged by managers.", "survey"),
    _index("clusters", "State of cluster development", "How deep and active regional business clusters are.", "survey"),
    _index("business_networks", "Strength of regional business networks", "How deep and active regional business clusters are.", "survey"),
    _ratio("rd_from_abroad", "GERD financed by abroad, % GDP", "Research paid for by organisations in other economies.", "science", 0.005, 0.6),
    _ratio("alliances", "Joint venture/strategic alliance deals/bn PPP$ GDP", "New partnerships that involve a local firm.", "finance", 0.01, 0.4),
    _ratio("patent_families", "Patent families/bn PPP$ GDP", "Inventions protected in at least two jurisdictions.", "patent", 0.03, 8),
    _ratio("ip_payments", "Intellectual property payments, % total trade", "Licence fees and royalties paid abroad.", "trade", 0.05, 4.5),
    _share("tech_imports", "High-tech imports, % total trade", "Imported goods with high research content.", "trade", 4, 24),
    _share("fdi_inflows", "FDI net inflows, % GDP", "Three-year average of net inflows.", "finance", 0.4, 9),
    _share("research_staff", "Research talent, % in businesses", "Researchers who work in companies.", "science", 2, 74),
    _ratio("ict_imports", "ICT services imports, % total trade", "Telecoms, computing and information services bought abroad.", "trade", 0.3, 4.6),
    _ratio("resident_patents", "Patents by origin/bn PPP$ GDP", "Filings at the home patent office.", "patent", 0.1, 38),
    _ratio("international_patents", "PCT patents by origin/bn PPP$ GDP", "Filings through a shared international route.", "patent", 0.02, 7.5),
    _ratio("utility_models", "Utility models by origin/bn PPP$ GDP", "Filings for short-term protection of small inventions.", "patent", 0.03, 24),
    _ratio("articles", "Scientific and technical articles/bn PPP$ GDP", "Peer reviewed papers relative to the size of the economy.", "science", 2, 48),
    _index("citations", "Citable documents H-index", "Research output weighted by how often it is cited.", "science"),
    _ratio("ml_publications", "Machine learning papers/bn PPP$ GDP", "Papers on machine learning relative to the size of the economy.", "science", 0.05, 5),
    _share("productivity_growth", "Labor productivity growth, %", "Three-year average growth. It can be negative.", "stats", -2.4, 6.1),
    _ratio("new_firms", "New businesses/th pop. 15–64", "New limited companies registered in a year.", "firms", 0.15, 18),
    _ratio("software_spending", "Software spending, % GDP", "Purchases of packaged software and cloud services.", "digital", 0.04, 1.1),
    _ratio("quality_certificates", "ISO 9001 quality/bn PPP$ GDP", "Certified quality management systems.", "firms", 0.6, 32),
    _share("tech_manufacturing", "High-tech manufacturing, %", "Medium and high-technology goods in factory output.", "stats", 4, 68),
    _ratio("ip_receipts", "Intellectual property receipts, % total trade", "Licence fees and royalties earned abroad.", "trade", 0.02, 6),
    _index("export_complexity", "Production and export complexity", "Range and rarity of the goods an economy exports.", "trade"),
    _share("tech_exports", "High-tech exports, % total trade", "Exported goods with high research content.", "trade", 0.8, 30),
    _ratio("ict_exports", "ICT services exports, % total trade", "Telecoms, computing and information services sold abroad.", "trade", 0.2, 9),
    _ratio("trademarks", "Trademarks by origin/bn PPP$ GDP", "Trademark classes in filings by residents.", "patent", 6, 130),
    _ratio("designs", "Industrial designs by origin/bn PPP$ GDP", "Designs contained in filings by residents.", "patent", 0.1, 28),
    _ratio("brands", "Global brand value, top 5,000, % GDP", "Combined value of the largest domestic brands.", "media", 1.2, 190),
    _share("intangibles", "Intangible asset intensity, top 15, %", "Company value not explained by physical assets.", "finance", 12, 88),
    _ratio("creative_services", "Cultural and creative services exports, % total trade", "Design, media, events and related services sold abroad.", "trade", 0.03, 2.8),
    _ratio("films", "National feature films/mn pop. 15–69", "Full-length films produced in a year.", "media", 0.2, 15),
    _ratio("media_market", "Entertainment and media market/th pop. 15–69", "Consumer and advertising spend on media.", "media", 4, 105),
    _share("printing", "Printing and other media, % manufacturing", "Printed and recorded media in factory output.", "stats", 0.4, 3.6),
    _ratio("creative_goods", "Creative goods exports, % total trade", "Exported games, instruments, jewellery and similar goods.", "trade", 0.03, 9),
    _ratio("generic_domains", "Generic TLDs/th pop. 15–69", "Registered names under generic endings.", "digital", 0.3, 98),
    _ratio("country_domains", "Country-code TLDs/th pop. 15–69", "Registered names under the economy's own ending.", "digital", 0.4, 105),
    _ratio("all_domains", "Top-level domains (TLDs)/th pop. 15–69", "Registered names under generic and country endings together.", "digital", 0.7, 200),
    _ratio("encyclopedia_edits", "Online encyclopedia edits/mn pop. 15–69", "Contributions made from the economy in a year.", "media", 60, 9200),
    _ratio("apps", "Mobile app creation/bn PPP$ GDP", "Downloads of apps made in the economy.", "digital", 0.2, 80),
    _ratio("code_contributions", "Open-source commits/mn pop. 15–69", "Public contributions to shared code repositories.", "digital", 30, 8800),
]  # fmt: skip

SPEC_BY_KEY = {spec.key: spec for spec in SPECS}

FIRST_LAYOUT = {
    "1.1": ["political_stability", "public_services"],
    "1.2": ["regulation_quality", "legal_certainty", "redundancy_cost"],
    "1.3": ["policy_predictability", "days_to_start", "insolvency"],
    "2.1": ["education_spending", "spending_per_pupil", "school_years", "test_scores", "pupils_per_teacher"],
    "2.2": ["tertiary_enrolment", "stem_graduates", "incoming_students"],
    "2.3": ["researchers", "rd_spending", "top_rd_firms", "university_quality"],
    "3.1": ["digital_access", "digital_use", "online_government", "participation_official"],
    "3.2": ["electricity", "logistics", "capital_formation"],
    "3.3": ["energy_productivity", "environment", "green_certificates"],
    "4.1": ["credit_access", "credit_to_firms", "microfinance"],
    "4.2": ["market_value", "vc_investors", "vc_recipients"],
    "4.3": ["tariffs", "industry_spread", "market_size"],
    "5.1": ["knowledge_jobs", "staff_training", "rd_by_firms", "rd_funded_by_firms", "women_degrees"],
    "5.2": ["university_industry", "clusters", "rd_from_abroad", "alliances", "patent_families"],
    "5.3": ["ip_payments", "tech_imports", "fdi_inflows", "research_staff"],
    "6.1": ["resident_patents", "international_patents", "utility_models", "articles", "citations"],
    "6.2": ["productivity_growth", "new_firms", "software_spending", "quality_certificates", "tech_manufacturing"],
    "6.3": ["ip_receipts", "export_complexity", "tech_exports", "ict_exports"],
    "7.1": ["trademarks", "designs", "brands", "intangibles"],
    "7.2": ["creative_services", "films", "media_market", "printing", "creative_goods"],
    "7.3": ["generic_domains", "country_domains", "encyclopedia_edits", "apps", "code_contributions"],
}  # fmt: skip

#: Edits applied to the previous layout: replace a series in its slot, remove one, or insert one.
#: The published numbers follow from the resulting order, as they do in a real index.
LAYOUT_CHANGES: dict[int, list[tuple]] = {
    2022: [("replace", "participation_official", "participation_panel")],
    2023: [
        ("replace", "political_stability", "operating_stability"),
        ("replace", "credit_access", "startup_finance"),
        ("remove", "research_staff"),
        ("insert", "research_staff", "5.1", 5),
    ],
    2024: [
        ("replace", "generic_domains", "all_domains"),
        ("remove", "country_domains"),
        ("remove", "ict_exports"),
        ("insert", "ict_imports", "5.3", 3),
    ],
    2025: [
        ("insert", "low_carbon", "3.3", 1),
        ("remove", "insolvency"),
    ],
    2026: [
        ("replace", "clusters", "business_networks"),
        ("remove", "microfinance"),
        ("insert", "ml_publications", "6.1", 5),
    ],
}

#: Published names that change while the series stays the same.
RENAMES: dict[int, dict[str, str]] = {
    2022: {"legal_certainty": "Rule of law*"},
    2024: {"citations": "Research citation impact index"},
    2025: {"staff_training": "Firms offering formal staff training, %"},
    2026: {"digital_access": "ICT access†"},
}


def layout(year: int, first_year: int) -> dict[str, list[str]]:
    """Which series sits where in one edition."""
    current = {sub_pillar: list(keys) for sub_pillar, keys in FIRST_LAYOUT.items()}
    for step in range(first_year + 1, year + 1):
        for action, key, *arguments in LAYOUT_CHANGES.get(step, []):
            if action == "insert":
                sub_pillar, position = arguments
                current[sub_pillar].insert(position, key)
                continue
            home = next(keys for keys in current.values() if key in keys)
            if action == "replace":
                home[home.index(key)] = arguments[0]
            else:
                home.remove(key)
    return current


def codes(year: int, first_year: int) -> dict[str, str]:
    """Published number of each series in one edition."""
    return {
        key: f"{sub_pillar}.{position}"
        for sub_pillar, keys in layout(year, first_year).items()
        for position, key in enumerate(keys, start=1)
    }


def published_name(key: str, year: int) -> str:
    name = SPEC_BY_KEY[key].name
    for changed_in in sorted(RENAMES):
        if changed_in <= year:
            name = RENAMES[changed_in].get(key, name)
    return name
