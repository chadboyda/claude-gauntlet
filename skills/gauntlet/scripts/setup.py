#!/usr/bin/env python3
"""Gauntlet setup: find the installed skills that fill each gauntlet role, write the profile's skill map, and plan or run
installs of the public skills in registry.json for the roles left empty (stdlib only).

Usage:
  setup.py plan    [--json]            readiness and install plan; writes nothing
  setup.py write   [--json]            write the skill map into the profile (creates a minimal profile if none), then plan
  setup.py install --yes [--only A,B]  run the install commands for the empty roles (only after the user said yes);
                                       --only limits it to these plugin or skill names
  setup.py choice  all|pick|skip       record the user's answer to the install question (never asked again until setup)
  setup.py status  [--json]            profile path, whether it exists, the recorded choice, whether setup ran
  setup.py verify-public               fetch every registry source without a login; fails on any that is not public
  setup.py nudge                       SessionStart hook: a one-time hint to run /gauntlet setup when there is no profile
  setup.py --self-test                 built-in checks (matching, registry schema, no private sources)

Paths: the profile is ${GAUNTLET_PROFILE:-~/.config/gauntlet/profile.md}; state is ${GAUNTLET_STATE:-~/.config/gauntlet/state.json}.
Installed skills are read from ~/.claude/skills, ~/.claude/plugins/installed_plugins.json (skills and commands of each
enabled, user-scoped plugin) and the Claude Code built-ins the registry names. The profile is shared by every project, so
project-only skills and project-scoped plugins are never written into it (map those in the project's .claude/gauntlet.md).
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTRY = HERE.parent / "registry.json"
sys.path.insert(0, str(HERE))
import gauntlet_profile  # noqa: E402

PLACEHOLDER = re.compile(r"^\s*<.*>\s*$")


def home():
    return Path(os.environ.get("HOME") or Path.home())


def profile_path():
    return Path(os.environ.get("GAUNTLET_PROFILE") or home() / ".config/gauntlet/profile.md").expanduser()


def state_path():
    return Path(os.environ.get("GAUNTLET_STATE") or home() / ".config/gauntlet/state.json").expanduser()


def load_registry(path=REGISTRY):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_state():
    try:
        return json.loads(state_path().read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return {}


def write_state(**kv):
    st = read_state()
    st.update(kv)
    p = state_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(st, indent=2) + "\n", encoding="utf-8")
    return st


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ---- scanning -------------------------------------------------------------------------------------------------------

def _frontmatter(md):
    try:
        raw = Path(md).read_text(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        return {}
    m = re.match(r"^---\s*\n(.*?)\n---", raw, re.S)
    out = {}
    if m:
        for line in m.group(1).splitlines():
            k, sep, v = line.partition(":")
            if sep and not line.startswith((" ", "\t")):
                out[k.strip()] = v.strip().strip("\"'")
    return out


def _skills_in(d, prefix=""):
    out = {}
    d = Path(d)
    if not d.is_dir():
        return out
    for sub in sorted(d.iterdir()):
        md = sub / "SKILL.md"
        if sub.name.startswith(".") or not md.exists():
            continue
        fm = _frontmatter(md)
        if fm.get("disable-model-invocation", "").lower() == "true":
            continue  # the Skill tool cannot run it, so it can never fill a role
        name = fm.get("name") or sub.name
        out[f"{prefix}{name}"] = fm.get("description", "")
    return out


def scan(project=None, registry=None):
    """{skill name: description} for every skill the Skill tool can call."""
    reg = registry or load_registry()
    found = {}
    claude = home() / ".claude"
    found.update(_skills_in(claude / "skills"))
    if project:
        found.update(_skills_in(Path(project) / ".claude/skills"))
    disabled = set()
    enabled = {}
    for f in [claude / "settings.json"] + ([Path(project) / ".claude/settings.json", Path(project) / ".claude/settings.local.json"] if project else []):
        try:
            enabled.update(json.loads(Path(f).read_text(encoding="utf-8")).get("enabledPlugins") or {})
        except Exception:  # noqa: BLE001
            pass
    disabled = {k for k, v in enabled.items() if v is False}
    try:
        inst = json.loads((claude / "plugins/installed_plugins.json").read_text(encoding="utf-8"))
        plugins = inst.get("plugins", inst) if isinstance(inst, dict) else {}
    except Exception:  # noqa: BLE001
        plugins = {}
    here = Path(project).resolve() if project else None
    for key, entries in plugins.items():
        if key in disabled or not isinstance(entries, list):
            continue
        plugin = key.split("@")[0]
        for e in entries:
            # a project- or local-scoped install counts only inside its own project; user-scoped installs count everywhere
            scope = (e or {}).get("scope") or "user"
            if scope != "user":
                pp = (e or {}).get("projectPath")
                if not here or not pp or not (here == Path(pp).resolve() or Path(pp).resolve() in here.parents):
                    continue
            root = Path(str((e or {}).get("installPath") or ""))
            if not root.is_dir():
                continue
            found.update(_skills_in(root / "skills", f"{plugin}:"))
            cmds = root / "commands"
            if cmds.is_dir():
                for c in sorted(cmds.glob("*.md")):
                    cfm = _frontmatter(c)
                    if cfm.get("disable-model-invocation", "").lower() != "true":
                        found[f"{plugin}:{c.stem}"] = cfm.get("description", "")
    for b in reg.get("claude_code_builtins", []):
        found.setdefault(b, "Claude Code built-in")
    return found


# ---- matching -------------------------------------------------------------------------------------------------------

def _installed_name(skill, installed):
    """The name the Skill tool knows for a registry skill: exact, or the plugin-qualified form of a bare name."""
    if skill in installed:
        return skill
    if ":" not in skill and f"{skill}:{skill}" in installed:
        return f"{skill}:{skill}"
    return ""


def _keyword_match(role, spec, installed, taken, registry_plugins=()):
    best, best_score = "", 0
    for name, desc in installed.items():
        # a registry plugin's skills fill only the roles the registry names them for (intent:measure is a UX-metrics
        # skill, not grid measurement), so they never win a keyword match
        if name.startswith("gauntlet:") or name in taken or name.split(":")[0] in registry_plugins and ":" in name:
            continue
        short = name.split(":")[-1].lower()
        name_hits = sum(1 for k in spec.get("match", []) if k.lower() in short)
        if not name_hits:
            continue
        score = 3 * name_hits + sum(1 for k in spec.get("match", []) if k.lower() in (desc or "").lower())
        if score > best_score or (score == best_score and best and len(name) < len(best)):
            best, best_score = name, score
    return best


def match(installed, profile_skills=None, registry=None):
    """{role: {skill, how, note?}}; how is profile, registry, match, built-in, basic or skipped."""
    reg = registry or load_registry()
    prof = profile_skills or {}
    builtins = set(reg.get("claude_code_builtins", []))
    reg_plugins = {o["plugin"] for sp in reg["roles"].values() for o in sp.get("options", []) if o.get("plugin")}
    out, taken = {}, set()
    for role, spec in reg["roles"].items():
        val = prof.get(role)
        if isinstance(val, str) and val.strip() and not PLACEHOLDER.match(val):
            note = "" if _installed_name(val.strip(), installed) else "not found among installed skills"
            out[role] = {"skill": val.strip(), "how": "profile", **({"note": note} if note else {})}
            continue
        hit = next((_installed_name(o["skill"], installed) for o in spec.get("options", []) if _installed_name(o["skill"], installed)), "")
        if hit:
            out[role] = {"skill": hit, "how": "registry"}
        else:
            kw = _keyword_match(role, spec, installed, taken, reg_plugins)
            fb = spec.get("fallback") or ""
            if kw and kw not in builtins:
                out[role] = {"skill": kw, "how": "match"}
            elif fb and fb in builtins:
                out[role] = {"skill": fb, "how": "built-in"}
            elif fb:
                out[role] = {"skill": fb, "how": "basic"}
            else:
                out[role] = {"skill": "", "how": "skipped"}
        if out[role]["skill"]:
            taken.add(out[role]["skill"])
    return out


def plan(mapping, registry=None):
    """Install steps for the roles without a real skill: [{key, roles, skill, source, commands}] (deduplicated)."""
    reg = registry or load_registry()
    steps = {}
    for role, m in mapping.items():
        if m["how"] not in ("basic", "built-in", "skipped"):
            continue
        for o in reg["roles"][role].get("options", [])[:1]:
            key = o.get("plugin") or o["skill"]
            st = steps.setdefault(key, {"key": key, "roles": [], "skill": o["skill"], "source": o["source"], "what": o.get("what", ""), "commands": o["install"]})
            st["roles"].append(role)
    return list(steps.values())


def readiness(mapping, registry=None):
    reg = registry or load_registry()
    core = [r for r, s in reg["roles"].items() if not s.get("optional")]
    real = [r for r in core if mapping[r]["how"] in ("profile", "registry", "match", "built-in")]
    return {"core_roles": len(core), "covered": len(real),
            "basic": [r for r in core if mapping[r]["how"] == "basic"],
            "optional_skipped": [r for r, s in reg["roles"].items() if s.get("optional") and mapping[r]["how"] == "skipped"]}


def render(mapping, steps, ready):
    lines = [f"Gauntlet readiness: {ready['covered']} of {ready['core_roles']} core roles use a real skill."]
    for role, m in mapping.items():
        note = f"  ({m['note']})" if m.get("note") else ""
        lines.append(f"  {role:<20} {m['how']:<9} {m['skill'] or '-'}{note}")
    if ready["basic"]:
        lines.append(f"These use the plugin's built-in basics: {', '.join(ready['basic'])}.")
    if ready["optional_skipped"]:
        lines.append(f"Optional roles skipped until you map them: {', '.join(ready['optional_skipped'])}.")
    if steps:
        lines.append("Recommended public skills for the empty roles:")
        for s in steps:
            lines.append(f"  {s['key']} -> {', '.join(s['roles'])}  ({s['source']})")
            lines += [f"    {c}" for c in s["commands"]]
    return "\n".join(lines)


# ---- profile writing ------------------------------------------------------------------------------------------------

def skills_yaml(mapping):
    out = ["skills:                                # role -> installed skill (written by /gauntlet setup; edit freely)"]
    for role, m in mapping.items():
        if m["how"] in ("profile", "registry", "match"):
            out.append(f'  {role}: "{m["skill"]}"')
        else:
            why = {"basic": "built-in basic", "built-in": "Claude Code built-in", "skipped": "optional, skipped"}[m["how"]]
            out.append(f'  {role}: ""{" " * max(1, 18 - len(role))}# {why}{": " + m["skill"] if m["skill"] else ""}')
    return "\n".join(out) + "\n"


MINIMAL = """# Gauntlet profile

