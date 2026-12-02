# AI Job Hunting Automation Platform — Current Database Schema

**Status:** LOCKED / FROZEN  
**Phase:** 1A  
**Purpose:** Canonical database baseline while core business workflows are being designed.

> **Schema freeze:** Do not silently change the database during workflow design. If a workflow exposes a genuine schema gap, record it as a proposed future schema change and review it after the workflows are consolidated.

---

## 1. Database Principles

- PostgreSQL
- SQLAlchemy 2.x + asyncpg
- Integer identity primary keys
- Integer foreign keys
- PostgreSQL `TIMESTAMPTZ` for application timestamps
- UTC internally; local conversion at presentation/scheduling boundaries
- Native PostgreSQL enums for controlled state/category values
- `NUMERIC` / Python `Decimal` for business numeric values
- JSONB only for genuinely flexible structured data
- PostgreSQL is the final integrity authority
- No hard-delete operations in Phase 1A
- Historical records are retained
- No generic `deleted_at` soft-delete mechanism
- External platform IDs remain separate from internal primary keys
- Authentication models exist, but authentication/authorization enforcement is deferred

---

## 2. Domain Overview

```text
Authentication
├── users
└── tokens

Discovery
├── companies
├── company_sources
├── jobs
├── job_sources
├── walkin_drives
└── discovery_runs

Candidate
├── candidate_profiles
├── candidate_skills
├── candidate_preferences
└── resumes

Engagement
├── contacts
├── applications
└── application_events

Agent
├── agent_runs
├── agent_actions
├── chat_sessions
├── chat_messages
└── chat_tool_calls

Configuration
├── automation_settings
└── notification_settings
```

---

# 3. PostgreSQL Enums

## CompanyType

```text
SOFTWARE_COMPANY
PRODUCT_COMPANY
IT_SERVICES
CONSULTANCY
STAFFING_AGENCY
STARTUP
OTHER
UNKNOWN
```

## CompanyStatus

```text
ACTIVE
INACTIVE
UNKNOWN
```

## JobCategory

```text
PYTHON_BACKEND
AI_ENGINEER
ML_ENGINEER
FULLSTACK
FRONTEND
DATA_ENGINEER
DATA_SCIENTIST
DEVOPS
JAVA_BACKEND
OTHER
```

## JobEmploymentType

```text
FULL_TIME
PART_TIME
CONTRACT
INTERNSHIP
TEMPORARY
FREELANCE
UNKNOWN
```

## JobSourcePlatform

```text
COMPANY_WEBSITE
LINKEDIN
NAUKRI
INDEED
OTHER
```

`COMPANY_WEBSITE` remains supported as a source type, but the current business direction treats job portals as the primary job-opening discovery source. Company websites are primarily enrichment/research sources.

## WalkinStatus

```text
UPCOMING
TODAY
COMPLETED
CANCELLED
UNKNOWN
```

## ContactType

```text
HR
RECRUITER
TALENT_ACQUISITION
HIRING_MANAGER
FOUNDER
OTHER
```

## ApplicationStatus

```text
DISCOVERED
QUALIFIED
READY_TO_APPLY
APPLICATION_STARTED
APPLIED
ACKNOWLEDGED
ASSESSMENT
INTERVIEW
REJECTED
OFFER
WITHDRAWN
```

## ApplicationMethod

```text
EMAIL
COMPANY_WEBSITE
JOB_PLATFORM
AGENT
OTHER
```

## ApplicationMode

```text
AUTO
APPROVAL_REQUIRED
MANUAL
```

## DiscoveryRunStatus

```text
RUNNING
COMPLETED
FAILED
PARTIAL
```

## AgentRunStatus

```text
PENDING
RUNNING
COMPLETED
FAILED
STOPPED
REQUIRES_APPROVAL
```

## AgentActionStatus

```text
PENDING
RUNNING
COMPLETED
FAILED
SKIPPED
BLOCKED
```

## ChatMessageRole

```text
USER
ASSISTANT
SYSTEM
TOOL
```

## ChatToolCallStatus

```text
PENDING
RUNNING
COMPLETED
FAILED
CANCELLED
REQUIRES_CONFIRMATION
```

