from __future__ import annotations

import json
import logging
import os
from pathlib import Path

import google.genai as genai
from groq import AsyncGroq
from dotenv import load_dotenv

from agent.state import GraphState

load_dotenv(Path(__file__).parent.parent / ".env")

logger = logging.getLogger(__name__)

GEMINI_MODEL = "gemini-2.5-flash-lite"
GROQ_MODEL   = "llama-3.3-70b-versatile"

# ── Ministry normalisation ────────────────────────────────────────────────────
# Keys: lowercase variants a classifier or user might produce
# Values: canonical UPPERCASE names as stored in ChromaDB
# Source of truth: all 59 ministry values in chunks_structured.jsonl
MINISTRY_NORMALISATION: dict[str, str] = {
    # Finance
    "finance":                                      "FINANCE",
    "ministry of finance":                          "FINANCE",
    "finance ministry":                             "FINANCE",
    "finance and company affairs":                  "FINANCE",

    # Railways
    "railways":                                     "RAILWAYS",
    "railway":                                      "RAILWAYS",
    "indian railways":                              "RAILWAYS",
    "ministry of railways":                         "RAILWAYS",

    # Agriculture
    "agriculture":                                  "AGRICULTURE",
    "agriculture and farmers welfare":              "AGRICULTURE",
    "ministry of agriculture":                      "AGRICULTURE",
    "farming":                                      "AGRICULTURE",
    "farmers":                                      "AGRICULTURE",

    # Health
    "health":                                       "HEALTH AND FAMILY WELFARE",
    "health and family welfare":                    "HEALTH AND FAMILY WELFARE",
    "ministry of health":                           "HEALTH AND FAMILY WELFARE",
    "health ministry":                              "HEALTH AND FAMILY WELFARE",
    "family welfare":                               "HEALTH AND FAMILY WELFARE",

    # Human Resource Development / Education
    "human resource development":                   "HUMAN RESOURCE DEVELOPMENT",
    "hrd":                                          "HUMAN RESOURCE DEVELOPMENT",
    "education":                                    "HUMAN RESOURCE DEVELOPMENT",
    "ministry of education":                        "HUMAN RESOURCE DEVELOPMENT",
    "education ministry":                           "HUMAN RESOURCE DEVELOPMENT",

    # Home Affairs
    "home affairs":                                 "HOME AFFAIRS",
    "home":                                         "HOME AFFAIRS",
    "ministry of home affairs":                     "HOME AFFAIRS",
    "home ministry":                                "HOME AFFAIRS",
    "internal security":                            "HOME AFFAIRS",

    # Communications and IT
    "communications and information technology":    "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "communications":                               "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "information technology":                       "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "it ministry":                                  "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "telecom":                                      "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "telecommunications":                           "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "electronics and information technology":       "COMMUNICATIONS AND INFORMATION TECHNOLOGY",
    "meity":                                        "COMMUNICATIONS AND INFORMATION TECHNOLOGY",

    # Commerce and Industry
    "commerce and industry":                        "COMMERCE AND INDUSTRY",
    "commerce":                                     "COMMERCE AND INDUSTRY",
    "industry":                                     "COMMERCE AND INDUSTRY",
    "ministry of commerce":                         "COMMERCE AND INDUSTRY",
    "trade":                                        "COMMERCE AND INDUSTRY",

    # Civil Aviation
    "civil aviation":                               "CIVIL AVIATION",
    "aviation":                                     "CIVIL AVIATION",
    "ministry of civil aviation":                   "CIVIL AVIATION",

    # Environment
    "environment and forests":                      "ENVIRONMENT AND FORESTS",
    "environment":                                  "ENVIRONMENT AND FORESTS",
    "environment forest and climate change":        "ENVIRONMENT AND FORESTS",
    "environment forests and climate change":       "ENVIRONMENT AND FORESTS",
    "environment, forest and climate change":       "ENVIRONMENT AND FORESTS",
    "moef":                                         "ENVIRONMENT AND FORESTS",
    "moefcc":                                       "ENVIRONMENT AND FORESTS",
    "ministry of environment":                      "ENVIRONMENT AND FORESTS",
    "environment ministry":                         "ENVIRONMENT AND FORESTS",
    "climate change":                               "ENVIRONMENT AND FORESTS",
    "forests":                                      "ENVIRONMENT AND FORESTS",
    "wildlife":                                     "ENVIRONMENT AND FORESTS",

    # Petroleum and Natural Gas
    "petroleum and natural gas":                    "PETROLEUM AND NATURAL GAS",
    "petroleum":                                    "PETROLEUM AND NATURAL GAS",
    "natural gas":                                  "PETROLEUM AND NATURAL GAS",
    "oil and gas":                                  "PETROLEUM AND NATURAL GAS",
    "ministry of petroleum":                        "PETROLEUM AND NATURAL GAS",

    # Road Transport and Highways
    "road transport and highways":                  "ROAD TRANSPORT AND HIGHWAYS",
    "road transport":                               "ROAD TRANSPORT AND HIGHWAYS",
    "highways":                                     "ROAD TRANSPORT AND HIGHWAYS",
    "surface transport":                            "ROAD TRANSPORT AND HIGHWAYS",
    "national highways":                            "ROAD TRANSPORT AND HIGHWAYS",

    # Defence
    "defence":                                      "DEFENCE",
    "defense":                                      "DEFENCE",
    "ministry of defence":                          "DEFENCE",
    "defence ministry":                             "DEFENCE",
    "armed forces":                                 "DEFENCE",
    "military":                                     "DEFENCE",

    # Housing and Urban Affairs
    "housing and urban affairs":                    "HOUSING AND URBAN AFFAIRS",
    "housing":                                      "HOUSING AND URBAN AFFAIRS",
    "urban development":                            "HOUSING AND URBAN AFFAIRS",
    "urban affairs":                                "HOUSING AND URBAN AFFAIRS",
    "smart cities":                                 "HOUSING AND URBAN AFFAIRS",

    # Consumer Affairs
    "consumer affairs food and public distribution": "CONSUMER AFFAIRS, FOOD AND PUBLIC DISTRIBUTION",
    "consumer affairs":                             "CONSUMER AFFAIRS, FOOD AND PUBLIC DISTRIBUTION",
    "food and public distribution":                 "CONSUMER AFFAIRS, FOOD AND PUBLIC DISTRIBUTION",
    "public distribution":                          "CONSUMER AFFAIRS, FOOD AND PUBLIC DISTRIBUTION",
    "pds":                                          "CONSUMER AFFAIRS, FOOD AND PUBLIC DISTRIBUTION",
    "food security":                                "CONSUMER AFFAIRS, FOOD AND PUBLIC DISTRIBUTION",

    # Rural Development
    "rural development":                            "RURAL DEVELOPMENT",
    "ministry of rural development":                "RURAL DEVELOPMENT",
    "rural":                                        "RURAL DEVELOPMENT",
    "village development":                          "RURAL DEVELOPMENT",

    # Power
    "power":                                        "POWER",
    "electricity":                                  "POWER",
    "ministry of power":                            "POWER",
    "energy":                                       "POWER",
    "thermal power":                                "POWER",

    # External Affairs
    "external affairs":                             "EXTERNAL AFFAIRS",
    "foreign affairs":                              "EXTERNAL AFFAIRS",
    "mea":                                          "EXTERNAL AFFAIRS",
    "foreign ministry":                             "EXTERNAL AFFAIRS",
    "ministry of external affairs":                 "EXTERNAL AFFAIRS",

    # Labour and Employment
    "labour and employment":                        "LABOUR AND EMPLOYMENT",
    "labour":                                       "LABOUR AND EMPLOYMENT",
    "labor":                                        "LABOUR AND EMPLOYMENT",
    "employment":                                   "LABOUR AND EMPLOYMENT",
    "ministry of labour":                           "LABOUR AND EMPLOYMENT",

    # Information and Broadcasting
    "information and broadcasting":                 "INFORMATION AND BROADCASTING",
    "i&b":                                          "INFORMATION AND BROADCASTING",
    "media":                                        "INFORMATION AND BROADCASTING",
    "broadcasting":                                 "INFORMATION AND BROADCASTING",
    "doordarshan":                                  "INFORMATION AND BROADCASTING",
    "press":                                        "INFORMATION AND BROADCASTING",

    # Water Resources
    "water resources":                              "WATER RESOURCES",
    "water":                                        "WATER RESOURCES",
    "irrigation":                                   "WATER RESOURCES",
    "river development":                            "WATER RESOURCES",
    "water resources river development and ganga rejuvenation":
                                                    "WATER RESOURCES, RIVER DEVELOPMENT AND GANAGA REJUVENATION",
    "ganga":                                        "WATER RESOURCES, RIVER DEVELOPMENT AND GANAGA REJUVENATION",
    "namami gange":                                 "WATER RESOURCES, RIVER DEVELOPMENT AND GANAGA REJUVENATION",

    # Textiles
    "textiles":                                     "TEXTILES",
    "textile":                                      "TEXTILES",
    "handloom":                                     "TEXTILES",
    "garments":                                     "TEXTILES",

    # Social Justice and Empowerment
    "social justice and empowerment":               "SOCIAL JUSTICE AND EMPOWERMENT",
    "social justice":                               "SOCIAL JUSTICE AND EMPOWERMENT",
    "scheduled castes":                             "SOCIAL JUSTICE AND EMPOWERMENT",
    "dalits":                                       "SOCIAL JUSTICE AND EMPOWERMENT",
    "disability":                                   "SOCIAL JUSTICE AND EMPOWERMENT",

    # Chemicals and Fertilizers
    "chemicals and fertilizers":                    "CHEMICALS AND FERTILIZERS",
    "chemicals":                                    "CHEMICALS AND FERTILIZERS",
    "fertilizers":                                  "CHEMICALS AND FERTILIZERS",
    "fertilisers":                                  "CHEMICALS AND FERTILIZERS",
    "pharmaceuticals":                              "CHEMICALS AND FERTILIZERS",

    # Tourism
    "tourism":                                      "TOURISM",
    "ministry of tourism":                          "TOURISM",
    "tourism and culture":                          "TOURISM",

    # Coal
    "coal":                                         "COAL",
    "coal ministry":                                "COAL",
    "ministry of coal":                             "COAL",
    "coal and mines":                               "COAL",

    # Youth Affairs and Sports
    "youth affairs and sports":                     "YOUTH AFFAIRS AND SPORTS",
    "sports":                                       "YOUTH AFFAIRS AND SPORTS",
    "youth":                                        "YOUTH AFFAIRS AND SPORTS",
    "cricket":                                      "YOUTH AFFAIRS AND SPORTS",

    # MSMEs
    "micro small and medium enterprises":           "MICRO, SMALL AND MEDIUM ENTERPRISES",
    "msme":                                         "MICRO, SMALL AND MEDIUM ENTERPRISES",
    "msmes":                                        "MICRO, SMALL AND MEDIUM ENTERPRISES",
    "small industries":                             "MICRO, SMALL AND MEDIUM ENTERPRISES",
    "small and medium enterprises":                 "MICRO, SMALL AND MEDIUM ENTERPRISES",
    "small businesses":                             "MICRO, SMALL AND MEDIUM ENTERPRISES",

    # Personnel
    "personnel public grievances and pensions":     "PERSONNEL, PUBLIC GRIEVANCES AND PENSIONS",
    "personnel":                                    "PERSONNEL, PUBLIC GRIEVANCES AND PENSIONS",
    "dopt":                                         "PERSONNEL, PUBLIC GRIEVANCES AND PENSIONS",
    "civil services":                               "PERSONNEL, PUBLIC GRIEVANCES AND PENSIONS",
    "pensions":                                     "PERSONNEL, PUBLIC GRIEVANCES AND PENSIONS",

    # New and Renewable Energy
    "new and renewable energy":                     "NEW AND RENEWABLE ENERGY",
    "renewable energy":                             "NEW AND RENEWABLE ENERGY",
    "solar":                                        "NEW AND RENEWABLE ENERGY",
    "solar energy":                                 "NEW AND RENEWABLE ENERGY",
    "wind energy":                                  "NEW AND RENEWABLE ENERGY",
    "mnre":                                         "NEW AND RENEWABLE ENERGY",
    "non-conventional energy":                      "NEW AND RENEWABLE ENERGY",

    # Culture
    "culture":                                      "CULTURE",
    "ministry of culture":                          "CULTURE",
    "heritage":                                     "CULTURE",
    "asi":                                          "CULTURE",

    # Planning
    "planning":                                     "PLANNING",
    "planning commission":                          "PLANNING",
    "niti aayog":                                   "PLANNING",

    # Women and Child Development
    "women and child development":                  "WOMEN AND CHILD DEVELOPMENT",
    "women":                                        "WOMEN AND CHILD DEVELOPMENT",
    "child development":                            "WOMEN AND CHILD DEVELOPMENT",
    "wcd":                                          "WOMEN AND CHILD DEVELOPMENT",
    "anganwadi":                                    "WOMEN AND CHILD DEVELOPMENT",

    # Science and Technology
    "science and technology":                       "SCIENCE AND TECHNOLOGY",
    "science":                                      "SCIENCE AND TECHNOLOGY",
    "technology":                                   "SCIENCE AND TECHNOLOGY",
    "dst":                                          "SCIENCE AND TECHNOLOGY",
    "research":                                     "SCIENCE AND TECHNOLOGY",

    # Tribal Affairs
    "tribal affairs":                               "TRIBAL AFFAIRS",
    "tribal":                                       "TRIBAL AFFAIRS",
    "adivasi":                                      "TRIBAL AFFAIRS",
    "scheduled tribes":                             "TRIBAL AFFAIRS",

    # Heavy Industries
    "heavy industries and public enterprises":      "HEAVY INDUSTRIES AND PUBLIC ENTERPRISES",
    "heavy industries":                             "HEAVY INDUSTRIES AND PUBLIC ENTERPRISES",
    "public enterprises":                           "HEAVY INDUSTRIES AND PUBLIC ENTERPRISES",
    "psu":                                          "HEAVY INDUSTRIES AND PUBLIC ENTERPRISES",

    # Atomic Energy
    "atomic energy":                                "ATOMIC ENERGY",
    "nuclear":                                      "ATOMIC ENERGY",
    "nuclear energy":                               "ATOMIC ENERGY",
    "dae":                                          "ATOMIC ENERGY",

    # Steel
    "steel":                                        "STEEL",
    "ministry of steel":                            "STEEL",
    "iron and steel":                               "STEEL",

    # Shipping
    "shipping":                                     "SHIPPING",
    "ports":                                        "SHIPPING",
    "maritime":                                     "SHIPPING",
    "merchant navy":                                "SHIPPING",

    # Drinking Water and Sanitation
    "drinking water and sanitation":                "DRINKING WATER AND SANITATION",
    "drinking water":                               "DRINKING WATER AND SANITATION",
    "sanitation":                                   "DRINKING WATER AND SANITATION",
    "swachh bharat":                                "DRINKING WATER AND SANITATION",
    "clean water":                                  "DRINKING WATER AND SANITATION",

    # Mines
    "mines":                                        "MINES",
    "mining":                                       "MINES",
    "minerals":                                     "MINES",
    "ministry of mines":                            "MINES",

    # Food Processing
    "food processing industries":                   "FOOD PROCESSING INDUSTRIES",
    "food processing":                              "FOOD PROCESSING INDUSTRIES",

    # Space
    "space":                                        "SPACE",
    "isro":                                         "SPACE",
    "satellite":                                    "SPACE",

    # Earth Sciences
    "earth sciences":                               "EARTH SCIENCES",
    "meteorology":                                  "EARTH SCIENCES",
    "imd":                                          "EARTH SCIENCES",
    "weather":                                      "EARTH SCIENCES",

    # Minority Affairs
    "minority affairs":                             "MINORITY AFFAIRS",
    "minorities":                                   "MINORITY AFFAIRS",
    "minority":                                     "MINORITY AFFAIRS",

    # Corporate Affairs
    "corporate affairs":                            "CORPORATE AFFAIRS",
    "company affairs":                              "CORPORATE AFFAIRS",
    "mca":                                          "CORPORATE AFFAIRS",
    "companies":                                    "CORPORATE AFFAIRS",

    # Statistics
    "statistics and programme implementation":      "STATISTICS AND PROGRAMME IMPLEMENTATION",
    "statistics":                                   "STATISTICS AND PROGRAMME IMPLEMENTATION",
    "mospi":                                        "STATISTICS AND PROGRAMME IMPLEMENTATION",
    "census":                                       "STATISTICS AND PROGRAMME IMPLEMENTATION",

    # Panchayati Raj
    "panchayati raj":                               "PANCHAYATI RAJ",
    "panchayat":                                    "PANCHAYATI RAJ",
    "local governance":                             "PANCHAYATI RAJ",

    # Skill Development
    "skill development and entrepreneurship":       "SKILL DEVELOPMENT AND ENTREPRENEURSHIP",
    "skill development":                            "SKILL DEVELOPMENT AND ENTREPRENEURSHIP",
    "skills":                                       "SKILL DEVELOPMENT AND ENTREPRENEURSHIP",
    "vocational training":                          "SKILL DEVELOPMENT AND ENTREPRENEURSHIP",

    # AYUSH
    "ayush":                                        "AYUSH",
    "ayurveda":                                     "AYUSH",
    "yoga":                                         "AYUSH",
    "homeopathy":                                   "AYUSH",
    "traditional medicine":                         "AYUSH",

    # Overseas Indian Affairs
    "overseas indian affairs":                      "OVERSEAS INDIAN AFFAIRS",
    "nri":                                          "OVERSEAS INDIAN AFFAIRS",
    "diaspora":                                     "OVERSEAS INDIAN AFFAIRS",
    "pravasi bharatiya":                            "OVERSEAS INDIAN AFFAIRS",

    # Disinvestment
    "disinvestment":                                "DISINVESTMENT",
    "privatisation":                                "DISINVESTMENT",
    "privatization":                                "DISINVESTMENT",

    # Law and Justice
    "law and justice":                              "LAW AND JUSTICE",
    "law":                                          "LAW AND JUSTICE",
    "justice":                                      "LAW AND JUSTICE",
    "judiciary":                                    "LAW AND JUSTICE",
    "legal":                                        "LAW AND JUSTICE",
    "courts":                                       "LAW AND JUSTICE",

    # North East
    "development of north eastern region":          "DEVELOPMENT OF NORTH EASTERN REGION",
    "north east":                                   "DEVELOPMENT OF NORTH EASTERN REGION",
    "northeast":                                    "DEVELOPMENT OF NORTH EASTERN REGION",
    "doner":                                        "DEVELOPMENT OF NORTH EASTERN REGION",

    # Urban Employment and Poverty Alleviation
    "urban employment and poverty alleviation":     "URBAN EMPLOYMENT AND POVERTY ALLEVIATION",
    "urban poverty":                                "URBAN EMPLOYMENT AND POVERTY ALLEVIATION",
    "urban employment":                             "URBAN EMPLOYMENT AND POVERTY ALLEVIATION",

    # Ocean Development
    "ocean development":                            "OCEAN DEVELOPMENT",
    "ocean":                                        "OCEAN DEVELOPMENT",
    "deep sea":                                     "OCEAN DEVELOPMENT",

    # Prime Minister
    "prime minister":                               "PRIME MINISTER",
    "pmo":                                          "PRIME MINISTER",
    "prime minister's office":                      "PRIME MINISTER",

    # Parliamentary Affairs
    "parliamentary affairs":                        "PARLIAMENTARY AFFAIRS",
    "parliament":                                   "PARLIAMENTARY AFFAIRS",
}

