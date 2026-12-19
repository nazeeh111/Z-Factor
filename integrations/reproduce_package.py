#!/usr/bin/env python3
"""Export one checked certificate and its registered evidence for detached reproduction."""

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import time
import sys
from tempfile import NamedTemporaryFile, TemporaryDirectory
import unicodedata
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import xfactor
from integrations import adapter_io, knowledge, legacy, manuscript, observations, user_context


def json_bytes(obj):
    return (json.dumps(obj, indent=2, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()


def scope_of(check):
    if check.get("status") == "verified":
        return check.get("verifier_scope", "objective")
    return "claim" if manuscript.checker_statement(check) else "unresolved"


def selection(run, state, attempt, claim, snapshots):
    if (attempt is None) == (claim is None):
        raise ValueError("Select one primary attempt or one supplementary claim receipt.")
    receipt = None
    if claim is not None:
        receipt = xfactor.read_claim_receipt(run, claim)
        owner = xfactor.decode_claim_receipt(state, claim, receipt[0])
        attempt = owner["attempt"]
        response, check = owner["response"], owner["check"]
        ref = {"role": "supplementary", "attempt": attempt, "claim_receipt": claim}
    else:
        entry = xfactor.attempt_entry(state, attempt)
        check, owner, locator = xfactor.attempt_checks(state, snapshots)(attempt, locate=True)
        if owner is not state or locator is None:
            raise ValueError("Recheck this submission under the current configuration before exporting.")
        response = entry["response"]
        ref = dict(locator, role="primary")
        if "recheck" in ref:
            original = entry["check"]
            ref["original_assessment"] = {"status": original["status"], "scope": scope_of(original)}
    if user_context.affects(state, attempt):
        raise ValueError(user_context.PENDING_REVIEW)
    if not manuscript.checker_statement(check) or response.get("certificate") is None:
        raise ValueError("The selected finding needs a supported checker statement and a certificate.")
    if check["status"] == "conditional" and not observations.usable_premises(check.get("assumptions")):
        raise ValueError("Record explicit assumptions in the checker and recheck before exporting a conditional finding.")
    if "depends_on" in response or "dependency_sha256" in check:
        if xfactor.current_evidence(check, owner, snapshots, response=response, before=attempt) is not check:
            raise ValueError("Supporting claims have pending rechecks.")
    files = xfactor.lineage.files(owner["config"], response)
    hashes = check.get("evidence_sha256")
    if (not owner["config"].get("verifier") or not files or not isinstance(hashes, dict)
            or set(files) != hashes.keys()):
        raise ValueError("The selected check needs a complete registered evidence manifest.")
    ref["request_id"] = response["request_id"]
    request = dict(objective=state["objective"], response={k: response[k] for k in ("request_id", "certificate")})
    if check.get("dependency_sha256"):
        request["response"]["depends_on"] = response["depends_on"]
        request["premises"] = xfactor.lineage.premises(state, check["dependency_sha256"], snapshots)
        for premise in request["premises"].values():
            if "detail" in premise:
                # Recover the qualification from public evidence at replay time.
                premise["conditional_detail_sha256"] = hashlib.sha256(premise.pop("detail").encode()).hexdigest()
    return owner, check, ref, request, receipt


def portable(name):
    path = Path(name)
    if (path.is_absolute() or not path.parts or any(
            part.startswith(".") or part.endswith((".", " ")) or not part.isprintable()
            or any(ch in '<>:"\\|?*' for ch in part)
            or re.fullmatch(r"(?:CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", part, re.I)
            for part in path.parts)):
        raise ValueError("Use plain relative names for each registered file in a portable package.")
    return path


def digest_source(path, expected, sink=None):
    with knowledge.open_directory(path.parent) as directory:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as source:
        before = os.fstat(source.fileno())
        if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
            raise ValueError("A registered input must be a regular, unlinked file for portable export.")
        digest = hashlib.sha256()
        for chunk in iter(lambda: source.read(65536), b""):
            digest.update(chunk)
            if sink is not None:
                sink.write(chunk)
        after = os.fstat(source.fileno())
    if (digest.hexdigest() != expected or before.st_ctime_ns != after.st_ctime_ns
            or before.st_size != after.st_size):
        raise ValueError("Registered evidence changed. Recheck the selected certificate before exporting.")
    return after.st_dev, after.st_ino, after.st_ctime_ns


def archive_entry(name):
    entry = ZipInfo(name)
    entry.create_system = 3
    entry.external_attr = 0o100644 << 16
    entry.compress_type = ZIP_DEFLATED
    return entry


def expected_verdict(check):
    return {k: check[k] for k in ("status", "verified_claim", "assumptions", "progress_metric") if k in check}


def python_recipe(argv, cwd, registered):
    """Keep the checker's isolation flags without publishing arbitrary arguments."""
    if not argv or not re.fullmatch(r"python(?:3(?:\.\d+)?)?", Path(argv[0]).name):
        return None
    i = 1
    while i < len(argv) and re.fullmatch(r"-[IBS]+", argv[i]):
        i += 1
    if i == len(argv) or argv[i].startswith("-") or argv[i+1:] not in ([], ["--check"], ["--verify"]):
        return None
    script = cwd / argv[i]
    if script.suffix != ".py" or script not in registered or not script.is_relative_to(cwd):
        return None
    return ["python3", *argv[1:i], "./" + script.relative_to(cwd).as_posix(), *argv[i+1:]]


def test_public_packet(staged, manifest, timeout):
    """Run only the operator-selected local checker, against its staged public inputs."""
    recipe = manifest["replay"]["argv"]
    scientific = ("status", "verified_claim", "assumptions", "progress_metric")
    deadline = time.monotonic() + timeout
    with TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        with ZipFile(staged) as package:
            package.extractall(root)  # This process created and validated every member name.
            dependencies = {item["request"]: item for item in manifest.get("support", [])}
            cases = [(name, item["expected_checker_output"]) for name, item in dependencies.items()]
            cases.append(("request.json", manifest["expected_checker_output"]))
            for case in manifest.get("verifier_controls", {}).get("cases", []):
                expected = {"status": case["expected_status"]}
                if "expected_claim" in case:
                    expected["verified_claim"] = case["expected_claim"]
                cases.append((case["request"], expected))
            details = {}
            for name, expected in cases:
                data = package.read(name)
                if manifest["format"] == 3:
                    request = json.loads(data)
                    for premise in request.get("premises", {}).values():
                        if key := premise.pop("conditional_detail_sha256", None):
                            premise["detail"] = details[key]
                    data = json_bytes(request)
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise ValueError("Detached replay exceeded the verifier timeout.")
                result, output, size = adapter_io.exchange(
                    recipe, data, cwd=root / "work", env=None, timeout=remaining,
                    limit=xfactor.LIMIT, stderr=subprocess.DEVNULL)
                if result.returncode or size > xfactor.LIMIT:
                    raise ValueError(f"Detached verifier failed on {name}. Review its registered dependencies.")
                check = xfactor.parse(output)
                if not isinstance(check.get("detail"), str) or check.get("status") not in xfactor.STATUSES:
                    raise ValueError(f"Detached verifier returned an invalid verdict on {name}.")
                description = manifest if name == "request.json" else dependencies.get(name, {})
                if "conditional_detail_sha256" in description:
                    key = hashlib.sha256(check["detail"].encode()).hexdigest()
                    if key != description["conditional_detail_sha256"]:
                        raise ValueError("Detached conditional detail differs. Inspect the premises before publication.")
                    details[key] = check["detail"]
                keys = scientific if description else expected
                observed = {key: check[key] for key in keys if key in check}
                if not xfactor.same_json(expected, observed):
                    raise ValueError(f"Detached verdict differs on {name}. Check the public certificate and registered inputs.")
                for member, digest in manifest["registered_evidence"].items():
                    digest_source(root / member, digest)


def export(run, output, *, attempt=None, claim=None, test_replay=False):
    run = run.resolve(strict=True)
    original = (run / "state.json").read_bytes()
    state = xfactor.restore_state(json.loads(original))
    snapshots = {}
    owner, check, ref, request, receipt = selection(run, state, attempt, claim, snapshots)
    config = owner["config"]
    cwd = Path(owner["cwd"]).resolve(strict=True)
    root = xfactor.verification_root(owner).resolve(strict=True)
    if legacy.private_path(root):
        raise ValueError("Private project data cannot be exported as scientific evidence.")
    # Preserve relative checker working-directory layout when the evidence lives beneath it.
    relative = root.relative_to(cwd) if root.is_relative_to(cwd) else None
    if relative and relative.parts:
        try:
            relative = portable(str(relative))
        except ValueError:
            relative = None
    prefix = Path("work") / (relative or ".")
    sources = {}
    names = set()
    hashes = dict(check["evidence_sha256"])
    documents = {"request.json": json_bytes(request)}
    support = {}
    pending = list(request["response"].get("depends_on", []))
    while pending:
        number = pending.pop()
        if number in support:
            continue
        _, earlier, record, packet, _ = selection(run, state, number, None, snapshots)
        pending.extend(packet["response"].get("depends_on", []))
        for name, value in earlier["evidence_sha256"].items():
            if hashes.setdefault(name, value) != value:
                raise ValueError("Conflicting versions of registered evidence across supporting claims.")
        name = f"support/{number}.json"
        documents[name] = json_bytes(packet)
        support[number] = dict(request=name, source_record=record, effective_scope=scope_of(earlier),
                               expected_checker_output=expected_verdict(earlier))
        if earlier["status"] == "conditional":
            support[number]["conditional_detail_sha256"] = hashlib.sha256(earlier["detail"].encode()).hexdigest()
    for name, digest in sorted(hashes.items()):
        path = root / portable(name)
        if (path in {run / f for f in ("state.json", "response.json", "runtime.json")}
                or path.is_relative_to(run / "claim-checks")):
            raise ValueError("Research state and private records cannot be packaged as evidence.")
        member = (prefix / path.relative_to(root)).as_posix()
        key = unicodedata.normalize("NFC", member).casefold()
        if key in names:
            raise ValueError("Registered input names collide in the portable archive.")
        names.add(key)
        sources[member] = path, digest

    if any(parent.as_posix() in names for name in names for parent in Path(name).parents):
        raise ValueError("A registered file name collides with a directory in the portable archive.")
    expected = expected_verdict(check)
    scope = scope_of(check) if ref["role"] == "primary" and config.get("verifier_scope") != "claim" else "claim"
    manifest = dict(format=1, source_record=ref, original_objective=request["objective"],
                    effective_scope=scope, expected_checker_output=expected,
                    registered_evidence={member: digest for member, (_, digest) in sources.items()})
    if support:
        manifest["support"] = [support[number] for number in sorted(support)]
        manifest["format"] = 3 if any("conditional_detail_sha256" in s for s in support.values()) else 2
    if check["status"] == "conditional":
        manifest["conditional_detail_sha256"] = hashlib.sha256(check["detail"].encode("utf-8")).hexdigest()
    if brief := state["config"].get("brief"):
        manifest["configured_question"] = {k: brief[k] for k in ("statement", "assumptions", "success_criteria") if k in brief}
    recipe = None
    if relative is not None:
        recipe = python_recipe(config["verifier"], cwd, {path for path, _ in sources.values()})
    manifest["replay"] = {"cwd": "work", "argv": recipe} if recipe else {"environment": "operator supplied"}
    if test_replay and recipe is None:
        raise ValueError("Detached replay needs a portable registered Python checker recipe.")
    manifest["replay_validation"] = "matched_in_fresh_directory" if test_replay else "not_tested"
    guide = (
        "# Reproduce the selected finding\n\n"
        "Extract the archive into an empty directory. From that directory run "
        "`sha256sum -c SHA256SUMS` (on macOS, `shasum -a 256 -c SHA256SUMS`). "
        "These hashes check the transferred bytes. Review the source and its required runtime before execution.\n\n"
    )
    if manifest["format"] == 3:
        guide += ("A supporting claim is conditional. Replay supporting checks in manifest order. "
                  "Before using a premise, verify its verdict and the SHA-256 of its UTF-8 detail. "
                  "Replace the premise's `conditional_detail_sha256` with the verified text under `detail`.\n\n")
        if recipe:
            guide += ("After reviewing the checker, run the complete chain from the extracted directory.\n\n"
                      "```sh\npython3 -IBS - " + shlex.join(recipe) + """ <<'PY'
import hashlib, json, subprocess, sys
from pathlib import Path
manifest = json.loads(Path("manifest.json").read_bytes())
details = {}
for entry in manifest["support"] + [manifest]:
    name = entry.get("request", "request.json")
    request = json.loads(Path(name).read_bytes())
    for premise in request.get("premises", {}).values():
        if key := premise.pop("conditional_detail_sha256", None):
            premise["detail"] = details[key]
    data = json.dumps(request, ensure_ascii=False, sort_keys=True, indent=2) + "\\n"
    result = json.loads(subprocess.check_output(sys.argv[1:], cwd="work", input=data.encode()))
    fields = ("status", "verified_claim", "assumptions", "progress_metric")
    observed = {k: result[k] for k in fields if k in result}
    if json.dumps(observed, sort_keys=True) != json.dumps(entry["expected_checker_output"], sort_keys=True):
        raise SystemExit("Changed verdict in " + name)
    if key := entry.get("conditional_detail_sha256"):
        if hashlib.sha256(result["detail"].encode()).hexdigest() != key:
            raise SystemExit("Changed condition in " + name)
        details[key] = result["detail"]
    print(name, result)
PY
```

""")
    elif recipe:
        guide += "After you trust the checker, run this command from the extracted directory.\n\n```sh\n(cd work && "
        guide += shlex.join(recipe) + " < ../request.json)\n```\n\n"
    else:
        guide += ("Set up the original verifier runtime and working directory, review the registered sources, "
                  "and supply request.json on standard input to the trusted verifier.\n\n")
    guide += ("Compare the returned status, exact statement, assumptions and any recorded metric with "
              "expected_checker_output in manifest.json. Read that statement against the original objective. "
              "The request contains the selected certificate and request ID. Dependencies of the original "
              "verifier outside the registered files, including any additional response fields it consumes, "
              "require separate review. See replay_validation in manifest.json for the local test status.\n")
    if "conditional_detail_sha256" in manifest:
        guide += ("\nRead the returned checker detail together with the recorded assumptions before quoting "
                  "this conditional result. Its UTF-8 SHA-256 must match conditional_detail_sha256.\n")
    if support and manifest["format"] == 2:
        guide += ("\nThis claim depends on earlier certificates. First run the same checker with each "
                  "supporting request in manifest order, replacing request.json with the following paths. "
                  "Compare each returned verdict to its entry and its role in the next request.\n\n")
        guide += "".join(f"- `{item['request']}`\n" for item in manifest["support"])
    if suite := config.get("verifier_controls"):
        from integrations import check_controls
        member = (prefix / portable(suite)).as_posix()
        path, digest = sources[member]
        data = BytesIO()
        digest_source(path, digest, data)
        cases = check_controls.controls(xfactor.parse(data.getvalue()))
        receipt = check.get("verifier_controls")
        if receipt != {"file": suite, "passed": len(cases), "total": len(cases)}:
            raise ValueError("Recheck this finding with its registered controls before exporting.")
        calibration = []
        for number, case in enumerate(cases, 1):
            name = f"controls/{number:02d}.json"
            response = check_controls.control_response(case, number, state["objective"])
            documents[name] = json_bytes({"objective": state["objective"], "response": response})
            calibration.append({"request": name, **{k: case[k] for k in ("name", "expected_status", "expected_claim") if k in case}})
        manifest["verifier_controls"] = {"source": member, "cases": calibration}
        guide += ("\nThis finding also passed the registered calibration cases. Supply each request under "
                  "controls/ to the same trusted checker from the same directory. Compare every status "
                  "and any exact expected claim with verifier_controls.cases in manifest.json.\n")
        if recipe:
            guide += ('\n```sh\nfor request in controls/*.json; do\n  echo "$request"\n  (cd work && '
                      + shlex.join(recipe) + ' < "../$request")\ndone\n```\n')
    documents["manifest.json"] = json_bytes(manifest)
    documents["REPRODUCE.md"] = guide.encode()
    checksums = {name: hashlib.sha256(data).hexdigest() for name, data in documents.items()}
    checksums.update(manifest["registered_evidence"])
    documents["SHA256SUMS"] = "".join(f"{digest}  {name}\n" for name, digest in sorted(checksums.items())).encode()
    if output.exists() or output.is_symlink():
        raise ValueError("Choose a new package path.")
    with NamedTemporaryFile(dir=output.parent, prefix=".reproduction-") as staged:
        observations = {}
        with ZipFile(staged, "w") as archive:
            for name, data in sorted(documents.items()):
                archive.writestr(archive_entry(name), data)
            for name, (path, digest) in sources.items():
                with archive.open(archive_entry(name), "w", force_zip64=True) as sink:
                    observations[name] = digest_source(path, digest, sink)
        staged.flush()
        if test_replay:
            test_public_packet(staged, manifest, config.get("timeout", 60))
        os.fsync(staged.fileno())
        for name, (path, digest) in sources.items():
            if digest_source(path, digest) != observations[name]:
                raise ValueError("Registered evidence changed during export.")
        if (xfactor.verification_root(owner).resolve(strict=True) != root
                or Path(owner["cwd"]).resolve(strict=True) != cwd
                or (claim is not None and xfactor.read_claim_receipt(run, claim) != receipt)
                or (run / "state.json").read_bytes() != original):
            raise ValueError("The run or selected receipt changed during export. Retry from the current record.")
        os.link(staged.name, output)
    return {"package": str(output), "source_record": ref, "registered_files": len(sources)}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=xfactor.existing_run)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--attempt", type=int)
    choice.add_argument("--claim", metavar="RECEIPT_ID")
    parser.add_argument("--out", type=Path, required=True, help="New ZIP file in an existing directory")
    parser.add_argument("--test-replay", action="store_true", help="Run the trusted checker on the public inputs before publishing the ZIP")
    args = parser.parse_args(argv)
    try:
        result = export(args.run, args.out, attempt=args.attempt, claim=args.claim, test_replay=args.test_replay)
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as exc:
        parser.exit(1, str(exc) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