## TokenType

```text
ACCESS
REFRESH
```

---

# 4. Authentication Schema

## `users`

| Column | Type | Nullable | Notes |
|---|---|---:|---|
| id | INTEGER IDENTITY | No | PK |
| email | VARCHAR(320) | No | UNIQUE |
| password_hash | TEXT | No | Never expose |
| full_name | VARCHAR(255) | No | |
| is_active | BOOLEAN | No | Default TRUE |
| is_verified | BOOLEAN | No | Default FALSE |
| created_at | TIMESTAMPTZ | No | |
| updated_at | TIMESTAMPTZ | No | |
| last_login_at | TIMESTAMPTZ | Yes | |

Constraints/indexes:
- `UNIQUE(email)`
- `ix_users_is_active`

Relationships:
- `User.tokens`
- `User.candidate_profile`

## `tokens`

| Column | Type | Nullable | Notes |
|---|---|---:|---|
| id | INTEGER IDENTITY | No | PK |
| user_id | INTEGER FK | No | → users.id |
| token_type | TokenType | No | ACCESS / REFRESH |
| token_hash | TEXT | No | UNIQUE |
| expires_at | TIMESTAMPTZ | No | |
| revoked_at | TIMESTAMPTZ | Yes | |
| created_at | TIMESTAMPTZ | No | |
| last_used_at | TIMESTAMPTZ | Yes | |
| user_agent | TEXT | Yes | |
| ip_address | INET | Yes | |

Indexes:
- `ix_tokens_user_id`
- `ix_tokens_token_type`
- `ix_tokens_expires_at`
- `ix_tokens_revoked_at`
- `ix_tokens_user_type_status (user_id, token_type, revoked_at, expires_at)`

Constraint:
- `UNIQUE(token_hash)`

FK:
- `tokens.user_id → users.id ON DELETE CASCADE`

Authentication enforcement is deferred.

---

# 5. Discovery Schema

## `companies`

| Column | Type | Nullable | Notes |
|---|---|---:|---|
| id | INTEGER IDENTITY | No | PK |
| name | VARCHAR(255) | No | Canonical name |
| normalized_name | VARCHAR(255) | No | Dedup/search |
| website | TEXT | Yes | Official website |
| domain | VARCHAR(255) | Yes | Identity signal |
| industry | VARCHAR(150) | Yes | |
| company_type | CompanyType | No | |
| state | VARCHAR(100) | Yes | |
| district | VARCHAR(100) | Yes | |
| city | VARCHAR(100) | Yes | |
| address | TEXT | Yes | |
| pincode | VARCHAR(20) | Yes | |
| phone | VARCHAR(50) | Yes | |
| general_email | VARCHAR(320) | Yes | |
| careers_email | VARCHAR(320) | Yes | |
| linkedin_url | TEXT | Yes | |
| description | TEXT | Yes | |
| status | CompanyStatus | No | Default ACTIVE |
| created_at | TIMESTAMPTZ | No | |
| updated_at | TIMESTAMPTZ | No | |
| last_verified_at | TIMESTAMPTZ | Yes | |

No global unique `normalized_name`.

Indexes:
- `domain`
- `normalized_name`
- `city`
- `status`

Relationships:
- sources
- jobs
- walkin_drives
- contacts

## `company_sources`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| company_id | INTEGER FK | No |
| source | VARCHAR(100) | No |
| source_url | TEXT | No |
| raw_name | VARCHAR(255) | Yes |
| raw_address | TEXT | Yes |
| confidence | NUMERIC(5,2) | Yes |
| first_seen_at | TIMESTAMPTZ | No |
| last_seen_at | TIMESTAMPTZ | No |

Constraints:
- confidence `0–100`
- no global unique source URL

Indexes:
- `company_id`
- `source`
- `last_seen_at`

FK:
- `company_id → companies.id ON DELETE CASCADE`

## `jobs`