Written by `/gauntlet setup`. Every other key in `profile.example.md` (in the plugin) is optional: add the ones you
need. Leave a key out rather than guessing; the gauntlet then asks once or uses its neutral default.

```yaml
{skills}
paths:
  runs_root: "~/gauntlet-runs"
```
"""


def write_profile(mapping):
    p = profile_path()
    block = skills_yaml(mapping)
    if p.exists():
        raw = p.read_text(encoding="utf-8")
        new, n = re.subn(r"(?ms)^skills:[^\n]*\n(?:(?:[ \t]+[^\n]*|[ \t]*)\n)*?(?=^\S)", block + "\n", raw, count=1)
        if not n:
            new = re.sub(r"```ya?ml\s*\n", lambda m: m.group(0) + block + "\n", raw, count=1)
        p.write_text(new, encoding="utf-8")
    else:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(MINIMAL.format(skills=block.rstrip("\n")), encoding="utf-8")
    return p


def current(project=None):
    """The global profile is shared by every project, so it is matched against user-wide skills only: a skill that
    exists only in one project's .claude/skills or a project-scoped plugin is never written into it."""
    reg = load_registry()
    installed = scan(None, reg)
    prof = gauntlet_profile.load(profile_path())
    mapping = match(installed, (prof.get("skills") if isinstance(prof.get("skills"), dict) else {}), reg)
    steps = plan(mapping, reg)
    return reg, mapping, steps, readiness(mapping, reg)


