// Country names, flags and group badges.

// ─── Country identity: ISO 3166-1 alpha-2 codes → flag-icons SVG sprite ─────
// Flags are rendered as sized SVG chips (never OS emoji) so they look identical
// on every platform. Data, names and values are untouched.
const COUNTRY_CODE_MAP = {
    // GII Full Database Economies & Common Variants
    "Albania": "al",
    "Algeria": "dz",
    "Angola": "ao",
    "Argentina": "ar",
    "Armenia": "am",
    "Australia": "au",
    "Austria": "at",
    "Azerbaijan": "az",
    "Bahrain": "bh",
    "Bangladesh": "bd",
    "Barbados": "bb",
    "Belarus": "by",
    "Belgium": "be",
    "Benin": "bj",
    "Bolivia": "bo",
    "Bolivia (Plurinational State of)": "bo",
    "Bosnia and Herzegovina": "ba",
    "Botswana": "bw",
    "Brazil": "br",
    "Brunei": "bn",
    "Brunei Darussalam": "bn",
    "Bulgaria": "bg",
    "Burkina Faso": "bf",
    "Burundi": "bi",
    "Cabo Verde": "cv",
    "Cape Verde": "cv",
    "Cambodia": "kh",
    "Cameroon": "cm",
    "Canada": "ca",
    "Chile": "cl",
    "China": "cn",
    "Colombia": "co",
    "Congo": "cg",
    "Costa Rica": "cr",
    "Croatia": "hr",
    "Cyprus": "cy",
    "Czech Republic": "cz",
    "Czechia": "cz",
    "Côte d'Ivoire": "ci",
    "Cote d'Ivoire": "ci",
    "Ivory Coast": "ci",
    "Denmark": "dk",
    "Dominican Republic": "do",
    "Ecuador": "ec",
    "Egypt": "eg",
    "El Salvador": "sv",
    "Estonia": "ee",
    "Ethiopia": "et",
    "Finland": "fi",
    "France": "fr",
    "Georgia": "ge",
    "Germany": "de",
    "Ghana": "gh",
    "Greece": "gr",
    "Guatemala": "gt",
    "Guinea": "gn",
    "Honduras": "hn",
    "Hong Kong": "hk",
    "Hong Kong, China": "hk",
    "Hong Kong (China)": "hk",
    "Hungary": "hu",
    "Iceland": "is",
    "India": "in",
    "Indonesia": "id",
    "Iran": "ir",
    "Iran (Islamic Republic of)": "ir",
    "Iraq": "iq",
    "Ireland": "ie",
    "Israel": "il",
    "Italy": "it",
    "Jamaica": "jm",
    "Japan": "jp",
    "Jordan": "jo",
    "Kazakhstan": "kz",
    "Kenya": "ke",
    "Kuwait": "kw",
    "Kyrgyzstan": "kg",
    "Laos": "la",
    "Lao People's Democratic Republic": "la",
    "Latvia": "lv",
    "Lebanon": "lb",
    "Lesotho": "ls",
    "Lithuania": "lt",
    "Luxembourg": "lu",
    "Madagascar": "mg",
    "Malawi": "mw",
    "Malaysia": "my",
    "Mali": "ml",
    "Malta": "mt",
    "Mauritania": "mr",
    "Mauritius": "mu",
    "Mexico": "mx",
    "Moldova": "md",
    "Republic of Moldova": "md",
    "Mongolia": "mn",
    "Montenegro": "me",
    "Morocco": "ma",
    "Mozambique": "mz",
    "Myanmar": "mm",
    "Namibia": "na",
    "Nepal": "np",
    "Netherlands": "nl",
    "Netherlands (Kingdom of the)": "nl",
    "New Zealand": "nz",
    "Nicaragua": "ni",
    "Niger": "ne",
    "Nigeria": "ng",
    "North Macedonia": "mk",
    "Norway": "no",
    "Oman": "om",
    "Pakistan": "pk",
    "Panama": "pa",
    "Paraguay": "py",
    "Peru": "pe",
    "Philippines": "ph",
    "Poland": "pl",
    "Portugal": "pt",
    "Qatar": "qa",
    "Romania": "ro",
    "Russia": "ru",
    "Russian Federation": "ru",
    "Rwanda": "rw",
    "Saudi Arabia": "sa",
    "Saudi": "sa",
    "KSA": "sa",
    "Senegal": "sn",
    "Serbia": "rs",
    "Seychelles": "sc",
    "Singapore": "sg",
    "Slovakia": "sk",
    "Slovak Republic": "sk",
    "Slovenia": "si",
    "South Africa": "za",
    "South Korea": "kr",
    "Korea": "kr",
    "Republic of Korea": "kr",
    "Spain": "es",
    "Sri Lanka": "lk",
    "Sweden": "se",
    "Switzerland": "ch",
    "Tajikistan": "tj",
    "Tanzania": "tz",
    "United Republic of Tanzania": "tz",
    "Thailand": "th",
    "Togo": "tg",
    "Trinidad and Tobago": "tt",
    "Tunisia": "tn",
    "Turkey": "tr",
    "Turkiye": "tr",
    "Türkiye": "tr",
    "Uganda": "ug",
    "Ukraine": "ua",
    "United Arab Emirates": "ae",
    "UAE": "ae",
    "Emirates": "ae",
    "United Kingdom": "gb",
    "UK": "gb",
    "United States": "us",
    "United States of America": "us",
    "USA": "us",
    "US": "us",
    "Uruguay": "uy",
    "Uzbekistan": "uz",
    "Venezuela": "ve",
    "Venezuela (Bolivarian Republic of)": "ve",
    "Vietnam": "vn",
    "Viet Nam": "vn",
    "Yemen": "ye",
    "Zambia": "zm",
    "Zimbabwe": "zw"
};