Canonical job opportunity. Multiple platform listings can point to one canonical job.

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| company_id | INTEGER FK | No |
| title | VARCHAR(255) | No |
| normalized_title | VARCHAR(255) | No |
| description | TEXT | Yes |
| category | JobCategory | No |
| location | VARCHAR(255) | Yes |
| employment_type | JobEmploymentType | No |
| experience_min | NUMERIC(4,1) | Yes |
| experience_max | NUMERIC(4,1) | Yes |
| salary_min | NUMERIC(12,2) | Yes |
| salary_max | NUMERIC(12,2) | Yes |
| is_active | BOOLEAN | No |
| posted_at | TIMESTAMPTZ | Yes |
| last_seen_at | TIMESTAMPTZ | No |
| match_score | NUMERIC(5,2) | Yes |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Defaults:
- `is_active = TRUE`

Constraints:
- experience values `>= 0`
- experience max >= min when both exist
- salary values `>= 0`
- salary max >= min when both exist
- match score `0–100`

No hard unique company/title/location constraint. Deduplication is service-layer logic.

Indexes:
- `company_id`
- `normalized_title`
- `category`
- `is_active`
- `posted_at`
- `match_score`

FK:
- `company_id → companies.id ON DELETE RESTRICT`

## `job_sources`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| job_id | INTEGER FK | No |
| platform | JobSourcePlatform | No |
| source_url | TEXT | No |
| external_job_id | VARCHAR(255) | Yes |
| first_seen_at | TIMESTAMPTZ | No |
| last_seen_at | TIMESTAMPTZ | No |
| is_active | BOOLEAN | No |

Default:
- `is_active = TRUE`

Constraint:
- `UNIQUE(platform, external_job_id)` when a stable external ID exists

Source URLs are not globally unique.

Indexes:
- `job_id`
- `platform`
- `external_job_id`
- `last_seen_at`

FK:
- `job_id → jobs.id ON DELETE CASCADE`

## `walkin_drives`

Walk-ins are first-class recruitment opportunities.

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| company_id | INTEGER FK | No |
| job_id | INTEGER FK | Yes |
| title | VARCHAR(255) | No |
| description | TEXT | Yes |
| event_date | DATE | No |
| start_time | TIME | Yes |
| end_time | TIME | Yes |
| venue_name | VARCHAR(255) | Yes |
| venue_address | TEXT | Yes |
| city | VARCHAR(100) | Yes |
| state | VARCHAR(100) | Yes |
| pincode | VARCHAR(20) | Yes |
| contact_name | VARCHAR(255) | Yes |
| contact_email | VARCHAR(320) | Yes |
| contact_phone | VARCHAR(50) | Yes |
| registration_url | TEXT | Yes |
| source_url | TEXT | No |
| eligibility | TEXT | Yes |
| required_documents | TEXT | Yes |
| status | WalkinStatus | No |
| first_seen_at | TIMESTAMPTZ | No |
| last_seen_at | TIMESTAMPTZ | No |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Constraints:
- event date required
- end time >= start time when both exist

Design:
- `job_id` nullable because a walk-in can cover multiple roles or no exact canonical job.
- No separate `walkin_sources` table in Phase 1A.
- Provenance uses `source_url`, `first_seen_at`, `last_seen_at`.

Indexes:
- `company_id`
- `job_id`
- `event_date`
- `status`
- `city`

FKs:
- `company_id → companies.id ON DELETE RESTRICT`
- `job_id → jobs.id ON DELETE SET NULL`

## `discovery_runs`

Audit/execution record for discovery.

| Column | Type | Nullable | Default |
|---|---|---:|---:|
| id | INTEGER IDENTITY | No | |
| status | DiscoveryRunStatus | No | |
| started_at | TIMESTAMPTZ | No | |
| completed_at | TIMESTAMPTZ | Yes | |
| companies_found | INTEGER | No | 0 |
| companies_new | INTEGER | No | 0 |
| companies_updated | INTEGER | No | 0 |
| jobs_found | INTEGER | No | 0 |
| jobs_new | INTEGER | No | 0 |
| walkins_found | INTEGER | No | 0 |
| walkins_new | INTEGER | No | 0 |
| error_message | TEXT | Yes | |

Constraints:
- counters >= 0
- completed_at >= started_at

Indexes:
- `status`
- `started_at`

---

# 6. Candidate Schema