# ---- installs -------------------------------------------------------------------------------------------------------

def install(only=None):
    _, mapping, steps, _ = current(os.getcwd())
    wanted = [s for s in steps if only is None or s["key"] in only or s["skill"] in only]
    results = []
    for s in wanted:
        ok = True
        for cmd in s["commands"]:
            r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=300)
            out = (r.stdout + r.stderr).strip()
            # adding a marketplace or cloning twice is not a failure
            if r.returncode != 0 and not re.search(r"already (exists|added|installed)|already a marketplace", out, re.I):
                ok = False
            results.append({"key": s["key"], "cmd": cmd, "exit": r.returncode, "out": out[-400:]})
        results.append({"key": s["key"], "ok": ok})
    write_state(installed_at=now(), installed=[s["key"] for s in wanted])
    return results


# ---- CLI ------------------------------------------------------------------------------------------------------------

def nudge():
    st = read_state()
    if profile_path().exists() or st.get("nudged_at") or st.get("setup_at"):
        return 0
    write_state(nudged_at=now())
    msg = ("Gauntlet is installed. Run /gauntlet setup to map your installed skills to its roles and see which public "
           "skills would fill the rest (it asks before installing anything). /gauntlet also runs setup by itself the first time.")
    print(json.dumps({"systemMessage": msg, "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": msg}}))
    return 0


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[1], argv[2:]
    as_json = "--json" in rest
    if cmd == "--self-test":
        return self_test()
    if cmd == "nudge":
        return nudge()
    if cmd == "verify-public":
        errs = verify_public(load_registry())
        print("\n".join(errs) if errs else "every registry source is public")
        return 1 if errs else 0
    if cmd == "status":
        st = read_state()
        info = {"profile": str(profile_path()), "profile_exists": profile_path().exists(), "choice": st.get("choice", ""),
                "setup_at": st.get("setup_at", ""), "state": str(state_path())}
        print(json.dumps(info, indent=2) if as_json else "\n".join(f"{k}: {v}" for k, v in info.items()))
        return 0
    if cmd == "choice":
        if not rest or rest[0] not in ("all", "pick", "skip"):
            print("usage: setup.py choice all|pick|skip")
            return 2
        write_state(choice=rest[0], choice_at=now())
        print(f"recorded install choice: {rest[0]}")
        return 0
    if cmd == "install":
        if "--yes" not in rest:
            print("refused: install runs only after the user said yes (pass --yes)")
            return 2
        only = None
        if "--only" in rest:
            i = rest.index("--only")
            only = {x.strip() for x in (rest[i + 1] if i + 1 < len(rest) else "").split(",") if x.strip()}
            if not only:
                print("refused: --only needs at least one plugin or skill name")
                return 2
        res = install(only)
        print(json.dumps(res, indent=2))
        print("Installed. New plugins and skills load after /reload-plugins (or /reload-skills for skill folders); then run /gauntlet setup again to map them.")
        return 0 if all(r.get("ok", True) for r in res) else 1
    if cmd in ("plan", "write"):
        reg, mapping, steps, ready = current(os.getcwd())
        wrote = ""
        if cmd == "write":
            wrote = str(write_profile(mapping))
            write_state(setup_at=now())
        if as_json:
            print(json.dumps({"profile": wrote or str(profile_path()), "roles": mapping, "readiness": ready, "install": steps}, indent=2))
        else:
            print(render(mapping, steps, ready))
            if wrote:
                print(f"Wrote the skill map to {wrote}.")
        return 0
    print(__doc__)
    return 2