# Frozenset of all valid canonical ministry values — used to reject unknown fallbacks
KNOWN_MINISTRIES: frozenset[str] = frozenset(MINISTRY_NORMALISATION.values())


def normalise_ministry(raw: str | None) -> str | None:
    """Normalise classifier ministry output to canonical ChromaDB stored values.

    Returns None if the value cannot be mapped to a known ministry — an unknown
    ministry filter would return zero ChromaDB results.
    """
    if not raw:
        return None
    key = raw.lower().strip()

    # Direct map lookup
    if key in MINISTRY_NORMALISATION:
        return MINISTRY_NORMALISATION[key]

    # Strip common prefixes then retry
    for prefix in ("ministry of ", "the ministry of ", "the "):
        if key.startswith(prefix):
            stripped = key[len(prefix):]
            if stripped in MINISTRY_NORMALISATION:
                return MINISTRY_NORMALISATION[stripped]

    # Last chance: if the raw value uppercased IS a known canonical name, accept it
    upper = raw.upper().strip()
    if upper in KNOWN_MINISTRIES:
        return upper

    # Unknown — do not pass to ChromaDB
    logger.warning("Unknown ministry %r — filter suppressed", raw)
    return None


STATE_MAP: dict[str, str] = {
    "tamilnadu":        "Tamil Nadu",
    "tamil nadu":       "Tamil Nadu",
    "up":               "Uttar Pradesh",
    "uttar pradesh":    "Uttar Pradesh",
    "ap":               "Andhra Pradesh",
    "andhra":           "Andhra Pradesh",
    "andhra pradesh":   "Andhra Pradesh",
    "mp":               "Madhya Pradesh",
    "madhya pradesh":   "Madhya Pradesh",
    "wb":               "West Bengal",
    "west bengal":      "West Bengal",
    "kerala":           "Kerala",
    "karnataka":        "Karnataka",
    "maharashtra":      "Maharashtra",
    "gujarat":          "Gujarat",
    "rajasthan":        "Rajasthan",
    "bihar":            "Bihar",
    "odisha":           "Odisha",
    "orissa":           "Odisha",
    "punjab":           "Punjab",
    "haryana":          "Haryana",
    "assam":            "Assam",
    "jharkhand":        "Jharkhand",
    "telangana":        "Telangana",
    "chhattisgarh":     "Chhattisgarh",
    "uttarakhand":      "Uttarakhand",
    "himachal pradesh": "Himachal Pradesh",
    "hp":               "Himachal Pradesh",
    "goa":              "Goa",
    "manipur":          "Manipur",
    "meghalaya":        "Meghalaya",
    "mizoram":          "Mizoram",
    "nagaland":         "Nagaland",
    "sikkim":           "Sikkim",
    "tripura":          "Tripura",
    "arunachal pradesh":"Arunachal Pradesh",
    "jammu and kashmir":"Jammu & Kashmir",
    "j&k":              "Jammu & Kashmir",
    "jk":               "Jammu & Kashmir",
    "delhi":            "Delhi",
    "new delhi":        "Delhi",
}

