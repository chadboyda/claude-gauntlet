# Gauntlet profile (example)

Copy this file to `~/.config/gauntlet/profile.md` (or point `GAUNTLET_PROFILE` at another path) and replace every placeholder. A project can add `.claude/gauntlet.md` with the same keys to override them for that project. The ask always wins over the profile; the profile wins over the plugin defaults.

Agents read this file as text, so keep the YAML block valid and keep the prose sections short. Leave a key empty rather than guessing: the gauntlet then asks once or uses the neutral default.

```yaml
owner:
  display_name: "<how posts and reports refer to the owner, or empty>"
  time_zone: "<IANA zone, e.g. America/New_York>"
  test_inbox: "<address for real test sends>"

skills:                                # role -> installed skill name (invoked with the Skill tool)
  intent: "<UX reasoning skill with a context mode, e.g. intent:intent>"
  intent_evaluate: "<skill that evaluates UX against intent>"
  inclusion: "<accessibility / inclusion skill>"
  fortify: "<edge-case and states skill, e.g. intent:fortify>"
  craft: "<visual design skill with shape, critique, audit and polish commands, e.g. impeccable>"
  polish: "<interaction and detail polish skill>"
  measure: "<grid and type measurement skill>"
  copy: "<copywriting skill>"
  cro: "<conversion skill>"
  copy_edit: "<copy editing skill>"
  email: "<email copy skill>"
  voice: "<voice / writing style skill>"
  humanize: "<skill that removes AI writing tells>"
  diverge: "<skill that produces many distinct directions>"
  dataviz: "<chart design skill>"
  chart_post: "<skill for metrics posted to the team channel>"
  decisions: "<decision pack skill>"
  simplify: "<code simplification skill>"
  review: "<code review skill on the final commit>"
  plugin_review: "<plugin or skill review skill>"
  workflow_authoring: "workflow-authoring"
  design_system: "<design system skill, if any>"

voice:
  key: "<voice key or profile name the voice skill uses>"
  samples: "<where real samples come from, and how to pull them>"
  samples_max: 3
  registers: "<which samples to use for posts vs customer copy>"
  must_run: []                            # voice-skill steps every run must list in steps_run, e.g. ["check_ai_tells"]

brand:
  culture_terms: { "<audience>": "<how to address them>" }
  vocabulary: { say: ["<preferred term>"], never: ["<term to avoid>"] }
  logo_rules: "<logo and mascot rules>"
  exemplars: ["<our best screens or pages>", "<best-in-class references>"]
  campaign_assets: "<where campaign brand assets live>"

art:
  models: { default: "<image model>", edit: "<edit model>", people: "<model for photo-real people>" }
  banned_models: ["<model never to use>"]
  provider: "<how images are generated and billed>"
  budget_usd_per_run: null

bans:
  fonts: ["<font>"]
  palettes: ["<palette>"]
  copy_terms: ["<term never allowed in copy>"]
  tropes: ["<visual trope>"]

review:
  tools: ["<review tool 1>", "<review tool 2>"]   # simplify first, then ONE of these on the final commit
  banned: ["<review method never to use>"]
  local_timebox_minutes: 10
  pushes_per_round: 1

ship:
  repos: [{ key: "<repo>", path: "<local path>", deploy: "<deploy steps or doc>" }]
  worktree_root: "<where worktrees go>"
  staging: "<how to get and claim a staging env>"
  deploy_doc: "<runbook path>"
  live_urls: ["<base urls>"]
  error_watch: "<where to watch errors after deploy>"
  watch_minutes: { default: 30, strict: 60 }
  freeze_calendar: ["<date range: what is frozen>"]
  ci_claim: "<how to claim a shared env, and how long to wait>"
  infra_status: "<where infra status and holds are posted>"
  deploy_notes: "<where deploy notes are posted>"
  hours_rule: "<when deploys are and are not OK>"
  merge_equals_deploy: true

paths:
  runs_root: "<folder for run folders, never /tmp>"
  screenshots_root: "<folder for screenshots, one subfolder per topic>"
  approved_mocks: "<folder for approved mock sources>"

hooks:                                 # session hooks (scripts/session_hooks.py)
  stop: true                           # keep the owner's session on finished or stalled runs until someone acts
  stop_max_blocks: 3                   # forced turns in a row while the open runs do not change
  stop_cwds: []                        # only sessions under these folders; empty: every session
  max_age_days: 3                      # older runs are history
  stalled_hours: 6                     # no outcome and nothing written this long: stalled
  design_brief: false                  # true: UI briefs to agents must name the design skills above

tracker:
  name: "<task tracker>"
  register: "<how to create a task with done_when>"

delivery:
  owner_review: "local-html"          # zoomable review page opened in the browser
  reports: "artifact"                 # proposals, plans, reports
  team: "<team doc surface>"
  decisions: "<decision pack skill, if any>"
  deliver_within_minutes: 15
  open_command: "<how to open the review page for the owner; <file> is the page>"   # run only by scripts/open-review.py: once, never for smoke, test or headless runs

messaging:
  post_tool: "<tool that posts as the owner>"
  fallback_tool: "<fallback tool>"
  fallback_notice: true               # tell the owner when the fallback was used
  list_format: "<how lists are sent so they render>"
  ack_requester: "<how to acknowledge a request in a thread>"

comms:
  bans: ["<word or pattern never posted as the owner>"]
  rules: ["<rule, e.g. first person singular for the owner's own work>"]

permissions:
  deploy: false
  flags_on_after_live: false
  fix_real_bugs_without_asking: false
  post_requested_pr_reviews: false
  merge_own_tool_prs: false
  test_sends_without_asking: false
  act_then_report: false
  tighten_or_block_needs_ask: true

risk:
  strict: ["checkout", "payments", "refunds", "auth", "email_send", "prod_write"]
  final_signoff: { "<area>": "<who signs off>" }

stop_at: { build: "live", design: "preview", strict: "preview" }

sizing:
  s: "one surface, existing components, a concrete note"
  l: "several surfaces or repos, strategy, campaigns"

readability:
  phone_screens_max: 8                    # G5: the most phone screens (at 390) a brief may budget without the owner's OK

concurrency: { headless_browsers: 6, perf_traces: 1, workflows: 4, test_suites_per_repo: 1, test_suites_total: 2 }
spend: { per_run_usd: null, per_paid_batch_usd: null }

people:
  designers_build_as_drawn: ["<designer role or name>"]
  signoff: { "<area>": "<role or name>" }
  ground_truth_labelers: { "<pipeline>": "<role or name>" }
  infra_owner: "<who to ask about infrastructure claims>"

history:
  decisions_ledger: "<path>"
  memory_dir: "<path>"
  transcripts: "<path>"
  threads: "<where team threads are searched>"

redaction: { internal: "none", partners: "strict", public: "strict", hide_staff_names_in_admin: true }

audiences: ["<cold-reader persona 1>", "<cold-reader persona 2>", "<cold-reader persona 3>"]

portability_terms: ["<personal or company term the portability scrub must never find>"]

anti_exemplars:                           # G3: real captures (PNG) of rejected work; the brand lens builds a side-by-side with the nearest one
  dir: "~/.config/gauntlet/anti-exemplars"
  items:
    - label: "<what was wrong, in a few words>"
      path: "~/.config/gauntlet/anti-exemplars/<capture>.png"
  text_only: ["<anti-exemplars with no capture yet>"]

calibration:                              # G4: at least 2 accepted and 2 rejected files on disk, or taste panels are advisory
  accepted:
    - label: "<name>"
      quote: "<the owner's words>"
      path: "<absolute or ~ path to a PNG>"
  rejected:
    - label: "<name>"
      quote: "<the owner's words>"
      path: "<absolute or ~ path to a PNG>"

shell_rules: ["<shell rule every agent brief carries>"]
```

## Owner rubric

Short label plus the owner's verbatim quote, one per line. The owner-rubric lens quotes these in its findings. Add to it after every run (`/gauntlet learn`).

- **<label>**: "<verbatim quote>"

## Anti-exemplars

Looks and patterns the owner rejected, with where to find an example. G3 compares results against these.

- <description> (<path or link to an example>)

## Calibration set

The set lives in `calibration:` in the YAML block, with a real file path for each artifact. A taste lens counts only when it scores at least 2 accepted and 2 rejected files that exist and ranks every accepted one above every rejected one. Otherwise its scores are advisory and the owner picks; the run says so in its result.

## Standing rules

Rules that bind every run beyond the YAML keys above, one line each.

- <rule>
