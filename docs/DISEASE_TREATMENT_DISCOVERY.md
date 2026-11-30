# Disease Detection: Fertilizer and Spray Advice — Design & Current Implementation

**Status:** Core backend advice, pesticide safety filtering, and bilingual disease advice UI are **implemented** (with spray ingredients shown/withheld according to `AGROGUARD_DISEASE_ADVICE_UNREVIEWED_SPRAYS`). Items marked **VERIFY** still require sign-off from a Myanmar agronomist or the Plant Protection Division (PPD) before populating `disease_advice_reviews.json` as reviewed.

---

## 1. What the disease model classifies

Across the 5 trained group models (`plant_disease_detection/trained_models/*/class_names.json`, 25 crops), there are **86 classes** total:
- **62** disease and pest classes
- **4** fruit/condition grading classes (`Pepper_Fruit`, `Tomato_Fruit_Ripe`, `Tomato_Fruit_Unripe`, `Tomato_Fruit_Reject`)
- **15** healthy classes
- **5** `Not_A_Plant` background rejection classes

Breakdown by cause across the 66 non-healthy/non-background classes:

| Cause | Classes | What chemicals can do |
| --- | --- | --- |
| Fungus or oomycete (blast, rusts, leaf spots, mildews, blights) | 36 | Fungicides work, but timing matters, and cultural steps come first |
| Virus (tungro, mosaics, leaf curl, yellow leaf, ringspot, brown streak) | 11 | **No chemical cures a virus.** Only the insect carrying it can be controlled, plus removing sick plants and clean planting material |
| Bacteria (bacterial blight, canker, bacterial spot) | 7 | Fungicides do not work on bacteria. Copper gives partial protection at best; cultural steps and resistant varieties matter most |
| Algae (tea and durian algal leaf spot, tea red leaf spot) | 3 | Mostly cultural; copper is the usual protectant (**VERIFY**) |
| Insect or mite (spider mites, gall midge, cutting weevil) | 4 | Insecticide or miticide, or biological control |
| Not a disease / fruit grading | 5 | None (`Tomato_Fruit_Reject`, `Tomato_Fruit_Ripe`, `Tomato_Fruit_Unripe`, `Pepper_Fruit`, bud/root drop) |

**Design principle:** The visual model detects plant diseases, **not nutrient deficiency**. Nutrition guidance only explains how fertilization habits raise or reduce susceptibility to the detected disease (for example, avoiding excess nitrogen during Rice Blast), never claiming a photo proves a nutrient shortage.

---

## 2. How the implemented system separates classification vs. management advice

1. **Image classification (`plant_disease_detection/` on `:8001`):**
   - `app/ml/disease_data.py` provides per-pathogen-type summaries (symptoms, causes, general treatment/prevention) for the initial scan response.
2. **Disease management & decision rules (`backend/agroguard/` on `:8000`):**
   - [`app/data/disease_management.json`](../backend/agroguard/app/data/disease_management.json): Structured English & Burmese management rows for **62 disease classes** (cultural clean-up steps first, nutrition advice, spray kinds/timing, safety checklist).
   - [`app/data/disease_decisions.json`](../backend/agroguard/app/data/disease_decisions.json) + [`app/services/decision_engine.py`](../backend/agroguard/app/services/decision_engine.py): Maps 63 disease/pest classes to explicit spray/fertilizer decisions (with fixed "no action" responses for healthy, `Not_A_Plant`, and the 4 fruit-grading classes).
   - [`app/data/myanmar_banned_restricted.csv`](../backend/agroguard/app/data/myanmar_banned_restricted.csv) + [`app/services/pesticide_rules.py`](../backend/agroguard/app/services/pesticide_rules.py): Strips any active ingredient matching Myanmar's banned/restricted lists before returning advice.
   - [`app/data/disease_advice_reviews.json`](../backend/agroguard/app/data/disease_advice_reviews.json): Tracks agronomist sign-off metadata (currently `{}`).
   - [`app/api/v1/endpoints/disease_advice.py`](../backend/agroguard/app/api/v1/endpoints/disease_advice.py): Serves `GET /api/v1/disease-advice` and `GET /api/v1/disease-decision`, rendered in the UI by [`apps/agroguard-web/src/components/DiseaseAdvice.jsx`](../apps/agroguard-web/src/components/DiseaseAdvice.jsx).
   - Automated tests: `backend/agroguard/tests/test_disease_advice.py` and `backend/agroguard/tests/test_pesticide_rules.py`.