PARTY_MAP: dict[str, str] = {
    "bjp":                      "BJP",
    "bharatiya janata party":   "BJP",
    "congress":                 "INC",
    "inc":                      "INC",
    "indian national congress": "INC",
    "upa":                      "INC",
    "dmk":                      "DMK",
    "admk":                     "ADMK",
    "aiadmk":                   "ADMK",
    "ai admk":                  "ADMK",
    "trinamool":                "AITC",
    "tmc":                      "AITC",
    "aitc":                     "AITC",
    "sp":                       "SP",
    "samajwadi party":          "SP",
    "bsp":                      "BSP",
    "bahujan samaj party":      "BSP",
    "cpm":                      "CPM",
    "cpim":                     "CPM",
    "left":                     "CPM",
    "communist":                "CPM",
    "ncp":                      "NCP",
    "nationalist congress":     "NCP",
    "shiv sena":                "SS",
    "ss":                       "SS",
    "trs":                      "TRS",
    "telangana rashtra samithi":"TRS",
    "ysrcp":                    "YSRCP",
    "tdp":                      "TDP",
    "telugu desam":             "TDP",
    "jdu":                      "JDU",
    "janata dal united":        "JDU",
    "rjd":                      "RJD",
    "rashtriya janata dal":     "RJD",
    "bjd":                      "BJD",
    "biju janata dal":          "BJD",
    "aap":                      "AAP",
    "aam aadmi party":          "AAP",
    "rld":                      "RLD",
    "ind":                      "IND",
    "independent":              "IND",
}


