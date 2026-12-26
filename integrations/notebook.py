"""Export a single committed investigation as a standalone HTML notebook."""

import argparse
import json
import re
import sys
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import research_policy
import xfactor
from integrations import user_context

CERTIFICATE_BYTES = 2048

STYLE = """
:root {
  color-scheme: light dark;
  --paper: #fff;
  --ink: #141826;
  --muted: #4a5470;
  --accent: #163bf4;
  --line: #d7deee;
  --target: #edf1ff;
}
@media (prefers-color-scheme: dark) {
  :root {
    --paper: #10131f;
    --ink: #f1f4ff;
    --muted: #b8c2dc;
    --accent: #a8b9ff;
    --line: #353e5b;
    --target: #20294d;
  }
}
* { box-sizing: border-box; }
body {
  margin: 0;
  border-top: .375rem solid #163bf4;
  background: var(--paper);
  color: var(--ink);
  font: 1.0625rem/1.6 system-ui, sans-serif;
}
header, main { max-width: 48rem; margin-inline: auto; padding-inline: clamp(1rem, 4vw, 2rem); }
header { padding-block-start: clamp(1.25rem, 5vw, 2.75rem); }
header > p { color: var(--muted); font-size: .9375rem; margin: .65rem 0 .9rem; }
main { padding-block: .25rem 3rem; }
h1, h2, h3 { color: var(--ink); line-height: 1.18; }
h1 { font-size: clamp(2.25rem, 6vw, 3.5rem); letter-spacing: -.045em; margin: 0; }
h2 { font-size: clamp(1.5rem, 3vw, 2rem); letter-spacing: -.025em; margin: 0 0 .7em; }
h3 { font-size: 1.125rem; margin: 1.2em 0 .5em; }
section { border-top: 1px solid var(--line); margin-top: 1.5rem; padding-top: 1.5rem; }
section:first-child { margin-top: .5rem; }
p { margin-block: .65em 1em; }
p, li, dt, dd, summary, code { overflow-wrap: anywhere; }
p, dd { white-space: pre-wrap; }
a { color: var(--accent); text-underline-offset: .18em; }
a:hover { text-decoration-thickness: .125em; }
:focus-visible { outline: 3px solid var(--accent); outline-offset: 3px; }
a:focus-visible { outline-offset: 2px; }
:target { scroll-margin-block: 1rem; background: var(--target); }
nav ul {
  display: flex;
  flex-wrap: wrap;
  list-style: none;
  gap: .125rem 1.125rem;
  margin: 0;
  padding: 0;
}
nav a { display: inline-block; padding-block: .55rem; font-size: .9375rem; font-weight: 600; }
details { border-top: 1px solid var(--line); }
details + :not(details) { margin-top: 1rem; }
details > :not(summary) { margin-inline-start: 1rem; }
summary {
  display: list-item;
  min-block-size: 2.75rem;
  padding-block: .6rem;
  color: var(--accent);
  font-weight: 600;
  cursor: pointer;
}
summary:hover { text-decoration: underline; text-underline-offset: .18em; }
article + article, aside { border-top: 1px solid var(--line); margin-top: 1.5rem; }
dl { margin-block: .7rem 1rem; }
dl:empty { display: none; }
dt { color: var(--muted); font-size: .9375rem; font-weight: 650; }
dd { margin: .1rem 0 .65rem; }
@media (min-width: 42rem) {
  dl { display: grid; grid-template-columns: minmax(0, 10rem) minmax(0, 1fr); gap: .5rem 1.25rem; }
  dt { padding-top: .1rem; }
  dd { margin: 0; }
}
.skip {
  position: absolute;
  inset-inline-start: 1rem;
  top: -5rem;
  z-index: 1;
  padding: .55rem .75rem;
  background: var(--paper);
}
.skip:focus { top: 1rem; }
@media print {
  :root {
    color-scheme: light;
    --paper: #fff;
    --ink: #000;
    --muted: #282828;
    --accent: #282828;
    --line: #a9a9a9;
    --target: transparent;
  }
  body { border: 0; font-size: 11pt; }
  header, main { max-width: none; padding: 0; }
  .skip, nav { display: none; }
  h1 { font-size: 24pt; }
  h2 { font-size: 16pt; }
  h1, h2, h3, dt, summary { break-after: avoid; }
  p, dd { orphans: 3; widows: 3; }
}
"""


