"""The economies of the demo index.

Names, codes, regions and income groups are public facts. Every figure attached to them is made up
by the generator and says nothing about the real country.
"""

from __future__ import annotations

HOME = "Saudi Arabia"

#: Region, then one line per economy: ISO 3166 code, income group and name.
#: H, U, M and L are the income groups: high, upper middle, lower middle and low.
_TABLE = {
    "Europe": """
        ALB U Albania, AUT H Austria, BLR U Belarus, BEL H Belgium, BIH U Bosnia and Herzegovina,
        BGR H Bulgaria, HRV H Croatia, CZE H Czechia, DNK H Denmark, EST H Estonia, FIN H Finland,
        FRA H France, DEU H Germany, GRC H Greece, HUN H Hungary, ISL H Iceland, IRL H Ireland,
        ITA H Italy, LVA H Latvia, LTU H Lithuania, LUX H Luxembourg, MLT H Malta,
        MNE U Montenegro, NLD H Netherlands, MKD U North Macedonia, NOR H Norway, POL H Poland,
        PRT H Portugal, MDA U Moldova, ROU H Romania, RUS U Russia, SRB U Serbia, SVK H Slovakia,
        SVN H Slovenia, ESP H Spain, SWE H Sweden, CHE H Switzerland, UKR U Ukraine,
        GBR H United Kingdom""",
    "Northern America": "CAN H Canada, USA H United States",
    "Latin America and the Caribbean": """
        ARG U Argentina, BRB H Barbados, BOL M Bolivia, BRA U Brazil, CHL H Chile, COL U Colombia,
        CRI U Costa Rica, DOM U Dominican Republic, ECU U Ecuador, SLV U El Salvador,
        GTM U Guatemala, HND M Honduras, JAM U Jamaica, MEX U Mexico, NIC M Nicaragua, PAN H Panama,
        PRY U Paraguay, PER U Peru, TTO H Trinidad and Tobago, URY H Uruguay""",
    "Central and Southern Asia": """
        BGD M Bangladesh, IND M India, IRN U Iran, KAZ U Kazakhstan, KGZ M Kyrgyzstan, NPL M Nepal,
        PAK M Pakistan, LKA M Sri Lanka, TJK M Tajikistan, UZB M Uzbekistan""",
    "South East Asia, East Asia, and Oceania": """
        AUS H Australia, BRN H Brunei Darussalam, KHM M Cambodia, CHN U China, HKG H Hong Kong,
        IDN U Indonesia, JPN H Japan, LAO M Laos, MYS U Malaysia, MNG U Mongolia, MMR M Myanmar,
        NZL H New Zealand, PHL M Philippines, KOR H South Korea, SGP H Singapore, THA U Thailand,
        VNM M Viet Nam""",
    "Northern Africa and Western Asia": """
        DZA U Algeria, ARM U Armenia, AZE U Azerbaijan, BHR H Bahrain, CYP H Cyprus, EGY M Egypt,
        GEO U Georgia, IRQ U Iraq, ISR H Israel, JOR M Jordan, KWT H Kuwait, LBN M Lebanon,
        MAR M Morocco, OMN H Oman, QAT H Qatar, SAU H Saudi Arabia, TUN M Tunisia, TUR U Turkey,
        ARE H United Arab Emirates""",
    "Sub-Saharan Africa": """
        AGO M Angola, BEN M Benin, BWA U Botswana, BFA L Burkina Faso, BDI L Burundi,
        CPV U Cabo Verde, CMR M Cameroon, CIV M Côte d'Ivoire, ETH L Ethiopia, GHA M Ghana,
        GIN M Guinea, KEN M Kenya, LSO M Lesotho, MDG L Madagascar, MWI L Malawi, MLI L Mali,
        MRT M Mauritania, MUS U Mauritius, MOZ L Mozambique, NAM U Namibia, NER L Niger,
        NGA M Nigeria, RWA L Rwanda, SEN M Senegal, ZAF U South Africa, TZA M Tanzania, TGO L Togo,
        UGA L Uganda, ZMB M Zambia, ZWE M Zimbabwe""",
}

#: {name: (code, income group, region)}
ECONOMIES: dict[str, tuple[str, str, str]] = {
    name: (code, income, region)
    for region, rows in _TABLE.items()
    for code, income, name in (" ".join(row.split()).split(" ", 2) for row in rows.split(","))
}

#: These four join the demo index in 2023, which changes the number of ranked economies.
LATE_JOINERS = {"Barbados", "Lesotho", "Malta", "Mongolia"}

PEER_GROUPS = {
    "GCC": ["Bahrain", "Kuwait", "Oman", "Qatar", HOME, "United Arab Emirates"],
    "G20": [
        "Argentina", "Australia", "Brazil", "Canada", "China", "France", "Germany", "India",
        "Indonesia", "Italy", "Japan", "Mexico", "Russia", HOME, "South Africa", "South Korea",
        "Turkey", "United Kingdom", "United States",
    ],
}  # fmt: skip


def economy_codes() -> dict[str, str]:
    return {name: code for name, (code, _, _) in ECONOMIES.items()}