# ---- self-test ------------------------------------------------------------------------------------------------------

LOCAL = re.compile(r"(^|[\s\"'])(/Users/|/home/|~/|[A-Za-z]:\\\\)")


def private_terms():
    """The owner's private terms: the profile's portability_terms plus GAUNTLET_PRIVATE_TERMS (comma-separated)."""
    terms = [t for t in (os.environ.get("GAUNTLET_PRIVATE_TERMS") or "").split(",") if t.strip()]
    prof = gauntlet_profile.load(profile_path())
    pt = prof.get("portability_terms")
    if isinstance(pt, dict):
        pt = [x for v in pt.values() for x in (v if isinstance(v, list) else [v])]
    terms += [str(t) for t in (pt or []) if str(t).strip()]
    return [t.strip() for t in terms]


def verify_public(reg):
    """Fetch every source anonymously; a repo that is not publicly readable is an error."""
    import urllib.request
    errs = []
    repos = {o["source"].split("github.com/")[1] for s in reg["roles"].values() for o in s.get("options", [])}
    repos |= {m["repo"] for m in reg.get("marketplaces", {}).values()}
    for repo in sorted(repos):
        req = urllib.request.Request(f"https://api.github.com/repos/{repo}", headers={"User-Agent": "gauntlet-registry-check"})
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                if json.load(r).get("private") is not False:
                    errs.append(f"{repo} is not public")
        except Exception as e:  # noqa: BLE001
            errs.append(f"{repo} is not readable without a login ({e})")
    return errs