def normalise_state(raw: str | None) -> str | None:
    """Normalise state name to title-case ChromaDB stored values."""
    if not raw:
        return None
    return STATE_MAP.get(raw.lower().strip(), raw.title().strip())


def normalise_party(raw: str | None) -> str | None:
    """Normalise party name to uppercase ChromaDB stored values.

    Returns None if multiple parties are mentioned (comma-separated) — a
    multi-party value never matches a single-party metadata field in ChromaDB.
    """
    if not raw:
        return None
    if "," in raw:
        logger.warning("Multiple parties in filter %r — suppressed", raw)
        return None
    return PARTY_MAP.get(raw.lower().strip(), raw.upper().strip())


CLASSIFICATION_PROMPT = """\
You are a query classifier for an Indian parliamentary Q&A retrieval system.
The corpus contains 298,000 Q&A pairs from Lok Sabha sessions 1999-2019,
covering all ministries.

Classify the query and extract any metadata filters.

Query types:
- temporal: asks about change over time ("has X changed", "over the years",
            "since 2014", "how has X evolved")
- factual: asks for specific information ("what is", "how many",
           "what did government say about X")
- comparative: compares across governments or time periods
               ("UPA vs BJP", "before and after 2014")
- exploratory: broad open-ended ("what has Parliament discussed about X",
               "tell me about X")

Filters to extract (use null if not specified):
- ministry: exact ministry name if mentioned
- lok_sabha_number: "13", "14", "15", or "16" if specific term mentioned
- date_from: YYYY-MM-DD if start date mentioned
- date_to: YYYY-MM-DD if end date mentioned
- state: Indian state name if mentioned (e.g. "Tamil Nadu", "Bihar", "Kerala")
- party: single political party if the query filters to ONE party (e.g. "what did BJP MPs ask");
          set to null when comparing parties ("UPA vs BJP") — do not list multiple parties

Respond with valid JSON only. No preamble. No markdown.

{{
  "query_type": "...",
  "filters": {{
    "ministry": null,
    "lok_sabha_number": null,
    "date_from": null,
    "date_to": null,
    "state": null,
    "party": null
  }},
  "reasoning": "one sentence"
}}

Query: {query}\
"""