## `candidate_profiles`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| user_id | INTEGER FK | No |
| full_name | VARCHAR(255) | No |
| email | VARCHAR(320) | No |
| phone | VARCHAR(50) | Yes |
| date_of_birth | DATE | Yes |
| gender | VARCHAR(50) | Yes |
| current_city | VARCHAR(100) | Yes |
| current_state | VARCHAR(100) | Yes |
| current_country | VARCHAR(100) | Yes |
| address | TEXT | Yes |
| highest_qualification | VARCHAR(255) | Yes |
| university | VARCHAR(255) | Yes |
| graduation_year | SMALLINT | Yes |
| total_experience_years | NUMERIC(4,1) | No |
| professional_summary | TEXT | Yes |
| linkedin_url | TEXT | Yes |
| github_url | TEXT | Yes |
| portfolio_url | TEXT | Yes |
| is_active | BOOLEAN | No |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Defaults:
- `current_country = India`
- `total_experience_years = 0`
- `is_active = TRUE`

Constraints:
- `UNIQUE(user_id)`
- total experience >= 0
- graduation year >= 1900 when present

Indexes:
- `user_id`
- `email`
- `current_city`
- `is_active`

FK:
- `user_id → users.id ON DELETE RESTRICT`

Phase 1A relationship:

```text
User 1 ─── 1 CandidateProfile
```

## `candidate_skills`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| candidate_profile_id | INTEGER FK | No |
| skill_name | VARCHAR(150) | No |
| skill_level | VARCHAR(50) | Yes |
| years_experience | NUMERIC(4,1) | Yes |
| is_primary | BOOLEAN | No |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Defaults:
- `is_primary = FALSE`

Constraints:
- `UNIQUE(candidate_profile_id, skill_name)`
- years experience >= 0

No global skills table in Phase 1A.

FK:
- `candidate_profile_id → candidate_profiles.id ON DELETE CASCADE`

## `candidate_preferences`

One-to-one with candidate profile.

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| candidate_profile_id | INTEGER FK | No |
| preferred_roles | JSONB | Yes |
| preferred_categories | JSONB | Yes |
| preferred_locations | JSONB | Yes |
| remote_preference | VARCHAR(50) | Yes |
| employment_types | JSONB | Yes |
| minimum_salary | NUMERIC(12,2) | Yes |
| preferred_salary | NUMERIC(12,2) | Yes |
| maximum_commute_km | NUMERIC(6,2) | Yes |
| willing_to_relocate | BOOLEAN | No |
| preferred_company_types | JSONB | Yes |
| minimum_match_score | NUMERIC(5,2) | No |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Defaults:
- `willing_to_relocate = FALSE`
- `minimum_match_score = 70`

Constraints:
- `UNIQUE(candidate_profile_id)`
- numeric values >= 0
- preferred salary >= minimum salary when both exist
- match score `0–100`

JSONB is intentionally used for flexible collections.

## `resumes`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| candidate_profile_id | INTEGER FK | No |
| name | VARCHAR(255) | No |
| file_name | VARCHAR(255) | No |
| file_path | TEXT | No |
| file_type | VARCHAR(50) | No |
| file_size_bytes | BIGINT | Yes |
| checksum | VARCHAR(128) | Yes |
| target_category | JobCategory | Yes |
| is_default | BOOLEAN | No |
| is_active | BOOLEAN | No |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Defaults:
- `is_default = FALSE`
- `is_active = TRUE`

Constraints/indexes:
- file size >= 0 when present
- one active default resume per candidate via partial unique index
- indexes: candidate profile, target category, active, checksum

FK:
- `candidate_profile_id → candidate_profiles.id ON DELETE RESTRICT`

---

# 7. Engagement Schema

## `contacts`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| company_id | INTEGER FK | No |
| name | VARCHAR(255) | No |
| designation | VARCHAR(255) | Yes |
| contact_type | ContactType | No |
| email | VARCHAR(320) | Yes |
| phone | VARCHAR(50) | Yes |
| linkedin_url | TEXT | Yes |
| source | VARCHAR(100) | Yes |
| source_url | TEXT | Yes |
| is_verified | BOOLEAN | No |
| confidence | NUMERIC(5,2) | Yes |
| first_seen_at | TIMESTAMPTZ | No |
| last_seen_at | TIMESTAMPTZ | No |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Constraints:
- confidence `0–100`
- no hard uniqueness on contact name/email

