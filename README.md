# Lickles: quick-commerce ops pilot

**One morning view of stock, expiry and purchase orders across five quick-commerce portals, with a weekly production suggestion. Serverless, in the client's own AWS account.**

![Python 3.13](https://img.shields.io/badge/python-3.13-1B3A2F)
![FastAPI](https://img.shields.io/badge/FastAPI-demo%20server-2F7D5B)
![DuckDB](https://img.shields.io/badge/DuckDB-in--process%20SQL-2F7D5B)
![Playwright](https://img.shields.io/badge/Playwright-fetch%20robot-2F7D5B)
![AWS serverless](https://img.shields.io/badge/AWS-serverless%2C%20Mumbai-E04A2B)
![Sample data](https://img.shields.io/badge/data-synthetic%20only-6B7A73)

Lickles is an Indian healthy-snack brand (roasted makhana and brown rice chips). It sells on Blinkit, Swiggy Instamart, Zepto, Flipkart Minutes and BB Now. Today someone downloads a CSV from each seller portal every day and pastes it into a master tracker.

This repository holds the system design, the sales-call material and a working demo on made-up data for a paid 2-week pilot. It is not the pilot itself.

> [!NOTE]
> Every number in this repo comes from synthetic data. Costs, margins, batch sizes and lead times are assumptions until the client gives real ones.

## Contents

- [The problem](#the-problem)
- [What the pilot delivers](#what-the-pilot-delivers)
- [System design](#system-design)
  - [Architecture at a glance](#architecture-at-a-glance)
  - [Component view](#component-view)
  - [One portal's morning run](#one-portals-morning-run)
  - [Nothing is counted twice](#nothing-is-counted-twice)
  - [Numbers come from code, never from an LLM](#numbers-come-from-code-never-from-an-llm)
  - [Security and operations](#security-and-operations)
  - [What it costs to run](#what-it-costs-to-run)
  - [Why these choices](#why-these-choices)
- [Roadmap](#roadmap)
- [The demo](#the-demo)
- [Repository layout](#repository-layout)
- [Ground rules](#ground-rules)

## The problem

Five portals, five logins, five file layouts, every morning.

| Today | What it costs |
|---|---|
| A person downloads 5 CSVs and pastes them into a tracker | About an hour a day (an assumption to confirm with the client) |
| A stockout shows up only when someone updates the tracker | 2 to 3 days of lost sales, with ads still running on an empty shelf |
| No record of which file changed which number | Wrong or half-loaded files quietly become wrong decisions |

Analytics tools already cover the marketplace side (search rank, ads, availability). The gap is the brand's own side: warehouse stock, batches and expiry, POs, and the call on what to produce next.

## What the pilot delivers

| | |
|---|---|
| **Scope** | One combined daily view, three alerts (out of stock, near expiry, PO at risk), a weekly production suggestion for the top 5 SKUs |
| **Where** | An AWS account in the client's name, Mumbai region. An upload page, one plain results page, a morning message |
| **Success** | Daily upload under 10 minutes. Alerts on the results page by 10 am on 9 of 10 working days |
| **Price** | ₹20,000 for 2 weeks. Half to start, half when it hits the target |

## System design

### Architecture at a glance

Five stages, one pipeline. Read it left to right.

![Lickles system architecture: five stages on AWS, from data ingestion to delivery](docs/images/system-architecture.png)

| Stage | What happens | AWS | In the pilot |
|---|---|---|---|
| **1 · Data ingestion** | Collect yesterday's report from each portal, plus warehouse batches and POs. Runs at 07:00 IST or when a file lands. One branch per portal, so one failure never blocks the rest | EventBridge Scheduler, S3, Step Functions, Lambda | The team uploads files. This stays as the fallback |
| **2 · Check and store** | Check columns, dates and product codes. Bad files are kept apart. Repeats are skipped. Originals stay in S3, clean rows go to the database | S3, Aurora PostgreSQL Serverless v2 | Real checks and database from day one |
| **3 · Forecast and decide** | Demand per product, platform and city, with sold-out days left out. Raise the three alerts. Suggest what to make, how much and when | Lambda, Aurora | Weekday-average forecast |
| **4 · Ask** | A typed question becomes a read-only query. The database returns the numbers. A model writes the sentence, with the query shown | Bedrock (proposed), Aurora | Not in the pilot |
| **5 · Deliver and act** | Morning message and results page. PO and dispatch updates go back in for the next run | SES, CloudFront | Morning message and results page |

### Component view

```mermaid
flowchart LR
    subgraph SRC["Sources"]
        direction TB
        PORTALS["5 seller portals<br/>Blinkit, Instamart, Zepto,<br/>Flipkart Minutes, BB Now"]
        OWN["Brand's own data<br/>warehouse batches, POs"]
    end

    subgraph S1["1 · Data ingestion"]
        direction TB
        EB["EventBridge Scheduler<br/>07:00 IST"]
        UP["Upload page<br/>CloudFront + Cognito"]
        MAILIN["SES inbound<br/>emailed reports"]
        SFN["Step Functions Map<br/>one branch per portal"]
        BOT["Lambda container<br/>fetch robot, gated"]
    end

    subgraph S2["2 · Check and store"]
        direction TB
        RAW[("S3<br/>original files")]
        CHECK["Lambda<br/>columns, dates, product codes"]
        QUAR[("S3<br/>files kept apart")]
        DB[("Aurora PostgreSQL<br/>Serverless v2")]
    end

    subgraph S3["3 · Forecast and decide"]
        direction TB
        FC["Lambda<br/>demand per SKU, platform, city"]
        AL["Alerts<br/>out of stock, near expiry, PO at risk"]
        PP["Production plan<br/>what, how much, when"]
    end

    subgraph S4["4 · Ask, later"]
        BR["Bedrock<br/>question to SQL, result to sentence"]
    end

    subgraph S5["5 · Deliver and act"]
        direction TB
        MSG["SES<br/>morning message"]
        WEB["CloudFront<br/>results page"]
    end

    PORTALS -->|"pilot: export by hand"| UP
    PORTALS -.->|"month 1: emailed report"| MAILIN
    PORTALS -.->|"month 1: robot, gated"| BOT
    OWN --> UP
    EB --> SFN
    MAILIN --> RAW
    SFN --> BOT --> RAW
    UP --> RAW
    RAW -->|"file lands"| CHECK
    CHECK -->|"bad file"| QUAR
    CHECK -->|"changed rows only"| DB
    DB --> FC --> AL & PP
    AL & PP --> MSG & WEB
    DB -. "read-only query" .-> BR
    WEB -->|"PO shipped, slot booked"| DB

    classDef ingest fill:#2F7D5B,stroke:#1B3A2F,color:#FFFFFF
    classDef store fill:#1B3A2F,stroke:#1B3A2F,color:#FFFFFF
    classDef decide fill:#E04A2B,stroke:#B33A20,color:#FFFFFF
    classDef later fill:#EEF2F0,stroke:#6B7A73,color:#1B3A2F,stroke-dasharray:5 4
    classDef out fill:#EEF2F0,stroke:#2F7D5B,color:#1B3A2F
    classDef src fill:#FFFFFF,stroke:#6B7A73,color:#1B3A2F
    class EB,UP,MAILIN,SFN,BOT ingest
    class RAW,CHECK,QUAR,DB store
    class FC,AL,PP decide
    class BR later
    class MSG,WEB out
    class PORTALS,OWN src
    style SRC fill:transparent,stroke:#6B7A73
    style S1 fill:transparent,stroke:#2F7D5B
    style S2 fill:transparent,stroke:#1B3A2F
    style S3 fill:transparent,stroke:#E04A2B
    style S4 fill:transparent,stroke:#6B7A73,stroke-dasharray:5 4
    style S5 fill:transparent,stroke:#2F7D5B
```

Two triggers start the same pipeline: the 07:00 schedule, and a file landing in S3 (an upload or an emailed report). The calculations run on whatever arrived. A missing portal is shown as missing, never as zero sales.

### One portal's morning run

Each portal runs as its own branch, with its own route, retries and error handling. The route is a setting per portal, so changing one never touches the other four.

```mermaid
flowchart TD
    START(["Start: platform + day"]) --> ROUTE{"Which route?<br/>a setting per portal"}
    ROUTE -->|"1 · API or SFTP"| FILE
    ROUTE -->|"2 · Emailed report"| FILE
    ROUTE -->|"3 · Browser robot"| GATE{"Gate open?<br/>written OK + terms check"}
    GATE -->|"no"| MANUAL
    GATE -->|"yes"| LOGIN["Robot logs in<br/>waits for login code, 10 min limit"]
    LOGIN -->|"file downloaded"| FILE
    LOGIN -->|"fails"| RETRY{"Retries left?<br/>1, 5, then 15 min"}
    RETRY -->|"yes"| LOGIN
    RETRY -->|"no"| MANUAL
    FILE[("File in S3<br/>original kept as is")] --> HASH{"File hash<br/>seen before?"}
    HASH -->|"yes"| SKIP["Skip and log it"]
    HASH -->|"no"| CHECK{"All columns there?<br/>Right dates?<br/>Known products?"}
    CHECK -->|"no"| APART["Kept apart, never mixed in<br/>failure email straight away"]
    CHECK -->|"yes"| SAVE["Save changed rows<br/>the row hash decides"]
    SAVE --> DONE(["This platform is in"])
    APART --> MANUAL
    MANUAL["Failure email: which portal, why, upload link<br/>Platform marked missing today, others carry on"] --> UPLOAD["A person uploads the file<br/>on the upload page"]
    UPLOAD --> FILE

    classDef good fill:#2F7D5B,stroke:#1B3A2F,color:#FFFFFF
    classDef bad fill:#E04A2B,stroke:#B33A20,color:#FFFFFF
    classDef neutral fill:#EEF2F0,stroke:#6B7A73,color:#1B3A2F
    class DONE,SAVE good
    class APART,MANUAL bad
    class START,SKIP,UPLOAD,LOGIN neutral
```

**The morning, minute by minute.** Times after 07:00 are design targets from the retry settings, not measurements.

| Time | What happens |
|---|---|
| 07:00 | Run starts, five branches at once |
| about 07:15 | Good files are in, checked and saved. An alarm fires if no run has started by now |
| about 07:30 | Tries run out. Failure email with the upload link |
| 07:50 latest | Morning message goes out. It is never held back for one portal |
| 10:00 | Still missing? A reminder to ops and the owner |
| any time after | File uploaded, numbers redone, short update sent |

### Nothing is counted twice

A wrong file is worse than a late one, so every file goes through a two-step hash rule.

```mermaid
flowchart LR
    A["File arrives<br/>schedule, email or upload"] --> B{"SHA-256 of<br/>the whole file"}
    B -->|"seen before"| C["Skip<br/>the repeat is logged"]
    B -->|"new"| D{"Compare row by row<br/>key: day + product + platform + city"}
    D -->|"same row hash"| E["Left alone"]
    D -->|"different"| F["Updated<br/>old and new value logged"]
    D -->|"new key"| G["Added, logged"]
    D -->|"missing from new file"| H["Kept<br/>a person is asked"]

    classDef step fill:#1B3A2F,stroke:#1B3A2F,color:#FFFFFF
    classDef ok fill:#EEF2F0,stroke:#2F7D5B,color:#1B3A2F
    classDef ask fill:#FDECE8,stroke:#E04A2B,color:#1B3A2F
    class B,D step
    class C,E,F,G ok
    class H ask
```

The change log records which row, the old value, the new value, which file, who or what sent it, and when. The row hash covers units, sales value and closing stock.

### Numbers come from code, never from an LLM

Decisions here cost money: what to dispatch, what to produce, which PO to chase. Alerts, ₹ figures, demand and the production plan are all computed by ordinary code. A model, if one is added later, only turns a question into a query and writes the sentence around the result.

```mermaid
sequenceDiagram
    autonumber
    actor U as Ops person
    participant M as Model (Bedrock, proposed)
    participant Q as Read-only SQL role
    participant D as Aurora

    U->>M: "Which SKUs run out in Mumbai this week?"
    M->>Q: SELECT ... (query text only)
    Q->>D: Run query
    D-->>Q: Rows with the numbers
    Q-->>M: Result table
    M-->>U: Sentence with numbers copied from the result, plus the query
    Note over M,D: The model never reads raw data to state a number,<br/>and never makes a forecast.
```

In the demo there is no model at all. Six fixed questions each run the SQL shown under the answer, and a test checks every query against a separate pandas calculation.

### Security and operations

| Concern | How it is handled | AWS |
|---|---|---|
| Ownership | Everything sits in an AWS account in the client's name, Mumbai region (ap-south-1) | AWS Organizations account |
| Builder access | A role with two-step login, never ownership. The client can remove it at any time | IAM role |
| Portal logins | Encrypted. Only that portal's robot can read its own login. Never in code, a sheet, an email or a chat | Parameter Store |
| Robot on real portals | Off until the client's written OK and a check of that portal's terms, one portal at a time | A gate setting per portal |
| Failure alerts | Two alarms by email: one if a run fails, one if no run started by 07:15 | CloudWatch, SES |
| Audit | Every run, upload and changed row with who and when. Every change to the account's setup | Change log table, CloudTrail |

### What it costs to run

Serverless, so nothing runs all day. Prices checked 19 Dec 2026 for Mumbai, before tax, on assumed file sizes.

| | USD | INR |
|---|---:|---:|
| Idle month, no runs | $2.18 | ₹201 |
| One full morning run, five portals | $0.21 | ₹20 |
| **Month: idle + 30 runs** | **$8.58** | **₹793** |

This is the AWS bill, not the build fee. It covers ingestion, the database and the calculations. It does not cover the Ask stage or new forecast models. The full breakdown is in [ADR 0003](docs/adr/0003-automating-data-ingestion.html).

### Why these choices

| Decision | Chosen | Not chosen, and why |
|---|---|---|
| Orchestration | Step Functions Map, one branch per portal | Cron on a server (pays all day), n8n or Prefect (always-on host outside the client's account), GitHub Actions (runs can start late, no place for logins), Airflow MWAA (about $223 a month minimum) |
| Database | Aurora PostgreSQL Serverless v2, pauses to zero | RDS (pays all day), DSQL (no extensions for search later), DynamoDB (no joins or totals), S3 + Athena (clumsy for small daily fixes) |
| Forecast | Weekday average, run on Lambda | A heavier model only if it beats the average on the client's own past weeks. No always-on SageMaker endpoint |
| Ingestion route | First that works: API or SFTP, then emailed report, then robot, with the upload page always there | Assuming any portal has an API. Nobody has confirmed one yet |
| Money at risk | Valued at MRP | See [ADR 0002](docs/adr/0002-money-at-risk-valued-at-mrp.html) |

The trade-off with Aurora: the first query after a pause waits about 15 seconds. The 07:00 job does not mind, and web pages read ready-made results, so people never wait.

Full decision records, with diagrams, are in [docs/adr/](docs/adr/0000-index.html) (HTML, open locally in a browser).

## Roadmap

Each phase adds to the same system. Nothing is rebuilt.

```mermaid
flowchart LR
    P["<b>Pilot · 2 weeks</b><br/>Upload page, checks, database,<br/>3 alerts, production suggestion,<br/>morning message"]
    M1["<b>Month 1</b><br/>No downloading<br/>Emailed reports, then the robot,<br/>one portal at a time"]
    M2["<b>Month 2</b><br/>Profit per pack<br/>Tested forecast, ads and discounts<br/>judged on real costs"]
    M3["<b>Month 3</b><br/>Production link<br/>Batch size weighed against expiry,<br/>dashboard if wanted"]
    L["<b>Later</b><br/>Typed questions<br/>through the Ask stage"]
    P --> M1 --> M2 --> M3 --> L

    classDef now fill:#E04A2B,stroke:#B33A20,color:#FFFFFF
    classDef next fill:#2F7D5B,stroke:#1B3A2F,color:#FFFFFF
    classDef later fill:#EEF2F0,stroke:#6B7A73,color:#1B3A2F,stroke-dasharray:5 4
    class P now
    class M1,M2,M3 next
    class L later
```

## The demo

A local web app that walks the same five stages on made-up data: a robot fetches yesterday's reports from five mock seller portals, and the app turns them into money at risk, alerts with one-click fixes, a production plan, a what-if for discounts and ads, and six plain-language questions.

![Demo Today screen on sample data: ₹2.33 lakh at risk in 5 alerts](docs/images/demo-today.png)

```mermaid
flowchart LR
    GEN["generate_data.py<br/>8 SKUs x 5 platforms x 4 cities x 91 days"] --> MOCK["mock_portal.py<br/>5 MOCK portals: login, OTP, download"]
    MOCK --> FETCH["fetcher.py<br/>Playwright robot"]
    FETCH --> NORM["normalize.py<br/>5 layouts to 1 table, bad files rejected"]
    NORM --> LOGIC["logic.py + drivers.py<br/>alerts, demand, production, what-if"]
    NORM --> ASK["ask.py<br/>6 questions, DuckDB in memory"]
    LOGIC & ASK --> API["server.py<br/>FastAPI, port 8600"]
    API --> UI["web/<br/>plain HTML, CSS, JS"]

    classDef ing fill:#2F7D5B,stroke:#1B3A2F,color:#FFFFFF
    classDef calc fill:#E04A2B,stroke:#B33A20,color:#FFFFFF
    classDef serve fill:#1B3A2F,stroke:#1B3A2F,color:#FFFFFF
    class GEN,MOCK,FETCH,NORM ing
    class LOGIC,ASK calc
    class API,UI serve
```

| Stage | Demo, on a laptop | Pilot and beyond, on AWS |
|---|---|---|
| Ingestion | Playwright robot on mock portals, or drag and drop | Upload page, then emailed reports, then the gated robot |
| Check and store | `normalize.py`, in-memory tables | Lambda checks, S3, Aurora PostgreSQL |
| Forecast and decide | `logic.py`, `drivers.py` | The same rules on Lambda |
| Ask | `ask.py`, six fixed questions on DuckDB | Bedrock writes the query, proposed |
| Deliver | FastAPI + `web/` | SES morning message, CloudFront results page |

### Run it

From `lickles-demo/`, with Python 3.13:

```bash
pip install -r requirements.txt && python -m playwright install chromium
python test_logic.py     # 23 checks, including the robot and the web API
python server.py         # http://localhost:8600
```

It opens at **₹3.62 lakh at risk in 18 alerts**. After the fetch it drops to **₹2.33 lakh in 5 alerts**, because yesterday's files show 14 shelves were restocked. Reset with `curl -X POST localhost:8600/api/reset`.

There is no database server, no LLM and no API key in the demo. More in [lickles-demo/README.md](lickles-demo/README.md).

## Repository layout

```
.
├── call/                          Open on the call
│   ├── Lickles_Call_Prep.pdf      Page 1 is the whole call; the rest is backup
│   ├── Lickles_Proposal_Deck.pptx    10 slides (demo last) plus an appendix from the ADRs
│   ├── Lickles_Deck_Script.pdf    What to say on each slide, with timings
│   └── Lickles_Demo_Script.pdf    The 4-minute demo, click by click, with plan B
├── for-client/                    Sent to the client after the call
│   ├── Lickles_Pilot_Note_DRAFT.pdf   One-page pilot note, blanks filled in after the call
│   └── Lickles_Business_BRD.docx  Requirements, assumptions and design questions
├── reference/                     Background reading, not for the call
│   └── Lickles_Cost_Optimisation_Research.pdf
├── docs/
│   ├── adr/                       Architecture decisions, HTML with diagrams (start at 0000-index.html)
│   └── images/                    Images used in this README
├── lickles-demo/                  The demo web app (see its README)
├── _source/                       Text and scripts behind the PDFs and the deck
│   ├── call-prep.md, demo-script.md, pilot-note.md, cost-optimisation.md
│   ├── build-plan.md              The build plan after the call
│   ├── demo-spec.md               Build spec for the demo
│   └── build/                     Deck and PDF build scripts, AWS icons
└── CLAUDE.md                      Project overview, status, rules, which file to read
```

## Ground rules

- All data is synthetic and labelled as sample data. No real Lickles numbers, customers or results.
- Costs, margins, batch sizes and lead times are assumptions until the client gives real ones.
- Every number comes from a calculation, never from an LLM.
- Mock portals stay labelled MOCK and do not copy the real sites.
- The robot never runs on a real portal without the client's written OK and a check of that portal's terms. Real logins go in a secrets store, never in code.