async def call_gemini_flash_lite(prompt: str) -> str:
    """Call Gemini 2.5 Flash-Lite and return raw text response."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY not set in .env")
    client   = genai.Client(api_key=api_key)
    response = await client.aio.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
    )
    return response.text


async def call_groq_classify(prompt: str) -> str:
    """Call Groq llama-3.3-70b with the same prompt and return raw text response."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY not set in .env")
    client = AsyncGroq(api_key=api_key)
    response = await client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
    )
    return response.choices[0].message.content


def parse_classification_json(raw: str) -> dict:
    """Parse and validate the JSON classification response from an LLM."""
    text = raw.strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[-1]
        text = text.rsplit("```", 1)[0]

    data = json.loads(text.strip())

    query_type = data.get("query_type", "exploratory")
    if query_type not in {"temporal", "factual", "comparative", "exploratory"}:
        logger.warning("Unexpected query_type %r — defaulting to exploratory", query_type)
        query_type = "exploratory"

    return {
        "query_type": query_type,
        "filters":    data.get("filters") or {},
        "reasoning":  str(data.get("reasoning", "")),
    }


def normalise_filters(raw: dict) -> dict:
    """Normalise filter dict: canonicalise all filter values, keep only known keys."""
    return {
        "ministry":         normalise_ministry(raw.get("ministry")),
        "lok_sabha_number": raw.get("lok_sabha_number") or None,
        "date_from":        raw.get("date_from") or None,
        "date_to":          raw.get("date_to") or None,
        "state":            normalise_state(raw.get("state")),
        "party":            normalise_party(raw.get("party")),
    }


async def classify_query(state: GraphState) -> GraphState:
    """Classify query type and extract filters using Gemini, fallback to Groq."""
    prompt = CLASSIFICATION_PROMPT.format(query=state["query"])

    try:
        raw = await call_groq_classify(prompt)
        classification_llm = "groq-llama-3.3-70b"
    except Exception as e:
        logger.warning("Groq classify failed (%s: %s) — falling back to Gemini",
                       type(e).__name__, str(e)[:100])
        raw = await call_gemini_flash_lite(prompt)
        classification_llm = "gemini-2.5-flash-lite"

    parsed  = parse_classification_json(raw)
    filters = normalise_filters(parsed["filters"])

    logger.debug("Classified as %r filters=%r via %s", parsed["query_type"], filters, classification_llm)

    return {
        **state,
        "query_type":               parsed["query_type"],
        "filters":                  filters,
        "classification_reasoning": parsed["reasoning"],
        "classification_llm":       classification_llm,
    }