FK:
- `company_id → companies.id ON DELETE RESTRICT`

Current scope:
This table stores discovered company/recruitment contacts. Detailed outreach execution/history is a later business workflow concern.

## `applications`

Current state of an application.

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| candidate_profile_id | INTEGER FK | No |
| job_id | INTEGER FK | No |
| status | ApplicationStatus | No |
| application_method | ApplicationMethod | No |
| application_mode | ApplicationMode | No |
| application_url | TEXT | Yes |
| external_application_id | VARCHAR(255) | Yes |
| selected_resume_id | INTEGER FK | Yes |
| match_score | NUMERIC(5,2) | Yes |
| applied_at | TIMESTAMPTZ | Yes |
| last_status_change_at | TIMESTAMPTZ | Yes |
| follow_up_at | TIMESTAMPTZ | Yes |
| notes | TEXT | Yes |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Default:
- `status = DISCOVERED`

Constraints:
- `UNIQUE(candidate_profile_id, job_id)`
- match score `0–100`

Design:
- current state lives here
- immutable history lives in `application_events`
- `match_score` is the historical snapshot used for the application decision

FKs:
- candidate profile → RESTRICT
- job → RESTRICT
- selected resume → SET NULL

## `application_events`

Append-only application history.

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| application_id | INTEGER FK | No |
| event_type | VARCHAR(100) | No |
| from_status | ApplicationStatus | Yes |
| to_status | ApplicationStatus | Yes |
| source | VARCHAR(100) | Yes |
| description | TEXT | Yes |
| metadata | JSONB | Yes |
| created_at | TIMESTAMPTZ | No |

Initial event vocabulary:

```text
STATUS_CHANGED
APPLICATION_STARTED
APPLICATION_SUBMITTED
APPLICATION_FAILED
APPLICATION_CANCELLED
RESUME_SELECTED
ASSESSMENT_RECEIVED
INTERVIEW_RECEIVED
INTERVIEW_SCHEDULED
INTERVIEW_COMPLETED
REJECTION_RECEIVED
OFFER_RECEIVED
NOTE_ADDED
```

`event_type` remains VARCHAR rather than enum for extensibility.

FK:
- `application_id → applications.id ON DELETE CASCADE`

---

# 8. Agent Schema

## `agent_runs`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| application_id | INTEGER FK | No |
| status | AgentRunStatus | No |
| started_at | TIMESTAMPTZ | Yes |
| completed_at | TIMESTAMPTZ | Yes |
| current_action | VARCHAR(255) | Yes |
| attempt_number | INTEGER | No |
| error_code | VARCHAR(100) | Yes |
| error_message | TEXT | Yes |
| result_summary | TEXT | Yes |
| metadata | JSONB | Yes |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Defaults:
- status `PENDING`
- attempt number `1`

Constraints:
- attempt number >= 1
- completed >= started when both exist

Indexes:
- application_id
- status
- started_at
- created_at

FK:
- `application_id → applications.id ON DELETE RESTRICT`

## `agent_actions`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| agent_run_id | INTEGER FK | No |
| sequence_number | INTEGER | No |
| action_type | VARCHAR(100) | No |
| status | AgentActionStatus | No |
| target | TEXT | Yes |
| input_data | JSONB | Yes |
| output_data | JSONB | Yes |
| started_at | TIMESTAMPTZ | Yes |
| completed_at | TIMESTAMPTZ | Yes |
| error_code | VARCHAR(100) | Yes |
| error_message | TEXT | Yes |
| created_at | TIMESTAMPTZ | No |

Constraint:
- `UNIQUE(agent_run_id, sequence_number)`
- sequence number >= 1

Initial action vocabulary:

```text
NAVIGATE
INSPECT_PAGE
CLICK
FILL_FIELD
SELECT_OPTION
UPLOAD_FILE
ANSWER_QUESTION
SCROLL
WAIT
VALIDATE_FORM
SUBMIT_APPLICATION
CAPTURE_CONFIRMATION
STOP
```

