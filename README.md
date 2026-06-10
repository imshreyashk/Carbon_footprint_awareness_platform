# 🌍 Carbon Footprint Awareness Platform

> **Hackathon Project** — Know your impact. Change your habits. Help the planet.

---

## 📖 What Is This?

Every time you drive a car, eat a burger, or turn on your air conditioner, you release invisible gases into the air called **carbon emissions**. These gases trap heat and slowly warm our planet — a process called **climate change**.

This platform helps you **measure** those emissions in a simple, honest number. Think of it like a calorie counter — but instead of calories for your body, it counts **carbon for the planet**.

---

## 🧠 How Does It Work? (The Simple Version)

```
You describe an activity  →  The engine reads it  →  You get a carbon number
```

1. **You type a message** (or the AI reads your text for you).
2. A **parsing engine** pulls out the key facts: *What did you do? How much? What kind?*
3. Those facts become a **data token** — a mini code like `CAT=km|TYPE=gas_car|VAL=45`.
4. Our **calculator** multiplies your number by a known **emission factor** from scientific databases.
5. You get your **carbon output in kg CO₂e** (kilograms of carbon dioxide equivalent).

---

## 📊 What Activities Does It Track?

| Activity | Sub-Type | Unit | Emission Factor |
|---|---|---|---|
| 🚗 Petrol Car Drive | `gas_car` | km | 0.121 kg CO₂e / km |
| ⚡ Electric Car Drive | `ev_car` | km | 0.025 kg CO₂e / km |
| 🚌 Public Transit | `transit` | km | 0.045 kg CO₂e / km |
| 💡 Home Electricity | `electricity` | kWh | 0.385 kg CO₂e / kWh |
| 🥩 Meat-Based Meal | `meat_meal` | meal | 2.500 kg CO₂e / meal |
| 🥗 Vegetarian Meal | `veggie_meal` | meal | 0.600 kg CO₂e / meal |

> Emission factors sourced from IPCC, UK BEIS, and US EPA public datasets.

---

## 🗂️ Project File Structure

```
Carbon_footprint/
│
├── app.py              ← Core engine: parser, validator, calculator
├── test_engine.py      ← Automated unit tests (30+ assertions)
├── .env.template       ← Safe placeholder for environment secrets
├── .gitignore          ← Blocks secrets, cache, and logs from git
└── README.md           ← This file!
```

---

## ▶️ How to Run It

### Option 1 — Interactive CLI

```bash
python app.py
```

You'll see a prompt. Type tokens directly and get carbon results:

```
Enter token > CAT=km|TYPE=gas_car|VAL=45

  ✔  Activity   : Gas Car
     Quantity   : 45.0 km
     EF         : 0.121 kg CO₂e / km
     Carbon Out : 5.445 kg CO₂e
```

### Option 2 — Run the Tests

```bash
python -m unittest test_engine.py -v
```

This runs **30+ automated checks** to confirm the engine is working perfectly.

---

## 🧪 What Does the Test Suite Check?

The `test_engine.py` file automatically verifies:

| Test Group | What It Tests |
|---|---|
| **Value Validation** | Catches negatives, zeros, letters, and blanks |
| **Token Field Validation** | Checks valid categories, sub-types, and combinations |
| **Arithmetic Accuracy** | Confirms calculations match emission factors exactly |
| **End-to-End Token Parsing** | Parses full token strings into carbon results |
| **Edge Cases** | Handles whitespace, floats, and malformed tokens safely |

---

## 🔐 Security Architecture

We took several steps to keep this project safe:

### 1. Secrets Never Enter the Repository
- Real credentials live in a local `.env` file.
- `.env` is listed in `.gitignore` so it is **never committed**.
- Only `.env.template` (with placeholder text) is tracked.

### 2. Input Validation Firewall
- Every user-provided value passes through `validate_value()` before use.
- Non-numeric inputs are **rejected** with a clear error.
- Negative or zero values are **rejected** immediately.
- Unknown category or sub-type combinations are **blocked**.

### 3. No Arbitrary Code Execution
- The engine only reads structured tokens in a fixed format.
- There is no `eval()`, `exec()`, or shell call anywhere in the codebase.

### 4. Minimal Dependencies
- The project uses only Python's **standard library** (`unittest`).
- Zero third-party packages = zero supply chain risk.

### 5. Size Control
- `.gitignore` blocks `__pycache__/`, log files, and virtual environments.
- Total repository size stays well under the 10MB constraint.

---

## 🔢 The Math (Quick Example)

**Question:** I drove 45 km in a petrol car. How much carbon did I emit?

```
Carbon (kg CO₂e) = Distance (km) × Emission Factor (kg CO₂e/km)
                 = 45 km × 0.121
                 = 5.445 kg CO₂e
```

That's roughly the same carbon as charging a smartphone **700 times**!

---

## 🌱 Why Does This Matter?

The average person emits about **4,000–10,000 kg of CO₂e per year**.
Every small change helps:

- 🚌 Taking the bus instead of driving saves ~**76% of emissions per km**.
- 🥗 Choosing a veggie meal over a meat meal saves **~1.9 kg CO₂e per meal**.
- ⚡ Switching to an EV saves ~**79% of transport emissions per km**.

**Measure it. Know it. Change it.**

---

## 👥 Team & Credits

Built during a hackathon sprint for the Carbon Footprint Awareness Platform challenge.

- Emission data: [IPCC AR6](https://www.ipcc.ch/report/ar6/) · [UK BEIS GHG Conversion Factors](https://www.gov.uk/government/collections/government-conversion-factors-for-company-reporting) · [US EPA](https://www.epa.gov/climateleadership/ghg-emission-factors-hub)

---

*"We do not inherit the Earth from our ancestors; we borrow it from our children."*
