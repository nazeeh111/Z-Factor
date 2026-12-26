import errno
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from integrations import setup


ROOT = Path(__file__).resolve().parents[1]
SETUP = ROOT / "integrations" / "setup.py"


class ProjectSetup(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name).resolve() / "sample project"
        self.project.mkdir()
        self.preferences = self.project / setup.PREFERENCES
        self.registration = self.project / setup.SKILL

    def cli(self, *args, script=SETUP, succeeds=True):
        command = [sys.executable, script, "--project", self.project, *args]
        result = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True,
                                text=True, timeout=120)
        self.assertEqual(result.returncode == 0, succeeds, result.stderr)
        return json.loads(result.stdout) if succeeds else result.stderr

    def terminal(self, *args, choices=b""):
        master, slave = pty.openpty()
        command = [sys.executable, SETUP, "--project", self.project, *args]
        with subprocess.Popen(command, stdin=slave, stderr=slave, stdout=slave) as process:
            os.close(slave)
            output = b""
            deadline = time.monotonic() + 120
            try:
                if choices:
                    os.write(master, choices)
                while time.monotonic() < deadline:
                    if not select.select([master], [], [], 0.2)[0]:
                        continue
                    try:
                        chunk = os.read(master, 8192)
                    except OSError as error:
                        if error.errno != errno.EIO:
                            raise
                        break
                    if not chunk:
                        break
                    output += chunk
                self.assertEqual(process.wait(timeout=1), 0, output.decode())
            finally:
                os.close(master)
                if process.poll() is None:
                    process.kill()
        return output.decode()

    def test_offline_install_repeat_and_explicit_update(self):
        agents = self.project / "AGENTS.md"
        agents.write_text("Existing project instructions.\n")
        active_run = self.project / "research-runs" / "active" / "state.json"
        active_run.parent.mkdir(parents=True)
        active_run.write_text('{"learning":"throughout","involvement":"updates"}')
        other_skill = self.registration.parent / "other-skill" / "SKILL.md"
        other_skill.parent.mkdir(parents=True)
        other_skill.write_text("Existing skill.\n")

        self.assertEqual(setup.project_preferences(self.project), {})
        baseline = self.cli()
        self.assertEqual(baseline["involvement"], "autonomous")
        self.assertEqual(json.loads(self.preferences.read_text()),
                         {"version": 3, "involvement": "autonomous"})
        self.assertEqual(self.preferences.stat().st_mode & 0o777, 0o600)
        self.assertTrue(self.registration.is_symlink())
        self.assertEqual(self.registration.resolve(), (ROOT / setup.SKILL).resolve())
        previous = self.preferences.stat()
        self.assertEqual(self.cli(), baseline)
        self.assertEqual(self.preferences.stat().st_ino, previous.st_ino)
        self.assertEqual(self.preferences.stat().st_mtime_ns, previous.st_mtime_ns)

        self.assertEqual(setup.project_preferences(self.project), {"involvement": "autonomous"})
        self.cli("--involvement", "consult")
        self.assertEqual(setup.project_preferences(self.project), {"involvement": "consult"})
        self.assertEqual(agents.read_text(), "Existing project instructions.\n")
        self.assertEqual(active_run.read_text(), '{"learning":"throughout","involvement":"updates"}')
        self.assertEqual(other_skill.read_text(), "Existing skill.\n")

    def test_explicit_defaults_never_prompt_or_erase_saved_choices(self):
        first = json.loads(self.terminal("--defaults"))
        self.assertEqual(first["involvement"], "autonomous")
        self.cli("--defaults", "--involvement", "updates", "--knowledge", "isolated")
        before = self.preferences.read_bytes()
        self.assertEqual(json.loads(self.terminal("--defaults"))["involvement"], "updates")
        self.assertIn("--defaults", self.cli("--defaults", "--customize", succeeds=False))
        self.assertEqual(self.preferences.read_bytes(), before)

    def test_terminal_asks_research_preferences_and_optional_tool_choice_once(self):
        first = self.terminal(choices=b"3\n\n\n")
        repeated = self.terminal()
        self.assertIn("Stack+", first)
        self.assertNotIn("Stack+", repeated)
        for question, _ in setup.QUESTIONS.values():
            self.assertEqual(first.count(question), 1)
            self.assertNotIn(question, repeated)
        self.assertEqual(setup.project_preferences(self.project), {"involvement": "consult"})

    def test_first_terminal_setup_can_create_a_vault_and_skip_repeat_offers(self):
        first = self.terminal(choices=b"updates\nnone\n3\nMy Research Notes\n")
        self.assertIn("Obsidian vault", first)
        note_dir = self.project / "My Research Notes"
        self.assertTrue(note_dir.is_dir())
        self.assertEqual(self.cli()["vault"], str(note_dir))
        self.assertNotIn("Obsidian vault", self.terminal())
        self.assertEqual(self.cli("--no-vault")["vault"], None)

    def test_setup_offers_tools_after_a_research_run_saved_preferences(self):
        with patch("builtins.input", side_effect=["updates"]), patch("sys.stderr"):
            setup.run_preferences(self.project, interactive=True)
        self.assertFalse((self.project / setup.STACK_OFFER).exists())
        first_setup = self.terminal(choices=b"\n\n")
        self.assertIn("Stack+", first_setup)
        for question, _ in setup.QUESTIONS.values():
            self.assertNotIn(question, first_setup)
        self.assertNotIn("Stack+", self.terminal())

    def test_guided_customization_defaults_and_explicit_choices(self):
        output = self.terminal("--customize", choices=b"\n\n\n\n\n\n\n")
        for question, _ in (*setup.QUESTIONS.values(), *setup.ADVANCED_QUESTIONS.values()):
            self.assertEqual(output.count(question), 1)
        self.assertEqual(setup.project_preferences(self.project),
                         {"involvement": "autonomous", **setup.ADVANCED_DEFAULTS})
        other = self.project.parent / "project with spaces"
        other.mkdir()
        choices = f"custom\nzero\n7\nrelated\nauthorized\n{other}\n\n".encode()
        output = self.terminal("--customize", choices=choices)
        self.assertIn("positive whole number", output)
        stored = setup.project_preferences(self.project)
        self.assertEqual((stored["effort"], stored["max_rounds"], stored["follow_up"]), ("custom", 7, "related"))
        self.assertEqual((stored["knowledge"], stored["knowledge_projects"]), ("authorized", [str(other)]))
        previous = self.preferences.stat()
        self.terminal("--customize", choices=b"\n\n\n\n\n")
        self.assertEqual(self.preferences.stat().st_ino, previous.st_ino)

    def test_explicit_flags_upgrade_v1_and_replace_or_revoke_dependent_settings(self):
        self.cli()
        other = self.project.parent / "second project"
        other.mkdir()
        self.cli("--effort", "custom", "--max-rounds", "5", "--follow-up", "related",
                 "--knowledge", "authorized", "--knowledge-project", "../second project",
                 "--knowledge-project", str(other))
        profile = json.loads(self.preferences.read_text())
        self.assertEqual(profile, {"version": 3, "involvement": "autonomous",
                                   "effort": "custom", "max_rounds": 5, "follow_up": "related",
                                   "knowledge": "authorized", "knowledge_projects": [str(other)]})
        self.assertEqual(setup.run_preferences(self.project, involvement="updates")["knowledge_projects"],
                         [str(other)])
        self.cli("--knowledge-project", ".")
        self.assertEqual(setup.project_preferences(self.project)["knowledge_projects"], [str(self.project)])
        self.cli("--effort", "maximum", "--knowledge", "isolated")
        after = setup.project_preferences(self.project)
        self.assertNotIn("max_rounds", after)
        self.assertNotIn("knowledge_projects", after)
        self.assertEqual(after["follow_up"], "related")

    def test_invalid_and_cancelled_customization_preserves_current_preferences(self):
        self.cli()
        before = self.preferences.read_bytes()
        for flags in (("--customize",), ("--knowledge-project", "."), ("--knowledge", "authorized"),
                      ("--knowledge", "authorized", "--knowledge-project", "missing"),
                      ("--effort", "custom"), ("--effort", "custom", "--max-rounds", "-1"),
                      ("--max-rounds", "5")):
            with self.subTest(flags=flags):
                self.cli(*flags, succeeds=False)
                self.assertEqual(self.preferences.read_bytes(), before)
        with patch("builtins.input", side_effect=["custom", "6", EOFError]), patch("sys.stderr"):
            with self.assertRaises(EOFError):
                setup.setup_project(self.project, interactive=True, customize=True)
        self.assertEqual(self.preferences.read_bytes(), before)

    def test_setup_and_run_share_knowledge_directory_limits(self):
        self.cli()
        prior = self.preferences.read_bytes()
        directory = self.project / "real"
        (directory / "nested").mkdir(parents=True)
        alias = self.project / "alias"
        alias.symlink_to(directory, target_is_directory=True)
        cases = ([alias], ["alias/nested"], [Path.home()], [Path("/")], [directory] * 17)
        for paths in cases:
            with self.subTest(paths=paths):
                flags = [arg for path in paths for arg in ("--knowledge-project", str(path))]
                self.cli("--knowledge", "authorized", *flags, succeeds=False)
                run = self.project / "started"
                launch = subprocess.run([sys.executable, ROOT / "research", "--native", "--run", run,
                                         "--knowledge", "authorized", *flags, "Check this question"],
                                        cwd=self.project, capture_output=True, text=True)
                self.assertNotEqual(launch.returncode, 0, launch.stdout)
                self.assertFalse((run / "state.json").exists())
                self.assertEqual(self.preferences.read_bytes(), prior)
        self.assertEqual(setup.authorize_projects(self.project, ["real/nested", directory / "nested"]),
                         [str(directory / "nested")])
        self.cli("--knowledge", "authorized", "--knowledge-project", "real/nested")
        moved = self.project / "moved"
        directory.rename(moved)
        directory.symlink_to(moved, target_is_directory=True)
        run = self.project / "saved-grant-run"
        launch = subprocess.run([sys.executable, ROOT / "research", "--native", "--run", run, "Check this question"],
                                cwd=self.project, capture_output=True, text=True)
        self.assertNotEqual(launch.returncode, 0, launch.stdout)
        self.assertIn("actual knowledge directory", launch.stderr)
        self.assertFalse((run / "state.json").exists())
        self.cli("--knowledge", "isolated")
        self.assertNotIn("knowledge_projects", setup.project_preferences(self.project))

    def test_terminal_accepts_the_displayed_preference_labels(self):
        output = self.terminal(choices=b"Send me updates\n\n\n\n")
        self.assertNotIn("Choose a listed number", output)
        self.assertEqual(setup.project_preferences(self.project),
                         {"involvement": "updates"})

    def test_native_accepts_verifier_configuration_and_rejects_a_model_command(self):
        checker = self.project / "checker.py"
        checker.write_text('import json; print(json.dumps({"status":"partial","detail":"Checked."}))')
        cfg = {"verifier": [sys.executable, checker.name], "evidence_files": [checker.name], "memory": False}
        config = self.project / "config.json"
        config.write_text(json.dumps(cfg))
        run = self.project / "native"
        argv = [sys.executable, str(ROOT / "research"), "--native", "--config", str(config),
                "--run", str(run), "Investigate the sample"]
        out = subprocess.run(argv, cwd=self.project, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True)
        packet = json.loads(out.stdout)
        self.assertEqual(packet["objective"], "Investigate the sample")
        reply = dict(request_id=packet["request_id"], strategy="measure", claim="candidate", certificate=1)
        verdict = subprocess.check_output([sys.executable, str(ROOT / "xfactor.py"), "submit", str(run), "-"],
                                          cwd=self.project, input=json.dumps(reply), text=True)
        self.assertEqual(json.loads(verdict)["evidence_sha256"].keys(), {checker.name})
        for key in ("model", "prompt_model"):
            with self.subTest(key=key):
                conflicting = self.project / key
                argv[argv.index("--run") + 1] = str(conflicting)
                config.write_text(json.dumps(dict(cfg, **{key: [sys.executable, "-c", "raise RuntimeError()"]})))
                out = subprocess.run(argv, cwd=self.project, stdin=subprocess.DEVNULL, capture_output=True, text=True)
                self.assertNotEqual(out.returncode, 0)
                self.assertIn("--native requires", out.stderr)
                self.assertFalse((conflicting / "state.json").exists())

    def test_launcher_uses_project_choices_only_for_new_runs(self):
        run = self.project / "sensor-run"

        def launch(*args):
            result = subprocess.run([sys.executable, ROOT / "research", *args], cwd=self.project,
                                    stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        launch("--setup", "--project", self.project, "--involvement", "consult")
        request = launch("Find a checked bound for a three-row sensor reading.", "--native", "--run", run)
        self.assertIn("consultation", request)
        launch("--setup", "--project", self.project, "--involvement", "autonomous")
        self.assertEqual(launch("--resume", run)["request_id"], request["request_id"])
        original = json.loads((run / "state.json").read_text())
        self.assertEqual(original["involvement"], "consult")
        replacement = launch("Find a checked bound for a three-row sensor reading.", "--native",
                             "--run", self.project / "new-sensor-run")
        self.assertNotIn("learning", replacement)
        self.assertNotIn("consultation", replacement)

    def test_nested_workdir_uses_nearest_project_and_stops_at_nested_git_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            setup.setup_project(project, involvement="updates")
            nested = project / "investigations" / "case"
            nested.mkdir(parents=True)
            self.assertEqual(setup.run_preferences(nested), {"involvement": "updates"})
            (project / "investigations" / ".git").mkdir()
            self.assertEqual(setup.run_preferences(nested), {})

    def test_unconfigured_flags_unattended_and_home_do_not_initialize_defaults(self):
        with patch.object(setup, "ask", side_effect=AssertionError("Unexpected preference question")):
            self.assertEqual(setup.run_preferences(self.project, interactive=False), {})
            self.assertEqual(setup.run_preferences(self.project, involvement="updates", interactive=True), {"involvement": "updates"})
            with patch.object(Path, "home", return_value=self.project):
                self.assertEqual(setup.run_preferences(self.project, interactive=True), {})
        self.assertFalse(self.preferences.exists())

    def test_unregistered_profile_is_inherited_and_setup_uses_nearest_root(self):
        with patch.object(setup, "ask", side_effect=["updates"]):
            prefs = setup.run_preferences(self.project, interactive=True)
        folder = self.project / "subdir"
        folder.mkdir()
        self.assertFalse(self.registration.exists())
        self.assertEqual(setup.run_preferences(folder), prefs)
        raw = subprocess.check_output([sys.executable, ROOT / "research", "--setup", "--host", "claude-code"],
                                      cwd=folder, stdin=subprocess.DEVNULL, text=True)
        self.assertEqual(json.loads(raw)["project"], str(self.project))
        self.assertTrue((self.project / ".claude/skills/z-factor").is_symlink())
        self.assertFalse((folder / ".z-factor").exists())

    def test_explicit_run_settings_can_bypass_an_unsupported_project_profile(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            profile = project / ".z-factor/preferences.json"
            profile.parent.mkdir()
            profile.write_text('{"version":99}')
            self.assertEqual(setup.run_preferences(project, involvement="autonomous")["knowledge"], "isolated")
            run = project / "run"
            raw = subprocess.run([sys.executable, str(ROOT / "research"), "--native", "--run", str(run),
                                  "--involvement", "autonomous", "An open question"],
                                 cwd=project, text=True, capture_output=True, check=True)
            packet = json.loads(raw.stdout)
            self.assertEqual(packet["objective"], "An open question")
            self.assertNotIn("learning", packet)
            self.assertNotIn("consultation", packet)
            self.assertEqual(profile.read_text(), '{"version":99}')

    def test_upgrade_keeps_one_profile_and_only_replaces_our_registration(self):
        home = self.project / ".x-factor"
        engine = home / "engine"
        script = self.stage_checkout(engine)
        settings = home / "preferences.json"
        settings.write_text('{"version":3,"involvement":"updates","knowledge":"isolated"}')
        (home / "stack-tools.json").write_text('{"version":1,"answered":true}')
        (home / "vault.json").write_text('{"version":1,"vault":null}')
        original = {path: path.read_bytes() for path in home.glob("*.json")}
        link = self.registration.with_name("x-factor")
        link.parent.mkdir(parents=True)
        link.symlink_to("../../.x-factor/engine/.agents/skills/x-factor")
        sibling = self.project / ".claude/skills/x-factor"
        sibling.parent.mkdir(parents=True)
        sibling.symlink_to("../../unrelated")
        for host in ("codex", "opencode", "claude-code"):
            entry = self.cli("--host", host, script=script)
            self.assertEqual(Path(entry["skill"]).name, "z-factor")
            self.assertEqual(entry["knowledge"], "isolated")
            self.assertTrue(entry["stack_offer_answered"])
            self.assertEqual(setup.run_preferences(link.parent)["involvement"], "updates")
        self.assertFalse(link.is_symlink())
        self.assertEqual(sibling.readlink(), Path("../../unrelated"))
        self.assertFalse(self.preferences.parent.exists())
        self.assertEqual({p: p.read_bytes() for p in original}, original)
        self.cli("--involvement", "consult", script=script)
        self.assertEqual(json.loads(settings.read_bytes())["involvement"], "consult")
        self.assertFalse(self.preferences.parent.exists())

    def test_filesystem_upgrade_preserves_occupied_old_skill_and_retires_empty_one(self):
        engine = self.project / ".x-factor" / "engine"
        script = self.stage_checkout(engine)
        old_source = (engine / setup.SKILL).with_name("x-factor")
        old_source.mkdir()
        (old_source / "notes.txt").write_text("user data")
        link = self.registration.with_name("x-factor")
        link.parent.mkdir(parents=True)
        link.symlink_to(old_source)
        self.cli(script=script)
        self.assertTrue(link.is_symlink())
        self.assertEqual((link / "notes.txt").read_text(), "user data")
        (old_source / "notes.txt").rename(self.project / "kept.txt")
        self.cli(script=script)
        self.assertFalse(link.is_symlink())
        self.assertTrue(old_source.is_dir())
        self.assertEqual((self.project / "kept.txt").read_text(), "user data")

    def test_ambiguous_upgrade_cannot_broaden_knowledge_or_replace_settings(self):
        old = self.project / ".x-factor/preferences.json"
        for path, mode in ((old, "isolated"), (self.preferences, "project")):
            path.parent.mkdir()
            path.write_text(json.dumps(dict(version=3, involvement="updates", knowledge=mode)))
        snapshot = [path.read_bytes() for path in (old, self.preferences)]
        self.assertIn("Multiple project profiles", self.cli(succeeds=False))
        with self.assertRaisesRegex(ValueError, "Multiple project profiles"):
            setup.run_preferences(self.project)
        self.assertEqual(snapshot, [path.read_bytes() for path in (old, self.preferences)])
        self.assertFalse(self.registration.exists())

    def test_project_z_keeps_isolation_and_migrates_its_own_link(self):
        home = self.project / ".project-z"
        script = self.stage_checkout(home / "engine")
        profile = home / "preferences.json"
        profile.write_text('{"version":3,"involvement":"consult","knowledge":"isolated"}')
        old = self.registration.with_name("project-z")
        old.parent.mkdir(parents=True)
        old.symlink_to("../../.project-z/engine/.agents/skills/project-z")
        saved = profile.read_bytes()
        self.assertEqual(setup.run_preferences(old.parent)["knowledge"], "isolated")
        entry = self.cli(script=script)
        self.assertEqual(entry["skill"], ".agents/skills/z-factor")
        self.assertEqual(entry["involvement"], "consult")
        self.assertFalse(old.is_symlink())
        self.assertTrue((self.registration / "SKILL.md").is_file())
        self.assertEqual(profile.read_bytes(), saved)
        self.assertFalse(self.preferences.exists())

    def test_matching_skill_and_standalone_checkout(self):
        self.registration.parent.mkdir(parents=True)
        self.registration.symlink_to(ROOT / setup.SKILL, target_is_directory=True)
        initial = self.registration.lstat()
        self.cli("--involvement", "updates")
        self.assertEqual(self.registration.lstat().st_ino, initial.st_ino)

        engine = self.project.parent / "staged standalone engine"
        staged = self.stage_checkout(engine)
        result = subprocess.run([sys.executable, staged, "--project", engine], stdin=subprocess.DEVNULL,
                                capture_output=True, text=True, timeout=120)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse((engine / setup.SKILL).is_symlink())
        self.assertEqual((engine / setup.SKILL / "SKILL.md").read_text(), "Fixture skill.\n")

    def test_host_registration_shares_preferences_and_source(self):
        claude_skill = self.project / ".claude" / "skills" / "z-factor"
        claude = self.cli("--host", "claude-code", "--involvement", "consult")
        self.assertEqual(claude["skill"], str(claude_skill.relative_to(self.project)))
        self.assertEqual(claude_skill.resolve(), (ROOT / setup.SKILL).resolve())
        self.assertFalse(self.registration.exists())
        settings = self.preferences.stat()
        claude_registration = claude_skill.lstat()

        codex = self.cli("--host", "codex")
        self.assertEqual(codex["skill"], str(setup.SKILL))
        self.assertEqual(codex["involvement"], "consult")
        self.assertEqual(self.registration.resolve(), claude_skill.resolve())
        agents_registration = self.registration.lstat()
        self.assertEqual(self.cli("--host", "opencode"), codex)
        self.assertEqual(self.cli("--host", "claude-code"), claude)
        self.assertEqual(self.preferences.stat().st_ino, settings.st_ino)
        self.assertEqual(self.registration.lstat().st_ino, agents_registration.st_ino)
        self.assertEqual(claude_skill.lstat().st_ino, claude_registration.st_ino)

    def test_custom_project_skill_directories_share_one_profile(self):
        for directory in ("skills", ".orbital lab/plugins/research/skills", "."):
            with self.subTest(directory=directory):
                installed = self.cli("--skills-dir", directory, "--involvement", "consult")
                target = self.project / installed["skill"]
                self.assertEqual(target, self.project / directory / "z-factor")
                self.assertEqual(target.resolve(), (ROOT / setup.SKILL).resolve())
                saved = self.preferences.stat()
                link = target.lstat()
                self.assertEqual(self.cli("--skills-dir", directory), installed)
                self.assertEqual(target.lstat().st_ino, link.st_ino)
                self.assertEqual(self.preferences.stat().st_ino, saved.st_ino)
        nested = self.project / "cases" / "one"
        nested.mkdir(parents=True)
        run = nested / "trial"
        subprocess.run([sys.executable, ROOT / "research", "--native", "--run", run, "Count the observations"],
                       cwd=nested, stdin=subprocess.DEVNULL, capture_output=True, check=True)
        state = json.loads((run / "state.json").read_text())
        self.assertEqual(state["involvement"], "consult")
        self.assertFalse(self.registration.exists())
        self.assertFalse((nested / setup.PREFERENCES).exists())

    def test_custom_registration_refuses_escape_and_conflicts(self):
        outside = self.project.parent / "elsewhere"
        outside.mkdir()
        (self.project / "alias").symlink_to(outside, target_is_directory=True)
        for directory in ("", str(outside), "../elsewhere", "unused/../../elsewhere", "alias/sub/folder"):
            with self.subTest(directory=directory):
                self.cli("--skills-dir", directory, succeeds=False)
                self.assertFalse(self.preferences.exists())
                self.assertEqual(list(outside.iterdir()), [])
        occupied = self.project / "unrelated/skills/z-factor"
        occupied.mkdir(parents=True)
        (occupied / "SKILL.md").write_text("Another local skill.\n")
        self.assertIn("different entry", self.cli("--skills-dir", "unrelated/skills", succeeds=False))
        self.assertFalse(self.preferences.exists())
        self.assertEqual((occupied / "SKILL.md").read_text(), "Another local skill.\n")
        self.cli("--host", "codex", "--skills-dir", "skills", succeeds=False)

    def test_conflicting_host_skill_preserves_other_registration_and_preferences(self):
        self.cli("--host", "codex", "--involvement", "updates")
        original = self.preferences.read_bytes()
        unrelated = self.project / ".claude" / "skills" / "z-factor" / "SKILL.md"
        unrelated.parent.mkdir(parents=True)
        unrelated.write_text("Local Claude skill.\n")
        self.assertIn("different entry", self.cli("--host", "claude-code", succeeds=False))
        self.assertEqual(self.registration.resolve(), (ROOT / setup.SKILL).resolve())
        self.assertEqual(self.preferences.read_bytes(), original)
        self.assertEqual(unrelated.read_text(), "Local Claude skill.\n")

    def stage_checkout(self, engine):
        integration = engine / "integrations"
        integration.mkdir(parents=True)
        for source in SETUP.parent.glob("*.py"):
            shutil.copyfile(source, integration / source.name)
        skill = engine / setup.SKILL
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text("Fixture skill.\n")
        return integration / SETUP.name

    def test_project_local_engine_uses_a_portable_registration(self):
        engine = self.project / ".z-factor" / "engine"
        result = self.cli(script=self.stage_checkout(engine))
        self.assertEqual(result["project"], str(self.project))
        self.assertFalse(self.registration.readlink().is_absolute())
        moved = self.project.with_name("moved project")
        self.project.rename(moved)
        self.assertEqual((moved / setup.SKILL / "SKILL.md").read_text(), "Fixture skill.\n")
        self.assertEqual(setup.project_preferences(moved), {"involvement": "autonomous"})

    def test_conflicting_registrations_do_not_create_preferences(self):
        self.registration.mkdir(parents=True)
        other = self.registration / "SKILL.md"
        other.write_text("Owned by another checkout.\n")
        self.assertIn("different entry", self.cli(succeeds=False))
        self.assertFalse(self.preferences.parent.exists())
        self.assertEqual(other.read_text(), "Owned by another checkout.\n")

        other.unlink()
        self.registration.rmdir()
        self.registration.symlink_to("missing-engine")
        self.assertIn("different entry", self.cli(succeeds=False))
        self.assertEqual(self.registration.readlink(), Path("missing-engine"))
        self.assertFalse(self.preferences.parent.exists())

    def test_unknown_or_invalid_preferences_stay_intact(self):
        self.preferences.parent.mkdir()
        for raw in ('{"version": 2, "learning":"both","involvement":"consult"}',
                    '{"learning":"off"}', '{"version":1,"learning":"unknown","involvement":"updates"}',
                    '{"version":1,"version":1,"learning":"off","involvement":"updates"}', 'broken JSON'):
            with self.subTest(raw=raw):
                self.preferences.write_text(raw)
                self.assertIn("preferences", self.cli(succeeds=False))
                self.assertEqual(self.preferences.read_text(), raw)
                self.assertFalse(self.registration.parent.parent.exists())

    def test_symlinked_project_directories_are_rejected(self):
        outside = self.project.parent / "outside"
        outside.mkdir()
        self.preferences.parent.symlink_to(outside, target_is_directory=True)
        self.assertIn("must be a local directory", self.cli(succeeds=False))
        self.assertEqual(list(outside.iterdir()), [])
        self.preferences.parent.unlink()
        self.registration.parent.parent.symlink_to(outside, target_is_directory=True)
        self.assertIn("must be a local directory", self.cli(succeeds=False))
        self.assertEqual(list(outside.iterdir()), [])
        self.assertFalse(self.preferences.parent.exists())

    def test_failed_preference_publication_rolls_back_the_new_registration(self):
        with patch.object(setup.os, "link", side_effect=PermissionError("Cannot publish fixture preferences")):
            with self.assertRaises(PermissionError):
                setup.setup_project(self.project, involvement="consult")
        self.assertFalse(self.registration.is_symlink())
        self.assertEqual(list(self.preferences.parent.iterdir()), [])
        self.assertEqual(self.cli("--involvement", "updates")["involvement"], "updates")
        self.assertTrue(self.registration.is_symlink())

    def test_conflicting_concurrent_first_setups_keep_first_writer(self):
        # Pause both processes at the real project lock after they have seen no saved preferences.
        script = '''
import fcntl
import sys
from integrations import setup

lock = fcntl.flock
def waiting(fd, operation):
    print("waiting", flush=True)
    return lock(fd, operation)
fcntl.flock = waiting
try:
    setup.setup_project(sys.argv[1], involvement=sys.argv[2])
except ValueError as error:
    print(error, file=sys.stderr)
    sys.exit(1)
'''
        directory = os.open(self.project, os.O_RDONLY | os.O_DIRECTORY)
        processes = []
        try:
            fcntl.flock(directory, fcntl.LOCK_EX)
            for mode in ("consult", "updates"):
                process = subprocess.Popen([sys.executable, "-c", script, self.project, mode], cwd=ROOT,
                                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                processes.append((mode, process))
                self.assertTrue(select.select([process.stdout], [], [], 120)[0])
                self.assertEqual(process.stdout.readline(), "waiting\n")
        finally:
            os.close(directory)
            for _, process in processes:
                self.addCleanup(process.__exit__, None, None, None)
        winners = []
        for mode, process in processes:
            _, stderr = process.communicate(timeout=120)
            if process.returncode == 0:
                winners.append(mode)
            else:
                self.assertIn("Another setup saved a different involvement choice", stderr)
        self.assertEqual(len(winners), 1)
        self.assertEqual(setup.project_preferences(self.project)["involvement"], winners[0])
        self.assertEqual(self.registration.resolve(), (ROOT / setup.SKILL).resolve())


if __name__ == "__main__":
    unittest.main()