Security:
Never persist passwords, tokens, API keys, browser secrets or unnecessary sensitive information in action input/output.

FK:
- `agent_run_id → agent_runs.id ON DELETE CASCADE`

---

# 9. Chat Persistence

Chat behavior is deferred, but persistence structures exist.

## `chat_sessions`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| candidate_profile_id | INTEGER FK | No |
| title | VARCHAR(255) | Yes |
| status | VARCHAR(50) | No |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |
| last_message_at | TIMESTAMPTZ | Yes |

Default:
- `status = ACTIVE`

Statuses:
- ACTIVE
- ARCHIVED

## `chat_messages`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| chat_session_id | INTEGER FK | No |
| role | ChatMessageRole | No |
| content | TEXT | Yes |
| tool_call_id | INTEGER FK | Yes |
| metadata | JSONB | Yes |
| created_at | TIMESTAMPTZ | No |

## `chat_tool_calls`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| chat_session_id | INTEGER FK | No |
| message_id | INTEGER FK | Yes |
| tool_name | VARCHAR(100) | No |
| status | ChatToolCallStatus | No |
| input_data | JSONB | Yes |
| output_data | JSONB | Yes |
| error_code | VARCHAR(100) | Yes |
| error_message | TEXT | Yes |
| requires_confirmation | BOOLEAN | No |
| confirmed_at | TIMESTAMPTZ | Yes |
| started_at | TIMESTAMPTZ | Yes |
| completed_at | TIMESTAMPTZ | Yes |
| created_at | TIMESTAMPTZ | No |

Security:
The future chatbot must use explicit typed tools. No unrestricted SQL/database access from the LLM.

FK behavior:
- `chat_sessions.candidate_profile_id → candidate_profiles.id ON DELETE CASCADE`
- `chat_messages.chat_session_id → chat_sessions.id ON DELETE CASCADE`
- `chat_tool_calls.chat_session_id → chat_sessions.id ON DELETE CASCADE`
- `chat_messages.tool_call_id → chat_tool_calls.id ON DELETE SET NULL`

---

# 10. Configuration Schema

## `automation_settings`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| candidate_profile_id | INTEGER FK | No |
| discovery_enabled | BOOLEAN | No |
| discovery_frequency | VARCHAR(50) | No |
| application_mode | ApplicationMode | No |
| auto_apply_enabled | BOOLEAN | No |
| auto_outreach_enabled | BOOLEAN | No |
| minimum_apply_match_score | NUMERIC(5,2) | No |
| maximum_daily_applications | INTEGER | No |
| maximum_daily_outreach | INTEGER | No |
| walkin_alert_enabled | BOOLEAN | No |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Defaults:
- discovery enabled: TRUE
- discovery frequency: DAILY
- application mode: APPROVAL_REQUIRED
- auto apply: FALSE
- auto outreach: FALSE
- minimum apply match score: 80
- maximum daily applications: 10
- maximum daily outreach: 10
- walk-in alerts: TRUE

Constraints:
- score `0–100`
- daily limits >= 0
- unique candidate profile
- if auto apply is enabled, service logic requires application mode AUTO

## `notification_settings`

| Column | Type | Nullable |
|---|---|---:|
| id | INTEGER IDENTITY | No |
| candidate_profile_id | INTEGER FK | No |
| telegram_enabled | BOOLEAN | No |
| telegram_chat_id | TEXT | Yes |
| daily_report_enabled | BOOLEAN | No |
| daily_report_time | TIME | No |
| walkin_alert_enabled | BOOLEAN | No |
| application_alert_enabled | BOOLEAN | No |
| interview_alert_enabled | BOOLEAN | No |
| assessment_alert_enabled | BOOLEAN | No |
| error_alert_enabled | BOOLEAN | No |
| created_at | TIMESTAMPTZ | No |
| updated_at | TIMESTAMPTZ | No |

Defaults:
- Telegram disabled
- daily report enabled
- daily report time 09:00
- walk-in alerts enabled
- application alerts enabled
- interview alerts enabled
- assessment alerts enabled
- error alerts enabled