def e(value):
    return escape(str(value))


def field(label, value):
    if value:
        return f"<dt>{e(label)}</dt><dd>{e(value)}</dd>"
    return ""


def items(values):
    if values:
        return "<ul>" + "".join(f"<li>{e(value)}</li>" for value in values) + "</ul>"
    return ""


def source_location(url):
    """Display a public identifier without exposing URL credentials or local paths."""
    if (not isinstance(url, str) or "\\" in url
            or any(not c.isprintable() or c.isspace() for c in url)):
        return ""
    try:
        parts = urlsplit(url)
        if parts.scheme not in {"http", "https"} or parts.username is not None or not parts.hostname:
            return ""
        host = parts.hostname.encode("idna").decode("ascii")
        labels = host.rstrip(".").split(".")
        if (len(labels) < 2 or labels[-1] in {"localhost", "local", "internal", "lan", "home", "arpa"}
                or not re.fullmatch(r"[a-z]{2,63}|xn--[a-z0-9-]+", labels[-1])
                or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
                or parts.port not in {None, 443 if parts.scheme == "https" else 80}):
            return ""
        return f"{parts.scheme}://{host}{parts.path}"
    except (TypeError, ValueError, UnicodeError):
        return ""


def source_note(source, index):
    if isinstance(source, str):
        detail = field("Recorded location", source_location(source))
        title = f"Source {index}"
    elif isinstance(source, dict):
        url = source.get("url", "")
        location = source_location(url)
        location_field = ""
        if location:
            shortened = " (query or fragment omitted)" if "?" in url or "#" in url else ""
            location_field = (f'<dt>Recorded location</dt><dd><a rel="noreferrer" href="{e(location)}">'
                              f'{e(location)}</a>{shortened}</dd>')
        detail = (
            location_field
            + field("Date or version", source.get("version") or source.get("checked_on"))
            + field("Accessed", source.get("accessed_on"))
            + field("Recorded observation", source.get("observation") or source.get("status"))
        )
        title = source.get("title") or f"Source {index}"
    else:
        return ""
    return f"<p><strong>{e(title)}</strong></p><dl>{detail}</dl>"


def assessment_html(assessment, number):
    phase = assessment["phase"].title()
    text = (
        f"<p>{e(phase)} assessment recorded {e(assessment['recorded_on'])}. "
        "Source coverage was reported by the research model.</p><dl>"
        + field("Search scope", assessment["scope"])
        + field("Candidate assessed", assessment.get("candidate"))
    )
    for area, entry in assessment["coverage"].items():
        text += field(area.title(), f"{entry['status'].replace('_', ' ')} · {entry['detail']}")
    text += "</dl>"
    for index, source in enumerate(assessment["sources"], 1):
        text += f'<div id="source-{number}-{index}">{source_note(source, index)}</div>'
    return text


def check_html(check):
    if check.get("needs_recheck"):
        return "<p>Unresolved. A recorded verification input changed or could not be read.</p>"
    label = check["status"].capitalize()
    if label == "Verified" and check.get("verifier_scope") == "claim":
        label = "Claim verified"
    summary = (
        f"<p><strong>{e(label)}.</strong> {e(check['detail'])}</p>"
        + f"<dl>{field('Checker statement', check.get('verified_claim'))}</dl>"
    )
    fingerprints = check.get("evidence_sha256", {})
    if fingerprints:
        summary += "<details><summary>Verification input fingerprints</summary><dl>"
        for number, (name, digest) in enumerate(fingerprints.items(), 1):
            summary += field(f"Input {number} · {Path(name).name}", f"SHA-256 {digest}")
        summary += "</dl></details>"
    return summary