def check_registry(reg, terms=()):
    errs = []
    if not isinstance(reg.get("roles"), dict) or not reg["roles"]:
        return ["registry has no roles"]
    builtins = set(reg.get("claude_code_builtins", []))
    for role, s in reg["roles"].items():
        for k in ("optional", "purpose", "match", "options"):
            if k not in s:
                errs.append(f"{role}: missing {k}")
        fb = s.get("fallback")
        if not s.get("optional") and not fb:
            errs.append(f"{role}: a core role needs a fallback")
        if fb and fb not in builtins and not (HERE.parent.parent / fb.replace("gauntlet:", "") / "SKILL.md").exists():
            errs.append(f"{role}: fallback {fb} is neither a Claude Code built-in nor a basic skill in this plugin")
        for o in s.get("options", []):
            for k in ("skill", "kind", "source", "what", "install"):
                if not o.get(k):
                    errs.append(f"{role}: option {o.get('skill')} missing {k}")
            if not re.match(r"^https://github\.com/[\w.-]+/[\w.-]+$", o.get("source", "")):
                errs.append(f"{role}: option {o.get('skill')} source is not a public GitHub URL")
            if o.get("kind") == "plugin":
                mk = reg.get("marketplaces", {}).get(o.get("marketplace"), {})
                want = [f"claude plugin marketplace add {mk.get('repo')}", f"claude plugin install {o.get('plugin')}@{o.get('marketplace')}"]
                if not mk or o.get("install") != want:
                    errs.append(f"{role}: option {o.get('skill')} install commands do not match its marketplace")
    for name, mk in (reg.get("marketplaces") or {}).items():
        if mk.get("url") != f"https://github.com/{mk.get('repo')}":
            errs.append(f"marketplace {name} is not a public GitHub repo (directory and private sources are never listed)")
    text = json.dumps(reg)
    for m in LOCAL.finditer(text):
        errs.append(f"registry holds a local path: {m.group(0).strip()!r}")
    for t in terms:
        if re.search(re.escape(t), text, re.I):
            errs.append(f"registry names a private term from the profile's portability_terms: {t!r}")
    return errs