Constraint:
- `UNIQUE(candidate_profile_id)`

Telegram bot token is not stored here; secrets belong in environment/secret storage.

---

# 11. Relationship Map

```text
users
 ├──< tokens
 └─── candidate_profiles
       ├──< candidate_skills
       ├─── candidate_preferences
       ├──< resumes
       ├──< applications
       │     ├──< application_events
       │     └──< agent_runs
       │            └──< agent_actions
       ├──< automation_settings
       ├──< notification_settings
       └──< chat_sessions
              ├──< chat_messages
              └──< chat_tool_calls

companies
 ├──< company_sources
 ├──< jobs
 │     └──< job_sources
 ├──< walkin_drives
 └──< contacts

jobs
 ├──< job_sources
 ├──< walkin_drives
 └──< applications
```

---

# 12. Referential Action Matrix

| Child | Parent | ON DELETE |
|---|---|---|
| company_sources.company_id | companies.id | CASCADE |
| jobs.company_id | companies.id | RESTRICT |
| job_sources.job_id | jobs.id | CASCADE |
| walkin_drives.company_id | companies.id | RESTRICT |
| walkin_drives.job_id | jobs.id | SET NULL |
| candidate_profiles.user_id | users.id | RESTRICT |
| candidate_skills.candidate_profile_id | candidate_profiles.id | CASCADE |
| candidate_preferences.candidate_profile_id | candidate_profiles.id | CASCADE |
| resumes.candidate_profile_id | candidate_profiles.id | RESTRICT |
| applications.candidate_profile_id | candidate_profiles.id | RESTRICT |
| applications.job_id | jobs.id | RESTRICT |
| applications.selected_resume_id | resumes.id | SET NULL |
| application_events.application_id | applications.id | CASCADE |
| agent_runs.application_id | applications.id | RESTRICT |
| agent_actions.agent_run_id | agent_runs.id | CASCADE |
| contacts.company_id | companies.id | RESTRICT |
| automation_settings.candidate_profile_id | candidate_profiles.id | CASCADE |
| notification_settings.candidate_profile_id | candidate_profiles.id | CASCADE |
| chat_sessions.candidate_profile_id | candidate_profiles.id | CASCADE |
| chat_messages.chat_session_id | chat_sessions.id | CASCADE |
| chat_tool_calls.chat_session_id | chat_sessions.id | CASCADE |
| chat_messages.tool_call_id | chat_tool_calls.id | SET NULL |
| tokens.user_id | users.id | CASCADE |

---

# 13. ORM Organization

```text
app/
├── database/
│   ├── base.py
│   └── session.py
│
├── models/
│   ├── __init__.py
│   ├── auth.py
│   │   ├── User
│   │   └── Token
│   ├── company.py
│   │   ├── Company
│   │   ├── CompanySource
│   │   ├── Job
│   │   ├── JobSource
│   │   ├── WalkinDrive
│   │   └── DiscoveryRun
│   ├── candidate.py
│   │   ├── CandidateProfile
│   │   ├── CandidateSkill
│   │   └── CandidatePreference
│   ├── engagement.py
│   │   ├── Resume
│   │   ├── Contact
│   │   ├── Application
│   │   └── ApplicationEvent
│   ├── agent.py
│   │   ├── AgentRun
│   │   ├── AgentAction
│   │   ├── ChatSession
│   │   ├── ChatMessage
│   │   └── ChatToolCall
│   └── configuration.py
│       ├── AutomationSetting
│       └── NotificationSetting
│
├── repositories/
├── services/
├── schemas/
├── routes/
├── workers/
└── integrations/
```

`database/` contains database infrastructure only.  
`models/` contains ORM models.

---

# 14. Database Implementation Architecture

```text
API / Worker
      ↓
Service
      ↓
Unit of Work
      ↓
Repository
      ↓
SQLAlchemy ORM
      ↓
PostgreSQL
```

### Repository rules

Repositories handle:
- querying
- filtering
- inserts
- updates
- pagination
- relationship loading
- persistence optimization

Repositories do not:
- commit independently
- contain business rules
- make matching decisions
- run LLM reasoning
- execute browser automation
- orchestrate business workflows