// Neutral marker for aggregates (GCC, G20, Top 3) and unmapped entries
const ICON_GLOBE_SMALL = `<span class="country-flag country-flag-fallback" aria-hidden="true"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg></span>`;

function cleanCountryName(countryString) {
    if (!countryString) return "";
    // Strip any legacy emoji flags so a name never carries two markers
    return String(countryString)
        .replace(/[\u{1F300}-\u{1F9FF}]|[\u{1F600}-\u{1F64F}]|[\u{1F680}-\u{1F6FF}]|[\u{2600}-\u{26FF}]|[\u{2700}-\u{27BF}]|[\u{1F1E6}-\u{1F1FF}]{2}/gu, '')
        .trim();
}

function getCountryCode(countryName) {
    const cleanName = cleanCountryName(countryName);
    if (!cleanName) return null;
    if (COUNTRY_CODE_MAP[cleanName]) return COUNTRY_CODE_MAP[cleanName];
    const lower = cleanName.toLowerCase();
    for (const [key, code] of Object.entries(COUNTRY_CODE_MAP)) {
        if (lower === key.toLowerCase()) return code;
    }
    return null;
}

// Text badges used instead of a flag for groups of countries
const ORG_MARKS = {
    "GCC": "assets/gcc.svg",
    "Gulf Cooperation Council": "assets/gcc.svg",
    "G20": "assets/g20.svg",
    "Group of Twenty": "assets/g20.svg"
};

function getOrgMark(name, extraClass) {
    const src = ORG_MARKS[String(name).trim()];
    if (!src) return null;
    return `<img src="${src}" alt="" class="org-mark ${extraClass || ''}" aria-hidden="true">`;
}

// Flag chip only (no name). Regional bodies resolve to their badge instead.
function getCountryFlag(countryName) {
    const org = getOrgMark(cleanCountryName(countryName));
    if (org) return org;
    const code = getCountryCode(countryName);
    if (!code) return ICON_GLOBE_SMALL;
    return `<span class="country-flag fi fi-${code}" aria-hidden="true"></span>`;
}

// Flag chip + country name, aligned as one inline block. Returns HTML —
// always assign with innerHTML, never textContent.
function getCountryWithFlag(countryString) {
    if (!countryString) return "";
    const cleanName = cleanCountryName(countryString);
    if (!cleanName) return escapeHtml(countryString);
    return `<span class="country-cell">${getCountryFlag(cleanName)}<span>${escapeHtml(cleanName)}</span></span>`;
}


function getCountryShortName(name) {
    if (!name) return "";
    const map = {
        "Saudi Arabia": "Saudi Arabia",
        "United Arab Emirates": "UAE",
        "United States": "USA",
        "United Kingdom": "UK",
        "South Korea": "S. Korea",
        "Viet Nam": "Vietnam",
        "Dominican Republic": "Dom. Rep.",
        "Brunei Darussalam": "Brunei",
        "Russian Federation": "Russia",
        "Czech Republic": "Czechia",
        "Philippines": "Philippines",
        "Slovakia": "Slovakia",
        "Thailand": "Thailand",
        "Latvia": "Latvia",
        "Greece": "Greece",
        "Turkey": "Turkey",
        "Türkiye": "Turkey",
        "Romania": "Romania",
        "Chile": "Chile",
        "Qatar": "Qatar"
    };
    return map[name] || name;
}