def self_test():
    bad = 0

    def check(name, cond):
        nonlocal bad
        if not cond:
            bad += 1
            print(f"FAIL {name}")

    reg = load_registry()
    errs = check_registry(reg, private_terms())
    check(f"registry schema, public sources, no private terms ({errs})", not errs)
    leaky = json.loads(json.dumps(reg))
    leaky["roles"]["voice"]["options"] = [{"skill": "acme-voice", "kind": "skill-dir", "source": "https://github.com/acme-corp/acme-voice", "what": "x", "install": ["x"]}]
    check("a private term in the registry is caught", any("private term" in e for e in check_registry(leaky, ["acme-corp"])))
    local = json.loads(json.dumps(reg))
    local["marketplaces"]["mine"] = {"repo": "x/y", "url": os.path.join(os.sep, "Users", "me", "plugins")}
    check("a directory marketplace is caught", any("not a public GitHub repo" in e for e in check_registry(local)) and any("local path" in e for e in check_registry(local)))

    with tempfile.TemporaryDirectory() as t:
        os.environ["HOME"] = t
        os.environ.pop("GAUNTLET_PROFILE", None)
        os.environ.pop("GAUNTLET_STATE", None)
        # a brand-new user: nothing installed but the Claude Code built-ins
        installed = scan(None, reg)
        m = match(installed, {}, reg)
        r = readiness(m, reg)
        check("new user: voice uses the basic skill", m["voice"] == {"skill": "gauntlet:basic-voice", "how": "basic"})
        check("new user: review uses the built-in code-review", m["review"]["how"] == "built-in" and m["review"]["skill"] == "code-review")
        check("new user: optional roles are skipped", m["brand_voice"]["how"] == "skipped" and m["design_system"]["how"] == "skipped")
        check("new user: readiness counts built-ins only", r["covered"] == 4 and len(r["basic"]) == 14)
        steps = plan(m, reg)
        keys = {s["key"] for s in steps}
        check(f"new user: plan recommends the public plugins ({keys})", {"intent", "impeccable", "marketing-skills", "pr-review-toolkit", "make-interfaces-feel-better"} <= keys)
        check("plan lists each plugin once", len(keys) == len(steps))
        # installed plugins and loose skills are found and matched
        root = Path(t) / ".claude"
        for plug, skills in (("intent", ["intent", "evaluate", "include", "fortify", "measure"]), ("marketing-skills", ["copywriting", "cro"])):
            for s in skills:
                d = root / f"plugins/cache/x/{plug}/1/skills/{s}"
                d.mkdir(parents=True)
                (d / "SKILL.md").write_text(f"---\nname: {s}\ndescription: {s} things\n---\n")
        (root / "plugins/cache/x/intent/1/commands").mkdir(parents=True)
        (root / "plugins/installed_plugins.json").write_text(json.dumps({"version": 2, "plugins": {
            "intent@intent": [{"installPath": str(root / "plugins/cache/x/intent/1")}],
            "marketing-skills@marketingskills": [{"installPath": str(root / "plugins/cache/x/marketing-skills/1")}]}}))
        h = root / "skills/my-humanizer"
        h.mkdir(parents=True)
        (h / "SKILL.md").write_text("---\nname: my-humanizer\ndescription: removes ai tells from text\n---\n")
        nd = root / "skills/no-model-humanize"
        nd.mkdir(parents=True)
        (nd / "SKILL.md").write_text("---\nname: no-model-humanize\ndescription: humanize text\ndisable-model-invocation: true\n---\n")
        installed = scan(None, reg)
        check("a skill the model cannot invoke is not a candidate", "no-model-humanize" not in installed)
        m = match(installed, {"voice": "my-voice", "craft": "<design critique skill>"}, reg)
        check("registry option found in an installed plugin", m["intent"] == {"skill": "intent:intent", "how": "registry"})
        check("registry option for copy found", m["copy"]["skill"] == "marketing-skills:copywriting")
        check("a registry plugin's other skills never keyword-match a role", m["measure"]["how"] == "basic")
        check("keyword match finds a loose humanize skill", m["humanize"] == {"skill": "my-humanizer", "how": "match"})
        check("a profile value is kept, and flagged when not installed", m["voice"]["how"] == "profile" and "not found" in m["voice"].get("note", ""))
        check("a <placeholder> profile value counts as unmapped", m["craft"]["how"] == "basic")
        check("covered roles are not in the plan", "intent" not in {s["key"] for s in plan(m, reg)})
        # a disabled plugin is ignored
        (root / "settings.json").write_text(json.dumps({"enabledPlugins": {"intent@intent": False}}))
        check("a disabled plugin is not counted", "intent:intent" not in scan(None, reg))
        # profile writing: new file, then an in-place update keeps the other keys
        m = match(scan(None, reg), {}, reg)
        p = write_profile(m)
        loaded = gauntlet_profile.load(p)
        check("a new profile parses with the skill map", loaded.get("skills", {}).get("copy") == "marketing-skills:copywriting" and loaded["skills"].get("voice") == "")
        check("a new profile sets a runs root outside /tmp", loaded.get("paths", {}).get("runs_root") == "~/gauntlet-runs")
        p.write_text("# mine\n\n```yaml\nowner:\n  time_zone: \"UTC\"\n\nskills:\n  voice: \"old\"\n  craft: \"x\"\n\nvoice:\n  key: \"k\"\n```\n")
        write_profile(match(scan(None, reg), {}, reg))
        loaded = gauntlet_profile.load(p)
        check("an update replaces only the skills block", loaded.get("owner", {}).get("time_zone") == "UTC" and loaded.get("voice", {}).get("key") == "k"
              and loaded["skills"].get("copy") == "marketing-skills:copywriting" and "old" not in p.read_text())
        # state and the one-time nudge
        p.unlink()
        from io import StringIO
        buf, sys.stdout = sys.stdout, StringIO()
        try:
            nudge()
            first = sys.stdout.getvalue()
            sys.stdout = StringIO()
            nudge()
            second = sys.stdout.getvalue()
        finally:
            sys.stdout = buf
        check("nudge speaks once with no profile", "systemMessage" in first and not second)
        write_state(choice="skip")
        check("the install choice is recorded", read_state().get("choice") == "skip")
        check("install refuses without --yes", main(["setup.py", "install"]) == 2)
        check("install refuses an empty --only", main(["setup.py", "install", "--yes", "--only", ""]) == 2 and main(["setup.py", "install", "--yes", "--only"]) == 2)
        # a project-scoped plugin counts only inside its project, and project skills never reach the shared profile
        proj = Path(t) / "proj"
        (proj / ".claude/skills/proj-voice").mkdir(parents=True)
        (proj / ".claude/skills/proj-voice/SKILL.md").write_text("---\nname: proj-voice\ndescription: voice for this project\n---\n")
        d = root / "plugins/cache/x/impeccable/1/skills/impeccable"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("---\nname: impeccable\ndescription: critique\n---\n")
        inst = json.loads((root / "plugins/installed_plugins.json").read_text())
        inst["plugins"]["impeccable@impeccable"] = [{"scope": "project", "projectPath": str(proj), "installPath": str(root / "plugins/cache/x/impeccable/1")}]
        (root / "plugins/installed_plugins.json").write_text(json.dumps(inst))
        check("a project-scoped plugin counts inside its project", "impeccable:impeccable" in scan(str(proj), reg))
        check("a project-scoped plugin does not count elsewhere", "impeccable:impeccable" not in scan(str(Path(t) / "other"), reg) and "impeccable:impeccable" not in scan(None, reg))
        cwd = os.getcwd()
        os.chdir(proj)
        try:
            _, m2, _, _ = current(str(proj))
        finally:
            os.chdir(cwd)
        check("project-only skills never map into the shared profile", m2["voice"]["skill"] != "proj-voice" and m2["craft"]["skill"] != "impeccable:impeccable")
    print("setup self-test: ok" if not bad else f"setup self-test: {bad} failure(s)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