### Service rules

Services handle:
- business rules
- use-case orchestration
- deduplication decisions
- state transitions
- ownership checks when authentication is enabled
- transaction boundaries
- coordination of repositories/integrations

---

# 15. ORM Decisions

- SQLAlchemy 2.x typed declarative models
- One centralized `DeclarativeBase`
- PostgreSQL identity integer PKs
- UTC-aware timestamps
- Centralized Python enums mapped to native PostgreSQL enums
- Explicit `back_populates`
- No global eager loading
- Query-time `selectinload()` / `joinedload()`
- No generic soft-delete mixin
- JSONB only where justified
- Decimal/NUMERIC for business numeric values
- Service-owned transactions
- Repositories do not commit independently
- Database is final integrity authority
- No hard-delete endpoints/workflows

---

# 16. Naming Conventions

```text
pk_<table>
fk_<table>_<column>_<referenced_table>
uq_<table>_<columns>
ix_<table>_<columns>
ck_<table>_<name>
```

---

# 17. Alembic Architecture

```text
project/
├── app/
│   ├── database/
│   ├── models/
│   └── ...
├── alembic/
│   ├── versions/
│   │   ├── 0001_initial_schema.py
│   │   └── ...
│   ├── env.py
│   ├── script.py.mako
│   └── README
├── alembic.ini
└── ...
```

Rules:
- Alembic is authoritative for schema migrations.
- `env.py` loads `Base.metadata` and all models.
- Autogenerate is allowed but every revision is manually reviewed.
- Initial migration represents the approved Phase 1A schema.
- No business workflows inside migrations.
- No automatic migration during application startup.
- Deployment explicitly runs `alembic upgrade head`.
- Production schema changes happen through Alembic.
- Fresh environments use `alembic upgrade head`.

---

# 18. Current Schema Freeze

The database layer is currently considered complete and frozen.

```text
Database Design
        ↓
PostgreSQL Enums & Constraints
        ↓
Exact Schema
        ↓
Relationships
        ↓
SQLAlchemy ORM
        ↓
Database Implementation Architecture
        ↓
Repository Architecture
        ↓
Service Architecture
        ↓
API Contract
        ↓
API Routes
        ↓
★ CURRENT: CORE BUSINESS WORKFLOW DESIGN
```

During workflow design:

```text
Workflow
   ↓
Potential schema gap
   ↓
Record proposed change
   ↓
Continue workflow design
   ↓
Consolidate all workflows
   ↓
Review schema changes explicitly
   ↓
Update schema/migrations only if approved
```

---

# 19. Current Business Direction Relevant to the Schema

The business architecture has evolved toward a **job-first** recruitment pipeline.

```text
Job Portals
    ↓
Job Discovery & Extraction
    ↓
Canonical Job
    ↓
Company Resolution
    │
    ├── Company exists
    │       ↓
    │   Reuse company/contact data
    │
    └── Company missing/insufficient
            ↓
      Company Research Agent
            ↓
      Company + Contact enrichment
            ↓
            DB
    │
    └───────────────┐
                    ↓
          Job Qualification
                    ↓
          Application Decision
                    ↓
          Application Agent
                    ↓
          Application Result
                    ↓
          Recruiter Outreach
                    ↓
          Follow-up / Lifecycle
```

Parallel path:

```text
Job Discovery
    ↓
Walk-in Detection
    ↓
Walk-in Qualification
    ↓
User Notification
```

Two primary AI agents:

```text
Company Research / Contact Discovery Agent
    ↓
Research company + discover legitimate recruitment contacts

Application Agent
    ↓
Complete online job applications
```

Both may initially use one shared browser automation capability.

---

# 20. Explicitly Deferred

The following are not finalized yet:

- Authentication enforcement
- Authorization enforcement
- Hiring Analysis
- Worker/job queue architecture
- Scheduler architecture
- Browser-agent implementation architecture
- External integration architecture
- Recruitment email monitoring implementation
- Advanced outreach channels
- Dashboard architecture
- Chatbot behavior
- Schema additions emerging from workflow design

These will be addressed after the core business workflows are finalized.