def decision_html(change, number, history, assessed_sources):
    evidence = []
    for ref in change["evidence"]:
        if type(ref) is int and 1 <= ref < number:
            anchor, title = f"attempt-{ref}", f"Attempt {ref}"
            check = history[ref - 1]["check"]
            context = f"Checker at that attempt · {check['status']}. {check['detail']}"
        elif isinstance(ref, str) and ref in assessed_sources:
            anchor, source = assessed_sources[ref]
            title = source["title"]
            observation = source.get("observation") or source.get("status")
            context = f"Model-reported source observation · {observation}" if observation else ""
        else:
            continue
        detail = f"<p>{e(context[:500])}</p>" if context else ""
        evidence.append(f'<li><a href="#{anchor}">{e(title)}</a>{detail}</li>')
    references = "<ul>" + "".join(evidence) + "</ul>" if evidence else ""
    record = (
        "<dl>"
        + field("Transition", f"{change['previous'].capitalize()} → {change['mode']}")
        + field("Reason", change["rationale"])
        + field("Next test", change["next_test"])
        + "</dl>"
    )
    heading = f'<h3 id="decision-{number}" tabindex="-1">Change of approach</h3>'
    return '<section aria-labelledby="decision-' + str(number) + '">' + heading + record + references + "</section>"


def certificate_html(certificate, number, include):
    if certificate is None:
        return ""
    summary = ""
    if include:
        payload = json.dumps(certificate, ensure_ascii=False).encode("utf-8", errors="backslashreplace")
        if len(payload) <= CERTIFICATE_BYTES:
            summary = field("Submitted certificate (JSON)", payload.decode("utf-8"))
        else:
            summary = field("Submitted certificate", "The full certificate exceeds the 2 KiB inline limit.")
    return (summary + '<dt>Full certificate and current assessment</dt><dd>'
            f'<code>python3 xfactor.py status RUN --attempt {number}</code><br>'
            'From the Z-Factor checkout, replace RUN with the original run directory.</dd>')