---

## 3. Fertilizer types (general agronomy; **VERIFY** local products and rates)

| Group | Common forms | Role | Disease link |
| --- | --- | --- | --- |
| Nitrogen (N) | urea, ammonium sulfate, manure | leaf growth | Too much N raises blast, sheath blight, bacterial blight and leaf spots |
| Phosphorus (P) | DAP, triple or single superphosphate, bone meal | roots, flowering | Little direct link |
| Potassium (K) | muriate of potash, sulfate of potash, wood ash | strength, water use | Enough K lowers many leaf diseases; low K worsens them |
| Compound | NPK blends | balanced feed | Use balanced, not N-heavy |
| Organic | compost, manure, green manure | soil structure, slow N | Needs to be well rotted |
| Lime, gypsum | lime for acid soil | pH, calcium | Fixes pH for crops like groundnut |
| Micronutrients | zinc sulfate, borax | specific gaps (zinc in rice) | Hard to diagnose from a photo |

No application rates are shipped by the app (`decision_engine.py` gives direction only, never doses).

---

## 4. Spray types (general agronomy; **VERIFY** each against registered Myanmar list)

| Spray | Examples of active ingredient | Used for | Concern |
| --- | --- | --- | --- |
| Copper fungicide or bactericide | copper oxychloride, copper hydroxide | many fungal and bacterial spots, mildews | Builds up in soil; protectant, not a cure |
| Contact fungicide | mancozeb, chlorothalonil | leaf spots, blights | Use limits on edible crops (**VERIFY**) |
| Systemic fungicide | triazoles (hexaconazole, propiconazole), strobilurins (azoxystrobin) | rusts, blast, sheath blight, powdery mildew | Resistance if repeated; one mode of action only |
| Rice-specific | tricyclazole (blast), validamycin (sheath blight) | rice | **VERIFY** registration |
| Oomycete fungicide | metalaxyl, fosetyl-Al | late blight, downy mildew, root and bud rot | Resistance |
| Sulfur | wettable sulfur | powdery mildew, mites | Burns leaves in heat |
| Insecticide for virus carriers | imidacloprid and other neonicotinoids | whiteflies, aphids, leafhoppers | Harms bees; resistance |
| Miticide | abamectin, sulfur | spider mites | Resistance, harms natural enemies |
| Biological | neem, Trichoderma, Bacillus | mild pressure, root rots | Slower, weather sensitive |

---

## 5. Myanmar regulatory rules & open verification items

- **Pesticide Law (Pyidaungsu Hluttaw Law No. 14, 2016):** A Pesticide Registration Board registers products; the Plant Protection Division (PPD) administers registration. Banned active ingredients cannot be registered.
- **Notification 5/2018 (7 restricted):** Methyl bromide, aluminium phosphide, magnesium phosphide, bromadiolone, zinc phosphide, brodifacoum, fenthion (transcribed from the scanned notification into `myanmar_banned_restricted.csv`).
- **Notification 6/2018 (41 banned):** Supplied by the team and transcribed into `myanmar_banned_restricted.csv`, **not yet checked word-for-word against the official PPD PDF** (**VERIFY**).
- **Still pending before full strict sign-off (`AGROGUARD_DISEASE_ADVICE_UNREVIEWED_SPRAYS=false`):**
  1. Official agronomist/extension review of `disease_management.json` + native Burmese review (`disease_advice_reviews.json`).
  2. PPD verification of Notification 6/2018 active ingredients and current registrations at `ppdmyanmar.org`.
  3. Confirming whether `plant_disease_detection/app/ml/disease_data.py` legacy pathogen-level tips should be trimmed or kept aligned with `disease_management.json` so both never contradict.
