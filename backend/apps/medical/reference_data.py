"""Curated biomarker reference dataset (educational).

Ranges are typical adult reference intervals compiled for EDUCATIONAL purposes;
real laboratories publish their own intervals, which MediScan prefers when they
are printed on the uploaded report. Knowledge snippets are original plain-language
summaries written for this project; each links to the MedlinePlus (U.S. National
Library of Medicine) page a reader can consult for authoritative information.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RangeSpec:
    sex: str  # "any" | "male" | "female"
    low: float | None
    high: float | None


@dataclass(frozen=True)
class ConversionSpec:
    unit: str  # normalised unit string (see apps.medical.units)
    factor: float
    offset: float = 0.0  # canonical = value * factor + offset


@dataclass(frozen=True)
class BiomarkerSpec:
    code: str
    name: str
    category: str
    unit: str
    aliases: tuple[str, ...]
    ranges: tuple[RangeSpec, ...]
    about: str
    low: str
    high: str
    source_url: str
    conversions: tuple[ConversionSpec, ...] = ()
    critical_low: float | None = None
    critical_high: float | None = None
    names_i18n: dict[str, str] = field(default_factory=dict)


MEDLINEPLUS = "https://medlineplus.gov/lab-tests/"
SOURCE_NAME = "MedlinePlus (U.S. National Library of Medicine) - curated summary"

BIOMARKERS: tuple[BiomarkerSpec, ...] = (
    BiomarkerSpec(
        code="hemoglobin",
        name="Hemoglobin",
        category="Complete blood count",
        unit="g/dL",
        aliases=("hb", "hgb", "haemoglobin", "hemoglobin", "hemoglobin (hb)"),
        ranges=(RangeSpec("male", 13.5, 17.5), RangeSpec("female", 12.0, 15.5)),
        conversions=(ConversionSpec("g/L", 0.1), ConversionSpec("mmol/L", 1.611)),
        critical_low=7.0,
        critical_high=20.0,
        about="Hemoglobin is the iron-containing protein in red blood cells that carries oxygen "
        "from the lungs to the rest of the body.",
        low="A hemoglobin level below the reference range is often described as anemia. It can "
        "be related to many things, such as low iron, vitamin B12 or folate, blood loss, "
        "pregnancy or long-term health conditions, so a clinician looks at it together with "
        "other blood count values.",
        high="A hemoglobin level above the reference range can be seen with dehydration, "
        "smoking, living at high altitude, or conditions where the body makes extra red "
        "blood cells. Repeat testing and context help a clinician interpret it.",
        source_url=MEDLINEPLUS + "hemoglobin-test/",
        names_i18n={"hi": "हीमोग्लोबिन", "es": "Hemoglobina"},
    ),
    BiomarkerSpec(
        code="hematocrit",
        name="Hematocrit",
        category="Complete blood count",
        unit="%",
        aliases=("hct", "pcv", "packed cell volume", "haematocrit", "hematocrit"),
        ranges=(RangeSpec("male", 41.0, 53.0), RangeSpec("female", 36.0, 46.0)),
        conversions=(ConversionSpec("L/L", 100.0),),
        about="Hematocrit is the percentage of your blood volume made up of red blood cells.",
        low="A low hematocrit usually moves together with low hemoglobin and can reflect anemia "
        "from many possible causes, including nutritional factors or blood loss.",
        high="A high hematocrit can occur with dehydration or when the body produces more red "
        "blood cells, for example at high altitude or in people who smoke.",
        source_url=MEDLINEPLUS + "hematocrit-test/",
        names_i18n={"hi": "हीमैटोक्रिट", "es": "Hematocrito"},
    ),
    BiomarkerSpec(
        code="rbc",
        name="Red Blood Cell Count",
        category="Complete blood count",
        unit="10^6/µL",
        aliases=(
            "rbc",
            "rbc count",
            "red blood cell count",
            "red blood cells",
            "erythrocytes",
            "total rbc",
            "red cell count",
            "erythrocyte count",
        ),
        ranges=(RangeSpec("male", 4.5, 5.9), RangeSpec("female", 4.1, 5.1)),
        conversions=(ConversionSpec("10^12/L", 1.0),),
        about="The red blood cell (RBC) count is the number of red blood cells in a sample of "
        "blood. Red cells carry oxygen around the body.",
        low="A low RBC count can be part of anemia and may relate to nutrition, blood loss, "
        "bone marrow activity or chronic illness.",
        high="A high RBC count may be related to dehydration, smoking, high altitude, or "
        "conditions in which the body makes too many red cells.",
        source_url=MEDLINEPLUS + "red-blood-cell-rbc-count/",
        names_i18n={"hi": "लाल रक्त कोशिका गणना", "es": "Recuento de glóbulos rojos"},
    ),
    BiomarkerSpec(
        code="wbc",
        name="White Blood Cell Count",
        category="Complete blood count",
        unit="10^3/µL",
        aliases=(
            "wbc",
            "wbc count",
            "white blood cell count",
            "white blood cells",
            "total leucocyte count",
            "total leukocyte count",
            "tlc",
            "leukocytes",
            "total wbc count",
            "leucocytes",
        ),
        ranges=(RangeSpec("any", 4.0, 11.0),),
        conversions=(ConversionSpec("10^9/L", 1.0), ConversionSpec("/µL", 0.001)),
        critical_low=2.0,
        critical_high=30.0,
        about="White blood cells are part of the immune system and help the body fight "
        "infection. The WBC count measures how many are in your blood.",
        low="A low WBC count can follow some viral infections, certain medicines, or conditions "
        "affecting the bone marrow or immune system. Mildly low values can also be normal "
        "for some people.",
        high="A high WBC count often reflects the body responding to infection or inflammation, "
        "and can also rise with stress, exercise, smoking or some medicines.",
        source_url=MEDLINEPLUS + "white-blood-count-wbc/",
        names_i18n={"hi": "श्वेत रक्त कोशिका गणना", "es": "Recuento de glóbulos blancos"},
    ),
    BiomarkerSpec(
        code="platelets",
        name="Platelet Count",
        category="Complete blood count",
        unit="10^3/µL",
        aliases=("platelets", "platelet count", "plt", "thrombocytes", "platelet"),
        ranges=(RangeSpec("any", 150.0, 450.0),),
        conversions=(
            ConversionSpec("10^9/L", 1.0),
            ConversionSpec("lakh/µL", 100.0),
            ConversionSpec("/µL", 0.001),
        ),
        critical_low=50.0,
        critical_high=1000.0,
        about="Platelets are small cell fragments that help blood clot.",
        low="A low platelet count can be linked to infections, some medicines, immune "
        "conditions or bone marrow and liver factors. A clinician decides whether it needs "
        "follow-up.",
        high="A high platelet count can occur temporarily after infection, inflammation, "
        "surgery or iron deficiency, and less commonly with bone marrow conditions.",
        source_url=MEDLINEPLUS + "platelet-tests/",
        names_i18n={"hi": "प्लेटलेट गणना", "es": "Recuento de plaquetas"},
    ),
    BiomarkerSpec(
        code="mcv",
        name="Mean Corpuscular Volume",
        category="Complete blood count",
        unit="fL",
        aliases=("mcv", "mean corpuscular volume", "mean cell volume"),
        ranges=(RangeSpec("any", 80.0, 100.0),),
        about="MCV is the average size of your red blood cells.",
        low="Smaller-than-usual red cells (low MCV) are commonly associated with low iron stores "
        "or inherited differences in hemoglobin.",
        high="Larger-than-usual red cells (high MCV) can be associated with low vitamin B12 or "
        "folate, alcohol use, thyroid or liver factors.",
        source_url=MEDLINEPLUS + "rbc-indices/",
        names_i18n={"hi": "औसत कणिका आयतन", "es": "Volumen corpuscular medio"},
    ),
    BiomarkerSpec(
        code="glucose_fasting",
        name="Fasting Glucose",
        category="Metabolic",
        unit="mg/dL",
        aliases=(
            "fasting glucose",
            "fasting blood sugar",
            "fbs",
            "glucose fasting",
            "fasting plasma glucose",
            "fpg",
            "glucose",
            "blood glucose fasting",
            "glucose (fasting)",
            "blood sugar fasting",
            "plasma glucose fasting",
        ),
        ranges=(RangeSpec("any", 70.0, 99.0),),
        conversions=(ConversionSpec("mmol/L", 18.016),),
        critical_low=54.0,
        critical_high=400.0,
        about="Fasting glucose measures the amount of sugar (glucose) in your blood after not "
        "eating for at least 8 hours. Glucose is the body's main energy source.",
        low="A low fasting glucose can happen with prolonged fasting, intense exercise, some "
        "medicines, or hormonal factors. Symptoms such as shakiness are worth mentioning to "
        "a clinician.",
        high="A fasting glucose above the reference range can be influenced by not fasting "
        "fully, stress, illness or some medicines, and is one of the values clinicians use "
        "when assessing how the body handles sugar. One result alone is not a diagnosis.",
        source_url=MEDLINEPLUS + "blood-glucose-test/",
        names_i18n={"hi": "उपवास ग्लूकोज़", "es": "Glucosa en ayunas"},
    ),
    BiomarkerSpec(
        code="hba1c",
        name="Hemoglobin A1c",
        category="Metabolic",
        unit="%",
        aliases=(
            "hba1c",
            "hemoglobin a1c",
            "glycated hemoglobin",
            "glycosylated hemoglobin",
            "a1c",
            "glycated haemoglobin",
            "hb a1c",
        ),
        ranges=(RangeSpec("any", 4.0, 5.6),),
        conversions=(ConversionSpec("mmol/mol", 0.09148, 2.152),),
        about="HbA1c reflects your average blood sugar level over roughly the past two to three "
        "months, by measuring how much hemoglobin has glucose attached.",
        low="A low HbA1c is uncommon and can be affected by conditions that shorten red blood "
        "cell lifespan, recent blood loss or transfusion.",
        high="An HbA1c above the reference range suggests average blood sugar has been higher "
        "than typical over recent months. Clinicians interpret it alongside other tests and "
        "personal history.",
        source_url=MEDLINEPLUS + "hemoglobin-a1c-hba1c-test/",
        names_i18n={"hi": "एचबीए1सी", "es": "Hemoglobina A1c"},
    ),
    BiomarkerSpec(
        code="total_cholesterol",
        name="Total Cholesterol",
        category="Lipid panel",
        unit="mg/dL",
        aliases=(
            "total cholesterol",
            "cholesterol",
            "cholesterol total",
            "serum cholesterol",
            "chol",
            "cholesterol, total",
        ),
        ranges=(RangeSpec("any", None, 199.0),),
        conversions=(ConversionSpec("mmol/L", 38.67),),
        about="Total cholesterol is the overall amount of cholesterol, a waxy fat-like substance, "
        "carried in your blood.",
        low="Very low cholesterol is uncommon and may relate to nutrition, thyroid or liver "
        "factors.",
        high="Total cholesterol above the desirable level is influenced by diet, activity, "
        "genetics, weight and other health conditions. Clinicians look at it together with "
        "LDL, HDL and overall heart-health risk factors.",
        source_url=MEDLINEPLUS + "cholesterol-levels/",
        names_i18n={"hi": "कुल कोलेस्ट्रॉल", "es": "Colesterol total"},
    ),
    BiomarkerSpec(
        code="ldl",
        name="LDL Cholesterol",
        category="Lipid panel",
        unit="mg/dL",
        aliases=(
            "ldl",
            "ldl cholesterol",
            "ldl-c",
            "low density lipoprotein",
            "ldl cholesterol direct",
            "ldl-cholesterol",
            "ldl (calculated)",
        ),
        ranges=(RangeSpec("any", None, 99.0),),
        conversions=(ConversionSpec("mmol/L", 38.67),),
        about="LDL is often called 'bad' cholesterol because higher levels can contribute to "
        "build-up in the arteries.",
        low="Low LDL is generally not a concern on its own.",
        high="LDL above the optimal level is affected by diet, physical activity, genetics and "
        "other factors. What counts as a target depends on a person's overall "
        "cardiovascular risk, which a clinician assesses.",
        source_url=MEDLINEPLUS + "cholesterol-levels/",
        names_i18n={"hi": "एलडीएल कोलेस्ट्रॉल", "es": "Colesterol LDL"},
    ),
    BiomarkerSpec(
        code="hdl",
        name="HDL Cholesterol",
        category="Lipid panel",
        unit="mg/dL",
        aliases=(
            "hdl",
            "hdl cholesterol",
            "hdl-c",
            "high density lipoprotein",
            "hdl-cholesterol",
            "hdl cholesterol direct",
        ),
        ranges=(RangeSpec("male", 40.0, None), RangeSpec("female", 50.0, None)),
        conversions=(ConversionSpec("mmol/L", 38.67),),
        about="HDL is often called 'good' cholesterol because it helps carry cholesterol away "
        "from the arteries to the liver.",
        low="A low HDL can be associated with low physical activity, smoking, genetics and "
        "other metabolic factors.",
        high="Higher HDL is usually considered favourable, although very high levels are "
        "interpreted in context.",
        source_url=MEDLINEPLUS + "hdl-good-cholesterol/",
        names_i18n={"hi": "एचडीएल कोलेस्ट्रॉल", "es": "Colesterol HDL"},
    ),
    BiomarkerSpec(
        code="triglycerides",
        name="Triglycerides",
        category="Lipid panel",
        unit="mg/dL",
        aliases=("triglycerides", "triglyceride", "tg", "trigs", "serum triglycerides"),
        ranges=(RangeSpec("any", None, 149.0),),
        conversions=(ConversionSpec("mmol/L", 88.57),),
        about="Triglycerides are a type of fat in the blood that the body uses for energy.",
        low="Low triglycerides are not usually a concern.",
        high="Triglycerides can rise after a recent meal, with alcohol, certain diets, low "
        "activity, or some health conditions and medicines. Testing after fasting gives "
        "the most comparable result.",
        source_url=MEDLINEPLUS + "triglycerides-test/",
        names_i18n={"hi": "ट्राइग्लिसराइड्स", "es": "Triglicéridos"},
    ),
    BiomarkerSpec(
        code="creatinine",
        name="Creatinine",
        category="Kidney function",
        unit="mg/dL",
        aliases=(
            "creatinine",
            "serum creatinine",
            "s. creatinine",
            "s creatinine",
            "creat",
            "creatinine serum",
            "creatinine, serum",
        ),
        ranges=(RangeSpec("male", 0.74, 1.35), RangeSpec("female", 0.59, 1.04)),
        conversions=(ConversionSpec("µmol/L", 0.01131),),
        about="Creatinine is a waste product from normal muscle activity that the kidneys filter "
        "out of the blood. It is used to estimate kidney function.",
        low="Low creatinine is often related to lower muscle mass and is rarely a concern on its "
        "own.",
        high="Creatinine above the reference range can be influenced by dehydration, high "
        "muscle mass, intense exercise, some medicines or reduced kidney filtering. "
        "Clinicians often repeat it and calculate eGFR.",
        source_url=MEDLINEPLUS + "creatinine-test/",
        names_i18n={"hi": "क्रिएटिनिन", "es": "Creatinina"},
    ),
    BiomarkerSpec(
        code="bun",
        name="Blood Urea Nitrogen",
        category="Kidney function",
        unit="mg/dL",
        aliases=("bun", "blood urea nitrogen", "urea nitrogen", "bun (urea nitrogen)"),
        ranges=(RangeSpec("any", 7.0, 20.0),),
        conversions=(ConversionSpec("mmol/L", 2.801),),
        about="BUN measures the amount of nitrogen from urea, a waste product the liver makes "
        "when breaking down protein, which the kidneys remove.",
        low="A low BUN can be related to a low-protein diet, overhydration or liver factors.",
        high="A high BUN can be influenced by dehydration, a high-protein diet, some medicines "
        "or how well the kidneys are filtering.",
        source_url=MEDLINEPLUS + "bun-blood-urea-nitrogen/",
        names_i18n={"hi": "रक्त यूरिया नाइट्रोजन", "es": "Nitrógeno ureico en sangre"},
    ),
    BiomarkerSpec(
        code="alt",
        name="Alanine Aminotransferase (ALT)",
        category="Liver function",
        unit="U/L",
        aliases=(
            "alt",
            "sgpt",
            "alanine aminotransferase",
            "alt (sgpt)",
            "sgpt (alt)",
            "alanine transaminase",
        ),
        ranges=(RangeSpec("any", 7.0, 56.0),),
        conversions=(ConversionSpec("µkat/L", 60.0),),
        about="ALT is an enzyme found mostly in the liver. When liver cells are irritated or "
        "damaged, more ALT can be released into the blood.",
        low="Low ALT values are generally not considered a concern.",
        high="ALT above the reference range can be influenced by recent strenuous exercise, "
        "alcohol, some medicines and supplements, fatty liver or other liver conditions.",
        source_url=MEDLINEPLUS + "alt-blood-test/",
        names_i18n={"hi": "एएलटी (एसजीपीटी)", "es": "ALT (alanina aminotransferasa)"},
    ),
    BiomarkerSpec(
        code="ast",
        name="Aspartate Aminotransferase (AST)",
        category="Liver function",
        unit="U/L",
        aliases=(
            "ast",
            "sgot",
            "aspartate aminotransferase",
            "ast (sgot)",
            "sgot (ast)",
            "aspartate transaminase",
        ),
        ranges=(RangeSpec("any", 10.0, 40.0),),
        conversions=(ConversionSpec("µkat/L", 60.0),),
        about="AST is an enzyme found in the liver, heart and muscles.",
        low="Low AST values are generally not considered a concern.",
        high="AST above the reference range can come from the liver or from muscles, for "
        "example after intense exercise, and is interpreted together with ALT.",
        source_url=MEDLINEPLUS + "ast-test/",
        names_i18n={"hi": "एएसटी (एसजीओटी)", "es": "AST (aspartato aminotransferasa)"},
    ),
    BiomarkerSpec(
        code="bilirubin_total",
        name="Total Bilirubin",
        category="Liver function",
        unit="mg/dL",
        aliases=(
            "total bilirubin",
            "bilirubin",
            "bilirubin total",
            "t. bilirubin",
            "serum bilirubin total",
            "bilirubin, total",
            "t bilirubin",
        ),
        ranges=(RangeSpec("any", 0.1, 1.2),),
        conversions=(ConversionSpec("µmol/L", 0.05848),),
        about="Bilirubin is a yellowish substance made when the body breaks down old red blood "
        "cells. The liver processes it so it can leave the body.",
        low="Low bilirubin is generally not a concern.",
        high="Bilirubin above the reference range can relate to faster red-cell breakdown, how "
        "the liver processes bilirubin (including common harmless inherited variations), or "
        "the bile ducts.",
        source_url=MEDLINEPLUS + "bilirubin-blood-test/",
        names_i18n={"hi": "कुल बिलीरुबिन", "es": "Bilirrubina total"},
    ),
    BiomarkerSpec(
        code="tsh",
        name="Thyroid Stimulating Hormone (TSH)",
        category="Thyroid",
        unit="mIU/L",
        aliases=(
            "tsh",
            "thyroid stimulating hormone",
            "thyrotropin",
            "tsh ultrasensitive",
            "tsh (ultrasensitive)",
            "s. tsh",
            "tsh 3rd generation",
        ),
        ranges=(RangeSpec("any", 0.4, 4.0),),
        about="TSH is a hormone from the pituitary gland that tells the thyroid gland how much "
        "thyroid hormone to make.",
        low="A low TSH can occur when thyroid hormone levels are high, with some medicines, or "
        "during illness. Clinicians usually check thyroid hormones (such as free T4) as well.",
        high="A high TSH can occur when the thyroid is underactive, and can also be affected by "
        "recovery from illness, some medicines or timing of the test.",
        source_url=MEDLINEPLUS + "tsh-thyroid-stimulating-hormone-test/",
        names_i18n={
            "hi": "थायरॉयड उत्तेजक हार्मोन (टीएसएच)",
            "es": "Hormona estimulante de la tiroides (TSH)",
        },
    ),
    BiomarkerSpec(
        code="vitamin_d",
        name="Vitamin D (25-OH)",
        category="Vitamins",
        unit="ng/mL",
        aliases=(
            "vitamin d",
            "25-oh vitamin d",
            "25-hydroxy vitamin d",
            "vitamin d total",
            "vit d",
            "25(oh)d",
            "vitamin d (25-oh)",
            "25 oh vitamin d",
            "vitamin d, 25-hydroxy",
            "vitamin d3",
        ),
        ranges=(RangeSpec("any", 30.0, 100.0),),
        conversions=(ConversionSpec("nmol/L", 0.4006),),
        about="The 25-hydroxy vitamin D test is the usual way to check vitamin D status. Vitamin "
        "D helps the body absorb calcium and supports bone health.",
        low="Low vitamin D is common and can relate to limited sun exposure, diet, darker skin, "
        "season, body weight and some medical conditions.",
        high="High vitamin D usually comes from taking large amounts of supplements over time.",
        source_url=MEDLINEPLUS + "vitamin-d-test/",
        names_i18n={"hi": "विटामिन डी", "es": "Vitamina D"},
    ),
    BiomarkerSpec(
        code="vitamin_b12",
        name="Vitamin B12",
        category="Vitamins",
        unit="pg/mL",
        aliases=("vitamin b12", "b12", "cobalamin", "vit b12", "vitamin b-12", "serum b12"),
        ranges=(RangeSpec("any", 200.0, 900.0),),
        conversions=(ConversionSpec("pmol/L", 1.355),),
        about="Vitamin B12 is needed to make red blood cells and keep nerves healthy.",
        low="Low B12 can relate to diet (for example a vegan diet without supplements), problems "
        "absorbing B12, or some long-term medicines.",
        high="High B12 often reflects recent supplements or injections, and is occasionally "
        "seen with liver or other conditions.",
        source_url=MEDLINEPLUS + "vitamin-b-test/",
        names_i18n={"hi": "विटामिन बी12", "es": "Vitamina B12"},
    ),
    BiomarkerSpec(
        code="sodium",
        name="Sodium",
        category="Electrolytes",
        unit="mmol/L",
        aliases=("sodium", "na", "serum sodium", "na+", "sodium (na)", "s. sodium"),
        ranges=(RangeSpec("any", 135.0, 145.0),),
        conversions=(ConversionSpec("mEq/L", 1.0),),
        critical_low=125.0,
        critical_high=155.0,
        about="Sodium is an electrolyte that helps control fluid balance, nerves and muscles.",
        low="Low sodium can relate to drinking a lot of water, some medicines, vomiting or "
        "diarrhoea, or hormonal, heart, kidney or liver factors.",
        high="High sodium most often reflects not drinking enough fluid or losing water, for "
        "example through sweating or illness.",
        source_url=MEDLINEPLUS + "sodium-blood-test/",
        names_i18n={"hi": "सोडियम", "es": "Sodio"},
    ),
    BiomarkerSpec(
        code="potassium",
        name="Potassium",
        category="Electrolytes",
        unit="mmol/L",
        aliases=("potassium", "k", "serum potassium", "k+", "potassium (k)", "s. potassium"),
        ranges=(RangeSpec("any", 3.5, 5.1),),
        conversions=(ConversionSpec("mEq/L", 1.0),),
        critical_low=3.0,
        critical_high=6.0,
        about="Potassium is an electrolyte important for heart rhythm, nerves and muscles.",
        low="Low potassium can follow vomiting, diarrhoea, heavy sweating or some medicines such "
        "as certain diuretics.",
        high="High potassium can be caused by the sample itself (blood cells breaking during "
        "collection), some medicines, or kidney factors. Clinicians often repeat the test.",
        source_url=MEDLINEPLUS + "potassium-blood-test/",
        names_i18n={"hi": "पोटैशियम", "es": "Potasio"},
    ),
    BiomarkerSpec(
        code="calcium",
        name="Calcium",
        category="Electrolytes",
        unit="mg/dL",
        aliases=(
            "calcium",
            "serum calcium",
            "ca",
            "total calcium",
            "calcium total",
            "calcium, total",
            "s. calcium",
        ),
        ranges=(RangeSpec("any", 8.6, 10.3),),
        conversions=(ConversionSpec("mmol/L", 4.008),),
        about="Calcium is a mineral needed for bones, muscles, nerves and the heart.",
        low="Low calcium can relate to low albumin (a blood protein), low vitamin D, magnesium, "
        "or parathyroid and kidney factors.",
        high="High calcium can relate to the parathyroid glands, high vitamin D intake, some "
        "medicines or other conditions.",
        source_url=MEDLINEPLUS + "calcium-blood-test/",
        names_i18n={"hi": "कैल्शियम", "es": "Calcio"},
    ),
    BiomarkerSpec(
        code="ferritin",
        name="Ferritin",
        category="Iron studies",
        unit="ng/mL",
        aliases=("ferritin", "serum ferritin", "s. ferritin"),
        ranges=(RangeSpec("male", 24.0, 336.0), RangeSpec("female", 11.0, 307.0)),
        conversions=(ConversionSpec("µg/L", 1.0),),
        about="Ferritin is a protein that stores iron. The blood level reflects how much iron "
        "the body has in reserve.",
        low="Low ferritin is a common sign of low iron stores, which can relate to diet, blood "
        "loss (including heavy periods) or absorption problems.",
        high="Ferritin can rise with inflammation, infection, liver factors or iron overload, so "
        "it is interpreted with other iron tests.",
        source_url=MEDLINEPLUS + "ferritin-blood-test/",
        names_i18n={"hi": "फेरिटिन", "es": "Ferritina"},
    ),
    BiomarkerSpec(
        code="uric_acid",
        name="Uric Acid",
        category="Metabolic",
        unit="mg/dL",
        aliases=("uric acid", "serum uric acid", "urate", "s. uric acid", "uric acid serum"),
        ranges=(RangeSpec("male", 3.4, 7.0), RangeSpec("female", 2.4, 6.0)),
        conversions=(ConversionSpec("µmol/L", 0.01681),),
        about="Uric acid is a waste product made when the body breaks down purines, found in "
        "some foods and drinks and in the body's own cells.",
        low="Low uric acid is uncommon and rarely a concern on its own.",
        high="High uric acid can be influenced by diet (for example red meat, seafood, alcohol "
        "or sugary drinks), dehydration, some medicines or kidney factors.",
        source_url=MEDLINEPLUS + "uric-acid-test/",
        names_i18n={"hi": "यूरिक एसिड", "es": "Ácido úrico"},
    ),
)

GENERAL_KNOWLEDGE: tuple[tuple[str, str, str], ...] = (
    (
        "Understanding reference ranges",
        "A reference range is the set of values that about 95 out of 100 healthy people fall "
        "into, so a result slightly outside the range can still be normal for you. Ranges also "
        "differ between laboratories and by age, sex and pregnancy.",
        MEDLINEPLUS + "how-to-understand-your-lab-results/",
    ),
    (
        "Why lab results can vary",
        "Many things can change a lab result without any illness, including food and drink, "
        "fasting, hydration, exercise, time of day, menstrual cycle, medicines and supplements, "
        "and how the sample was collected and handled.",
        MEDLINEPLUS + "how-to-understand-your-lab-results/",
    ),
    (
        "Talking to your clinician about results",
        "Lab tests are one piece of the picture. A clinician interprets results together with "
        "your symptoms, history and examination, and may repeat a test or order others before "
        "drawing any conclusion.",
        MEDLINEPLUS + "how-to-understand-your-lab-results/",
    ),
)