def render(state, check, exported_at, include_certificates=()):
    history = state["history"]
    for number in include_certificates:
        if not 1 <= number <= len(history) or history[number - 1]["response"].get("certificate") is None:
            raise ValueError(f"Attempt {number} has no submitted certificate.")
    pathway, intake, pending_novelty, _ = research_policy.current(state)
    count = len(history)
    scope = state.get("config", {}).get("brief") or state.get("model_brief") or {}
    status = "Needs recheck" if (check or {}).get("needs_recheck") else state["status"].capitalize()
    latest_affected = user_context.affects(state, count)
    recorded = xfactor.recorded_check(state)
    rechecks = {}
    latest_recheck = None
    for index, record in enumerate(state.get("rechecks", []), 1):
        rechecks.setdefault(record["attempt"], []).append((index, record["check"]))
        if record["check"] is recorded and record["attempt"] == count:
            latest_recheck = index
    navigation = ['<li><a href="#question">Question</a></li>', '<li><a href="#finding">Assessment</a></li>']
    if count:
        navigation.append('<li><a href="#history">Attempt history</a></li>')

    body = [
        '<a class="skip" href="#question">Skip to the research question</a><header>',
        "<h1>Research notebook</h1>",
        (f"<p>{e(status)} · {count} of {e(state['steps'])} attempts committed<br>"
        f"Exported <time datetime=\"{e(exported_at.isoformat())}\">"
        f"{e(exported_at.strftime('%Y-%m-%d %H:%M UTC'))}</time></p>"),
        '<nav aria-label="Notebook sections"><ul>' + "".join(navigation) + "</ul></nav></header>",
        '<main><section aria-labelledby="question"><h2 id="question" tabindex="-1">Research question</h2>',
        f"<p>{e(state['objective'])}</p>",
    ]
    if isinstance(scope, dict) and scope:
        label = "Configured scope" if state["config"].get("brief") else "Model-reported scope"
        body += [
            f"<h3>{label}</h3><dl>",
            field("Statement", scope.get("statement")),
            field("Recorded prior status", scope.get("prior_status")),
            field("As of", scope.get("as_of")),
            "</dl>",
        ]
        for key, title in (("assumptions", "Assumptions"), ("success_criteria", "Success criteria")):
            if scope.get(key):
                body += [f"<h3>{title}</h3>", items(scope[key])]
    configured_sources = state["config"].get("sources") or scope.get("sources", [])
    if configured_sources:
        body.append("<details><summary>Sources recorded for the question</summary>")
        for index, source in enumerate(configured_sources, 1):
            body.append(source_note(source, index))
        body.append("</details>")
    body += ['</section><section aria-labelledby="finding"><h2 id="finding">Assessment at export</h2>']
    if check:
        if latest_affected:
            body.append(f"<p>{e(user_context.PENDING_REVIEW)}</p>")
        body.append(check_html(check))
        if latest_recheck:
            body.append(f'<p><a href="#recheck-{latest_recheck}">Recorded independent recheck</a></p>')
        else:
            body.append(f'<p><a href="#attempt-{count}">Latest submitted attempt</a></p>')
    else:
        body.append("<p>No checker assessment has been committed.</p>")
    pathway = xfactor.pathway_view(state, pathway)
    approach = e(pathway["mode"].capitalize())
    if pathway.get("attempt"):
        approach = f'<a href="#decision-{pathway["attempt"]}">{approach}</a>'
    if pathway.get("origin") == "operator":
        approach += " (requested by the operator)"
    body.append(f"<p>Research approach · {approach}</p>")
    if pathway.get("needs_review"):
        body.append(f"<p>{e(pathway['review_reason'])}</p>")
    if intake:
        validity = " · refresh due" if research_policy.intake_expired(intake) else ""
        body.append(
            f'<p><a href="#attempt-{intake["attempt"]}">Intake recorded '
            f'{e(intake["recorded_on"])}</a>{validity}</p>'
        )
    if pending_novelty:
        body.append(f"<p>Novelty review pending for the candidate<br>{e(pending_novelty)}</p>")
    body.append("</section>")

    if count:
        body.append('<section aria-labelledby="history"><h2 id="history">Attempt history</h2>')
        body.append("<p>Each entry preserves the assessment recorded at the time.</p>")
    assessed_sources = {}
    for number, entry in enumerate(history, 1):
        response, original = entry["response"], entry["check"]
        body += [
            f'<article aria-labelledby="attempt-{number}"><h3 id="attempt-{number}" tabindex="-1">Attempt {number}</h3>',
            check_html(original),
        ]
        research = entry.get("research", {})
        assessment = research.get("assessment")
        if assessment:
            body.append(assessment_html(assessment, number))
            for index, source in enumerate(assessment["sources"], 1):
                assessed_sources[source["url"]] = (f"source-{number}-{index}", source)
        if change := research.get("pathway"):
            body.append(decision_html(change, number, history, assessed_sources))

        body += [
            "<details><summary>Submitted strategy and candidate</summary><dl>",
            field("Strategy", response.get("strategy")),
            field("Candidate claim", response.get("claim")),
            certificate_html(response.get("certificate"), number, number in include_certificates),
            field("Suggested next action", response.get("next_action")),
            "</dl>",
        ]
        for index, source in enumerate(response.get("sources", []), 1):
            body.append(source_note(source, index))
        body.append("</details>")

        affected = user_context.affects(state, number)
        if affected:
            body.append(f"<p>{e(user_context.PENDING_REVIEW)}</p>")
        for index, recheck in rechecks.get(number, []):
            body.append(
                f'<aside aria-labelledby="recheck-{index}"><h3 id="recheck-{index}" tabindex="-1">'
                f'Independent recheck</h3>{check_html(recheck)}</aside>'
            )
        body.append("</article>")
    if count:
        body.append("</section>")
    body.append("</main>")
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
        f"<title>Research notebook</title><style>{STYLE}</style><body>{''.join(body)}</body></html>\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="new local .html file")
    parser.add_argument("--include-certificate", metavar="N", action="append", type=int, default=[],
                        help="embed a reviewed submitted certificate from attempt N, up to 2 KiB (repeatable)")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("--output must end in .html")
    try:
        # The engine replaces this file atomically. Read one open snapshot.
        with (args.run / "state.json").open(encoding="utf-8") as snapshot:
            state = xfactor.restore_state(json.load(snapshot))
        page = render(state, xfactor.latest_check(state), datetime.now(timezone.utc), set(args.include_certificate))
        with NamedTemporaryFile(dir=args.output.parent, mode="w", encoding="utf-8") as output:
            output.write(page)
            output.flush()
            # Publish the complete file without replacing any existing destination.
            args.output.hardlink_to(output.name)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"Notebook export failed: {error}\n")


if __name__ == "__main__":
    main()
